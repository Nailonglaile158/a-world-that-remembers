"""Compile fixed inputs, before replay. No results consumed."""
from raw import *
import csv
import zipfile
import random
import sys
from array import array
from itertools import product

def reference(name,T):
    with (ROOT.parent/'round28/cases.csv').open() as f:
        source=next(json.loads(r['initial'])['H'] for r in csv.DictReader(f) if r['id']==name)
    start={}
    for b,layer in enumerate('abc'):
        for x,y,t in source.get(layer,[]):
            j=x,y,int(t=='n')
            start[j]=start.get(j,0)|(1<<b)
    return start

def sync(initial,w,T):
    # Raw legal synchronous comparator only. Its first gradient also fixes the trigger.
    frames=[initial]
    for _ in range(T):
        s=frames[-1]
        a={e for e,v in s.items() if v&1}
        b={e for e,v in s.items() if v&2}
        def phi(x,y):
            l2,l,r,r2=[(i,y,0) in a for i in range(x-2,x+2)]
            d=(x,y-1,1) in a
            return (l2*l*(1-d)^r*r2^d*((x,y,1) in a)*(1-l)*(1-r)
                    ^((x-1,y,1) in a)*((x-1,y-1,1) in a)*(1-l2)*(1-l))
        verts={(x+t,y+z) for x,y,z in a for t in (0,1)}
        for x,y in verts:
            if phi(x,y):
                b.symmetric_difference_update(((x,y,0),(x-1,y,0),(x,y,1),(x,y-1,1)))
        frames.append({e:pack(w,int(e in b),int(e in a)) for e in a|b})
    return frames

def expand(core,r):
    a,b,c,d=core
    return [a-3*r,b+3*r,c-2*r,d+2*r]

def rings(grid,core,T,skip):
    order=array('I')
    ends=[]
    for r in range(T):
        a,b,c,d=expand(core,r)
        for y in range(c,d+1):
            i=grid.id((a,y,0))
            j=grid.id((b,y,1))+1
            if r and c+2<=y<=d-2:
                order.extend(range(i,i+6))
                order.extend(range(j-6,j))
            elif not r:
                order.extend(p for p in range(i,j) if p not in skip)
            else:
                order.extend(range(i,j))
        ends.append(len(order))
    return order,ends

def compile_inputs():
    assert sys.byteorder=='little'
    pool=array('I')
    faults=bytearray()
    tapes={}
    cases=[]
    core=[-6,6,-4,4]
    def append(seq):
        span=[len(pool),len(seq)]
        pool.extend(seq)
        return span
    def tape(key,T,style='offset',center=core,pair=(),suffix=False):
        grid=Grid(expand(center,T+int(suffix)*3))
        l,x,y,u,r=grid.special
        if style=='offset':
            front=[l,x,y]
            last=[r]
        else:
            front=list(map(grid.id,pair))
            last=[]
        order,ends=rings(grid,center,T,set(front+last))
        off,n=append(order)
        spans=[]
        cuts=[]
        for t in range(1,T+1):
            prefix=front[1:] if t==1 and last else front
            steps=[]
            if prefix:
                steps.append(append(prefix))
            steps.append([off,ends[T-t]])
            if last:
                steps.append(append(last*(1+(t==1))))
            spans+=steps
            cuts.append((cuts[-1] if cuts else 0)+sum(n for o,n in steps))
        if suffix:
            retry=[l,x,y,u,r] if style=='offset' else [grid.id(pair[0]),l,x,y,u,r]
            spans.append(append(retry*3+[grid.id((6+3*T+5,0,0))]))
        tapes[key]=dict(box=grid.box,spans=spans)
        return grid,cuts,sum(k for _,k in spans)
    def add(info,key,plan,w,full,mode,b,initial,f,cp):
        grid,cuts,total=plan
        if isinstance(initial,int):
            initial={i:pack(w,1,0) for i in K} if initial else {}
        rec=dict(tape=key,w=w,wire='full' if full else 'zero',mode=mode,bpc=b,
                 initial=sorted([grid.id(i),v] for i,v in initial.items()),
                 checkpoints=sorted(set([0,total]+cp)))
        cases.append((rec,info,[(j,grid.id(i),m) for j,i,m in f]))
    plan=tape('A',3)
    for w,bit,full,mode in product((2,3),range(2),range(2),range(2)):
        for prev in range(full+1):
            for m in range(1<<(2*w)):
                j=plan[1][1]
                edits=[]
                for h,i in enumerate((X,Y)):
                    v=(m>>(h*w))&((1<<w)-1)
                    if prev:
                        v=(v&4)|((v&1)<<1)|((v&2)>>1)
                    edits.append((j,i,v<<(prev*w)))
                add(['S1',bit,prev,m],'A',plan,w,full,mode,5,bit,edits,[j,j+3])
    for s in (1,2,3):
        key='B'+str(s)
        plan=tape(key,s,suffix=True)
        j=plan[1][-1]
        for b,full,e in product((5,8),range(2),(X,Y)):
            for m in range(1<<b):
                if b==8 and pop(m)>3:
                    continue
                add(['S2',s,e,m,0],key,plan,3,full,1,b,1,[(j,e,m<<(3+3*full))],[j,j+5])
    for ix,e in enumerate((X,Y)):
        key='C'+str(ix)
        plan=tape(key,3,'flat',pair=(e,),suffix=True)
        j=plan[1][-1]
        for b,full in product((5,8),range(2)):
            m=18 if b==5 else 7
            assert DECODE[b][m]==2
            add(['S2',3,e,m,1],key,plan,3,full,1,b,1,[(j,e,m<<(3+3*full))],[j,j+1])
    for n,T in ((110,24),(140,24),(196,55)):
        for w in (2,3):
            name='R'+str(n+198*(w-2))
            initial=reference(name,T)
            nxt=sync(initial,w,1)[1]
            j=min(e for e in initial.keys()|nxt.keys() if (nxt.get(e,0)^(initial.get(e,0)>>1))&1)
            i=min(window(j)-{j})
            key='D'+str(n)
            if w==2:
                pair=j,i
                plan=tape(key,T,'flat',[-25,25,-6,6] if T==24 else [-58,58,-6,7],pair)
            assert (j,i)==pair
            for full,hurt in product(range(2),repeat=2):
                add(['S3',name,T,j,i,hurt],key,plan,w,full,1,5,initial,
                    [(1,j,hurt*((1<<(w-1))-1))],[1,2,plan[1][1]])
    plan=tape('E',129)
    for q,p in enumerate((.01,.003)):
        for seed in range(32):
            rng=random.Random(3104000+q*1000+seed)
            stream=[(j,i,sum((rng.random()<p)<<h for h in range(14)))
                    for j in plan[1][:-1] for i in (X,Y)]
            for w,bit,full,mode in product((2,3),range(2),range(2),range(2)):
                for chan in ['E','P5','E+P5']+(['E+P8'] if w==3 and bit and mode else []):
                    b=8 if '8' in chan else 5
                    f=[]
                    for j,i,m in stream:
                        r=(m&((1<<w)-1)) | ((((m>>3)&((1<<w)-1))<<w) if full else 0)
                        d=((m>>6)&((1<<b)-1))<<(w*(1+full))
                        f.append((j,i,(r if 'E' in chan else 0)|(d if 'P' in chan else 0)))
                    add(['S4',bit,chan,p,seed],'E',plan,w,full,mode,b,bit,f,
                        [plan[1][31],plan[1][127]])
    random.Random(3100009).shuffle(cases)
    meta={}
    for i,(rec,info,f) in enumerate(cases):
        name=f'Z{i+1:05d}'
        rec['id']=name
        rec['faults']=[len(faults)//16,len(f)]
        meta[name]=info
        for row in f:
            faults.extend(struct.pack('<QII',*row))
    # Rename tape keys independently of case order.
    labels=list(tapes)
    random.Random(3100010).shuffle(labels)
    rename={k:f'T{i:02d}' for i,k in enumerate(labels)}
    for rec,_,_ in cases:
        rec['tape']=rename[rec['tape']]
    idx=dict(cases=[r[0] for r in cases],tapes={rename[k]:v for k,v in tapes.items()})
    payload={'BLIND_SPEC.md':(ROOT/'BLIND_SPEC.md').read_bytes(),'index.json':js(idx),
             'attempts.bin':pool.tobytes(),'faults.bin':bytes(faults)}
    with zipfile.ZipFile(ROOT/'AGY-blind.zip','w') as z:
        for k,v in payload.items():
            z.writestr(zipfile.ZipInfo(k,(2026,1,1,0,0,0)),v,compress_type=8,compresslevel=6)
    (ROOT/'mapping.json').write_bytes(js(meta))
    print('inputs',len(cases),len(pool),len(faults)//16,flush=True)

if __name__=='__main__':
    compile_inputs()
