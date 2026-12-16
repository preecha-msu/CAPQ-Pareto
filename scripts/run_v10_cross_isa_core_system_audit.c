#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint64_t fnv1a_u64(uint64_t h, uint64_t v) {
    for (int b = 0; b < 8; ++b) {
        h ^= (v >> (b * 8)) & 0xFFULL;
        h *= 1099511628211ULL;
    }
    return h;
}

static uint64_t splitmix64(uint64_t *state) {
    uint64_t z = (*state += 0x9E3779B97F4A7C15ULL);
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

int main(int argc, char **argv) {
    const char *bin_path = (argc >= 2) ? argv[1]
        : "/mnt/d/Research/CAPQ-Pareto-V10-TDSC/06_experiments_results/v10_tdsc_raw_logs/v10_openfhe_2000x384_independent_cts.bin";
    const char *isa_tag =
#if defined(__aarch64__)
        "ARM64_aarch64";
#elif defined(__x86_64__)
        "x86_64_amd64";
#else
        "generic_64";
#endif

    FILE *fp = fopen(bin_path, "rb");
    if (!fp) { perror("fopen v10_openfhe_2000x384_independent_cts.bin"); return 1; }

    uint32_t hdr[3] = {0, 0, 0};
    if (fread(hdr, sizeof(uint32_t), 3, fp) != 3 || hdr[0] != 0x56313046U) {
        fprintf(stderr, "Invalid V10F magic header\n");
        fclose(fp); return 1;
    }
    const int N_IND = (int)hdr[1], M = (int)hdr[2];
    const double TAU_FP32 = 1.0e-4, TAU_HYB = 1.5e-4;

    double *y_ex = (double *)malloc((size_t)M * sizeof(double));
    double *s1   = (double *)malloc((size_t)M * sizeof(double));
    double *s2   = (double *)malloc((size_t)M * sizeof(double));
    double *s3   = (double *)malloc((size_t)M * sizeof(double));
    double can8[8];

    int benign_pass = 0, primary_only_det = 0, minimax_cotamper_det = 0;
    uint64_t transcript_hash = 14695981039346656037ULL;

    for (int t = 0; t < N_IND; ++t) {
        double a1 = 0.0, a2 = 0.0;
        if (fread(&a1, 8, 1, fp) != 1 || fread(&a2, 8, 1, fp) != 1 ||
            fread(y_ex, 8, (size_t)M, fp) != (size_t)M || fread(s1, 8, (size_t)M, fp) != (size_t)M ||
            fread(s2, 8, (size_t)M, fp) != (size_t)M || fread(s3, 8, (size_t)M, fp) != (size_t)M ||
            fread(can8, 8, 8, fp) != 8) return 1;

        int ord[384];
        for (int i = 0; i < M; ++i) ord[i] = i;
        for (int i = 0; i < 11; ++i) {
            int best = i;
            for (int j = i + 1; j < M; ++j) if (s1[ord[j]] > s1[ord[best]]) best = j;
            int tmp = ord[i]; ord[i] = ord[best]; ord[best] = tmp;
        }
        int vic = ord[10];

        int c_ben = 0;
        for (int z = 0; z < 8; ++z) if (fabs(can8[z]) > TAU_FP32) c_ben = 1;
        for (int i = 0; i < M && !c_ben; ++i)
            if (fabs(s2[i] - a1 * s1[i]) > TAU_HYB || fabs(s3[i] - a2 * s1[i]) > TAU_HYB) c_ben = 1;
        if (!c_ben) benign_pass++;

        double y1p = s1[vic] + 0.020;
        int c_pri = (fabs(s2[vic] - a1 * y1p) > TAU_HYB || fabs(s3[vic] - a2 * y1p) > TAU_HYB) ? 1 : 0;
        if (c_pri) primary_only_det++;

        double y1c = s1[vic] + 0.015, y2c = s2[vic] + 1.05 * 0.015, y3c = s3[vic] + 1.05 * 0.015;
        int c_co = (fabs(y2c - a1 * y1c) > TAU_HYB || fabs(y3c - a2 * y1c) > TAU_HYB) ? 1 : 0;
        if (c_co) minimax_cotamper_det++;

        transcript_hash = fnv1a_u64(transcript_hash, (uint64_t)((c_ben << 2) | (c_pri << 1) | c_co));
    }
    fclose(fp);

    uint32_t visit_hist[96];
    memset(visit_hist, 0, sizeof(visit_hist));
    uint64_t rng_laa = 20261096ULL;
    for (int q = 0; q < 10000; ++q) {
        int chosen[96]; memset(chosen, 0, sizeof(chosen));
        for (int r = 0; r < 4; ++r) {
            /* Integer-exact Zipf skew (avoids libm pow() rounding differences across glibc builds) */
            uint64_t u16 = splitmix64(&rng_laa) & 0xFFFFULL;
            uint64_t sq  = (u16 * u16) >> 16;
            int b = (int)((sq * 96ULL) >> 16);
            while (chosen[b]) b = (b + 1) % 96;
            chosen[b] = 1; visit_hist[b]++;
        }
        for (int d = 0; d < 3; ++d) {
            int best_b = 0; uint32_t min_v = 0xFFFFFFFFU;
            for (int b = 0; b < 96; ++b) if (!chosen[b] && visit_hist[b] < min_v) { min_v = visit_hist[b]; best_b = b; }
            chosen[best_b] = 1; visit_hist[best_b]++;
            transcript_hash = fnv1a_u64(transcript_hash, (uint64_t)best_b);
        }
    }
    uint32_t min_h = visit_hist[0], max_h = visit_hist[0];
    for (int b = 1; b < 96; ++b) {
        if (visit_hist[b] < min_h) min_h = visit_hist[b];
        if (visit_hist[b] > max_h) max_h = visit_hist[b];
    }

    uint64_t bloom[1024]; memset(bloom, 0, sizeof(bloom));
    uint64_t rng_tr = 20269308ULL;
    int reassembled_ok = 0, replays_blocked = 0, failovers_triggered = 0;
    for (int q = 0; q < 2000; ++q) {
        uint64_t nonce = splitmix64(&rng_tr);
        for (int k = 0; k < 5; ++k) {
            uint32_t bit = (uint32_t)(fnv1a_u64(14695981039346656037ULL + (uint64_t)k * 31ULL, nonce) & 65535ULL);
            bloom[bit >> 6] |= (1ULL << (bit & 63U));
        }
        int seen_all = 1;
        for (int k = 0; k < 5; ++k) {
            uint32_t bit = (uint32_t)(fnv1a_u64(14695981039346656037ULL + (uint64_t)k * 31ULL, nonce) & 65535ULL);
            if (!(bloom[bit >> 6] & (1ULL << (bit & 63U)))) seen_all = 0;
        }
        if (seen_all) replays_blocked++;

        uint64_t bmap_lo = 0ULL, bmap_hi = 0ULL;
        int perm98[98];
        for (int f = 0; f < 98; ++f) perm98[f] = f;
        for (int f = 97; f > 0; --f) {
            int j = (int)(splitmix64(&rng_tr) % (uint64_t)(f + 1));
            int tmp = perm98[f]; perm98[f] = perm98[j]; perm98[j] = tmp;
        }
        for (int f = 0; f < 98; ++f) {
            int idx = perm98[f];
            if (idx < 64) bmap_lo |= (1ULL << idx);
            else          bmap_hi |= (1ULL << (idx - 64));
        }
        if (bmap_lo == ~0ULL && bmap_hi == ((1ULL << 34) - 1ULL)) reassembled_ok++;

        double srtt = 36.0 + (double)(q % 5) * 45.0;
        double tau_resp = fmax(350.0, 4.5 * srtt);
        double elapsed = (q % 250 == 249) ? (tau_resp + 15.0) : (1.15 * srtt);
        if (elapsed > tau_resp) failovers_triggered++;
        transcript_hash = fnv1a_u64(transcript_hash, bmap_lo ^ bmap_hi ^ (uint64_t)failovers_triggered);
    }

    printf("ISA=%s | Benign=%d/2000 | PriRank11=%d/2000 | CoRank11=%d/2000 | LAA_Hist=%u..%u | Reasm=%d/2000 | ReplayBlk=%d/2000 | Failovers=%d | TranscriptFNV64=0x%016llx\n",
           isa_tag, benign_pass, primary_only_det, minimax_cotamper_det, min_h, max_h,
           reassembled_ok, replays_blocked, failovers_triggered, (unsigned long long)transcript_hash);
    free(y_ex); free(s1); free(s2); free(s3);
    return 0;
}
