"""Copy a verified archive only. Refuse an unexpected existing destination."""
from guard40 import ROOT,check
from pathlib import Path
from hashlib import sha256
from replay40 import read_zip
import json,zipfile

def deliver():
    check()
    src=ROOT/'AGY-blind.zip'
    raw=src.read_bytes()
    info=json.loads((ROOT/'verification.json').read_bytes())
    assert info['archive']==sha256(raw).hexdigest() and info['byte_match'] and info['strict_schema']
    assert info['frames_sha256']==sha256((ROOT/'frames.sha256').read_bytes()).hexdigest()
    assert len(read_zip(src))==info['cases']==128
    with zipfile.ZipFile(src) as z:
        assert z.read('BLIND_SPEC.md')==(ROOT/'BLIND_SPEC.md').read_bytes()
        members=z.namelist()
    target=Path('/Users/wang/Documents/agy_blind_sandbox/round40')
    assert not target.is_symlink() and not target.parent.is_symlink()
    target.mkdir(parents=True,exist_ok=True)
    dest=target/src.name
    assert not dest.is_symlink()
    if not dest.exists():
        with dest.open('xb') as f:f.write(raw)
    assert dest.read_bytes()==raw==src.read_bytes()
    assert list(target.iterdir())==[dest]
    note=dict(destination=str(dest),members=members,bytes=len(raw),source_sha256=info['archive'],
              destination_sha256=sha256(dest.read_bytes()).hexdigest(),only_zip=True)
    print(note)
    (ROOT/'delivery.json').write_text(json.dumps(note,sort_keys=True)+'\n')
if __name__=='__main__':deliver()
