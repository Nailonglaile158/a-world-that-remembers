#!/bin/sh
# Read-only. No production runs, simulation, key opening, or external execution.
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
/usr/bin/shasum -a 256 -c SHA256SUMS.txt >/dev/null
/usr/bin/python3 -B src/verify_r53_s1.py
/usr/bin/python3 -B src/audit_receipts.py
/usr/bin/python3 -B stage2/src/read_only.py
/usr/bin/python3 -B stage2/src/purity.py
echo 'SHA256SUMS and signed receipts OK'
/usr/bin/python3 -B - <<'PY'
import hashlib,re,pathlib
p=pathlib.Path
a=p("NEXT_FOR_GEMINI.md").read_text()
h=re.findall(r'^\| *([^|]+?) *\| *`([0-9a-f]{64})` *\|',a,re.M)
assert len(h)==26
assert all(hashlib.sha256(p(f).read_bytes()).hexdigest()==x for f,x in h)
print("Handoff OK")
PY
