"""Round 3 registered dynamics. No access to earlier rounds."""
import csv
import hashlib
import json
import math
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
VARIANTS = ('main','freeze_inner','flatten')
DELAYS = (32,128,256)
SNAPS = (0,16,32,64,128,256,384,512)
FLAT = ((),())


def weight(n):
    return bin(n).count('1')


def string(t):
    return '(' + string(t[0]) + string(t[1]) + ')' if t else '.'


def parse(word):
    letters = iter(word)
    def node():
        if next(letters) == '.':
            return ()
        a,b = node(),node()
        assert next(letters) == ')'
        return (a,b)
    z = node()
    assert next(letters,None) is None
    return z


def rotate(t,side):
    a,b = t
    return (a[0],(a[1],b)) if side == 0 else ((a,b[0]),b[1])


def walk(t,path=''):
    yield path,t
    if t:
        for i in (0,1):
            yield from walk(t[i],path+str(i))


def change(t,path,f):
    if not path:
        return f(t)
    a,b = t
    return (change(a,path[1:],f),b) if path[0]=='0' else (a,change(b,path[1:],f))


def inputs():
    rows = []
    for n in (3,8,12):
        for seed in ([-1] if n==3 else range(16)):
            if n == 3:
                a,i,j,k = [(0,1),(1,2)],1,2,0
            else:
                rng = random.Random(seed)
                a = sorted((i,j) for i in range(n) for j in rng.sample(
                    [v for v in range(n) if v != i],2))
                i,j = rng.choice(a)
                k = rng.choice([v for v in range(n) if v != i and (i,v) not in a])
            b = sorted((set(a)-{(i,j)}) | {(i,k)})
            rows.append(dict(id='g%02d'%len(rows),rule='M1',seed=seed,n=n,
                             a=a,b=b,edit=[i,j,k]))
    for m in (2,8,16):
        for seed in ([-1] if m==2 else range(16)):
            if m==2:
                t,path,d = (FLAT,()),'',0
            else:
                rng = random.Random(seed)
                t = ()
                for _ in range(m):
                    leaves = [p for p,z in walk(t) if not z]
                    t = change(t,leaves[rng.randrange(len(leaves))],lambda z:FLAT)
                path,d = rng.choice([(p,i) for p,z in walk(t)
                                     for i,child in enumerate(z) if child])
            b = change(t,path,lambda z:rotate(z,d))
            rows.append(dict(id='t%02d'%sum(r['rule']=='M2' for r in rows),rule='M2',
                             seed=seed,m=m,a=string(t),b=string(b),edit=[path,d]))
    return rows


def initial(row,branch,v):
    if row['rule']=='M2':
        return FLAT if v=='flatten' else parse(row[branch])
    matrix = [0]*row['n']
    for i,j in row[branch]:
        if v!='flatten' or not i*j:
            matrix[i] |= 1<<j
    return tuple(matrix)


def graph(s,v):
    # Row masks. Accumulate both the transpose and the path products by XOR.
    out = [0]*len(s)
    for i,row in enumerate(s):
        while row:
            j = (row & -row).bit_length()-1
            row &= row-1
            out[j] ^= 1<<i
            out[i] ^= s[j]
    inner = outer = 0
    for i,old in enumerate(s):
        out[i] &= ~(1<<i)
        if i and v!='main':
            out[i] = (out[i]&1) | (old & ~1 if v=='freeze_inner' else 0)
        delta = old ^ out[i]
        outer += (delta&1) if i else weight(delta)
        inner += weight(delta & ~1) if i else 0
    return tuple(out),inner,outer


def choose(t):
    a,b = t
    if not a:
        return 1 if b else None
    return 0 if not b or (a[1] and b[0]) else 1


@lru_cache(maxsize=8192)
def parallel(t,suppressed=False):
    if not t:
        return (),0
    d = choose(t)
    a,n = parallel(t[0],d==0)
    b,m = parallel(t[1],d==1)
    if d is None or suppressed:
        return (a,b),n+m
    return rotate((a,b),d),n+m+1


@lru_cache(maxsize=16384)
def step(rule,s,v):
    if rule=='M1':
        return graph(s,v)
    d = choose(s)
    outer = int(d is not None)
    if v=='main':
        z,n = parallel(s)
        return z,n-outer,outer
    z = rotate(s,d) if outer else s
    return FLAT if v=='flatten' else z,0,outer


def sign(rule,s):
    if rule=='M2':
        return ''.join(str(int(bool(x))) for x in s)
    return str(weight(s[0])%2)+str(sum(x&1 for x in s)%2)


@lru_cache(maxsize=8192)
def shape(t):
    if not t:
        return 1,0
    a,x = shape(t[0])
    b,y = shape(t[1])
    return a+b+1,1+max(x,y)


def metrics(rule,s):
    if rule=='M1':
        n = len(s)
        assert all(0<=x<1<<n and not (x>>i&1) for i,x in enumerate(s))
        return n,sum(map(weight,s)),'',n*(n-1),''
    n,h = shape(s)
    m = n//2
    return n,n-1,h,n,format(math.log2(math.comb(2*m,m)//(m+1)),'.6f')


def dump(rule,s):
    if rule=='M2':
        return string(s)
    return '/'.join(format(x,'0%db'%len(s))[::-1] for x in s)


def probe(rule,s,on):
    if rule=='M2':
        return ((),((),s)) if on else (((),s),())
    z = [x&~1 for x in s]
    z[0] = 0 if on else 2
    z[1] |= on
    return tuple(z)


def read(rule,s,v):
    traces = []
    for on in (0,1):
        z = probe(rule,s,on)
        result = []
        for _ in range(16):
            z = step(rule,z,v)[0]
            result.append(sign(rule,z))
        traces.append(''.join(result))
    return traces


def measure(traces):
    a,b,c,d = (int(t,2) for t in traces)
    return [weight(x) for x in (a^c,b^d,a^b^c^d)]


def block_witness(rule,states,start):
    for t in range(start,start+61):
        z = step(rule,states[t],'freeze_inner')[0]
        if z == states[t+1]:
            continue
        for u in range(t+1,t+5):
            if sign(rule,z)!=sign(rule,states[u]):
                return [t,u]
            z = step(rule,z,'main')[0]
    return None


def natural(row,branch,v,writer):
    rule = row['rule']
    s = initial(row,branch,v)
    raw = initial(row,branch,'main')
    lost = metrics(rule,raw)[1]-metrics(rule,s)[1]
    states,seen = [],{}
    repeat = None
    inner = outer = all_i = all_o = changed = 0
    inner_steps,signals = [0,0],[0,0]
    n0 = metrics(rule,s)[0]
    for t in range(513):
        if repeat is None and s in seen:
            repeat = [seen[s],t,t-seen[s]]
        seen.setdefault(s,t)
        diff = int(t>0 and s!=states[-1])
        sig = sign(rule,s)
        if t>=385:
            j = (t-385)//64
            inner_steps[j] += inner>0
            signals[j] += sig!=sign(rule,states[-1])
            changed += diff
        all_i += inner
        all_o += outer
        states.append(s)
        stats = metrics(rule,s)
        assert stats[0]==n0
        writer.writerow([row['id'],rule,v,branch,t,*stats,inner,outer,diff,sig,
                         dump(rule,s) if t in SNAPS else ''])
        if t<512:
            s,inner,outer = step(rule,s,v)
    witness = [None,None]
    if not changed:
        kind = 'frozen'
    elif repeat and repeat[2]<=16:
        kind = 'short_cycle'
    else:
        if v=='main':
            witness = [block_witness(rule,states,t) for t in (384,448)]
        kind = ('living_folded' if min(inner_steps)>=8 and min(signals)>0 and all(witness)
                else 'unresolved')
    info = dict(input_id=row['id'],rule=rule,variant=v,branch=branch,
                projected_edges_removed=lost,nodes=n0,growth=0,repeat=repeat,
                classification=kind,late_changes=changed,inner_steps=inner_steps,
                signature_steps=signals,witness=witness,inner_total=all_i,outer_total=all_o)
    return {t:states[t] for t in DELAYS},info


def aggregate(runs,readings):
    groups = []
    for rule in ('M1','M2'):
        for v in VARIANTS:
            group = [r for r in runs if (r['rule'],r['variant'],r['branch'])==(rule,v,'a')]
            live = {r['input_id'] for r in group if r['classification']=='living_folded'}
            obj = dict(rule=rule,variant=v,classes=Counter(r['classification'] for r in group),
                       periods=Counter(str(r['repeat'][2]) if r['repeat'] else 'unseen'
                                       for r in group),delays={})
            for t in DELAYS:
                def get(w):
                    return [r for r in readings if (r['rule'],r['variant'],r['delay'])==(rule,w,t)]
                rows = get(v)
                hit = {r['input_id'] for r in rows if r['C']}
                main = {r['input_id'] for r in get('main') if r['C']}
                obj['delays'][t] = dict(hits=[sum(r[k]>0 for r in rows) for k in ('D0','D1','C')],
                    C_sum=sum(r['C'] for r in rows),live_hit=len(hit&live),
                    main_only=len(main-hit),control_only=len(hit-main))
            groups.append(obj)
    return groups


def run():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    sha = hashlib.sha256((HERE/'DESIGN.md').read_bytes()).hexdigest()
    assert sha==(HERE/'design.sha256').read_text().split()[0]
    assert (HERE/'protected-before.json').exists()
    source = inputs()
    (HERE/'inputs.json').write_text(json.dumps(source,indent=2)+'\n')
    runs,readings = [],[]
    with (HERE/'trajectory.csv').open('w',newline='') as f, (HERE/'cases.csv').open(
            'w',newline='') as g, (HERE/'readings.csv').open('w',newline='') as h:
        tr,ca,obs = [csv.writer(file,lineterminator='\n') for file in (f,g,h)]
        tr.writerow('input_id rule variant branch t nodes edges depth encoding_bits tree_log2 inner outer changed signature snapshot'.split())
        keys = 'case_id input_id rule variant delay duration'.split()
        fields = keys+'a0 a1 b0 b1 D0 D1 C sham_D0 sham_D1 sham_C removed_a removed_b added_edges added_nodes'.split()
        ca.writerow(keys)
        obs.writerow(fields)
        for row in source:
            rule = row['rule']
            for v in VARIANTS:
                pair = []
                for branch in 'ab':
                    saved,info = natural(row,branch,v,tr)
                    pair.append(saved)
                    runs.append(info)
                sham = initial(row,'a',v)
                for t in range(1,257):
                    sham = step(rule,sham,v)[0]
                    if t not in DELAYS:
                        continue
                    a,b = [s[t] for s in pair]
                    assert a==sham
                    for on in (0,1):
                        assert sign(rule,probe(rule,a,on))==sign(rule,probe(rule,b,on))
                    traces = read(rule,a,v)+read(rule,b,v)
                    control = measure(traces[:2]+read(rule,sham,v))
                    assert control==[0,0,0]
                    case = ['c%04d'%len(readings),row['id'],rule,v,t,16]
                    ca.writerow(case)
                    cost = ([weight(s[0])+sum(x&1 for x in s) for s in (a,b)]+[1,0]
                            if rule=='M1' else [0,0,4,4])
                    output = case+traces+measure(traces)+control+cost
                    obs.writerow(output)
                    readings.append(dict(zip(fields,output)))
            print(row['id'],rule,'complete',len(readings),'cumulative cases',flush=True)
    groups = aggregate(runs,readings)
    result = dict(design_sha256=sha,runs=runs,groups=groups)
    (HERE/'summary.json').write_text(json.dumps(result,indent=2)+'\n')
    print(sha,len(runs),'trajectories',len(readings),'shams passed')


if __name__=='__main__':
    run()
