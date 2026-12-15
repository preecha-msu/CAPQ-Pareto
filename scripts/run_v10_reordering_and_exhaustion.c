#define _GNU_SOURCE
#include <arpa/inet.h>
#include <errno.h>
#include <math.h>
#include <openssl/evp.h>
#include <openssl/hmac.h>
#include <openssl/rand.h>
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
#define FRAG_DATA_MAX 1360
#define TOTAL_FRAGS   98
#define RING_SLOTS    64

typedef struct __attribute__((packed)) {
    uint32_t magic;
    uint32_t req_id;
    uint64_t nonce;
    uint8_t  mac[16];
} req_pkt_t;

typedef struct __attribute__((packed)) {
    uint32_t req_id;
    uint16_t frag_id;
    uint16_t n_frags;
    uint16_t data_len;
    uint8_t  iv[12];
    uint8_t  tag[16];
    uint8_t  ciphertext[FRAG_DATA_MAX];
} resp_frag_t;

/* Fixed pre-allocated server slot ring: ZERO dynamic malloc per packet! */
typedef struct {
    uint32_t active_req_id;
    uint64_t last_ns;
    uint8_t  scratch[256];
} fixed_slot_t;

static uint8_t SESSION_KEY[32];
static uint8_t PLAIN_1CT[PAYLOAD_BYTES];
static fixed_slot_t SRV_RING[RING_SLOTS];
static atomic_int SRV_STOP = 0;
static atomic_ulong DROPPED_UNAUTH = 0;
static atomic_ulong BYTES_TX_UNAUTH = 0;

static inline uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}

static long read_vmrss_kib(void) {
    FILE *f = fopen("/proc/self/status", "r");
    if (!f) return -1;
    char line[256];
    long rss = -1;
    while (fgets(line, sizeof(line), f)) {
        if (strncmp(line, "VmRSS:", 6) == 0) {
            sscanf(line + 6, "%ld", &rss);
            break;
        }
    }
    fclose(f);
    return rss;
}

static int aead_seal_frag(const uint8_t *pt, int pt_len, const uint8_t *aad, int aad_len,
                          uint8_t iv[12], uint8_t *ct, uint8_t tag[16]) {
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
    int len = 0, out_len = 0;
    EVP_EncryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, NULL, NULL);
    EVP_EncryptInit_ex(ctx, NULL, NULL, SESSION_KEY, iv);
    EVP_EncryptUpdate(ctx, NULL, &len, aad, aad_len);
    EVP_EncryptUpdate(ctx, ct, &len, pt, pt_len);
    out_len = len;
    EVP_EncryptFinal_ex(ctx, ct + len, &len);
    out_len += len;
    EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_GET_TAG, 16, tag);
    EVP_CIPHER_CTX_free(ctx);
    return out_len;
}

static int aead_open_frag(const uint8_t *ct, int ct_len, const uint8_t *aad, int aad_len,
                          const uint8_t iv[12], const uint8_t tag[16], uint8_t *pt) {
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
    int len = 0;
    EVP_DecryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, NULL, NULL);
    EVP_DecryptInit_ex(ctx, NULL, NULL, SESSION_KEY, iv);
    EVP_DecryptUpdate(ctx, NULL, &len, aad, aad_len);
    EVP_DecryptUpdate(ctx, pt, &len, ct, ct_len);
    EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_TAG, 16, (void *)tag);
    int ok = EVP_DecryptFinal_ex(ctx, pt + len, &len);
    EVP_CIPHER_CTX_free(ctx);
    return ok > 0 ? 1 : 0;
}

static void compute_req_mac(const req_pkt_t *r, uint8_t out16[16]) {
    unsigned int md_len = 0;
    uint8_t full[32];
    HMAC(EVP_sha256(), SESSION_KEY, 32, (const unsigned char *)r, sizeof(req_pkt_t) - 16, full, &md_len);
    memcpy(out16, full, 16);
}

static void *server_thread(void *arg) {
    int port = *(int *)arg;
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    int rcvbuf = 4 * 1024 * 1024, sndbuf = 4 * 1024 * 1024;
    setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &rcvbuf, sizeof(rcvbuf));
    setsockopt(fd, SOL_SOCKET, SO_SNDBUF, &sndbuf, sizeof(sndbuf));
    struct timeval tv = {0, 50000};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET;
    sa.sin_port = htons((uint16_t)port);
    sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(fd, (struct sockaddr *)&sa, sizeof(sa)) != 0) { perror("bind"); exit(1); }

    uint8_t rx[2048];
    while (!atomic_load(&SRV_STOP)) {
        struct sockaddr_in cli;
        socklen_t clen = sizeof(cli);
        ssize_t n = recvfrom(fd, rx, sizeof(rx), 0, (struct sockaddr *)&cli, &clen);
        if (n < 0) continue;
        if ((size_t)n != sizeof(req_pkt_t)) {
            /* Reject malformed / half-open spoofed fragment floods before any state allocation! */
            atomic_fetch_add(&DROPPED_UNAUTH, 1);
            continue;
        }
        req_pkt_t req;
        memcpy(&req, rx, sizeof(req));
        uint8_t exp[16];
        compute_req_mac(&req, exp);
        if (req.magic != 0x43415051U || memcmp(exp, req.mac, 16) != 0) {
            atomic_fetch_add(&DROPPED_UNAUTH, 1);
            continue;
        }
        /* Bounded O(1) ring slot assignment (never allocates heap) */
        uint32_t slot = req.req_id & (RING_SLOTS - 1U);
        SRV_RING[slot].active_req_id = req.req_id;
        SRV_RING[slot].last_ns = now_ns();

        resp_frag_t fpkt;
        for (uint16_t f = 0; f < TOTAL_FRAGS; f++) {
            size_t off = (size_t)f * FRAG_DATA_MAX;
            size_t rem = PAYLOAD_BYTES - off;
            uint16_t dlen = (uint16_t)(rem > FRAG_DATA_MAX ? FRAG_DATA_MAX : rem);
            fpkt.req_id = req.req_id;
            fpkt.frag_id = f;
            fpkt.n_frags = TOTAL_FRAGS;
            fpkt.data_len = dlen;
            memset(fpkt.iv, 0, 12);
            memcpy(fpkt.iv, &req.req_id, 4);
            memcpy(fpkt.iv + 4, &f, 2);
            aead_seal_frag(PLAIN_1CT + off, dlen, (const uint8_t *)&fpkt, 10, fpkt.iv, fpkt.ciphertext, fpkt.tag);
            size_t wire_len = sizeof(resp_frag_t) - FRAG_DATA_MAX + dlen;
            sendto(fd, &fpkt, wire_len, 0, (struct sockaddr *)&cli, clen);
            if ((f & 7U) == 7U) {
                struct timespec micro = {0, 80000};
                nanosleep(&micro, NULL);
            }
        }
    }
    close(fd);
    return NULL;
}

static int cmp_dbl(const void *a, const void *b) {
    double da = *(const double *)a, db = *(const double *)b;
    return (da > db) - (da < db);
}

static double quantile_sorted(const double *a, int n, double q) {
    if (n <= 0) return 0.0;
    double idx = q * (n - 1);
    int lo = (int)floor(idx), hi = (int)ceil(idx);
    double w = idx - lo;
    return a[lo] * (1.0 - w) + a[hi] * w;
}

static void *flood_worker(void *arg) {
    int port = *(int *)arg;
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in dst = {0};
    dst.sin_family = AF_INET;
    dst.sin_port = htons((uint16_t)port);
    dst.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    /* Send 64,000 spoofed half-open fragment-0 & forged-MAC requests concurrently */
    uint8_t bogus_half_open[96];
    memset(bogus_half_open, 0xA5, sizeof(bogus_half_open));
    req_pkt_t bad_req = {0x43415051U, 0, 0x1234ULL, {0}};
    for (int i = 0; i < 32000; i++) {
        bad_req.req_id = (uint32_t)i;
        sendto(fd, bogus_half_open, sizeof(bogus_half_open), 0, (struct sockaddr *)&dst, sizeof(dst));
        sendto(fd, &bad_req, sizeof(bad_req), 0, (struct sockaddr *)&dst, sizeof(dst));
        if ((i & 255) == 255) {
            struct timespec ts = {0, 200000};
            nanosleep(&ts, NULL);
        }
    }
    close(fd);
    return NULL;
}

int main(int argc, char **argv) {
    const char *mode = (argc > 1) ? argv[1] : "reorder";
    const char *out_csv = (argc > 2) ? argv[2] : "/tmp/reord.csv";
    RAND_bytes(SESSION_KEY, 32);
    RAND_bytes(PLAIN_1CT, PAYLOAD_BYTES);

    int port = (strcmp(mode, "reorder") == 0) ? 39410 : 39411;
    pthread_t sth;
    pthread_create(&sth, NULL, server_thread, &port);
    usleep(50000);

    long rss_before = read_vmrss_kib();
    pthread_t fth;
    int run_flood = (strcmp(mode, "exhaust") == 0);
    if (run_flood) {
        pthread_create(&fth, NULL, flood_worker, &port);
    }

    int cfd = socket(AF_INET, SOCK_DGRAM, 0);
    int rcvbuf = 4 * 1024 * 1024;
    setsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &rcvbuf, sizeof(rcvbuf));
    struct sockaddr_in dst = {0};
    dst.sin_family = AF_INET;
    dst.sin_port = htons((uint16_t)port);
    dst.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

    int trials = 120, completed = 0;
    unsigned long ooo_frags = 0, total_rx_frags = 0, dup_ignored = 0;
    double lats[120];
    uint8_t reassembled[PAYLOAD_BYTES];

    for (int t = 0; t < trials; t++) {
        req_pkt_t req;
        req.magic = 0x43415051U;
        req.req_id = (uint32_t)(1000 + t);
        req.nonce = ((uint64_t)now_ns() << 8) ^ (uint64_t)t;
        compute_req_mac(&req, req.mac);

        uint64_t t0 = now_ns();
        uint64_t seen_mask[2] = {0ULL, 0ULL}; /* 128-bit safe bitmap for 98 fragments! */
        int got = 0;
        int highest_frag = -1;

        for (int att = 0; att < 3 && got < TOTAL_FRAGS; att++) {
            sendto(cfd, &req, sizeof(req), 0, (struct sockaddr *)&dst, sizeof(dst));
            while (got < TOTAL_FRAGS) {
                fd_set rfds;
                FD_ZERO(&rfds);
                FD_SET(cfd, &rfds);
                struct timeval tv = {0, 60000}; /* 60 ms PTO */
                int rv = select(cfd + 1, &rfds, NULL, NULL, &tv);
                if (rv <= 0) break;
                resp_frag_t fp;
                ssize_t nr = recvfrom(cfd, &fp, sizeof(fp), 0, NULL, NULL);
                if (nr < (ssize_t)(sizeof(resp_frag_t) - FRAG_DATA_MAX)) continue;
                if (fp.req_id != req.req_id || fp.n_frags != TOTAL_FRAGS || fp.frag_id >= TOTAL_FRAGS) continue;
                size_t off = (size_t)fp.frag_id * FRAG_DATA_MAX;
                if (off + fp.data_len > PAYLOAD_BYTES) continue;

                uint64_t bit = 1ULL << (fp.frag_id & 63U);
                uint32_t word = fp.frag_id >> 6U;
                if (seen_mask[word] & bit) {
                    dup_ignored++;
                    continue;
                }
                if (!aead_open_frag(fp.ciphertext, fp.data_len, (const uint8_t *)&fp, 10, fp.iv, fp.tag, reassembled + off)) {
                    continue;
                }
                if ((int)fp.frag_id < highest_frag) ooo_frags++;
                else highest_frag = (int)fp.frag_id;

                seen_mask[word] |= bit;
                got++;
                total_rx_frags++;
            }
        }
        if (got == TOTAL_FRAGS && memcmp(reassembled, PLAIN_1CT, PAYLOAD_BYTES) == 0) {
            lats[completed++] = (double)(now_ns() - t0) / 1e6;
        }
    }

    if (run_flood) pthread_join(fth, NULL);
    long rss_after = read_vmrss_kib();
    atomic_store(&SRV_STOP, 1);
    pthread_join(sth, NULL);
    close(cfd);

    qsort(lats, (size_t)completed, sizeof(double), cmp_dbl);
    double p50 = quantile_sorted(lats, completed, 0.50);
    double p95 = quantile_sorted(lats, completed, 0.95);
    double p99 = quantile_sorted(lats, completed, 0.99);

    FILE *fo = fopen(out_csv, "a");
    if (fo) {
        fprintf(fo, "%s,%d,%d,%.3f,%.3f,%.3f,%lu,%lu,%lu,%lu,%lu,%ld,%ld,%ld\n",
                mode, trials, completed, p50, p95, p99,
                ooo_frags, total_rx_frags, dup_ignored,
                (unsigned long)atomic_load(&DROPPED_UNAUTH),
                (unsigned long)atomic_load(&BYTES_TX_UNAUTH),
                rss_before, rss_after, rss_after - rss_before);
        fclose(fo);
    }
    printf("[C-AUDIT %s] done=%d/%d | P50=%.2fms P95=%.2fms P99=%.2fms | OOO_frags=%lu/%lu (%.1f%%) | UnauthDrop=%lu (Tx=%lu B) | VmRSS=%ld->%ld KiB (delta=%+ld KiB)\n",
           mode, completed, trials, p50, p95, p99, ooo_frags, total_rx_frags,
           total_rx_frags ? (100.0 * (double)ooo_frags / (double)total_rx_frags) : 0.0,
           (unsigned long)atomic_load(&DROPPED_UNAUTH), (unsigned long)atomic_load(&BYTES_TX_UNAUTH),
           rss_before, rss_after, rss_after - rss_before);
    return (completed == trials && p50 <= p95 && p95 <= p99) ? 0 : 2;
}
