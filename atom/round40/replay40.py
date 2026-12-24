"""Independent ZIP reader. Raw spatial operator adapted from the independent R38 decoder.
No R40 engine imports, track data, or reference reads during replay.
"""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
from hashlib import sha256
from itertools import combinations
from functools import lru_cache
from struct import Struct
from multiprocessing import get_context
import json,os,zipfile,sys
CENTERS=(0,0x3f8f8,0x3c7c7)
DEC=bytearray([3])*(1<<18)
for r,v in enumerate(CENTERS):
    for h in range(6):
        for bits in combinations(range(18),h):
            DEC[v^sum(1<<b for b in bits)]=r
POP=[bin(i).count('1') for i in range(256)]
def paths(e):
    x,y,z=e
    def face(a,b):
        return [(a,b,0),(a,b,1),(a+1,b,1),(a,b+1,0)]
    return [e]+[j for f in (face(x,y),face(x-z,y-1+z)) for j in f if j!=e]
def data(j):
    x,y,z=j
    boxes=[(-2,2,-1,1,z),(-2,1,-1,2,0) if z else (-2,3,-1,0,1)]
    return {(x+a,y+b,c) for l,h,d,u,c in boxes for a in range(l,h+1) for b in range(d,u+1)}
def ends(edge):
    x,y,z=edge
    return ((x,y),(x+1-z,y+z))
def input_ports(x,y):
    return [(x+t,y,0) for t in (-2,-1,0,1)]+[(x+i,y+j,1) for i in (0,-1) for j in (-1,0)]
def coding(a,b,f):
    return (a+2*b+4*(a^b))*(1 if f else 9)

@lru_cache(None)
def operator(z,f):
    origin=(0,0,z)
    targets=paths(origin)
    required=targets[:1] if f else targets
    points=sorted({v for j in required for v in ends(j)})
    votes=sorted({j for v in points for j in input_ports(*v)}|{origin})
    src=sorted({q for j in votes for q in paths(j)}|set(targets))
    windows=[[src.index(q) for q in paths(j)] for j in votes]
    assert set(src)<=set.union(*(data(x) for x in required))
    psi=[[votes.index(q) for q in input_ports(*v)] for v in points]
    ab=[(points.index(s),points.index(t)) for s,t in map(ends,required)]
    ix=[src.index(j) for j in targets]
    own=votes.index(origin)
    cap=3 if f else 6
    def estimates(x):
        bits=[(x>>b)&1 for b in range(6)]
        a,b,c,d,e,g=bits
        return (a+2*(b^c)+4*d+8*(e^g),b+2*(a^c)+4*e+8*(d^g))
    def decode(x):
        if f:return estimates((x>>3)&7 if x>=64 else x&7)
        pair=estimates(x)
        return pair[::-1] if x>=64 else pair
    sa=bytes(decode(j)[0] for j in range(128)).ljust(256,b'\x00')
    sb=bytes(decode(j)[1] for j in range(128)).ljust(256,b'\x00')
    @lru_cache(2048)
    def calc(key):
        A=key.translate(sa)
        q=[int(POP[A[j]]+POP[A[u]^A[v]^A[w]]+POP[A[x]^A[y]^A[h]]>cap)
           for j,u,v,w,x,y,h in windows]
        p=[]
        for i,j,k,l,s,t,u,v in psi:
            left=q[i]&q[j]&(1-q[s])
            c=q[s]&q[t]&(1-q[j])&(1-q[k])
            west=q[u]&q[v]&(1-q[i])&(1-q[j])
            p.append(left^(q[k]&q[l])^c^west)
        gradients=[p[u]^p[v] for u,v in ab]
        B=key.translate(sb)
        y=[B[j] for j in ix]
        if not f:
            for h,j in enumerate(ix):
                if key[j]>=64 and gradients[h]:y[h]^=15
        a=q[own]
        b=int(POP[y[0]]+POP[y[1]^y[2]^y[3]]+POP[y[4]^y[5]^y[6]]>cap)
        return coding(a,b,f),gradients[0],coding(b^gradients[0],a,f)
    return src,calc

@lru_cache(None)
def graph(nx,ny,f):
    reads=[];adj=[]
    for z in range(2):
        p=(0,0,z)
        adj.append(set.union(*(data(j) for j in ([p] if f else paths(p)))))
    for z in range(2):
        reads.append(adj[z]|{(-x,-y,w) for w in (0,1) for x,y,b in adj[w] if b==z})
    near=[];sources=[]
    N=2*nx*ny
    for i in range(N):
        y,x=divmod(i//2,nx)
        def lookup(delta):
            a,b,c=delta
            if not(0<=a+x<nx and 0<=b+y<ny):return N
            return 2*((y+b)*nx+x+a)+c
        near.append(tuple(sorted(set(map(lookup,reads[i%2]))-{i,N})))
        sources.append(tuple(map(lookup,operator(i%2,f)[0])))
    return near,sources

from collections import defaultdict
import re

@lru_cache(None)
def routepairs(L,i):
    adj=graph(L,L,0)[0][i]
    graph0=defaultdict(list)
    def edge(j):
        y,x=divmod(j//2,L)
        return ends((x,y,j%2))
    root,end=edge(i)
    for j in adj:
        u,v=edge(j)
        graph0[u].append((j,v));graph0[v].append((j,u))
    options=[]
    front=[(root,(),{root})]
    for _ in range(5):
        up=[]
        for v,path,seen in front:
            for j,a in sorted(graph0[v]):
                if a in seen:continue
                q=path+(j,)
                if a==end:
                    if len(q) in [3,5]:options.append(q)
                else:up.append((a,q,seen|{a}))
        front=up
    return [(a,b) for a,b in combinations(options,2) if not set(a).intersection(b)]

def locked(d,near):
    if 3 in d[:-1]:return True
    color=bytearray(len(near))
    def visit(i):
        if color[i]:return color[i]==1
        color[i]=1
        lag=(d[i]-1)%3
        for j in near[i]:
            if d[j]==lag and visit(j):return True
        color[i]=2
        return False
    return any(visit(i) for i in range(len(near)))

def replay(job):
    a,ops,edits=job
    L=a['L'];n=2*L*L
    flags=a['flags']
    assert flags in (0,1,3,5,7,8) and a['wide'] in (0,1) and L>0
    buf=bytes.fromhex(a['initial'])
    assert a['initial']==buf.hex() and len(buf)==8*n+n*a['wide']
    near,src=graph(L,L,0)
    funcs=[operator(o,0)[1] for o in (0,1)]
    ph=[];age=[];w=[]
    for b,k,v in Struct('<3sIB').iter_unpack(buf[:8*n]):
        p=int.from_bytes(b,'little')
        assert v<64 and p<1<<18
        ph.append(p);age.append(k);w.append(v)
    d=[DEC[v] for v in ph]+[3]
    w.append(0)
    q=w.copy()
    mon=[bool(x) for x in q]
    tok=[x[0] for x in Struct('<H').iter_unpack(buf[8*n:])]
    assert all(v<2048 for v in tok)
    faults=defaultdict(list)
    for j,i,x in Struct('<IHI').iter_unpack(edits):
        assert 1<=j<=len(ops)//4 and ops[4*j-4]==0 and i<n+len(tok)
        assert 0<x<(1<<24 if i<n else 2048)
        faults[j].append((i,x))
    t=u=m=pre=old=0;reg=65535
    rows=[]
    head=Struct('<3sIB');pair=Struct('<H');tail=Struct('<HIIIII')
    ev=Struct('<IHBBBBB')
    history=sha256()
    def mark(j):
        out=bytearray()
        for i in range(n):out+=head.pack(ph[i].to_bytes(3,'little'),age[i],w[i])
        for v in tok:out+=pair.pack(v)
        out+=tail.pack(reg,old,t,u,m,pre)
        rows.append((j,sha256(out).hexdigest()))
    def fix(i):
        if d[i]!=3:ph[i]=CENTERS[d[i]]
    def eval0(i):
        lead=(d[i]+1)%3
        key=bytes(w[h]+64*(d[h]==lead) for h in src[i])
        prev,g,new=funcs[i%2](key)
        return new,g,prev
    def refresh(i):
        for p,r in routepairs(L,i):
            if any(d[j]!=d[i] for j in p+r):continue
            A=B=0
            for path in ((i,),p,r):
                v=0
                for j in path:v^=w[j]
                a,b,c,x,y,z=[v>>j&1 for j in range(6)]
                A+=a+(b^c)+x+(y^z)
                B+=b+(a^c)+y+(x^z)
            return coding(int(A>6),int(B>6),0)
    mark(0)
    total=len(ops)//4
    assert ops[0]==0
    for j,(op,i,b) in enumerate(Struct('<BHB').iter_unpack(ops),1):
        assert i<n and 0<=op<=7 and (b==0 or (op==4 and b==1))
        triple=(0,0,0)
        if op==0:
            assert i==0
            status=0;t+=1
            for h,v in faults[j]:
                if h<n:
                    w[h]^=v&63
                    ph[h]^=v>>6
                    d[h]=DEC[ph[h]]
                else:tok[h-n]^=v
            if not u and locked(d,near):u=t
        elif op==2:
            fix(i);status=4
        elif op==5:
            reg=i;old=ph[i];status=5
        elif op in (6,7):
            assert i==reg
            if op==7:
                if DEC[old]!=3:
                    d[i]=DEC[old];fix(i)
                status=8
            elif ph[i]==old:fix(i);status=6
            else:status=7
            reg=65535;old=0
        else:
            if op in (3,4):
                assert not i%2
                a0=i//2
                side=b if op==4 else int(bin(tok[a0]).count('1')>5)
                if tok:tok[a0]=2047 if side==0 else 0
                i+=side
            if flags&2:fix(i^1)
            can=d[i]!=3 and all(d[h] in (d[i],(d[i]+1)%3) for h in near[i])
            if can:
                status=1;triple=eval0(i)
                prev=q[i];q[i]=coding((prev>>1)&1,prev&1,0)
                if triple!=(q[i],0,prev):u=u or t
                m+=mon[i];age[i]+=1;w[i]=triple[0]
                d[i]=(d[i]+1)%3;fix(i)
            else:
                status=2
                if flags&1:fix(i)
                v=None
                if d[i]!=3:
                    if flags&4:v=refresh(i)
                    if flags&8 and all(d[h]!=3 for h in near[i]):v=eval0(i)[2]
                if v is not None:
                    status=3;w[i]=v
                    if v!=q[i]:u=u or t
        history.update(ev.pack(j,i,op,status,*triple))
        if j==total or ops[4*j]==0:
            if not u:pre=m
            mark(j)
    assert reg==65535 and [j for j,h in rows]==a['checkpoints']
    rows.append(('stream',history.hexdigest()))
    return ''.join('%s  %s/%s\n'%(h,a['id'],j) for j,h in rows)

def read_zip(path):
    raw=path.read_bytes()
    assert raw[:4]==b'PK\x03\x04' and raw[-22:-18]==b'PK\x05\x06'
    with zipfile.ZipFile(path) as z:
        assert not z.comment and z.namelist()==['BLIND_SPEC.md','index.json','attempts.bin','faults.bin']
        assert not z.testzip() and all(not x.extra and not x.comment for x in z.infolist())
        spec=z.read('BLIND_SPEC.md').decode()
        text=z.read('index.json').decode()
        assert not re.search(r'R(?:3[0-9]|40)|T11|H[12]|P18|NAR|AGY|stage|round|项目|阶段|见证|反例|期望|预期|斜率|答案|种子|参考|主仓|结果|[a-f0-9]{64}',spec,re.I)
        obj=json.loads(text)
        assert text==json.dumps(obj,separators=(',',':'))+'\n'
        assert list(obj)==['cases']
        cases=obj['cases']
        assert len(cases)==len({a['id'] for a in cases})==128
        source=z.read('attempts.bin');edits=z.read('faults.bin')
    jobs=[];oc=fc=0
    for a in cases:
        assert set(a)==set('id L flags wide initial attempts faults checkpoints'.split())
        assert re.fullmatch('[0-9]{8}',a['id'])
        u,r=a['attempts'];v,s=a['faults']
        assert u==oc and v==fc and r>0 and s>=0
        oc+=r;fc+=s
        jobs.append((a,source[4*u:4*oc],edits[10*v:10*fc]))
    assert len(source)==4*oc and len(edits)==10*fc
    return jobs
def main():
    path=ROOT/'AGY-blind.zip'
    jobs=read_zip(path)
    with get_context('spawn').Pool(int(os.getenv('REPLAY_WORKERS','5'))) as pool:
        actual=''.join(pool.map(replay,jobs,chunksize=2)).encode()
    # No main-side reference has been read above.
    assert actual==(ROOT/'frames.sha256').read_bytes()
    report=dict(cases=len(jobs),frames=actual.count(b'\n')-len(jobs),streams=len(jobs),
        attempts=sum(len(o)//4 for a,o,f in jobs),faults=sum(len(f)//10 for a,o,f in jobs),
        frames_sha256=sha256(actual).hexdigest(),archive=sha256(path.read_bytes()).hexdigest(),
        byte_match=True,full_consumption=True,strict_schema=True)
    print(report)
    (ROOT/'verification.json').write_text(json.dumps(report,sort_keys=True)+'\n')
if __name__=='__main__':main()
