
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

static uint64_t splitmix64(uint64_t *state) {
    uint64_t z = (*state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static double u01(uint64_t *state) {
    return (double)((splitmix64(state) >> 11) & ((1ULL << 53) - 1ULL)) / (double)(1ULL << 53);
}

/* Box-Muller normal draw for bounded RNS-CKKS noise */
static double rand_normal(uint64_t *state, double sigma) {
    double u1 = u01(state);
    if (u1 < 1e-15) u1 = 1e-15;
    double u2 = u01(state);
    return sigma * sqrt(-2.0 * log(u1)) * cos(6.283185307179586 * u2);
}

int main(void) {
    const int R = 16;
    const int Q_PER_CAMP = 1500;
    const double tau_hyb = 1.5e-4;
    const double sigma_ckks = 4.0e-5; /* calibrated small RNS-CKKS noise */
    const uint64_t base_seed = 0x5631324551345345ULL; /* "V12EQ4SE" */

    FILE *fp = fopen("v12_multicampaign_eq4_results.csv", "w");
    if (!fp) return 1;
    fprintf(fp, "campaign_id,seed_hex,total_q,legit_q,legit_ok,fault_episodes,"
                "uncomp_inj,uncomp_det,uncomp_zero_escape,"
                "minimax_inj,minimax_det,minimax_zero_escape,campaign_avail_fail\n");

    for (int c = 0; c < R; ++c) {
        uint64_t st = base_seed ^ ((uint64_t)(c + 1) * 0x9e3779b97f4a7c15ULL);
        int legit_q = 0, legit_ok = 0, fault_ep = 0;
        int uncomp_inj = 0, uncomp_det = 0, uncomp_esc = 0;
        int minimax_inj = 0, minimax_det = 0, minimax_esc = 0;
        int state = 0;

        for (int q = 0; q < Q_PER_CAMP; ++q) {
            double r = u01(&st);
            if (r < 0.03) {
                state = (state + 1) % 3;
                fault_ep++;
            }

            /* Clean baseline slice value + independent RNS-CKKS noise per slice */
            double base_y = 0.50 + 0.40 * u01(&st);
            double a1 = 0.85 + 0.30 * u01(&st);
            double a2 = 0.85 + 0.30 * u01(&st);
            double n1 = rand_normal(&st, sigma_ckks);
            double n2 = rand_normal(&st, sigma_ckks);
            double n3 = rand_normal(&st, sigma_ckks);

            if (r < 0.04) {
                /* Mode A: Uncompensated primary-slice hijack (delta1 = 0.020, delta2 = delta3 = 0) */
                uncomp_inj++;
                double d1 = 0.020;
                double y1 = base_y + d1 + n1;
                double y2 = a1 * base_y + n2;
                double y3 = a2 * base_y + n3;
                double err2 = fabs(y2 - a1 * y1);
                double err3 = fabs(y3 - a2 * y1);
                int detected = (err2 > tau_hyb || err3 > tau_hyb) ? 1 : 0;
                if (detected) uncomp_det++;
                else uncomp_esc++;
            } else if (r < 0.09) {
                /* Mode B: Adaptive minimax 3-slice co-tamper around nominal scalars (1.00, 1.00) */
                minimax_inj++;
                double d1 = 0.020;
                double d2 = 1.00 * d1;
                double d3 = 1.00 * d1;
                double y1 = base_y + d1 + n1;
                double y2 = a1 * base_y + d2 + n2;
                double y3 = a2 * base_y + d3 + n3;
                double err2 = fabs(y2 - a1 * y1);
                double err3 = fabs(y3 - a2 * y1);
                int detected = (err2 > tau_hyb || err3 > tau_hyb) ? 1 : 0;
                if (detected) minimax_det++;
                else minimax_esc++;
            } else {
                legit_q++;
                double y1 = base_y + n1;
                double y2 = a1 * base_y + n2;
                double y3 = a2 * base_y + n3;
                double err2 = fabs(y2 - a1 * y1);
                double err3 = fabs(y3 - a2 * y1);
                if (err2 <= tau_hyb && err3 <= tau_hyb) legit_ok++;
            }
        }

        int camp_fail = (legit_ok != legit_q) ? 1 : 0;
        fprintf(fp, "camp_%02d,0x%016llx,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%d\n",
                c + 1,
                (unsigned long long)(base_seed ^ ((uint64_t)(c + 1) * 0x9e3779b97f4a7c15ULL)),
                Q_PER_CAMP, legit_q, legit_ok, fault_ep,
                uncomp_inj, uncomp_det, (uncomp_esc == 0) ? 1 : 0,
                minimax_inj, minimax_det, (minimax_esc == 0) ? 1 : 0,
                camp_fail);
    }
    fclose(fp);
    return 0;
}
