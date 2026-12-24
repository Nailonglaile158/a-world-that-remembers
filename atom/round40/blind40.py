"""Main-side raw recorder. No analysis or mapping goes into the archive."""
from guard40 import ROOT,check
import engine40 as e
import math,json,zipfile,struct
from hashlib import sha256
from random import Random
from collections import Counter,defaultdict
from struct import pack
from itertools import product

def board(size=10):
    if size==10:return e.fresh()
    z=e.c.Board(1,0,4,[4]*e.c.eng.graph(1,0).grid.n)
    for i in z.G.box:z.words[i]=0
    return z

def codes(mode):
    return (int(mode not in ('base','T11'))+
        2*int(mode in ('NAR','both','T11+NAR','T11+both','dummy'))+
        4*int(mode in ('H2s','both','T11+both')))

def flips(seed,p,n,wide):
    streams=[Random(seed+a).random for a in [0,10000,40000]]
    den=math.log1p(-p) if p else None
    while True:
        f=defaultdict(int)
        if p:
            for a,(w,count,start,shift) in enumerate([(18,n,0,6),(6,n,0,0),(11,n//2 if wide else 0,n,0)]):
                rng=streams[a]
                j=int(math.log1p(-rng())/den)
                while j<count*w:
                    f[start+j//w]^=1<<((j%w)+shift)
                    j+=1+int(math.log1p(-rng())/den)
        yield sorted(f.items())

def scheduled(r):
    mode=r.get('model','base')
    scene=r.get('scenario','absence')
    seed=r['seed'];ticket=mode.startswith('T11')
    wide=ticket or mode=='dummy'
    init=Random(seed+50000)
    tokens=[2047*init.randrange(2) for _ in range(100)] if wide else []
    order=Random(seed+30000)
    coin=Random(seed+20000)
    z=board();ids=z.ids;n=len(ids)
    X,Y=[ids.index(z.G.grid.id(x)) for x in [e.c.X,e.c.Y]]
    noise=flips(seed,r['ppm']/1e6,n,wide)
    agenda=defaultdict(list);idx=0;plans=[]
    if scene=='absence':
        name=r['plan'];rnd=Random(seed+20000+100000*e.ABS.index(name))
        for i in range(n):agenda[e.gap(name,rnd,0)].append(i)
    for t in range(1,r['final']+1):
        if scene=='absence':
            batch=agenda.pop(t,[])
            order.shuffle(batch)
            ops=[(2,i,0) for i in batch]
            for i in batch:agenda[t+e.gap(name,rnd,idx+1)].append(i)
            idx+=bool(batch)
            order.shuffle(batch)
            ops.extend((1,i,0) for i in batch)
        else:
            if scene=='hot':
                ops=[(1,i,0) for i in range(n) if i!=Y or coin.random()<.125]+[(1,X,0)]*3
            elif ticket:ops=[(3,i,0) for i in range(0,n,2)]
            else:ops=[(4,i,int(coin.random()<.125)) for i in range(0,n,2)]
            order.shuffle(ops)
        plans.append((next(noise),ops))
    return z,tokens,codes(mode),plans

def targeted():
    z=board();G=z.G
    X,U,Q,Y,L=[z.ids.index(G.grid.id(x)) for x in (e.c.X,e.raw.U,e.c.Q,e.c.Y,(-1,1,0))]
    def lag(*points):
        z=board()
        for a in points:
            i=z.ids[a]
            z.k[i]=3;z.ph[i]=z.lv[i]=0;z.words[i]=e.real(z,i)
        return z
    def ops(*points):return [(1,x,0) for x in points]
    for f in [8,5,1,0]:
        yield 'data','cut'+str(f),(lag(Q,Y),[],f,[([],ops(X)),([],ops(U)),([],ops(Q))])
    for j,(a,b) in enumerate([(27,3)]+[(27^v,3) for v in (1,2,8,16)]+[(27,3^v) for v in (1,2)]+[(31,0),(0,31),(0,0)]):
        v=G.grid.id((-1,-1,1))
        yield 'data','mask'+str(j),(lag(L),[],5,[([(X,a),(z.ids.index(v),b)],ops(X)),([],ops(L,X))])
    for j in range(10):
        yield 'data','repeat'+str(j),(lag(Y),[],[0,1,3,5,7][j%5],
                [([(X,(31 if j<5 else 63)<<6)],ops(X)) for _ in range(3)]+[([],ops(Y,X))])
    for j in range(16):
        a=j//8
        mask=[0,15,31,63,127,627,1984,2047][j%8]
        yield 'token','two'+str(j),(board(1),[2047*a],3,
            [([(2,mask)],[(3,0,0)]), ([(2,63)],[(3,0,0)])]+[([],[(3,0,0)])]*4)
    for j in range(12):
        if j<4:
            runs=[([(X,64)],[(5,X,0),(1,X,0)]), ([(X,128)] if j>=2 else [],[(6+j%2,X,0),(1,X,0)])]
        elif j<6:runs=[([(Y,k<<6)],ops(U)) for k in (7,56)]
        elif j<10:
            runs=[([(Y,k<<6)],[(2,Y,0)]) for k in ([967],[31,63],[3,5,7],[0,127])[j-6]]
            yield 'side','local'+str(j),(e.fresh(3),[],0,runs)
            continue
        else:
            runs=[([(Y,64)],[(5,Y,0)]), ([(Y,64)],[(2,Y,0)]), ([(Y,64)] if j==10 else [],[(6,Y,0)])]
        yield 'side','local'+str(j),(board(),[],[0,0,0,0,1,3,0,0,0,0,3,3][j],runs)

def record(cid,source,ref,ata,fta):
    z,tok,flags,windows=source
    n=len(z.ids);L=z.G.L;G=z.G
    def physical():return z.blob()+b''.join(pack('<H',a) for a in tok)
    first=physical()
    j=t=u=m=pre=success=0
    cache=65535;old=0
    cursor=len(ata)//4;fc=len(fta)//10
    stream=sha256();frames=[]
    faults=Counter()
    def mark():
        h=sha256(physical()+pack('<HIIIII',cache,old,t,u,m,pre)).hexdigest()
        frames.append((j,h))
    mark()
    for t,(changes,actions) in enumerate(windows,1):
        j+=1
        ata.extend(pack('<BHB',0,0,0));stream.update(pack('<IHBBBBB',j,0,0,0,0,0,0))
        for k,x in changes:
            if not x:continue
            fta.extend(pack('<IHI',j,k,x))
            if k<n:z.flip(z.ids[k],x)
            else:tok[k-n]^=x
        if not u and e.c.s.lock(G,z.lv):u=t
        for op,k,b in actions:
            j+=1
            ata.extend(pack('<BHB',op,k,b))
            if op in (3,4):
                a=e.arb(tok[k//2])[0] if op==3 else b
                if tok:tok[k//2]=2047*(1-a)
                k+=a
            i=z.ids[k]
            triple=(0,0,0)
            if op==2:
                e.repair(z,i);status=4
            elif op==5:cache=k;old=z.ph[i];status=5
            elif op in (6,7):
                assert cache==k
                if op==7:
                    status=8
                    if e.c.DEC[old]<3:z.lv[i]=e.c.DEC[old];z.ph[i]=e.c.CODE[z.lv[i]]
                else:
                    status=6+int(z.ph[i]!=old)
                    e.cas(z,i,old)
                cache=65535;old=0
            else:
                if flags&2:e.cas(z,i^1,z.ph[i^1])
                if e.offered(G,z,i):
                    triple=z.local[i&1](i,z.words,z.lv,z.lv[i])
                    if triple!=e.expected(z,i):u=u or t
                    m+=int(i in G.box);success+=1;status=1
                    e.grant(z,i,triple)
                else:
                    status=2
                    if flags&1:e.repair(z,i)
                    v=e.refresh(z,i) if flags&4 else None
                    if flags&8 and z.lv[i]<3 and all(z.lv[a]<3 for a in G.near[i]):
                        v=z.local[i&1](i,z.words,z.lv,z.lv[i])[2]
                    if v is not None:
                        if v!=e.real(z,i):u=u or t
                        z.words[i]=v;status=3
            stream.update(pack('<IHBBBBB',j,k,op,status,*triple))
            faults[status]+=1
        if not u:pre=m
        mark()
    if ref:
        assert (m,pre,success,u or t)==(ref['Ksuccess'],ref['K_pre'],ref['success'],ref['L_full']),(cid,m,pre,success,u,ref)
        if ref.get('footer'):assert sha256(z.blob()).hexdigest()==ref['footer']
    case=dict(id=cid,L=L,flags=flags,wide=int(bool(tok)),initial=first.hex(),attempts=[cursor,j],
              faults=[fc,len(fta)//10-fc],checkpoints=[p for p,_ in frames])
    lines=''.join('%s  %s/%d\n'%(h,cid,p) for p,h in frames)+stream.hexdigest()+'  '+cid+'/stream\n'
    return case,lines,dict(first=u,K_pre=pre,Ksuccess=m,success=success,status=dict(faults))

def selections():
    audit=json.loads((ROOT/'audit.json').read_bytes())
    jobs=[('clean',i,r,None) for i,r in enumerate(audit['clean']) if r.get('model')!='dummy']
    jobs.extend((g,h,None,v) for g,h,v in targeted())
    jobs.extend(('noise',k,audit[k],None) for k in ('damage','repeat'))
    a,b=json.loads((ROOT/'tracks.json').read_bytes())
    # Fixed replicates, no selection by outcomes.
    chosen=[r for r in a if r['ppm']==32000 and r['rep']==17 and r['plan'] in
            ('R25','P6','P6.5','P7','DOUBLE','D3','D1')]
    chosen+=[r for r in b if r['ppm']==26000 and r['rep']==17]
    jobs.extend(('noise',i,r,None) for i,r in enumerate(chosen))
    assert Counter(g for g,*_ in jobs)==dict(clean=52,data=24,token=16,side=12,noise=24)
    rand=Random(40999021)
    rand.shuffle(jobs)
    for cid,job in zip(rand.sample(range(10000000,100000000),len(jobs)),jobs):
        yield str(cid),job

def main():
    check()
    index=[];private={};ata=bytearray();fta=bytearray();rows=[]
    for cid,(group,label,ref,src) in selections():
        case,lines,meta=record(cid,scheduled(ref) if ref else src,ref,ata,fta)
        rows.append(lines);index.append(case)
        private[cid]=dict(group=group,label=label,details=meta,track=ref)
    parts={'BLIND_SPEC.md':(ROOT/'BLIND_SPEC.md').read_bytes(),
           'index.json':(json.dumps(dict(cases=index),separators=(',',':'))+'\n').encode(),
           'attempts.bin':bytes(ata),'faults.bin':bytes(fta)}
    with zipfile.ZipFile(ROOT/'AGY-blind.zip','w') as z:
        for name,content in parts.items():
            rec=zipfile.ZipInfo(name,(2000,1,1,0,0,0))
            rec.create_system=3;rec.external_attr=0o100644<<16
            z.writestr(rec,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    (ROOT/'mapping.json').write_text(json.dumps(private,sort_keys=True,indent=1)+'\n')
    (ROOT/'frames.sha256').write_text(''.join(rows))
    print(len(index),len(ata)//4,len(fta)//10,sum(len(r['checkpoints']) for r in index))
if __name__=='__main__':main()
