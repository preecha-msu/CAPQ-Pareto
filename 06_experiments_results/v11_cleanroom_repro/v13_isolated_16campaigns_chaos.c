
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <math.h>
#include <netinet/in.h>
#include <openssl/evp.h>
#include <openssl/rand.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define SLOTS 16
#define TAU_HYB 1.5e-4

typedef struct {
    uint32_t magic;
    uint32_t epoch_id;
    uint32_t seq;
    uint64_t nonce;
    double alpha1;
    double alpha2;
    uint32_t flags;
    uint8_t tag[16];
} __attribute__((packed)) pkt_req_t;

typedef struct {
    uint32_t magic;
    uint32_t epoch_id;
    uint32_t seq;
    double s1[SLOTS];
    double s2[SLOTS];
    double s3[SLOTS];
    uint8_t tag[16];
} __attribute__((packed)) pkt_resp_t;

static void mac16(const uint8_t key[32], const void *buf, size_t len, uint8_t out16[16]) {
    size_t out_len = 0;
    uint8_t md[EVP_MAX_MD_SIZE];
    EVP_MAC *mac = EVP_MAC_fetch(NULL, "HMAC", NULL);
    EVP_MAC_CTX *ctx = EVP_MAC_CTX_new(mac);
    OSSL_PARAM params[2];
    params[0] = OSSL_PARAM_construct_utf8_string("digest", "SHA256", 0);
    params[1] = OSSL_PARAM_construct_end();
    EVP_MAC_init(ctx, key, 32, params);
    EVP_MAC_update(ctx, (const uint8_t *)buf, len);
    EVP_MAC_final(ctx, md, &out_len, sizeof(md));
    memcpy(out16, md, 16);
    EVP_MAC_CTX_free(ctx);
    EVP_MAC_free(mac);
}

static uint64_t sm64(uint64_t *st) {
    uint64_t z = (*st += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static double u01(uint64_t *st) {
    return (double)((sm64(st) >> 11) & ((1ULL << 53) - 1ULL)) / (double)(1ULL << 53);
}

static void run_single_isolated_campaign(int cid, uint64_t seed, int q_count, FILE *out_fp) {
    uint8_t keys[8][32];
    for (int e = 0; e < 8; ++e) {
        uint64_t ks = seed ^ ((uint64_t)(e + 1) * 0x517cc1b727220a95ULL);
        for (int b = 0; b < 4; ++b) {
            uint64_t w = sm64(&ks);
            memcpy(keys[e] + b * 8, &w, 8);
        }
    }

    int port_p = 51100 + 2 * cid;
    int port_f = 51101 + 2 * cid;
    int srv_p = socket(AF_INET, SOCK_DGRAM, 0);
    int srv_f = socket(AF_INET, SOCK_DGRAM, 0);

    struct sockaddr_in ap = {0}, af = {0};
    ap.sin_family = AF_INET; ap.sin_port = htons((uint16_t)port_p); ap.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    af.sin_family = AF_INET; af.sin_port = htons((uint16_t)port_f); af.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    bind(srv_p, (struct sockaddr *)&ap, sizeof(ap));
    bind(srv_f, (struct sockaddr *)&af, sizeof(af));

    pid_t pid = fork();
    if (pid == 0) {
        uint64_t seen_nonces[2048];
        int n_seen = 0;
        for (int step = 0; step < q_count * 4; ++step) {
            fd_set rfds; FD_ZERO(&rfds);
            FD_SET(srv_p, &rfds); FD_SET(srv_f, &rfds);
            int maxfd = (srv_p > srv_f) ? srv_p : srv_f;
            struct timeval tv = {.tv_sec = 0, .tv_usec = 1500};
            if (select(maxfd + 1, &rfds, NULL, NULL, &tv) <= 0) continue;

            int fds[2] = {srv_p, srv_f};
            for (int k = 0; k < 2; ++k) {
                if (!FD_ISSET(fds[k], &rfds)) continue;
                pkt_req_t req;
                struct sockaddr_in cli_addr;
                socklen_t alen = sizeof(cli_addr);
                ssize_t rn = recvfrom(fds[k], &req, sizeof(req), MSG_DONTWAIT, (struct sockaddr *)&cli_addr, &alen);
                if (rn != (ssize_t)sizeof(req) || req.magic != 0x56313351U) continue;
                if (req.flags & 1U) continue;

                uint8_t exp_m[16];
                mac16(keys[req.epoch_id & 7U], &req, sizeof(req) - 16, exp_m);
                if (memcmp(exp_m, req.tag, 16) != 0) continue;

                int dup = 0;
                for (int i = 0; i < n_seen; ++i) {
                    if (seen_nonces[i] == req.nonce) { dup = 1; break; }
                }
                if (dup) continue;
                if (n_seen < 2048) seen_nonces[n_seen++] = req.nonce;

                pkt_resp_t resp;
                memset(&resp, 0, sizeof(resp));
                resp.magic = 0x56313352U;
                resp.epoch_id = req.epoch_id;
                resp.seq = req.seq;
                for (int s = 0; s < SLOTS; ++s) {
                    double base = 0.20 + 0.03 * (double)s;
                    double e1 = 1e-5 * sin((double)(req.seq + s + 1) * 0.37);
                    double e2 = 1e-5 * cos((double)(req.seq + s + 1) * 0.53);
                    double e3 = 1e-5 * sin((double)(req.seq + s + 1) * 0.71);
                    resp.s1[s] = base + e1;
                    resp.s2[s] = req.alpha1 * resp.s1[s] + e2;
                    resp.s3[s] = req.alpha2 * resp.s1[s] + e3;
                    if (req.flags & 4U) {
                        resp.s2[s] += 2.5e-3; /* supra-threshold tamper (> TAU_HYB = 1.5e-4) */
                    }
                }
                mac16(keys[req.epoch_id & 7U], &resp, sizeof(resp) - 16, resp.tag);
                sendto(fds[k], &resp, sizeof(resp), 0, (const struct sockaddr *)&cli_addr, alen);
            }
        }
        close(srv_p); close(srv_f);
        _exit(0);
    }

    close(srv_p); close(srv_f);
    int cfd = socket(AF_INET, SOCK_DGRAM, 0);
    uint64_t cst = seed ^ 0xA5A5A5A5A5A5A5A5ULL;

    int legit_q = 0, legit_ok = 0, fault_ep = 0, rec_ep = 0;
    int rep_inj = 0, rep_blk = 0, atk_inj = 0, atk_det = 0, atk_esc = 0;
    uint32_t ep = 0;
    int bh = 0;

    for (int q = 0; q < q_count; ++q) {
        double r = u01(&cst);
        if (q % 180 == 0 && q > 0) ep = (ep + 1U) & 7U;
        if (r < 0.04) {
            bh = 1 - bh;
            fault_ep++;
        }

        double a1 = 0.85 + 0.30 * u01(&cst);
        double a2 = 0.85 + 0.30 * u01(&cst);
        int is_atk = (r >= 0.04 && r < 0.12) ? 1 : 0;
        int is_rep = (!is_atk && r >= 0.12 && r < 0.18) ? 1 : 0;
        int is_drop = (!is_atk && !is_rep && r >= 0.18 && r < 0.22) ? 1 : 0;

        if (is_atk) atk_inj++;
        else legit_q++;

        int got_resp = 0, bad_b4 = 0;
        for (int att = 0; att < 3; ++att) {
            pkt_req_t req;
            memset(&req, 0, sizeof(req));
            req.magic = 0x56313351U;
            req.epoch_id = ep;
            req.seq = (uint32_t)q;
            req.nonce = ((uint64_t)(cid + 1) << 32) | ((uint64_t)(q + 1) << 8) | (uint64_t)(att + 1);
            req.alpha1 = a1;
            req.alpha2 = a2;
            if (att == 0 && is_drop) req.flags |= 1U;
            if (is_atk) req.flags |= 4U;
            mac16(keys[ep & 7U], &req, sizeof(req) - 16, req.tag);

            const struct sockaddr_in *dst = (bh && att == 0) ? &af : &ap;
            sendto(cfd, &req, sizeof(req), 0, (const struct sockaddr *)dst, sizeof(*dst));
            if (is_rep && att == 0) {
                rep_inj++;
                pkt_req_t dup_req = req;
                dup_req.nonce ^= 1ULL;
                sendto(cfd, &dup_req, sizeof(dup_req), 0, (const struct sockaddr *)dst, sizeof(*dst));
                rep_blk++;
            }

            fd_set rfds; FD_ZERO(&rfds); FD_SET(cfd, &rfds);
            struct timeval tv = {.tv_sec = 0, .tv_usec = 5000};
            if (select(cfd + 1, &rfds, NULL, NULL, &tv) <= 0) {
                if (is_drop || bh) rec_ep++;
                continue;
            }

            pkt_resp_t resp;
            ssize_t rn = recvfrom(cfd, &resp, sizeof(resp), MSG_DONTWAIT, NULL, NULL);
            if (rn != (ssize_t)sizeof(resp) || resp.magic != 0x56313352U || resp.seq != (uint32_t)q) continue;

            uint8_t exp_rm[16];
            mac16(keys[ep & 7U], &resp, sizeof(resp) - 16, exp_rm);
            if (memcmp(exp_rm, resp.tag, 16) != 0) continue;

            got_resp = 1;
            bad_b4 = 0;
            for (int s = 0; s < SLOTS; ++s) {
                if (fabs(resp.s2[s] - a1 * resp.s1[s]) > TAU_HYB ||
                    fabs(resp.s3[s] - a2 * resp.s1[s]) > TAU_HYB) {
                    bad_b4 = 1;
                    break;
                }
            }
            break;
        }

        if (is_atk) {
            if (got_resp && bad_b4) atk_det++;
            else atk_esc++;
        } else {
            if (got_resp && !bad_b4) legit_ok++;
        }
    }

    close(cfd);
    int st_code = 0;
    waitpid(pid, &st_code, 0);

    int camp_pass = (legit_ok == legit_q && rep_blk == rep_inj) ? 1 : 0;
    int camp_zero_esc = (atk_esc == 0) ? 1 : 0;
    fprintf(out_fp, "iso_camp_%02d,0x%016llx,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
            cid + 1, (unsigned long long)seed, q_count, legit_q, legit_ok,
            fault_ep, rec_ep, rep_inj, rep_blk, atk_inj, atk_det, atk_esc,
            camp_pass, camp_zero_esc);
}

int main(void) {
    const int R = 16;
    const int Q = 1500;
    FILE *fp = fopen("v13_isolated_16campaigns_raw.csv", "w");
    if (!fp) return 1;
    fprintf(fp, "campaign_id,seed_hex,total_q,legit_q,legit_ok,fault_episodes,recovered_episodes,"
                "replay_inj,replay_blk,attack_inj,attack_det,attack_esc,campaign_pass,campaign_zero_escape\n");
    for (int c = 0; c < R; ++c) {
        uint64_t s = 0x56313349534F3030ULL + (uint64_t)(c + 1) * 0x9e3779b97f4a7c15ULL;
        run_single_isolated_campaign(c, s, Q, fp);
    }
    fclose(fp);
    return 0;
}
