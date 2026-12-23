"""Round 16: half-edge dictionary graphs and simultaneous old-cell slot edits."""
import os, csv, json, gzip, hashlib, io
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.chdir(HERE)
if not __debug__:
    raise RuntimeError('assertions required')


def locks():
    for f in ('design.sha256','spec.sha256'):
        for line in Path(f).read_text().splitlines():
            h,n = line.split()
            assert hashlib.sha256(Path(n).read_bytes()).hexdigest()==h
    for n,h in json.loads(Path('protected-before.json').read_text()).items():
        assert hashlib.sha256((HERE.parent.parent/n).read_bytes()).hexdigest()==h,n


def save(name,x):
    Path(name+'.json').write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')


def link(m,a,b):
    assert a!=b and a not in m and b not in m
    m[a],m[b]=b,a


def graph(spec):
    bits=dict(enumerate(map(int,spec['bits'])))
    mates={}
    for u,p,v,q in spec['edges']:
        link(mates,(u,p),(v,q))
    return bits,mates,(tuple(spec['P']),tuple(spec['Q'])),len(bits)


def dkey(s):
    bits,m,cars,_=s
    P,Q=cars
    assert P!=Q and P in m and Q in m and len(m)==3*len(bits)
    order=[P[0]]
    ids={order[0]:0}
    rows=[]
    for u in order:
        rec=[bits[u],P[1] if P[0]==u else -1,Q[1] if Q[0]==u else -1]
        assert bits[u] in (0,1)
        for i in range(3):
            v,j=m[u,i]
            assert (v,j)!=(u,i) and m[v,j]==(u,i) and j in range(3)
            if v not in ids:
                ids[v]=len(order)
                order.append(v)
            rec.extend([ids[v],j])
        rows.append(rec)
    assert len(order)==len(bits)
    return json.dumps(rows,separators=(',',':'))


def triangle(m,u):
    tri=[]
    v=u
    for _ in range(3):
        tri.append(v)
        v,j=m[v,1]
        if j!=2:
            return None
    return tri if v==u and len(set(tri))==3 else None


def dstep(s):
    old,m,cars,serial=s
    P,Q=cars
    bits=old.copy()
    remap={}
    extra={}
    shrink=0
    grow=int(P[0]==Q[0])
    if grow:
        u=P[0]
        del bits[u]
        for k in range(3):
            bits[serial+k]=1 if k==Q[1] else old[u]
            remap[u,k]=(serial+k,0)
            link(extra,(serial+k,1),(serial+(k+1)%3,2))
        newcars=((serial+P[1],0),(serial+Q[1],0))
        serial+=3
    else:
        sends=[]
        for j,(u,i) in enumerate(cars):
            tr=triangle(m,u) if i==0 else None
            if tr and cars[1-j][0] not in tr:
                z=serial
                serial+=1
                bits[z]=0
                for k,v in enumerate(tr):
                    bits[z]^=bits.pop(v)
                    remap[v,0]=(z,k)
                    remap[v,1]=remap[v,2]=None
                sends.append((z,0))
                shrink+=1
            else:
                bits[u]^=1
                sign=(2*old[u]-1)*(1-2*j)
                sends.append((u,(i+sign)%3))
    if remap:
        for a,b in m.items():
            if a<b:
                x,y=remap.get(a,a),remap.get(b,b)
                assert (x is None)==(y is None)
                if x is not None:
                    link(extra,x,y)
        m=extra
    if not grow:
        newcars=tuple(m[a] for a in sends)
    assert len(bits)==len(old)+2*(grow-shrink)
    return (bits,m,newcars,serial),('S' if grow else 'H'+str(shrink))


def ant(t):
    return len(t)==3


def inv(t):
    return t[:-1]+str(1-int(t[-1]))


def one_ring(w):
    n=len(w)
    r=next(i for i,t in enumerate(w) if t[0]=='R')
    f=next(i for i,t in enumerate(w) if t[0]=='F')
    d=(f-r-1)%n
    slots=[[t] for t in w]
    if d<2:
        slots[r]=[w[f]]
        slots[f]=[w[r]]
        if d:
            k=(r+1)%n
            slots[k]=[inv(w[k])]
        m=str(int(w[r][-1]) & int(w[f][-1]))
        slots[f].extend([w[r][-1],m])
        slots[(r-1)%n].extend([m,w[f][-1]])
        event='B'+str(d)
        change=4
    else:
        drops=''
        for i,j in ((r,(r+1)%n),(f,(f-1)%n)):
            name,c,b=w[i]
            x=w[j]
            assert x in ('0','1')
            if c=='3':
                slots[i]=[]
                slots[j]=[name+'0'+str(int(b)^int(x))]
                drops+='1'
            else:
                slots[i]=[inv(x)]
                slots[j]=[name+str(int(c)+1)+b]
                drops+='0'
        change=-drops.count('1')
        event='W'+drops
    # Empty sources vanish. Insertions before the first old slot follow the last.
    out=tuple(v for slot in slots for v in slot)
    assert len(out)==n+change
    return out,event


def estep(s):
    a,b=s
    op='-'
    if ant(a[0]) and ant(b[0]):
        op='='
        if a[0][-1]!=b[0][-1]:
            op='X'
            a,b=(inv(a[0]),)+a[1:],(inv(b[0]),)+b[1:]
    x,e=one_ring(a)
    y,f=one_ring(b)
    return (x,y),op+':'+e+':'+f


def ekey(s):
    for w in s:
        assert len(w)>=2
        assert sum(x[0]=='R' for x in w)==sum(x[0]=='F' for x in w)==1
        assert all(x in ('0','1') or (len(x)==3 and x[0] in 'RF' and x[1] in '0123' and x[2] in '01') for x in w)
    return '/'.join(','.join(w) for w in s)


def sizes(line,s):
    return [len(s[0])] if line=='D' else list(map(len,s))


def motion(w):
    return tuple(t[:2] if ant(t) else '.' for t in w)


def projection(s):
    return tuple(motion(w) for w in s)


def data(w):
    return ''.join(x[-1] for x in w)


def repeat(keys):
    seen={}
    for t,k in enumerate(keys):
        if k in seen:
            return [seen[k],t]
        seen[k]=t
    return None


def local_series(seq,j,loop,events):
    rings=[s[j] for s in seq]
    hits=[]
    for t,ev in enumerate(events,1):
        if ev.split(':')[j+1].startswith('B'):
            w=rings[t]
            hits.append([t,len(w)]+[int(next(v[1] for v in w if v[0]==a)) for a in 'RF'])
    late=[h for h in hits if h[0]>=1024]
    sample=rings[1024:] if not loop else rings[loop[0]:loop[1]]
    def fits(p):
        return (not loop or len(sample)%p==0) and sample[p:]==sample[:-p]
    bound=len(sample) if loop else len(sample)//2
    period=next((p for p in range(1,bound+1) if fits(p)),None)
    return dict(collisions=hits,late_length=[min(map(len,rings[1024:])),max(map(len,rings[1024:]))],
                late_birth=[min(h[1] for h in late),max(h[1] for h in late)] if late else [],
                gaps=sorted({b[0]-a[0] for a,b in zip(late,late[1:])}),
                first_repeat=repeat(rings),period=period,cycle_proven=bool(loop))


def dynamics(line,lens,loop):
    complete=len(lens)==2049 and sum(lens[-1])<128
    windows=[]
    for col in zip(*lens):
        part=[]
        for start in (1024,1536):
            w=col[start:start+512]
            steps=[y-x for x,y in zip(w,col[start+1:start+513])]
            part.append([sum(w),sum(16<=x<=64 for x in w),sum(d>0 for d in steps),sum(d<0 for d in steps)])
        windows.append(part)
    tests=dict(complete=complete,grow=any(min(x)>=16 for x in lens[:257]),
               cycle=not loop or loop[1]-loop[0]>16,
               band=all(w[1]>=256 for part in windows for w in part),
               both=all(min(w[2:])>0 for part in windows for w in part),
               drift=complete and all(abs(a[0]-b[0])<=2048 for a,b in windows))
    return dict(windows=windows,tests=tests,passed=all(tests.values()))


class Archive:
    def __init__(self,stream):
        self.w=csv.writer(stream,lineterminator='\n')
        self.w.writerow(['path','offset','state','outgoing','sticky'])
        self.info={}

    def trace(self,name,line,s,horizon,kind):
        assert name not in self.info
        states,keys,lens,events=[],[],[],[]
        seen=set()
        sticky=limit=None
        meetings=0
        births=set(s[0]) if line=='D' else set()
        initial=births.copy()
        for t in range(horizon+1):
            states.append(s)
            key=dkey(s) if line=='D' else ekey(s)
            keys.append(key)
            lens.append(sizes(line,s))
            hit=False
            if line=='D':
                p,q=s[2]
                seen.update((p[0],q[0]))
                births.update(s[0])
                if p[0]==q[0]:
                    meetings+=1
                    hit=p[1]==2 and q[1]==1 and s[0][p[0]]==1
                    if hit and sticky is None:
                        sticky=t
            if sum(lens[-1])>=128:
                limit=t
            event=''
            if limit is None and t<horizon:
                s,event=dstep(s) if line=='D' else estep(s)
                events.append(event)
            self.w.writerow([name,t,key,event,int(hit)])
            if limit is not None:
                break
        loop=repeat(keys)
        info=dict(line=line,kind=kind,end=t,limit=limit,sticky=sticky,repeat=loop,
                  peak=max(map(sum,lens)),sha256=hashlib.sha256(('\n'.join(keys)+'\n').encode()).hexdigest())
        if line=='D':
            info.update(meets=meetings,splits=events.count('S'),
                        shrinks=sum(int(e[1]) for e in events if e[0]=='H'),
                        ever=len(births),unseen=len(births-seen),unseen_final=len(set(states[-1][0])-seen),
                        unseen_initial=len(initial-seen))
        else:
            info.update(swaps=sum(e[0]!='-' for e in events),unequal=sum(e[0]=='X' for e in events))
            if kind=='natural':
                info['rings']=[local_series(states,j,loop,events) for j in range(2)]
        if kind=='natural':
            info['dynamics']=dynamics(line,lens,loop)
        self.info[name]=info
        return states,keys,events


def see(line,s):
    if line=='D':
        bits,m,(p,q),_=s
        return str(bits[p[0]])+str(bits[m[p][0]])
    return s[0][0][-1]+s[1][0][-1]


def intervene(line,s,mode):
    if line=='D':
        bits,m,cars,n=s
        u,i=cars[0]
        if mode=='flip':
            v,j=m[u,(i+1)%3]
            v,k=m[v,(j+1)%3]
            if v==u or any(m[u,a][0]==v for a in range(3)):
                return None
        else:
            v=m[u,(i+(-1 if mode=='P0' else 1))%3][0]
        bits=bits.copy()
        bits[v]^=1
        return bits,m,cars,n
    a,b=s
    if mode in ('flip','cut'):
        if len(a)<8 or ant(a[4]):
            return None
        return a[:4]+((inv(a[4]),) if mode=='flip' else ())+a[5:],b
    if mode=='P0':
        return (inv(a[0]),)+a[1:],b
    return a,(inv(b[0]),)+b[1:]


def source(line,path,t):
    return path[t] if t<len(path) and sum(sizes(line,path[t]))<128 else None


def read(log,name,line,start,reason):
    record=dict(state='',N='',P0='',P1='',J='',reason=reason)
    routes={}
    if start is not None:
        record['state']=dkey(start) if line=='D' else ekey(start)
        for arm,n in [('N',32),('P0',16),('P1',16)]:
            s=start if arm=='N' else intervene(line,start,arm)
            seq,_,_=log.trace(name+'/'+arm,line,s,n-1,'read')
            routes[arm]=seq
            if source(line,seq,n-1) is not None:
                record[arm]=''.join(see(line,x) for x in seq)
            else:
                record['reason']='read_limit'
            if line=='E' and arm!='N':
                assert all(projection(x)==projection(y) for x,y in zip(seq,routes['N']))
        if record['P0'] and record['P1']:
            record['J']=record['P0']+record['P1']
    return record,routes


def edit(a,b):
    prior=list(range(len(b)+1))
    for i,x in enumerate(a):
        row=[i+1]
        for j,y in enumerate(b):
            row.append(min(row[-1]+1,prior[j+1]+1,prior[j]+(x!=y)))
        prior=row
    return prior[-1]


def gap(line,x,y):
    if x is None or y is None:
        return None
    if line=='D':
        x,y=[json.loads(dkey(x))],[json.loads(dkey(y))]
    parts=[[edit(a,b),max(len(a),len(b))] for a,b in zip(x,y)]
    return dict(parts=parts,total=[sum(z) for z in zip(*parts)])


def trial(log,key,line,T,path):
    stem=f'{key}@{T}'
    base=source(line,path,T)
    clean,reference=read(log,stem+'/clean',line,base,'' if base else 'no_source')
    result={'seed':key,'clean':clean}
    for mode in (['flip'] if line=='D' else ['flip','cut']):
        s=source(line,path,T-64)
        hurt=intervene(line,s,mode) if s else None
        rec={'edits':[],'first_motion':None,'first_data':None,'first_mouth':None}
        reason='no_target' if s else 'no_source'
        start=None
        if hurt:
            seq,_,_=log.trace(stem+'/'+mode,line,hurt,64,mode)
            start=source(line,seq,64)
            reason='' if start else 'damage_limit'
            for r in [16,64]:
                rec['edits'].append(gap(line,source(line,path,T-64+r),source(line,seq,r)))
            if line=='E':
                for r,x in enumerate(seq):
                    ref=path[T-64+r]
                    assert motion(x[1])==motion(ref[1])
                    if mode=='flip':
                        assert motion(x[0])==motion(ref[0])
                    if data(x[1])!=data(ref[1]) and rec['first_data'] is None:
                        rec['first_data']=r
                    if see(line,x)[1]!=see(line,ref)[1] and rec['first_mouth'] is None:
                        rec['first_mouth']=r
        row,branches=read(log,stem+'/'+mode,line,start,reason)
        if line=='E':
            for k,route in branches.items():
                for a,b in zip(reference[k],route):
                    assert motion(a[1])==motion(b[1])
                    if mode=='flip':
                        assert motion(a[0])==motion(b[0])
        rec['read']=row
        result[mode]=rec
    return result


def ham(a,b):
    return sum(x!=y for x,y in zip(a,b)) if a and b else None


def score(line,pair):
    refs=[x['clean'] for x in pair]
    flags={}
    for k in ('state','N','J'):
        a,b=[x[k] for x in refs]
        flags[k]=(a!=b) if a and b else None
    xor=''.join(str(bits.count('1')%2) for bits in zip(*(x[k] for x in refs for k in ['P0','P1'])))
    flags['interaction']=('1' in xor) if xor else None
    for i,h in enumerate(pair):
        for arm in ('flip','cut'):
            if arm not in h:
                continue
            entry=h[arm]
            ds={}
            for k in ('N','J'):
                word=entry['read'][k]
                ref=[refs[i][k],refs[1-i][k]]
                both=[ham(word,r) for r in ref]
                near=None not in both and both[0]<both[1]
                report=dict(dist=both,unique=near,hit=near and both[0]<=16)
                if line=='E':
                    left=[ham(word[::2],r[::2]) for r in ref]
                    right=[ham(word[1::2],r[1::2]) for r in ref]
                    rescue=near and left[0]>=left[1]
                    report.update(left=left,right=right,rescue=rescue and both[0]<=16,rescue_nn=rescue)
                ds[k]=report
            entry['scores']=ds
            entry['identity']=all(d['hit'] for d in ds.values())
            entry['local']=len(entry['edits'])==2 and all(bool(e) and e['total'][0]*2<=e['total'][1] for e in entry['edits'])
            entry['passed']=entry['identity'] and entry['local']
    return dict(histories=pair,flags=flags,xor=xor,read=all(flags.values()),
                injury=all(x['flip']['passed'] for x in pair))


def check(log,inputs,cases):
    paths={}
    for c in cases:
        if c['task']=='check':
            k,l=c['id'],c['line']
            s=graph(inputs[k]) if l=='D' else tuple(tuple(w.split(',')) for w in inputs[k])
            paths[k]=log.trace(k,l,s,int(c['t']),'check')
    ss,keys,_=paths['KD']
    # All seven expected states in printed vertex order, not generated by dstep.
    outer=[[1,1,2,2],[2,1,3,1],[3,2,1,2]]
    g1=[[0,i,i+1,0] for i in range(3)]+outer
    g2=[[0,0,1,0],[0,1,4,0],[0,2,5,0],[2,0,4,2],[4,1,5,1],[5,2,3,0],
        [1,1,2,2],[2,1,3,2],[3,1,1,2]]
    g3=[[0,0,1,0],[0,1,6,0],[0,2,7,0],[2,0,6,2],[6,1,7,1],[7,2,3,0],
        [1,1,2,2],[2,1,5,0],[4,0,1,2],[3,1,4,2],[4,1,5,2],[5,1,3,2]]
    for t,(edges,b,p,q) in enumerate([
        (g1,'0100',[1,0],[1,1]),(g2,'011100',[1,0],[2,0]),
        (g2,'000100',[2,2],[1,1]),(g2,'011100',[3,2],[3,1]),
        (g3,'01111100',[5,0],[4,0]),(g3,'01110000',[3,2],[3,1])],1):
        assert keys[t]==dkey(graph(dict(edges=edges,bits=b,P=p,Q=q))),t
    assert log.info['KD']['sticky']==4 and log.info['KD']['limit']==125
    assert [len(ss[k][0]) for k in (124,125)]==[126,128]
    bridge,_,events=paths['KB']
    assert all(s[2][0][0] in (0,2,3) and s[2][1][0] in (1,4,5) for s in bridge)
    assert set(events)=={'H0'} and len(events)==2048
    expected=[
        'R01,F00,0,0/R00,F00,1,1',
        'F00,R00,0,0,0,0,0,0/F00,R01,1,0,1,1,0,0',
        '1,1,R10,0,0,0,0,F10/1,0,R11,0,1,1,0,F10',
        '1,1,1,R20,0,0,F20,1/1,0,1,R21,1,1,F20,1',
        '1,1,1,1,R30,F30,1,1/1,0,1,0,R31,F30,0,1',
        '1,1,1,1,0,0,F30,R30,0,0,1,1/1,0,1,0,0,0,F30,R31,1,0,0,1',
        '1,1,1,1,0,F00,R00,0,1,1/1,0,1,0,0,F00,R00,0,0,1',
        '1,1,1,1,F10,1,1,R10,1,1/1,0,1,0,F10,1,1,R10,0,1',
        '1,1,1,F20,0,1,1,0,R20,1/1,0,1,F20,1,1,1,1,R20,1']
    assert paths['KE'][1]==expected
    assert ''.join(e[0] for e in paths['KE'][2])=='X=------'
    assert paths['KE'][2][5]=='-:W11:W11'


def summary(info,groups):
    result={}
    for line in 'DE':
        subset={k:v for k,v in info.items() if v['line']==line and v['kind']!='check'}
        safety={}
        for natural,cat in [(True,'natural'),(False,'derived')]:
            selected={k:v for k,v in subset.items() if (v['kind']=='natural')==natural}
            hits={item:sorted(k for k,v in selected.items() if v[item]!=None) for item in ['limit','sticky']}
            safety[cat]=dict(paths=len(selected),**hits,either=sorted(set(hits['limit']+hits['sticky'])))
        safe=not any(v['either'] for v in safety.values())
        live=sorted(k for k in groups if k[0]==line)
        single,cumulative={},{}
        for k in ['growth','read','injury']:
            won=sorted(g for g in groups if g[0]==line and groups[g]['passes'][k])
            live=[g for g in live if g in won]
            single[k]=won
            cumulative[k]=live
        result[line]=dict(safety=safety,safe=safe,single=single,cumulative=cumulative,
                          decision='PASS' if safe and len(live)>=2 else 'FAIL')
    return result


def execute(log):
    inputs=json.loads(Path('inputs.json').read_text())
    with open('cases.csv',newline='') as f:
        cases=list(csv.DictReader(f))
    check(log,inputs,cases)
    naturals={}
    for c in cases:
        if c['task']=='natural':
            k,l=c['id'],c['line']
            s=graph(inputs[k]) if l=='D' else tuple(tuple(r.split(',')) for r in inputs[k])
            naturals[k]=log.trace(k,l,s,int(c['t']),'natural')[0]
    groups={}
    pairs=defaultdict(dict)
    rows=[]
    for c in cases:
        if c['task']=='read':
            g,k,l,t,i=c['group'],c['id'],c['line'],int(c['t']),int(c['history'])
            h=trial(log,k,l,t,naturals[k])
            pairs[g,t][i]=h
            for arm in (['clean','flip'] if l=='D' else ['clean','flip','cut']):
                record=h[arm] if arm=='clean' else h[arm]['read']
                rows.append(dict(group=g,seed=k,T=t,arm=arm,**record))
    assert len(rows)==160 and len(naturals)==32
    for (g,t),both in pairs.items():
        groups.setdefault(g,dict(times={}))['times'][t]=score(g[0],[both[0],both[1]])
    for g,x in groups.items():
        x['passes']={'growth':all(log.info[g+'-'+i]['dynamics']['passed'] for i in '01')}
        for k in ('read','injury'):
            x['passes'][k]=all(z[k] for z in x['times'].values())
    with open('readings.csv','w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    result=summary(log.info,groups)
    save('diagnostics',dict(groups=groups,papers=dict(KD=True,KB=True,KE=True)))
    save('trajectories_summary',log.info)
    save('summary',result)
    lines=['design '+Path('design.sha256').read_text().strip(),
           'locked inputs and protected files checked; KD KB KE passed',
           f'paths={len(log.info)} frames={sum(v["end"]+1 for v in log.info.values())} readings={len(rows)}']
    for line,x in result.items():
        lines.append(f'{line} safety={x["safe"]} decision={x["decision"]}')
        for k,part in x['safety'].items():
            lines.append(f'{k} paths={part["paths"]} sticky={len(part["sticky"])} limit={len(part["limit"])}')
        for k,ids in x['single'].items():
            lines.append(f'{k}: single {len(ids)}/8 cumulative {len(x["cumulative"][k])}/8')
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    locks()
    with gzip.GzipFile('frames.csv.gz','wb',mtime=0) as target:
        with io.TextIOWrapper(target,encoding='ascii',newline='') as stream:
            output=execute(Archive(stream))
    Path('run.log').write_text(output)
    print(output,end='')
