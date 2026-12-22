"""Round 10. Immutable states; all dynamics are functions of local structure."""
import csv
import hashlib
import json
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path
import base64, zlib, math
from itertools import combinations
from fractions import Fraction as F

P = Path(__file__).resolve().parent
RULES = ('G2b','G4a','G4b','G4c')
LIMIT = 128
TIP = ()
BASE = (TIP, TIP)


def save(name, data):
    (P/name).write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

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


def replace(a,b,side,protected):
    if side==1:
        x,y = b
        if protected and not y and bool(a)!=bool(x):
            return ((a,x),y) if not a else (b,a)
        return (a,y),x
    x,y = a
    return (TIP,a) if protected and not x and y else (y,(x,TIP))


@lru_cache(maxsize=32768)
def fold(t,protected,selected=False):
    if not t or t==BASE:
        return t,0
    side = int(bool(t[1]))
    a,x = fold(t[0],protected,side==0)
    b,y = fold(t[1],protected,side==1)
    if selected:
        return (a,b),x+y
    return replace(a,b,side,protected),x+y+1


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

DELAYS = (256,512,1024)
CHECKS = (384,512,1024,2048)
H = tuple(format(i,'03b') for i in range(8))


def snapshot():
    root = P.parents[1]
    files = list(root.glob('*.md'))+[root/'atom/README.md']
    for folder in [root/'h1']+[P.parent/('round%d%s'%(i,s))
                             for i in range(1,10) for s in ('','_agy_blind')]:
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


def first_repeat(path):
    seen = {}
    for i,z in enumerate(path):
        if z in seen:
            return [seen[z],i,i-seen[z]]
        seen[z] = i


def distance(a,b):
    common = 0
    for i,j in zip(a,b):
        if i!=j:
            break
        common += 1
    return len(a)+len(b)-2*common


def injury(rule,s,edges):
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


SEEDS = ('(..)','(.(..))','((..).)','((..)(..))','(((..).).)','(.((..).))')
VAR = ('main','freeze_inner','no_growth')
EVENTS = []


def generate():
    result = [dict(id='s%02d'%i,base=s,m=s.count('('),seed=None,sites=[],histories={})
              for i,s in enumerate(SEEDS)]
    for i in range(3,33):
        m,seed = (6 if i<18 else 12),(i-3)%15
        rng = random.Random(seed)
        a = TIP
        for _ in range(m):
            leaves = [p for p,x in walk(a) if not x]
            a = edit(a,leaves[rng.randrange(len(leaves))],lambda _:BASE)
        edges = sites(a) if m==12 else []
        hist = {h:rotated(a,edges,h) for h in H} if edges else {}
        assert m==6 or len(hist)==8
        result.append(dict(id='r%02d'%i,base=encode(a),m=m,seed=seed,sites=edges,histories=hist))
    return result


def cases(rows):
    for rule in RULES:
        for r in rows:
            yield rule,'A',r['id'],'main','base',0,2048
            if r['m']!=12:
                continue
            for h in H:
                for t in DELAYS:
                    yield rule,'B',r['id'],'main',h,t,32
                yield rule,'C',r['id'],'main',h,512,32
            for v in VAR:
                for h in H[:2]:
                    yield rule,'D',r['id'],v,h,512,16


@lru_cache(32768)
def nk(t):
    if not t:
        return 0,0
    a,b = nk(t[0])
    c,d = nk(t[1])
    return 1+a+c,b+d+int(t==BASE)


FIELDS = ('expand','absorb','bud','death','new_parent_K','fold_delta_K')
LEDGER = {}
ZERO = (0,0,0,0,0)


@lru_cache(32768)
def grow(t,rule,chain='',parent_double=False):
    # Count edits in the old subtrees. Resolve siblings against t, never the result.
    if not t:
        return TIP,ZERO
    if t==BASE:
        return (TIP,BASE),(1,0,0,0,0)
    double = bool(t[0] and t[1])
    directions = '' if double else chain+str(int(bool(t[1])))
    if BASE in t and len(directions)==3:
        if rule in ('G4a','G4b') and directions=='011':
            return (BASE,BASE),(0,0,1,0,0)
        return BASE,(0,1,0,0,0)
    def child(i):
        if double and t[i]==BASE and rule!='G2b':
            die = parent_double if rule=='G4a' else i==1 and t[0]!=BASE
            if die:
                return TIP,(0,0,0,1,0)
            if rule=='G4c' or i or t[1]!=BASE:
                return BASE,ZERO
        return grow(t[i],rule,directions[-2:],double)
    left,x = child(0)
    right,y = child(1)
    total = tuple(a+b for a,b in zip(x,y))
    if (left,right)==BASE:
        assert t==(BASE,BASE) and rule=='G4a' and parent_double
        total = (0,0,0,2,1)
    return (left,right),total


@lru_cache(16384)
def step(t,rule,v,skip=False):
    blocked = skip or v=='freeze_inner'
    protected = rule!='G4c'
    if blocked:
        mid = t if t==BASE else replace(*t,int(bool(t[1])),protected)
        inner = 0
    else:
        mid,total = fold(t,protected)
        inner = total-int(t!=BASE)
    assert nk(mid)[0]==nk(t)[0]
    assert not protected or nk(mid)[1]==nk(t)[1]
    out,counts = mid,ZERO
    if v!='no_growth' and (not blocked or mid==BASE):
        out,counts = grow(mid,rule)
        inner += sum(counts[:4])-int(mid==BASE)
    e,a,b,d,new = counts
    n,k = nk(out)
    assert n>=1 and k>=1 and nk(mid)[1]>=1
    assert n==nk(mid)[0]+e-a+b-d
    assert k==nk(mid)[1]+b-d+new
    assert not blocked or d==0
    return out,inner,counts+(nk(mid)[1]-nk(t)[1],)


def hand_check():
    k = BASE
    u,v,d = (TIP,k),(k,TIP),(k,k)
    w,x,y,z = (u,TIP),(TIP,u),(v,TIP),(TIP,v)
    f,g,h,i = (w,TIP),(x,TIP),(TIP,x),(TIP,w)
    protected = [(k,u),(v,w),(x,h),(g,((TIP,d),TIP)),
                 ((TIP,(TIP,d)),(TIP,(TIP,(u,k))))]
    tests = [('G4a',k,protected),('G4b',k,protected),
             ('G4c',k,[(k,u),(v,w),(d,d),(y,f),(i,z)])]
    assert grow((d,k),'G4a')==(d,(0,0,0,2,1))
    assert grow((d,k),'G4b')==(((u,k),TIP),(1,0,0,1,0))
    assert grow((d,k),'G4c')==((d,TIP),(0,0,0,1,0))
    for rule,t,steps in tests:
        for j,(m,n) in enumerate(steps,1):
            mid = fold(t,rule!='G4c')[0]
            state = step(t,rule,'main')[0]
            assert (mid,state)==(m,n),(rule,j,encode(t),encode(mid),encode(state),encode(m),encode(n))
            t = state


def over(t):
    return nk(t)[0]>=LIMIT


def signature(t):
    return ''.join('1' if c else '0' for c in t)


def event(ctx,route,time,t):
    rule,q,i,v,h = ctx
    n,k = nk(t)
    EVENTS.append(dict(rule=rule,queue=q,input_id=i,variant=v,history=h,route=route,
                       time=time,N=n,K=k,reason='runaway_explosion'))


def evolve(t,ctx,n,route='natural',offset=0):
    path,counts = [t],[0]
    totals = [0]*len(FIELDS)
    for _ in range(n):
        if over(t):
            break
        t,c,edits = step(t,ctx[0],ctx[3])
        if route=='natural' and ctx[1] in ('A','B'):
            for j,x in enumerate(edits):
                totals[j] += x
        path.append(t)
        counts.append(c)
    if over(t):
        event(ctx,route,offset+len(path)-1,t)
    if route=='natural' and ctx[1] in ('A','B'):
        r,q,i,_,h = ctx
        LEDGER[r][q][i+'/'+h] = dict(zip(FIELDS,totals))
    return path,counts


def witness(ctx,path,u):
    for t in range(u,u+61):
        a = path[t]
        for j in range(t+1,t+5):
            a = step(a,ctx[0],ctx[3],j==t+1)[0]
            if over(a):
                event(ctx,'skip@%d'%t,j,a)
                break
            if a==path[j]:
                break
            if signature(a)!=signature(path[j]):
                return [t,j]


def checkpoint(ctx,path,counts,h):
    rep = first_repeat(path[:h+1])
    halves = []
    if len(path)<=h or over(path[h]):
        status = 'runaway_explosion'
    elif rep and rep[2]==1:
        status = 'frozen'
    elif rep and rep[2]<=16:
        status = 'short_cycle'
    else:
        for u in [h-128,h-64]:
            r = range(u+1,u+65)
            halves.append(dict(inner=sum(counts[j]>0 for j in r),
                               surface=sum(signature(path[j-1])!=signature(path[j]) for j in r),
                               witness=witness(ctx,path,u)))
        live = all(x['inner']>=8 and x['surface'] and x['witness'] for x in halves)
        status = 'living_folded' if live else 'unresolved'
    return dict(classification=status,repeat=rep,halves=halves)


def pack(series):
    return base64.b64encode(zlib.compress(bytes(series),9)).decode()


def trace(ctx,path,counts,checks):
    n,k = zip(*(nk(z) for z in path))
    rep = first_repeat(path)
    meta = dict(stop=len(path)-1,exploded=over(path[-1]),repeat=rep,
                N_init=n[0],N_min=min(n),N_max=max(n),N_end=n[-1],
                K_init=k[0],K_min=min(k),K_max=max(k),K_end=k[-1],
                K_threshold=max(k)>=3 and k[-1]>=2,
                checkpoints={str(t):checkpoint(ctx,path,counts,t) for t in checks})
    # Hash every distinct prefix state, plus first repeat if present.
    unique = path[:rep[1]+1] if rep else path
    meta['prefix_sha256'] = hashlib.sha256(''.join(encode(t)+'\n' for t in unique).encode()).hexdigest()
    if checks:
        meta.update(N_series=pack(n),K_series=pack(k))
    return meta


def damage(ctx,path,span,edges=()):
    if len(path)<=384 or over(path[384]):
        return dict(status='exploded_before_damage'),[]
    hit = injury(ctx[0],path[384],edges)
    if not hit:
        return dict(status='no_target'),[]
    z,target,excluded = hit
    hurt,_ = evolve(z,ctx,span,'damage',384)
    boom = len(hurt)-1 if over(hurt[-1]) else None
    orig = len(path)-385 if len(path)<=385+span and over(path[-1]) else None
    stop = min((i for i in (orig,boom) if i is not None),default=None)
    curve = []
    for a,b in zip(path[384:],hurt):
        x,y = intervals(a)[0],intervals(b)[0]
        same = {k for k in x.keys()&y.keys() if x[k]==y[k]}
        den = max(len(x),len(y))
        outside = max(len(x.keys()-excluded),len(y.keys()-excluded))-len(same-excluded)
        curve.append(dict(diff=den-len(same),den=den,outside_affected=outside,
                          surface=int(signature(a)!=signature(b))))
    rep = first_repeat(hurt)
    assert curve[0]['diff']==2 and not curve[0]['outside_affected']
    info = dict(status='ok' if stop is None else 'runaway_explosion',target=target,
                endpoints=sorted(excluded),repeat=rep,collapse=bool(rep and rep[2]<=16),
                explosion_delta=boom,natural_explosion_delta=orig,
                first_equal=next((i for i,x in enumerate(curve) if not x['diff']),None),
                peak_16=max(x['diff']/x['den'] for x in curve[:17]),
                surface_steps=sum(x['surface'] for x in curve),
                curve=[[x['diff'],x['den'],x['outside_affected'],x['surface']] for x in curve])
    for d in (16,64,128,256):
        if d>span:
            break
        x = curve[d] if len(curve)>d else None
        info['spread_'+str(d)] = x['diff']/x['den'] if x else None
        info['outside_affected_'+str(d)] = x['outside_affected'] if x else None
        if d>=64:
            info['class_'+str(d)] = damage_class(curve,d,stop,rep)
    return info,hurt


def reading(ctx,path,t,offset=0,probes_only=False,missing='exploded_before_delay'):
    at = t-offset
    out = dict(state='',N='',P0='',P1='',status=missing)
    if len(path)<=at or over(path[at]):
        return out
    z = path[at]
    out.update(state=encode(z),status='ok')
    if not probes_only:
        if len(path)>at+32 and not over(path[at+32]):
            out['N'] = ''.join(signature(a) for a in path[at+1:at+33])
        else:
            out['status'] = 'exploded_during_read'
    for name,shell in [('P0',(BASE,z)),('P1',(z,BASE))]:
        assert signature(shell)=='11'
        p,_ = evolve(shell,ctx,16,name+'@'+str(t),t)
        if over(p[-1]):
            out['status'] = 'exploded_during_read'
        else:
            out[name] = ''.join(signature(a) for a in p[1:])
    return out

MODES = ('N','P0','P1','J')
PAIRS = list(combinations(range(8),2))
def dist(a,b):
    return sum(x!=y for x,y in zip(a,b))


def modes(rows,mode):
    return [(r['P0']+r['P1'] if r['P0'] and r['P1'] else '') if mode=='J'
            else r[mode] for r in rows]


def measure(rows):
    result = dict(failures={h:r['status'] for h,r in zip(H,rows) if r['status']!='ok'})
    states = [r['state'] for r in rows]
    result['state_distinct'] = len(set(states)) if all(states) else None
    for name in MODES:
        bits = modes(rows,name)
        result[name] = None
        if all(bits):
            weights = [dist(bits[i],bits[j]) for i,j in PAIRS]
            d = len(set(bits))
            result[name] = dict(distinct_8=d,bits=math.log2(d),hamming_sum=sum(weights),
                                hamming_mean=sum(weights)/28,nonzero_pairs=sum(x>0 for x in weights))
    result['interaction'] = None
    if result['J']:
        masks = [int(r['P0'],2)^int(r['P1'],2) for r in rows]
        c = [bin(masks[i]^masks[j]).count('1') for i,j in PAIRS]
        result['interaction'] = dict(positive=sum(x>0 for x in c),total=sum(c),mean=sum(c)/28,weights=c)
    return result


def identity(before,after):
    matches = []
    for i,s in enumerate(after):
        valid = bool(s) and all(before)
        ds = [dist(s,z) for z in before] if valid else []
        nearest = [H[j] for j,x in enumerate(ds) if x==min(ds)]
        credit = F(int(H[i] in nearest),len(nearest)) if nearest else F(0)
        matches.append(dict(history=H[i],nearest=nearest,minimum=min(ds) if ds else None,
                            unique=credit==1,credit=str(credit),own=dist(s,before[i]) if s and before[i] else None,
                            clean_unique=bool(all(before) and before.count(before[i])==1)))
    return dict(matches=matches,strict=sum(x['unique'] for x in matches),
                same=sum(x['own']==0 for x in matches),clean_unique=sum(x['clean_unique'] for x in matches),
                fractional=float(sum(F(x['credit']) for x in matches)))


def group(clean,hurt,damages):
    g = dict(clean={str(t):measure(rows) for t,rows in clean.items()},injured=measure(hurt),
             identity={},flags=[],damage=damages)
    healed = sum(x.get('class_128')=='self_healed_128' for x in damages.values())
    for m in MODES:
        a,b = modes(clean[512],m),modes(hurt,m)
        g['identity'][m] = identity(a,b)
        if all(b) and len(set(b))==1:
            g['flags'].append(dict(mode=m,healed=healed,amnesia=healed==8,
                                   new_collapse=bool(all(a) and len(set(a))>1)))
    return g


def read_summary(groups,window):
    data = [(x['injured'] if window=='injured' else x['clean'][window])
            for x in groups ]
    result = dict(state_distinct=sum(x['state_distinct'] or 0 for x in data)/15)
    for m in MODES:
        good = [x[m] for x in data if x[m]]
        values = [x['distinct_8'] for x in good]
        out = dict(valid=len(good),distinct_total=sum(values),mean_distinct=sum(values)/15,
                   mean_log2=sum(x['bits'] for x in good)/15,
                   nonzero_pairs=sum(x['nonzero_pairs'] for x in good)/15,
                   mean_hamming=sum(x['hamming_sum'] for x in good)/420,
                   all_eight=values.count(8),complete_mean=sum(values)/len(values) if values else None)
        result[m] = out
    c = [x['interaction'] for x in data if x['interaction']]
    result.update(C_positive_total=sum(x['positive'] for x in c),
                  C_positive=sum(x['positive'] for x in c)/15,C_mean=sum(x['total'] for x in c)/420,
                  gaps_vs_N={k:(result[k]['distinct_total']-result['N']['distinct_total'])/15
                             for k in ('P0','P1','J')})
    return result



def ablation(info,damage_info,obs):
    bits = [x[k] for x in obs for k in ('P0','P1')]
    c = None
    if all(bits):
        a,b,x,y = map(lambda z:int(z,2),bits)
        c = bin(a^b^x^y).count('1')
    live = info['checkpoints']['512']['classification']=='living_folded'
    status = damage_info.get('class_64',damage_info['status'])
    return dict(C=c,C_hit=bool(c),living=live,live_local=live and status=='true_localized_64',
                damage_class=status,spread_64=damage_info.get('spread_64'))


def classify_damage(items,k):
    return Counter(z.get('class_'+str(k),z['status']) for z in items)


def simulate(rule,rows,write):
    a,b,d = {},{},{}
    damages,groups,compare = {},{},{}
    for row in rows:
        i = row['id']
        ctx = rule,'A',i,'main','base'
        path,counts = evolve(parse(row['base']),ctx,2048)
        info = a[i] = trace(ctx,path,counts,CHECKS)
        if row['m']==12 or (i[0]=='s' and info['checkpoints']['384']['classification']=='living_folded'):
            damages[i] = damage(ctx,path,256)[0]
        if row['m']!=12:
            continue
        clean = {t:[] for t in DELAYS}
        hurt,inj = [],{}
        b[i] = {}
        for h in H:
            ctx = rule,'B',i,'main',h
            path,counts = evolve(parse(row['histories'][h]),ctx,1056)
            b[i][h] = trace(ctx,path,counts,())
            for t in DELAYS:
                x = reading(ctx,path,t)
                clean[t].append(x)
                write(ctx,t,x)
            ctx = rule,'C',i,'main',h
            z,w = damage(ctx,path,128,row['sites'])
            inj[h] = z
            if w and not over(w[-1]):
                w.extend(evolve(w[-1],ctx,32,'natural_read',512)[0][1:])
            x = reading(ctx,w,512,384,missing='no_target' if not w and z['status']=='no_target'
                        else 'exploded_before_delay')
            hurt.append(x)
            write(ctx,512,x)
        groups[i] = group(clean,hurt,inj)
        compare[i] = {'main':ablation(info,damages[i],clean[512][:2])}
        d[i] = {}
        for v in VAR:
            pair = []
            if v!='main':
                d[i][v] = {}
            for j,h in enumerate(H[:2]):
                ctx = rule,'D',i,v,h
                if v=='main':
                    x = dict(clean[512][j],N='')
                    if x['state'] and x['P0'] and x['P1']:
                        x['status'] = 'ok'
                else:
                    path,counts = evolve(parse(row['histories'][h]),ctx,512)
                    meta = trace(ctx,path,counts,(512,))
                    if j==0:
                        meta['damage'] = damage(ctx,path,64)[0]
                    d[i][v][h] = meta
                    x = reading(ctx,path,512,probes_only=True)
                pair.append(x)
                write(ctx,512,x)
            if v!='main':
                meta = d[i][v]['000']
                compare[i][v] = ablation(meta,meta['damage'],pair)
    return dict(A=a,B=b,D=d),dict(A_damage=damages,groups=groups,D_pairs=compare)


def summarize(tr,diag,baseline):
    a,b = tr['A'],tr['B']
    passed_seed,partial_seed = [],[]
    for i,x in a.items():
        if i.startswith('s') and x['K_init']==1 and x['K_threshold'] and not x['exploded']:
            partial_seed.append(i)
            if x['checkpoints']['2048']['classification']=='living_folded':
                passed_seed.append(i)
    def unrepeated(items):
        return [i for i,x in items.items() if i.startswith('r') and not x['exploded'] and x['repeat'] is None]
    ua,ub = unrepeated(a),unrepeated(baseline)
    boom_a = [i for i,x in a.items() if x['exploded']]
    boom_b = [[i,h] for i,items in b.items() for h,x in items.items() if x['exploded']]
    A = dict(classes={str(t):Counter(x['checkpoints'][str(t)]['classification'] for x in a.values()) for t in CHECKS},
             unrepeated_random=ua,unrepeated_m12=[i for i in ua if i in b],unrepeated_baseline=len(ub),
             exploded=boom_a,seed_pass=passed_seed,seed_K_complete=partial_seed,
             damage={str(t):classify_damage([diag['A_damage'][i] for i in b],t) for t in (64,128,256)})
    groups = list(diag['groups'].values())
    B = dict(exploded=boom_b,readings={str(t):read_summary(groups,str(t)) for t in DELAYS})
    flags = [dict(z,id=i) for i,g in diag['groups'].items() for z in g['flags']]
    amnesia = any(x['amnesia'] and x['mode'] in ('N','J') for x in flags)
    C = dict(phase=read_summary(groups,'injured'),flags=flags,amnesia=amnesia,identity={},
             damage=classify_damage([x for g in groups for x in g['damage'].values()],128))
    for m in MODES:
        pairs = [x for g in groups for x in g['identity'][m]['matches']]
        strict = sum(x['unique'] for x in pairs)
        before = B['readings']['512'][m]['distinct_total']
        after = C['phase'][m]['distinct_total']
        C['identity'][m] = dict(strict=strict,strict_rate=strict/120,ideal=strict>=90,
                    fractional_rate=float(sum(F(x['credit']) for x in pairs)/120),
                    same=sum(x['own']==0 for x in pairs),clean_unique=sum(x['clean_unique'] for x in pairs),
                    valid=sum(x['own'] is not None for x in pairs),
                    preserved=(10*after>=9*before if before else None),pass_line=strict>=72 and after>=60 and 10*after>=9*before)
    ci = [C['identity'][m] for m in ('N','J')]
    D = {}
    for field in ('C_hit','living','live_local'):
        ids = {v:[i for i,c in diag['D_pairs'].items() if c[v][field]] for v in VAR}
        main = set(ids['main'])
        diff = len(main)-max(len(ids[v]) for v in VAR[1:])
        D[field] = dict(counts={v:len(z) for v,z in ids.items()},ids=ids,margin=diff,
                   pairs={v:dict(win=sorted(main-set(ids[v])),loss=sorted(set(ids[v])-main)) for v in VAR[1:]})
    margin = max(x['margin'] for x in D.values())
    verdict = dict(seed='PASS' if passed_seed else 'PARTIAL' if partial_seed else 'FAIL',
                   stability='FAIL' if boom_a or len(boom_b)>5 else 'PASS' if not boom_b and len(ua)>len(ub) else 'PARTIAL',
                   memory='FAIL' if amnesia or min(x['strict'] for x in ci)<54 else
                          'PASS' if all(x['pass_line'] for x in ci) else 'PARTIAL',
                   ablation='PASS' if margin>=2 else 'PARTIAL' if margin==1 else 'FAIL')
    return dict(verdicts=verdict,A=A,B=B,C=C,D=D)


CASE = 'rule queue input_id variant history delay duration'.split()



def followup(tr,details):
    live = {}
    for i,x in tr['A'].items():
        c = x['checkpoints']
        if c['512']['classification']=='living_folded':
            late = x['stop'] if x['exploded'] else (
                x['repeat'][1] if x['repeat'] and x['repeat'][2]<=16 else None)
            live[i] = dict(late_failure=late,repeat=x['repeat'],
                           at_1024=c['1024']['classification'],at_2048=c['2048']['classification'])
    buckets = {}
    for i,g in details['groups'].items():
        for h,z in g['damage'].items():
            status = z.get('class_128',z['status'])
            buckets.setdefault(status,[]).append((i,h))
    strata = {}
    for status,items in buckets.items():
        row = dict(n=len(items),members=items)
        for m in MODES:
            v = [details['groups'][i]['identity'][m]['matches'][int(h,2)] for i,h in items]
            strict = sum(x['unique'] for x in v)
            row[m] = dict(strict=strict,strict_rate=strict/len(v),same=sum(x['own']==0 for x in v),
                          fractional_rate=float(sum(F(x['credit']) for x in v)/len(v)))
        strata[status] = row
    return dict(A_living_at_512=live,C_by_damage=strata)


def report(summary,traces,details,extra):
    lines = ['# 《一个会记得的世界》上帝原子 · 第十轮',
             '四套候选共用 36 个基础态与 15 组八历史。下表直接按[预注册](DESIGN.md)的四项门槛生成。前两关分别检验单末梢起步、长程与止爆。后两关检验伤后身份和消融增量。']
    def table(header,rows):
        cols = header.split()
        grid = ['|'+'|'.join(cols)+'|','|'+'---|'*len(cols)]
        for row in rows:
            assert len(row)==len(cols)
            grid.append('|'+'|'.join(map(str,row))+'|')
        lines.append(chr(10).join(grid))
    table('候选 极简起步 长程与止爆 伤后真记忆 消融诚实',
          [[r,*z['verdicts'].values()] for r,z in summary.items()])
    lines.append('**三套新规则都未通过伤后记忆关或消融关。** G4b 把 B 的自然越线从 5 条降到 1 条，但所有完成的历史都出现精确重复。伤后保留原串的 119 条里，多条原本就共用输出，严格认回只有裸读 47 条、联合 52 条。')
    lines.extend([
                  '## A　极简起步、自然演化与远端损伤',
                  '每档分母 36。未重复要求完成 2048 步且未见完整括号串重复，随机树分母 30，其中 m=12 分母 15。'])
    rows = []
    for r,z in summary.items():
        a = z['A']
        for t in ('512','1024','2048'):
            c = a['classes'][t]
            rows.append([r,t,*[c.get(k,0) for k in ('runaway_explosion','frozen','short_cycle','living_folded','unresolved')],
                         len(a['unrepeated_random']) if t=='2048' else '—',
                         len(a['unrepeated_m12']) if t=='2048' else '—'])
    table('候选 步 爆炸 冻死 短周期 活折叠 未决 随机未重 m12未重',rows)
    lines.append('G2b 的 r21、r22、r30 到 2048 仍未重复。G4b 的十条活折叠中八条为周期 21，r18 为 126、r28 为 33。两套的未决者均为 r29。512 判活者在 2048 仍判活，不能据此断言永不重复。G4a 在第 33–127 步越线 33 条，G4c 在第 82–139 步越线 25 条。')
    rows = []
    for r,tr in traces.items():
        for i,x in tr['A'].items():
            if i.startswith('s'):
                rows.append([r,i,x['stop'],x['N_max'],x['N_end'],x['K_init'],x['K_min'],x['K_max'],x['K_end'],
                             x['repeat'][2] if x['repeat'] else ('越线' if x['exploded'] else '未重')])
    table('候选 种子 终止步 峰值N 终值N 初始K 最小K 最大K 终值K 周期',rows)
    lines.append('s03 有两个初始末梢，排除在极简关外。G2b、G4b 的单 K 种子全进周期 2。G4b 的 s00、s01、s04 曾到两个 K，最后只剩一个。G4a 的这三条在 32 个 K 时触线，s03 也越线。只有 s02、s05、r14 完成，均为周期 2。G4c 的 s04 达到峰值 3、终值 2，但周期 9，s02 完全冻死。')
    lines.append('极简种子在 384 无判活者。各候选损伤表均含全部 15 个 m=12 基础态，缺测不补样。G2b 的 r31 扩散 75%。G4a 全部在施伤前越线。G4c 仅 r25 可施伤，受损后在 Δ112 越线，后续扩散率留空。')
    lines.append('G4b 的 r18 在 Δ64 和 Δ128 均无端点外影响，到 Δ256 才按该时点命中严格局域，差异 2/23，端点外 2。Δ16 也有端点外影响。全窗峰值 14.29%，根签名从未偏离，受损和原树均为周期 126。此例不能证明持续向表面传递损伤。r26 则扩散至 92.31%。另有 4 条塌缩、9 条自愈，其中 8 条在第一步即重合。')
    rows = []
    for r,d in details.items():
        for i,x in d['A_damage'].items():
            rows.append([r,i,*[x.get('class_'+str(t),x['status']).removesuffix('_'+str(t)) for t in (64,128,256)],
                         '%.2f%%'%(100*x['spread_256']) if x.get('spread_256') is not None else '—',
                         x['outside_affected_256'] if x.get('outside_affected_256') is not None else '—',x.get('first_equal') or '—'])
    table('候选 输入 Δ64 Δ128 Δ256 终点扩散 端点外 首重合Δ',rows)
    lines.append('## 生灭动作核算')
    lines.append('各轨迹从起点累计到终止帧，包括重复段。A、B 分开统计，运行时长不同。凋亡数按被删除的 K 计。G4a 双子同时凋亡时，父节点新成为 K。逐条见 diagnostics.json 的 edits。')
    table('候选 队列 展开 吸收 发芽 凋亡 新父末梢 第一阶段ΔK',
          [[r,q,*[sum(x[k] for x in bucket.values()) for k in FIELDS]]
           for r,part in LEDGER.items() for q,bucket in part.items()])
    lines.append('G4a 的 s00 在 127 步内展开 96 次、发芽 31 次，吸收和凋亡均为零。G4c 虽关闭发芽，B 的第一阶段仍净增 15,603 个末梢，超过凋亡的 12,702 个。各轨迹终止时间不同，合计不能当成速率。')
    lines.append('**G4b 的 r28/110 是末梢平衡而规模失控的反例。** 从 N=12、K=5 起步，发芽和凋亡各 221 次，末梢峰值为 8，终值回到 5。但展开 1,851 次，吸收仅 1,734 次，分叉净增 117。第 762 步以 N=129 触线。')
    lines.append('## B　八历史读出与晚爆')
    lines.append('N 是连续 32 步裸读，J 是两个探针各 16 步拼接。完整组与平均种数均按 N / J 排列，平均分母固定为 15。缺测组贡献零，C 阳性对数每组最多 28。')
    rows = []
    for r,z in summary.items():
        for t,q in z['B']['readings'].items():
            rows.append([r,t,len(z['B']['exploded']),*[q[m]['valid'] for m in ('N','J')],
                         *[round(q[m]['mean_distinct'],3) for m in ('N','J')],
                         *[round(q[m]['mean_log2'],3) for m in ('N','J')],round(q['C_positive'],3)])
    table('候选 延迟 至1056自然爆炸 N完整 J完整 N种数 J种数 N平均log2 J平均log2 C阳性对',rows)
    lines.append('15 组各自的 8 条初态均不同。G2b 的 r23/001、r23/011、r24/110 在 994 步到达 128，r32/110、r32/111 在 997 步达到 129。G4b 的唯一越线早于上述五条。G4a 在第 27–126 步越线 119 条，G4c 在第 70–146 步越线 115 条，均无完整组可测。三个新候选到 1056 都没有完成且未重复的历史，G2b 有 19 条。')
    lines.append('## C　伤后身份与输出保真')
    lines.append('每路 120 条，在 384 损伤，512 起读。原串不变按与本人未伤读数完全相同计，严格认回必须在八个候选中唯一最近。分摊为并列最近时均分。无有效读数者按固定分母得零，不能据此断言发生了失忆。')
    rows = []
    for r,z in summary.items():
        for m in ('N','J'):
            q = z['C']['identity'][m]
            rows.append([r,m,q['valid'],q['same'],q['clean_unique'],q['strict'],
                     '%.2f%%'%(100*q['strict_rate']),'%.2f%%'%(100*q['fractional_rate']),
                     round(z['C']['phase'][m]['mean_distinct'],3),'是' if q['ideal'] else '否'])
    table('候选 通道 有效 原串不变 伤前可认 严格认回 严格率 分摊率 伤后种数 达75%',rows)
    lines.append('G4b 的 N 和 J 在伤前分别仅有 48、52 条可唯一识别。唯一变串者为 r28/100，裸读距原串 11 位，最近者为 111，联合距原串 9 位，最近者为 110。两路严格率均低于 45%，即使均值达到 4 种并保住九成也判失败。G2b 变串者为 r25/111、r31/000。两套均未发现全组失忆式自愈、混合单串组或新增坍缩。')
    lines.append('有效列只要求本人的未伤和伤后串齐全。G4a 的 r30/111 与 G4c 的 r28/111 各自是唯一有可比串的历史，伤后都塌缩。没有完整参考组，严格分按零计，失忆式自愈无法检验。G4c 另有 r25/110 和 r25/111 无靶，r25/000、r31/010 的受损副本在绝对步 496、493 越线。前者与 A 的 r25 为同源输入。')
    lines.append('以下按伤后类别列出严格命中条数。分层明细见 diagnostics.json 的 followup。')
    table('候选 Δ128分类 条数 N严格 J严格 N原串不变 J原串不变',
          [[r,k,x['n'],x['N']['strict'],x['J']['strict'],x['N']['same'],x['J']['same']]
           for r,z in extra.items() for k,x in z['C_by_damage'].items()])
    lines.append('仅引用[第七轮冻结数据](../round7/summary.json)。Rule 110 长 64 的 N、J 严格命中为 43、38 条，长 128 为 50、55 条，分母均为 120。没有重跑元胞自动机或同场计分。')
    lines.append('按上述冻结数据，G4b 两路均高于长 64 的参考数，均低于长 128。')
    lines.append('## D　消融比较')
    lines.append('各项按 main / freeze_inner / no_growth 次序列出，分母 15。局域项要求 512 判活且 Δ=64 严格局域。任一项比两个对照的较高值多至少 2 例才通过。')
    table('候选 探针C阳性 活折叠 活且局域 最大领先',
          [[r,*[' / '.join(str(z['D'][k]['counts'][v]) for v in VAR) for k in ('C_hit','living','live_local')],
            max(y['margin'] for y in z['D'].values())] for r,z in summary.items()])
    lines.append('G2b 仅靠活折叠数过关。G4b 主规则的 C 阳性与活折叠分别比 no_growth 少 5、1 条。G4a、G4c 主规则均无完整探针对，不能把缺测归为实测 C=0。各套都没有同时判活且严格局域的 Δ64 样本。')
    lines.append('## 全部触线记录')
    lines.append('A 和 B 独立列账，H000 与同源基础态可能重复计入两个队列。')
    table('候选 队列 输入 历史 路径 绝对步 N K',[[e[k] for k in ('rule','queue','input_id','history','route','time','N','K')]
          for e in EVENTS])
    lines.append('## 复算与数据索引')
    lines.append('在本目录按顺序运行 `python3 -B experiment.py` 和 `python3 -B verify.py`，启用断言。前者写回本轮实验输出与本页。后者不导入前者，用括号串、路径集合和独立测量核对，并对照第九轮 G2b。参见[核验记录](verification.json)与[日志](run.log)。本地核验不能代替独立盲审，交审只发送[四文件盲包](AGY-blind.zip)。')
    lines.append('[输入](inputs.json)与[用例](cases.csv)共享固定编号。[原始读数](readings.csv)保留前导零和缺测状态。[精简轨迹](trajectories_summary.json)中的 N_series、K_series 先 Base64 解码，再用 zlib 解压，每个字节一帧，从 t=0 开始。prefix_sha256 对每帧括号串加换行后串接，至首个重复帧或终止帧。[诊断](diagnostics.json)中的 curve 按 Δ 索引，每项依次为差异数、分母、端点外数、根签名偏离标志。D 的损伤曲线在精简轨迹中。判决和外部参照见[汇总](summary.json)。')
    (P/'README.md').write_text((chr(10)*2).join(lines)+chr(10))


def run():
    guard()
    hand_check()
    EVENTS.clear()
    LEDGER.clear()
    LEDGER.update({r:dict(A={},B={}) for r in RULES})
    rows = generate()
    save('inputs.json',rows)
    with (P/'cases.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(CASE)
        w.writerows(cases(rows))
    traces,details,summary = {},{},{}
    with (P/'readings.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(CASE+'status state N P0 P1'.split())
        def write(ctx,t,x):
            w.writerow([*ctx,t,16 if ctx[1]=='D' else 32,*[x[k] for k in ('status','state','N','P0','P1')]])
        for rule in RULES:
            traces[rule],details[rule] = simulate(rule,rows,write)
            stats = summarize(traces[rule],details[rule],traces['G2b']['A'])
            stats['events'] = Counter(x['queue']+'/'+x['route'] for x in EVENTS if x['rule']==rule)
            summary[rule] = stats
            print(rule,stats['verdicts'],stats['events'],flush=True)
    old = load('../round7/summary.json')['table']
    reference = {k:dict(identity=old[k]['identity'],benchmark=old[k]['benchmark'])
                 for k in ('G2b','R110_64','R110_128')}
    out = dict(design_sha256=digest(P/'DESIGN.md'),candidates=summary,round7_reference=reference)
    save('summary.json',out)
    extra = {r:followup(traces[r],details[r]) for r in RULES}
    report(summary,traces,details,extra)
    for name,obj in [('trajectories_summary.json',traces),('diagnostics.json',dict(out,events=EVENTS,details=details,followup=extra,edits=LEDGER))]:
        (P/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n')
    save('protected-after.json',dict(sorted(snapshot().items())))
    guard()
    print(out['design_sha256'],'hand checks passed, protected files unchanged')


if __name__=='__main__':
    run()
