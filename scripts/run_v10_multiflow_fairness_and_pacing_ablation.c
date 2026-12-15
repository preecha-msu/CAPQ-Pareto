#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <math.h>
#include <netinet/tcp.h>
#include <openssl/evp.h>
#include <openssl/hmac.h>
#include <openssl/sha.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define PAYLOAD_BYTES 132103
#define FRAG_MAX      1360
#define TOTAL_FRAGS   98

typedef struct __attribute__((packed)) {
    uint32_t magic;      /* 0x43415051 = QUERY, 0x53544154 = STATS_EXIT */
    uint32_t client_id;
    uint32_t req_id;
    uint16_t pace_us;    /* per-fragment pacing interval in microseconds */
    uint64_t t_sent_ns;
    uint8_t  mac[16];
} capq_req_t;

typedef struct __attribute__((packed)) {
    uint32_t req_id;
    uint16_t frag_id;
    uint16_t data_len;
    uint64_t echo_sent_ns;
    uint8_t  iv[12];
    uint8_t  tag[16];
    uint8_t  ct[FRAG_MAX];
} capq_frag_t;

static uint8_t KEY[32];
static uint8_t PAYLOAD[PAYLOAD_BYTES];
static atomic_int STOP_ALL = 0;
static atomic_ulong UNAUTH_DROPS = 0;

static inline uint64_t mono_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

/* Deterministic key & 132,103-B ciphertext initialization across isolated netns processes */
static void init_deterministic_material(void) {
    SHA256((const unsigned char *)"CAPQ-V10-TDSC-FAIRNESS-KEY", 26, KEY);
    uint8_t blk[32];
    size_t off = 0;
    uint32_t ctr = 0;
    while (off < PAYLOAD_BYTES) {
        SHA256((const unsigned char *)&ctr, sizeof(ctr), blk);
        size_t take = (PAYLOAD_BYTES - off > 32) ? 32 : (PAYLOAD_BYTES - off);
        memcpy(PAYLOAD + off, blk, take);
        off += take;
        ctr++;
    }
}

static void req_hmac(const capq_req_t *r, uint8_t out16[16]) {
    unsigned int len = 0;
    uint8_t full[32];
    HMAC(EVP_sha256(), KEY, 32, (const unsigned char *)r, sizeof(capq_req_t) - 16, full, &len);
    memcpy(out16, full, 16);
}

static void aead_enc(const uint8_t *pt, int plen, const uint8_t *aad, int alen,
                     const uint8_t iv[12], uint8_t *ct, uint8_t tag[16]) {
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
    int l = 0;
    EVP_EncryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, KEY, iv);
    EVP_EncryptUpdate(ctx, NULL, &l, aad, alen);
    EVP_EncryptUpdate(ctx, ct, &l, pt, plen);
    EVP_EncryptFinal_ex(ctx, ct + l, &l);
    EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_GET_TAG, 16, tag);
    EVP_CIPHER_CTX_free(ctx);
}

static int aead_dec(const uint8_t *ct, int clen, const uint8_t *aad, int alen,
                    const uint8_t iv[12], const uint8_t tag[16], uint8_t *pt) {
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
    int l = 0;
    EVP_DecryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, KEY, iv);
    EVP_DecryptUpdate(ctx, NULL, &l, aad, alen);
    EVP_DecryptUpdate(ctx, pt, &l, ct, clen);
    EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_TAG, 16, (void *)tag);
    int ok = EVP_DecryptFinal_ex(ctx, pt + l, &l);
    EVP_CIPHER_CTX_free(ctx);
    return ok > 0;
}

typedef struct {
    struct in_addr bind_ip;
    int port;
} srv_arg_t;

static void *udp_server_worker(void *arg) {
    srv_arg_t *sa_arg = (srv_arg_t *)arg;
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    int buf = 4 * 1024 * 1024;
    setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &buf, sizeof(buf));
    setsockopt(fd, SOL_SOCKET, SO_SNDBUF, &buf, sizeof(buf));
    struct timeval tv = {0, 40000};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET;
    sa.sin_port = htons((uint16_t)sa_arg->port);
    sa.sin_addr = sa_arg->bind_ip;
    if (bind(fd, (struct sockaddr *)&sa, sizeof(sa)) != 0) { perror("udp bind"); exit(1); }

    uint8_t rx[512];
    while (!atomic_load(&STOP_ALL)) {
        struct sockaddr_in cli;
        socklen_t clen = sizeof(cli);
        ssize_t n = recvfrom(fd, rx, sizeof(rx), 0, (struct sockaddr *)&cli, &clen);
        if (n < 0) continue;
        if ((size_t)n != sizeof(capq_req_t)) {
            atomic_fetch_add(&UNAUTH_DROPS, 1);
            continue;
        }
        capq_req_t req;
        memcpy(&req, rx, sizeof(req));
        uint8_t mac[16];
        req_hmac(&req, mac);
        if (memcmp(mac, req.mac, 16) != 0) {
            atomic_fetch_add(&UNAUTH_DROPS, 1);
            continue;
        }
        if (req.magic == 0x53544154U) {
            uint64_t drops = (uint64_t)atomic_load(&UNAUTH_DROPS);
            sendto(fd, &drops, sizeof(drops), 0, (struct sockaddr *)&cli, clen);
            atomic_store(&STOP_ALL, 1);
            break;
        }
        if (req.magic != 0x43415051U) {
            atomic_fetch_add(&UNAUTH_DROPS, 1);
            continue;
        }

        capq_frag_t fp;
        uint64_t next_send_ns = mono_ns();
        for (uint16_t f = 0; f < TOTAL_FRAGS; f++) {
            size_t off = (size_t)f * FRAG_MAX;
            size_t rem = PAYLOAD_BYTES - off;
            uint16_t dlen = (uint16_t)(rem > FRAG_MAX ? FRAG_MAX : rem);
            fp.req_id = req.req_id;
            fp.frag_id = f;
            fp.data_len = dlen;
            fp.echo_sent_ns = req.t_sent_ns;
            memset(fp.iv, 0, 12);
            memcpy(fp.iv, &req.req_id, 4);
            memcpy(fp.iv + 4, &f, 2);
            aead_enc(PAYLOAD + off, dlen, (const uint8_t *)&fp, 16, fp.iv, fp.ct, fp.tag);
            size_t wlen = sizeof(capq_frag_t) - FRAG_MAX + dlen;
            sendto(fd, &fp, wlen, 0, (struct sockaddr *)&cli, clen);

            if (req.pace_us > 0) {
                next_send_ns += (uint64_t)req.pace_us * 1000ULL;
                uint64_t cur = mono_ns();
                if (next_send_ns > cur) {
                    uint64_t diff = next_send_ns - cur;
                    struct timespec ts = {(time_t)(diff / 1000000000ULL), (long)(diff % 1000000000ULL)};
                    nanosleep(&ts, NULL);
                }
            }
        }
    }
    close(fd);
    return NULL;
}

static void *tcp_cubic_server(void *arg) {
    srv_arg_t *sa_arg = (srv_arg_t *)arg;
    int lfd = socket(AF_INET, SOCK_STREAM, 0);
    int yes = 1;
    setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof(yes));
    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET;
    sa.sin_port = htons((uint16_t)sa_arg->port);
    sa.sin_addr = sa_arg->bind_ip;
    if (bind(lfd, (struct sockaddr *)&sa, sizeof(sa)) != 0) { perror("tcp bind"); exit(1); }
    listen(lfd, 16);
    struct timeval tv = {0, 50000};
    setsockopt(lfd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

    while (!atomic_load(&STOP_ALL)) {
        int cfd = accept(lfd, NULL, NULL);
        if (cfd < 0) continue;
        setsockopt(cfd, IPPROTO_TCP, TCP_CONGESTION, "cubic", 5);
        struct timeval stv = {0, 50000};
        setsockopt(cfd, SOL_SOCKET, SO_SNDTIMEO, &stv, sizeof(stv));
        uint8_t chunk[16384];
        memset(chunk, 0x5A, sizeof(chunk));
        while (!atomic_load(&STOP_ALL)) {
            ssize_t s = send(cfd, chunk, sizeof(chunk), MSG_NOSIGNAL);
            if (s < 0 && errno != EAGAIN && errno != EWOULDBLOCK) break;
        }
        close(cfd);
    }
    close(lfd);
    return NULL;
}

typedef struct {
    struct in_addr srv_ip;
    int port;
    uint32_t client_id;
    int queries;
    uint16_t init_pace_us;
    int aimd_enabled;
    int completed;
    unsigned long rx_bytes;
    double lats[64];
} capq_client_ctx_t;

static void *capq_client_worker(void *arg) {
    capq_client_ctx_t *c = (capq_client_ctx_t *)arg;
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    int buf = 4 * 1024 * 1024;
    setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &buf, sizeof(buf));
    struct sockaddr_in dst = {0};
    dst.sin_family = AF_INET;
    dst.sin_port = htons((uint16_t)c->port);
    dst.sin_addr = c->srv_ip;

    uint16_t cur_pace = c->init_pace_us;
    uint8_t out_buf[PAYLOAD_BYTES];
    c->completed = 0;
    c->rx_bytes = 0;

    for (int q = 0; q < c->queries; q++) {
        capq_req_t req = {0};
        req.magic = 0x43415051U;
        req.client_id = c->client_id;
        req.req_id = (c->client_id << 16) | (uint32_t)(q + 1);
        req.pace_us = cur_pace;
        req.t_sent_ns = mono_ns();
        req_hmac(&req, req.mac);

        uint64_t q0 = req.t_sent_ns;
        uint64_t first_frag_rtt_ns = 0;
        uint64_t mask[2] = {0ULL, 0ULL};
        int got = 0, had_retx = 0;

        for (int att = 0; att < 5 && got < TOTAL_FRAGS; att++) {
            if (att > 0) {
                had_retx = 1;
                if (c->aimd_enabled) {
                    uint32_t np = (uint32_t)cur_pace * 3U / 2U;
                    cur_pace = (uint16_t)(np > 2600U ? 2600U : np);
                }
                req.pace_us = cur_pace;
                req.t_sent_ns = mono_ns();
                req_hmac(&req, req.mac);
            }
            sendto(fd, &req, sizeof(req), 0, (struct sockaddr *)&dst, sizeof(dst));
            while (got < TOTAL_FRAGS) {
                fd_set rfds;
                FD_ZERO(&rfds);
                FD_SET(fd, &rfds);
                struct timeval tv = {0, 120000};
                if (select(fd + 1, &rfds, NULL, NULL, &tv) <= 0) break;
                capq_frag_t fp;
                ssize_t nr = recvfrom(fd, &fp, sizeof(fp), 0, NULL, NULL);
                if (nr < (ssize_t)(sizeof(capq_frag_t) - FRAG_MAX)) continue;
                if (fp.req_id != req.req_id || fp.frag_id >= TOTAL_FRAGS) continue;
                size_t off = (size_t)fp.frag_id * FRAG_MAX;
                if (off + fp.data_len > PAYLOAD_BYTES) continue;
                uint64_t bit = 1ULL << (fp.frag_id & 63U);
                uint32_t wd = fp.frag_id >> 6U;
                if (mask[wd] & bit) continue;
                if (!aead_dec(fp.ct, fp.data_len, (const uint8_t *)&fp, 16, fp.iv, fp.tag, out_buf + off)) continue;
                if (got == 0) first_frag_rtt_ns = mono_ns() - fp.echo_sent_ns;
                mask[wd] |= bit;
                got++;
                c->rx_bytes += (unsigned long)nr;
            }
        }
        if (got == TOTAL_FRAGS && memcmp(out_buf, PAYLOAD, PAYLOAD_BYTES) == 0) {
            c->lats[c->completed++] = (double)(mono_ns() - q0) / 1e6;
            if (c->aimd_enabled) {
                /* Delay + loss hybrid AIMD: back off if queueing delay inflates RTT > 22 ms (base RTT = 10 ms) */
                if (!had_retx && first_frag_rtt_ns > 22000000ULL) {
                    uint32_t np = (uint32_t)cur_pace + 220U;
                    cur_pace = (uint16_t)(np > 2600U ? 2600U : np);
                } else if (!had_retx && cur_pace > 1450U) {
                    cur_pace = (uint16_t)(cur_pace - 90U);
                }
            }
        }
    }
    close(fd);
    return NULL;
}

typedef struct {
    struct in_addr srv_ip;
    int port;
    atomic_ulong win_bytes;
} tcp_client_ctx_t;

static atomic_int TCP_RUN = 0;

static void *tcp_client_worker(void *arg) {
    tcp_client_ctx_t *tc = (tcp_client_ctx_t *)arg;
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in dst = {0};
    dst.sin_family = AF_INET;
    dst.sin_port = htons((uint16_t)tc->port);
    dst.sin_addr = tc->srv_ip;
    if (connect(fd, (struct sockaddr *)&dst, sizeof(dst)) != 0) { perror("tcp connect"); close(fd); return NULL; }
    struct timeval tv = {0, 60000};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    uint8_t buf[16384];
    while (atomic_load(&TCP_RUN)) {
        ssize_t n = recv(fd, buf, sizeof(buf), 0);
        if (n > 0) atomic_fetch_add(&tc->win_bytes, (unsigned long)n);
    }
    close(fd);
    return NULL;
}

typedef struct {
    struct in_addr srv_ip;
    int base_port;
} flood_arg_t;

static void *malicious_flood_thread(void *arg) {
    flood_arg_t *fa = (flood_arg_t *)arg;
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    uint8_t bad[72];
    memset(bad, 0xCC, sizeof(bad));
    for (int i = 0; i < 32000; i++) {
        struct sockaddr_in dst = {0};
        dst.sin_family = AF_INET;
        dst.sin_port = htons((uint16_t)(fa->base_port + (i & 3)));
        dst.sin_addr = fa->srv_ip;
        sendto(fd, bad, sizeof(bad), 0, (struct sockaddr *)&dst, sizeof(dst));
        if ((i & 127) == 127) {
            struct timespec ts = {0, 200000};
            nanosleep(&ts, NULL);
        }
    }
    close(fd);
    return NULL;
}

static int cmp_d(const void *a, const void *b) {
    double da = *(const double *)a, db = *(const double *)b;
    return (da > db) - (da < db);
}
static double pct_sorted(const double *a, int n, double q) {
    if (n <= 0) return 0.0;
    double idx = q * (n - 1);
    int lo = (int)floor(idx), hi = (int)ceil(idx);
    double w = idx - lo;
    return a[lo] * (1.0 - w) + a[hi] * w;
}

int main(int argc, char **argv) {
    if (argc < 3) return 1;
    cpu_set_t cpus;
    CPU_ZERO(&cpus);
    CPU_SET(0, &cpus);
    CPU_SET(1, &cpus);
    sched_setaffinity(0, sizeof(cpus), &cpus);

    init_deterministic_material();

    const char *role = argv[1];
    struct in_addr ip_addr;
    inet_aton(argv[2], &ip_addr);
    int udp_ports[4] = {41100, 41101, 41102, 41103};
    int tcp_ports[4] = {41200, 41201, 41202, 41203};

    if (strcmp(role, "--server") == 0) {
        pthread_t u_srv[4], t_srv[4];
        srv_arg_t ua[4], ta[4];
        for (int i = 0; i < 4; i++) {
            ua[i].bind_ip = ip_addr; ua[i].port = udp_ports[i];
            ta[i].bind_ip = ip_addr; ta[i].port = tcp_ports[i];
            pthread_create(&u_srv[i], NULL, udp_server_worker, &ua[i]);
            pthread_create(&t_srv[i], NULL, tcp_cubic_server, &ta[i]);
        }
        for (int i = 0; i < 4; i++) {
            pthread_join(u_srv[i], NULL);
            pthread_join(t_srv[i], NULL);
        }
        return 0;
    }

    const char *mode = (argc > 3) ? argv[3] : "aimd_4v4_proposed";
    const char *csv_out = (argc > 4) ? argv[4] : "/tmp/fair.csv";

    int q_per_cli = 10;
    uint16_t init_pace = 1750; /* ~6.3 Mbps per flow fair initial target on 50 Mbps / 8-flow link */
    int aimd = 1, with_flood = 0;

    if (strcmp(mode, "ablation_unpaced_4v4") == 0) {
        init_pace = 0; aimd = 0;
    } else if (strcmp(mode, "ablation_overaggressive_static_4v4") == 0) {
        init_pace = 260; aimd = 0; /* aggressive static burst pacing without AIMD backoff */
    } else if (strcmp(mode, "aimd_4v4_proposed") == 0) {
        init_pace = 1750; aimd = 1;
    } else if (strcmp(mode, "aimd_4v4_plus_32k_malicious_flood") == 0) {
        init_pace = 1750; aimd = 1; with_flood = 1;
    }

    atomic_store(&TCP_RUN, 1);
    pthread_t t_cli[4], u_cli[4], fl_th;
    tcp_client_ctx_t tctx[4];
    capq_client_ctx_t uctx[4];
    memset(tctx, 0, sizeof(tctx));
    memset(uctx, 0, sizeof(uctx));

    for (int i = 0; i < 4; i++) {
        tctx[i].srv_ip = ip_addr;
        tctx[i].port = tcp_ports[i];
        atomic_store(&tctx[i].win_bytes, 0);
        pthread_create(&t_cli[i], NULL, tcp_client_worker, &tctx[i]);
    }
    usleep(80000); /* Let all 4 TCP Cubic flows reach steady-state 50 Mbps saturation */

    /* Synchronized contention window start: reset all 4 TCP Cubic counters right now! */
    for (int i = 0; i < 4; i++) atomic_store(&tctx[i].win_bytes, 0);
    uint64_t t_win0 = mono_ns();

    flood_arg_t farg = {ip_addr, udp_ports[0]};
    if (with_flood) pthread_create(&fl_th, NULL, malicious_flood_thread, &farg);

    for (int i = 0; i < 4; i++) {
        uctx[i].srv_ip = ip_addr;
        uctx[i].port = udp_ports[i];
        uctx[i].client_id = (uint32_t)(i + 1);
        uctx[i].queries = q_per_cli;
        uctx[i].init_pace_us = init_pace;
        uctx[i].aimd_enabled = aimd;
        pthread_create(&u_cli[i], NULL, capq_client_worker, &uctx[i]);
    }
    for (int i = 0; i < 4; i++) pthread_join(u_cli[i], NULL);

    /* Synchronized contention window end: snapshot exact TCP Cubic bytes over identical window! */
    uint64_t t_win1 = mono_ns();
    unsigned long tcp_snap[4];
    for (int i = 0; i < 4; i++) tcp_snap[i] = atomic_load(&tctx[i].win_bytes);

    if (with_flood) pthread_join(fl_th, NULL);
    atomic_store(&TCP_RUN, 0);
    for (int i = 0; i < 4; i++) pthread_join(t_cli[i], NULL);

    /* Query server UNAUTH_DROPS and instruct clean shutdown */
    int sfd = socket(AF_INET, SOCK_DGRAM, 0);
    struct timeval stv = {0, 150000};
    setsockopt(sfd, SOL_SOCKET, SO_RCVTIMEO, &stv, sizeof(stv));
    capq_req_t sreq = {0};
    sreq.magic = 0x53544154U;
    req_hmac(&sreq, sreq.mac);
    struct sockaddr_in sdst = {0};
    sdst.sin_family = AF_INET;
    sdst.sin_port = htons((uint16_t)udp_ports[0]);
    sdst.sin_addr = ip_addr;
    sendto(sfd, &sreq, sizeof(sreq), 0, (struct sockaddr *)&sdst, sizeof(sdst));
    uint64_t drops = 0;
    recvfrom(sfd, &drops, sizeof(drops), 0, NULL, NULL);
    close(sfd);

    double win_sec = (double)(t_win1 - t_win0) / 1e9;
    double flow_mbps[8];
    double capq_sum = 0.0, tcp_sum = 0.0;
    double all_lats[128];
    int tot_q = 4 * q_per_cli, done_q = 0;

    for (int i = 0; i < 4; i++) {
        flow_mbps[i] = (8.0 * (double)uctx[i].rx_bytes) / (1e6 * win_sec);
        capq_sum += flow_mbps[i];
        for (int k = 0; k < uctx[i].completed; k++) all_lats[done_q++] = uctx[i].lats[k];
    }
    for (int i = 0; i < 4; i++) {
        flow_mbps[4 + i] = (8.0 * (double)tcp_snap[i]) / (1e6 * win_sec);
        tcp_sum += flow_mbps[i + 4];
    }

    double s1 = 0.0, s2 = 0.0;
    for (int i = 0; i < 8; i++) { s1 += flow_mbps[i]; s2 += flow_mbps[i] * flow_mbps[i]; }
    double jain_8 = (s2 > 0.0) ? ((s1 * s1) / (8.0 * s2)) : 0.0;
    double jain_2 = ((capq_sum + tcp_sum) * (capq_sum + tcp_sum)) /
                    (2.0 * (capq_sum * capq_sum + tcp_sum * tcp_sum));

    qsort(all_lats, (size_t)done_q, sizeof(double), cmp_d);
    double p50 = pct_sorted(all_lats, done_q, 0.50);
    double p95 = pct_sorted(all_lats, done_q, 0.95);
    double p99 = pct_sorted(all_lats, done_q, 0.99);

    FILE *fo = fopen(csv_out, "a");
    if (fo) {
        fprintf(fo, "%s,%d,%d,%.2f,%.2f,%.2f,%.2f,%.2f,%.4f,%.4f,%llu\n",
                mode, tot_q, done_q, p50, p95, p99, capq_sum, tcp_sum, jain_8, jain_2,
                (unsigned long long)drops);
        fclose(fo);
    }
    printf("[VETH-8FLOW %s] done=%d/%d | P50=%.2fms P95=%.2fms P99=%.2fms | CAPQ_4f=%.2fMbps TCP_4f=%.2fMbps (Sum=%.2fMbps) | Jain8=%.4f JainClass=%.4f | UnauthDrops=%llu\n",
           mode, done_q, tot_q, p50, p95, p99, capq_sum, tcp_sum, capq_sum + tcp_sum, jain_8, jain_2,
           (unsigned long long)drops);
    return (tcp_sum > 1.0 && (capq_sum + tcp_sum) <= 52.0 && p50 <= p95 && p95 <= p99) ? 0 : 2;
}
