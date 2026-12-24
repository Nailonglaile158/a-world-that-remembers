import sys
sys.dont_write_bytecode=True
from pathlib import Path
import hashlib,zipfile
from run44 import ROOT,verify
from replay44 import replay
from collections import Counter
import json
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def publish():
    verify()
    archive=ROOT/'AGY-blind.zip'
    h=digest(archive)
    frames=replay(archive)
    assert frames==(ROOT/'frames.sha256').read_bytes()
    private=json.loads((ROOT/'mapping.json').read_bytes())
    assert Counter(item['group'] for item in private.values())=={0:64,1:32,2:32,3:32}
    with zipfile.ZipFile(archive) as z:
        assert z.read('BLIND_SPEC.md')==(ROOT/'BLIND_SPEC.md').read_bytes()
        assert {e['id'] for e in json.loads(z.read('index.json'))}==set(private)
    dst=Path('/Users/wang/Documents/agy_blind_sandbox/round44')
    dst.mkdir(parents=True,exist_ok=True)
    file=dst/archive.name
    assert not file.is_symlink() and not dst.is_symlink()
    assert digest(archive)==h
    if not file.exists():
        with file.open('xb') as f:f.write(archive.read_bytes())
    assert digest(file)==digest(archive)==h and file.read_bytes()==archive.read_bytes()
    print('identical',h,sorted(x.name for x in dst.iterdir()))
if __name__=='__main__':publish()
