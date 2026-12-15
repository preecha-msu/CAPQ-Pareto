#!/usr/bin/env bash
set -euo pipefail
python3 scripts/run_v9_pg_and_cleanroom.py
python3 scripts/verify_v9_bundle_50gates.py
