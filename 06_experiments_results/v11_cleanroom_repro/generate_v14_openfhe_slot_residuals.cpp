#include "openfhe.h"
#include <cstdio>
#include <vector>
#include <cmath>
#include <cstdint>

using namespace lbcrypto;

static uint64_t sm64(uint64_t *st) {
    uint64_t z = (*st += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}
static double u01(uint64_t *st) {
    return (double)((sm64(st) >> 11) & ((1ULL << 53) - 1ULL)) / (double)(1ULL << 53);
}

int main() {
    CCParams<CryptoContextCKKSRNS> params;
    params.SetMultiplicativeDepth(2);
    params.SetScalingModSize(30);
    params.SetFirstModSize(50);
    params.SetBatchSize(8);
    params.SetSecurityLevel(HEStd_128_classic);

    CryptoContext<DCRTPoly> cc = GenCryptoContext(params);
    cc->Enable(PKE);
    cc->Enable(KEYSWITCH);
    cc->Enable(LEVELEDSHE);

    auto kp = cc->KeyGen();
    cc->EvalMultKeyGen(kp.secretKey);

    FILE *fp = std::fopen("v14_openfhe_real_slot_residuals.csv", "w");
    if (!fp) return 1;
    std::fprintf(fp, "idx,trial_id,slot_id,ring_dim,eta1,eta2,eta3,coupled_r1,coupled_r2\n");

    uint64_t rng = 0x5631344f46484531ULL;
    const int N_TRIALS = 64;
    int idx = 0;
    double max_coupled = 0.0;

    for (int t = 0; t < N_TRIALS; ++t) {
        double a1 = 0.85 + 0.30 * u01(&rng);
        double a2 = 0.85 + 0.30 * u01(&rng);
        std::vector<double> q1(8), q2(8), q3(8), w(8);
        for (int s = 0; s < 8; ++s) {
            q1[s] = 0.15 + 0.70 * u01(&rng);
            q2[s] = a1 * q1[s];
            q3[s] = a2 * q1[s];
            w[s]  = 0.10 + 0.80 * u01(&rng);
        }
        auto pt_w  = cc->MakeCKKSPackedPlaintext(w);
        auto ct1   = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(q1));
        auto ct2   = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(q2));
        auto ct3   = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(q3));

        auto out1 = cc->EvalMult(ct1, pt_w);
        auto out2 = cc->EvalMult(ct2, pt_w);
        auto out3 = cc->EvalMult(ct3, pt_w);

        Plaintext dec1, dec2, dec3;
        cc->Decrypt(kp.secretKey, out1, &dec1);
        cc->Decrypt(kp.secretKey, out2, &dec2);
        cc->Decrypt(kp.secretKey, out3, &dec3);
        dec1->SetLength(8); dec2->SetLength(8); dec3->SetLength(8);

        auto v1 = dec1->GetRealPackedValue();
        auto v2 = dec2->GetRealPackedValue();
        auto v3 = dec3->GetRealPackedValue();

        for (int s = 0; s < 8; ++s) {
            double exact = q1[s] * w[s];
            double eta1 = v1[s] - exact;
            double eta2 = v2[s] - a1 * exact;
            double eta3 = v3[s] - a2 * exact;
            double r1 = std::fabs(v2[s] - a1 * v1[s]);
            double r2 = std::fabs(v3[s] - a2 * v1[s]);
            if (r1 > max_coupled) max_coupled = r1;
            if (r2 > max_coupled) max_coupled = r2;
            std::fprintf(fp, "%d,%d,%d,%u,%.12e,%.12e,%.12e,%.12e,%.12e\n",
                         idx++, t, s, cc->GetRingDimension(), eta1, eta2, eta3, r1, r2);
        }
    }
    std::fclose(fp);
    std::printf("OPENFHE_RESIDUAL_BANK_DONE rows=%d ring_dim=%u max_coupled=%.6e\n",
                idx, cc->GetRingDimension(), max_coupled);
    return 0;
}
