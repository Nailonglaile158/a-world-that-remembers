#!/bin/sh
# Read-only. No production runs, simulation, key opening, or external execution.
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/shasum -a 256 -c SHA256SUMS.txt >/dev/null
/usr/bin/python3 -B src/verify_r53_s1.py
/usr/bin/python3 -B src/audit_receipts.py
/usr/bin/python3 -B stage2/src/qa.py
/usr/bin/python3 -B stage2/src/purity.py
echo 'SHA256SUMS and signed receipts OK'
