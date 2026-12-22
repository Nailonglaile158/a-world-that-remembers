"""Round 13. Immutable states; all dynamics are functions of local structure."""
import csv
import hashlib
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
import base64, zlib, math
from itertools import combinations
from fractions import Fraction as F

P = Path(__file__).resolve().parent
RULES = ('S1b','S1f','S1h','S1g')
LIMIT = 128
TIP = ()
BASE = (TIP, TIP)


def save(name, data):
    (P/name).write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

# Immutable nodes are (left,right) or (left,right,bit). No persistent IDs.
def terminal(t):
    return bool(t) and not t[0] and not t[1]


def encode(t):
    if not t:
        return '.'
    return '('+(str(t[2]) if len(t)==3 else '')+encode(t[0])+encode(t[1])+')'


def parse(code):
    stream = iter(code)
    tagged = code[1:2] in ('0','1')
    def get():
        if next(stream)=='.':
            return TIP
        bit = (int(next(stream)),) if tagged else ()
        a,b = get(),get()
        assert next(stream)==')'
        return (a,b)+bit
    t = get()
    assert encode(t)==code
    return t


def walk(t,path=''):
    yield path,t
    for i,c in enumerate(t[:2]):
        yield from walk(c,path+str(i))


def edit(t,path,func):
    if not path:
        return func(t)
    i = int(path[0])
    return t[:i]+(edit(t[i],path[1:],func),)+t[i+1:]


def rotate(t,side):
    a,b = t[:2]
    if side==0:
        return (a[0],(a[1],b)+t[2:])+a[2:]
    return ((a,b[0])+t[2:],b[1])+b[2:]


def choose(t):
    preferred = 1-t[2] if len(t)==3 else 1
    return preferred if t[preferred] else 1-preferred


def replace(t,side):
    # A selected child cannot itself have changed its top bit.
    a,b = t[:2]
    x,y = t[side][:2]
    top = inner = ()
    if len(t)==3:
        bp,bc = t[2],t[side][2]
        top = (bp^bc^1,)
        inner = ((bp&bc)^int(bool(a and b))^side,)
    if side:
        if not y and bool(a)!=bool(x):
            return (((a,x)+inner,y) if not a else ((x,y)+inner,a))+top
        return ((a,y)+inner,x)+top
    if not x and bool(y)!=bool(b):
        return (b,(x,y)+inner)+top
    return (y,(x,b)+inner)+top


@lru_cache(65536)
def fold(t,selected=False):
    if not t or terminal(t):
        return t,0
    side = choose(t)
    a,x = fold(t[0],side==0)
    b,y = fold(t[1],side==1)
    z = (a,b)+t[2:]
    return (z,x+y) if selected else (replace(z,side),x+y+1)


def intervals(tree):
    records,keys = {},{}
    def visit(t,p,left):
        if not t:
            return left
        k = visit(t[0],p+'0',left)
        right = visit(t[1],p+'1',k+1)
        records[k] = (left,right)+t[2:]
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
    dirs = [root/'h1']+[P.parent/f'round{i}' for i in range(1,13)]
    dirs += [P.parent/f'round{i}_agy_blind' for i in range(1,12)]
    for folder in dirs:
        assert folder.is_dir() and not folder.is_symlink()
        files.extend(x for x in folder.rglob('*') if x.is_file())
    return {str(f.relative_to(root)):digest(f) for f in sorted(files)}


def load(name):
    return json.loads((P/name).read_text())


def guard():
    if not __debug__:
        raise RuntimeError('Do not disable assertions')
    assert digest(P/'DESIGN.md')==(P/'design.sha256').read_text().split()[0]
    assert snapshot()==load('protected-before.json')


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
    choices = [(p,j) for p,t in walk(s) if len(p)>=3 for j,c in enumerate(t[:2]) if c]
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


def inputs():
    original = P.parent/'round11/inputs.json'
    (P/'inputs.json').write_bytes(original.read_bytes())
    rows = load('inputs.json')
    assert len(rows)==36 and sum(len(x['histories']) for x in rows)==120
    for row in rows:
        st = row['stateful']
        assert st['base']==row['base'].replace('(','(0')
        assert st['histories']=={h:z.replace('(','(0') for h,z in row['histories'].items()}
    return rows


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
    return 1+a+c,b+d+int(terminal(t))


FIELDS = ('expand','absorb','bud','death','new_parent_K','fold_delta_K')
LEDGER = {}
EXPOSURE = {}  # Separate from the six frozen edit counters.
ZERO = (0,0,0,0,0)


@lru_cache(65536)
def grow(t,rule,chain='',parent_bit=None):
    if not t:
        return t,ZERO
    bit = t[2:]
    if terminal(t):
        child = BASE+((1-t[2],) if bit else ())
        return (TIP,child)+bit,(1,0,0,0,0)
    a,b = t[:2]
    double = bool(a and b)
    directions = '' if double else chain+str(int(bool(b)))
    bp = t[2] if bit else None
    if len(directions)==3 and terminal(a or b):
        k = a or b
        bud = k[2]==bp==parent_bit==1
        if bud:
            other = BASE+((1-k[2],) if bit else ())
            return (k,other)+bit,(0,0,1,0,0)
        return BASE+((bp^k[2],) if bit else ()),(0,1,0,0,0)
    if double:
        if terminal(b) and not terminal(a):
            # Only the old parent's bit and the old right K are written here.
            left,counts = grow(a,rule,'',bp)
            bk = b[2]
            spare = bk==1 and (
                (rule=='S1f' and bp==1) or (rule=='S1h' and bp==0) or
                (rule=='S1g' and not (a[0] and a[1])))
            # grow returns expansion, absorption, bud, death, eligible right K.
            edits = counts[:3]+(counts[3]+int(not spare),counts[4]+1)
            return ((left,b,bp) if spare else (left,TIP,bp^bk^1)),edits
        if terminal(a):
            if terminal(b):
                left,counts = grow(a,rule,'',bp)
                return (left,b)+bit,counts
            right,counts = grow(b,rule,'',bp)
            return (a,right)+bit,counts
    l,x = grow(a,rule,directions[-2:],bp)
    r,y = grow(b,rule,directions[-2:],bp)
    return (l,r)+bit,tuple(i+j for i,j in zip(x,y))


@lru_cache(32768)
def step(t,rule,v,skip=False):
    blocked = skip or v=='freeze_inner'
    assert (len(t)==3)==rule.startswith('S')
    if blocked:
        mid = t if terminal(t) else replace(t,choose(t))
        inner = 0
    else:
        mid,total = fold(t)
        inner = total-int(not terminal(t))
    assert nk(mid)==nk(t)
    out,counts = mid,ZERO
    if v!='no_growth' and (not blocked or terminal(mid)):
        out,counts = grow(mid,rule)
        inner += sum(counts[:4])-int(terminal(mid))
    e,a,b,d,eligible = counts
    n,k = nk(out)
    assert n>=1 and k>=1 and nk(mid)[1]>=1
    assert n==nk(mid)[0]+e-a+b-d and k==nk(mid)[1]+b-d and 0<=d<=eligible
    assert not blocked or d==0
    return out,inner,counts[:4]+(0,0,eligible)


def hand_check():
    from itertools import product
    for side,bp,bc in product(range(2),repeat=3):
        for x,y,sib in product((TIP,BASE+(0,),BASE+(1,)),repeat=3):
            child = (x,y,bc)
            t = (sib,child,bp) if side else (child,sib,bp)
            assert nk(replace(t,side))==nk(t)
    common = [('(0..)','(0.(1..))'),('(0(1..).)','(0(1.(0..)).)'),
              ('(0.(0.(0..)))','(0.(0.(0.(1..))))'),
              ('(1(1.(0.(1..))).)','(1(1.(1..)).)'),
              ('(1.(1.(1..)))','(1.(1.(1.(0..))))')]
    for rule in RULES:
        t = parse('(0..)')
        for m,n in common:
            assert encode(fold(t)[0])==m
            t = step(t,rule,'main')[0]
            assert encode(t)==n
    shapes = [('(0.(0..))','(0.(0.(1..)))'),('(0(0..)(1..))','(0(0.(1..))(1..))')]
    for rule in RULES:
        for j,(old,new) in enumerate(shapes):
            actions = {'S1b':'dddd','S1f':'dddp','S1h':'ddpd','S1g':'dddd' if j else 'ddpp'}[rule]
            for idx,(bk,bp) in enumerate(product((0,1),repeat=2)):
                k = f'({bk}..)'
                mid = parse(f'({bp}{old}{k})')
                dies = actions[idx]=='d'
                parent = (1,0,0,1)[idx] if dies else bp
                right = '.' if dies else k
                out,counts = grow(mid,rule)
                assert encode(out)==f'({parent}{new}{right})'
                assert counts==(1,0,0,int(dies),1)
    print('216 pivot cases, 20 mid/end pairs, 32 isolated death/pause tests passed')


def over(t):
    return nk(t)[0]>=LIMIT


def signature(t):
    b = t[2] if len(t)==3 else 0
    return ''.join(str(b^int(bool(c))) for c in t[:2])


def event(ctx,route,time,t):
    rule,q,i,v,h = ctx
    n,k = nk(t)
    EVENTS.append(dict(rule=rule,queue=q,input_id=i,variant=v,history=h,route=route,
                       time=time,N=n,K=k,reason='runaway_explosion'))


def evolve(t,ctx,n,route='natural',offset=0):
    path,counts = [t],[0]
    totals = [0]*(len(FIELDS)+1)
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
        EXPOSURE[r][q][i+'/'+h] = dict(eligible=totals[-1],deaths=totals[3])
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
    bit = (0,) if len(z)==3 else ()
    k = BASE+bit
    for name,shell in [('P0',(k,z)+bit),('P1',(z,k)+bit)]:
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
        source = row['stateful'] if rule.startswith('S') else row
        ctx = rule,'A',i,'main','base'
        path,counts = evolve(parse(source['base']),ctx,2048)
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
            path,counts = evolve(parse(source['histories'][h]),ctx,1056)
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
                    path,counts = evolve(parse(source['histories'][h]),ctx,512)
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
    ua,ub = unrepeated(a),baseline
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


def report(summary,traces,details,extra,tails,rates):
    lines = ['# 《一个会记得的世界》上帝原子 · 第十三轮',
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
    lines.append('稳定性以[第十一轮 G2b 冻结汇总](../round11/summary.json)的 3/30 为严格比较线，伤后严格认回参照 N、J 分别为 75、82 条。只读引用，未运行 G2b。')
    lines.append('**没有候选同时通过稳定、记忆与消融三关。** S1f 在两队列均零爆炸，但 36 条 A 轨迹与 S1b 全部相同。S1h 和 S1g 将裸读严格认回提高到 69/120，距 72 条仍差 3 条，且两者均晚爆。S1g 联合读最高，84/120。四套均未超过冻结的 3/30 未重复线。')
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
    lines.append('S1b 和 S1f 的 14 条活折叠中 13 条进入周期 69 或 169，只有 r27 在 2048 步未重复。S1h 和 S1g 的唯一未重复者都是 r25。S1h 另有 r31 以周期 140 判活，S1g 的 r31 到 1127 步已越线。这两套 A 的 16 次越线均发生在第 638–1246 步，包含各 15 个 512 判活者及 1 个当时未决的 r29。两套最终越线总数相同，轨迹并不相同。')
    lines.append('全部单 K 初态的 K 峰值和终值均为 1，周期均为 4。初态有两个 K 的 s03 周期为 9，不参与单 K 关。')
    lines.append('下表给出各队列自然越线和 512 判活后越线的全部编号。末尾另列所有越线事件。')
    table('候选 A爆炸/36 B爆炸/120 512判活后越线的样本与时刻',
          [[r,len(z['A']['exploded']),len(z['B']['exploded']),
            '、'.join(i+'@'+str(x['late_failure']) for i,x in extra[r]['A_living_at_512'].items()
                    if x['late_failure']) or '无'] for r,z in summary.items()])
    rows = []
    for r,tr in traces.items():
        for i,x in tr['A'].items():
            if i.startswith('s'):
                rows.append([r,i,x['stop'],x['N_max'],x['N_end'],x['K_init'],x['K_min'],x['K_max'],x['K_end'],x['checkpoints']['2048']['classification'],
                             x['repeat'][2] if x['repeat'] else ('越线' if x['exploded'] else '未重')])
    table('候选 种子 终止步 峰值N 终值N 初始K 最小K 最大K 终值K 分类 周期',rows)
    rows = []
    for r,d in details.items():
        for i,x in d['A_damage'].items():
            rows.append([r,i,*[x.get('class_'+str(t),x['status']).removesuffix('_'+str(t)) for t in (64,128,256)],
                         '%.2f%%'%(100*x['spread_256']) if x.get('spread_256') is not None else '—',
                         x['outside_affected_256'] if x.get('outside_affected_256') is not None else '—',x.get('first_equal') or '—'])
    lines.append('A 的 15 条 m=12 基础态按第 384 步施伤。S1b、S1f 的 r27 在 Δ64 和 Δ256 局域，但 Δ128 为死孤岛，r25 终点扩散 93.75%。S1h、S1g 的 r28 在 Δ64 和 Δ128 局域，Δ256 扩散 74.24%。两套的 r24 虽在 Δ256 仍局域，原轨迹都在 767 步越线。S1g 的 r31 扩散从前两档局域升到 98.46%，S1h 的 r31 终点仍为 7.14%。')
    table('候选 输入 Δ64 Δ128 Δ256 终点扩散 端点外 首重合Δ',rows)
    lines.append('末段末梢数仅对到达 2048 且未爆炸的随机树求最后 128 帧均值。不同规则完赛集合可能不同。')
    table('候选 完赛/30 末段平均K 未重复样本',
          [[r,tails[r]['count'],round(tails[r]['mean'],4) if tails[r]['count'] else '—',
            '、'.join(summary[r]['A']['unrepeated_random']) or '无'] for r in RULES])
    lines.append('## 生灭动作核算')
    lines.append('各轨迹从起点累计到终止帧，包括重复段。A、B 分开统计，运行时长不同。凋亡数按被删除的 K 计。本轮各套均无双子同亡。逐条见 diagnostics.json 的 edits。')
    table('候选 队列 展开 吸收 发芽 凋亡 新父末梢 第一阶段ΔK',
          [[r,q,*[sum(x[k] for x in bucket.values()) for k in FIELDS]]
           for r,part in LEDGER.items() for q,bucket in part.items()])
    lines.append('以下分母仅含中间树 p=(bp X K) 且左 X 是非末梢分叉的机会。按动作汇总，长轨迹和重复段权重更大。')
    table('候选 队列 符合拓扑 凋亡 免死 实际凋亡率',
          [[r,q,x['eligible'],x['deaths'],x['eligible']-x['deaths'],'%.2f%%'%(100*x['rate']) if x['rate'] is not None else '—']
           for r,part in rates.items() for q,x in part.items()])
    lines.append('S1f 的 11 免死模式在 A 中一次也未出现。B 中的 4 次免死全部来自 r22/100 和 r22/101，各两次。只有这两条 B 轨迹与 S1b 不同。S1h 的 10 免死模式在 B 中有 862 次，S1g 的单支免死有 828 次。局部位组合的频率取决于演化，不能按均匀分布预估。')
    lines.append('S1h 与 S1g 的 B 队列实际凋亡率接近 88%，仍分别越线 35 条，时间范围均为第 577–1055 步。1024 的两路镜像探针各另有 6 次越线，未计入自然爆炸。')
    lines.append('## B　八历史读出与晚爆')
    lines.append('N 是连续 32 步裸读，J 是两个探针各 16 步拼接。完整组与平均种数均按 N / J 排列，平均分母固定为 15。缺测组贡献零，C 阳性对数每组最多 28。')
    rows = []
    for r,z in summary.items():
        for t,q in z['B']['readings'].items():
            rows.append([r,t,len(z['B']['exploded']),*[q[m]['valid'] for m in ('N','J')],
                         *[round(q[m]['mean_distinct'],3) for m in ('N','J')],
                         *[round(q[m]['mean_log2'],3) for m in ('N','J')],round(q['C_positive'],3)])
    table('候选 延迟 至1056自然爆炸 N完整 J完整 N种数 J种数 N平均log2 J平均log2 C阳性对',rows)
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
    lines.append('C 的 true_localized_128 依次为 1、1、10、11 条，分母均为 120。四套都有 r23/000、r23/010 无靶，对应组缺失，伤后种数按固定 15 组计。未见 N、J 全组失忆式自愈或新增单串坍缩。S1b、S1f 的 r29 单探针 P1 伤前即只有一种输出。')
    lines.append('S1f 的 r22/100 从中间档变成自愈，原串不变数在两通道各多 1 条，严格认回均未增加。S1h、S1g 裸读伤前可唯一认回各 70 条，伤后各 69 条。两套联合读比冻结 G2b 分别多 1、2 条，裸读少 6 条。四套均满足伤后两路平均种数至少 4 且各保留九成，仍均因裸读严格率未达六成而判 PARTIAL。')
    lines.append('对照[第十二轮 S1c 冻结汇总](../round12/summary.json)，S1c 的 A/B 自然爆炸 16/36、40/120，未重复 1/30，N/J 严格认回 69/83，C 真局域 11 条。S1h 与 S1g 的 B 自然爆炸各少 5 条，A 未减少。未重跑 S1c。')
    lines.append('以下按伤后类别列出严格命中条数。分层明细见 diagnostics.json 的 followup。')
    table('候选 Δ128分类 条数 N严格 J严格 N原串不变 J原串不变',
          [[r,k,x['n'],x['N']['strict'],x['J']['strict'],x['N']['same'],x['J']['same']]
           for r,z in extra.items() for k,x in z['C_by_damage'].items()])
    lines.append('仅引用[第七轮冻结数据](../round7/summary.json)。Rule 110 长 64 的 N、J 严格命中为 43、38 条，长 128 为 50、55 条，分母均为 120。没有重跑元胞自动机或同场计分。')
    lines.append('## D　消融比较')
    lines.append('各项按 main / freeze_inner / no_growth 次序列出，分母 15。局域项要求 512 判活且 Δ=64 严格局域。任一项比两个对照的较高值多至少 2 例才通过。')
    table('候选 探针C阳性 活折叠 活且局域 最大领先',
          [[r,*[' / '.join(str(z['D'][k]['counts'][v]) for v in VAR) for k in ('C_hit','living','live_local')],
            max(y['margin'] for y in z['D'].values())] for r,z in summary.items()])
    table('候选 C差值 活折叠差值 活且局域差值',
          [[r,*[v['margin'] for v in s['D'].values()]] for r,s in summary.items()])
    lines.append('四套主规则均在 512 活折叠数领先，S1h、S1g 还在活且局域项超过两个对照各 3 条。所有主规则的 C 阳性与 no_growth 打平。有限窗口的消融领先不能抵销后续越线。')
    lines.append('## 全部触线记录')
    lines.append('A 和 B 独立列账，H000 与同源基础态可能重复计入两个队列。')
    table('候选 队列 输入 历史 路径 绝对步 N K',[[e[k] for k in ('rule','queue','input_id','history','route','time','N','K')]
          for e in EVENTS])
    lines.append('## 复算与数据索引')
    lines.append('在本目录按顺序运行 `python3 -B experiment.py` 和 `python3 -B verify.py`，启用断言。前者写回本轮实验输出与本页。后者不导入前者，用括号串、路径集合和独立测量核对，并对照第十一轮 S1b。参见[核验记录](verification.json)与[日志](run.log)。本地核验不能代替独立盲审，交审只发送[四文件盲包](AGY-blind.zip)。')
    lines.append('[输入](inputs.json)与[用例](cases.csv)共享固定编号。[原始读数](readings.csv)保留前导零和缺测状态。[精简轨迹](trajectories_summary.json)中的 N_series、K_series 先 Base64 解码，再用 zlib 解压，每个字节一帧，从 t=0 开始。prefix_sha256 对每帧括号串加换行后串接，至首个重复帧或终止帧。[诊断](diagnostics.json)中的 curve 按 Δ 索引，每项依次为差异数、分母、端点外数、根签名偏离标志。D 的损伤曲线在精简轨迹中。判决和外部参照见[汇总](summary.json)。')
    (P/'README.md').write_text((chr(10)*2).join(lines)+chr(10))


def run():
    guard()
    hand_check()
    EVENTS.clear()
    EXPOSURE.clear()
    EXPOSURE.update({r:dict(A={},B={}) for r in RULES})
    LEDGER.clear()
    LEDGER.update({r:dict(A={},B={}) for r in RULES})
    rows = inputs()
    g = load('../round11/summary.json')['candidates']['G2b']
    benchmark = g['A']['unrepeated_random']
    assert len(benchmark)==3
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
            stats = summarize(traces[rule],details[rule],benchmark)
            stats['events'] = Counter(x['queue']+'/'+x['route'] for x in EVENTS if x['rule']==rule)
            summary[rule] = stats
            print(rule,stats['verdicts'],stats['events'],flush=True)
    old = load('../round7/summary.json')['table']
    reference = {'G2b':dict(source='atom/round11/summary.json',unrepeated_random=benchmark,
                            identity=g['C']['identity'])}
    for name in ('R110_64','R110_128'):
        reference[name] = dict(source='atom/round7/summary.json',identity=old[name]['identity'])
    tails = {}
    for r,tr in traces.items():
        v = {i:sum(zlib.decompress(base64.b64decode(x['K_series']))[-128:])/128
             for i,x in tr['A'].items() if i.startswith('r') and not x['exploded']}
        tails[r] = dict(count=len(v),mean=sum(v.values())/len(v) if v else None,paths=v)
    rates = {}
    for r,queues in EXPOSURE.items():
        rates[r] = {}
        for q,bucket in queues.items():
            total = sum(x['eligible'] for x in bucket.values())
            deaths = sum(x['deaths'] for x in bucket.values())
            rates[r][q] = dict(eligible=total,deaths=deaths,rate=deaths/total if total else None)
    out = dict(death_rates=rates,design_sha256=digest(P/'DESIGN.md'),candidates=summary,frozen_references=reference,tail_K=tails)
    save('summary.json',out)
    extra = {r:followup(traces[r],details[r]) for r in RULES}
    report(summary,traces,details,extra,tails,rates)
    for name,obj in [('trajectories_summary.json',traces),('diagnostics.json',dict(out,events=EVENTS,details=details,followup=extra,edits=LEDGER,exposure=EXPOSURE))]:
        (P/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n')
    guard()
    print(out['design_sha256'],'hand checks passed, protected files unchanged')


if __name__=='__main__':
    run()
