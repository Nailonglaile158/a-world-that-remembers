"""Little-endian native-free reader for the Round 54 Stage 1 records."""
import os,sys,struct,hashlib,json,gzip
from pathlib import Path
from types import SimpleNamespace as NS
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'stage1'
def sha(data):return hashlib.sha256(data).hexdigest()
def digest(path):return sha(Path(path).read_bytes())
ARM=['R','C']
COND='S X E IE W3 H3 P PNB NB NN W2 H2 W5 H5 LS LE LW3 LH3 NB0'.split()
PORT='P2s P3s P2m P3m P2d P3d'.split()
WHY='live order tie data KCAP timeout H_safe disabled'.split()
L=(0,0x3d2,0xc33,0xfe1,0xcdc,0xf0e,0xef,0x33d)
MKEY="""AOK LOCKED EDGE_L EDGE_R EDGE_OLD EDGE_NEW EDGE_LOCK EDGE_MIX EDGE_NO
EMPTY_OLD EMPTY_NEW C1 C2 C12 BYPASS MCLEAR MKEEP FLIP_IN FLIP_OUT M2E E2M
X_IN X_OUT XM2E XE2M NOISE XNOISE MSINGLE ESINGLE MX EX REJECT SAME MVIS
MAXREJ MAXSAME MAXM MCOL MBRD NM NF NACT PEAK MSPAN NEG_IN NEG_OLD INIT FIN LEFT_OLD RIGHT_OLD PHY SPECIAL ALLOW ADJ BROKEN NOMAJ TIED WEAK ANCHOR SET""".split()
MKEY.extend(y+'_'+a+'_'+k for y in ('43','52') for a in ('ball','hard') for k in ('seen','hold','large','small','M'))
def ledger():
    rows=[[0],[1],[2,3],[10,11],[4,5],[12,13],[6,7],[14,15,16,17],[8,9,18]]
    for g,cs in enumerate(rows):
        for b in ([18] if 2<=g<=5 or g==7 else [6,10,14,18]):
            for r in range(4):
                yield (g,b,r),[(5441000000000+10**7*g+10000*b+10*r,b,c,k) for c in cs
                          for k in ([1] if c==7 or c>=14 else [0,1])]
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
        q=NS(div=get("8Q"),sides=get("72H"),shared=sig(),final=sig(),common=meter(),full=meter(),scores=[])
        for t in range(6):
            e,a,f,bursts,clock,K,why,n=get('4Qd3Q')
            edges=[get('3Q13i36sQ') for _ in range(n)]
            events=[e[:-1] for e in edges]
            snaps=[get('41Q36B4x') for _ in range(2)]
            raw=chunk(28*b*b)
            q.scores.append(NS(e=e,a=a,f=f,bursts=bursts,clock=clock,K=K,why=WHY[why],n=n,
                        origins=[e[-1] for e in edges],events=events,snaps=snaps,raw=raw))
        j.boards.append(q)
    assert pos==len(data)
    j.cap=100 if 14<=c<=17 else 25
    return j
def jread(f):return json.loads((P/f).read_text())
def history(j):
    return [dict(input=format(u,'02b'),runs=[
        dict(act=s.a,flips=s.f,bursts=s.bursts,K=s.K,clock=float('%.9f'%s.clock),
             why=s.why,events=[list(t[1:10])+[0,t[-1][:2*j.b].hex()] for t in s.events],raw=s.raw.hex())
        for s in q.scores]) for u,q in enumerate(j.boards)]
def packets():
    for sh in jread('manifest.json')['shards']:
        f=P/sh['file']
        assert digest(f)==sh['sha256'] and f.stat().st_size==sh['bytes']<=64*1024**2
        with f.open('rb') as src:
            for row in sh['index']:
                assert src.tell()==row['offset']
                buf=src.read(row['bytes'])
                assert len(buf)<=1216*1024 and sha(buf)==row['sha256']
                j=parse(buf);assert list(j.key)==row['key']
                j.size=len(buf)
                yield j
            assert not src.read(1)
