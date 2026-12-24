"""Private recorder. Only the protocol, numeric inputs and raw tapes enter the ZIP."""
from guard42 import ROOT,check
from engine42 import SIZES,RULES,SCHED,ports,pop,word,frame,seedof,around
from struct import pack
from random import Random
import math,json,zipfile
from hashlib import sha256
from collections import Counter
from itertools import product

def random_windows(L,r,s,f,ct):
    seed=seedof(L,r,s,65000,47,f,ct)
    noise=Random(seed).random
    sel=Random(seed+1).random
    exp=Random(seed+2).expovariate
    n=L*L;den=math.log1p(-.065)
    options=[i for i in range(n) for _ in range(4 if s=='edge' and len(around(L,i))<4 else 1)]
    windows=[]
    for _ in range(16):
        masks=[]
        j=int(math.log1p(-noise())/den)
        while j<n:
            masks.append(j)
            j+=1+int(math.log1p(-noise())/den)
        count=n
        if ct:
            clock=exp(n);count=0
            while clock<1:count+=1;clock+=exp(n)
        windows.append((masks,[options[int(sel()*len(options))] for j in range(count)]))
    return windows

def cases():
    for ct in (False,True):
        for L,r,s,f in product(SIZES,['hold'] if ct else RULES,SCHED,(0,2)):
            yield ('clock' if ct else 'sample',L,r,f,s,random_windows(L,r,s,f,ct))
    for L,r in product((1,2,3,4),RULES):
        n=L*L
        yield 'small',L,r,0,'',[([],[]),([0],[]),([],list(range(n))+list(reversed(range(n)))),(list(range(n)),[])]
    for L in SIZES:
        for f in [0,2]:
            q= L*L//(2 if not f else 4)
            cells=[i for i in range(L*L) if not f or i%L<L//2]
            yield 'limit',L,'hold',f,'',[(cells[:q-1],[]),([],[]),([cells[q-1]],[]),([cells[0]],[0])]
    for a in json.loads((ROOT/'boundary.json').read_bytes())['witnesses']:
        L=a['L'];r=a['rule']
        yield 'burst',L,r,0,'',[(a['seeds'],a['activation'])]
        yield 'split',L,r,3,'',[(a['split_seeds'],a['split_path'])]
        for field,items in a['deleted'].items():
            for x in items:
                k=x['omit']
                yield ('delete_'+field,L,r,3 if field=='split_seeds' else 0,k,
                       [(a[field][:k]+a[field][k+1:],x['path'])])
        if r!='copy':
            yield 'stripe',L,r,0,'',[(a['span_seeds'],a['span_build'])]+[([i],v) for i,v in a['span_extensions']]
            yield 'slide',L,r,3,'',[([i],v) for i,v in a['split_extensions']]

def record(cid,job,mirror,ops,faults):
    kind,L,r,f,detail,batches=job
    f^=mirror
    n=L*L;size=(n+7)//8
    full,left,states=frame(L)
    initial=state=states[f];part=2 if f>=2 else 1
    j=t=k=u=v=0;first=None
    off=len(ops)//2;ff=len(faults)//6
    raw=sha256();marks=[];lines=[]
    table=ports(L,r,'uniform')
    def snapshot():
        buf=state.to_bytes(size,'little')+pack('<IIIIII',t,k,u,v,a,b)
        lines.append(sha256(buf).hexdigest()+'  '+cid+'/'+str(j)+'\n')
        marks.append(j)
    a=b=0
    snapshot()
    for ids,actions in batches:
        for h in range(len(actions)+1):
            j+=1
            if h==0:
                i=65535;t+=1;k=0
                for p in sorted(ids):
                    faults.extend(pack('<IH',j,p))
                    state^=1<<p
                post=2
            else:
                i=actions[h-1];k+=1
                mask,bit,active=table[i]
                if state&mask in active:state^=bit
                post=(state>>i)&1
            ops.extend(pack('<H',i));raw.update(pack('<IHB',j,i,post))
            diff=initial^state
            a=pop(diff) if part==1 else pop(diff&left)
            b=0 if part==1 else pop(diff&(left^full))
            if not u and max(a,b)*2*part>=n:u=t;v=k;first=hex(state)
            if h in (0,1,len(actions)//2,len(actions)) or j%128==0:snapshot()
    if kind.startswith('delete_'):assert not u
    if kind in ('burst','split','stripe','slide','limit'):assert u
    if kind=='limit':assert (u,v)==(3,0)
    lines.append(raw.hexdigest()+'  '+cid+'/stream\n')
    obj=dict(id=cid,L=L,gate=RULES.index(r),parts=part,initial=initial.to_bytes(size,'little').hex(),
        actions=[off,j],faults=[ff,len(faults)//6-ff],checkpoints=marks)
    meta=dict(group=kind,rule=r,L=L,form=f,detail=detail,first=[u,v],first_state=first,end=hex(state))
    return obj,meta,''.join(lines)

def main():
    check()
    rng=Random(42032099)
    jobs=[(k,job,m) for k,job in enumerate(cases()) for m in (0,1)]
    rng.shuffle(jobs)
    ops=bytearray();flips=bytearray();index=[];lines=[];private={};pairs={}
    for cid,(k,job,m) in zip(rng.sample(range(10000000,100000000),len(jobs)),jobs):
        entry,ref,text=record(str(cid),job,m,ops,flips)
        index.append(entry);lines.append(text)
        ref['pair']=k;private[str(cid)]=ref
        if k in pairs:
            prev=pairs.pop(k)
            assert ref['first']==prev['first'] and int(ref['end'],16)^int(prev['end'],16)==(1<<(ref['L']**2))-1
        else:pairs[k]=ref
    assert not pairs
    contents={'BLIND_SPEC.md':(ROOT/'BLIND_SPEC.md').read_bytes(),
        'index.json':(json.dumps(dict(cases=index),separators=(',',':'))+'\n').encode(),
        'actions.bin':bytes(ops),'faults.bin':bytes(flips)}
    with zipfile.ZipFile(ROOT/'AGY-blind.zip','w') as z:
        for name,data in contents.items():
            rec=zipfile.ZipInfo(name,(2000,1,1,0,0,0))
            rec.create_system=3;rec.external_attr=0o100644<<16
            z.writestr(rec,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    (ROOT/'mapping.json').write_text(json.dumps(private,sort_keys=True,indent=1)+'\n')
    (ROOT/'frames.sha256').write_text(''.join(lines))
    print(len(index),len(ops)//2,len(flips)//6,sum(len(x['checkpoints']) for x in index),
        Counter(x['group'] for x in private.values()))
if __name__=='__main__':main()
