"""Round 16 independent replay: undirected edge sets, packed cells and rotated arcs."""
import csv, gzip, json, os, re
from collections import Counter, deque, defaultdict
from hashlib import sha256
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
if not __debug__:
    raise RuntimeError('assertions required')


def validate_inputs():
    for manifest in ('spec.sha256','design.sha256'):
        for rec in Path(manifest).read_text().splitlines():
            digest,file=rec.split()
            assert sha256(Path(file).read_bytes()).hexdigest()==digest
    src=json.loads(Path('inputs.json').read_text())
    with open('cases.csv',newline='') as f:
        jobs=list(csv.DictReader(f))
    wanted=set()
    for fam in ('D1','D2','E1','E2'):
        for outer in ('00','01','10','11'):
            group=fam+'-'+outer
            for h in '01':
                seed=group+'-'+h
                a,b=outer
                x,y='01' if h=='0' else '10'
                for op,t in [('natural',2048),('read',256),('read',1024)]:
                    wanted.add((op,seed,fam[0],group,h,str(t)))
                s=src[seed]
                if fam[0]=='E':
                    reduced=[r.replace('R00','R').replace('F00','F').replace(',','') for r in s]
                    assert reduced==(['R'+a+x+y+b+'F','RF'+outer] if fam=='E1' else
                                     ['RF'+a+x+y+b,'F'+b+'R'+y+x+a])
                else:
                    mat=Network(s)
                    if fam=='D1':
                        assert s['bits']==outer+x+y and mat.cars==(0,3)
                        for i in range(4):
                            assert [mat.other[3*i+j]//3 for j in range(3)]==[u for u in range(4) if u!=i]
                    else:
                        assert s['bits']==a+'0'+x+b+'1'+y and mat.cars==(1,14)
                        for i in range(6):
                            assert mat.other[3*i]==3*((i+3)%6)
                            assert mat.other[3*i+1]==3*(i//3*3+(i+1)%3)+2
    for name,line,t in [('KD','D',125),('KB','D',2048),('KE','E',8)]:
        wanted.add(('check',name,line,'','',str(t)))
    assert len(jobs)==len(wanted)==99 and {tuple(j.values()) for j in jobs}==wanted
    assert set(src)=={j['id'] for j in jobs}
    return src,jobs


class Network:
    # A port is 3*v+p. Bits of retired vertices become None, never recycled.
    def __init__(self,spec=None,values=None,edges=None,cars=None):
        if spec is not None:
            values=tuple(int(c) for c in spec['bits'])
            edges=[(3*x+i,3*y+j) for x,i,y,j in spec['edges']]
            cars=tuple(3*spec[k][0]+spec[k][1] for k in ('P','Q'))
        self.values=values
        self.edges=frozenset((min(a,b),max(a,b)) for a,b in edges)
        self.cars=cars
        pairs=[-1]*(len(values)*3)
        for i,j in self.edges:
            assert i<j and pairs[i]==pairs[j]==-1
            pairs[i],pairs[j]=j,i
        for u,b in enumerate(values):
            assert all((p==-1)==(b is None) for p in pairs[u*3:u*3+3])
        self.other=pairs
        self.count=len(self.edges)*2//3
        assert self.count*3==len(self.edges)*2
        assert cars[0]!=cars[1] and all(pairs[k]>=0 for k in cars)

    def encode(self):
        start=self.cars[0]//3
        wait=deque([start])
        names={start:0}
        lines=[]
        while wait:
            u=wait.popleft()
            r=[self.values[u]]
            for x in self.cars:
                r.append(x%3 if x//3==u else -1)
            for p in self.other[3*u:3*u+3]:
                v,j=divmod(p,3)
                if v not in names:
                    names[v]=len(names)
                    wait.append(v)
                r.extend([names[v],j])
            lines.append('['+','.join(map(str,r))+']')
        assert len(names)==self.count
        return '['+','.join(lines)+']'

    def turn(self):
        src=self.cars
        u,v=[p//3 for p in src]
        P,Q=src
        vals=list(self.values)
        base=len(vals)
        if u==v:
            vals[u]=None
            vals.extend(1 if i==Q%3 else self.values[u] for i in (0,1,2))
            def lift(p):
                return (base+p%3)*3 if p//3==u else p
            edges=[(lift(a),lift(b)) for a,b in self.edges]
            edges.extend((3*(base+i)+1,3*(base+(i+1)%3)+2) for i in range(3))
            return Network(None,tuple(vals),edges,(lift(P),lift(Q))),'S'
        # Identify oriented faces directly from the edge set, then select
        # non-overlapping cooling blocks. Route along OLD mates before renaming.
        nxt={}
        for a,b in self.edges:
            if (a%3,b%3)==(1,2):
                nxt[a//3]=b//3
            if (b%3,a%3)==(1,2):
                nxt[b//3]=a//3
        lost=set()
        exits={}
        targets=[]
        for index,port in enumerate(src):
            i,k=divmod(port,3)
            j=nxt.get(i)
            l=nxt.get(j)
            if (k==0 and nxt.get(l)==i and len({i,j,l})==3
                    and src[1-index]//3 not in (i,j,l)):
                out=3*i
                num=len(vals)
                vals.append((vals[i]+vals[j]+vals[l])%2)
                for r,z in enumerate([i,j,l]):
                    exits[3*z]=3*num+r
                    lost.update([3*z+1,3*z+2])
                    vals[z]=None
            else:
                turn=(1 if vals[i]!=index else 2)
                out=i*3+(k+turn)%3
                vals[i]=1-vals[i]
            targets.append(self.other[out])
        fresh=[]
        for a,b in self.edges:
            assert (a in lost)==(b in lost)
            if a not in lost:
                fresh.append((exits.get(a,a),exits.get(b,b)))
        cars=tuple(exits.get(p,p) for p in targets)
        return Network(None,tuple(vals),fresh,cars),'H'+str(len(lost)//6)

    def alter(self,op):
        loc=self.cars[0]
        for _ in range(2 if op=='flip' else 1):
            i,j=divmod(loc,3)
            loc=self.other[3*i+(j+(2 if op=='P0' else 1))%3]
        target=loc//3
        if op=='flip':
            root=self.cars[0]//3
            near={p//3 for p in self.other[3*root:3*root+3]}
            if root==target or target in near:
                return None
        changed=list(self.values)
        changed[target]=1-changed[target]
        return Network(None,tuple(changed),self.edges,self.cars)

    def bits(self):
        p=self.cars[0]
        return str(self.values[p//3])+str(self.values[self.other[p]//3])


def code(s):
    if s in ['0','1']:
        return int(s)
    return (2 if s[0]=='R' else 10)+2*int(s[1])+int(s[2])


SYMS=['0','1']+[c+str(n)+b for c in 'RF' for n in range(4) for b in '01']


def segment(ring):
    n=len(ring)
    tagged=[(k,c) for k,c in enumerate(ring)]
    i=next(k for k,c in tagged if 2<=c<10)
    arc=tagged[i:]+tagged[:i]
    j=next(index for index,(_,c) in enumerate(arc) if c>=10)
    R,F=arc[0],arc[j]
    u,v=arc[1:j],arc[j+1:]
    if j<=2:
        bit=R[1]&F[1]&1
        before=[(None,bit),(None,F[1]&1)]
        after=[(None,R[1]&1),(None,bit)]
        inner=[(index,b^1) for index,b in u]
        result=before+[(R[0],F[1])]+inner+[(F[0],R[1])]+after+v
        action='B'+str(len(inner))
    else:
        def advance(ant,target):
            pos,val=ant
            anchor,b=target
            assert b<=1
            if val%8<2: # packed values 8,9 and 16,17 carry remainder 3
                return (anchor,(val-6)^b),[]
            return (anchor,val+2),[(pos,b^1)]
        newR,lostR=advance(R,u[0])
        newF,lostF=advance(F,u[-1])
        result=[newR]+u[1:-1]+[newF]+lostF+v+lostR
        action='W%d%d'%(not lostR,not lostF)
    # Start at the surviving OLD cell with smallest offset from the seam.
    seam=min((tag,k) for k,(tag,_) in enumerate(result) if tag is not None)[1]
    new=tuple(x[1] for x in result[seam:]+result[:seam])
    assert len(new)-n==(4 if j<=2 else -action.count('1'))
    return new,action


class Double:
    def __init__(self,spec=None,w=None):
        if spec is not None:
            w=tuple(tuple(map(code,r.split(','))) for r in spec)
        self.w=w
        assert len(w)==2
        for r in w:
            heads=[c for c in r if c>1]
            assert len(heads)==2 and min(heads)<10<=max(heads)<18 and min(r)>=0

    def encode(self):
        return '/'.join(','.join(SYMS[k] for k in r) for r in self.w)

    def turn(self):
        a,b=self.w
        x,y=a[0],b[0]
        flag='-'
        if min(x,y)>1:
            a=(x-x%2+y%2,)+a[1:]
            b=(y-y%2+x%2,)+b[1:]
            flag='X' if (x-y)%2 else '='
        left,e=segment(a)
        right,f=segment(b)
        return Double(w=(left,right)),':'.join([flag,e,f])

    def alter(self,op):
        r,s=self.w
        if op in ('flip','cut'):
            if len(r)<8 or r[4]>=2:
                return None
            return Double(w=(r[:4]+(() if op=='cut' else (r[4]^1,))+r[5:],s))
        out=[list(r),list(s)]
        out[int(op[1])][0]^=1
        return Double(w=tuple(tuple(z) for z in out))

    def bits(self):
        return ''.join(str(x[0]%2) for x in self.w)

    def mechanics(self,k):
        return tuple(x//2 for x in self.w[k])


def cycle(items):
    found={}
    for n,state in enumerate(items):
        t=found.setdefault(state,n)
        if n>t:
            return [t,n]
    return None


def window_tests(lengths,cyc):
    windows=[]
    for component in zip(*lengths):
        both=[]
        for start in (1024,1536):
            wh=[0,0,0,0]
            for k in range(start,min(start+512,len(component))):
                x=component[k]
                wh[0]+=x
                wh[1]+=16<=x<=64
                if k+1<len(component):
                    wh[2]+=component[k+1]>x
                    wh[3]+=component[k+1]<x
            both.append(wh)
        windows.append(both)
    ok=len(lengths)==2049 and sum(lengths[-1])<128
    flags=dict(complete=ok,grow=max(map(min,lengths[:257]))>=16,cycle=cyc is None or cyc[1]-cyc[0]>=17,
               band=min(s[1] for win in windows for s in win)>=256,
               both=all(s[2]!=0 and s[3]!=0 for win in windows for s in win),
               drift=ok and max(abs(u[0]-v[0]) for u,v in windows)<=2048)
    return {'windows':windows,'tests':flags,'passed':all(flags.values())}


def ring_report(states,j,cyc):
    r=[x.w[j] for x in states]
    hits=[]
    for i in range(1,len(r)):
        if len(r[i])>len(r[i-1]):
            a,b=sorted(x for x in r[i] if x>=2)
            hits.append([i,len(r[i]),(a-2)//2,(b-10)//2])
    recent=[(dt,L) for dt,L,*c in hits if dt>=1024]
    after=[x[1] for x in recent]
    sizes=list(map(len,r[1024:]))
    subseq=r[cyc[0]:cyc[1]] if cyc else r[1024:]
    m=len(subseq)
    period=None
    for k in range(1,m+1):
        if (cyc and m%k) or (not cyc and 2*k>m):
            continue
        if all(subseq[i]==subseq[i%k] for i in range(k,m)):
            period=k
            break
    return dict(first_repeat=cycle(r),period=period,cycle_proven=cyc!=None,collisions=hits,
                late_length=[min(sizes),max(sizes)],late_birth=[min(after),max(after)] if after else [],
                gaps=sorted(set(recent[k][0]-recent[k-1][0] for k in range(1,len(recent)))))


class Replay:
    def __init__(self):
        self.stats={}
        self.records={}
        self.isolated=Counter()

    def run(self,id,s,n,kind):
        d=isinstance(s,Network)
        line='D' if d else 'E'
        trace=[]
        counts=[]
        arrivals=set()
        met=swaps=unequal=split=shrink=0
        trap=stop=None
        initial=set(i for i,b in enumerate(s.values) if b!=None) if d else set()
        born=set(initial)
        packet=[]
        for k in range(n+1):
            trace.append(s)
            raw=s.encode()
            sticky=False
            if d:
                p,q=s.cars
                alive={i for i,v in enumerate(s.values) if v!=None}
                born.update(alive)
                arrivals.update((p//3,q//3))
                met+=p//3==q//3
                sticky=(p%3,q%3)==(2,1) and p//3==q//3 and s.values[p//3]==1
                if sticky and trap is None:
                    trap=k
                lengths=[s.count]
            else:
                lengths=list(map(len,s.w))
            counts.append(lengths)
            if sum(lengths)>=128:
                stop=k
            event=''
            if k<n and stop is None:
                s,event=s.turn()
                if d:
                    g,h=(1,0) if event=='S' else (0,int(event[1]))
                    split+=g
                    shrink+=h
                    assert s.count==lengths[0]+2*g-2*h
                else:
                    swaps+=event[0] in '=X'
                    unequal+=event[0]=='X'
            packet.append((raw,event,str(int(sticky))))
            if stop is not None:
                break
        assert id not in self.records
        self.records[id]=packet
        cs=[r[0] for r in packet]
        cyc=cycle(cs)
        details=dict(line=line,kind=kind,end=len(packet)-1,limit=stop,sticky=trap,repeat=cyc,
                     peak=max(sum(dims) for dims in counts),sha256=sha256(('\n'.join(cs)+'\n').encode()).hexdigest())
        if d:
            details.update(meets=met,splits=split,shrinks=shrink,ever=len(born),unseen=len(born-arrivals),
                           unseen_final=len(alive-arrivals),unseen_initial=len(initial-arrivals))
        else:
            details.update(swaps=swaps,unequal=unequal)
            if kind=='natural':
                details['rings']=[ring_report(trace,j,cyc) for j in (0,1)]
        if kind=='natural':
            details['dynamics']=window_tests(counts,cyc)
        self.stats[id]=details
        return trace


def mathematical_tests(engine,src,jobs):
    paths={}
    for c in jobs:
        if c['task']=='check':
            k=c['id']
            obj=Network if c['line']=='D' else Double
            paths[k]=engine.run(k,obj(src[k]),int(c['t']),'check')
    text=Path('DESIGN.md').read_text()
    def pair(x):
        return x.split('.')
    def tri(a,b,c):
        return [a+'.1-'+b+'.2',b+'.1-'+c+'.2',c+'.1-'+a+'.2']
    layouts=[
        ('XYZABC',tri('X','Y','Z')+'X.0-A.0 Y.0-B.0 Z.0-C.0 A.1-B.2 B.1-C.1 C.2-A.2'.split()),
        ('ZABC','Z.0-A.0 Z.1-B.0 Z.2-C.0 A.1-B.2 B.1-C.1 C.2-A.2'.split()),
        ('ZLMNBC',tri('L','M','N')+'Z.0-L.0 Z.1-B.0 Z.2-C.0 M.0-B.2 B.1-C.1 C.2-N.0'.split()),
        ('ZLMUVWBC',tri('U','V','W')+'Z.0-L.0 Z.1-B.0 Z.2-C.0 M.0-B.2 B.1-C.1 C.2-U.0 L.1-M.2 M.1-W.0 V.0-L.2'.split())]
    expected=[(0,'000110','X.0','B.0'),(1,'0100','A.0','A.1'),(2,'011100','L.0','M.0'),
              (2,'000100','M.2','L.1'),(2,'011100','N.2','N.1'),(3,'01111100','W.0','V.0'),
              (3,'01110000','U.2','U.1')]
    for t,(index,b,p,q) in enumerate(expected):
        labels,links=layouts[index]
        def pos(x):
            return [labels.index(x[0]),int(x[2])]
        edges=[pos(x)+pos(y) for x,y in (e.split('-') for e in links)]
        want=Network(dict(bits=b,edges=edges,P=pos(p),Q=pos(q)))
        assert paths['KD'][t].encode()==want.encode(),t
    assert engine.stats['KD']['sticky']==4 and engine.stats['KD']['limit']==125
    assert paths['KD'][124].count==126 and paths['KD'][125].count==128
    assert len(paths['KB'])==2049
    for t,x in enumerate(paths['KB']):
        assert x.count==6 and x.other[0]==3 and x.cars[0]//3 in (0,2,3) and x.cars[1]//3 in (1,4,5)
        assert x.cars[0]!=0 and x.cars[1]!=3
        assert x.edges==paths['KB'][0].edges
    # Parse the locked mathematical table rather than relying on program output.
    tab=text.split('### 2.3')[1].split('### 2.4')[0]
    lines=[line for line in tab.splitlines() if re.match(r'^\| [0-8] \|',line)]
    assert len(lines)==9
    for t,line in enumerate(lines):
        expected=[]
        for cell in line.split('|')[2:4]:
            flat=cell.replace(chr(92)+',','').replace('_','').replace('{','').replace('}','')
            expected.append(','.join(re.findall('[RF][0-3][01]|[01]',flat)))
        assert paths['KE'][t].encode()=='/'.join(expected),(t,line,expected)
    assert ''.join(e[:1] for _,e,_ in engine.records['KE'])=='X=------'
    assert engine.records['KE'][5][1]=='-:W11:W11'


def usable(seq,i):
    if i>=len(seq):
        return None
    node=seq[i]
    return node if (node.count if isinstance(node,Network) else sum(len(w) for w in node.w))<128 else None


def compare_motion(engine,x,y,side,cat):
    assert x.mechanics(side)==y.mechanics(side)
    engine.isolated[cat]+=1


def capture(engine,tag,origin,reason):
    record={k:'' for k in ['state','N','P0','P1','J']}
    record['reason']=reason
    traces={}
    if origin:
        record['state']=origin.encode()
        for name in ['N','P1','P0']:
            size=32 if name=='N' else 16
            start=origin if name=='N' else origin.alter(name)
            seq=engine.run(tag+'/'+name,start,size-1,'read')
            traces[name]=seq
            if usable(seq,size-1):
                record[name]=''.join(z.bits() for z in seq)
            else:
                record['reason']='read_limit'
            if isinstance(start,Double) and name!='N':
                for s,t in zip(traces['N'],seq):
                    for j in [0,1]:
                        compare_motion(engine,s,t,j,'probe')
        if len(record['P0']+record['P1'])==64:
            record['J']=record['P0']+record['P1']
    return record,traces


def lev(a,b):
    n,m=len(a),len(b)
    costs=[[x+y for y in range(m+1)] for x in range(n+1)]
    for y in range(1,m+1):
        for x in range(1,n+1):
            costs[x][y]=min(1+min(costs[x-1][y],costs[x][y-1]),costs[x-1][y-1]+int(a[x-1]!=b[y-1]))
    return [costs[n][m],max(n,m)]


def distances(x,y):
    if x is None or y is None:
        return None
    if isinstance(x,Network):
        pieces=[lev(json.loads(x.encode()),json.loads(y.encode()))]
    else:
        pieces=[lev(x.w[j],y.w[j]) for j in [0,1]]
    return {'parts':pieces,'total':list(map(sum,zip(*pieces)))}


def branch(engine,path,seed,t):
    prefix=seed+'@'+str(t)
    e=seed.startswith('E')
    valid=usable(path,t)
    clean,normal=capture(engine,prefix+'/clean',valid,'' if valid else 'no_source')
    result={'seed':seed,'clean':clean}
    old=usable(path,t-64)
    for arm in (['cut','flip'] if e else ['flip']):
        report=dict(first_data=None,first_motion=None,first_mouth=None,edits=[])
        why='no_target' if old else 'no_source'
        changed=old.alter(arm) if old else None
        end=None
        if changed:
            seq=engine.run(prefix+'/'+arm,changed,64,arm)
            end=usable(seq,64)
            why='' if end else 'damage_limit'
            report['edits']=[distances(usable(path,t-64+d),usable(seq,d)) for d in (16,64)]
            if e:
                for i,(a,b) in enumerate(zip(path[t-64:t+1],seq)):
                    compare_motion(engine,a,b,1,arm+'_right')
                    if arm=='flip':
                        compare_motion(engine,a,b,0,'flip_left')
                    if report['first_data'] is None and a.w[1]!=b.w[1]:
                        report['first_data']=i
                    if report['first_mouth'] is None and a.w[1][0]!=b.w[1][0]:
                        report['first_mouth']=i
        report['read'],traces=capture(engine,prefix+'/'+arm,end,why)
        if e:
            for k in traces:
                for orig,mut in zip(normal[k],traces[k]):
                    compare_motion(engine,orig,mut,1,arm+'_read_right')
                    if arm=='flip':
                        compare_motion(engine,orig,mut,0,'flip_read_left')
        result[arm]=report
    return result


def hd(x,y):
    if x and y:
        assert len(x)==len(y)
        return bin(int(x,2)^int(y,2)).count('1')
    return None


def mark(pair):
    clean=[h['clean'] for h in pair]
    flags={}
    for field in ['N','J','state']:
        vals=[h[field] for h in clean]
        flags[field]=len(set(vals))==2 if all(vals) else None
    masks=[h[k] for k in ('P0','P1') for h in clean]
    xor=''
    if all(masks):
        x=0
        for m in masks:
            x ^= int(m,2)
        xor=format(x,'032b')
    flags['interaction']=int(xor,2)!=0 if xor else None
    for index,h in enumerate(pair):
        for op in ('flip','cut'):
            if op not in h:
                continue
            rec=h[op]
            scores={}
            for field in ('N','J'):
                w=rec['read'][field]
                a,b=clean[index][field],clean[index^1][field]
                own,other=hd(w,a),hd(w,b)
                good=own is not None and other is not None and own<other
                r=dict(dist=[own,other],unique=good,hit=good and own<17)
                if 'cut' in h:
                    left=[hd(w[::2],s[::2]) for s in (a,b)]
                    right=[hd(w[1::2],s[1::2]) for s in (a,b)]
                    fail=None not in left and left[0]>=left[1]
                    r.update(left=left,right=right,rescue=fail and r['hit'],rescue_nn=fail and good)
                scores[field]=r
            rec['scores']=scores
            rec['identity']=scores['N']['hit'] and scores['J']['hit']
            rec['local']=bool(rec['edits']) and all(e is not None and e['total'][0]<=e['total'][1]//2 for e in rec['edits'])
            rec['passed']=rec['identity'] and rec['local']
    return dict(histories=pair,xor=xor,flags=flags,read=all(flags.values()),
                injury=pair[0]['flip']['passed'] and pair[1]['flip']['passed'])


def verdict(stats,groups):
    out={}
    for l in ['D','E']:
        pool={k for k,v in stats.items() if v['line']==l and v['kind']!='check'}
        natural={k for k in pool if stats[k]['kind']=='natural'}
        safety={}
        for label,paths in [('natural',natural),('derived',pool-natural)]:
            stop={k for k in paths if stats[k]['limit'] is not None}
            sticky={k for k in paths if stats[k]['sticky'] is not None}
            safety[label]=dict(paths=len(paths),limit=sorted(stop),sticky=sorted(sticky),either=sorted(stop|sticky))
        ok=all(not row['either'] for row in safety.values())
        remain={k for k in groups if k[0]==l}
        stand={}
        together={}
        for gate in ['growth','read','injury']:
            win={k for k in groups if k[0]==l and groups[k]['passes'][gate]}
            remain &= win
            stand[gate]=sorted(win)
            together[gate]=sorted(remain)
        out[l]=dict(safety=safety,safe=ok,single=stand,cumulative=together,
                    decision='FAIL' if not ok or len(remain)<2 else 'PASS')
    return out


def reconstruct():
    data,jobs=validate_inputs()
    r=Replay()
    mathematical_tests(r,data,jobs)
    paths={}
    paired=defaultdict(dict)
    reads={}
    for row in jobs:
        name=row['id']
        if row['task']=='natural':
            init=Network if row['line']=='D' else Double
            paths[name]=r.run(name,init(data[name]),int(row['t']),'natural')
        if row['task']=='read':
            paired[row['group'],row['t']][row['history']]=name
    groups={}
    for (g,t),members in sorted(paired.items()):
        pair=[]
        for i in '01':
            seed=members[i]
            h=branch(r,paths[seed],seed,int(t))
            pair.append(h)
            for arm in ('clean','flip','cut'):
                if arm in h:
                    reads[seed,t,arm]={'group':g,'seed':seed,'T':t,'arm':arm,**(h[arm] if arm=='clean' else h[arm]['read'])}
        group=groups.setdefault(g,{'times':{}})
        group['times'][t]=mark(pair)
    for g,row in groups.items():
        row['passes']={'growth':all(r.stats[h['seed']]['dynamics']['passed'] for h in row['times']['256']['histories']),
                       'read':all(z['read'] for z in row['times'].values()),
                       'injury':all(z['injury'] for z in row['times'].values())}
    diag=dict(groups=groups,papers={k:True for k in ['KB','KE','KD']})
    return r,reads,diag,verdict(r.stats,groups)


def exact(a,b,where):
    assert type(a) is type(b),(where,type(a),type(b))
    if isinstance(a,dict):
        assert a.keys()==b.keys(),(where,a.keys()^b.keys())
        for k in a:
            exact(a[k],b[k],where+'/'+k)
    elif isinstance(a,list):
        assert len(a)==len(b),(where,len(a),len(b))
        for k,(x,y) in enumerate(zip(a,b)):
            exact(x,y,where+'/'+str(k))
    else:
        assert a==b,(where,a,b)


def verify():
    r,reads,diag,summary=reconstruct()
    # No primary output has been used to initialize states, scores, or expected keys.
    count=Counter()
    with gzip.open('frames.csv.gz','rt',encoding='ascii',newline='') as f:
        stream=csv.reader(f)
        assert next(stream)==['path','offset','state','outgoing','sticky']
        for k,t,key,ev,stick in stream:
            assert int(t)==count[k],(k,t)
            want=r.records[k][int(t)]
            assert want==(key,ev,stick),(k,t,want,(key,ev,stick))
            count[k]+=1
    assert count==Counter({k:len(trace) for k,trace in r.records.items()})
    seen=set()
    with open('readings.csv',newline='') as f:
        for line in csv.DictReader(f):
            key=line['seed'],line['T'],line['arm']
            assert key not in seen
            exact(reads[key],line,str(key))
            seen.add(key)
    assert len(seen)==len(reads)==160
    for name,expect in [('summary',summary),('trajectories_summary',r.stats),('diagnostics',diag)]:
        exact(expect,json.loads(Path(name+'.json').read_text()),name)
    return dict(status='PASS',differences=0,spec_sha256=sha256(Path('DESIGN.md').read_bytes()).hexdigest(),
                paths=len(count),frames=sum(count.values()),readings=len(reads),cases=99,
                by_kind=Counter(v['kind'] for v in r.stats.values()),papers=diag['papers'],
                checks=['all inputs','D oriented port matching, connectivity, P/Q, size ledger',
                        'E two closed cycles, R/F, length ledger, anchored seam',
                        'all frames, events and sticky flags','all reading rows and distances',
                        'all trajectory summaries, diagnostics, rescue tests and four gates'],
                motion_comparisons=r.isolated,
                decisions={k:v['decision'] for k,v in summary.items()})


if __name__=='__main__':
    try:
        report=verify()
    except Exception as problem:
        Path('verification.json').write_text(json.dumps(dict(status='FAIL',error=repr(problem)))+'\n')
        raise
    result=json.dumps(report,indent=2,sort_keys=True)+'\n'
    Path('verification.json').write_text(result)
    print(result)
