#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE PYTHONPATH
/usr/bin/python3 -B - <<'PY'
from pathlib import Path
from hashlib import sha256
paths=sorted(str(x) for x in Path('.').rglob('*') if x.is_file() and str(x)!='SHA256SUMS.txt' and x.parts[0]!='tmp')
items=Path('SHA256SUMS.txt').read_text().splitlines()
assert paths==[x.split('  ',1)[1] for x in items]
for x in items:
    h,p=x.split('  ',1)
    assert not Path(p).is_symlink() and sha256(Path(p).read_bytes()).hexdigest()==h,p
print(len(paths),'files SHA-256 OK')
PY
/usr/bin/python3 -B src/verify_r54_s1.py
/usr/bin/python3 -B src/review54.py
