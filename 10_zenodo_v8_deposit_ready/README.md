# CAPQ-Pareto (IEEE TDSC Submission Branch v8-tdsc)

**Title:** *CAPQ-Pareto: Dependable Post-Quantum Session Pooling, Spot-Checked Single-Ciphertext Retrieval, and Fail-Closed WAN Failover Across Cloud-Edge Vector-SQL Streams*

## 1. Exact Software and Hardware Environment
- **Host / WSL2 CPU:** Intel Core Ultra 9 185H (x86_64 AVX2/AES-NI) and Cloud ARM64 (t2a-standard-4, Ampere Altra)
- **Homomorphic Encryption:** C++17 OpenFHE v1.2.3 (RNS-CKKS, N = 8192, FIXEDAUTO (56, 42), log2(QP) = 140.0, exact 1-CT response 132,103 B = 129.01 KiB)
- **Post-Quantum and AEAD Cryptography:** OpenSSL 3.5.5 + liboqs (X25519+ML-KEM-768, ML-DSA-65, native-C EVP_aes_256_gcm)
- **Database Engine:** PostgreSQL 18.6 + pgvector 0.8.2 (HNSW)
- **Compiler and Typesetting:** GCC/G++ 13.3 (-O3 -march=native -fopenmp), Python 3.11+ (numpy, matplotlib), TeX Live pdflatex + bibtex

## 2. Complete In-Repo Raw Experimental Telemetry
- `06_experiments_results/v8_tdsc_raw_logs/`: All 9 IEEE TDSC C/C++ raw CSV logs and binary blind-client traces (2,700 OpenFHE canary, near-threshold, and adaptive sparse-slot trials; 30-cell Kerckhoffs policy-aware LAA with 450 direct OpenFHE evaluations; 1-CT slot-scaling curve; steady-state 16-KiB dual-Bloom audit; and F1--F4 dependability matrix).
- `06_experiments_results/foundation_raw_logs/`: All 40 foundation multi-region WAN, PG18.6 HNSW, RAPL, bandit, and factorial raw CSV/JSON artifacts matching the 64-hex SHA-256 provenance manifest in the Electronic Supplementary Material.

## 3. Single-Source Build and Upload-Bundle Verification
    python scripts/step8_single_source_focused_tdsc_build.py
    python scripts/step9_finalize_bundle_and_cleanroom_gate.py
    python scripts/reproduce_and_verify_v8_tdsc.py
