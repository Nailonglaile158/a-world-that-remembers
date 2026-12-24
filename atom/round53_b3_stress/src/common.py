from pathlib import Path
import struct,hashlib,json,math,sys
from types import SimpleNamespace as NS
root=Path(__file__).resolve().parents[1]
src=root/'src'; tmp=root/'build';dat=root/'data'
orig=root.parent/'round53_2b_smoke/src';r50=root.parent/'round50/r50_v3.py'
flags='-O3 -std=c99 -fno-math-errno -ffp-contract=off -DVERSION=3'.split()
sha=lambda b:hashlib.sha256(b).hexdigest()
def digest(f):return sha(Path(f).read_bytes())
def pin():
    assert __debug__ and sys.byteorder=='little'
    assert digest(orig/'atom.c')=='0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d'
    assert digest(orig/'atom.h')=='df96658cc94d1d2ea1d3e04435412d6c403e37a8ceb43a965ad797c7de0886e1'
    assert digest(r50)=='7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af'
L=(0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d)
ARM=['R','B3'];COND='S E W3 H3 W5 H5 135k 150k 165k 180k 200k'.split()
PORT='P2s P3s P2m P3m P2d P3d'.split()
WHY='live order tie data KCAP timeout H_safe'.split()
widths=(6,10,14,18)
def ledger(gs):return [(g,b,r) for g in gs for b in ((18,) if g<6 else widths) for r in range(4)]
def seedof(g,b,r):return 5330000000000+10000000*g+10000*b+10*r
def parse(data):
    pos=0
    def get(fmt):
        nonlocal pos
        s=struct.Struct('<'+fmt);r=s.unpack_from(data,pos);pos+=s.size
        return r
    seed,b,c,k,*wound=get('Q8i')
    j=NS(seed=seed,b=b,c=c,k=k,key=(seed,b,c,k),arm=ARM[k],cond=COND[c],wound=wound,sig=get('4Qd8Q'),group=get('4Qd8Q'),
        weights=get('%dd'%(b*b)),boards=[],cap=100 if c<4 else 25)
    for u in range(4):
        q=NS(shared=get('4Qd8Q'),final=get('4Qd8Q'),common=get('18Q'),full=get('18Q'),scores=[])
        for t in range(6):
            e,a,f,bursts,clock,K,why,n=get('4Qd3i4x')
            events=[get('3Q13i36s') for _ in range(n)]
            meter=get('18Q');wall,=get('d')
            raw,=get('%ds'%(28*b*b))
            q.scores.append(NS(e=e,a=a,f=f,bursts=bursts,clock=clock,K=K,why=WHY[why],n=n,events=events,raw=raw,v=meter,wall=wall))
        j.boards.append(q)
    assert pos==len(data);return j
def readpair(folder,g,b,r):
    path=folder/('%02d-%02d-%d.bin'%(g,b,r))
    with path.open('rb') as fp:
        for k in (0,1):
            n,=struct.unpack('<I',fp.read(4));assert n<=1024**2
            j=parse(fp.read(n));assert j.key==(seedof(g,b,r),b,g,k);yield j
        assert not fp.read(1)
def extend(folder):
    return any(s.K>0 for r in range(4) for j in readpair(folder,9,18,r) if j.k for q in j.boards for s in q.scores[4:])

