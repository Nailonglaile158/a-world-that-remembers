"""Round 18. Immutable words, rewrites indexed by old slots."""
import csv, gzip, hashlib, json, os
from collections import Counter, defaultdict
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
assert __debug__
for lock in ('design.sha256','spec.sha256'):
    for line in Path(lock).read_text().splitlines():
        digest, name = line.split()
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == digest
spec = json.loads(Path('inputs.json').read_text())
with open('cases.csv') as stream:
    jobs = [(t,v,k,int(n)) for t,v,k,n in list(csv.reader(stream))[1:]]
legal = {'0','1'} | {a+str(i)+b for a in 'RF' for i in range(4) for b in '01'}

def unpack(item):
    f,a,b = item
    return f,tuple(a),tuple(b)

def bit(x):
    return int(x[-1])

def toggle(x):
    return x[:-1]+str(1-bit(x))

def move(w,received):
    frozen=w  # after intervention, before exchange. w below supplies only the new carry.
    if received!='-':
        w=(w[0][:2]+received,)+w[1:]
    n=len(w)
    r,q=[next(i for i,x in enumerate(w) if x.startswith(a)) for a in 'RF']
    d=(q-r-1)%n
    slots=[[x] for x in w]
    if d<2:
        slots[r],slots[q]=slots[q],slots[r]
        if d:
            j=(r+1)%n
            slots[j]=[toggle(w[j])]
        birth=('1000','0100','0010','0001')[2*bit(w[r])+bit(w[q])]
        slots[q].extend(birth[:2])
        slots[(r-1)%n].extend(birth[3:1:-1])
        delta=4
    else:
        delta=0
        for i,j in [(r,(r+1)%n),(q,(q-1)%n)]:
            a,c,b=w[i]
            assert len(w[j])==1
            if c=='3':
                slots[i]=[]
                delta-=1
                slots[j]=[a+'0'+str(int(b)^bit(w[j]))]
            else:
                behind=(2*i-j)%n
                y=bit(frozen[behind])
                x=bit(frozen[j])
                slots[i]=[str((1-x) ^ (int(b) & y))]
                slots[j]=[a+str(int(c)+1)+b]
    out=tuple(x for cells in slots for x in cells)
    first=next(i for i,z in enumerate(slots) if z)
    assert first<=2 and out[0]==slots[first][0] and len(out)==n+delta
    return out

def step(s):
    f,a,b=s
    side=('A' if len(a[0])==3 else '')+('B' if len(b[0])==3 else '')
    g=f
    if side=='AB':
        raw=b[0][-1]+a[0][-1]
    elif side=='A':
        g,raw=bit(a[0]),str(f)+'-'
    elif side=='B':
        g,raw=bit(b[0]),'-'+str(f)
    else:
        raw='--'
    got=raw
    return (g,move(a,got[0]),move(b,got[1])),(side or '-',raw,got,g)

def see(s):
    f,a,b=s
    return str(bit(a[0])^bit(a[-1])^f)+str(bit(b[0])^bit(b[-1]))

def project(w):
    return tuple(x[:-1] for x in w)

def isolate(x,y,only_b=False):
    for j in ([2] if only_b else [1,2]):
        assert project(x[j])==project(y[j])

def key(s):
    return str(s[0])+'|'+','.join(s[1])+'|'+','.join(s[2])

def dist(x,y):
    assert len(x)==len(y)
    return sum(a!=b for a,b in zip(x,y))

def probe(s,j):
    a=list(s)
    a[j]=(toggle(a[j][0]),)+a[j][1:]
    return tuple(a)

archive={}
reads={}
natural={}
events={}
pairs={}
tests={}
endpoints={}
injuries={}
metrics={}
gates={}
transfers={}
bins={}
safety=defaultdict(list)

def trace(path,initial,steps,paper=False):
    variant=path.split('/')[0]
    assert spec['variants']=={'E3':0} and variant=='E3'
    assert path not in archive
    sha=hashlib.sha256()
    states=[]
    edges=[]
    peak=0
    s=initial
    reference=[kinematic(w) for w in initial[1:]]
    for t in range(steps+1):
        for w in s[1:]:
            assert set(w)<=legal and sum(x[0]=='R' for x in w)==sum(x[0]=='F' for x in w)==1
        assert s[0] in (0,1)
        assert reference==[kinematic(w) for w in s[1:]],(path,t)
        states.append(s)
        peak=max(peak,len(s[1])+len(s[2]))
        hot=not paper and peak>=128
        if hot:
            safety[variant].append(path)
        token=key(s)
        sha.update((token+'\n').encode())
        if hot or t==steps:
            frames.writerow([path,t,token,see(s),'','','',''])
            break
        reference=list(map(propagate,reference))
        nxt,ev=step(s)
        edges.append(ev)
        frames.writerow([path,t,token,see(s),*ev])
        s=nxt
    archive[path]=dict(last=t,peak=peak,hit=hot,sha256=sha.hexdigest())
    return states,edges

def kinematic(w):
    # This 5-tuple describes the entire E2 projected word from its physical seam.
    r,q=[next(i for i,x in enumerate(w) if x.startswith(a)) for a in 'RF']
    return len(w),r,q,int(w[r][1]),int(w[q][1])

def propagate(z):
    # E2 geometry without bits. Count insertions/removals before each destination.
    n,r,q,c,d=z
    if (q-r-1)%n<2:
        def shift(i):
            return i+2*(q<i)+2*((r-1)%n<i)
        return n+4,shift(q),shift(r),c,d
    deleted=[pos for pos,phase in [(r,c),(q,d)] if phase==3]
    def rank(i):
        return i-sum(k<i for k in deleted)
    return n-len(deleted),rank((r+1)%n),rank((q-1)%n),(c+1)%4,(d+1)%4

def paper_checks(v,k,n):
    base=v+'/check/'+k
    if k=='KM':
        assert n==2048 and spec['paper'][k]=='ALL'
        return
    assert k=='KT' and n==4
    # Transcribed temporal trails from section 3.1, not generated by move().
    table=[('111','010','101','11','11'),('101','111','010','00','11'),
           ('111','010','101','01','01'),('010','111','010','10','11')]
    obs=[]
    for i,(a,b,c,o0,o1) in enumerate(table):
        h,p=divmod(i,2)
        q=1-p
        path=base+'/'+str(h)+'/P'+str(p)
        ss,edges=trace(path,probe(unpack(spec['paper'][k][h]),p+1),4,True)
        assert [e[0] for e in edges]==['AB','-','-','-']
        for t,state in enumerate(ss):
            u=min(t,3)
            center=['0']*(8-2*t)
            A=list(a[:u])+['R%d%d'%(t%4,p if t else q)]+center+['F%d0'%(t%4)]+['1']*u+[str(h)]
            B=list(b[:u])+['R%d%d'%(t%4,q if t else p)]+center+['F%d1'%(t%4)]+list(c[:u][::-1])
            assert state==(0,tuple(A),tuple(B)),(path,t,state)
        bits=''.join(map(see,ss))
        assert bits==o0+o1*4
        obs.append(bits)
    xor=''.join(str(sum(map(int,col))%2) for col in zip(*obs))
    assert xor=='0010101010'
    tests[base]=dict(exact=True,frames=20,streams=obs,xor=xor,first=''.join(z[2] for z in obs))

def hurt(s,i,mode):
    f,a,b=s
    return f,a[:i]+((toggle(a[i]),) if mode=='flip' else ())+a[i+1:],b

def census(path,ss,ev):
    count={}
    prior=None
    cross={}
    for t,(side,raw,got,g) in enumerate(ev):
        if side=='-':
            continue
        label='dual' if side=='AB' else (prior[0]+side if prior else 'first'+side)
        row=count.setdefault(label,dict(events=0,changed=0,raw=0,got=0,wait=Counter()))
        row['events']+=1
        row['changed']+=int(ss[t][0]!=g)
        for i in range(2):
            if raw[i]!='-':
                old=ss[t][i+1][0][-1]
                row['raw']+=int(raw[i]!=old)
                row['got']+=int(got[i]!=old)
        if len(side)==1:
            if prior:
                row['wait'][str(t-prior[1])]+=1
                assert prior[2]==ss[t][0]
                if prior[0]!=side:
                    cross[label,prior[1],t]=ss[t][0]
            prior=side,t,g
    events[path]=count
    return cross

def dynamics(ss):
    seen={}
    loop=None
    for i,s in enumerate(ss):
        if s in seen:
            loop=[seen[s],i-seen[s]]
            break
        seen[s]=i
    grow=next((i for i,s in enumerate(ss[:257]) if min(map(len,s[1:]))>=16),None)
    good=len(ss)==2049 and grow is not None and (loop is None or loop[1]>16)
    rings=[]
    for j in (1,2):
        w=[s[j] for s in ss]
        lens=list(map(len,w))
        windows=[]
        for t in [1024,1536]:
            a=lens[t:t+512]
            ds=[y-x for x,y in zip(a,lens[t+1:t+513])]
            z=[sum(a),sum(16<=x<=64 for x in a),sum(x>0 for x in ds),sum(x<0 for x in ds)]
            good=good and z[1]>=256 and min(z[2:])>0
            windows.append(z)
        good=good and abs(windows[0][0]-windows[1][0])<=2048
        ix=[t for t,(x,y) in enumerate(zip(lens,lens[1:])) if y>x]
        gaps=Counter(str(y-x) for x,y in zip(ix,ix[1:]))
        if loop:
            t,p=loop
            block=w[t:t+p]
            per=next(k for k in range(1,p+1) if p%k==0 and block==block[k:]+block[:k])
        else:
            block=w[1024:]
            per=next((k for k in range(1,len(block)//2+1) if block[k:]==block[:-k]),None)
        late=lens[1024:]
        rings.append(dict(period=per,gaps=gaps,windows=windows,late=[min(late),max(late)] if late else None))
    return dict(loop=loop,growth=grow,rings=rings,G2=good)

def lev(x,y):
    row=list(range(len(y)+1))
    for i,a in enumerate(x,1):
        new=[i]
        for j,b in enumerate(y,1):
            new.append(min(row[j]+1,new[-1]+1,row[j-1]+(a!=b)))
        row=new
    return row[-1]

def edit(x,y):
    ds=[lev(x[j],y[j]) for j in (1,2)]
    den=sum(max(len(x[j]),len(y[j])) for j in (1,2))
    return [*ds,den,int(x[0]!=y[0])]

def record(p,ss,T):
    if len(ss)<=T or archive[p]['hit']:
        return
    root=p+'/'+str(T)
    i=4%len(ss[T-64][1])
    a=ss[T-64][1]
    valid=min(i,len(a)-i)==4 and len(a[i])==1
    endpoints[root]=dict(cell=a[i],target=valid)
    ref={}
    for mode in ('clean','flip','cut'):
        tag=root+'/'+mode
        s=ss[T]
        if mode!='clean':
            if not valid:
                continue
            arr,_=trace(tag,hurt(ss[T-64],i,mode),64)
            diffs=[[],[],[]]
            for t,y in enumerate(arr):
                x=ss[T-64+t]
                isolate(x,y,mode=='cut')
                for col,flag in enumerate((x[0]!=y[0],x[2]!=y[2],see(x)[1]!=see(y)[1])):
                    if flag:
                        diffs[col].append(t)
            if archive[tag]['hit']:
                continue
            edits=[edit(ss[T-64+t],arr[t]) for t in (16,64)]
            injuries[tag]=dict(first=[c[0] if c else None for c in diffs],field=len(diffs[0]),edits=edits,
                               local=all(2*(u+v)<=d for u,v,d,_ in edits))
            s=arr[-1]
        for j,road in enumerate(('N','P0','P1')):
            name=tag+'/'+road
            seq,_=trace(name,probe(s,j) if j else s,15 if j else 31)
            if not j:
                bare=seq
            for t,x in enumerate(seq):
                isolate(x,bare[t])
                if mode=='clean':
                    isolate(x,ss[T+t])
                else:
                    isolate(x,ref[road][t],mode=='cut')
            if mode=='clean':
                ref[road]=seq
            if not archive[name]['hit']:
                reads[name]=''.join(map(see,seq))
        if tag+'/P0' in reads and tag+'/P1' in reads:
            reads[tag+'/J']=reads[tag+'/P0']+reads[tag+'/P1']

def evaluate(v,group):
    name=v+'/'+group
    paths=[name+'-'+str(i) for i in range(2)]
    x,y=[natural[p] for p in paths]
    for a,b in zip(x,y):
        isolate(a,b)
    a,b=[pairs[p] for p in paths]
    assert a.keys()==b.keys()
    transfers[name]={d:[sum(k[0]==d for k in a),sum(k[0]==d and a[k]!=b[k] for k in a)] for d in ('AB','BA')}
    g2=all(metrics[p]['G2'] for p in paths)
    ok={'flip':True,'cut':True}
    lines={}
    for t in spec['times']:
        roots=[p+'/'+str(t) for p in paths]
        clean=[p+'/clean/' for p in roots]
        ready=all(p+r in reads for p in clean for r in ('N','J'))
        if not ready:
            lines[str(t)]=None
            ok={'flip':False,'cut':False}
            continue
        eq=x[t]==y[t]
        dn,dj=[dist(reads[clean[0]+r],reads[clean[1]+r]) for r in ('N','J')]
        weight=sum(sum(map(int,c))%2 for c in zip(*(reads[p+r] for p in clean for r in ('P0','P1'))))
        lines[str(t)]=dict(merged=eq,field_only=not eq and x[t][1:]==y[t][1:],
                           N_collision=not eq and dn==0,J_collision=not eq and dj==0,
                           zero_only=bool(dn and dj and not weight),N=dn,J=dj,interaction=weight,
                           G3=bool(not eq and dn and dj and weight))
        for mode in ok:
            for h,root in enumerate(roots):
                tag=root+'/'+mode
                if tag not in injuries or not injuries[tag]['local']:
                    ok[mode]=False
                for road in ('N','J'):
                    if tag+'/'+road not in reads:
                        ok[mode]=False
                        continue
                    z=reads[tag+'/'+road]
                    u,w=[reads[clean[m]+road] for m in (h,1-h)]
                    d,e=dist(z,u),dist(z,w)
                    i,j=dist(z[::2],u[::2]),dist(z[::2],w[::2])
                    win=d<e and d<=16
                    rescue=i>=j and d<e
                    rec=dict(own=d,other=e,Aown=i,Aother=j,exact=d==0,tie=d==e,far=d>e,
                             over=d<e and d>16,win=win,NNrescue=rescue,rescue=rescue and win)
                    injuries[tag][road]=rec
                    ok[mode]=ok[mode] and win
                    bucket='/'.join((v,group.split('-')[0],mode,str(t),road))
                    row=bins[bucket]
                    row['valid']+=1
                    row['hist'][str(d)]+=1
                    for field in ('exact','tie','far','over','win','NNrescue','rescue'):
                        row[field]+=int(rec[field])
    gates[name]=dict(G2=g2,G3=all(r is not None and r['G3'] for r in lines.values()),
                     G4=ok['flip'],cut=ok['cut'],times=lines)

def verdict(v):
    prefix=v+'/'
    paths=[p for p in archive if p.startswith(prefix) and '/check/' not in p]
    groups={p.split('/')[1]:z for p,z in gates.items() if p.startswith(prefix)}
    one={g:sorted(p for p,z in groups.items() if z[g]) for g in ('G2','G3','G4','cut')}
    cum={}
    pool=set(groups)
    for g in ('G2','G3','G4'):
        pool.intersection_update(one[g])
        cum[g]=sorted(pool)
    return dict(branches=len(paths),hits=safety[v],G1=not safety[v],single=one,cumulative=cum,
                result='PASS' if len(pool)>=2 and not safety[v] else 'FAIL')

def save(filename,obj):
    Path(filename+'.json').write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n')

def run():
    global frames
    with gzip.open('frames.csv.gz','wt',newline='') as fh:
        frames=csv.writer(fh,lineterminator='\n')
        frames.writerow(['path','t','state','obs','side','raw','got','next_f'])
        for kind,v,k,t in jobs:
            if kind=='paper':
                paper_checks(v,k,t)
        for kind,v,k,t in jobs:
            name=v+'/'+k
            if kind=='natural':
                ss,ev=trace(name,unpack(spec['seeds'][k]),t)
                natural[name]=ss
                metrics[name]=dynamics(ss)
                pairs[name]=census(name,ss,ev)
            elif kind=='sample':
                record(name,natural[name],t)
    tests['E3/check/KM']=dict(exact=True,paths=len(archive),
                              frames=sum(z['last']+1 for z in archive.values()),
                              natural=sum(map(len,natural.values())))
    for v in spec['variants']:
        for fam in ('I','II'):
            for mode in ('flip','cut'):
                for t in spec['times']:
                    for r in ('N','J'):
                        bins['/'.join((v,fam,mode,str(t),r))]=dict(fixed=8,valid=0,hist=Counter(),
                            exact=0,tie=0,far=0,over=0,win=0,NNrescue=0,rescue=0)
        for group in sorted({p[:-2] for p in spec['seeds']}):
            evaluate(v,group)
    summary={v:verdict(v) for v in spec['variants']}
    save('trajectories_summary',dict(paths=archive,natural=metrics))
    save('summary',summary)
    save('diagnostics',dict(checks=tests,traffic=events,paired=transfers,targets=endpoints,
                            injury=injuries,strata=bins,groups=gates))
    with open('readings.csv','w',newline='') as out:
        writer=csv.writer(out,lineterminator='\n')
        writer.writerow(['path','bits'])
        writer.writerows(sorted(reads.items()))
    report=dict(trajectories=len(archive),frames=sum(a['last']+1 for a in archive.values()),
                readings=len(reads),checks=tests,summary=summary)
    Path('run.log').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')

if __name__=='__main__':
    run()
