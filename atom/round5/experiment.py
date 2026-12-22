"""Round 5. Immutable states; all dynamics are functions of local structure."""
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
RULES = ('G1', 'G2')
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
    for name in dirs + ['atom/round%d%s' % (i,s) for i in range(1,5)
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


def swap_ports(z,i,j):
    a,b = z[i],z[j]
    z[i],z[j],z[a],z[b] = b,a,j,i


def inputs():
    rows = []
    for n in (2,8,16):
        for seed in ([-1] if n==2 else range(16)):
            rng = random.Random(seed)
            points = list(range(n))
            if n>2:
                rng.shuffle(points)
            slots = [3*i+d for i in points for d in range(3)]
            left,right = slots[:3*n//2],slots[3*n//2:]
            if n>2:
                rng.shuffle(right)
            a = [-1]*(3*n)
            for i,j in zip(left,right):
                a[i],a[j] = j,i
            b = a.copy()
            u = 0 if n==2 else rng.randrange(n)
            swap_ports(b,3*u,3*u+1)
            rows.append(dict(id='g%02d'%len(rows),rule='G1',n=n,seed=seed,a=a,b=b,edit=u))
    for m in (2,6,12):
        for seed in ([-1] if m==2 else range(16)):
            if m==2:
                t,path,side = (BASE,TIP),'',0
            else:
                rng = random.Random(seed)
                t = TIP
                for _ in range(m):
                    leaves = [p for p,z in walk(t) if not z]
                    t = edit(t,leaves[rng.randrange(len(leaves))],lambda _:BASE)
                path,side = rng.choice([(p,i) for p,z in walk(t)
                                        for i,c in enumerate(z) if c])
            b = edit(t,path,lambda z:rotate(z,side))
            rows.append(dict(id='t%02d'%(len(rows)-33),rule='G2',m=m,seed=seed,
                             a=encode(t),b=encode(b),edit=[path,side]))
    return rows


# G1 uses dense arrays for computation; one-item tuples denote integer keys.
def pack(keys, z, removed=()):
    ids = sorted((i for i in range(len(keys)) if i not in removed),
                 key=lambda i: (len(keys[i]), keys[i]))
    index = {u:i for i,u in enumerate(ids)}
    return (tuple(keys[u] for u in ids),
            tuple(-1 if j<0 else 3*index[j//3]+j%3
                  for u in ids for j in z[3*u:3*u+3]))


def star(s, root):
    keys,z = s
    r = keys.index((root,))
    keep = {r} | {j//3 for j in z[3*r:3*r+3] if j>=0}
    return pack(keys, [j if r in (i//3,j//3) else -1 for i,j in enumerate(z)],
                set(range(len(keys)))-keep)


def initial(row, branch, v):
    if row['rule']=='G2':
        return BASE if v=='flatten' else parse(row[branch])
    g = tuple((i,) for i in range(row['n'])), tuple(row[branch])
    return star(g,0) if v=='flatten' else g


def link(z,i,j):
    z[i],z[j] = j,i


def regulate(keys,z):
    deg = [3-z[i:i+3].count(-1) for i in range(0,len(z),3)]
    drops, buds = {}, []
    for u,d in enumerate(deg):
        if d==2:
            a,b = [q for q in z[3*u:3*u+3] if q>=0]
            if a//3!=b//3 and deg[a//3]==deg[b//3]==3:
                drops[u] = (a,b)
        if d==3:
            j = z[3*u+2]
            if j%3!=2 and deg[j//3]==3:
                buds.append((3*u+2,j))
    for a,b in drops.values():
        link(z,a,b)
    names = list(keys)
    for i,j in buds:
        u, = keys[i//3]
        k = 0
        while (u,k) in keys:
            k += 1
        names.append((u,k))
        p = len(z)
        z.extend([-1]*3)
        link(z,i,p)
        link(z,p+1,j)
    return pack(names,z,drops), len(buds), len(drops)


def graph(s, root, blocked, grow):
    keys,old = s
    r = keys.index((root,))
    z = list(old)
    perm = list(range(len(z)))
    inner = outer = deep = births = deaths = 0
    for i in range(0,len(old),3):
        j = old[i]
        if j<0 or (blocked and i//3!=r):
            continue
        if not blocked and i<j and j%3==0:
            a,b = old[i+1],old[j+1]
            if min(a,b)>=0 and a%3!=1 and b%3!=1:
                points = {i//3,j//3,a//3,b//3}
                if len(points)==4:
                    swap_ports(z,i+1,j+1)
                    inner += 1
                    deep += r not in points
        k = old[j-j%3+(j+1)%3]
        q = (j if k<0 else k)%3
        perm[i:i+3] = [i+x for x in ((2,0,1),(1,0,2),(1,2,0))[q]]
        if i//3==r:
            outer += 1
        else:
            inner += 1
    out = [-1]*len(z)
    for i,j in enumerate(z):
        if j>=0:
            out[perm[i]] = perm[j]
    if grow and not blocked:
        g,births,deaths = regulate(keys,out)
    else:
        g = keys,tuple(out)
    return g,Counts(inner+births+deaths,outer,deep,births,deaths)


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
def terminals(t,parent_single=False):
    if not t:
        return t,0,0
    if t==BASE:
        return (TIP,BASE),1,0
    unary = single(t)
    if parent_single and unary and BASE in t:
        return BASE,0,1
    a,x,y = terminals(t[0],unary)
    b,u,v = terminals(t[1],unary)
    return (a,b),x+u,y+v


@lru_cache(maxsize=16384)
def step(rule,s,v,root=0,block=False):
    blocked = block or v=='freeze_inner'
    grow = v!='no_growth'
    if rule=='G1':
        state,c = graph(s,root,blocked,grow)
        if v=='flatten' and len(state[0])<LIMIT:
            state = star(state,root)
        return state,c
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
        t,x,y = terminals(t)
        x -= o
    if v=='flatten' and shape(t)[0]<LIMIT:
        t = BASE
    return t,Counts(inner+x+y,outer+o,0,x,y,o)


def sign(rule,s,root=0):
    if rule=='G2':
        return ''.join('1' if x else '0' for x in s)
    i = s[0].index((root,))*3
    return ''.join(('01','10','11')[j%3] if j>=0 else '00' for j in s[1][i:i+3])


@lru_cache(maxsize=32768)
def shape(t):
    if not t:
        return 0,0
    n,d = shape(t[0])
    m,h = shape(t[1])
    return 1+n+m,1+max(d,h)


def size(rule,s):
    return len(s[0]) if rule=='G1' else shape(s)[0]


@lru_cache(maxsize=8192)
def metrics(rule,s):
    n = size(rule,s)
    if rule=='G2':
        return n,2*n+1,2*n,2 if n==1 else 3,shape(s)[1],2*n+1
    keys,z = s
    assert len(set(keys))==n and len(z)==3*n
    assert all(j==-1 or (0<=j<len(z) and z[j]==i and i//3!=j//3)
               for i,j in enumerate(z))
    deg = max(3-z[i:i+3].count(-1) for i in range(0,len(z),3))
    return n,n,(len(z)-z.count(-1))//2,deg,'',len(z)*len(z).bit_length()


def probe(rule,s,on,n):
    if rule=='G2':
        return ((TIP,(TIP,s)) if on else ((TIP,s),TIP)),0
    keys,z = s
    assert keys[0]==(0,)
    i = len(z)
    z = list(z)+[-1]*9
    if z[0]>=0:
        z[z[0]] = -1
    for a,b in ((i,0),(i+1,i+4+on),(i+2,i+8-on)):
        link(z,a,b)
    return pack(keys+((n,),(n+1,),(n+2,)),z),n


def read(rule,s,v,n,block=False):
    pair = []
    for on in (0,1):
        z,r = probe(rule,s,on,n)
        trace = []
        for _ in range(16):
            if size(rule,z)>=LIMIT:
                break
            z = step(rule,z,v,r,block)[0]
            if size(rule,z)<LIMIT:
                trace.append(sign(rule,z,r))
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
            ok = all(x>=8 and y and (rule=='G2' or z) for x,y,z in halves)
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
                snap = encode(s) if rule=='G2' else json.dumps(s,separators=(',',':'))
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
    rule,n = row['rule'],row.get('n')
    a,b = [p[t] if len(p)>t and size(rule,p[t])<LIMIT else None for p in pair]
    sham = initial(row,'a',v)
    for _ in range(t):
        if size(rule,sham)>=LIMIT:
            break
        sham = step(rule,sham,v)[0]
    assert a==sham or (a is None and size(rule,sham)>=LIMIT)
    ctrl = ['']*3
    if a is not None:
        first = read(rule,a,v,n)
        check = read(rule,sham,v,n)
        assert first==check
        if all(first):
            ctrl = distances(first+check)
            assert ctrl==[0,0,0]
    if a is None or b is None:
        return ['exploded_before_delay']+['']*4+[0]*3+ctrl+['']*4
    for on in (0,1):
        assert sign(rule,*probe(rule,a,on,n))==sign(rule,*probe(rule,b,on,n))
    traces = first+read(rule,b,v,n)
    cost = [int(a[1][0]>=0),int(b[1][0]>=0),3,3] if rule=='G1' else [0,0,4,4]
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
        fields = keys+'status a0 a1 b0 b1 D0 D1 C sham_D0 sham_D1 sham_C removed_a removed_b added_edges added_nodes'.split()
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
