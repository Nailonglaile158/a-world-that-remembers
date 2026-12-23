"""Generate fixed inputs and replay the byte stream using two local evaluators."""
from core36 import *
from burst36 import damage
import zipfile,json
from collections import defaultdict
from itertools import product
A=struct.Struct('<HB')
F=struct.Struct('<IHI')
ZIP=ROOT/'AGY-blind.zip'
NAMES=['BLIND_SPEC.md','index.json','attempts.bin','faults.bin']

def r24(m,f,name):
    origin=next(u for n,_,u in r.old.fixtures(24) if n==name)
    nxt=r.old.advance(origin,False)
    assert (-5,1,'h') in r.old.grad(origin[0])
    z=Board(12,f,m)
    G=z.G
    i,j=G.grid.id((-3,0,0)),G.grid.id((-3,1,0))
    ahead={j}
    if name=='R028':ahead.update(sorted(set(G.near[i])-{j})[::2])
    def val(u,e):return r.pack(m,int(e in u[0]),int(e in u[1]))
    for v in z.ids:
        x,y,a=G.grid.pos(v)
        e=x-2,y,'hn'[a]
        h=int(v in ahead)
        z.k[v]=z.lv[v]=h
        z.ph[v]=CODE[h]
        z.words[v]=val(nxt if h else origin,e)+(val(origin,e)<<z.w if f else 0)
    expected=val(nxt,(-5,0,'h'))+(val(origin,(-5,0,'h'))<<z.w if f else 0)
    assert z.local[0](i,z.words,z.lv,0)[0]==expected
    return z,i,j,ahead
def inputs():
    rng=Random(SEED+60000000)
    cases=[]
    def add(label,z,ops,flips,marks):
        assert marks[0]==0 and max(marks)<=len(ops)
        cases.append((label,z,ops,flips,sorted(set(marks+[len(ops)]))))
    for m,f in product((2,3,4),(0,1)):
        for name in ('R008','R028'):
            z,i,j,ahead=r24(m,f,name)
            b=[x for x in z.ids if x not in ahead and x!=i]
            c=sorted(ahead)
            rng.shuffle(b);rng.shuffle(c)
            ops=[~j,i]+b+c
            mask=(((1<<(r.ORDER[m]-1))-1)<<(z.w if f else 0))+(31<<z.b)
            for h in (0,1):
                add(name+'-'+str(h),z,ops,[(0,j,mask*h)],[0,1,2,len(b)+2])
        z=cut(f,m,4,10)
        ids=z.ids
        def one(label,fs,prefix=(),age=4):
            zz=cut(f,m,age,10)
            service=[~i for i in ids]
            rng.shuffle(service)
            order=layer_order(zz,prefix,Random(53))
            add(label,zz,service+order,[(0,j,v) for j,v in fs.items()],
                [0,len(ids),len(ids)+len(r.fld.LEFT)+1,len(ids)+len(ids)//2])
        for h in range(r.ORDER[m]):
            masks=defaultdict(int)
            for t in rng.sample(range(15*z.b),h):
                masks[z.G.grid.id(r.fld.VPLUS[t//z.b])]^=1<<(t%z.b)
            for e in K:masks[z.G.grid.id(e)]|=31<<z.b
            one(f'protected-{h}',masks)
        def edits(group,mask):
            return {z.G.grid.id(e):(mask>>(t*z.w))%2**z.w for t,e in enumerate(group)}
        for j,prefix in enumerate(((X,Y,Q),(Q,Y,X))):
            one(f'pair-{j}',edits((X,Y),{2:11,3:107,4:219}[m]),prefix)
            one(f'orderA-{j}',edits(K,{2:577,3:99331,4:798723}[m]),prefix)
            one(f'orderB-{j}',edits(K,{2:1154,3:100355,4:798723}[m]),prefix,5)
        if m==3:
            for n in (1157120,1165312):
                for prefix in ((U,),(Q,)):
                    one(f'bridge-{n}-{prefix[0][2]}',edits(K,n),prefix)
        for style,group in (('zero',(X,)),('zero',(X,Y)),('invert',(X,)),
                            ('invert',(X,Y)),('invert',(X,Y,Q)),(3 if m==2 else 11,(X,Y))):
            one(f'burst-{style}-{len(group)}',damage(z,group,style),group)
        for mask in (31,63,967):
            flat=Board(10,f,m,[3]*z.G.grid.n)
            x,y=z.G.grid.id(X),z.G.grid.id(Y)
            ops=[~x,~y,x,y]*4
            add(f'joint-{mask}',flat,ops,[(0,x,(mask<<z.b)+(1<<z.b)-1)],[0,1,2,3,4])
        for L,plan in product((10,12),PLANS):
            z=Board(L,f,m)
            ops=[];flips=[];marks=[0]
            for t in range(1,10):
                for v in z.ids:
                    u=sum(1<<b for b in range(z.b+18) if rng.random()<.035)
                    if u:flips.append((len(ops),v,u))
                ops.extend(eng.calls(z.ids,t,plan,rng))
                if t%3==0:marks.append(len(ops))
            add('tape-'+plan,z,ops,flips,marks)
    Random(SEED+60000001).shuffle(cases)
    return cases

def write():
    check()
    attempts=bytearray()
    faults=bytearray()
    index=[]
    labels={}
    for n,(label,z,ops,flips,cp) in enumerate(inputs(),1):
        idx=f'{n:04d}'
        labels[idx]=label
        key=z.G.byid
        index.append(dict(id=idx,L=z.G.L,w=z.w,wire=z.f,initial=z.blob().hex(),
                          attempts=[len(attempts)//3,len(ops)],faults=[len(faults)//10,len(flips)],checkpoints=cp))
        for i in ops:attempts.extend(A.pack(key[~i if i<0 else i],int(i<0)))
        for t,i,u in flips:faults.extend(F.pack(t,key[i],u))
    with zipfile.ZipFile(ZIP,'w') as q:
        for name,b in zip(NAMES,[(ROOT/NAMES[0]).read_bytes(),json.dumps(dict(cases=index),
                    separators=(',',':')).encode(),attempts,faults]):
            q.writestr(zipfile.ZipInfo(name),b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    assert ZIP.stat().st_size<=10**6
    return labels

class Leaders:
    # R35 scalar evaluator expects an indicator for a leading address.
    def __getitem__(self,j):return int(self.lv[j]==self.target)

def independent(z,initial):
    # Manual byte reader and phase/commit logic. No compiled data tables.
    G,m,f=z.G,z.m,z.f
    ids=G.order34
    w=z.w
    k=[0]*G.grid.n
    ph=k.copy()
    reg=k.copy()
    lv=[3]*G.grid.n
    classlead=Leaders()
    classlead.lv=lv
    for j,i in enumerate(ids):
        off=(8+f)*j
        x=int.from_bytes(initial[off:off+8+f],'little')
        ph[i]=x&0xffffff
        lv[i]=s.ext_decode(ph[i])
        k[i]=(x>>24)&0xffffffff
        reg[i]=((x>>56)&255)+((x>>64)<<w)
    def snap():
        return b''.join((ph[i]+(k[i]<<24)+((reg[i]%(1<<w))<<56)+((reg[i]>>w)<<64)
                         ).to_bytes(8+f,'little') for i in ids)
    def edit(i,x):
        ph[i]^=x>>(w*(1+f))
        reg[i]^=x%(1<<(w*(1+f)))
        lv[i]=s.ext_decode(ph[i])
    def step(i,op):
        a=lv[i]
        if a==3:return
        if op:
            ph[i]=CODE[a]
        elif all(lv[j] in (a,(a+1)%3) for j in G.near[i]):
            classlead.target=(a+1)%3
            reg[i]=r.scalar(G,m,f,i,reg,classlead)[0]
            k[i]+=1
            lv[i]=(a+1)%3
            ph[i]=CODE[lv[i]]
    return snap,edit,step

def replay(labels):
    with zipfile.ZipFile(ZIP) as q:
        assert q.namelist()==NAMES and q.testzip() is None
        assert q.read(NAMES[0])==(ROOT/NAMES[0]).read_bytes()
        for token in ('P18','v9c','v9m','bridge','R008','orderA','D1','X25','expected','label'):
            assert all(token.encode() not in q.read(name) for name in NAMES[:2])
        cases=json.loads(q.read(NAMES[1]))['cases']
        ops=q.read(NAMES[2]); faults=q.read(NAMES[3])
    result=[];index=[];final={}
    for c in cases:
        idx,f=c['id'],c['wire']
        m={3:2,5:3,6:4}[c['w']]
        z=Board(c['L'],f,m)
        ids=z.ids
        label=labels[idx]
        initial=bytes.fromhex(c['initial'])
        z.restore(initial)
        snap,edit,step=independent(z,initial)
        assert z.blob()==snap()==initial
        a,n=c['attempts'];b,nf=c['faults']
        flips=defaultdict(list)
        for j in range(b,b+nf):
            t,u,v=F.unpack_from(faults,10*j)
            assert 0<=t<=n and v<1<<(z.b+18)
            flips[t].append((ids[u],v))
        track=[]
        for t in range(n+1):
            for i,x in flips.get(t,()):
                z.flip(i,x)
                edit(i,x)
            if t in c['checkpoints']:
                buf=z.blob()
                assert snap()==buf,(idx,t)
                index.append(f'{sha(buf)}  {idx}/{t}\n')
                track.append([t,z.success,z.repairs,s.lock(z.G,z.lv) or '-',len(delta(z)) if not label.startswith('R0') else None])
            if t<n:
                pid,op=A.unpack_from(ops,3*(a+t))
                i=ids[pid]
                z.run([~i if op else i])
                step(i,op)
        final[m,f,label,c['L']]=buf
        if label.startswith('R0'):
            assert z.success==len(ids) and not z.alarm
            assert z.repairs==int(label[-1])
        elif label.startswith(('protected','burst-zero-1','burst-invert-1','burst-invert-2')):
            assert z.success==len(ids) and not delta(z) and not z.memory
        elif label.startswith(('pair','burst-zero-2','burst-invert-3')):assert delta(z)
        elif label in ('bridge-1165312-1','orderB-1'):assert not delta(z)
        elif label in ('bridge-1165312-0','orderB-0'):assert delta(z)
        result.append(dict(id=idx,m=m,wire=f,L=c['L'],label=label,attempts=n,faults=nf,checkpoints=track))
    for m,f in product((2,3,4),(0,1)):
        for n in ('R008','R028'):assert final[m,f,n+'-0',12]==final[m,f,n+'-1',12]
        assert final[m,f,'orderA-0',10]!=final[m,f,'orderA-1',10]
    assert sum(v['attempts'] for v in result)*3==len(ops)
    assert sum(v['faults'] for v in result)*10==len(faults)
    (ROOT/'frames.sha256').write_text(''.join(index))
    (ROOT/'mapping.json').write_text(json.dumps(result,separators=(',',':'))+'\n')
    print('blind',len(cases),len(ops)//3,len(faults)//10,len(index),ZIP.stat().st_size,sha(ZIP.read_bytes()),flush=True)
def main():replay(write())
if __name__=='__main__':main()
