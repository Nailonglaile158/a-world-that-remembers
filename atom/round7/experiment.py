"""Round 7. Immutable states; all dynamics are functions of local structure."""
import csv
import hashlib
import json
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

P = Path(__file__).resolve().parent
RULES = ('G2a', 'G2b')
LIMIT = 128
TIP = ()
BASE = (TIP, TIP)


def save(name, data):
    (P/name).write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

class Counts(NamedTuple):
    inner: int = 0
    outer: int = 0
    deep: int = 0
    birth_in: int = 0
    death_in: int = 0
    birth_out: int = 0
    death_out: int = 0


def encode(t):
    return '('+encode(t[0])+encode(t[1])+')' if t else '.'


def parse(code):
    stream = iter(code)
    def get():
        if next(stream)=='.':
            return TIP
        a,b = get(),get()
        assert next(stream)==')'
        return a,b
    tree = get()
    assert encode(tree)==code
    return tree


def walk(t,path=''):
    yield path,t
    for i,c in enumerate(t):
        yield from walk(c,path+str(i))


def edit(t,path,func):
    if not path:
        return func(t)
    a,b = t
    return (edit(a,path[1:],func),b) if path[0]=='0' else (a,edit(b,path[1:],func))


def rotate(t,side):
    a,b = t
    return (a[0],(a[1],b)) if side==0 else ((a,b[0]),b[1])


def replace(a,b,side):
    if side==1:
        x,y = b
        if not y and bool(a)!=bool(x):
            return ((a,x),y) if not a else (b,a)
        return (a,y),x
    x,y = a
    return (TIP,a) if not x and y else (y,(x,TIP))


@lru_cache(maxsize=32768)
def fold(t,selected=False):
    if not t or t==BASE:
        return t,0
    side = int(bool(t[1]))
    a,x = fold(t[0],side==0)
    b,y = fold(t[1],side==1)
    if selected:
        return (a,b),x+y
    return replace(a,b,side),x+y+1


def single(t):
    return bool(t) and bool(t[0])!=bool(t[1])


@lru_cache(maxsize=32768)
def terminals(t,threshold,chain=0):
    if not t:
        return t,0,0
    if t==BASE:
        return (TIP,BASE),1,0
    unary = single(t)
    chain = min(chain+1,threshold) if unary else 0
    if chain==threshold and BASE in t:
        return BASE,0,1
    a,x,y = terminals(t[0],threshold,chain)
    b,u,v = terminals(t[1],threshold,chain)
    return (a,b),x+u,y+v


@lru_cache(maxsize=16384)
def step(rule,s,v,block=False):
    blocked = block or v=='freeze_inner'
    grow = v!='no_growth'
    outer = int(s!=BASE)
    if blocked:
        t = replace(*s,int(bool(s[1]))) if outer else s
        inner = 0
    else:
        t,num = fold(s)
        inner = num-outer
    assert shape(t)[0]==shape(s)[0]
    x = y = o = 0
    if grow and (not blocked or t==BASE):
        o = int(t==BASE)
        t,x,y = terminals(t,2 if rule=='G2a' else 3)
        x -= o
    if v=='flatten' and shape(t)[0]<LIMIT:
        t = BASE
    return t,Counts(inner+x+y,outer+o,0,x,y,o)



def sign(rule,s):
    return ''.join('1' if x else '0' for x in s)


@lru_cache(maxsize=32768)
def shape(t):
    if not t:
        return 0,0
    n,d = shape(t[0])
    m,h = shape(t[1])
    return 1+n+m,1+max(d,h)


def size(rule,s):
    return shape(s)[0]


def probe(s,on):
    return (s,BASE) if on else (BASE,s)


def witness(rule,path,v,t0):
    for t in range(t0,t0+61):
        z = path[t]
        for k in range(t+1,t+5):
            z = step(rule,z,v,block=k==t+1)[0]
            if size(rule,z)>=LIMIT or z==path[k]:
                break
            if sign(rule,z)!=sign(rule,path[k]):
                return [t,k]
    return None


def intervals(tree):
    records,keys = {},{}
    def visit(t,p,left):
        if not t:
            return left
        k = visit(t[0],p+'0',left)
        right = visit(t[1],p+'1',k+1)
        records[k] = (left,right)
        keys[p] = k
        return right
    assert visit(tree,'',0)==len(records)
    return records,keys


from itertools import combinations

RINGS = {f'R{r}_{n}':(r,n) for r in (110,30) for n in (64,128)}
SYSTEMS = (*RULES,*RINGS)
DELAYS = (128,256,512,1024)
CHECKS = (384,512,1024,2048)
H = tuple(format(i,'03b') for i in range(8))


def snapshot():
    root = P.parents[1]
    files = list(root.glob('*.md'))+[root/'atom/README.md']
    for folder in [root/'h1']+[P.parent/('round%d%s'%(i,s))
                             for i in range(1,7) for s in ('','_agy_blind')]:
        assert folder.is_dir()
        files.extend(x for x in folder.rglob('*') if x.is_file())
    return {str(f.relative_to(root)):digest(f) for f in sorted(files)}


def load(name):
    return json.loads((P/name).read_text())


def guard():
    if not __debug__:
        raise RuntimeError('Do not disable assertions')
    assert digest(P/'DESIGN.md')==(P/'design.sha256').read_text().split()[0]
    assert snapshot()==load('protected-before.json')


def sites(t):
    edges = [(p,j) for p,z in walk(t) for j,c in enumerate(z) if c]
    for triple in combinations(edges,3):
        if len({q for p,j in triple for q in (p,p+str(j))})==6:
            return triple
    return ()


def rotated(t,edges,h):
    for (p,j),bit in sorted(zip(edges,h),key=lambda q:-len(q[0][0])):
        if bit=='1':
            t = edit(t,p,lambda x:rotate(x,j))
    return encode(t)


def inputs():
    rows = []
    for rule in RULES:
        for i in range(33):
            if i<3:
                seed = -1-i
                t = parse(('((..).)','((..)(..))','(((..).).)')[i])
            else:
                seed = (i-3)%15
                rng = random.Random(seed)
                t = TIP
                for _ in range(6 if i<18 else 12):
                    leaves = [p for p,z in walk(t) if not z]
                    t = edit(t,leaves[rng.randrange(len(leaves))],lambda _:BASE)
            edges = sites(t) if i>=18 else ()
            histories = {h:rotated(t,edges,h) for h in H} if edges else {}
            rows.append(dict(id=rule[-1]+'%02d'%i,system=rule,seed=seed,base=encode(t),
                             cohort=i>=18,sites=edges,histories=histories))
    for rule,(_,n) in RINGS.items():
        for seed in range(15):
            rng = random.Random(seed)
            a = ''.join(str(rng.randrange(2)) for _ in range(n))
            edges = [0,n//3,2*n//3]
            histories = {}
            for h in H:
                b = list(a)
                for j,bit in zip(edges,h):
                    b[j] = str(int(b[j])^int(bit))
                histories[h] = ''.join(b)
            rows.append(dict(id=rule+'_%02d'%seed,system=rule,seed=seed,base=a,
                             cohort=True,sites=edges,histories=histories))
    return rows


def cases(rows):
    for row in rows:
        yield [row['id'],row['system'],'long','base',0,2048]
        yield [row['id'],row['system'],'damage','base',384,256]
        if row['cohort']:
            for h in H:
                for window in DELAYS:
                    yield [row['id'],row['system'],'clean',h,window,32]
                yield [row['id'],row['system'],'injured',h,512,32]


def unpack(rule,text):
    return parse(text) if rule in RULES else int(text[::-1],2)


def fmt(rule,s):
    return encode(s) if rule in RULES else format(s,'0%db'%RINGS[rule][1])[::-1]


def ca_step(rule,s):
    # Integer bit i is cell i. Evaluate the elementary rule in bit slices.
    number,n = RINGS[rule]
    mask = (1<<n)-1
    l = ((s<<1)&mask)|(s>>(n-1))
    r = (s>>1)|((s&1)<<(n-1))
    if number==30:
        return l^(s|r)
    return (s^r)|(s & ~l)


def over(rule,s):
    return rule in RULES and shape(s)[0]>=LIMIT


def signature(rule,s):
    return sign(rule,s) if rule in RULES else str(s&1)+str((s>>1)&1)


def evolve(rule,s,n,inner=None):
    path = [s]
    for _ in range(n):
        if over(rule,s):
            break
        if rule in RULES:
            s,c = step(rule,s,'main')
            if inner is not None:
                inner.append(c.inner)
        else:
            s = ca_step(rule,s)
        path.append(s)
    return path


def first_repeat(path):
    seen = {}
    for i,z in enumerate(path):
        if z in seen:
            return [seen[z],i,i-seen[z]]
        seen[z] = i


def checkpoint(rule,path,counts,h):
    rep = first_repeat(path[:h+1])
    result = dict(repeat=rep)
    if len(path)<=h or over(rule,path[h]):
        kind = 'runaway_explosion'
    elif rep and rep[2]==1:
        kind = 'frozen'
    elif rep and rep[2]<=16:
        kind = 'short_cycle'
    elif rule in RINGS:
        kind = 'long_cycle' if rep else 'unrepeated'
    else:
        halves = []
        for u in (h-128,h-64):
            tr = range(u+1,u+65)
            halves.append(dict(inner=sum(counts[i]>0 for i in tr),
                               surface=sum(sign(rule,path[i])!=sign(rule,path[i-1]) for i in tr),
                               witness=witness(rule,path,'main',u)))
        result['halves'] = halves
        live = all(x['inner']>=8 and x['surface'] and x['witness'] for x in halves)
        kind = 'living_folded' if live else 'unresolved'
    return dict(result,classification=kind)


def distance(a,b):
    common = 0
    for i,j in zip(a,b):
        if i!=j:
            break
        common += 1
    return len(a)+len(b)-2*common


def injury(rule,s,edges):
    if rule in RINGS:
        i = RINGS[rule][1]//2
        return s^(1<<i),i,{i}
    choices = [(p,j) for p,t in walk(s) if len(p)>=3 for j,c in enumerate(t) if c]
    if not choices:
        return None
    old = [q for p,j in edges for q in (p,p+str(j))]
    def score(e):
        p,j = e
        sep = min((distance(a,b) for a in (p,p+str(j)) for b in old),default=0)
        return len(p),sep
    p,j = max(choices,key=score)
    keys = intervals(s)[1]
    return edit(s,p,lambda z:rotate(z,j)),[p,j,len(p),score((p,j))[1]],{keys[p],keys[p+str(j)]}


def difference(rule,a,b,excluded):
    if rule in RINGS:
        diff = bin(a^b).count('1')
        n = RINGS[rule][1]
        outside = diff-(((a^b)>>(n//2))&1)
    else:
        x,y = intervals(a)[0],intervals(b)[0]
        equal = {k for k in x.keys()&y.keys() if x[k]==y[k]}
        n = max(len(x),len(y))
        diff = n-len(equal)
        outside = max(len(x.keys()-excluded),len(y.keys()-excluded))-len(equal-excluded)
    return dict(diff=diff,den=n,spread=diff/n,outside_affected=outside,
                surface_diff=int(signature(rule,a)!=signature(rule,b)))


def damage_class(curve,d,explosion,rep):
    x = curve[min(len(curve)-1,d)]
    a,n = x['diff'],x['den']
    if (explosion is not None and explosion<=d) or a*2>n:
        tag = 'chaotic_blender'
    elif rep and rep[1]<=d and rep[2]<=16:
        tag = 'collapsed'
    elif not a and any(z['diff'] for z in curve[:17]):
        tag = 'self_healed'
    elif 0<100*a<=35*n and x['outside_affected']:
        tag = 'true_localized'
    elif not x['outside_affected']:
        tag = 'dead_island'
    else:
        tag = 'intermediate'
    return tag+'_'+str(d)


def damage(rule,path,d,edges=()):
    if len(path)<=384 or over(rule,path[384]):
        return dict(status='exploded_before_damage'),[]
    hit = injury(rule,path[384],edges)
    if not hit:
        return dict(status='no_target'),[]
    z,target,excluded = hit
    hurt = evolve(rule,z,d)
    curve = [difference(rule,a,b,excluded) for a,b in zip(path[384:385+d],hurt)]
    assert curve[0]['diff']==(2 if rule in RULES else 1) and not curve[0]['outside_affected']
    rep = first_repeat(hurt)
    boom = len(hurt)-1 if over(rule,hurt[-1]) else None
    origin = len(path)-385 if len(path)<=385+d and over(rule,path[-1]) else None
    stop = min((x for x in (boom,origin) if x is not None),default=None)
    out = dict(status='ok' if stop is None else 'runaway_explosion',target=target,
               endpoints=sorted(excluded),wounded_start=fmt(rule,z),repeat=rep,
               explosion_delta=boom,natural_explosion_delta=origin,
               collapse=bool(rep and rep[2]<=16),curve=curve,
               peak_16=max(x['spread'] for x in curve[:17]),
               first_equal=next((j for j,x in enumerate(curve) if not x['diff']),None),
               surface_steps=sum(x['surface_diff'] for x in curve),
               transient_outside=any(x['outside_affected'] for x in curve[1:17]))
    for k in [16,64,128,256]:
        if k>d:
            continue
        x = curve[k] if k<len(curve) else {}
        out['spread_'+str(k)] = x.get('spread')
        out['outside_affected_'+str(k)] = x.get('outside_affected')
        if k>=64:
            out['class_'+str(k)] = damage_class(curve,k,stop,rep)
    return out,hurt


def long_run(row):
    rule = row['system']
    counts = [0]
    path = evolve(rule,unpack(rule,row['base']),2048,counts)
    points = {str(t):checkpoint(rule,path,counts,t) for t in CHECKS}
    wound,_ = damage(rule,path,256)
    rep = points['2048']['repeat']
    boom = len(path)-1 if over(rule,path[-1]) else None
    late = None
    if points['512']['classification']=='living_folded':
        if boom:
            late = ['runaway_explosion',boom]
        elif rep and rep[2]<=16:
            late = ['frozen' if rep[2]==1 else 'short_cycle',rep[1]]
    return dict(id=row['id'],system=rule,cohort=row['cohort'],seed=row['seed'],
                checkpoints=points,late_failure=late,stop=len(path)-1,explosion=boom,
                snapshots={str(t):fmt(rule,path[t]) for t in sorted(set(CHECKS+(len(path)-1,))) if t<len(path)},
                peak_size=max(shape(t)[0] for t in path) if rule in RULES else RINGS[rule][1],
                damage=wound)


def readout(rule,path,t):
    result = dict(state='',N='',P0='',P1='',status='ok',events=[])
    if len(path)<=t or over(rule,path[t]):
        result.update(status='exploded_before_delay',events=[['base',len(path)-1,shape(path[-1])[0]]])
        return result
    s = path[t]
    result['state'] = fmt(rule,s)
    for label in ['N','P0','P1']:
        if label=='N':
            p = path[t:t+33]
            assert len(p)==33 or over(rule,p[-1])
        else:
            on = int(label[-1])
            z = probe(s,on) if rule in RULES else s^(1<<on)
            if rule in RULES:
                assert signature(rule,z)=='11' and shape(z)[0]==shape(s)[0]+2
            p = evolve(rule,z,16)
        if over(rule,p[-1]):
            result.update(status='exploded_during_read')
            result['events'].append([label,len(p)-1,shape(p[-1])[0]])
        else:
            result[label] = ''.join(signature(rule,z) for z in p[1:])
    return result


def history_run(row,h):
    rule = row['system']
    path = evolve(rule,unpack(rule,row['histories'][h]),1056)
    clean = [readout(rule,path,t) for t in DELAYS]
    wound,hurt = damage(rule,path,128,row['sites'])
    if hurt:
        extended = hurt+evolve(rule,hurt[-1],32)[1:]
        injured = readout(rule,extended,128)
    else:
        injured = dict(state='',N='',P0='',P1='',events=[],status=wound['status'])
    return clean+[injured],dict(id=row['id'],history=h,damage=wound,
                     stop=len(path)-1,explosion=len(path)-1 if over(rule,path[-1]) else None)


FIELDS = 'input_id system task history delay duration'.split()
OUTPUT = 'status state N P0 P1 events'.split()


def records(rows):
    for row in rows:
        yield 'long',long_run(row)
        if row['cohort']:
            if not row['histories']:
                yield 'hist',dict(id=row['id'],status='insufficient_sites')
                continue
            for h in H:
                obs,info = history_run(row,h)
                yield 'hist',info
                for i,x in enumerate(obs):
                    yield 'read', [row['id'],row['system'],'clean' if i<4 else 'injured',
                                   h,DELAYS[i] if i<4 else 512,32]+[x[k] for k in OUTPUT[:-1]]+[json.dumps(x['events'])]


def run():
    guard()
    rows = inputs()
    save('inputs.json',rows)
    with (P/'cases.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(FIELDS)
        w.writerows(cases(rows))
    data = dict(long=[],hist=[])
    with (P/'readings.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(FIELDS+OUTPUT)
        for kind,x in records(rows):
            if kind=='read':
                w.writerow(x)
            else:
                data[kind].append(x)
    # Store complete per-frame data without rounding or lossy compression.
    (P/'trajectories.json').write_text(json.dumps(data,separators=(',',':'))+'\n')
    print('locked design',digest(P/'DESIGN.md'),'bases',len(data['long']),'histories',len(data['hist']))
    guard()


if __name__=='__main__':
    run()
