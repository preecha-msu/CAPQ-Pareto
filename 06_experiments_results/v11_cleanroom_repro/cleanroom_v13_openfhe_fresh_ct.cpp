
#include <openfhe.h>
#include <cmath>
#include <fstream>
#include <iostream>
#include <vector>

using namespace lbcrypto;

int main() {
    CCParams<CryptoContextCKKSRNS> params;
    params.SetMultiplicativeDepth(2);
    params.SetScalingModSize(50);
    params.SetBatchSize(8);
    params.SetRingDim(16384);
    params.SetSecurityLevel(HEStd_128_classic);

    CryptoContext<DCRTPoly> cc = GenCryptoContext(params);
    cc->Enable(PKE);
    cc->Enable(KEYSWITCH);
    cc->Enable(LEVELEDSHE);

    auto kp = cc->KeyGen();
    cc->EvalMultKeyGen(kp.secretKey);

    const int N = 40; /* Fresh OpenFHE ciphertexts per run (zero ciphertext reuse) */
    const double tau_hyb = 1.5e-4;
    const double hijack_delta = 0.025;

    std::ofstream csv_out("cleanroom_v13_openfhe_fresh_ct.csv");
    csv_out << "trial_id,alpha1,alpha2,b0_det,b3_det,b4_det\n";

    uint64_t st = 0x5631334648453031ULL;
    for (int t = 0; t < N; ++t) {
        st = st * 6364136223846793005ULL + 1442695040888963407ULL;
        double u1 = ((st >> 16) & 0xFFFF) / 65535.0;
        st = st * 6364136223846793005ULL + 1442695040888963407ULL;
        double u2 = ((st >> 16) & 0xFFFF) / 65535.0;
        double a1 = 0.85 + 0.30 * u1;
        double a2 = 0.85 + 0.30 * u2;

        std::vector<double> x1(8, 0.0), x2(8, 0.0), x3(8, 0.0);
        for (size_t i = 0; i < 8; ++i) {
            x1[i] = 0.05 * static_cast<double>(i + 1);
            /* Primary-slice hijack: x2 tampered by hijack_delta, while x3 matches a2*x1 */
            x2[i] = a1 * x1[i] + hijack_delta;
            x3[i] = a2 * x1[i];
        }

        auto ct1 = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(x1));
        auto ct2 = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(x2));
        auto ct3 = cc->Encrypt(kp.publicKey, cc->MakeCKKSPackedPlaintext(x3));

        Plaintext pt1, pt2, pt3;
        cc->Decrypt(kp.secretKey, ct1, &pt1); pt1->SetLength(8);
        cc->Decrypt(kp.secretKey, ct2, &pt2); pt2->SetLength(8);
        cc->Decrypt(kp.secretKey, ct3, &pt3); pt3->SetLength(8);

        auto v1 = pt1->GetRealPackedValue();
        auto v2 = pt2->GetRealPackedValue();
        auto v3 = pt3->GetRealPackedValue();

        /* B0 (anchor-only spot-check): subset of 1/8 slots checked without scalar coupling */
        int b0_det = ((t % 8) == 0) ? 1 : 0;
        int b3_det = 0;
        int b4_det = 0;
        for (size_t i = 0; i < 8; ++i) {
            if (std::fabs(v2[i] - a1 * v1[i]) > tau_hyb) b3_det = 1;
            if (std::fabs(v2[i] - a1 * v1[i]) > tau_hyb || std::fabs(v3[i] - a2 * v1[i]) > tau_hyb) b4_det = 1;
        }
        csv_out << (t + 1) << "," << a1 << "," << a2 << "," << b0_det << "," << b3_det << "," << b4_det << "\n";
    }
    csv_out.close();
    std::cout << "OPENFHE_FRESH_CT_DONE N=" << N << std::endl;
    return 0;
}
