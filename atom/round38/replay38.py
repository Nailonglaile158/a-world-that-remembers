"""Isolated parser and raw evaluator. Only the ZIP supplies replay inputs.
The frozen-spec guard runs first. Read the reference only after all replays.
"""
from freeze38 import check,ROOT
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

def replay(job):
    a,ops,edits=job
    f=a['wire'];nx=a['Lx'];ny=a['Ly'];N=nx*ny*2
    assert a['w']==(3 if f else 6)
    near,sources=graph(nx,ny,f)
    funcs=[operator(z,f)[1] for z in (0,1)]
    initial=bytes.fromhex(a['initial'])
    rec=Struct('<3sIB'+'B'*f)
    ph=[];k=[];w=[]
    for b,c,d,*prev in rec.iter_unpack(initial):
        ph.append(int.from_bytes(b,'little'));k.append(c)
        w.append(d+(8*prev[0] if f else 0))
    assert len(w)==N
    decoded=[DEC[x] for x in ph]+[3];w.append(0)
    faults={}
    for j,i,mask in Struct('<IHI').iter_unpack(edits):
        assert j<=len(ops)//3 and i<N and mask<1<<24
        faults.setdefault(j,[]).append((i,mask))
    checks=set(a['checkpoints'])
    assert sorted(checks)==a['checkpoints'] and {0,len(ops)//3}<=checks
    lines=[]
    def mark(j):
        for i,m in faults.get(j,()):
            ph[i]^=m>>6
            w[i]^=m&63
            decoded[i]=DEC[ph[i]]
        if j in checks:
            buf=bytearray()
            for i in range(N):
                buf.extend(ph[i].to_bytes(3,'little'))
                buf.extend(k[i].to_bytes(4,'little'))
                if f:buf.extend((w[i]%8,w[i]//8))
                else:buf.append(w[i])
            lines.append((j,sha256(buf).hexdigest()))
    event=Struct('<IHBBB')
    result=sha256()
    count=0
    positions=checks|set(faults)
    for j,(i,op) in enumerate(Struct('<HB').iter_unpack(ops)):
        if j in positions:mark(j)
        assert i<N and op<=1
        a0=decoded[i]
        if a0==3:continue
        if op:
            ph[i]=CENTERS[a0]
            continue
        before=(a0-1)%3;lead=(a0+1)%3
        active=w[i]
        for h in near[i]:
            if decoded[h] in (before,3):break
            active|=w[h]
        else:
            if active:
                key=bytes(w[h]+64*(decoded[h]==lead) for h in sources[i])
                old,g,new=funcs[i%2](key)
            else:old=g=new=0
            k[i]+=1
            w[i]=new+(old*8 if f else 0)
            ph[i]=CENTERS[lead];decoded[i]=lead
            count+=1
            result.update(event.pack(j+1,i,old,g,new))
    mark(len(ops)//3)
    lines.append(('stream',result.hexdigest()))
    return count,''.join(f"{h}  {a['id']}/{j}\n" for j,h in lines)

def main():
    check()
    archive=ROOT/'AGY-blind.zip'
    with zipfile.ZipFile(archive) as z:
        assert sorted(z.namelist())==sorted(['BLIND_SPEC.md','index.json','attempts.bin','faults.bin'])
        assert not z.comment and not any(v.comment or v.extra for v in z.infolist())
        assert z.read('BLIND_SPEC.md')==(ROOT/'BLIND_SPEC.md').read_bytes()
        obj=json.loads(z.read('index.json'))
        assert list(obj)==['cases']
        ops=z.read('attempts.bin');ed=z.read('faults.bin')
    jobs=[];x=y=0
    for j,row in enumerate(obj['cases'],1):
        assert set(row)==set('id Lx Ly wire w initial attempts faults checkpoints'.split())
        assert row['id']=='B%03d'%j
        i,b=row['attempts'];k,d=row['faults']
        assert i==x and k==y
        x+=b;y+=d
        jobs.append((row,ops[i*3:x*3],ed[k*10:y*10]))
    assert x*3==len(ops) and y*10==len(ed) and len(jobs)==104
    with get_context('spawn').Pool(int(os.getenv('R38_WORKERS','3'))) as pool:
        records=[]
        for j,p in enumerate(pool.imap(replay,jobs),1):
            records.append(p)
            if not j%20:print('ZIP replay',j,flush=True)
    digest=''.join(row for _,row in records).encode()
    gold=(ROOT/'frames.sha256').read_bytes()
    if digest!=gold:
        raise ValueError(next(((l,r) for l,r in zip(digest.splitlines(),gold.splitlines()) if l!=r),'length'))
    report=dict(archive=sha256(archive.read_bytes()).hexdigest(),frames=sha256(digest).hexdigest(),
                success=sum(n for n,_ in records),cases=len(jobs),snapshots=digest.count(b'\n')-len(records),
                attempts=x,edits=y,byte_equal=True)
    print(report,flush=True)
    (ROOT/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':main()
