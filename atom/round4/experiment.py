"""Registered bounded-degree rewrites, round 4. Standard library only."""
import csv
import hashlib
import json
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path

P = Path(__file__).resolve().parent
VAR = ('main','freeze_inner','flatten')
DELAYS = (32,128,256)
SNAPS = (0,16,32,64,128,256,384,400,448,512)
TIP = ()
BASE = (TIP,TIP)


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
    for n in (2,32,48):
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
            rows.append(dict(id='g%02d'%len(rows),rule='L1',n=n,seed=seed,a=a,b=b,edit=u))
    for m in (2,16,24):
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
            rows.append(dict(id='t%02d'%(len(rows)-33),rule='L2',m=m,seed=seed,
                             a=encode(t),b=encode(b),edit=[path,side]))
    return rows


def star(s,root):
    return tuple(j if i//3==root or j//3==root else -1 for i,j in enumerate(s))


def initial(row,branch,v):
    if row['rule']=='L2':
        return BASE if v=='flatten' else parse(row[branch])
    z = tuple(row[branch])
    return star(z,0) if v=='flatten' else z


def graph(s,v,root):
    z = list(s)
    perm = list(range(len(s)))
    outer = inner = deep = 0
    for i in range(0,len(s),3):
        if v=='freeze_inner' and i//3!=root:
            continue
        j = s[i]
        if j<0:
            continue
        if v!='freeze_inner' and j%3==0 and i<j:
            a,b = s[i+1],s[j+1]
            if (min(a,b)>=0 and a%3!=1 and b%3!=1 and
                    len({i//3,j//3,a//3,b//3})==4):
                swap_ports(z,i+1,j+1)
                inner += 1
                deep += root not in (i//3,j//3,a//3,b//3)
        other = s[j-j%3+(j+1)%3]
        q = (j if other<0 else other)%3
        if q==2:
            continue
        if q==0:
            perm[i:i+3] = [i+2,i,i+1]
        else:
            perm[i:i+2] = [i+1,i]
        if i//3==root:
            outer += 1
        else:
            inner += 1
    out = [-1]*len(s)
    for a,b in enumerate(z):
        if b>=0:
            out[perm[a]] = perm[b]
    return (star(out,root) if v=='flatten' else tuple(out)),inner,outer,deep


def replace(a,b,side):
    if side==1:
        return (a,b[1]),b[0]
    return a[1],(a[0],TIP)


@lru_cache(maxsize=32768)
def fold(t,blocked):
    if not t:
        return t,0
    side = 1 if t[1] else (0 if t[0] else None)
    a,x = fold(t[0],side==0)
    b,y = fold(t[1],side==1)
    if blocked or side is None:
        return (a,b),x+y
    return replace(a,b,side),x+y+1


@lru_cache(maxsize=16384)
def step(rule,s,v,root=0):
    if rule=='L1':
        return graph(s,v,root)
    outer = int(s!=BASE)
    if v=='main':
        t,c = fold(s,False)
        return t,c-outer,outer,0
    z = replace(*s,1 if s[1] else 0) if outer else s
    return BASE if v=='flatten' else z,0,outer,0


def sign(rule,s,root=0):
    if rule=='L2':
        return ''.join('1' if x else '0' for x in s)
    return ''.join('00' if j<0 else ('01','10','11')[j%3]
                   for j in s[root*3:root*3+3])


@lru_cache(maxsize=32768)
def shape(t):
    if not t:
        return 1,0
    n,d = shape(t[0])
    m,h = shape(t[1])
    return 1+n+m,1+max(d,h)


@lru_cache(maxsize=8192)
def metrics(rule,s):
    if rule=='L2':
        n,h = shape(s)
        return n,n-1,2 if n==3 else 3,h,n
    assert len(s)%3==0
    assert all(j==-1 or (0<=j<len(s) and s[j]==i and i//3!=j//3)
               for i,j in enumerate(s))
    deg = max(3-s[i:i+3].count(-1) for i in range(0,len(s),3))
    return len(s)//3,(len(s)-s.count(-1))//2,deg,'',len(s)*len(s).bit_length()


def probe(rule,s,on):
    if rule=='L2':
        return ((TIP,(TIP,s)) if on else ((TIP,s),TIP)),0
    r = len(s)
    z = list(s)+[-1]*9
    if z[0]>=0:
        z[z[0]] = -1
    for a,b in ((r,0),(r+1,r+4+on),(r+2,r+8-on)):
        z[a],z[b] = b,a
    return tuple(z),r//3


def read(rule,s,v):
    pair = []
    for on in (0,1):
        z,r = probe(rule,s,on)
        trace = []
        for _ in range(16):
            z = step(rule,z,v,r)[0]
            trace.append(sign(rule,z,r))
        pair.append(''.join(trace))
    return pair


def distances(traces):
    a,b,c,d = (int(z,2) for z in traces)
    return [bin(q).count('1') for q in (a^c,b^d,a^b^c^d)]


def witness(rule,path,t0):
    for t in range(t0,t0+61):
        z = step(rule,path[t],'freeze_inner')[0]
        if z==path[t+1]:
            continue
        for k in range(t+1,t+5):
            if sign(rule,z)!=sign(rule,path[k]):
                return [t,k]
            z = step(rule,z,'main')[0]
    return None


def natural(row,branch,v,tr):
    rule = row['rule']
    s = initial(row,branch,v)
    initial_stats = metrics(rule,s)
    raw = metrics(rule,initial(row,branch,'main'))
    path,seen = [],{}
    repeat = None
    inner = outer = deep = changed = 0
    halves = [[0,0,0],[0,0,0]]
    totals = [0,0,0]
    for t in range(513):
        if repeat is None and s in seen:
            repeat = [seen[s],t,t-seen[s]]
        seen.setdefault(s,t)
        diff = int(t>0 and s!=path[-1])
        sig = sign(rule,s)
        if t>=385:
            h = halves[(t-385)//64]
            h[0] += inner>0
            h[1] += sig!=sign(rule,path[-1])
            h[2] += deep
            changed += diff
        for i,k in enumerate((inner,outer,deep)):
            totals[i] += k
        stats = metrics(rule,s)
        assert stats[0]==initial_stats[0] and stats[2]<=3
        snapshot = ''
        if t in SNAPS:
            snapshot = encode(s) if rule=='L2' else ' '.join(map(str,s))
        tr.writerow([row['id'],rule,v,branch,t,*stats,inner,outer,deep if rule=='L1' else '',
                     diff,sig,snapshot])
        path.append(s)
        if t<512:
            s,inner,outer,deep = step(rule,s,v)
    proofs = [None,None]
    if not changed or (repeat and repeat[2]==1):
        kind = 'frozen'
    elif repeat and repeat[2]<=16:
        kind = 'short_cycle'
    else:
        if v=='main':
            proofs = [witness(rule,path,t) for t in (384,448)]
        ok = all(a>=8 and b and (rule=='L2' or c) for a,b,c in halves)
        kind = 'living_folded' if ok and all(proofs) else 'unresolved'
    info = dict(input_id=row['id'],rule=rule,variant=v,branch=branch,
                lost_nodes=raw[0]-initial_stats[0],lost_edges=raw[1]-initial_stats[1],
                nodes=initial_stats[0],growth=0,classification=kind,repeat=repeat,
                late_changes=changed,halves=halves,witness=proofs,totals=totals)
    return {t:path[t] for t in DELAYS},info


def run():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    sha = hashlib.sha256((P/'DESIGN.md').read_bytes()).hexdigest()
    assert sha==(P/'design.sha256').read_text().split()[0]
    assert (P/'protected-before.json').is_file()
    rows = inputs()
    (P/'inputs.json').write_text(json.dumps(rows,indent=2)+'\n')
    runs,obs = [],[]
    with (P/'trajectory.csv').open('w',newline='') as f,(P/'cases.csv').open(
            'w',newline='') as g,(P/'readings.csv').open('w',newline='') as h:
        tr,ca,re = [csv.writer(file,lineterminator='\n') for file in (f,g,h)]
        tr.writerow('input_id rule variant branch t nodes edges max_degree depth encoding_bits inner outer deep changed signature snapshot'.split())
        keys = 'case_id input_id rule variant delay duration'.split()
        fields = keys+'a0 a1 b0 b1 D0 D1 C sham_D0 sham_D1 sham_C removed_a removed_b added_edges added_nodes'.split()
        ca.writerow(keys)
        re.writerow(fields)
        for row in rows:
            rule = row['rule']
            for v in VAR:
                pair = []
                for branch in 'ab':
                    states,info = natural(row,branch,v,tr)
                    pair.append(states)
                    runs.append(info)
                sham = initial(row,'a',v)
                for t in range(1,257):
                    sham = step(rule,sham,v)[0]
                    if t not in DELAYS:
                        continue
                    a,b = [z[t] for z in pair]
                    assert a==sham
                    for on in (0,1):
                        assert sign(rule,*probe(rule,a,on))==sign(rule,*probe(rule,b,on))
                    traces = read(rule,a,v)+read(rule,b,v)
                    ctrl = distances(traces[:2]+read(rule,sham,v))
                    assert ctrl==[0,0,0]
                    case = ['c%04d'%len(obs),row['id'],rule,v,t,16]
                    ca.writerow(case)
                    cost = [int(a[0]>=0),int(b[0]>=0),3,3] if rule=='L1' else [0,0,4,4]
                    output = case+traces+distances(traces)+ctrl+cost
                    obs.append(dict(zip(fields,output)))
                    re.writerow(output)
            print(row['id'],len(obs),'cumulative cases',flush=True)
    groups = []
    for rule in ('L1','L2'):
        for v in VAR:
            g = [x for x in runs if (x['rule'],x['variant'],x['branch'])==(rule,v,'a')]
            obj = dict(rule=rule,variant=v,classes=Counter(x['classification'] for x in g),
                       periods=Counter(str(x['repeat'][2]) if x['repeat'] else 'unseen' for x in g),
                       delays={})
            for t in DELAYS:
                q = [x for x in obs if (x['rule'],x['variant'],x['delay'])==(rule,v,t)]
                obj['delays'][t] = dict(hits=[sum(x[k]>0 for x in q) for k in ('D0','D1','C')],
                                        C_sum=sum(x['C'] for x in q))
            groups.append(obj)
    (P/'summary.json').write_text(json.dumps(dict(design_sha256=sha,runs=runs,groups=groups),
                                              indent=2)+'\n')
    print(sha,len(runs),'runs',len(obs),'sham checks passed')


if __name__=='__main__':
    run()
