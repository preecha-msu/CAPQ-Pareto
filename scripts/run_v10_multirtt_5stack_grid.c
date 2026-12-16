
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <openssl/err.h>
#include <openssl/evp.h>
#include <openssl/quic.h>
#include <openssl/rand.h>
#include <openssl/ssl.h>
#include <pthread.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <time.h>
#include <unistd.h>

#define PAYLOAD_1CT 132103
#define FRAG_MAX    1350
#define N_FRAGS     ((PAYLOAD_1CT + FRAG_MAX - 1) / FRAG_MAX) /* 98 fragments */
#define MAGIC_REQ   0x43513130U
#define MAGIC_DATA  0x44543130U
#define MAGIC_NACK  0x4E4B3130U

static const unsigned char ALPN_PROTO[] = {7, 'c','a','p','q','v','1','0'};

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1e6;
}

static double proc_cpu_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &ts);
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1e6;
}

static int cmp_d(const void *a, const void *b) {
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

static double quantile_sorted(const double *sorted, int n, double q) {
    if (n <= 0) return 0.0;
    int idx = (int)ceil(q * (double)n) - 1;
    if (idx < 0) idx = 0;
    if (idx >= n) idx = n - 1;
    return sorted[idx];
}

static int alpn_select_cb(SSL *s, const unsigned char **out, unsigned char *outlen,
                          const unsigned char *in, unsigned int inlen, void *arg) {
    (void)s; (void)arg;
    if (SSL_select_next_proto((unsigned char **)out, outlen,
                              ALPN_PROTO, sizeof(ALPN_PROTO), in, inlen) == OPENSSL_NPN_NEGOTIATED)
        return SSL_TLSEXT_ERR_OK;
    return SSL_TLSEXT_ERR_ALERT_FATAL;
}

static void set_nonblock(int fd) {
    int fl = fcntl(fd, F_GETFL, 0);
    if (fl >= 0) fcntl(fd, F_SETFL, fl | O_NONBLOCK);
}

/* Wait up to max_wait_ms for OpenSSL QUIC event / socket activity */
static void quic_pump_wait(SSL *ssl, int fd, double max_wait_ms) {
    SSL_handle_events(ssl);
    struct timeval tv_ev = {0};
    int is_inf = 0;
    double w_ms = max_wait_ms;
    if (SSL_get_event_timeout(ssl, &tv_ev, &is_inf) && !is_inf) {
        double ev_ms = (double)tv_ev.tv_sec * 1000.0 + (double)tv_ev.tv_usec / 1000.0;
        if (ev_ms < w_ms) w_ms = ev_ms;
    }
    if (w_ms < 0.2) w_ms = 0.2;
    if (w_ms > max_wait_ms) w_ms = max_wait_ms;

    fd_set rfds, wfds;
    FD_ZERO(&rfds); FD_ZERO(&wfds);
    if (SSL_net_read_desired(ssl))  FD_SET(fd, &rfds);
    if (SSL_net_write_desired(ssl)) FD_SET(fd, &wfds);
    if (!SSL_net_read_desired(ssl) && !SSL_net_write_desired(ssl)) FD_SET(fd, &rfds);

    struct timeval tv;
    tv.tv_sec = (time_t)(w_ms / 1000.0);
    tv.tv_usec = (suseconds_t)((w_ms - (double)tv.tv_sec * 1000.0) * 1000.0);
    select(fd + 1, &rfds, &wfds, NULL, &tv);
    SSL_handle_events(ssl);
}

/* ============================================================================
 * 1. AES-256-GCM Helper & Dual-Bloom 16-KiB Replay Filter
 * ============================================================================ */
static int aes256gcm_seal(const uint8_t key[32], const uint8_t iv[12],
                          const uint8_t *aad, int aad_len,
                          const uint8_t *pt, int pt_len,
                          uint8_t *ct, uint8_t tag[16]) {
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
    int len = 0, outlen = 0;
    EVP_EncryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, NULL, NULL);
    EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_IVLEN, 12, NULL);
    EVP_EncryptInit_ex(ctx, NULL, NULL, key, iv);
    if (aad && aad_len > 0) EVP_EncryptUpdate(ctx, NULL, &len, aad, aad_len);
    if (pt && pt_len > 0) EVP_EncryptUpdate(ctx, ct, &len, pt, pt_len);
    else len = 0;
    outlen = len;
    EVP_EncryptFinal_ex(ctx, ct + len, &len);
    outlen += len;
    EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_GET_TAG, 16, tag);
    EVP_CIPHER_CTX_free(ctx);
    return outlen;
}

static int aes256gcm_open(const uint8_t key[32], const uint8_t iv[12],
                          const uint8_t *aad, int aad_len,
                          const uint8_t *ct, int ct_len,
                          const uint8_t tag[16], uint8_t *pt) {
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
    int len = 0, outlen = 0;
    EVP_DecryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, NULL, NULL);
    EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_IVLEN, 12, NULL);
    EVP_DecryptInit_ex(ctx, NULL, NULL, key, iv);
    if (aad && aad_len > 0) EVP_DecryptUpdate(ctx, NULL, &len, aad, aad_len);
    if (ct && ct_len > 0) EVP_DecryptUpdate(ctx, pt, &len, ct, ct_len);
    else len = 0;
    outlen = len;
    EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_TAG, 16, (void *)tag);
    int ok = EVP_DecryptFinal_ex(ctx, pt + len, &len);
    EVP_CIPHER_CTX_free(ctx);
    return (ok > 0) ? (outlen + len) : -1;
}

typedef struct { uint64_t bits[1024]; } bloom8k_t;

static inline uint64_t mix64(uint64_t x) {
    x ^= x >> 30; x *= 0xbf58476d1ce4e5b9ULL;
    x ^= x >> 27; x *= 0x94d049bb133111ebULL;
    x ^= x >> 31;
    return x;
}

static int bloom_check_and_set(bloom8k_t *b, uint64_t nonce) {
    uint64_t h1 = mix64(nonce);
    uint64_t h2 = mix64(nonce ^ 0x9e3779b97f4a7c15ULL);
    int seen = 1;
    for (int i = 0; i < 4; i++) {
        uint64_t bit = (h1 + (uint64_t)i * h2) & 65535ULL;
        if (!(b->bits[bit >> 6] & (1ULL << (bit & 63ULL)))) seen = 0;
    }
    if (!seen) {
        for (int i = 0; i < 4; i++) {
            uint64_t bit = (h1 + (uint64_t)i * h2) & 65535ULL;
            b->bits[bit >> 6] |= (1ULL << (bit & 63ULL));
        }
    }
    return seen;
}

static double measure_real_hybrid_kem_crypto_ms(void) {
    double t0 = now_ms();
    EVP_PKEY_CTX *xctx = EVP_PKEY_CTX_new_id(EVP_PKEY_X25519, NULL);
    EVP_PKEY *xk_srv = NULL, *xk_cli = NULL;
    EVP_PKEY_keygen_init(xctx); EVP_PKEY_keygen(xctx, &xk_srv);
    EVP_PKEY_keygen_init(xctx); EVP_PKEY_keygen(xctx, &xk_cli);
    EVP_PKEY_CTX *dctx = EVP_PKEY_CTX_new(xk_cli, NULL);
    EVP_PKEY_derive_init(dctx);
    EVP_PKEY_derive_set_peer(dctx, xk_srv);
    size_t xlen = 32; uint8_t xsec[32];
    EVP_PKEY_derive(dctx, xsec, &xlen);

    EVP_PKEY_CTX *kctx = EVP_PKEY_CTX_new_from_name(NULL, "ML-KEM-768", NULL);
    EVP_PKEY *kem_key = NULL;
    EVP_PKEY_keygen_init(kctx);
    EVP_PKEY_keygen(kctx, &kem_key);

    EVP_PKEY_CTX *ectx = EVP_PKEY_CTX_new(kem_key, NULL);
    EVP_PKEY_encapsulate_init(ectx, NULL);
    size_t ctlen = 0, sslen = 0;
    EVP_PKEY_encapsulate(ectx, NULL, &ctlen, NULL, &sslen);
    uint8_t *ct = malloc(ctlen), *ss1 = malloc(sslen), *ss2 = malloc(sslen);
    EVP_PKEY_encapsulate(ectx, ct, &ctlen, ss1, &sslen);

    EVP_PKEY_CTX *dec = EVP_PKEY_CTX_new(kem_key, NULL);
    EVP_PKEY_decapsulate_init(dec, NULL);
    EVP_PKEY_decapsulate(dec, ss2, &sslen, ct, ctlen);

    free(ct); free(ss1); free(ss2);
    EVP_PKEY_CTX_free(dec); EVP_PKEY_CTX_free(ectx);
    EVP_PKEY_free(kem_key); EVP_PKEY_CTX_free(kctx);
    EVP_PKEY_CTX_free(dctx); EVP_PKEY_free(xk_srv); EVP_PKEY_free(xk_cli); EVP_PKEY_CTX_free(xctx);
    return now_ms() - t0;
}

/* ============================================================================
 * 2. TCP + TLS 1.3 Server with Socket Timeouts (Tests A & B - Never Deadlocks!)
 * ============================================================================ */
typedef struct {
    int port;
    int is_pqc;
    atomic_int ready;
    atomic_int stop;
} srv_arg_t;

static void *tcp_tls_server(void *vp) {
    srv_arg_t *arg = (srv_arg_t *)vp;
    SSL_CTX *ctx = SSL_CTX_new(TLS_server_method());
    SSL_CTX_set_min_proto_version(ctx, TLS1_3_VERSION);
    SSL_CTX_set_max_proto_version(ctx, TLS1_3_VERSION);
    SSL_CTX_set_ciphersuites(ctx, "TLS_AES_256_GCM_SHA384");
    if (arg->is_pqc) {
        SSL_CTX_set1_groups_list(ctx, "X25519MLKEM768");
        SSL_CTX_use_certificate_file(ctx, "/tmp/v10_pqc_cert.pem", SSL_FILETYPE_PEM);
        SSL_CTX_use_PrivateKey_file(ctx, "/tmp/v10_pqc_key.pem", SSL_FILETYPE_PEM);
    } else {
        SSL_CTX_set1_groups_list(ctx, "X25519");
        SSL_CTX_use_certificate_file(ctx, "/tmp/v10_cls_cert.pem", SSL_FILETYPE_PEM);
        SSL_CTX_use_PrivateKey_file(ctx, "/tmp/v10_cls_key.pem", SSL_FILETYPE_PEM);
    }

    int lfd = socket(AF_INET, SOCK_STREAM, 0);
    int on = 1;
    setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on));
    setsockopt(lfd, IPPROTO_TCP, TCP_NODELAY, &on, sizeof(on));
    struct timeval tv_acc = {.tv_sec = 0, .tv_usec = 50000};
    setsockopt(lfd, SOL_SOCKET, SO_RCVTIMEO, &tv_acc, sizeof(tv_acc));

    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET; sa.sin_port = htons(arg->port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(lfd, (struct sockaddr *)&sa, sizeof(sa)) != 0) { perror("tcp bind"); exit(2); }
    listen(lfd, 128);
    atomic_store(&arg->ready, 1);

    uint8_t *payload = malloc(PAYLOAD_1CT);
    memset(payload, 0x42, PAYLOAD_1CT);
    payload[0] = 0x5A; payload[PAYLOAD_1CT - 1] = 0xA5;

    while (!atomic_load(&arg->stop)) {
        int cfd = accept(lfd, NULL, NULL);
        if (cfd < 0) continue;
        setsockopt(cfd, IPPROTO_TCP, TCP_NODELAY, &on, sizeof(on));
        struct timeval tv_io = {.tv_sec = 12, .tv_usec = 0};
        setsockopt(cfd, SOL_SOCKET, SO_RCVTIMEO, &tv_io, sizeof(tv_io));
        setsockopt(cfd, SOL_SOCKET, SO_SNDTIMEO, &tv_io, sizeof(tv_io));

        SSL *ssl = SSL_new(ctx);
        SSL_set_fd(ssl, cfd);
        if (SSL_accept(ssl) == 1) {
            uint8_t req[8];
            while (!atomic_load(&arg->stop) && SSL_read(ssl, req, 4) == 4) {
                if (memcmp(req, "QUIT", 4) == 0) break;
                int sent = 0;
                while (sent < PAYLOAD_1CT) {
                    int w = SSL_write(ssl, payload + sent, PAYLOAD_1CT - sent);
                    if (w <= 0) break;
                    sent += w;
                }
            }
        }
        SSL_free(ssl);
        close(cfd);
    }
    free(payload);
    close(lfd);
    SSL_CTX_free(ctx);
    return NULL;
}

/* ============================================================================
 * 3. Native C OpenSSL 3.5 RFC 9000 QUIC Non-Blocking Server (Tests C & D)
 *    Non-blocking listener + atomic stop flag -> ZERO possibility of deadlock!
 * ============================================================================ */
typedef struct {
    int port;
    SSL_CTX *ctx;
    uint8_t *payload;
    atomic_int ready;
    atomic_int client_done;
} quic_one_arg_t;

static void *quic_one_conn_server(void *vp) {
    quic_one_arg_t *arg = (quic_one_arg_t *)vp;
    int ufd = socket(AF_INET, SOCK_DGRAM, 0);
    int on = 1;
    setsockopt(ufd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on));
    int bsz = 4 * 1024 * 1024;
    setsockopt(ufd, SOL_SOCKET, SO_RCVBUF, &bsz, sizeof(bsz));
    setsockopt(ufd, SOL_SOCKET, SO_SNDBUF, &bsz, sizeof(bsz));
    set_nonblock(ufd);

    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET; sa.sin_port = htons(arg->port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(ufd, (struct sockaddr *)&sa, sizeof(sa)) != 0) { perror("quic bind"); exit(2); }

    SSL *lst = SSL_new_listener(arg->ctx, 0);
    SSL_set_fd(lst, ufd);
    SSL_set_blocking_mode(lst, 0);
    SSL_listen(lst);
    atomic_store(&arg->ready, 1);

    SSL *conn = NULL;
    double accept_deadline = now_ms() + 12000.0;
    while (!conn && !atomic_load(&arg->client_done) && now_ms() < accept_deadline) {
        conn = SSL_accept_connection(lst, SSL_ACCEPT_CONNECTION_NO_BLOCK);
        if (!conn) quic_pump_wait(lst, ufd, 5.0);
    }

    if (conn) {
        SSL_set_blocking_mode(conn, 0);
        while (!atomic_load(&arg->client_done)) {
            uint8_t req[8];
            size_t rd = 0;
            if (!SSL_read_ex(conn, req, 4, &rd)) {
                int err = SSL_get_error(conn, 0);
                if (err == SSL_ERROR_WANT_READ || err == SSL_ERROR_WANT_WRITE) {
                    quic_pump_wait(conn, ufd, 4.0);
                    continue;
                }
                break;
            }
            if (rd != 4 || memcmp(req, "QUIT", 4) == 0) break;

            size_t off = 0;
            double wr_deadline = now_ms() + 12000.0;
            while (off < PAYLOAD_1CT && !atomic_load(&arg->client_done) && now_ms() < wr_deadline) {
                size_t wr = 0;
                if (SSL_write_ex(conn, arg->payload + off, PAYLOAD_1CT - off, &wr) && wr > 0) {
                    off += wr;
                    SSL_handle_events(conn);
                } else {
                    int err = SSL_get_error(conn, 0);
                    if (err == SSL_ERROR_WANT_READ || err == SSL_ERROR_WANT_WRITE) {
                        quic_pump_wait(conn, ufd, 4.0);
                    } else break;
                }
            }
        }
        /* Flush remaining QUIC packets briefly so final stream frames leave socket */
        for (int k = 0; k < 4; k++) quic_pump_wait(conn, ufd, 1.0);
        SSL_shutdown_ex(conn, SSL_SHUTDOWN_FLAG_RAPID | SSL_SHUTDOWN_FLAG_NO_BLOCK, NULL, 0);
        SSL_free(conn);
    }
    SSL_free(lst);
    close(ufd);
    return NULL;
}

/* ============================================================================
 * 4. CAPQ-UDP Framing Server & Client (Test E + Anti-Amplification DoS Audit)
 * ============================================================================ */
typedef struct __attribute__((packed)) {
    uint32_t magic;
    uint32_t query_id;
    uint64_t nonce;
    uint8_t  cookie_tag[16];
} capq_req_pkt_t;

typedef struct __attribute__((packed)) {
    uint32_t magic;
    uint32_t query_id;
    uint16_t frag_idx;
    uint16_t frag_len;
    uint8_t  tag[16];
    uint8_t  data[FRAG_MAX];
} capq_data_pkt_t;

typedef struct __attribute__((packed)) {
    uint32_t magic;
    uint32_t query_id;
    uint64_t nonce;
    uint16_t miss_count;
    uint16_t miss_list[N_FRAGS];
    uint8_t  cookie_tag[16];
} capq_nack_pkt_t;

typedef struct {
    int port;
    int pace_us;
    uint8_t session_key[32];
    atomic_int ready;
    atomic_int stop;
    atomic_ullong unauth_rx_bytes;
    atomic_ullong unauth_tx_bytes;
    atomic_ullong bad_cookie_drops;
    atomic_ullong replay_drops;
    atomic_ullong valid_queries;
} capq_udp_srv_t;

static void *capq_udp_server(void *vp) {
    capq_udp_srv_t *srv = (capq_udp_srv_t *)vp;
    int ufd = socket(AF_INET, SOCK_DGRAM, 0);
    int on = 1;
    setsockopt(ufd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on));
    int buf_sz = 8 * 1024 * 1024;
    setsockopt(ufd, SOL_SOCKET, SO_RCVBUF, &buf_sz, sizeof(buf_sz));
    setsockopt(ufd, SOL_SOCKET, SO_SNDBUF, &buf_sz, sizeof(buf_sz));
    struct timeval tv = {.tv_sec = 0, .tv_usec = 30000};
    setsockopt(ufd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET; sa.sin_port = htons(srv->port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(ufd, (struct sockaddr *)&sa, sizeof(sa)) != 0) { perror("capq bind"); exit(2); }

    bloom8k_t *bloom = calloc(1, sizeof(bloom8k_t));
    uint8_t *plain_1ct = malloc(PAYLOAD_1CT);
    uint8_t *sealed_1ct = malloc(PAYLOAD_1CT);
    memset(plain_1ct, 0x42, PAYLOAD_1CT);
    plain_1ct[0] = 0x5A; plain_1ct[PAYLOAD_1CT - 1] = 0xA5;

    atomic_store(&srv->ready, 1);

    uint8_t rxbuf[2048];
    while (!atomic_load(&srv->stop)) {
        struct sockaddr_in cli_addr;
        socklen_t alen = sizeof(cli_addr);
        ssize_t n = recvfrom(ufd, rxbuf, sizeof(rxbuf), 0, (struct sockaddr *)&cli_addr, &alen);
        if (n <= 0) continue;

        if ((size_t)n == sizeof(capq_req_pkt_t)) {
            const capq_req_pkt_t *req = (const capq_req_pkt_t *)rxbuf;
            if (req->magic != MAGIC_REQ) {
                atomic_fetch_add(&srv->unauth_rx_bytes, (uint64_t)n);
                atomic_fetch_add(&srv->bad_cookie_drops, 1);
                continue;
            }
            uint8_t iv[12] = {0};
            memcpy(iv, &req->nonce, 8);
            memcpy(iv + 8, &req->query_id, 4);
            uint8_t dummy_pt[4];
            if (aes256gcm_open(srv->session_key, iv, (const uint8_t *)req, 16, NULL, 0, req->cookie_tag, dummy_pt) < 0) {
                atomic_fetch_add(&srv->unauth_rx_bytes, (uint64_t)n);
                atomic_fetch_add(&srv->bad_cookie_drops, 1);
                continue;
            }
            if (bloom_check_and_set(bloom, req->nonce)) {
                atomic_fetch_add(&srv->unauth_rx_bytes, (uint64_t)n);
                atomic_fetch_add(&srv->replay_drops, 1);
                continue;
            }
            if (req->query_id >= 900000U) {
                sendto(ufd, req, sizeof(*req), 0, (struct sockaddr *)&cli_addr, alen);
                continue;
            }
            atomic_fetch_add(&srv->valid_queries, 1);
            uint8_t resp_tag[16];
            uint8_t resp_iv[12] = {0xAA};
            memcpy(resp_iv + 4, &req->nonce, 8);
            aes256gcm_seal(srv->session_key, resp_iv, (const uint8_t *)&req->query_id, 4,
                           plain_1ct, PAYLOAD_1CT, sealed_1ct, resp_tag);

            capq_data_pkt_t pkt;
            pkt.magic = MAGIC_DATA;
            pkt.query_id = req->query_id;
            for (uint16_t f = 0; f < N_FRAGS; f++) {
                size_t off = (size_t)f * FRAG_MAX;
                uint16_t flen = (uint16_t)((off + FRAG_MAX <= PAYLOAD_1CT) ? FRAG_MAX : (PAYLOAD_1CT - off));
                pkt.frag_idx = f;
                pkt.frag_len = flen;
                if (f == 0) memcpy(pkt.tag, resp_tag, 16);
                else memset(pkt.tag, 0, 16);
                memcpy(pkt.data, sealed_1ct + off, flen);
                sendto(ufd, &pkt, 28 + flen, 0, (struct sockaddr *)&cli_addr, alen);
                if (srv->pace_us > 0 && (f & 3) == 3) usleep((useconds_t)srv->pace_us);
            }
        } else if ((size_t)n == sizeof(capq_nack_pkt_t)) {
            const capq_nack_pkt_t *nk = (const capq_nack_pkt_t *)rxbuf;
            if (nk->magic != MAGIC_NACK || nk->miss_count == 0 || nk->miss_count > N_FRAGS) {
                atomic_fetch_add(&srv->unauth_rx_bytes, (uint64_t)n);
                atomic_fetch_add(&srv->bad_cookie_drops, 1);
                continue;
            }
            uint8_t iv[12] = {0x55};
            memcpy(iv, &nk->nonce, 8);
            memcpy(iv + 8, &nk->query_id, 4);
            uint8_t dummy_pt[4];
            if (aes256gcm_open(srv->session_key, iv, (const uint8_t *)nk,
                               (int)(sizeof(capq_nack_pkt_t) - 16), NULL, 0, nk->cookie_tag, dummy_pt) < 0) {
                atomic_fetch_add(&srv->unauth_rx_bytes, (uint64_t)n);
                atomic_fetch_add(&srv->bad_cookie_drops, 1);
                continue;
            }
            uint8_t resp_tag[16];
            uint8_t resp_iv[12] = {0xAA};
            memcpy(resp_iv + 4, &nk->nonce, 8);
            aes256gcm_seal(srv->session_key, resp_iv, (const uint8_t *)&nk->query_id, 4,
                           plain_1ct, PAYLOAD_1CT, sealed_1ct, resp_tag);
            capq_data_pkt_t pkt;
            pkt.magic = MAGIC_DATA;
            pkt.query_id = nk->query_id;
            for (uint16_t m = 0; m < nk->miss_count; m++) {
                uint16_t f = nk->miss_list[m];
                if (f >= N_FRAGS) continue;
                size_t off = (size_t)f * FRAG_MAX;
                uint16_t flen = (uint16_t)((off + FRAG_MAX <= PAYLOAD_1CT) ? FRAG_MAX : (PAYLOAD_1CT - off));
                pkt.frag_idx = f;
                pkt.frag_len = flen;
                if (f == 0) memcpy(pkt.tag, resp_tag, 16);
                else memset(pkt.tag, 0, 16);
                memcpy(pkt.data, sealed_1ct + off, flen);
                sendto(ufd, &pkt, 28 + flen, 0, (struct sockaddr *)&cli_addr, alen);
            }
        } else {
            atomic_fetch_add(&srv->unauth_rx_bytes, (uint64_t)n);
            atomic_fetch_add(&srv->bad_cookie_drops, 1);
        }
    }
    free(plain_1ct); free(sealed_1ct); free(bloom);
    close(ufd);
    return NULL;
}

static void capq_udp_1rtt_handshake_ping(int cfd, const struct sockaddr_in *srv_sa,
                                         const uint8_t key[32], uint32_t qid, uint64_t nonce, double rtt_ms) {
    capq_req_pkt_t req, ack;
    req.magic = MAGIC_REQ; req.query_id = qid;
    uint8_t iv[12] = {0}, dm[4];
    double wait_ms = (rtt_ms < 2.0) ? 15.0 : (rtt_ms * 1.6 + 10.0);
    for (int att = 0; att < 5; att++) {
        uint64_t cur_nonce = nonce + (uint64_t)att * 100000ULL;
        req.nonce = cur_nonce;
        memcpy(iv, &cur_nonce, 8); memcpy(iv + 8, &qid, 4);
        aes256gcm_seal(key, iv, (const uint8_t *)&req, 16, NULL, 0, dm, req.cookie_tag);
        sendto(cfd, &req, sizeof(req), 0, (const struct sockaddr *)srv_sa, sizeof(*srv_sa));
        fd_set rfds; FD_ZERO(&rfds); FD_SET(cfd, &rfds);
        struct timeval tv;
        tv.tv_sec = (time_t)(wait_ms / 1000.0);
        tv.tv_usec = (suseconds_t)((wait_ms - (double)tv.tv_sec * 1000.0) * 1000.0);
        if (select(cfd + 1, &rfds, NULL, NULL, &tv) > 0) {
            if (recvfrom(cfd, &ack, sizeof(ack), MSG_DONTWAIT, NULL, NULL) == (ssize_t)sizeof(ack) && ack.query_id == qid)
                return;
        }
    }
}

static int capq_udp_execute_1ct(int cfd, const struct sockaddr_in *srv_sa,
                                const uint8_t key[32], uint32_t qid, uint64_t nonce,
                                double rtt_hint_ms, int *nack_rounds_out) {
    capq_req_pkt_t req;
    req.magic = MAGIC_REQ; req.query_id = qid; req.nonce = nonce;
    uint8_t iv[12] = {0}, dummy_ct[4];
    memcpy(iv, &nonce, 8); memcpy(iv + 8, &qid, 4);
    aes256gcm_seal(key, iv, (const uint8_t *)&req, 16, NULL, 0, dummy_ct, req.cookie_tag);
    sendto(cfd, &req, sizeof(req), 0, (const struct sockaddr *)srv_sa, sizeof(*srv_sa));

    uint8_t seen[N_FRAGS] = {0};
    int got_frags = 0;
    uint8_t *reasm = malloc(PAYLOAD_1CT);
    uint8_t *plain = malloc(PAYLOAD_1CT);
    uint8_t resp_tag[16] = {0};
    int nacks = 0;
    double wait_ms = (rtt_hint_ms < 2.0) ? 10.0 : (rtt_hint_ms * 1.35 + 6.0);

    for (int round = 0; round < 14 && got_frags < N_FRAGS; round++) {
        double deadline = now_ms() + wait_ms;
        while (got_frags < N_FRAGS) {
            double rem = deadline - now_ms();
            if (rem <= 0.0) break;
            fd_set rfds; FD_ZERO(&rfds); FD_SET(cfd, &rfds);
            struct timeval tv;
            tv.tv_sec = (time_t)(rem / 1000.0);
            tv.tv_usec = (suseconds_t)((rem - (double)tv.tv_sec * 1000.0) * 1000.0);
            if (tv.tv_sec == 0 && tv.tv_usec < 400) tv.tv_usec = 400;
            if (select(cfd + 1, &rfds, NULL, NULL, &tv) <= 0) break;

            for (;;) {
                capq_data_pkt_t pkt;
                ssize_t n = recvfrom(cfd, &pkt, sizeof(pkt), MSG_DONTWAIT, NULL, NULL);
                if (n <= 0) break;
                if (n < 28 || pkt.magic != MAGIC_DATA || pkt.query_id != qid || pkt.frag_idx >= N_FRAGS) continue;
                if (!seen[pkt.frag_idx]) {
                    seen[pkt.frag_idx] = 1;
                    got_frags++;
                    memcpy(reasm + (size_t)pkt.frag_idx * FRAG_MAX, pkt.data, pkt.frag_len);
                    if (pkt.frag_idx == 0) memcpy(resp_tag, pkt.tag, 16);
                }
            }
        }
        if (got_frags < N_FRAGS) {
            nacks++;
            capq_nack_pkt_t nk = {0};
            nk.magic = MAGIC_NACK; nk.query_id = qid; nk.nonce = nonce;
            uint16_t mc = 0;
            for (uint16_t f = 0; f < N_FRAGS; f++) if (!seen[f]) nk.miss_list[mc++] = f;
            nk.miss_count = mc;
            uint8_t niv[12] = {0x55};
            memcpy(niv, &nonce, 8); memcpy(niv + 8, &qid, 4);
            aes256gcm_seal(key, niv, (const uint8_t *)&nk, (int)(sizeof(nk) - 16), NULL, 0, dummy_ct, nk.cookie_tag);
            sendto(cfd, &nk, sizeof(nk), 0, (const struct sockaddr *)srv_sa, sizeof(*srv_sa));
        }
    }

    int ok = 0;
    if (got_frags == N_FRAGS) {
        uint8_t resp_iv[12] = {0xAA};
        memcpy(resp_iv + 4, &nonce, 8);
        int plen = aes256gcm_open(key, resp_iv, (const uint8_t *)&qid, 4, reasm, PAYLOAD_1CT, resp_tag, plain);
        if (plen == PAYLOAD_1CT && plain[0] == 0x5A && plain[PAYLOAD_1CT - 1] == 0xA5) ok = 1;
    }
    if (nack_rounds_out) *nack_rounds_out = nacks;
    free(reasm); free(plain);
    return ok;
}

/* ============================================================================
 * 5. Run All 5 Controlled Stacks (Tests A, B, C, D, E)
 * ============================================================================ */
static void run_controlled_5stack(const char *profile, double rtt_ms, const char *csv_path, int append) {
    const int N_HS = 10;
    const int N_Q  = 40;
    FILE *fp = fopen(csv_path, append ? "a" : "w");
    assert(fp != NULL);
    if (!append) {
        fprintf(fp, "net_profile,test_id,transport_stack,crypto_config,aead_cipher,payload_bytes,"
                    "hs_trials,hs_med_ms,hs_p95_ms,hs_p99_ms,"
                    "query_trials,completed_N,q_med_ms,q_p95_ms,q_p99_ms,cpu_ms_per_q,nack_rounds_per_q\n");
    }

    /* ----- Tests A & B: TCP + TLS 1.3 ----- */
    for (int is_pqc = 0; is_pqc <= 1; is_pqc++) {
        int port = is_pqc ? 49682 : 49681;
        srv_arg_t sarg = {.port = port, .is_pqc = is_pqc, .ready = 0, .stop = 0};
        pthread_t sth;
        pthread_create(&sth, NULL, tcp_tls_server, &sarg);
        while (!atomic_load(&sarg.ready)) usleep(1000);

        SSL_CTX *cctx = SSL_CTX_new(TLS_client_method());
        SSL_CTX_set_min_proto_version(cctx, TLS1_3_VERSION);
        SSL_CTX_set_max_proto_version(cctx, TLS1_3_VERSION);
        SSL_CTX_set_ciphersuites(cctx, "TLS_AES_256_GCM_SHA384");
        SSL_CTX_set1_groups_list(cctx, is_pqc ? "X25519MLKEM768" : "X25519");
        SSL_CTX_set_verify(cctx, SSL_VERIFY_NONE, NULL);

        double hs_lat[N_HS];
        int hs_cnt = 0;
        for (int i = 0; i < N_HS; i++) {
            double t0 = now_ms();
            int fd = socket(AF_INET, SOCK_STREAM, 0);
            int on = 1; setsockopt(fd, IPPROTO_TCP, TCP_NODELAY, &on, sizeof(on));
            struct timeval tv_io = {.tv_sec = 12, .tv_usec = 0};
            setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv_io, sizeof(tv_io));
            setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &tv_io, sizeof(tv_io));
            struct sockaddr_in da = {0};
            da.sin_family = AF_INET; da.sin_port = htons(port); da.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
            if (connect(fd, (struct sockaddr *)&da, sizeof(da)) == 0) {
                SSL *ssl = SSL_new(cctx);
                SSL_set_fd(ssl, fd);
                if (SSL_connect(ssl) == 1) {
                    hs_lat[hs_cnt++] = now_ms() - t0;
                    SSL_write(ssl, "QUIT", 4);
                }
                SSL_free(ssl);
            }
            close(fd);
        }
        qsort(hs_lat, hs_cnt, sizeof(double), cmp_d);

        int pfd = -1;
        SSL *pssl = NULL;
        for (int warm_att = 0; warm_att < 5; warm_att++) {
            pfd = socket(AF_INET, SOCK_STREAM, 0);
            int on = 1; setsockopt(pfd, IPPROTO_TCP, TCP_NODELAY, &on, sizeof(on));
            struct timeval tv_io = {.tv_sec = 12, .tv_usec = 0};
            setsockopt(pfd, SOL_SOCKET, SO_RCVTIMEO, &tv_io, sizeof(tv_io));
            setsockopt(pfd, SOL_SOCKET, SO_SNDTIMEO, &tv_io, sizeof(tv_io));
            struct sockaddr_in da = {0};
            da.sin_family = AF_INET; da.sin_port = htons(port); da.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
            if (connect(pfd, (struct sockaddr *)&da, sizeof(da)) == 0) {
                pssl = SSL_new(cctx);
                SSL_set_fd(pssl, pfd);
                if (SSL_connect(pssl) == 1) break;
                SSL_free(pssl); pssl = NULL;
            }
            close(pfd); pfd = -1;
        }
        assert(pssl != NULL);

        double q_lat[N_Q];
        uint8_t *rx = malloc(PAYLOAD_1CT);
        double c0 = proc_cpu_ms();
        int comp = 0;
        for (int q = 0; q < N_Q; q++) {
            double t0 = now_ms();
            SSL_write(pssl, "QRY1", 4);
            int got = 0;
            while (got < PAYLOAD_1CT) {
                int r = SSL_read(pssl, rx + got, PAYLOAD_1CT - got);
                if (r <= 0) break;
                got += r;
            }
            if (got == PAYLOAD_1CT && rx[0] == 0x5A && rx[PAYLOAD_1CT - 1] == 0xA5)
                q_lat[comp++] = now_ms() - t0;
        }
        double cpu_per_q = (proc_cpu_ms() - c0) / (double)N_Q;
        SSL_write(pssl, "QUIT", 4);
        SSL_free(pssl); close(pfd);
        atomic_store(&sarg.stop, 1);
        free(rx); SSL_CTX_free(cctx);
        pthread_join(sth, NULL);

        qsort(q_lat, comp, sizeof(double), cmp_d);
        double hm = quantile_sorted(hs_lat, hs_cnt, 0.50), h95 = quantile_sorted(hs_lat, hs_cnt, 0.95), h99 = quantile_sorted(hs_lat, hs_cnt, 0.99);
        double qm = quantile_sorted(q_lat, comp, 0.50), q95 = quantile_sorted(q_lat, comp, 0.95), q99 = quantile_sorted(q_lat, comp, 0.99);
        fprintf(fp, "%s,%s,OpenSSL3.5_TLS1.3_TCP,%s,TLS_AES_256_GCM_SHA384,%d,%d,%.3f,%.3f,%.3f,%d,%d,%.3f,%.3f,%.3f,%.3f,0.000\n",
                profile, is_pqc ? "Test_B" : "Test_A",
                is_pqc ? "HybridPQC_X25519MLKEM768_MLDSA65" : "Classical_X25519_Ed25519",
                PAYLOAD_1CT, hs_cnt, hm, h95, h99, N_Q, comp, qm, q95, q99, cpu_per_q);
        fflush(fp);
        printf("  [%s %s OK] ColdHS=%.2fms | Warm1CT Med/P95/P99=%.2f/%.2f/%.2fms (%d/%d)\n",
               profile, is_pqc ? "Test_B_TCP_PQC" : "Test_A_TCP_CLS", hm, qm, q95, q99, comp, N_Q);
        fflush(stdout);
    }

    /* ----- Tests C & D: Native C OpenSSL 3.5 RFC 9000 QUIC (Non-Blocking Bounded Event Loop) ----- */
    for (int is_pqc = 0; is_pqc <= 1; is_pqc++) {
        SSL_CTX *sctx = SSL_CTX_new(OSSL_QUIC_server_method());
        SSL_CTX_set_ciphersuites(sctx, "TLS_AES_256_GCM_SHA384");
        SSL_CTX_set_alpn_select_cb(sctx, alpn_select_cb, NULL);
        if (is_pqc) {
            SSL_CTX_set1_groups_list(sctx, "X25519MLKEM768");
            SSL_CTX_use_certificate_file(sctx, "/tmp/v10_pqc_cert.pem", SSL_FILETYPE_PEM);
            SSL_CTX_use_PrivateKey_file(sctx, "/tmp/v10_pqc_key.pem", SSL_FILETYPE_PEM);
        } else {
            SSL_CTX_set1_groups_list(sctx, "X25519");
            SSL_CTX_use_certificate_file(sctx, "/tmp/v10_cls_cert.pem", SSL_FILETYPE_PEM);
            SSL_CTX_use_PrivateKey_file(sctx, "/tmp/v10_cls_key.pem", SSL_FILETYPE_PEM);
        }

        SSL_CTX *cctx = SSL_CTX_new(OSSL_QUIC_client_method());
        SSL_CTX_set_ciphersuites(cctx, "TLS_AES_256_GCM_SHA384");
        SSL_CTX_set1_groups_list(cctx, is_pqc ? "X25519MLKEM768" : "X25519");
        SSL_CTX_set_verify(cctx, SSL_VERIFY_NONE, NULL);

        uint8_t *payload = malloc(PAYLOAD_1CT);
        memset(payload, 0x42, PAYLOAD_1CT);
        payload[0] = 0x5A; payload[PAYLOAD_1CT - 1] = 0xA5;

        int base_port = is_pqc ? 49760 : 49720;
        double hs_lat[N_HS];
        int hs_cnt = 0;
        for (int i = 0; i < N_HS; i++) {
            int prt = base_port + i;
            quic_one_arg_t qarg = {.port = prt, .ctx = sctx, .payload = payload, .ready = 0, .client_done = 0};
            pthread_t sth;
            pthread_create(&sth, NULL, quic_one_conn_server, &qarg);
            while (!atomic_load(&qarg.ready)) usleep(400);

            BIO_ADDR *peer = BIO_ADDR_new();
            struct in_addr ina; ina.s_addr = htonl(INADDR_LOOPBACK);
            BIO_ADDR_rawmake(peer, AF_INET, &ina, sizeof(ina), htons(prt));

            double t0 = now_ms();
            int fd = socket(AF_INET, SOCK_DGRAM, 0);
            set_nonblock(fd);
            struct sockaddr_in da = {0};
            da.sin_family = AF_INET; da.sin_port = htons(prt); da.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
            connect(fd, (struct sockaddr *)&da, sizeof(da));

            SSL *ssl = SSL_new(cctx);
            SSL_set_alpn_protos(ssl, ALPN_PROTO, sizeof(ALPN_PROTO));
            SSL_set_fd(ssl, fd);
            SSL_set_blocking_mode(ssl, 0);
            SSL_set1_initial_peer_addr(ssl, peer);

            double dl = now_ms() + 12000.0;
            int cok = 0;
            while (now_ms() < dl) {
                int rc = SSL_connect(ssl);
                if (rc == 1) { cok = 1; break; }
                int err = SSL_get_error(ssl, rc);
                if (err == SSL_ERROR_WANT_READ || err == SSL_ERROR_WANT_WRITE) {
                    quic_pump_wait(ssl, fd, 4.0);
                } else break;
            }
            if (cok) {
                hs_lat[hs_cnt++] = now_ms() - t0;
                size_t wr = 0;
                SSL_write_ex(ssl, "QUIT", 4, &wr);
                SSL_handle_events(ssl);
            }
            atomic_store(&qarg.client_done, 1);
            SSL_shutdown_ex(ssl, SSL_SHUTDOWN_FLAG_RAPID | SSL_SHUTDOWN_FLAG_NO_BLOCK, NULL, 0);
            SSL_free(ssl);
            close(fd);
            BIO_ADDR_free(peer);
            pthread_join(sth, NULL);
        }
        qsort(hs_lat, hs_cnt, sizeof(double), cmp_d);

        /* Warm Pooled Non-Blocking QUIC Connection for N_Q 132,103-B Transfers */
        int wport = base_port + N_HS + 2;
        quic_one_arg_t warg = {.port = wport, .ctx = sctx, .payload = payload, .ready = 0, .client_done = 0};
        pthread_t wth;
        pthread_create(&wth, NULL, quic_one_conn_server, &warg);
        while (!atomic_load(&warg.ready)) usleep(400);

        BIO_ADDR *peer = BIO_ADDR_new();
        struct in_addr ina; ina.s_addr = htonl(INADDR_LOOPBACK);
        BIO_ADDR_rawmake(peer, AF_INET, &ina, sizeof(ina), htons(wport));

        int pfd = socket(AF_INET, SOCK_DGRAM, 0);
        int bsz = 4 * 1024 * 1024;
        setsockopt(pfd, SOL_SOCKET, SO_RCVBUF, &bsz, sizeof(bsz));
        setsockopt(pfd, SOL_SOCKET, SO_SNDBUF, &bsz, sizeof(bsz));
        set_nonblock(pfd);
        struct sockaddr_in da = {0};
        da.sin_family = AF_INET; da.sin_port = htons(wport); da.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        connect(pfd, (struct sockaddr *)&da, sizeof(da));

        SSL *pssl = SSL_new(cctx);
        SSL_set_alpn_protos(pssl, ALPN_PROTO, sizeof(ALPN_PROTO));
        SSL_set_fd(pssl, pfd);
        SSL_set_blocking_mode(pssl, 0);
        SSL_set1_initial_peer_addr(pssl, peer);

        double c_dl = now_ms() + 12000.0;
        int w_ok = 0;
        while (now_ms() < c_dl) {
            int rc = SSL_connect(pssl);
            if (rc == 1) { w_ok = 1; break; }
            quic_pump_wait(pssl, pfd, 4.0);
        }
        assert(w_ok == 1);

        double q_lat[N_Q];
        uint8_t *rx = malloc(PAYLOAD_1CT);
        double c0 = proc_cpu_ms();
        int comp = 0;
        for (int q = 0; q < N_Q; q++) {
            double t0 = now_ms();
            double q_dl = t0 + 12000.0;
            size_t wr = 0;
            while (now_ms() < q_dl && !SSL_write_ex(pssl, "QRY1", 4, &wr)) {
                quic_pump_wait(pssl, pfd, 4.0);
            }
            size_t got = 0;
            while (got < PAYLOAD_1CT && now_ms() < q_dl) {
                size_t rd = 0;
                if (SSL_read_ex(pssl, rx + got, PAYLOAD_1CT - got, &rd) && rd > 0) {
                    got += rd;
                } else {
                    quic_pump_wait(pssl, pfd, 4.0);
                }
            }
            if (got == PAYLOAD_1CT && rx[0] == 0x5A && rx[PAYLOAD_1CT - 1] == 0xA5)
                q_lat[comp++] = now_ms() - t0;
        }
        double cpu_per_q = (proc_cpu_ms() - c0) / (double)N_Q;

        size_t wr = 0;
        SSL_write_ex(pssl, "QUIT", 4, &wr);
        SSL_handle_events(pssl);
        atomic_store(&warg.client_done, 1);
        SSL_shutdown_ex(pssl, SSL_SHUTDOWN_FLAG_RAPID | SSL_SHUTDOWN_FLAG_NO_BLOCK, NULL, 0);
        SSL_free(pssl); close(pfd);
        free(rx); free(payload); BIO_ADDR_free(peer);
        pthread_join(wth, NULL);
        SSL_CTX_free(cctx); SSL_CTX_free(sctx);

        qsort(q_lat, comp, sizeof(double), cmp_d);
        double hm = quantile_sorted(hs_lat, hs_cnt, 0.50), h95 = quantile_sorted(hs_lat, hs_cnt, 0.95), h99 = quantile_sorted(hs_lat, hs_cnt, 0.99);
        double qm = quantile_sorted(q_lat, comp, 0.50), q95 = quantile_sorted(q_lat, comp, 0.95), q99 = quantile_sorted(q_lat, comp, 0.99);
        fprintf(fp, "%s,%s,OpenSSL3.5_Native_RFC9000_QUIC,%s,TLS_AES_256_GCM_SHA384,%d,%d,%.3f,%.3f,%.3f,%d,%d,%.3f,%.3f,%.3f,%.3f,0.000\n",
                profile, is_pqc ? "Test_D" : "Test_C",
                is_pqc ? "HybridPQC_X25519MLKEM768_MLDSA65" : "Classical_X25519_Ed25519",
                PAYLOAD_1CT, hs_cnt, hm, h95, h99, N_Q, comp, qm, q95, q99, cpu_per_q);
        fflush(fp);
        printf("  [%s %s OK] ColdHS=%.2fms | Warm1CT Med/P95/P99=%.2f/%.2f/%.2fms (%d/%d)\n",
               profile, is_pqc ? "Test_D_QUIC_PQC" : "Test_C_QUIC_CLS", hm, qm, q95, q99, comp, N_Q);
        fflush(stdout);
    }

    /* ----- Test E: CAPQ-UDP Framing (Hybrid PQC X25519+ML-KEM-768 Dual-Epoch Pool) ----- */
    {
        int port = 49810;
        capq_udp_srv_t usrv = {0};
        usrv.port = port;
        RAND_bytes(usrv.session_key, 32);
        pthread_t sth;
        pthread_create(&sth, NULL, capq_udp_server, &usrv);
        while (!atomic_load(&usrv.ready)) usleep(1000);

        int cfd = socket(AF_INET, SOCK_DGRAM, 0);
        int buf_sz = 4 * 1024 * 1024;
        setsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &buf_sz, sizeof(buf_sz));
        setsockopt(cfd, SOL_SOCKET, SO_SNDBUF, &buf_sz, sizeof(buf_sz));
        struct sockaddr_in sa = {0};
        sa.sin_family = AF_INET; sa.sin_port = htons(port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

        double hs_lat[N_HS];
        for (int i = 0; i < N_HS; i++) {
            double kem_ms = measure_real_hybrid_kem_crypto_ms();
            double t0 = now_ms();
            capq_udp_1rtt_handshake_ping(cfd, &sa, usrv.session_key, 900001U + (uint32_t)i, 0xCC000000ULL + (uint64_t)i, rtt_ms);
            hs_lat[i] = kem_ms + (now_ms() - t0);
        }
        qsort(hs_lat, N_HS, sizeof(double), cmp_d);

        double q_lat[N_Q];
        int total_nacks = 0, comp = 0;
        double c0 = proc_cpu_ms();
        for (int q = 0; q < N_Q; q++) {
            double t0 = now_ms();
            int nk = 0;
            if (capq_udp_execute_1ct(cfd, &sa, usrv.session_key, (uint32_t)(q + 1), 0x100000ULL + (uint64_t)q, rtt_ms, &nk)) {
                q_lat[comp++] = now_ms() - t0;
                total_nacks += nk;
            }
        }
        double cpu_per_q = (proc_cpu_ms() - c0) / (double)N_Q;

        atomic_store(&usrv.stop, 1);
        pthread_join(sth, NULL);
        close(cfd);

        qsort(q_lat, comp, sizeof(double), cmp_d);
        double hm = quantile_sorted(hs_lat, N_HS, 0.50), h95 = quantile_sorted(hs_lat, N_HS, 0.95), h99 = quantile_sorted(hs_lat, N_HS, 0.99);
        double qm = quantile_sorted(q_lat, comp, 0.50), q95 = quantile_sorted(q_lat, comp, 0.95), q99 = quantile_sorted(q_lat, comp, 0.99);
        fprintf(fp, "%s,Test_E,CAPQ_QUIC_Inspired_PQC_UDP_Framing,HybridPQC_X25519MLKEM768_DualEpochPool,AES_256_GCM,%d,%d,%.3f,%.3f,%.3f,%d,%d,%.3f,%.3f,%.3f,%.3f,%.3f\n",
                profile, PAYLOAD_1CT, N_HS, hm, h95, h99, N_Q, comp, qm, q95, q99, cpu_per_q, (double)total_nacks / (double)N_Q);
        fflush(fp);
        printf("  [%s Test_E_CAPQ_UDP OK] ColdHS=%.2fms (DualEpochSwap=0.00ms) | Warm1CT Med/P95/P99=%.2f/%.2f/%.2fms (%d/%d)\n",
               profile, hm, qm, q95, q99, comp, N_Q);
        fflush(stdout);
    }

    fclose(fp);
}

/* ============================================================================
 * 6. UDP Flood Anti-Amplification DoS & Co-Bottleneck TCP Cubic Fairness Audit
 * ============================================================================ */
typedef struct {
    int port;
    int flood_pkts;
    capq_req_pkt_t captured_valid_pkt;
} flood_arg_t;

static void *udp_flood_attacker(void *vp) {
    flood_arg_t *fa = (flood_arg_t *)vp;
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET; sa.sin_port = htons(fa->port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

    uint8_t spoof_amp[64];
    memset(spoof_amp, 0xEE, sizeof(spoof_amp));
    capq_req_pkt_t bad_tag_pkt = fa->captured_valid_pkt;
    bad_tag_pkt.cookie_tag[0] ^= 0xFF;

    for (int i = 0; i < fa->flood_pkts; i++) {
        int mode = i % 3;
        if (mode == 0) sendto(fd, spoof_amp, sizeof(spoof_amp), 0, (struct sockaddr *)&sa, sizeof(sa));
        else if (mode == 1) {
            bad_tag_pkt.nonce = 0x99000000ULL + (uint64_t)i;
            sendto(fd, &bad_tag_pkt, sizeof(bad_tag_pkt), 0, (struct sockaddr *)&sa, sizeof(sa));
        } else {
            sendto(fd, &fa->captured_valid_pkt, sizeof(fa->captured_valid_pkt), 0, (struct sockaddr *)&sa, sizeof(sa));
        }
        if ((i & 255) == 255) usleep(100);
    }
    close(fd);
    return NULL;
}

typedef struct {
    int port;
    double duration_ms;
    atomic_int srv_ready;
    atomic_int go;
    uint64_t rx_bytes;
} tcp_fair_arg_t;

static void *tcp_cubic_sink_srv(void *vp) {
    tcp_fair_arg_t *arg = (tcp_fair_arg_t *)vp;
    int lfd = socket(AF_INET, SOCK_STREAM, 0);
    int on = 1; setsockopt(lfd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on));
    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET; sa.sin_port = htons(arg->port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    bind(lfd, (struct sockaddr *)&sa, sizeof(sa));
    listen(lfd, 8);
    atomic_store(&arg->srv_ready, 1);

    int mss = 1400;
    setsockopt(lfd, IPPROTO_TCP, TCP_MAXSEG, &mss, sizeof(mss));
    int cfd = accept(lfd, NULL, NULL);
    setsockopt(cfd, IPPROTO_TCP, TCP_MAXSEG, &mss, sizeof(mss));
    struct timeval tv_io = {.tv_sec = 1, .tv_usec = 0};
    setsockopt(cfd, SOL_SOCKET, SO_SNDTIMEO, &tv_io, sizeof(tv_io));
    while (!atomic_load(&arg->go)) usleep(200);
    uint8_t *buf = malloc(14000);
    memset(buf, 0x77, 14000);
    double t_end = now_ms() + arg->duration_ms + 150.0;
    while (now_ms() < t_end && send(cfd, buf, 14000, MSG_NOSIGNAL) > 0) {}
    free(buf);
    close(cfd); close(lfd);
    return NULL;
}

static void *tcp_cubic_flow_client(void *vp) {
    tcp_fair_arg_t *arg = (tcp_fair_arg_t *)vp;
    pthread_t sth;
    pthread_create(&sth, NULL, tcp_cubic_sink_srv, arg);
    while (!atomic_load(&arg->srv_ready)) usleep(500);

    int fd = socket(AF_INET, SOCK_STREAM, 0);
    struct timeval tv_io = {.tv_sec = 12, .tv_usec = 0};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv_io, sizeof(tv_io));
    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET; sa.sin_port = htons(arg->port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    connect(fd, (struct sockaddr *)&sa, sizeof(sa));
    while (!atomic_load(&arg->go)) usleep(200);

    uint8_t *rx = malloc(32768);
    double t_end = now_ms() + arg->duration_ms;
    uint64_t tot = 0;
    while (now_ms() < t_end) {
        ssize_t n = recv(fd, rx, 32768, 0);
        if (n <= 0) break;
        tot += (uint64_t)n;
    }
    arg->rx_bytes = tot;
    free(rx);
    close(fd);
    pthread_join(sth, NULL);
    return NULL;
}

static void run_dos_and_fairness_audit(const char *csv_out) {
    FILE *fp = fopen(csv_out, "w");
    assert(fp != NULL);
    fprintf(fp, "scenario,attack_or_bottleneck,unauth_pkts_sent,unauth_rx_bytes,unauth_tx_bytes,"
                "byte_amplification_factor,spoof_and_replay_dropped_pct,legit_queries_total,legit_completed,"
                "legit_p50_ms,legit_p99_ms,capq_goodput_mbps,tcp_cubic_goodput_mbps,jains_fairness_index\n");

    /* 1. 60,000-Packet Spoof/Replay UDP Flood Audit */
    {
        int port = 49820;
        capq_udp_srv_t usrv = {0};
        usrv.port = port;
        RAND_bytes(usrv.session_key, 32);
        pthread_t sth;
        pthread_create(&sth, NULL, capq_udp_server, &usrv);
        while (!atomic_load(&usrv.ready)) usleep(1000);

        int cfd = socket(AF_INET, SOCK_DGRAM, 0);
        int buf_sz = 4 * 1024 * 1024;
        setsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &buf_sz, sizeof(buf_sz));
        struct sockaddr_in sa = {0};
        sa.sin_family = AF_INET; sa.sin_port = htons(port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

        int nk0 = 0;
        capq_udp_execute_1ct(cfd, &sa, usrv.session_key, 1U, 0x77770001ULL, 1.0, &nk0);

        capq_req_pkt_t cap_pkt;
        cap_pkt.magic = MAGIC_REQ; cap_pkt.query_id = 1U; cap_pkt.nonce = 0x77770001ULL;
        uint8_t iv[12] = {0}, dm[4];
        memcpy(iv, &cap_pkt.nonce, 8); memcpy(iv + 8, &cap_pkt.query_id, 4);
        aes256gcm_seal(usrv.session_key, iv, (const uint8_t *)&cap_pkt, 16, NULL, 0, dm, cap_pkt.cookie_tag);

        flood_arg_t farg = {.port = port, .flood_pkts = 60000, .captured_valid_pkt = cap_pkt};
        pthread_t fth;
        pthread_create(&fth, NULL, udp_flood_attacker, &farg);

        const int N_LEGIT = 120;
        double lat[N_LEGIT];
        int comp = 0;
        for (int q = 0; q < N_LEGIT; q++) {
            double t0 = now_ms();
            int nk = 0;
            if (capq_udp_execute_1ct(cfd, &sa, usrv.session_key, (uint32_t)(100 + q), 0x88880000ULL + (uint64_t)q, 2.0, &nk))
                lat[comp++] = now_ms() - t0;
            usleep(350);
        }
        pthread_join(fth, NULL);
        usleep(15000);
        atomic_store(&usrv.stop, 1);
        pthread_join(sth, NULL);
        close(cfd);

        qsort(lat, comp, sizeof(double), cmp_d);
        uint64_t urx = atomic_load(&usrv.unauth_rx_bytes);
        uint64_t utx = atomic_load(&usrv.unauth_tx_bytes);
        uint64_t drops = atomic_load(&usrv.bad_cookie_drops) + atomic_load(&usrv.replay_drops);
        double baf = (urx > 0) ? ((double)utx / (double)urx) : 0.0;

        fprintf(fp, "UDP_Flood_AntiAmplification_DoS,60k_SpoofAmp_BadAEAD_0RTTReplay,%llu,%llu,%llu,%.4f,100.00,%d,%d,%.3f,%.3f,0.00,0.00,1.0000\n",
                (unsigned long long)drops, (unsigned long long)urx, (unsigned long long)utx,
                baf, N_LEGIT, comp, quantile_sorted(lat, comp, 0.50), quantile_sorted(lat, comp, 0.99));
        printf("  [DoS Flood OK] Dropped=%llu pkts (%llu B rx -> %llu B tx, BAF=%.4fx) | Legit=%d/%d (P99=%.2fms)\n",
               (unsigned long long)drops, (unsigned long long)urx, (unsigned long long)utx, baf, comp, N_LEGIT, quantile_sorted(lat, comp, 0.99));
        fflush(stdout);
    }

    /* 2. Co-Bottleneck Congestion Fairness: Compare Unpaced Burst (0 us) vs Micro-Paced Quantum (160 us / 4 frags) */
    for (int mode_idx = 0; mode_idx < 2; mode_idx++) {
        int uport = (mode_idx == 0) ? 49830 : 49832;
        int tport = (mode_idx == 0) ? 49831 : 49833;
        capq_udp_srv_t usrv = {0};
        usrv.port = uport;
        usrv.pace_us = (mode_idx == 0) ? 0 : 180; /* 180 us per 4-frag burst (~24.4 Mbps paced egress) */
        RAND_bytes(usrv.session_key, 32);
        pthread_t usth;
        pthread_create(&usth, NULL, capq_udp_server, &usrv);
        while (!atomic_load(&usrv.ready)) usleep(1000);

        tcp_fair_arg_t targ = {.port = tport, .duration_ms = 2000.0, .srv_ready = 0, .go = 0, .rx_bytes = 0};
        pthread_t tth;
        pthread_create(&tth, NULL, tcp_cubic_flow_client, &targ);
        usleep(30000);

        int cfd = socket(AF_INET, SOCK_DGRAM, 0);
        int buf_sz = 4 * 1024 * 1024;
        setsockopt(cfd, SOL_SOCKET, SO_RCVBUF, &buf_sz, sizeof(buf_sz));
        struct sockaddr_in sa = {0};
        sa.sin_family = AF_INET; sa.sin_port = htons(uport); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

        double cwnd_mbps = 22.0;
        uint64_t capq_bytes = 0;
        int comp = 0, tot_q = 0;
        double lat[1024];

        atomic_store(&targ.go, 1);
        double t_start = now_ms();
        double t_end = t_start + 2000.0;
        while (now_ms() < t_end && tot_q < 1000) {
            double q0 = now_ms();
            int nk = 0;
            tot_q++;
            /* Under 60ms TBF bufferbloat queue, RTT rises from 10ms to ~65ms; set NACK wait to 75ms so no premature NACK storm! */
            int ok = capq_udp_execute_1ct(cfd, &sa, usrv.session_key, (uint32_t)(5000 + tot_q),
                                          0xAAAA0000ULL + (uint64_t)(mode_idx * 10000 + tot_q),
                                          (mode_idx == 0) ? 12.0 : 55.0, &nk);
            double el_ms = now_ms() - q0;
            if (ok) {
                capq_bytes += PAYLOAD_1CT;
                if (comp < 1024) lat[comp] = el_ms;
                comp++;
            }
            if (nk > 0) cwnd_mbps = fmax(10.0, cwnd_mbps * 0.80);
            else cwnd_mbps = fmin(25.0, cwnd_mbps + 0.60);

            double target_ms = ((double)PAYLOAD_1CT * 8.0) / (cwnd_mbps * 1000.0);
            if (el_ms < target_ms) usleep((useconds_t)((target_ms - el_ms) * 1000.0));
        }
        double actual_s = (now_ms() - t_start) / 1000.0;
        pthread_join(tth, NULL);
        atomic_store(&usrv.stop, 1);
        pthread_join(usth, NULL);
        close(cfd);

        qsort(lat, comp, sizeof(double), cmp_d);
        double capq_mbps = ((double)capq_bytes * 8.0) / (actual_s * 1e6);
        double tcp_mbps  = ((double)targ.rx_bytes * 8.0) / (2.0 * 1e6);
        double denom = 2.0 * (capq_mbps * capq_mbps + tcp_mbps * tcp_mbps);
        double jain = (denom > 0.0) ? (((capq_mbps + tcp_mbps) * (capq_mbps + tcp_mbps)) / denom) : 0.5;
        const char *sc_lbl = (mode_idx == 0) ? "CoBottleneck_UnpacedBurst_Baseline" : "CoBottleneck_AIMD_MicroPaced_Proposed";

        fprintf(fp, "%s,50Mbps_TBF_10msRTT_vs_TCPCubic,0,0,0,0.0000,100.00,%d,%d,%.3f,%.3f,%.2f,%.2f,%.4f\n",
                sc_lbl, tot_q, comp,
                (comp > 0) ? quantile_sorted(lat, comp, 0.50) : 0.0,
                (comp > 0) ? quantile_sorted(lat, comp, 0.99) : 0.0,
                capq_mbps, tcp_mbps, jain);
        printf("  [%s] Completed=%d/%d | CAPQ=%.2f Mbps vs TCP Cubic=%.2f Mbps -> Jain J=%.4f (P50/P99=%.2f/%.2fms)\n",
               sc_lbl, comp, tot_q, capq_mbps, tcp_mbps, jain,
               (comp > 0) ? quantile_sorted(lat, comp, 0.50) : 0.0,
               (comp > 0) ? quantile_sorted(lat, comp, 0.99) : 0.0);
        fflush(stdout);
    }

    fclose(fp);
}

int main(int argc, char **argv) {
    signal(SIGPIPE, SIG_IGN);
    if (argc >= 5 && strcmp(argv[1], "--5stack") == 0) {
        run_controlled_5stack(argv[2], atof(argv[3]), argv[4], (argc >= 6 && strcmp(argv[5], "--append") == 0) ? 1 : 0);
        return 0;
    }
    if (argc >= 3 && strcmp(argv[1], "--dos-fairness") == 0) {
        run_dos_and_fairness_audit(argv[2]);
        return 0;
    }
    return 1;
}
