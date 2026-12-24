"""Audit the external input package without sending it or trying any case."""
from base import *
from pathlib import Path
import re,unicodedata,ast,tokenize,io
external=Path('/Users/wang/Documents/agy_blind_sandbox/r53_agy38_blind')
expected=sorted('SPEC.md FORMAT.md cases.json verify_blind.py BLIND_MANIFEST.sha256'.split())
def inspect():
    assert external.resolve()==external and sorted(os.listdir(external))==expected
    attrs={};result={}
    for p in [external]+[external/f for f in expected]:
        assert not p.is_symlink()
        names=subprocess.check_output(['/usr/bin/xattr',p]).decode().splitlines()
        meta={}
        for k in names:
            assert k=='com.apple.provenance' or (p==external and k=='com.apple.macl')
            data=bytes.fromhex(subprocess.check_output(['/usr/bin/xattr','-px',k,p]).decode())
            assert len(data)<=256 and not re.search(rb'[\x20-\x7e]{10,}',data)
            meta[k]=len(data)
        attrs[p.name]=meta
        if p==external:continue
        assert p.is_file() and p.stat().st_nlink==1 and not p.name.startswith('.')
        text=p.read_text()
        assert not any(unicodedata.category(x) in ('Cf','Cc') for x in text if x!='\n')
        assert not re.search(r'(?i)(/users/|/private/|/var/|/tmp/|://|file:|\.{2}/|<!--|-->|\.c\b|\.inc\b|\.dylib|\.pyc|stage[ _-]*[12]|round[ _-]*5|gate1|plan\.py|s2\.key|排名|得分|胜率|名次|成绩|真值|提前通过|预期停点|#include|assert\(|mutex|agi38_host|agy38_host|[A-Za-z]:\\)',text)
        if p.name!='BLIND_MANIFEST.sha256':
            assert not re.search('[0-9a-fA-F]{40,}',text)
        result[p.name]=dict(bytes=p.stat().st_size,sha256=digest(p))
    src=(external/'verify_blind.py').read_text()
    assert not any(t.type==tokenize.COMMENT for t in tokenize.generate_tokens(io.StringIO(src).readline))
    for n in ast.walk(ast.parse(src)):
        if isinstance(n,ast.Import):assert all(x.name in ('sys','re','json') for x in n.names)
        if isinstance(n,ast.ImportFrom):assert n.module=='pathlib'
        if isinstance(n,ast.Call):
            assert getattr(n.func,'id','') not in ('eval','exec','compile','__import__','open','hash')
            assert getattr(n.func,'attr','') not in ('write_text','write_bytes','unlink')
    fields='id k task B arm j r input seed KCAP'.split()
    rows=load(external/'cases.json')
    assert all(set(r)==set(fields) for r in rows)
    buf=''.join(','.join(str(r[f]) for f in fields)+'\n' for r in rows).encode('ascii')
    assert buf==(H/'index.csv').read_bytes() and sha(buf)==idx
    m=''.join(result[f]['sha256']+'  '+f+'\n' for f in expected if f!='BLIND_MANIFEST.sha256')
    assert m==(external/'BLIND_MANIFEST.sha256').read_text()
    return dict(files=result,folder=str(external),index=idx,cases=len(rows),comments=0,links=0,hidden=0,
                unapproved_attributes=0,os_managed_attributes=attrs,assessment='no answer, executable physics, host identifier or reference hash in payload; input only')
if __name__=='__main__':
    z=inspect()
    if '--record' in sys.argv:store(P/'purity.json',z)
    else:assert jread('purity.json')==z
    print('Isolation scan OK')
