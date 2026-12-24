#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/shasum -a 256 -c SHA256SUMS.txt >/dev/null
/usr/bin/python3 -B src/verify_r53_s1.py
/usr/bin/python3 -B src/audit_receipts.py
echo "SHA256SUMS OK"
