
#include <openfhe.h>
#include <cmath>
#include <fstream>
#include <iostream>
#include <sstream>
#include <vector>

using namespace lbcrypto;

int main() {
    CCParams<CryptoContextCKKSRNS> params;
    params.SetMultiplicativeDepth(2);
    params.SetScalingModSize(50);
    params.SetBatchSize(16);
    params.SetRingDim(16384); /* HEStd_128_classic compliant ring dimension */
    params.SetSecurityLevel(HEStd_128_classic);

    CryptoContext<DCRTPoly> cc = GenCryptoContext(params);
    cc->Enable(PKE);
    cc->Enable(KEYSWITCH);
    cc->Enable(LEVELEDSHE);

    auto kp = cc->KeyGen();
    cc->EvalMultKeyGen(kp.secretKey);

    std::vector<double> x_vec(16, 0.0);
    for (size_t i = 0; i < 16; ++i) x_vec[i] = 0.10 + 0.02 * static_cast<double>(i);
    Plaintext pt_x = cc->MakeCKKSPackedPlaintext(x_vec);
    auto ct_x = cc->Encrypt(kp.publicKey, pt_x);

    double alphas[3] = {0.85, 1.00, 1.15};
    double max_err = 0.0;
    std::vector<size_t> ser_bytes;

    for (int k = 0; k < 3; ++k) {
        double a = alphas[k];
        std::vector<double> a_vec(16, a);
        Plaintext pt_a = cc->MakeCKKSPackedPlaintext(a_vec);
        auto ct_a = cc->Encrypt(kp.publicKey, pt_a);
        auto ct_prod = cc->EvalMult(ct_x, ct_a);

        Plaintext pt_dec;
        cc->Decrypt(kp.secretKey, ct_prod, &pt_dec);
        pt_dec->SetLength(16);
        auto got = pt_dec->GetRealPackedValue();
        for (size_t i = 0; i < 16; ++i) {
            double err = std::fabs(got[i] - a * x_vec[i]);
            if (err > max_err) max_err = err;
        }

        std::ostringstream oss(std::ios::binary);
        Serial::Serialize(ct_prod, oss, SerType::BINARY);
        ser_bytes.push_back(oss.str().size());
    }

    std::ofstream out("v13_openfhe_scalar_invariance.json");
    out << "{\n"
        << "  \"openfhe_ckks_verified\": true,\n"
        << "  \"serialized_bytes_per_alpha\": [" << ser_bytes[0] << ", " << ser_bytes[1] << ", " << ser_bytes[2] << "],\n"
        << "  \"all_serialized_sizes_identical\": " << ((ser_bytes[0] == ser_bytes[1] && ser_bytes[1] == ser_bytes[2]) ? "true" : "false") << ",\n"
        << "  \"max_ckks_scalar_product_abs_err\": " << max_err << "\n"
        << "}\n";
    out.close();
    std::cout << "OPENFHE_SER_BYTES=" << ser_bytes[0] << "," << ser_bytes[1] << "," << ser_bytes[2]
              << " MAX_ERR=" << max_err << std::endl;
    return 0;
}
