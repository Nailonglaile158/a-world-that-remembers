"""Round 6. Immutable states; all dynamics are functions of local structure."""
import csv
import hashlib
import json
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

P = Path(__file__).resolve().parent
VAR = ('main', 'freeze_inner', 'no_growth', 'flatten')
RULES = ('G2a', 'G2b')
DELAYS = (32, 128, 256)
SNAPS = (0, 16, 32, 64, 128, 256, 384, 400, 448, 512)
LIMIT = 128
TIP = ()
BASE = (TIP, TIP)


def save(name, data):
    (P/name).write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guard():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    sha = digest(P/'DESIGN.md')
    assert sha == (P/'design.sha256').read_text().split()[0]
    root = P.parents[1]
    files = {}
    dirs = ['h1', 'atom/README.md', 'README.md', 'PAPER.md', 'PAPER-v0.2-draft.md']
    for name in dirs + ['atom/round%d%s' % (i,s) for i in range(1,6)
                        for s in ('','_agy_blind')]:
        d = root/name
        for f in d.rglob('*') if d.is_dir() else [d]:
            if f.is_file():
                files[str(f.relative_to(root))] = digest(f)
    assert files == json.loads((P/'protected-before.json').read_text())
    return sha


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



def inputs():
    rows = []
    for rule in RULES:
        for i in range(33):
            if i<3:
                seed = -1-i
                t = parse(('((..).)','((..)(..))','(((..).).)')[i])
                path,side = '',0
                m = shape(t)[0]
            else:
                m = 6 if i<18 else 12
                seed = (i-3)%15
                rng = random.Random(seed)
                t = TIP
                for _ in range(m):
                    leaves = [p for p,z in walk(t) if not z]
                    t = edit(t,leaves[rng.randrange(len(leaves))],lambda _:BASE)
                path,side = rng.choice([(p,j) for p,z in walk(t)
                                        for j,c in enumerate(z) if c])
            b = edit(t,path,lambda z:rotate(z,side))
            rows.append(dict(id=rule[-1]+'%02d'%i,rule=rule,m=m,seed=seed,
                             a=encode(t),b=encode(b),edit=[path,side]))
    return rows


def initial(row,branch,v):
    return BASE if v=='flatten' else parse(row[branch])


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


@lru_cache(maxsize=8192)
def metrics(rule,s):
    n,d = shape(s)
    assert n>0
    return n,2*n+1,2*n,2 if n==1 else 3,d,2*n+1


def probe(s,on):
    return (s,BASE) if on else (BASE,s)


def read(rule,s,v,block=False):
    pair = []
    for on in (0,1):
        z = probe(s,on)
        trace = []
        for _ in range(16):
            if size(rule,z)>=LIMIT:
                break
            z = step(rule,z,v,block)[0]
            if size(rule,z)<LIMIT:
                trace.append(sign(rule,z))
        pair.append(''.join(trace) if len(trace)==16 else '')
    return pair


def interaction(traces):
    a,b,c,d = (int(z,2) for z in traces)
    return a^c,b^d,a^b^c^d


def distances(traces):
    return [bin(q).count('1') for q in interaction(traces)]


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


def regulated(kind,sz):
    if kind in ('runaway_explosion','short_cycle','frozen'):
        return False
    late = sz[385:]
    return (2*max(sz)>=3*sz[0] and sz[-1]>sz[0] and
            all(any(sz[i]>sz[i-1] for i in range(t,t+64)) and
                any(sz[i]<sz[i-1] for i in range(t,t+64)) for t in (385,449)) and
            max(late)<=2*min(late) and
            5*abs(sum(late[:32])-sum(late[-32:]))<=sum(late[:32]))


def classify(rule,path,v,counts):
    sz = [size(rule,z) for z in path]
    seen,repeat = {},None
    for t,s in enumerate(path):
        if s in seen:
            repeat = [seen[s],t,t-seen[s]]
            break
        seen[s] = t
    proofs = [None,None]
    halves,late = [],None
    if sz[-1]>=LIMIT:
        kind = 'runaway_explosion'
    else:
        assert len(path)==513
        for t in (385,449):
            h = range(t,t+64)
            halves.append([sum(counts[i].inner>0 for i in h),
                           sum(sign(rule,path[i])!=sign(rule,path[i-1]) for i in h),
                           sum(counts[i].deep for i in h)])
        late = dict(min=min(sz[385:]),max=max(sz[385:]),
                    changes=sum(path[i]!=path[i-1] for i in range(385,513)),
                    rises=sum(sz[i]>sz[i-1] for i in range(385,513)),
                    falls=sum(sz[i]<sz[i-1] for i in range(385,513)),
                    births=sum(c.birth_in+c.birth_out for c in counts[385:]),
                    deaths=sum(c.death_in+c.death_out for c in counts[385:]))
        if not late['changes'] or (repeat and repeat[2]==1):
            kind = 'frozen'
        elif repeat and repeat[2]<=16:
            kind = 'short_cycle'
        else:
            proofs = [witness(rule,path,v,t) for t in (384,448)]
            ok = all(x>=8 and y for x,y,z in halves)
            kind = 'living_folded' if ok and all(proofs) else 'unresolved'
    return dict(init_size=sz[0],peak_size=max(sz),final_size=sz[-1],
                stop=len(path)-1,classification=kind,late=late,repeat=repeat,
                halves=halves,witness=proofs,totals=Counts(*map(sum,zip(*counts)))._asdict(),
                self_regulated_growth=regulated(kind,sz))


def natural(row,branch,v,tr=None):
    rule = row['rule']
    s = initial(row,branch,v)
    raw = metrics(rule,initial(row,branch,'main'))
    first = metrics(rule,s)
    path,counts,c = [],[],Counts()
    for t in range(513):
        stats = metrics(rule,s)
        if t and v!='flatten':
            assert stats[0]-size(rule,path[-1])==c.birth_in+c.birth_out-c.death_in-c.death_out
        stop = stats[0]>=LIMIT or t==512
        if tr:
            snap = ''
            if t in SNAPS or stop:
                snap = encode(s)
            tr.writerow([row['id'],rule,v,branch,t,*stats,*c,int(t>0 and s!=path[-1]),
                         sign(rule,s),snap])
        path.append(s)
        counts.append(c)
        if stop:
            break
        s,c = step(rule,s,v)
    return path,dict(input_id=row['id'],rule=rule,variant=v,branch=branch,
                     lost_nodes=raw[1]-first[1],lost_edges=raw[2]-first[2],
                     **classify(rule,path,v,counts))


def observation(row,v,t,pair):
    rule = row['rule']
    a,b = [p[t] if len(p)>t and size(rule,p[t])<LIMIT else None for p in pair]
    sham = initial(row,'a',v)
    for _ in range(t):
        if size(rule,sham)>=LIMIT:
            break
        sham = step(rule,sham,v)[0]
    assert a==sham or (a is None and size(rule,sham)>=LIMIT)
    ctrl = ['']*3
    if a is not None:
        first = read(rule,a,v)
        check = read(rule,sham,v)
        assert first==check
        if all(first):
            ctrl = distances(first+check)
            assert ctrl==[0,0,0]
    if a is None or b is None:
        return ['exploded_before_delay']+['']*4+[0]*3+ctrl+['']*6
    for on in (0,1):
        assert sign(rule,probe(a,on))==sign(rule,probe(b,on))=='11'
    traces = first+read(rule,b,v)
    cost = [0,0,4,4,2,2]
    ok = all(traces)
    return (['ok' if ok else 'exploded_during_read']+traces+
            (distances(traces) if ok else [0]*3)+ctrl+cost)


def run():
    sha = guard()
    rows = inputs()
    save('inputs.json',rows)
    runs,obs = [],[]
    with (P/'trajectory.csv').open('w',newline='') as f, (P/'cases.csv').open(
            'w',newline='') as g, (P/'readings.csv').open('w',newline='') as h:
        tr,ca,re = [csv.writer(file,lineterminator='\n') for file in (f,g,h)]
        tr.writerow('input_id rule variant branch t size nodes edges max_degree depth encoding_bits'.split()
                    +list(Counts._fields)+['changed','signature','snapshot'])
        keys = 'case_id input_id rule variant delay duration'.split()
        fields = keys+'status a0 a1 b0 b1 D0 D1 C sham_D0 sham_D1 sham_C removed_a removed_b added_edges added_nodes added_forks added_leaves'.split()
        ca.writerow(keys)
        re.writerow(fields)
        for row in rows:
            for v in VAR:
                pair = []
                for branch in 'ab':
                    path,info = natural(row,branch,v,tr)
                    runs.append(info)
                    pair.append(path)
                for t in DELAYS:
                    case = ['c%04d'%len(obs),row['id'],row['rule'],v,t,16]
                    ca.writerow(case)
                    output = case+observation(row,v,t,pair)
                    obs.append(dict(zip(fields,output)))
                    re.writerow(output)
            print(row['id'],len(obs),'cases',flush=True)
    groups = []
    for rule in RULES:
        for v in VAR:
            g = [x for x in runs if (x['rule'],x['variant'],x['branch'])==(rule,v,'a')]
            obj = dict(rule=rule,variant=v,classes=Counter(x['classification'] for x in g),
                       self_regulated_growth=sum(x['self_regulated_growth'] for x in g),
                       delays={})
            for t in DELAYS:
                q = [x for x in obs if (x['rule'],x['variant'],x['delay'])==(rule,v,t)]
                obj['delays'][t] = dict(hits={k:sum(x[k]>0 for x in q) for k in ('D0','D1','C')},
                                        C_sum=sum(x['C'] for x in q),status=Counter(x['status'] for x in q),
                                        sham_checked=sum(x['sham_C']==0 for x in q))
            groups.append(obj)
    save('summary.json',dict(design_sha256=sha,runs=runs,groups=groups))
    print(guard(),len(runs),'runs',len(obs),'cases')


if __name__=='__main__':
    run()
