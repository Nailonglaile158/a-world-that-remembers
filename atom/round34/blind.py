"""Input-only construction, followed by two separate readers of the ZIP."""
import sys
sys.dont_write_bytecode=True
from engine import *
import json,zipfile,csv
from random import Random
from collections import defaultdict
from math import log1p
A=struct.Struct('<HB')
F=struct.Struct('<IHI')
ZIP=ROOT/'AGY-blind.zip'
sha=lambda b:hashlib.sha256(b).hexdigest()
names=['BLIND_SPEC.md','index.json','attempts.bin','faults.bin']

def generate():
    check()
    rng=Random(3407100)
    items=[]
    for f in (1,0):
        G=graph(12,f)
        ids=G.order34
        i=G.grid.id((-1,0,0))
        y=G.grid.id((0,0,1))
        lo=[G.grid.id((-3,t,0)) for t in (0,1)]
        hi=[G.grid.id((1,t,0)) for t in (0,1)]
        shift=6 if f else 3
        def targeted(label,u,base,damage,tail=None,vac=False):
            z=State(G,u,base,vac)
            assert all(abs(z.k[a]-z.k[b])<=1 for a in ids for b in G.near[a])
            assert not s.lock(G,z.lv)
            if tail is None:tail=[~i,i,hi[0],y]*3
            ops=[~y]+tail
            items.append((label,z,ops,[(1,a,m) for a,m in damage],
                          sorted(set([0,1,2,3,len(ops)]))))
        def flat(t):return [t]*G.grid.n
        for m in (201,192):
            for h in (1,2):
                k=flat(1)
                k[i]=h
                k[hi[0]]=2
                targeted(f'history-{m}-{h}',0,k,[(i,(s.P8[h]^m)<<shift)],vac=True)
        for u in (0,1):
            targeted('slip',u,flat(3),[(i,7<<shift)])
        for m in (7,25):
            k=flat(3)
            for j in lo:k[j]=2
            for j in hi:k[j]=4
            targeted('wide-'+str(m),1,k,[(i,(m<<shift)|3)], [~i,*lo,i,~i,i,~i,i,~i,i,~i,i])
        k=flat(4)
        for j in lo+hi+[i]:k[j]=3
        for n,perm in enumerate(s.permutations([i]+hi)):
            targeted(f'false-{n}',1,k,[(i,1<<shift),*((j,7<<shift) for j in hi)],
                     [~j for j in perm]+[i,y,*hi,i,y,*hi,i])
        for m in (31,63,2296,967):
            targeted(f'code-{m}',2,flat(3),[(i,m<<shift)])
        for u in (0,1,2):
            targeted('joint',u,flat(4),[(i,(1<<shift)|3),(y,1)])
        for active in (False,True):
            z=State(G,2,flat(3))
            ops=[~i if active else ~y,~i,i,y]*3
            items.append((f'split-{int(active)}',z,ops,[(0,i,7<<shift),(1,i,56<<shift)],[0,1,2,3,12]))
        for typ in ('invalid','cycle'):
            k=flat(3)
            if typ=='cycle':k[hi[0]]=4
            z=State(G,0,k)
            ops=[]
            for _ in range(8):
                a=ids[:]
                rng.shuffle(a)
                ops+=a
            items.append((typ,z,ops,[(0,i,(7 if typ=='cycle' else 25)<<shift)],
                          [j*G.n for j in range(9)]))
        for u in (0,1,2):
            z=State(G,u)
            ops=[]
            for t in range(4):ops+=calls(ids,t+1,'X1',rng)
            items.append(('clean',z,ops,[],[2*j*G.n for j in range(5)]))
        for u in (0,1,2):
            for plan in ('D3','R25','A3','X25'):
                for ip,p in enumerate((.016,.04)):
                    H=graph(8,f)
                    z=State(H,u)
                    b=shift+(18 if u==2 else 8)
                    ops=[]
                    faults=[]
                    cp=[0]
                    for t in range(1,19):
                        # In empty D3 service windows an explicit attempt is
                        # absent. Coalesce all flips at the same stream cut.
                        for j in H.order34:
                            m=sum(1<<a for a in range(b) if rng.random()<p)
                            if m:faults.append((len(ops),j,m))
                        ops+=calls(H.order34,t,plan,rng)
                        if t%3==0:cp.append(len(ops))
                    items.append((f'noise-{plan}-{ip}',z,ops,faults,sorted(set(cp))))
    Random(3450012).shuffle(items)
    attempts=bytearray()
    faults=bytearray()
    cases=[]
    labels={}
    for ix,(label,z,ops,fs,cp) in enumerate(items):
        G=z.G
        idx=f'{ix+1:04d}'
        labels[idx]=label
        cases.append(dict(id=idx,L=G.L,wire=G.full,u=z.u,initial=z.blob().hex(),
                          attempts=[len(attempts)//A.size,len(ops)],
                          faults=[len(faults)//F.size,len(fs)],checkpoints=cp))
        for a in ops:attempts.extend(A.pack(G.byid[~a if a<0 else a],int(a<0)))
        for t,a,m in fs:faults.extend(F.pack(t,G.byid[a],m))
    with zipfile.ZipFile(ZIP,'w') as q:
        for name,b in zip(names,[(ROOT/names[0]).read_bytes(),json.dumps(dict(cases=cases),
                       separators=(',',':')).encode(),attempts,faults]):
            q.writestr(zipfile.ZipInfo(name),b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    assert ZIP.stat().st_size<10**6
    return labels

def second(G,u,b):
    # Independent stream reader: scalar guard per request, same frozen
    # R32 arithmetic kernel and R33 W8 predicate, no cached quarantine.
    f=G.full
    n=1 if u<2 else 3
    stride=n+5+f
    ph,lv,k,w=G.start(ALG[u])
    for j,i in enumerate(G.order34):
        x=int.from_bytes(b[j*stride:(j+1)*stride],'little')
        ph[i]=x%256**n
        lv[i]=s.decode(ph[i],ALG[u])
        k[i]=(x>>(8*n))&0xffffffff
        w[i]=((x>>(8*n+32))&7)|(((x>>(8*n+40))&7)<<3)
    def attempt(i,r):
        if r:
            s.repair(G,i,ALG[u],ph,lv)
        elif s.allowed(G,i,lv) and (u!=1 or not s.quarantine(G,i,lv)):
            w[i]=G.dev.local[i&1](i,w,lv,lv[i])[0]
            k[i]+=1
            lv[i]=(lv[i]+1)%3
            ph[i]=C[u][lv[i]]
    def flip(i,m):
        ph[i]^=m>>(3+3*f)
        lv[i]=s.decode(ph[i],ALG[u])
        w[i]^=m&((1<<(3+3*f))-1)
    def snapshot():
        return b''.join((ph[i]+(k[i]+((w[i]&7)<<32)+((w[i]>>3)<<40))*256**n
                         ).to_bytes(stride,'little') for i in G.order34)
    return attempt,flip,snapshot

def replay(labels):
    checks=0
    frames=[]
    report=[]
    history={}
    with zipfile.ZipFile(ZIP) as ar:
        assert ar.namelist()==names and ar.testzip() is None
        assert ar.read(names[0])==(ROOT/names[0]).read_bytes()
        cases=json.loads(ar.read(names[1]))['cases']
        attempts=ar.read(names[2])
        faults=ar.read(names[3])
    for ix,c in enumerate(cases):
        idx,u,f=c['id'],c['u'],c['wire']
        label=labels[idx]
        G=graph(c['L'],f)
        ids=G.order34
        i=G.grid.id((-1,0,0))
        start=bytes.fromhex(c['initial'])
        z=State(G,u)
        z.load(start)
        attempt,flip,snapshot=second(G,u,start)
        assert z.blob()==snapshot()==start
        a,n=c['attempts']
        b,m=c['faults']
        fs=defaultdict(list)
        for j in range(b,b+m):
            t,j,x=F.unpack_from(faults,j*F.size)
            assert 0<=t<=n and x<1<<(3+3*f+(18 if u==2 else 8))
            fs[t].append((ids[j],x))
        points=[]
        for t in range(n+1):
            if t in fs:
                z.flip(fs[t])
                for x,y in fs[t]:flip(x,y)
            if t in c['checkpoints']:
                snap=z.blob()
                assert snapshot()==snap,(idx,t)
                frames.append(f'{sha(snap)}  {idx}/{t}\n')
                points.append([t,z.ph[i],z.k[i],z.words.get(i,0),z.count[3],z.lock() or '-'])
                if t==1 and label.startswith('history'):
                    state=tuple((z.ph[j],z.words.get(j,0)) for j in ids)
                    assert history.setdefault((f,label[:-1]),state)==state
                if t==2 and label.startswith('code-'):
                    assert z.ph[i]=={31:0,63:63,2296:2296,967:s.P18[2]}[int(label[5:])]
                if t==2 and label.startswith('wide'):assert z.ph[i]==0 and z.k[i]==3
                if t==2 and label.startswith('split'):assert z.ph[i]==(0 if label=='split-1' else 63)
                if t==3 and label in ('slip','joint','code-967'):assert z.mem
            if t==n:break
            j,r=A.unpack_from(attempts,(a+t)*A.size)
            assert r in (0,1)
            j=ids[j]
            z.run([~j if r else j])
            attempt(j,r)
        if label=='clean':
            assert not z.warn and not z.mem and not z.count[1]
            assert all(z.words.get(v,0)==G.word(v,z.k[v]) for v in ids)
        if label.startswith('false'):assert z.count[1]==1 and z.ph[i]==248
        if label in ('cycle','invalid'):
            assert z.lock()==label and points[-1][4]==points[-2][4]
        checks+=n
        report.append(dict(id=idx,label=label,wire=f,model=ALG[u],n=n,faults=m,points=points,
                           actions=z.count[:4],mem=z.mem,warn=z.warn))
    assert checks*A.size==len(attempts)
    assert sum(r['faults'] for r in report)*F.size==len(faults)
    (ROOT/'frames.sha256').write_text(''.join(frames))
    (ROOT/'mapping.json').write_text(json.dumps(report,separators=(',',':'))+'\n')
    print('stride cross-check',len(cases),checks,len(frames),ZIP.stat().st_size,sha(ZIP.read_bytes()))
if __name__=='__main__':replay(generate())
