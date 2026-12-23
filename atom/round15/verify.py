"""Independent reconstruction with right-mover queues and two string arcs."""
from collections import defaultdict, Counter
from itertools import product
from pathlib import Path
import json
import csv
import gzip
import os
from hashlib import sha256

os.chdir(Path(__file__).resolve().parent)
if not __debug__:
    raise RuntimeError('Assertions required')


def inventory():
    # Reconstruct the fixed specification independently of the two input files.
    seeds, tasks, pairing = {}, {}, {}
    for h in (1,2):
        for outer in ('0001','0110','1011','1111'):
            group='A%d-%s'%(h,outer)
            for b in (0,1):
                name=group+'-'+str(b)
                left,right=outer[:2],outer[2:]
                w=left+('10' if b else '01')+right
                w=w.translate(str.maketrans('01','ab'))[:1]+w[1:]
                if h==2:
                    w=w[:4]+('b' if w[4]=='1' else 'a')+w[-1]
                seeds[name]=w
                pairing[name]=(group,str(b))
    n=0
    for size in range(2,7):
        for where in range(1,size):
            for rest in product('01',repeat=size-2):
                n+=1
                bits=''.join(rest)
                word='R'+bits[:where-1]+'F'+bits[where-1:]
                key='C%03d'%n
                seeds[key]=word
                if size==6 and where in (1,5) and bits[1]!=bits[2]:
                    pairing[key]=('C%d-%s'%((1 if where==5 else 2),bits[0]+bits[3]),bits[1])
    checks={'K9':'R1111F','K10':'R01011010F'}
    for b in ['0','1']:
        checks['K98'+b]='R'+'01'*24+'10'*5+b+'110'+'10'*17+'F'
    data=json.loads(Path('inputs.json').read_text())
    assert data=={'natural':seeds,'checks':checks}
    with open('cases.csv',newline='') as f:
        rows=list(csv.reader(f))
    assert rows.pop(0)==['task','line','seed','alt','group','history','t']
    expected=[]
    for key in seeds:
        expected.append(['natural',key[0],key,'','','','256' if key.startswith('A') else '2048'])
    for key,(group,b) in pairing.items():
        for t in (['128'] if key.startswith('A') else ['256','1024']):
            expected.append(['read',key[0],key,'',group,b,t])
    for k,z,t in [('K9','','29'),('K10','','1020'),('K980','K981','100')]:
        expected.append(['check','C',k,z,'','',t])
    assert sorted(expected)==sorted(rows)
    for task,l,k,z,g,b,t in rows:
        tasks[task,k,int(t)]=(l,z,g,b)
    assert len(tasks)==196 and n==129
    return data,tasks


# A is a cyclic sequence of (head bit, queue of left movers up to next R).
# Emissions join the PREVIOUS queue. The marked head remains slot zero.
def unpack(w):
    if w[0]=='R':
        assert w.count('R')==w.count('F')==1
        return tuple(w[1:].split('F'))
    items=[]
    for c in w:
        if c in 'ab':
            items.append((c,''))
        else:
            a,q=items[-1]
            items[-1]=(a,q+c)
    return tuple(items)


def pack(state):
    if isinstance(state[0],str):
        return 'R'+state[0]+'F'+state[1]
    return ''.join(a+q for a,q in state)


def tick(state):
    if isinstance(state[0],tuple):
        heads, queues, extra, events=[],[],[],[]
        for a,q in state:
            if q:
                events.append(a+q[0])
                heads.append('b' if a=='a' and q[0]=='0' else 'a')
                extra.append(('1' if a=='b' else '')+('0' if q[0]=='1' else '')+
                             ('0' if a=='a' and q[0]=='1' else ''))
                queues.append(q[1:])
            else:
                heads.append(a)
                extra.append('')
                queues.append('')
        returns=extra[1:]+extra[:1]
        return tuple((a,q+s) for a,q,s in zip(heads,queues,returns)), '+'.join(events) or 'idle'
    u,v=state
    if len(u)<2:
        left='01' if v[-3:] in ('101','010') else '00'
        right='10' if v[:3] in ('101','010') else '00'
        center={'0':'1','1':'0','':''}[u]
        return (left+v+right,center),'meet'+str(len(u))
    a='1' if u[0]=='0' else ('' if v.endswith('00') else '0')
    b='1' if u[-1]=='0' else ('' if v.startswith('00') else '0')
    return (u[1:-1],b+v+a),'walk%d%d'%(not a,not b)


def signal(state):
    if isinstance(state[0],tuple):
        a,q=state[0]
        return str(int(a=='b'))+((q[0] if q else str(int(state[1%len(state)][0]=='b'))))
    u,v=state
    return '%d%d'%(u.startswith('1'),v.endswith('1'))


def shift(w):
    if w[0]=='R':
        return w
    # Include every rotation of the bare ring, independent of marked queue.
    copy=w+w
    return min(copy[k:k+len(w)] for k in range(len(w)-1,-1,-1))


def pump(state):
    u,v=state
    if v or len(u)%2 or len(u)<8:
        return 0
    a,b=u[:len(u)//2],u[len(u)//2:]
    return int(a.startswith('0101') and a.endswith('0101') and b.startswith('1010')
               and b.endswith('1010') and not any(x in y for x in ['000','111'] for y in (a,b)))


def check_dynamics(line,seq,p):
    is_a=line=='A'
    start,width=(128,64) if is_a else (1024,512)
    lens=[len(s) for s in seq]
    complete=len(lens)==4*width+1 and lens[-1]<128
    windows=[]
    for base in [start,start+width]:
        sample=lens[base:base+width]
        changes=list(zip(sample,lens[base+1:base+width+1]))
        windows.append({'total':sum(sample),'up':sum(y>x for x,y in changes),
                        'down':sum(y<x for x,y in changes),'band':sum(15<x<65 for x in sample)})
    tests={'complete':complete,'long':p is None or p>=17,
           'growth':any(x>=(8 if is_a else 16) for x in lens[:65 if is_a else 257]),
           'turnover':min(min(w['up'],w['down']) for w in windows)>0}
    if is_a:
        tests['active']=all(any(x.isdigit() for x in state) for state in seq)
    else:
        tests.update(band=min(w['band'] for w in windows)>=256,
                     drift=complete and abs(windows[1]['total']-windows[0]['total'])<=2048)
    return {'passed':all(tests.values()),'tests':tests,'windows':windows}


class Replay:
    def __init__(self):
        self.summaries={}
        self.events=Counter()
        self.records={}
        self.total=0

    def run(self,key,w,horizon,role):
        assert key not in self.summaries
        state=unpack(w)
        assert pack(state)==w
        is_c=w.startswith('R')
        line='C' if is_c else 'A'
        mass=sum(1+(x in 'b1') for x in w)
        heads=len(state)
        first={}
        repeat=period=high=limit=None
        seq,acts,trace=[],[],[]
        for t in range(horizon+1):
            raw=pack(state)
            if is_c:
                assert len(state)==2 and not (set(''.join(state))-set('01'))
                assert raw.count('R')==raw.count('F')==1
            else:
                assert len(state)==heads and all(x in 'ab' and set(q)<=set('01') for x,q in state)
                assert sum(1+(x in 'b1') for x in raw)==mass
            assert unpack(raw)==state
            seq.append(raw)
            norm=shift(raw)
            if repeat is None:
                if norm not in first:
                    first[norm]=t
                else:
                    repeat=[first[norm],t]
                    period=t-first[norm]
            hit=pump(state) if is_c else 0
            if hit and high is None:
                high=t
            if is_c and len(raw)>=128:
                limit=t
            event=''
            if t<horizon and limit is None:
                state,event=tick(state)
                self.events[event]+=1
                acts.append(event)
                if is_c:
                    delta=4 if event.startswith('meet') else -event.count('1')
                else:
                    delta=event.count('a1')+event.count('b1')-event.count('a0')
                assert len(pack(state))==len(raw)+delta
            trace.append((raw,event,str(hit)))
            if limit is not None:
                break
        self.records[key]=trace
        self.total+=len(trace)
        record={'line':line,'kind':role,'end':len(seq)-1,'peak':max(len(s) for s in seq),
                'last':seq[-1],'repeat':repeat,'period':period,'highway':high,'limit':limit,
                'sha256':sha256(('\n'.join(seq)+'\n').encode()).hexdigest()}
        if role=='natural':
            record['dynamics']=check_dynamics(line,seq,period)
        self.summaries[key]=record
        return seq,acts


def check_papers(paths):
    def symmetric(s):
        return 'R'+s+s[::-1]+'F'
    nine=paths['K9'][0]
    uv=[('1111',''),('11','00'),('','00'),('0'*6,''),('0000','11'),('00','1111'),
        ('','111111'),('00'+'1'*6+'00',''),('0'+'1'*6+'0','11')]
    assert nine[:9]==['R'+u+'F'+v for u,v in uv]
    assert nine[13]==symmetric('000011')
    assert [i for i in range(20,30) if nine[i]==symmetric('00001111')]==[20,29]
    ten,events=paths['K10']
    assert all(ten[r*r+4*r]==symmetric('01'*(r+2)) for r in range(31))
    assert sum(e=='meet0' for e in events)==30 and events.count('walk00')==990
    assert pump(unpack(ten[0])) and max(map(len,ten[:-1]))==126
    assert len(ten)==1021 and len(ten[-2])==126 and len(ten[-1])==130
    ref,alt=[paths['K98'+s][0] for s in '01']
    assert ref[0][:59]+'1'+ref[0][60:]==alt[0] and ref[0][59]=='0'
    ns=[]
    for injured,ss in enumerate((ref,alt)):
        assert list(map(len,ss[:49]))==[98]*38+[98-injured]*11
        assert [i for i in range(1,101) if len(ss[i])>len(ss[i-1])]==[49,100-injured]
        assert paths['K98'+str(injured)][1][37]=='walk0'+str(injured)
        ns.append(''.join(signal(unpack(x)) for x in ss[64:96]))
    assert len(ns[0])==64 and ns[1]==ns[0].translate(str.maketrans('01','10'))
    return {'K9':{'frames':[20,29],'period':9},'K10':{'limit':1020,'lengths':[126,130]},
            'K98':{'N':ns,'hamming':64}}


def flip(w,i):
    return w[:i]+w[i].translate(str.maketrans('ab01','ba10'))+w[i+1:]


def get(ss,i):
    return None if i>=len(ss) or len(ss[i])>=128 else ss[i]


def sample(engine,prefix,w):
    data={'state':w,'N':'','P0':'','P1':'','noop0':'','noop1':'','J':''}
    if w is not None:
        for code in ('P1','P0','N'):
            v=w
            if code!='N':
                j=(1 if code=='P1' else len(w)-1)%len(w)
                if w[0]=='R':
                    if w[j]!='F':
                        v=flip(w,j)
                elif (w[j] in '1b')!=(w[0] in '1b'):
                    v=flip(flip(w,j),0)
                data['noop'+code[1]]=int(w==v)
            ss=engine.run(prefix+'/'+code,v,31 if code=='N' else 15,'read')[0]
            if len(ss[-1])<128:
                data[code]=''.join(map(signal,map(unpack,ss)))
        if len(data['P0']+data['P1'])==64:
            data['J']=data['P0']+data['P1']
    return data


def distance(x,y):
    # Full prefix matrix, single characters, no shift search.
    m,n=len(x),len(y)
    cost=[[i+j for j in range(n+1)] for i in range(m+1)]
    for j in range(1,n+1):
        for i in range(1,m+1):
            cost[i][j]=min(1+min(cost[i-1][j],cost[i][j-1]),
                           cost[i-1][j-1]+int(x[i-1]!=y[j-1]))
    return [cost[m][n],max(m,n),n-m]


def history(engine,seed,time,nature):
    natural,events=nature
    base=seed+'@'+str(time)
    clean=sample(engine,base+'/clean',get(natural,time))
    t0=time-64
    w=get(natural,t0)
    a=seed.startswith('A')
    jump=2 if a else 4
    edits=[]
    delta=miss=meet=injured=None
    valid=False
    if w:
        j=jump%len(w)
        valid=min(j,len(w)-j)==jump and (a or w[j].isdigit())
    if valid:
        if a:
            delta=1 if w[j] in '0a' else -1
        seq,actions=engine.run(base+'/injury',flip(w,j),64,'damage')
        injured=get(seq,64)
        for r in [16,64]:
            left=get(natural,t0+r)
            right=get(seq,r)
            edits.append(distance(left,right) if left and right else None)
        if not a:
            for r in range(1,min(len(seq),len(natural)-t0)):
                x=len(natural[t0+r])-len(natural[t0+r-1])
                y=len(seq[r])-len(seq[r-1])
                if miss is None and min(x,0)!=min(y,0):
                    miss=r
                if meet is None and (x==4)!=(y==4):
                    meet=r
    return {'seed':seed,'clean':clean,'hurt':sample(engine,base+'/hurt',injured),
            'target':valid,'edits':edits,'deltaQ':delta,'delete_diff':miss,'meet_diff':meet}


def evaluate(histories,line):
    x,y=[h['clean'] for h in histories]
    a,b=x['state'],y['state']
    flags={'marked':bool(a and b and a!=b),'distinct':bool(a and b and shift(a)!=shift(b))}
    for name in ['N','J']:
        flags[name]=len(x[name])==len(y[name])==64 and x[name]!=y[name]
    xor=''
    probes=[d[k] for d in (x,y) for k in ('P0','P1')]
    if all(probes):
        value=0
        for bits in probes:
            value ^= int(bits,2)
        xor=format(value,'032b')
    flags['interaction']=xor.count('1')>0
    first=None
    for k in ['interaction','J','N','distinct','marked']:
        if not flags[k]:
            first=k
    for i,h in enumerate(histories):
        scores={}
        eligible=h['target'] and all(e is not None and e[0]<=e[1]//2 for e in h['edits'])
        for k in ['N','J']:
            source=h['hurt'][k]
            ds=[]
            for target in [histories[i]['clean'][k],histories[1-i]['clean'][k]]:
                ds.append(bin(int(source,2)^int(target,2)).count('1') if source and target else None)
            scores[k]=ds
            eligible=eligible and None not in ds and ds[0]<ds[1] and (line=='A' or ds[0]<=16)
        h['scores']=scores
        h['pass_damage']=eligible
    return {'flags':flags,'first_failure':first,'xor':xor,'histories':histories,
            'read_ok':all(flags.values()),'damage_ok':all(h['pass_damage'] for h in histories)}


def totals(info,groups):
    reports={}
    for l in ['A','C']:
        natural={k for k,r in info.items() if r['line']==l and r['kind']=='natural'}
        row={'natural':len(natural),'dynamics_individual':len([s for s in natural if info[s]['dynamics']['passed']]),
             'single':{},'cumulative':{}}
        eligible={g for g in groups if g.startswith(l)}
        for stage in ('dynamics','reading','damage'):
            wins={g for g in groups if g[0]==l and groups[g]['passes'][stage]}
            eligible &= wins
            row['single'][stage]=sorted(wins)
            row['cumulative'][stage]=sorted(eligible)
        if l=='C':
            row['gate1']=True
            other={k for k in info if k.startswith('C')}-natural
            for cat,keys in [('natural_safety',natural),('derived_safety',other)]:
                h={s for s in keys if info[s]['highway'] is not None}
                c={s for s in keys if info[s]['limit'] is not None}
                row[cat]={'paths':len(keys),'highway':sorted(h),'limit':sorted(c),'either':sorted(h|c)}
                if h|c:
                    row['gate1']=False
        row['decision']='FAIL' if len(eligible)<2 or not row.get('gate1',True) else 'PASS'
        reports[l]=row
    return reports


def reproduce():
    data,tasks=inventory()
    engine=Replay()
    runs={}
    points=defaultdict(dict)
    readings={}
    for (task,key,t),(line,alt,g,h) in tasks.items():
        if task=='natural':
            runs[key]=engine.run(key,data['natural'][key],t,task)
        if task=='check':
            for name in (key,alt):
                if name:
                    runs[name]=engine.run(name,data['checks'][name],t,task)
        if task=='read':
            points[g,t][int(h)]=key
    paper=check_papers(runs)
    groups={}
    for (g,t),members in sorted(points.items()):
        ids=[members[0],members[1]]
        pair=[history(engine,s,t,runs[s]) for s in ids]
        for i,rec in enumerate(pair):
            for mode in ('clean','hurt'):
                row={'seed':ids[i],'group':g,'history':i,'T':t,'arm':mode,**rec[mode]}
                readings[ids[i],str(t),mode]={k:('' if v is None else str(v)) for k,v in row.items()}
        entry=groups.setdefault(g,{'times':{},'seeds':ids})
        entry['times'][str(t)]=evaluate(pair,g[0])
    for entry in groups.values():
        tests=[engine.summaries[s]['dynamics']['tests'] for s in entry['seeds']]
        entry['passes']={'dynamics':all(all(d.values()) for d in tests),
                         'reading':all(e['read_ok'] for e in entry['times'].values()),
                         'damage':all(e['damage_ok'] for e in entry['times'].values())}
    return engine,readings,{'groups':groups,'papers':paper},totals(engine.summaries,groups)


def compare_json(name,expected):
    actual=json.loads(Path(name+'.json').read_text())
    def check(e,a,p):
        assert type(e)==type(a),(p,type(e),type(a))
        if isinstance(e,dict):
            assert e.keys()==a.keys(),(p,e.keys()^a.keys())
            for k in e:
                check(e[k],a[k],p+'/'+k)
        elif isinstance(e,list):
            assert len(e)==len(a),(p,len(e),len(a))
            for i,v in enumerate(e):
                check(v,a[i],p+'/'+str(i))
        else:
            assert e==a,(p,e,a)
    check(expected,actual,name)


def verify():
    for m in ['design.sha256','spec.sha256']:
        for rec in Path(m).read_text().splitlines():
            val,file=rec.split()
            assert sha256(Path(file).read_bytes()).hexdigest()==val
    replay,readings,diag,summary=reproduce()
    # Only now open any outputs. Compare independently computed records by key.
    positions=Counter()
    with gzip.open('frames.csv.gz','rt',newline='') as f:
        stream=csv.reader(f)
        assert next(stream)==['path','offset','state','outgoing','highway']
        for name,offset,state,event,hit in stream:
            t=int(offset)
            assert t==positions[name]
            expected=replay.records[name][t]
            assert expected==(state,event,hit),(name,t,expected,state,event,hit)
            positions[name]+=1
    assert positions==Counter({k:len(v) for k,v in replay.records.items()})
    with open('readings.csv',newline='') as f:
        seen=set()
        for row in csv.DictReader(f):
            key=(row['seed'],row['T'],row['arm'])
            assert key not in seen and readings[key]==row,(key,row,readings[key])
            seen.add(key)
    assert len(seen)==len(readings)==96
    compare_json('trajectories_summary',replay.summaries)
    compare_json('diagnostics',diag)
    compare_json('summary',summary)
    return dict(status='PASS',differences=0,design_sha256=sha256(Path('DESIGN.md').read_bytes()).hexdigest(),
                method='queue emissions and two-arc string rewrites, independently scored before comparison',
                cases=196,readings=len(seen),paths=len(positions),frames=replay.total,
                events=sum(replay.events.values()),papers=diag['papers'],papers_passed=3,
                checks=['locked specs and full input enumeration','single ring, A mass and heads, C ants, size ledger',
                        'every frame, outgoing event and highway flag','all trajectory fields and hashes',
                        'every reading, probe and no-op','damage targets, distances and classification',
                        'all paper assertions','group and line decisions'],
                by_kind=dict(Counter(r['kind'] for r in replay.summaries.values())),
                verdicts={k:v['decision'] for k,v in summary.items()})


if __name__=='__main__':
    try:
        result=verify()
    except Exception as problem:
        Path('verification.json').write_text(json.dumps({'status':'FAIL','error':repr(problem)},indent=2)+'\n')
        raise
    Path('verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
