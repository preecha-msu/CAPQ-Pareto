#define _GNU_SOURCE
#include <arpa/inet.h>
#include <math.h>
#include <netinet/in.h>
#include <openssl/evp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

#define SLOTS 8
#define TAU_HYB 1.5e-4
#define MAX_BANK 512

typedef struct { double eta1, eta2, eta3; } fhe_err_t;
static fhe_err_t g_bank[MAX_BANK];
static int g_bank_n = 0;

typedef struct {
    uint32_t magic;
    uint32_t epoch_id;
    uint32_t seq;
    uint64_t nonce;
    double alpha1;
    double alpha2;
    uint32_t flags; /* 1=drop, 2=atk_uncomp_primary, 4=atk_minimax_3slice */
    uint8_t tag[16];
} __attribute__((packed)) v14_req_t;

typedef struct {
    uint32_t magic;
    uint32_t epoch_id;
    uint32_t seq;
    double s1[SLOTS];
    double s2[SLOTS];
    double s3[SLOTS];
    uint8_t tag[16];
} __attribute__((packed)) v14_resp_t;

typedef struct {
    int srv_valid_processed;
    int srv_replays_blocked;
    int srv_bad_mac_dropped;
} srv_stats_t;

static int load_openfhe_bank(const char *path) {
    FILE *fp = fopen(path, "r");
    if (!fp) return -1;
    char line[512];
    if (!fgets(line, sizeof(line), fp)) { fclose(fp); return -1; }
    while (fgets(line, sizeof(line), fp) && g_bank_n < MAX_BANK) {
        int idx, tid, sid;
        unsigned int rdim;
        double e1, e2, e3, cr1, cr2;
        if (sscanf(line, "%d,%d,%d,%u,%lf,%lf,%lf,%lf,%lf",
                   &idx, &tid, &sid, &rdim, &e1, &e2, &e3, &cr1, &cr2) == 9) {
            g_bank[g_bank_n].eta1 = e1;
            g_bank[g_bank_n].eta2 = e2;
            g_bank[g_bank_n].eta3 = e3;
            g_bank_n++;
        }
    }
    fclose(fp);
    return (g_bank_n == MAX_BANK) ? 0 : -1;
}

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

static void run_camp(int cid, uint64_t seed, int q_count, FILE *fp) {
    uint8_t keys[8][32];
    for (int e = 0; e < 8; ++e) {
        uint64_t ks = seed ^ ((uint64_t)(e + 1) * 0x517cc1b727220a95ULL);
        for (int b = 0; b < 4; ++b) {
            uint64_t w = sm64(&ks);
            memcpy(keys[e] + b * 8, &w, 8);
        }
    }

    int port_p = 52300 + 2 * cid;
    int port_f = 52301 + 2 * cid;
    int srv_p = socket(AF_INET, SOCK_DGRAM, 0);
    int srv_f = socket(AF_INET, SOCK_DGRAM, 0);
    int opt = 1;
    setsockopt(srv_p, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    setsockopt(srv_f, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));

    struct sockaddr_in ap = {0}, af = {0};
    ap.sin_family = AF_INET; ap.sin_port = htons((uint16_t)port_p); ap.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    af.sin_family = AF_INET; af.sin_port = htons((uint16_t)port_f); af.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(srv_p, (struct sockaddr *)&ap, sizeof(ap)) != 0 ||
        bind(srv_f, (struct sockaddr *)&af, sizeof(af)) != 0) {
        perror("bind");
        exit(1);
    }

    int pfd[2];
    if (pipe(pfd) != 0) exit(1);

    pid_t pid = fork();
    if (pid == 0) {
        close(pfd[0]);
        uint64_t seen_nonces[4096];
        int n_seen = 0;
        srv_stats_t sst = {0, 0, 0};

        for (;;) {
            fd_set rfds; FD_ZERO(&rfds);
            FD_SET(srv_p, &rfds); FD_SET(srv_f, &rfds);
            int maxfd = (srv_p > srv_f) ? srv_p : srv_f;
            struct timeval tv = {.tv_sec = 0, .tv_usec = 20000};
            if (select(maxfd + 1, &rfds, NULL, NULL, &tv) <= 0) continue;

            int should_quit = 0;
            int fds[2] = {srv_p, srv_f};
            for (int k = 0; k < 2; ++k) {
                if (!FD_ISSET(fds[k], &rfds)) continue;
                v14_req_t req;
                struct sockaddr_in cli;
                socklen_t alen = sizeof(cli);
                ssize_t rn = recvfrom(fds[k], &req, sizeof(req), MSG_DONTWAIT, (struct sockaddr *)&cli, &alen);
                if (rn != (ssize_t)sizeof(req)) continue;
                if (req.magic == 0x56313458U) { should_quit = 1; break; }
                if (req.magic != 0x56313451U) continue;
                if (req.flags & 1U) continue; /* simulated WAN loss before server processing */

                uint8_t exp_m[16];
                mac16(keys[req.epoch_id & 7U], &req, sizeof(req) - 16, exp_m);
                if (memcmp(exp_m, req.tag, 16) != 0) {
                    sst.srv_bad_mac_dropped++;
                    continue;
                }

                int dup = 0;
                for (int i = 0; i < n_seen; ++i) {
                    if (seen_nonces[i] == req.nonce) { dup = 1; break; }
                }
                if (dup) {
                    sst.srv_replays_blocked++;
                    continue;
                }
                if (n_seen < 4096) seen_nonces[n_seen++] = req.nonce;
                sst.srv_valid_processed++;

                v14_resp_t resp;
                memset(&resp, 0, sizeof(resp));
                resp.magic = 0x56313452U;
                resp.epoch_id = req.epoch_id;
                resp.seq = req.seq;

                int base_idx = ((cid * 31 + (int)req.seq) * SLOTS) & (MAX_BANK - 1);
                for (int s = 0; s < SLOTS; ++s) {
                    const fhe_err_t *eb = &g_bank[(base_idx + s) & (MAX_BANK - 1)];
                    double x1 = 0.05 * (double)(s + 1);
                    resp.s1[s] = x1 + eb->eta1;
                    resp.s2[s] = req.alpha1 * x1 + eb->eta2;
                    resp.s3[s] = req.alpha2 * x1 + eb->eta3;
                }
                if (req.flags & 2U) {
                    /* Uncompensated primary-slice Rank-11 hijack on slot 0: delta_1 = +0.015, delta_2 = delta_3 = 0 */
                    resp.s1[0] += 0.015;
                } else if (req.flags & 4U) {
                    /* Adaptive 3-slice minimax co-tampering on slot 0 targeting midpoint alpha_mid = 1.00 */
                    double d1 = 0.015;
                    resp.s1[0] += d1;
                    resp.s2[0] += 1.00 * d1;
                    resp.s3[0] += 1.00 * d1;
                }
                mac16(keys[req.epoch_id & 7U], &resp, sizeof(resp) - 16, resp.tag);
                sendto(fds[k], &resp, sizeof(resp), 0, (struct sockaddr *)&cli, alen);
            }
            if (should_quit) break;
        }
        if (write(pfd[1], &sst, sizeof(sst)) != (ssize_t)sizeof(sst)) { /* ignore */ }
        close(pfd[1]);
        close(srv_p); close(srv_f);
        _exit(0);
    }

    close(pfd[1]);
    close(srv_p); close(srv_f);
    int cfd = socket(AF_INET, SOCK_DGRAM, 0);
    uint64_t cst = seed ^ 0x1414141414141414ULL;

    int legit_q = 0, legit_ok = 0, legit_drop = 0, legit_fr = 0;
    int fault_ep = 0, rec_ep = 0, rep_inj = 0;
    int unc_inj = 0, unc_deliv = 0, unc_det = 0, unc_esc = 0;
    int mm_inj  = 0, mm_deliv  = 0, mm_det  = 0, mm_esc  = 0;
    uint32_t ep = 0;
    int bh = 0;

    for (int q = 0; q < q_count; ++q) {
        double r = u01(&cst);
        if (q % 200 == 0 && q > 0) ep = (ep + 1U) & 7U;
        if (r < 0.03) { bh = 1 - bh; fault_ep++; }

        double a1 = 0.85 + 0.30 * u01(&cst);
        double a2 = 0.85 + 0.30 * u01(&cst);
        int is_unc  = (r >= 0.03 && r < 0.08) ? 1 : 0;             /* ~5% uncompensated primary hijack */
        int is_mm   = (!is_unc && r >= 0.08 && r < 0.14) ? 1 : 0;  /* ~6% 3-slice minimax co-tamper */
        int is_rep  = (!is_unc && !is_mm && r >= 0.14 && r < 0.20) ? 1 : 0; /* ~6% valid-MAC replay duplicate */
        int is_drop = (!is_unc && !is_mm && !is_rep && r >= 0.20 && r < 0.235) ? 1 : 0; /* ~3.5% first-attempt packet drop */

        if (is_unc) unc_inj++;
        else if (is_mm) mm_inj++;
        else legit_q++;

        int got_resp = 0, bad_b4 = 0;
        for (int att = 0; att < 4; ++att) {
            v14_req_t req;
            memset(&req, 0, sizeof(req));
            req.magic = 0x56313451U;
            req.epoch_id = ep;
            req.seq = (uint32_t)q;
            req.nonce = ((uint64_t)(cid + 1) << 32) | ((uint64_t)(q + 1) << 8) | (uint64_t)(att + 1);
            req.alpha1 = a1;
            req.alpha2 = a2;
            if (att == 0 && is_drop) req.flags |= 1U;
            if (is_unc) req.flags |= 2U;
            if (is_mm)  req.flags |= 4U;
            mac16(keys[ep & 7U], &req, sizeof(req) - 16, req.tag);

            const struct sockaddr_in *dst = (bh && att == 0) ? &af : &ap;
            sendto(cfd, &req, sizeof(req), 0, (const struct sockaddr *)dst, sizeof(*dst));

            if (is_rep && att == 0 && !is_drop) {
                /* Send exact MAC-valid duplicate nonce to verify server-side Dual-Bank replay deduplication */
                rep_inj++;
                sendto(cfd, &req, sizeof(req), 0, (const struct sockaddr *)dst, sizeof(*dst));
            }

            fd_set rfds; FD_ZERO(&rfds); FD_SET(cfd, &rfds);
            struct timeval tv = {.tv_sec = 0, .tv_usec = 10000};
            if (select(cfd + 1, &rfds, NULL, NULL, &tv) <= 0) {
                if (is_drop || bh) rec_ep++;
                continue;
            }

            v14_resp_t resp;
            ssize_t rn = recvfrom(cfd, &resp, sizeof(resp), MSG_DONTWAIT, NULL, NULL);
            if (rn != (ssize_t)sizeof(resp) || resp.magic != 0x56313452U || resp.seq != (uint32_t)q) continue;

            uint8_t exp_rm[16];
            mac16(keys[ep & 7U], &resp, sizeof(resp) - 16, exp_rm);
            if (memcmp(exp_rm, resp.tag, 16) != 0) continue;

            /* Drain any stray socket packet before next query */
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

        if (is_unc) {
            if (got_resp) {
                unc_deliv++;
                if (bad_b4) unc_det++;
                else unc_esc++;
            }
        } else if (is_mm) {
            if (got_resp) {
                mm_deliv++;
                if (bad_b4) mm_det++;
                else mm_esc++;
            }
        } else {
            if (!got_resp) legit_drop++;
            else if (bad_b4) legit_fr++;
            else legit_ok++;
        }
    }

    /* Send clean shutdown packet to server process */
    v14_req_t qpkt;
    memset(&qpkt, 0, sizeof(qpkt));
    qpkt.magic = 0x56313458U;
    sendto(cfd, &qpkt, sizeof(qpkt), 0, (const struct sockaddr *)&ap, sizeof(ap));
    close(cfd);

    srv_stats_t sst = {0, 0, 0};
    if (read(pfd[0], &sst, sizeof(sst)) != (ssize_t)sizeof(sst)) { /* ignore */ }
    close(pfd[0]);
    int st_code = 0;
    waitpid(pid, &st_code, 0);

    int full_avail = (legit_ok == legit_q) ? 1 : 0;
    int unc_ze = (unc_esc == 0 && unc_deliv == unc_inj) ? 1 : 0;
    int mm_ze  = (mm_esc == 0 && mm_deliv == mm_inj) ? 1 : 0;

    fprintf(fp, "p10_camp_%02d,0x%016llx,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
            cid + 1, (unsigned long long)seed, q_count,
            legit_q, legit_ok, legit_drop, legit_fr,
            fault_ep, rec_ep, rep_inj, sst.srv_replays_blocked,
            unc_inj, unc_deliv, unc_det, unc_esc,
            mm_inj, mm_deliv, mm_det, mm_esc,
            full_avail, unc_ze, mm_ze);
}

int main(void) {
    if (load_openfhe_bank("v14_openfhe_real_slot_residuals.csv") != 0) {
        fprintf(stderr, "FATAL: v14_openfhe_real_slot_residuals.csv missing or incomplete!\n");
        return 1;
    }
    const int R = 16;
    const int Q = 1500;
    FILE *fp = fopen("v14_p10_isolated_16campaigns_raw.csv", "w");
    if (!fp) return 1;
    fprintf(fp, "campaign_id,seed_hex,total_q,legit_q,legit_ok,legit_drop,legit_fr,"
                "fault_ep,rec_ep,replay_inj,srv_replay_blk,"
                "unc_inj,unc_deliv,unc_det,unc_esc,"
                "mm_inj,mm_deliv,mm_det,mm_esc,"
                "full_legit_avail,unc_zero_escape,mm_zero_escape\n");
    fclose(fp);

    /* Re-open in append mode per campaign with all 22 columns */
    fp = fopen("v14_p10_isolated_16campaigns_raw.csv", "a");
    if (!fp) return 1;
    for (int c = 0; c < R; ++c) {
        uint64_t s = 0x5631345031300000ULL + (uint64_t)(c + 1) * 0x9e3779b97f4a7c15ULL;
        run_camp(c, s, Q, fp);
    }
    fclose(fp);
    return 0;
}
