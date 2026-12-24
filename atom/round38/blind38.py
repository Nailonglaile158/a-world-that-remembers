"""Main-side tape construction. No access to isolation directory."""
from freeze38 import ROOT,check,sha256
from engine38 import Board,PLANS,CASES,TARGET,TRUTH,core,WIT,distances,Sweep,ZERO,audit
from importance38 import flips
from random import Random
from math import log1p
from struct import Struct
from multiprocessing import get_context
import os,zipfile,json,time

OP=Struct('<HB');FAULT=Struct('<IHI');EVENT=Struct('<IHBBB')
def designs():
    out=[]
    def add(kind,family,n,f,plan,**params):
        out.append(dict(kind=kind,family=family,n=n,f=f,plan=plan,seed=38200000+len(out),**params))
    for fam,nums in CASES.items():
        for n in nums:
            for f in (0,1):
                for plan in PLANS:add('clean',fam,n,f,plan)
    for fam,n,t,x,y in WIT:
        for drop in range(-1,6):
            add('data',fam,n,0,'D1',t=t,x=x,y=y,drop=drop)
    dist=distances('NN',0)
    for plan in PLANS:
        for d in (0,1,2,max(dist.values())):
            for late in range(1+int(d>=2)):
                add('distance','NN',196,0,plan,t=55-max(0,d-1)+late,d=d)
    for fam,n in [('AB',110),('FO',140),('NN',195),('NN',196)]:
        for f in (0,1):
            for plan in PLANS:
                add('noise',fam,n,f,plan)
                out[-1]['seed']=390250023 if fam=='NN' and plan=='D1' else 38300000+n*10+PLANS.index(plan)
    assert len(out)==104
    Random(380410).shuffle(out)
    for j,a in enumerate(out,1):a['id']='B%03d'%j
    return out

def build(a,shadow=False):
    fam,n,f,plan,seed,kind=(a[key] for key in ('family','n','f','plan','seed','kind'))
    if shadow:plan='X25'
    T=TARGET[fam]
    z=Board(fam,n,f);G=z.G
    pos=G.grid.pos
    idx={i:j for j,i in enumerate(G.ids)}
    lv,ph,w,k=z.lv,z.ph,z.words,z.k
    initial=z.blob()
    order=Random(seed+200000000)
    pr=Random(seed).random;dr=Random(seed+100000000).random
    taps=Random(380000+int(a['id'][1:]))
    cp={0};frames=[];attempts=bytearray();faults=bytearray()
    success=sha256();aligned=sha256()
    dist=distances(fam,f)
    if kind=='data':
        u,v=(G.grid.id((a['x'],a['y']-p,0)) for p in (0,1))
        c_order=[j for j in G.ids if j not in (u,v)]+[u,v]
        keep=63 if a['drop']<0 else 63^(1<<a['drop'])
    if kind=='distance':
        source=next(i for i in G.ids if dist[i]==a['d'])
        reject=a['t']+max(0,a['d']-1)
    points=set({'AB':[11,12,13],'FO':[7,11,17],'NN':[19,20,21,37,38,44,50]}[fam])
    j=bad=done=0
    first=None;irregular=False;refused={};outputs={}
    for t in range(1,T+1):
        ed={}
        if kind=='noise':
            pm=flips(pr,G.ids,18,log1p(-.025))
            dm=flips(dr,G.ids,6,log1p(-.025))
            ed={i:(pm.get(i,0)<<6)|dm.get(i,0) for i in pm.keys()|dm.keys()}
        elif kind=='data' and t==a['t']:
            ed={u:sum(1<<b for m,b in enumerate((0,1,3,4)) if keep>>m&1),v:keep>>4}
        elif kind=='distance' and t==a['t']:ed={source:63<<6}
        for i,m in sorted(ed.items()):
            old=lv[i];z.flip(i,m);irregular|=lv[i]!=old
            faults.extend(FAULT.pack(j,idx[i],m))
        if kind=='data':
            if shadow:
                seq=iter(c_order)
                ops=[i if i<0 else next(seq) for i in core.eng.calls(G.ids,t,plan,order)]
            else:ops=[~i for i in G.ids]+c_order
        else:ops=core.eng.calls(G.ids,t,plan,order)
        if t in points or t==a.get('t'):cp.update((j,j+len(ops)))
        if t in (1,T//2,T):cp.add(j+taps.randrange(len(ops)))
        if kind=='distance' and t in (a['t'],reject):
            for step,i in enumerate(ops):
                if i==source or i in dict(G.ports):cp.update((j+step,j+step+1))
            first_pos=next(step for step,i in enumerate(ops) if i>=0 and (i==source or source in G.near[i]))
            cp.update((j+first_pos,j+first_pos+1))
        sw=None if irregular else Sweep(z)
        for i in ops:
            if j in cp:frames.append((j,sha256(z.blob()).hexdigest()))
            j+=1
            if i<0:
                i=~i
                attempts.extend(OP.pack(idx[i],1))
                if lv[i]!=3:ph[i]=core.CODE[lv[i]]
                continue
            attempts.extend(OP.pack(idx[i],0))
            if sw:
                trip=sw.evaluate(i)
                sw.advance(i,trip[2])
            else:
                if not core.s.allowed(G,i,lv):
                    refused.setdefault(i,t)
                    continue
                trip=G.local[i&1](i,w,lv,lv[i])
            new,g,old=trip
            want=z.ref[k[i]].get(i,ZERO)
            if trip!=want:
                bad+=1
                if not first:first=(t,pos(i),trip,want)
            w[i]=new;k[i]+=1;lv[i]=(lv[i]+1)%3;ph[i]=core.CODE[lv[i]]
            done+=1
            success.update(EVENT.pack(j,idx[i],old,g,new&((1<<z.w)-1)))
            if kind=='data':aligned.update(EVENT.pack(done,idx[i],old,g,new))
            if k[i]==T and i in dict(G.ports):outputs[i]=trip
        if kind=='clean':
            assert bad==0 and all(k[i]==t and w[i]==z.ref[t-1].get(i,ZERO)[0] and ph[i]==core.CODE[t%3] for i in G.ids)
        if kind=='data':aligned.update(z.blob())
    frames.append((j,sha256(z.blob()).hexdigest()))
    assert [x[0] for x in frames]==sorted(cp|{j})
    assert j*OP.size==len(attempts)
    bits=''.join(str((outputs[i][0]>>bit)&1) if i in outputs else '?' for i,bit in G.ports)
    truth=TRUTH[fam][CASES[fam].index(n)]
    info=dict(a,success=done,first_bad=first,bad=bad,bits=bits,truth=truth,ops=j,edits=len(faults)//FAULT.size)
    if kind=='clean':assert bits==truth and done==G.n*T
    if kind=='distance':
        assert not bad
        # Propagation across every point, not just one terminal.
        dist0={source:0};queue=[source]
        for i in queue:
            for h in G.near[i]:
                if h not in dist0:
                    dist0[h]=dist0[i]+1;queue.append(h)
        assert all(refused.get(i,T+1)==min(T+1,a['t']+max(0,d-1)) for i,d in dist0.items())
        observed=min(refused.get(i,T+1) for i,b in G.ports)
        assert observed==min(T+1,reject)
        info.update(source=pos(source),expected=reject,first_refusal=observed if observed<=T else None)
    if kind=='data':
        assert bits==({190:'11',196:'00',110:'00',140:'01'}[n] if a['drop']==-1 else truth)
        if a['drop']>=0:assert bad==0
        info['aligned']=aligned.hexdigest()
        if a['drop']==-1 and not shadow:
            other=build(a,True)[0]
            assert other['aligned']==info['aligned'] and other['bad']==bad
            info['same_C_X25']=other['aligned']
    x,X,y,Y=G.rect
    index=dict(id=a['id'],Lx=X-x+1,Ly=Y-y+1,wire=f,w=z.w,initial=initial.hex(),
               checkpoints=[v for v,h in frames])
    frames.append(('stream',success.hexdigest()))
    lines=''.join('%s  %s/%s\n'%(h,a['id'],v) for v,h in frames)
    return info,index,attempts,faults,lines

def main():
    check()
    evidence=audit()
    (ROOT/'audit.json').write_text(json.dumps(evidence,sort_keys=True,indent=2)+'\n')
    index=[];mapping=[];attempts=bytearray();faults=bytearray();frames=[]
    with get_context('spawn').Pool(int(os.getenv('R38_WORKERS','3'))) as pool:
        for info,row,op,ed,lines in pool.imap(build,designs()):
            row.update(attempts=[len(attempts)//3,len(op)//3],faults=[len(faults)//10,len(ed)//10])
            index.append(row);mapping.append(info);frames.append(lines)
            attempts.extend(op);faults.extend(ed)
            if len(index)%20==0:print('built',len(index),flush=True)
    files={'BLIND_SPEC.md':(ROOT/'BLIND_SPEC.md').read_bytes(),
           'index.json':(json.dumps(dict(cases=index),separators=(',',':'))+'\n').encode(),
           'attempts.bin':attempts,'faults.bin':faults}
    (ROOT/'mapping.json').write_text(json.dumps(mapping,sort_keys=True,indent=2)+'\n')
    (ROOT/'frames.sha256').write_bytes(''.join(frames).encode())
    with zipfile.ZipFile(ROOT/'AGY-blind.zip','w') as archive:
        for name,data in files.items():
            meta=zipfile.ZipInfo(name,(2020,1,1,0,0,0))
            meta.create_system=3;meta.external_attr=0o100644<<16
            archive.writestr(meta,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    print('built',len(index),len(attempts)//3,len(faults)//10,flush=True)
if __name__=='__main__':main()
