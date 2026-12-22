"""Round 14. Immutable states; all dynamics are functions of local structure."""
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
RULES = ('S1b','P-M2','P-M3','B-2B')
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


def replace(t,side,rule):
    # A selected child cannot itself have changed its top bit.
    a,b = t[:2]
    x,y = t[side][:2]
    top = inner = ()
    if len(t)==3:
        bp,bc = t[2],t[side][2]
        top = (bp^bc^1,)
        dbl = int(bool(a and b))
        if rule=='P-M2':
            inner = (bp^dbl,)
        elif rule=='P-M3':
            top,inner = (bc,),(bp^bc^dbl,)
        else:
            inner = ((bp&bc)^dbl^side,)
    if side:
        if not y and bool(a)!=bool(x):
            return (((a,x)+inner,y) if not a else ((x,y)+inner,a))+top
        return ((a,y)+inner,x)+top
    if not x and bool(y)!=bool(b):
        return (b,(x,y)+inner)+top
    return (y,(x,b)+inner)+top


@lru_cache(65536)
def fold(t,rule,selected=False):
    if not t or terminal(t):
        return t,0
    side = choose(t)
    a,x = fold(t[0],rule,side==0)
    b,y = fold(t[1],rule,side==1)
    z = (a,b)+t[2:]
    return (z,x+y) if selected else (replace(z,side,rule),x+y+1)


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
    dirs = [root/'h1']+[P.parent/f'round{i}' for i in range(1,14)]
    dirs += [P.parent/f'round{i}_agy_blind' for i in range(1,14)]+[P.parent/'round13_analysis']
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


def consumes(t,rule):
    if rule!='B-2B':
        return False
    # Look down three consecutive unary ancestors, retaining the old top bit.
    for _ in range(3):
        if bool(t[0])==bool(t[1]):
            return False
        t=t[0] or t[1]
        if t[2]!=1:
            return False
    return terminal(t)


@lru_cache(65536)
def grow(t,rule,chain='',parent_bit=None):
    if not t:
        return t,ZERO
    bit = t[2:]
    if consumes(t,rule):
        return (BASE+(1,),BASE+(0,),t[2]),(0,0,1,0,0)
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
            assert rule!="B-2B"
            other = BASE+((1-k[2],) if bit else ())
            return (k,other)+bit,(0,0,1,0,0)
        return BASE+((bp^k[2],) if bit else ()),(0,1,0,0,0)
    if double:
        if terminal(b) and not terminal(a):
            # Only the old parent's bit and the old right K are written here.
            left,counts = grow(a,rule,'',bp)
            bk = b[2]
            return (left,TIP,bp^bk^1),counts[:3]+(counts[3]+1,counts[4]+1)
        if terminal(a):
            if terminal(b):
                left,counts = grow(a,rule,'',bp)
                return (left,b)+bit,counts
            right,counts = grow(b,rule,'',bp)
            return (a,right)+bit,counts
    l,x = grow(a,rule,directions[-2:],bp)
    r,y = grow(b,rule,directions[-2:],bp)
    return (l,r)+bit,tuple(i+j for i,j in zip(x,y))


def phase2(mid,rule,v,skip=False):
    blocked=skip or v=='freeze_inner'
    out,counts=mid,ZERO
    root_action=terminal(mid) or consumes(mid,rule)
    if v!='no_growth':
        full,all_counts=grow(mid,rule)
        if not blocked or root_action:
            out,counts=full,all_counts
    e,h,b,d,eligible=counts
    n0,k0=nk(mid)
    n,k=nk(out)
    assert min(n,k,n0,k0)>=1 and eligible==d
    assert n-n0==e-h+(-b if rule=='B-2B' else b)-d and k-k0==b-d
    assert n-n0-2*(k-k0)==e-h-(3 if rule=='B-2B' else 1)*b+d
    inner=sum(counts[:4])-int(root_action and v!='no_growth')
    assert inner>=0 and (not blocked or inner==0)
    return out,inner,counts[:4]+(0,0,eligible)


@lru_cache(32768)
def step(t,rule,v,skip=False):
    assert len(t)==3
    whole,total=fold(t,rule)
    assert nk(whole)==nk(t)
    if skip or v=='freeze_inner':
        mid=t if terminal(t) else replace(t,choose(t),rule)
        inside=0
    else:
        mid,inside=whole,total-int(not terminal(t))
    assert nk(mid)==nk(t)
    out,a,ed=phase2(mid,rule,v,skip)
    return out,inside+a,ed


def hand_check():
    from itertools import product
    for rule in RULES[:3]:
        for side,bp,bc in product(range(2),repeat=3):
            for x,y,sib in product((TIP,BASE+(0,),BASE+(1,)),repeat=3):
                child=(x,y,bc)
                t=(sib,child,bp) if side else (child,sib,bp)
                assert nk(replace(t,side,rule))==nk(t)
        if rule!='S1b':
            for d in (0,1):
                outs=set()
                for p,c in product((0,1),repeat=2):
                    tip=BASE+(c,)
                    peer=BASE+(0,) if d else ()
                    t=(tip,peer,p) if p else (peer,tip,p)
                    z=replace(t,choose(t),rule)
                    outs.add((z[2],z[p][2]))
                assert len(outs)==4
    table=[l.strip('|').split('|') for l in (P/'DESIGN.md').read_text().splitlines()
           if l.startswith(('|S1b','|P-M2','|P-M3')) and len(l.split('|'))==9]
    for rule in RULES:
        t=parse('(0..)')
        rows=[z for z in table if rule in z[0]]
        assert len(rows)==6
        for _,_,_,_,mid,out,_ in rows:
            assert encode(fold(t,rule)[0])==mid
            t=step(t,rule,'main')[0]
            assert encode(t)==out
    for q in '01':
        g=f'({q}.(1.(1.(1..))))'
        f=f'({q}(1..)(0..))'
        for j,(before,after) in enumerate([(f'(0.{g})',f'(0.{f})'),(g,f),(f'(0{g}(0..))',f'(1{f}.)')]):
            for v,skip in [('main',False),('main',True),('freeze_inner',False),('no_growth',False)]:
                z,a,ed=phase2(parse(before),'B-2B',v,skip)
                ok=v!='no_growth' and (j==1 or v=='main' and not skip)
                assert encode(z)==(after if ok else before)
                assert ed[:4]==(0,0,int(ok),int(ok and j==2))
                assert a==(0 if j==1 or not ok else 1+(j==2))
    print('3 x 216 pivots, 24 hand frames and 24 isolated checks passed')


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
        source = row['stateful']
        ctx = rule,'A',i,'main','base'
        path,counts = evolve(parse(source['base']),ctx,2048)
        info = a[i] = trace(ctx,path,counts,CHECKS)
        record_ring(rule,i,info,path)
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


RINGS={}
def record_ring(rule,i,info,path):
    if info['checkpoints']['2048']['classification']!='living_folded':
        return
    if not info['repeat']:
        RINGS[rule]['open'].append(i)
        return
    a,b,p=info['repeat']
    seq=tuple(map(encode,path[a:b]))
    start=seq.index(min(seq))
    key=seq[start:]+seq[:start]
    assert len(set(key))==p and path[a]==path[b]
    RINGS[rule]['closed'].setdefault(key,[]).append(i)


def extra_diagnostics(traces):
    with (P/'readings.csv').open() as f:
        cases512=[x for x in csv.DictReader(f) if x['queue']=='B' and x['delay']=='512']
    result={}
    for r,tr in traces.items():
        loops=[dict(period=len(k),members=v,sha256=hashlib.sha256(('\n'.join(k)+'\n').encode()).hexdigest())
               for k,v in RINGS[r]['closed'].items()]
        tail={}
        for i,x in tr['A'].items():
            if i.startswith('r') and not x['exploded']:
                n,k=[sum(zlib.decompress(base64.b64decode(x[f+'_series']))[-128:])/128 for f in 'NK']
                tail[i]=[n,k,n-2*k+1]
        mean=[sum(x)/len(x) for x in zip(*tail.values())]
        loss={}
        for mode in ('N','J'):
            cats={k:[] for k in ('missing_state','missing_read','merged','collision','unique')}
            incomplete=[]
            for i in tr['B']:
                rows=[x for x in cases512 if x['rule']==r and x['input_id']==i]
                states=Counter(x['state'] for x in rows)
                strings=modes(rows,mode)
                counts=Counter(strings)
                if '' in counts:incomplete.append(i)
                for row,z in zip(rows,strings):
                    x=row['state']
                    cat=('missing_state' if not x else 'missing_read' if not z else
                         'merged' if states[x]>1 else 'collision' if counts[z]>1 else 'unique')
                    cats[cat].append(i+'/'+row['history'])
            assert sum(map(len,cats.values()))==120
            loss[mode]=dict(ids=cats,counts={k:len(v) for k,v in cats.items()},incomplete=incomplete)
        result[r]=dict(cycles=loops,open=RINGS[r]['open'],tail_NKU=tail,mean_NKU=mean,loss=loss)
    base=result['S1b']['loss']['N']['ids']['collision']
    previous=load('../round13_analysis/diagnosis.json')['observations']['S1g']['B']['ids']['N']['collision']
    for item in result.values():
        for key,ids in [('S1b',base),('round13_S1g',previous)]:
            item['loss']['N'][key+'_destinations']={k:sorted(set(v)&set(ids)) for k,v in item['loss']['N']['ids'].items()}
    return result


def run():
    guard()
    hand_check()
    RINGS.update({r:dict(open=[],closed={}) for r in RULES})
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
    out = dict(mechanisms=extra_diagnostics(traces),death_rates=rates,design_sha256=digest(P/'DESIGN.md'),candidates=summary,frozen_references=reference,tail_K=tails)
    save('summary.json',out)
    extra = {r:followup(traces[r],details[r]) for r in RULES}
    for name,obj in [('trajectories_summary.json',traces),('diagnostics.json',dict(out,events=EVENTS,details=details,followup=extra,edits=LEDGER,exposure=EXPOSURE))]:
        (P/name).write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n')
    guard()
    print(out['design_sha256'],'hand checks passed, protected files unchanged')


if __name__=='__main__':
    run()
