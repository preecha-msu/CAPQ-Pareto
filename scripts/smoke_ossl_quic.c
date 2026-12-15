
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <netinet/in.h>
#include <openssl/err.h>
#include <openssl/quic.h>
#include <openssl/ssl.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

#define SZ 132103
static const unsigned char alpn[] = {7, 'c','a','p','q','v','1','0'};
static int alpn_cb(SSL *s, const unsigned char **out, unsigned char *outlen,
                   const unsigned char *in, unsigned int inlen, void *arg) {
    if (SSL_select_next_proto((unsigned char **)out, outlen, alpn, sizeof(alpn), in, inlen) == OPENSSL_NPN_NEGOTIATED)
        return SSL_TLSEXT_ERR_OK;
    return SSL_TLSEXT_ERR_ALERT_FATAL;
}

static void* srv_fn(void* arg) {
    int port = *(int*)arg;
    SSL_CTX *ctx = SSL_CTX_new(OSSL_QUIC_server_method());
    SSL_CTX_set1_groups_list(ctx, "X25519MLKEM768");
    SSL_CTX_set_ciphersuites(ctx, "TLS_AES_256_GCM_SHA384");
    SSL_CTX_use_certificate_file(ctx, "/tmp/v10_pqc_cert.pem", SSL_FILETYPE_PEM);
    SSL_CTX_use_PrivateKey_file(ctx, "/tmp/v10_pqc_key.pem", SSL_FILETYPE_PEM);
    SSL_CTX_set_alpn_select_cb(ctx, alpn_cb, NULL);

    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    int on = 1; setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &on, sizeof(on));
    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET; sa.sin_port = htons(port); sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    bind(fd, (struct sockaddr*)&sa, sizeof(sa));

    SSL *lst = SSL_new_listener(ctx, 0);
    SSL_set_fd(lst, fd);
    SSL_listen(lst);
    SSL *conn = SSL_accept_connection(lst, 0);

    unsigned char req[16];
    size_t rlen = 0;
    SSL_read_ex(conn, req, 4, &rlen);

    unsigned char *buf = calloc(1, SZ);
    buf[0] = 0x5A; buf[SZ-1] = 0xA5;
    size_t off = 0;
    while (off < SZ) {
        size_t wr = 0;
        if (SSL_write_ex(conn, buf + off, SZ - off, &wr) && wr > 0) off += wr;
        else SSL_handle_events(conn);
    }
    SSL_shutdown(conn);
    free(buf);
    SSL_free(conn); SSL_free(lst); close(fd); SSL_CTX_free(ctx);
    return NULL;
}

int main(void) {
    int port = 49621;
    pthread_t th;
    pthread_create(&th, NULL, srv_fn, &port);
    usleep(50000);

    SSL_CTX *cctx = SSL_CTX_new(OSSL_QUIC_client_method());
    SSL_CTX_set1_groups_list(cctx, "X25519MLKEM768");
    SSL_CTX_set_ciphersuites(cctx, "TLS_AES_256_GCM_SHA384");
    SSL_CTX_set_verify(cctx, SSL_VERIFY_NONE, NULL);

    int cfd = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in da = {0};
    da.sin_family = AF_INET; da.sin_port = htons(port); da.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    connect(cfd, (struct sockaddr*)&da, sizeof(da));

    BIO_ADDR *peer = BIO_ADDR_new();
    struct in_addr ina; ina.s_addr = htonl(INADDR_LOOPBACK);
    BIO_ADDR_rawmake(peer, AF_INET, &ina, sizeof(ina), htons(port));

    SSL *cli = SSL_new(cctx);
    SSL_set_alpn_protos(cli, alpn, sizeof(alpn));
    SSL_set_fd(cli, cfd);
    SSL_set1_initial_peer_addr(cli, peer);
    if (SSL_connect(cli) != 1) { ERR_print_errors_fp(stderr); return 2; }

    size_t wr = 0;
    SSL_write_ex(cli, "PING", 4, &wr);
    unsigned char *rx = malloc(SZ);
    size_t got = 0;
    while (got < SZ) {
        size_t rd = 0;
        if (SSL_read_ex(cli, rx + got, SZ - got, &rd) && rd > 0) got += rd;
        else SSL_handle_events(cli);
    }
    printf("NATIVE_OSSL_QUIC_PQC_OK: group=%s cipher=%s bytes=%zu chk=%02x..%02x\n",
           SSL_get0_group_name(cli), SSL_get_cipher_name(cli), got, rx[0], rx[SZ-1]);
    SSL_shutdown(cli);
    free(rx); BIO_ADDR_free(peer); SSL_free(cli); close(cfd); SSL_CTX_free(cctx);
    pthread_join(th, NULL);
    return 0;
}
