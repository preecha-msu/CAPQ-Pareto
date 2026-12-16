#define _GNU_SOURCE
#include <arpa/inet.h>
#include <assert.h>
#include <dirent.h>
#include <math.h>
#include <netinet/in.h>
#include <openssl/evp.h>
#include <openssl/rand.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

#define PAYLOAD_SZ 16384

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1e6;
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

static int count_open_fds(void) {
    DIR *d = opendir("/proc/self/fd");
    if (!d) return -1;
    int cnt = 0;
    struct dirent *de;
    while ((de = readdir(d)) != NULL) {
        if (de->d_name[0] != '.') cnt++;
    }
    closedir(d);
    return cnt - 1; /* exclude opendir fd itself */
}

typedef struct {
    int port;
    atomic_int ready;
    atomic_int stop;
    unsigned char keys[2][32]; /* Dual-epoch active + previous key ring */
} pool_srv_t;

static void *udp_pool_srv(void *arg) {
    pool_srv_t *s = (pool_srv_t *)arg;
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    int opt = 1;
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &opt, sizeof(opt));
    struct timeval tv = {.tv_sec = 0, .tv_usec = 50000};
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));

    struct sockaddr_in sa = {0};
    sa.sin_family = AF_INET;
    sa.sin_port = htons((uint16_t)s->port);
    sa.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    assert(bind(fd, (struct sockaddr *)&sa, sizeof(sa)) == 0);
    atomic_store(&s->ready, 1);

    unsigned char req[64], pt[1024], ct[1024 + 32];
    memset(pt, 0x5A, sizeof(pt));
    EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();

    while (!atomic_load(&s->stop)) {
        struct sockaddr_in cli;
        socklen_t clen = sizeof(cli);
        ssize_t n = recvfrom(fd, req, sizeof(req), 0, (struct sockaddr *)&cli, &clen);
        if (n < 16) continue;
        uint32_t epoch_slot = req[0] & 1U;
        unsigned char iv[12];
        memcpy(iv, req + 4, 12);
        int outl = 0, finl = 0;
        EVP_EncryptInit_ex(ctx, EVP_aes_256_gcm(), NULL, NULL, NULL);
        EVP_EncryptInit_ex(ctx, NULL, NULL, s->keys[epoch_slot], iv);
        EVP_EncryptUpdate(ctx, ct + 16, &outl, pt, sizeof(pt));
        EVP_EncryptFinal_ex(ctx, ct + 16 + outl, &finl);
        EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_GET_TAG, 16, ct);
        sendto(fd, ct, 16 + sizeof(pt), 0, (struct sockaddr *)&cli, clen);
    }
    EVP_CIPHER_CTX_free(ctx);
    close(fd);
    return NULL;
}

int main(int argc, char **argv) {
    const char *out_csv = (argc >= 2) ? argv[1]
        : "/mnt/d/Research/CAPQ-Pareto-V10-TDSC/06_experiments_results/v10_tdsc_raw_logs/v10_endurance_10kq_checkpoints.csv";
    const int N_Q = 10000;
    const int ROT_INTERVAL = 100; /* 100 dual-epoch rotations */

    pool_srv_t srv = {.port = 49771, .ready = 0, .stop = 0};
    RAND_bytes(srv.keys[0], 32);
    RAND_bytes(srv.keys[1], 32);
    pthread_t th;
    pthread_create(&th, NULL, udp_pool_srv, &srv);
    while (!atomic_load(&srv.ready)) usleep(1000);

    int cfd = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in dst = {0};
    dst.sin_family = AF_INET;
    dst.sin_port = htons((uint16_t)srv.port);
    dst.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

    EVP_CIPHER_CTX *dctx = EVP_CIPHER_CTX_new();
    unsigned char rx[1040], dec[1024];

    /* Warmup glibc allocator before baseline VmRSS/FD snapshot */
    for (int w = 0; w < 50; ++w) {
        unsigned char req[16] = {0};
        RAND_bytes(req + 4, 12);
        sendto(cfd, req, 16, 0, (struct sockaddr *)&dst, sizeof(dst));
        recvfrom(cfd, rx, sizeof(rx), 0, NULL, NULL);
    }

    long rss_start = read_vmrss_kib();
    int  fd_start  = count_open_fds();
    int  rot_count = 0, rot_fail = 0, false_failover = 0, ok_q = 0;

    double sum_x = 0.0, sum_y = 0.0, sum_xy = 0.0, sum_xx = 0.0;
    int n_pts = 0;
    double lat_first1k = 0.0, lat_last1k = 0.0;

    FILE *fp = fopen(out_csv, "w");
    assert(fp != NULL);
    fprintf(fp, "query_idx,epoch_id,vmrss_kib,open_fds,window_mean_lat_ms,rot_failures,false_failovers\n");

    double win_sum = 0.0;
    for (int q = 1; q <= N_Q; ++q) {
        if (q % ROT_INTERVAL == 0) {
            int next_slot = (rot_count + 1) & 1;
            if (RAND_bytes(srv.keys[next_slot], 32) != 1) rot_fail++;
            rot_count++;
        }
        uint8_t active_slot = (uint8_t)(rot_count & 1);
        unsigned char req[16] = {0};
        req[0] = active_slot;
        RAND_bytes(req + 4, 12);

        double t0 = now_ms();
        sendto(cfd, req, 16, 0, (struct sockaddr *)&dst, sizeof(dst));
        ssize_t n = recvfrom(cfd, rx, sizeof(rx), 0, NULL, NULL);
        int outl = 0, finl = 0;
        EVP_DecryptInit_ex(dctx, EVP_aes_256_gcm(), NULL, NULL, NULL);
        EVP_DecryptInit_ex(dctx, NULL, NULL, srv.keys[active_slot], req + 4);
        EVP_DecryptUpdate(dctx, dec, &outl, rx + 16, 1024);
        EVP_CIPHER_CTX_ctrl(dctx, EVP_CTRL_GCM_SET_TAG, 16, rx);
        int tag_ok = EVP_DecryptFinal_ex(dctx, dec + outl, &finl);
        double dt = now_ms() - t0;

        if (n == 1040 && tag_ok == 1) ok_q++;
        else rot_fail++;
        if (dt > 350.0) false_failover++;

        win_sum += dt;
        if (q <= 1000) lat_first1k += dt;
        if (q > N_Q - 1000) lat_last1k += dt;

        if (q % 500 == 0) {
            long rss = read_vmrss_kib();
            int fds  = count_open_fds();
            double wmean = win_sum / 500.0;
            win_sum = 0.0;
            fprintf(fp, "%d,%d,%ld,%d,%.4f,%d,%d\n", q, rot_count, rss, fds, wmean, rot_fail, false_failover);
            double x = (double)q, y = (double)rss * 1024.0; /* bytes */
            sum_x += x; sum_y += y; sum_xy += x * y; sum_xx += x * x; n_pts++;
        }
    }
    fclose(fp);
    long rss_end = read_vmrss_kib();
    int  fd_end  = count_open_fds();

    atomic_store(&srv.stop, 1);
    pthread_join(th, NULL);
    EVP_CIPHER_CTX_free(dctx);
    close(cfd);

    double slope_b_per_q = (n_pts * sum_xy - sum_x * sum_y) / (n_pts * sum_xx - sum_x * sum_x);
    double drift_ms = (lat_last1k / 1000.0) - (lat_first1k / 1000.0);
    printf("[ENDURANCE 10,000q] OK=%d/%d | Rotations=%d (Fail=%d) | VmRSS=%ld->%ld KiB (Slope=%.4f B/q) | OpenFDs=%d->%d (Leak=%d) | LatDrift=%.4f ms | FalseFailover=%d\n",
           ok_q, N_Q, rot_count, rot_fail, rss_start, rss_end, slope_b_per_q, fd_start, fd_end, fd_end - fd_start, drift_ms, false_failover);
    return 0;
}
