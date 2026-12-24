"""Only the validated ZIP may cross the isolation boundary."""
from guard42 import ROOT,check
from replay42 import parse
from pathlib import Path
import json,hashlib,zipfile
def deliver():
    check()
    src=ROOT/'AGY-blind.zip'
    data=src.read_bytes()
    sha=lambda b:hashlib.sha256(b).hexdigest()
    v=json.loads((ROOT/'verification.json').read_bytes())
    assert v['archive']==sha(data) and v['byte_match'] and v['schema'] and v['consumed']
    assert v['frames_sha256']==sha((ROOT/'frames.sha256').read_bytes())
    assert len(parse(src))==v['cases']
    with zipfile.ZipFile(src) as z:
        assert z.read('BLIND_SPEC.md')==(ROOT/'BLIND_SPEC.md').read_bytes()
        names=z.namelist()
    dst=Path('/Users/wang/Documents/agy_blind_sandbox/round42')
    assert not dst.is_symlink() and not dst.parent.is_symlink()
    dst.mkdir(parents=True,exist_ok=True)
    path=dst/src.name
    assert not path.is_symlink()
    if not path.exists():
        with path.open('xb') as f:f.write(data)
    assert path.read_bytes()==src.read_bytes()==data
    assert list(dst.iterdir())==[path]
    info=dict(source_sha256=sha(data),destination_sha256=sha(path.read_bytes()),
              bytes=len(data),destination=str(path),members=names,only_zip=True)
    (ROOT/'delivery.json').write_text(json.dumps(info,sort_keys=True)+'\n')
    print(info)
if __name__=='__main__':deliver()
