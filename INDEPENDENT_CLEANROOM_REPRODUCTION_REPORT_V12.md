# Independent Clean-Room Reproduction Report (`V12`)

- **Generated (UTC):** `2026-12-16T05:59:01Z`
- **Workspace:** Isolated `/tmp/capq_v12_cleanroom` (compiled from scratch from `v12_cleanroom_harness.c`)
- **Environment & Toolchain:**
  - `OS=Linux 6.18.58.1-microsoft-standard-WSL2 x86_64`
  - `gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0`
  - `OpenSSL 3.5.5 27 Jan 2026 (Library: OpenSSL 3.5.5 27 Jan 2026)`
  - `Python 3.14.4`

## Fresh Raw-Log Statistical Results (Computed Strictly from New CSVs)
- **Zero-Reuse (`N = 2000`):** `B0` = `80/2000` (`4.00%`), `B3` = `2000/2000` (`100.00%`), `B4` = `2000/2000` (`100.00%`, CP95 lower `99.82%`).
- **Red-Team & Fault-Injection (`8` campaigns):** Legitimate `6941/6941` (`100.00%`), Fault recovery `451/451` (`100.00%`), Red-team blocked `608/608` (`100.00%`), Zero-failure campaigns `8/8` (campaign CP95 lower `63.06%`).

## Raw Output SHA-256 Digests
- `cleanroom_zero_reuse_b0_b3_b4.csv`: `592125eee0343f699918c82f34a56db32f24649e41df2411c2b54765a1ad65df`
- `cleanroom_redteam_wan_fault.csv`: `6327670db790dc64f68324a01b93a29c1073d34c4d891311d46f25765382a218`
