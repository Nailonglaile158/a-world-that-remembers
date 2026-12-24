"""Little-endian native-free reader for the Round 53 smoke records."""
import os,sys,struct,hashlib,json,gzip
from pathlib import Path
from types import SimpleNamespace as NS
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'data'
def sha(data):return hashlib.sha256(data).hexdigest()
def digest(path):return sha(Path(path).read_bytes())
ARM='R V1 B1 B2 B3 V1r B1r B2r B3r'.split()
COND='S X E IE W3 H3 135k 150k NegB NegN W2 H2 W5 H5'.split()
PORT='P2s P3s P2m P3m P2d P3d'.split()
WHY='live order tie data KCAP timeout H_safe'.split()
L=(0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d)
MKEY="""AOK LOCKED EDGE_L EDGE_R EDGE_OLD EDGE_NEW EDGE_LOCK EDGE_MIX EDGE_NO
EMPTY_OLD EMPTY_NEW C1 C2 C12 BYPASS MCLEAR MKEEP FLIP_IN FLIP_OUT M2E E2M
X_IN X_OUT XM2E XE2M NOISE XNOISE MSINGLE ESINGLE MX EX REJECT SAME MVIS
MAXREJ MAXSAME MAXM MCOL MBRD NM NF NACT PEAK MSPAN NEG_IN NEG_OLD INIT FIN LEFT_OLD RIGHT_OLD PHY BSPLIT BMIX BREF BFULL BHARD BSOFT BS43 BS52 BTRANS""".split()
def parse(data):
    pos=0
    def chunk(n):
        nonlocal pos
        t=pos;pos+=n
        return data[t:pos]
    def get(fmt):
        f=struct.Struct('<'+fmt)
        return f.unpack(chunk(f.size))
    def sig():return get('4Qd8Q')
    def meter():
        return NS(v=dict(zip(MKEY,get('%dQ'%len(MKEY)))),hist=[get('96Q') for _ in range(3)],
                  cells=[get('7Q') for _ in range(b*b)])
    seed,b,c,k,*wound=get('Q8i')
    j=NS(seed=seed,b=b,c=c,k=k,arm=ARM[k],cond=COND[c],wound=wound,sig=sig(),group=sig(),
         wt=get('%dd'%(b*b)),boards=[],key=(seed,b,c,k))
    for u in range(4):
        q=NS(shared=sig(),final=sig(),frames=[get("9Q") for _ in range(6)],common=meter(),full=meter(),scores=[])
        for t in range(6):
            e,a,f,bursts,clock,K,why,n=get('4Qd3i4x')
            events=[get('3Q13i36s') for _ in range(n)]
            snaps=[get('41Q36B4x') for _ in range(2)]
            raw=chunk(28*b*b)
            q.scores.append(NS(e=e,a=a,f=f,bursts=bursts,clock=clock,K=K,why=WHY[why],n=n,
                        events=events,snaps=snaps,raw=raw))
        j.boards.append(q)
    assert pos==len(data)
    return j
