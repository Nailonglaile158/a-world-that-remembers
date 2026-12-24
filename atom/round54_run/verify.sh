#!/bin/sh
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE PYTHONPATH
/usr/bin/python3 -B - <<'PY'
from pathlib import Path
import hashlib
paths=sorted(str(p) for p in Path('.').rglob('*') if p.is_file() and str(p)!='SHA256SUMS.txt' and p.parts[0]!='tmp')
items=Path('SHA256SUMS.txt').read_text().splitlines()
assert [s.split('  ',1)[1] for s in items]==paths
for item in items:
    h,p=item.split('  ',1)
    assert not Path(p).is_symlink() and hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
print('Full tree SHA-256 OK',len(items))
PY
/usr/bin/python3 -B src/verify_r54_s1.py
PYTHONPATH="$PWD/src" /usr/bin/python3 -B stage2/post/first.py
PYTHONPATH="$PWD/stage2/src" /usr/bin/python3 -B stage2/post/qa.py
