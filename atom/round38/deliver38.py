"""Publish only the verified four-member archive to the specified directory."""
from freeze38 import ROOT,check,sha256
from pathlib import Path
import json,zipfile

def deliver():
    check()
    proof=json.loads((ROOT/'verification.json').read_text())
    src=ROOT/'AGY-blind.zip'
    payload=src.read_bytes()
    assert proof['byte_equal'] and proof['cases']==104
    assert proof['archive']==sha256(payload).hexdigest()
    assert proof['frames']==sha256((ROOT/'frames.sha256').read_bytes()).hexdigest()
    with zipfile.ZipFile(src) as z:
        assert sorted(z.namelist())==sorted(('attempts.bin','faults.bin','index.json','BLIND_SPEC.md'))
        assert z.testzip() is None
    dest=Path('/Users/wang/Documents/agy_blind_sandbox/round38')
    dest.mkdir(exist_ok=True,parents=True)
    assert dest.resolve()==dest
    target=dest/src.name
    assert not target.is_symlink()
    if not target.exists():
        with target.open('xb') as fp:fp.write(payload)
    copied=target.read_bytes()
    assert copied==payload
    proof=dict(source=src.name,target=str(target),source_sha256=proof['archive'],
               target_sha256=sha256(copied).hexdigest(),size=len(payload))
    print(proof)
    (ROOT/'delivery.json').write_text(json.dumps(proof,indent=2)+'\n')
if __name__=='__main__':deliver()
