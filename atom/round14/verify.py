"""Second local implementation. Does not import experiment or diagnostics."""
import csv
import hashlib
import json
import random
import zipfile
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

K = '(..)'
cache = lru_cache(maxsize=8192)


def load(name):
    return json.loads((P/name).read_text())


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def join(a,b,mark=''):
    return '('+mark+a+b+')'


def bit(t):
    return t[1] if t[1] in '01' else ''


def tips(t):
    return t.count('..)')


def is_tip(t):
    return t in ('(..)','(0..)','(1..)')


@cache
def split(t):
    if t=='.':
        return ()
    start = 1+len(bit(t))
    depth = 0
    for i in range(start,len(t)):
        c = t[i]
        depth += (c=='(')-(c==')')
        if not depth:
            return t[start:i+1],t[i+1:-1]
    raise ValueError(t)


@cache
def branches(t):
    if t=='.':
        return ()
    a,b = split(t)
    return (('',t),)+tuple((str(i)+p,z) for i,c in enumerate((a,b)) for p,z in branches(c))


def rotation(t,p,j):
    if p:
        c = list(split(t))
        c[int(p[0])] = rotation(c[int(p[0])],p[1:],j)
        return join(*c,bit(t))
    a,b = split(t)
    if j==0:
        x,y = split(a)
        return join(x,join(y,b,bit(t)),bit(a))
    x,y = split(b)
    return join(join(a,x,bit(t)),y,bit(b))


def flip(b):
    return {'0':'1','1':'0','':''}[b]


def first(t,r,blocked=False,force=None):
    tagged = True
    tree = dict(branches(t))
    targets = {}
    for p,z in tree.items():
        if not is_tip(z):
            order = '01' if bit(z)=='1' else '10'
            targets[p] = next(p+j for j in order if p+j in tree)
    if force is not None:
        targets[''] = force
    actions = set(targets)-set(targets.values())
    if blocked:
        actions &= {''}
    result = {}
    for p in reversed(tree):
        a,b = [result.get(p+i,'.') for i in '01']
        bp = bit(tree[p])
        if p not in actions:
            result[p] = join(a,b,bp)
            continue
        q = targets[p]
        right = q.endswith('1')
        bc = bit(tree[q])
        top = str(int(bp==bc)) if tagged else ''
        double = p+'0' in tree and p+'1' in tree
        inner = str((int(bp==bc=='1')+double+right)%2) if tagged else ''
        if r in ('P-M2','P-M3'):
            inner = str(int((bp=='1')!=double))
            if r=='P-M3':
                top = bc
                if bc=='1':
                    inner = flip(inner)
        x,y = (result.get(q+i,'.') for i in '01')
        if right:
            if y=='.' and a=='.' and x!='.':
                result[p] = join(join(a,x,inner),y,top)
            elif y==x=='.' and a!='.':
                result[p] = join(join(x,y,inner),a,top)
            else:
                result[p] = join(join(a,y,inner),x,top)
        elif x=='.' and ((b=='.') != (y=='.')):
            result[p] = join(b,join(x,y,inner),top)
        else:
            result[p] = join(y,join(x,b,inner),top)
    out = result['']
    assert out.count('(')==t.count('(') and tips(out)==tips(t)
    return out,len(actions-{''})


def second(out,r,variant,blocked):
    tagged = True
    initial=out
    edits,marks = {},{}
    eligible = 0
    if variant!='no_growth':
        mid = dict(branches(out))
        double = {p for p in mid if p+'0' in mid and p+'1' in mid}
        unary = {p for p,z in mid.items() if p not in double and not is_tip(z)}
        for p,z in mid.items():
            if not is_tip(z):
                continue
            k = bit(z)
            parent = p[:-1]
            other = join('.','.',flip(k))
            if p and parent in double:
                sibling = mid[parent+flip(p[-1])]
                if p[-1]=='1' and not is_tip(sibling):
                    eligible += 1
                    edits[p] = '.'
                    if tagged:
                        assert parent not in marks
                        marks[parent] = str(int(bit(mid[parent])==k))
                elif p[-1]=='0' and is_tip(sibling):
                    edits[p] = join('.',other,k)
            elif len(p)>=3 and all(p[:-i] in unary for i in (1,2,3)):
                bp = bit(mid[parent])
                bud = k+bp+bit(mid[p[:-2]])=='111'
                target = p[:-3] if bud and r=='B-2B' else parent
                assert target not in edits
                edits[target] = join(z,other,bit(mid[target])) if bud else join('.','.',str(int(bp!=k)))
            else:
                edits[p] = join('.',other,k)
        assert all(p[:k] not in edits for p in edits for k in range(len(p)))
        assert all(p in double and all(p[:i] not in edits for i in range(len(p)+1)) for p in marks)
        if blocked:
            edits={a:b for a,b in edits.items() if a==''}
            marks={}
            eligible=0
        result = {}
        for p in reversed(mid):
            result[p] = edits[p] if p in edits else join(result.get(p+'0','.'),result.get(p+'1','.'),marks.get(p,bit(mid[p])))
        out = result['']
    assert out.startswith('(') and tips(out)>=1
    if tagged:
        assert out.count('(')==out.count('0')+out.count('1')
    stats = Counter(z.count('(') for z in edits.values())
    changes = (stats[2],stats[1],stats[3],stats[0],0,0,eligible)
    E,H,B,D=changes[:4]
    deltaN=out.count('(')-initial.count('(')
    deltaK=tips(out)-tips(initial)
    assert deltaK==B-D and eligible==D
    if r=='B-2B':
        assert deltaN==E-H-B-D and deltaN-2*deltaK==E-H-3*B+D
    else:
        assert deltaN==E-H+B-D and deltaN-2*deltaK==E-H-B+D
    return out,len(set(edits)-{''}),changes


@cache
def advance(t,r,variant,skip=False):
    blocked = skip or variant=='freeze_inner'
    mid,a = first(t,r,blocked)
    out,b,edits = second(mid,r,variant,blocked)
    return out,a+b,edits


import math
from os.path import commonprefix
from itertools import combinations


def check_spec():
    from itertools import product
    for r in RULES[:3]:
        outputs={0:set(),1:set()}
        for direction,p,c in product('01',repeat=3):
            for x,y,z in product(('.','(0..)','(1..)'),repeat=3):
                child=join(x,y,c)
                t=join(z,child,p) if direction=='1' else join(child,z,p)
                mid,_=first(t,r,True,direction)
                outputs[int(z!='.')].add(bit(mid)+bit(split(mid)[int(flip(direction))]))
        if r!='S1b':
            assert all(len(o)==4 for o in outputs.values())
    table=[line.strip('|').split('|') for line in (P/'DESIGN.md').read_text().splitlines()
           if line.endswith(('|E|','|H010|','|H011|','|H101|')) and line.count('|')==8]
    for r in RULES:
        x='(0..)'
        checks=[z for z in table if r in z[0]]
        assert len(checks)==6
        for row in checks:
            mid,_=first(x,r)
            if len(row[2])==2:
                d=int(split(x)[1]!='.')
                assert row[2]==bit(x)+bit(split(x)[d])
                assert row[3]==bit(mid)+bit(split(mid)[1-d])
            assert mid==row[4]
            x,_,actions=advance(x,r,'main')
            assert x==row[5] and actions[int(row[6][0]=='H')]==1
    for q in '01':
        g='(1..)'
        for a in ['1','1',q]:
            g=join('.',g,a)
        bud=join('(1..)','(0..)',q)
        for v in ('main','freeze_inner','no_growth','skip'):
            for j,t in enumerate([g,join('.',g,'0'),join(g,'(0..)','0')]):
                z,internal,ed=second(t,'B-2B',v,v in ('skip','freeze_inner'))
                if v=='no_growth' or (j and v!='main'):
                    assert z==t and not any(ed) and internal==0
                else:
                    assert z==[bud,join('.',bud,'0'),join(bud,'.','1')][j]
                    assert ed==(0,0,1,int(j==2),0,0,int(j==2)) and internal==j
    return dict(pivots={'O':216,'M2':216,'M3':216},bijective=['M2','M3'],
                single_atom_frames=24,isolated_B2B=24,root_bud=True,delta_NKU_each_step=True)


@cache
def sig(s):
    return ''.join(str(int((z!='.') != (bit(s)=='1'))) for z in split(s))


def repeated(path):
    first = {}
    for i,z in enumerate(path):
        if z in first:
            return [first[z],i,i-first[z]]
        first[z] = i


@cache
def gaps(t):
    pos = -1
    stack = []
    found = {}
    for j,token in enumerate(t):
        if token in '01':
            continue
        if token=='(':
            stack.append([pos+1,t[j+1] if t[j+1] in '01' else ''])
            continue
        if token=='.':
            pos += 1
        else:
            lo,b,k = stack.pop()
            found[k] = (lo,pos,b)
        if stack and len(stack[-1])==2:
            stack[-1].append(pos)
    return found


from itertools import combinations
from os.path import commonprefix
import math

P = Path(__file__).resolve().parent
H = [format(i,'03b') for i in range(8)]

import zlib,base64
TIMES = (256,512,1024)
RULES = ('S1b','P-M2','P-M3','B-2B')
EVENTS = []
STATS = Counter()
OPPORTUNITIES = {r:{'A':{},'B':{}} for r in RULES}
MEASURED = {r:{'A':{},'B':{}} for r in RULES}


def check_inputs(rows):
    assert (P/'inputs.json').read_bytes()==(P.parent/'round11/inputs.json').read_bytes()
    assert len(rows)==36
    for row in rows:
        tagged = row['stateful']
        assert tagged['base']==row['base'].replace('(','(0')
        assert tagged['histories']=={h:z.replace('(','(0') for h,z in row['histories'].items()}
    assert [x['base'] for x in rows[:6]]==[K,join('.',K),join(K,'.'),join(K,K),join(join(K,'.'),'.'),join('.',join(K,'.'))]
    for x in rows[6:]:
        a = x['base']
        rng = random.Random(x['seed'])
        generated = '.'
        for n in range(x['m']):
            positions = [j for j,c in enumerate(generated) if c=='.']
            j = positions[rng.randrange(len(positions))]
            generated = generated[:j]+K+generated[j+1:]
        assert a==generated
        if x['m']==12:
            possible = [[p,j] for p,t in branches(a) for j,child in enumerate(split(t)) if child!='.']
            for comb in combinations(possible,3):
                endpoints = [u for p,j in comb for u in [p,p+str(j)]]
                if len(set(endpoints))==6:
                    break
            assert list(comb)==x['sites']
            for h in H:
                s = a
                for p,j in sorted((comb[i] for i,c in enumerate(h) if c=='1'),reverse=True):
                    s = rotation(s,p,j)
                assert s==x['histories'][h]


def exceeded(z):
    return z.count('(')>=128


def log(ctx,s,route,t):
    EVENTS.append((*ctx,route,t,s.count('('),tips(s)))


def runpath(ctx,start,n,route='natural',offset=0):
    r,_,_,v,_ = ctx
    s = start
    path,counts = [s],[0]
    tally = [0]*7
    record = route=='natural' and ctx[1] in ('A','B')
    for i in range(n):
        if exceeded(s):
            break
        s,k,edits = advance(s,r,v)
        if record:
            tally = [x+y for x,y in zip(tally,edits)]
        path.append(s)
        counts.append(k)
    if exceeded(s):
        log(ctx,s,route,offset+len(path)-1)
    if record:
        ex,ab,bu,di,pa,dk,count = tally
        OPPORTUNITIES[r][ctx[1]][ctx[2]+'/'+ctx[4]] = dict(eligible=count,deaths=di)
        MEASURED[r][ctx[1]][ctx[2]+'/'+ctx[4]] = dict(
            expand=ex,absorb=ab,bud=bu,death=di,new_parent_K=pa,fold_delta_K=dk)
        assert s.count('(')-start.count('(')==ex-ab+(-bu if r=='B-2B' else bu)-di
        assert tips(s)-tips(start)==dk+bu-di+pa
        STATS['natural_edit_ledgers'] += 1
    return path,counts


def check_trace(ctx,start,n,info):
    rule,queue,i,v,h = ctx
    path,counts = runpath(ctx,start,n)
    STATS['traces'] += 1
    rep = repeated(path)
    assert info['repeat']==rep and info['stop']==len(path)-1 and info['exploded']==exceeded(path[-1])
    unique = path[:rep[1]+1] if rep else path
    assert info['prefix_sha256']==hashlib.sha256(('\n'.join(unique)+'\n').encode()).hexdigest(),ctx
    for name,token in [('N','('),('K',K)]:
        values = [z.count(token) if name=='N' else tips(z) for z in path]
        assert [info[name+'_'+k] for k in ('init','min','max','end')]==[
                values[0],min(values),max(values),values[-1]]
        if queue!='B':
            assert zlib.decompress(base64.b64decode(info[name+'_series']))==bytes(values)
    for end,q in info['checkpoints'].items():
        stop = int(end)
        repeat = repeated(path[:stop+1])
        assert q['repeat']==repeat
        if stop>=len(path) or exceeded(path[stop]):
            label = 'runaway_explosion'
        elif repeat and repeat[2]<=16:
            label = 'frozen' if repeat[2]==1 else 'short_cycle'
        else:
            ok = True
            for j,u in enumerate((stop-128,stop-64)):
                inner = sum(c>0 for c in counts[u+1:u+65])
                change = sum(sig(path[t])!=sig(path[t+1]) for t in range(u,u+64))
                proof = None
                for t in range(u,u+61):
                    a = path[t]
                    for k in range(1,5):
                        a = advance(a,rule,v,k==1)[0]
                        if exceeded(a):
                            log(ctx,a,'skip@%d'%t,t+k)
                            break
                        if sig(a)!=sig(path[t+k]):
                            proof = [t,t+k]
                            break
                    if proof:
                        break
                assert q['halves'][j]==dict(inner=inner,surface=change,witness=proof)
                ok &= bool(proof and inner>=8 and change)
            label = 'living_folded' if ok else 'unresolved'
        assert q['classification']==label
    return path


def check_damage(ctx,path,d,n,edges=()):
    if len(path)<=384 or exceeded(path[384]):
        assert d['status']=='exploded_before_damage'
        return []
    t = path[384]
    sites = [(p,j) for p,z in branches(t) if len(p)>=3 for j,c in enumerate(split(z)) if c!='.']
    if not sites:
        assert d['status']=='no_target'
        return []
    old = [q for p,j in edges for q in (p,p+str(j))]
    def rank(z):
        p,j = z
        ds = [len(u)+len(v)-2*len(commonprefix([u,v])) for u in old for v in (p,p+str(j))]
        return -len(p),-min(ds or [0]),p,j
    p,j = min(sites,key=rank)
    a = rotation(t,p,j)
    assert d['target']==[p,j,len(p),-rank((p,j))[1]]
    dead = {k for k,v in gaps(a).items() if gaps(t)[k]!=v}
    assert sorted(dead)==d['endpoints'] and len(dead)==2
    hurt,_ = runpath(ctx,a,n,'damage',384)
    rep = repeated(hurt)
    assert d['repeat']==rep and len(d['curve'])==min(len(hurt),len(path)-384)
    STATS['damage_frames'] += len(d['curve'])
    for dt,(x,y) in enumerate(zip(hurt,path[384:])):
        l,r = gaps(x).copy(),gaps(y).copy()
        def dif():
            return max(len(l.items()-r.items()),len(r.items()-l.items()))
        num,den = dif(),max(len(l),len(r))
        for k in dead:
            l.pop(k,None)
            r.pop(k,None)
        out = dif()
        assert d['curve'][dt]==[num,den,out,int(sig(x)!=sig(y))]
        if dt in (16,64,128,256):
            assert d['spread_'+str(dt)]==num/den and d['outside_affected_'+str(dt)]==out
        if dt in (64,128,256):
            if exceeded(x) or exceeded(y) or num/den>0.5:
                label = 'chaotic_blender'
            elif rep and rep[1]<=dt and rep[2]<=16:
                label = 'collapsed'
            elif not num:
                label = 'self_healed'
            elif not out:
                label = 'dead_island'
            elif num/den<=0.35:
                label = 'true_localized'
            else:
                label = 'intermediate'
            assert d['class_'+str(dt)]==label+'_'+str(dt)
    explosion = len(hurt)-1 if exceeded(hurt[-1]) else None
    natural = len(path)-385 if exceeded(path[-1]) and len(path)-385<=n else None
    assert d['explosion_delta']==explosion and d['natural_explosion_delta']==natural
    assert d['status']==('ok' if explosion is None and natural is None else 'runaway_explosion')
    for j in (16,64,128,256):
        if len(d['curve'])<=j<=n:
            assert d['spread_'+str(j)] is None and d['outside_affected_'+str(j)] is None
            if j>=64:
                assert d['class_'+str(j)]=='chaotic_blender_'+str(j)
    assert d['peak_16']==max(x[0]/x[1] for x in d['curve'][:17])
    assert d['surface_steps']==sum(x[-1] for x in d['curve'])
    assert d['first_equal']==next((j for j,(x,y) in enumerate(zip(hurt,path[384:])) if x==y),None)
    return hurt


def check_read(ctx,path,t,obs):
    x = obs[ctx+(t,)]
    STATS['readings'] += 1
    at = 128 if ctx[1]=='C' else t
    if len(path)<=at or exceeded(path[at]):
        assert not any(x[k] for k in ('N','P0','P1','state'))
        assert x['status'] in ('exploded_before_delay','no_target')
        return
    state = path[at]
    assert x['state']==state
    bad = False
    if ctx[1]!='D':
        p = path[at+1:at+33]
        bad = len(p)!=32 or exceeded(p[-1])
        assert x['N']==('' if bad else ''.join(map(sig,p)))
    mark = '0'
    tip = join('.','.',mark)
    for j,z in enumerate((join(tip,state,mark),join(state,tip,mark))):
        label = 'P'+str(j)
        assert sig(z)=='11'
        p,_ = runpath(ctx,z,16,label+'@'+str(t),t)
        bad |= exceeded(p[-1])
        assert x[label]==('' if exceeded(p[-1]) else ''.join(map(sig,p[1:])))
    assert x['status']==('exploded_during_read' if bad else 'ok')


def check_groups(rule,i,g,obs):
    raw = {}
    for task,t in [('B',x) for x in TIMES]+[('C',512)]:
        q = g['clean'][str(t)] if task=='B' else g['injured']
        reads = [obs[rule,task,i,'main',h,t] for h in H]
        states=[x['state'] for x in reads]
        assert q['state_distinct']==(len(set(states)) if all(states) else None)
        for mode in ('N','P0','P1','J'):
            def code(x):
                s = x['P0']+x['P1'] if mode=='J' else x[mode]
                return int(s,2) if len(s)==(32 if mode in ('P0','P1') else 64) else None
            vals = list(map(code,reads))
            raw[task,t,mode] = vals
            if None in vals:
                assert q[mode] is None
                continue
            weights = [bin(a^b).count('1') for a,b in combinations(vals,2)]
            assert q[mode]['distinct_8']==len(set(vals)) and q[mode]['bits']==math.log2(len(set(vals)))
            assert q[mode]['hamming_sum']==sum(weights) and q[mode]['nonzero_pairs']==28-weights.count(0)
            if mode=='J':
                masks = [(v>>32)^(v&0xffffffff) for v in vals]
                assert q['interaction']['weights']==[bin(a^b).count('1') for a,b in combinations(masks,2)]
    for mode in ('N','P0','P1','J'):
        before = raw['B',512,mode]
        after = raw['C',512,mode]
        v = g['identity'][mode]
        unique = same = 0
        credit = Fraction()
        for j,x in enumerate(after):
            same += x is not None and x==before[j]
            match=v['matches'][j]
            assert match['own']==(bin(x^before[j]).count('1') if x is not None and before[j] is not None else None)
            if x is None or None in before:
                assert match['nearest']==[] and not match['unique'] and match['credit']=='0'
                continue
            dist = [bin(x^y).count('1') for y in before]
            nearest = [h for h,d in zip(H,dist) if d==min(dist)]
            assert nearest==match['nearest'] and match['minimum']==min(dist)
            assert match['unique']==(nearest==[H[j]]) and Fraction(match['credit'])==Fraction(int(H[j] in nearest),len(nearest))
            unique += nearest==[H[j]]
            credit += Fraction(int(H[j] in nearest),len(nearest))
        assert v['clean_unique']==(sum(before.count(x)==1 for x in before) if None not in before else 0)
        assert unique==v['strict'] and v['same']==same and float(credit)==v['fractional']


LIVE={}
def replay(rule,rows,tr,detail,obs):
    LIVE[rule]={}
    for row in rows:
        i = row['id']
        ctx = (rule,'A',i,'main','base')
        row = dict(row,**row['stateful'])
        path = check_trace(ctx,row['base'],2048,tr['A'][i])
        if tr['A'][i]['checkpoints']['2048']['classification']=='living_folded':
            LIVE[rule][i]=path
        assert (i in detail['A_damage'])==(row['m']==12 or
                (i.startswith('s') and tr['A'][i]['checkpoints']['384']['classification']=='living_folded'))
        if i in detail['A_damage']:
            check_damage(ctx,path,detail['A_damage'][i],256)
        if row['m']!=12:
            continue
        g = detail['groups'][i]
        for h in H:
            ctx = (rule,'B',i,'main',h)
            p = check_trace(ctx,row['histories'][h],1056,tr['B'][i][h])
            for t in TIMES:
                check_read(ctx,p,t,obs)
            ctx = (rule,'C',i,'main',h)
            w = check_damage(ctx,p,g['damage'][h],128,row['sites'])
            if w and not exceeded(w[-1]):
                w.extend(runpath(ctx,w[-1],32,'natural_read',512)[0][1:])
            check_read(ctx,w,512,obs)
        check_groups(rule,i,g,obs)
        for v in ('main','freeze_inner','no_growth'):
            for h in H[:2]:
                ctx = rule,'D',i,v,h
                if v=='main':
                    x,y = obs[ctx+(512,)],obs[rule,'B',i,v,h,512]
                    assert all(x[k]==y[k] for k in ['state','P0','P1'])
                    STATS['readings'] += 1
                else:
                    z = tr['D'][i][v][h]
                    p = check_trace(ctx,row['histories'][h],512,z)
                    if h=='000':
                        check_damage(ctx,p,z['damage'],64)
                    check_read(ctx,p,512,obs)
            strings = [obs[rule,'D',i,v,h,512][k] for h in H[:2] for k in ('P0','P1')]
            weight = sum(bits.count('1')%2 for bits in zip(*strings)) if all(strings) else None
            assert detail['D_pairs'][i][v]['C']==weight


def baseline(rule,tr,dd,s,extra,events):
    old = P.parent/'round11'
    def subset(folder,name):
        with (folder/name).open() as file:
            return [x for x in csv.DictReader(file) if x['rule']==rule]
    def select(ev):
        return [x for x in ev if x['rule']==rule]
    checks = {}
    def compare(key,x,y):
        assert x==y,key
        checks[key] = True
    compare('inputs',load('inputs.json'),load(old/'inputs.json'))
    for name in ('cases.csv','readings.csv'):
        compare(name,subset(P,name),subset(old,name))
    prior = load(old/'diagnostics.json')
    prev = load(old/'trajectories_summary.json')[rule]
    for k in tr:
        compare('trajectories_'+k,tr[k],prev[k])
    compare('trajectories_full',tr,prev)
    for k in dd:
        compare('details_'+k,dd[k],prior['details'][rule][k])
    compare('details_full',dd,prior['details'][rule])
    compare('followup',extra,prior['followup'][rule])
    compare('events',select(events),select(prior['events']))
    stats = load(old/'summary.json')['candidates'][rule]
    for k in s:
        compare('summary_'+k,s[k],stats[k])
    compare('summary_full',s,stats)
    compare('diagnostics_summary',s,prior['candidates'][rule])
    compare('edits',MEASURED[rule],prior['edits'][rule])
    assert [(s['C']['identity'][m]['strict'],s['C']['identity'][m]['same']) for m in ('N','J')]==[(60,105),(73,109)]
    return dict(equal=all(checks.values()),checks=checks,cases=len(subset(P,'cases.csv')),
                readings=len(subset(P,'readings.csv')),events=select(events),identity={m:s['C']['identity'][m]
                for m in ('N','J')},unrepeated=s['A']['unrepeated_random'],verdicts=s['verdicts'])


def verdicts(rule,tr,details,sm,benchmark):
    a,b,d = tr['A'],tr['B'],tr['D']
    for t in ('384','512','1024','2048'):
        assert Counter(y['checkpoints'][t]['classification'] for y in a.values())==sm['A']['classes'][t]
    seeds = [y for k,y in a.items() if k in ['s00','s01','s02','s04','s05'] and
             y['stop']==2048 and not y['exploded'] and y['K_max']>=3 and y['K_end']>=2]
    t1 = 'FAIL' if not seeds else 'PASS' if any(y['checkpoints']['2048']['classification']=='living_folded'
                                               for y in seeds) else 'PARTIAL'
    unseen = [i for i,x in a.items() if i.startswith('r') and not x['exploded'] and not x['repeat']]
    assert unseen==sm['A']['unrepeated_random']
    explosions = sum(x['exploded'] for x in a.values())
    b_count = sum(x['exploded'] for y in b.values() for x in y.values())
    assert explosions==len(sm['A']['exploded']) and b_count==len(sm['B']['exploded'])
    if explosions or b_count>5:
        t2 = 'FAIL'
    elif len(unseen)>benchmark and not b_count:
        t2 = 'PASS'
    else:
        t2 = 'PARTIAL'
    groups = list(details['groups'].values())
    for t in (*map(str,TIMES),'hurt'):
        items=[g['injured'] if t=='hurt' else g['clean'][t] for g in groups]
        agg=sm['C']['phase'] if t=='hurt' else sm['B']['readings'][t]
        assert agg['state_distinct']==sum(z['state_distinct'] or 0 for z in items)/15
        for channel in ('N','P0','P1','J'):
            rows=[z[channel] for z in items if z[channel]]
            vals=[z['distinct_8'] for z in rows]
            assert agg[channel]==dict(valid=len(rows),distinct_total=sum(vals),mean_distinct=sum(vals)/15,
                mean_log2=sum(math.log2(v) for v in vals)/15,nonzero_pairs=sum(z['nonzero_pairs'] for z in rows)/15,
                mean_hamming=sum(z['hamming_sum'] for z in rows)/420,all_eight=vals.count(8),
                complete_mean=sum(vals)/len(vals) if vals else None)
        weights=[w for z in items if z['interaction'] for w in z['interaction']['weights']]
        assert agg['C_positive_total']==len(weights)-weights.count(0)
        assert agg['C_positive']==agg['C_positive_total']/15 and agg['C_mean']==sum(weights)/420
    flags=[]
    for i,g in details['groups'].items():
        healed=sum(z.get('class_128')=='self_healed_128' for z in g['damage'].values())
        for mode in ('N','P0','P1','J'):
            if (g['injured'][mode] or {}).get('distinct_8')==1:
                flags.append(dict(id=i,mode=mode,healed=healed,amnesia=healed==8,
                    new_collapse=(g['clean']['512'][mode] or {}).get('distinct_8',0)>1))
    assert flags==sm['C']['flags']
    assert sm['C']['amnesia']==any(z['amnesia'] and z['mode'] in ('N','J') for z in flags)
    t3 = 'PASS'
    for m in ('N','J'):
        amnesia = False
        for g in groups:
            if g['injured'][m] and g['injured'][m]['distinct_8']==1 and all(
                    x.get('class_128')=='self_healed_128' for x in g['damage'].values()):
                amnesia = True
        identity = sm['C']['identity'][m]
        for k in ('same','strict','clean_unique'):
            assert identity[k]==sum(g['identity'][m][k] for g in groups)
        assert identity['strict_rate']==identity['strict']/120
        for t in map(str,TIMES):
            num = sum((g['clean'][t][m] or {}).get('distinct_8',0) for g in groups)
            assert sm['B']['readings'][t][m]['mean_distinct']==num/15
        orig = sm['B']['readings']['512'][m]['distinct_total']
        after = sum((g['injured'][m] or {}).get('distinct_8',0) for g in groups)
        assert after/15==sm['C']['phase'][m]['mean_distinct']
        if amnesia or identity['strict']<54:
            t3 = 'FAIL'
        elif t3=='PASS' and (identity['strict']<72 or after<60 or 10*after<9*orig):
            t3 = 'PARTIAL'
    margins = []
    for k in ('C_hit','living','live_local'):
        nums = []
        for v in ('main','freeze_inner','no_growth'):
            hits = []
            for i in b:
                obj = a[i] if v=='main' else d[i][v]['000']
                damage = details['A_damage'][i] if v=='main' else obj['damage']
                active = obj['checkpoints']['512']['classification']=='living_folded'
                yes = {'C_hit':bool(details['D_pairs'][i][v]['C']),'living':active,
                       'live_local':active and damage.get('class_64')=='true_localized_64'}[k]
                if yes:
                    hits.append(i)
            assert sm['D'][k]['ids'][v]==hits and sm['D'][k]['counts'][v]==len(hits)
            nums.append(len(hits))
        margins.append(nums[0]-max(nums[1:]))
        assert sm['D'][k]['margin']==margins[-1]
    t4 = 'PASS' if max(margins)>=2 else 'PARTIAL' if max(margins)==1 else 'FAIL'
    assert sm['verdicts']==dict(seed=t1,stability=t2,memory=t3,ablation=t4)


def check_followup(r,tr,detail,stats,extra,obs):
    live = extra['A_living_at_512']
    for i,z in tr['A'].items():
        c = z['checkpoints']
        assert (i in live)==(c['512']['classification']=='living_folded')
        if i in live:
            assert live[i]['repeat']==z['repeat']
            for t in ('1024','2048'):
                assert live[i]['at_'+t]==c[t]['classification']
            late = z['stop'] if z['exploded'] else None
            if z['repeat'] and z['repeat'][2]<=16:
                late = z['repeat'][1]
            assert live[i]['late_failure']==late
    for t in ('64','128','256'):
        assert Counter(z.get('class_'+t,z['status']) for k,z in detail['A_damage'].items()
                       if k in tr['B'])==stats['A']['damage'][t]
    strata = extra['C_by_damage']
    assert {k:z['n'] for k,z in strata.items()}==stats['C']['damage']
    assert sum(z['n'] for z in strata.values())==120
    for label,z in strata.items():
        ids = [(i,h) for i,g in detail['groups'].items() for h,x in g['damage'].items()
               if x.get('class_128',x['status'])==label]
        assert len(ids)==z['n'] and ids==list(map(tuple,z['members']))
        for m in ('N','P0','P1','J'):
            strict = same = 0
            credit = Fraction()
            def value(i,h,q):
                a = obs[r,q,i,'main',h,512]
                return a[m] if m!='J' else (a['P0']+a['P1'] if a['P0'] and a['P1'] else '')
            for i,h in ids:
                refer = {j:value(i,j,'B') for j in H}
                hit = value(i,h,'C')
                same += bool(hit and hit==refer[h])
                if hit and all(refer.values()):
                    ds = {j:sum(a!=b for a,b in zip(hit,x)) for j,x in refer.items()}
                    best = {j for j,x in ds.items() if x==min(ds.values())}
                    strict += best=={h}
                    credit += Fraction(int(h in best),len(best))
            assert z[m]==dict(strict=strict,strict_rate=strict/len(ids),same=same,
                             fractional_rate=float(credit/len(ids)))


def confirm_mechanisms(r,obs,data,tr):
    rings={};unresolved=[]
    for i,path in LIVE[r].items():
        hit=repeated(path)
        if not hit:
            unresolved.append(i)
            continue
        a,b,p=hit
        # Membership by exact unordered state sets, then check the ordered digest.
        seq=path[a:b]
        key=frozenset(seq)
        assert len(key)==p and path[b]==path[a]
        j=seq.index(min(key))
        h=hashlib.sha256(('\n'.join(seq[j:]+seq[:j])+'\n').encode()).hexdigest()
        rec=rings.setdefault(key,dict(period=p,members=[],sha256=h))
        assert h==rec['sha256']
        rec['members'].append(i)
    m=data[r]
    assert list(rings.values())==m['cycles'] and unresolved==m['open']
    tail={}
    for i,z in tr['A'].items():
        if i[0]=='r' and not z['exploded']:
            n,k=[zlib.decompress(base64.b64decode(z[t+'_series']))[1921:] for t in 'NK']
            tail[i]=[sum(n)/128,sum(k)/128,sum(x-2*y+1 for x,y in zip(n,k))/128]
    assert tail==m['tail_NKU'] and m['mean_NKU']==[sum(x)/len(x) for x in zip(*tail.values())]
    for channel in ['N','J']:
        result=m['loss'][channel]
        ids={k:[] for k in ('missing_state','missing_read','merged','collision','unique')}
        partial=[]
        for i in tr['B']:
            rows=[obs[r,'B',i,'main',h,512] for h in H]
            states=[x['state'] for x in rows]
            vals=[x['N'] if channel=='N' else x['P0']+x['P1'] for x in rows]
            if any(len(z)!=64 for z in vals):partial.append(i)
            for j,h in enumerate(H):
                if not states[j]:cat='missing_state'
                elif len(vals[j])!=64:cat='missing_read'
                elif states.count(states[j])>1:cat='merged'
                elif vals.count(vals[j])>1:cat='collision'
                else:cat='unique'
                ids[cat].append(i+'/'+h)
        assert ids==result['ids'] and partial==result['incomplete']
        assert result['counts']=={k:len(a) for k,a in ids.items()}
        if channel=='N':
            for tag,ref in [('S1b',data['S1b']['loss']['N']['ids']['collision']),
                            ('round13_S1g',load('../round13_analysis/diagnosis.json')['observations']['S1g']['B']['ids']['N']['collision'])]:
                assert result[tag+'_destinations']=={k:sorted(v for v in a if v in ref) for k,a in ids.items()}


def verify():
    if not __debug__:
        raise RuntimeError('Run without -O')
    assert sha(P/'DESIGN.md')==(P/'design.sha256').read_text().split()[0]
    preflight = check_spec()
    rows = load('inputs.json')
    check_inputs(rows)
    traces,diag,summ = map(load,['trajectories_summary.json','diagnostics.json','summary.json'])
    assert all(diag[k]==v for k,v in summ.items())
    assert summ['design_sha256']==sha(P/'DESIGN.md')
    old_table = load('../round7/summary.json')['table']
    g = load('../round11/summary.json')['candidates']['G2b']
    refs = summ['frozen_references']
    assert refs['G2b']==dict(source='atom/round11/summary.json',identity=g['C']['identity'],unrepeated_random=g['A']['unrepeated_random'])
    for r in ('R110_64','R110_128'):
        assert refs[r]==dict(source='atom/round7/summary.json',identity=old_table[r]['identity'])
    with (P/'cases.csv').open() as f:
        cases = list(csv.reader(f))[1:]
    with (P/'readings.csv').open() as f:
        readings = list(csv.DictReader(f))
    obs = {(x['rule'],x['queue'],x['input_id'],x['variant'],x['history'],int(x['delay'])):x for x in readings}
    assert Counter(x[0] for x in cases)=={r:606 for r in RULES}
    assert len(cases)==len(set(map(tuple,cases)))==2424 and len(obs)==len(readings)==2280
    assert [x for x in cases if x[1]!='A']==[list(x.values())[:7] for x in readings]
    assert [x for x in cases if x[1]=='A']==[[rule,'A',row['id'],'main','base','0','2048'] for rule in RULES for row in rows]
    baseline_n = len(g['A']['unrepeated_random'])
    assert baseline_n==3
    for rule in RULES:
        replay(rule,rows,traces[rule],diag['details'][rule],obs)
        confirm_mechanisms(rule,obs,summ['mechanisms'],traces[rule])
        verdicts(rule,traces[rule],diag['details'][rule],summ['candidates'][rule],baseline_n)
        check_followup(rule,traces[rule],diag['details'][rule],summ['candidates'][rule],diag['followup'][rule],obs)
        assert MEASURED[rule]==diag['edits'][rule]
        assert OPPORTUNITIES[rule]==diag['exposure'][rule]
        for q,items in OPPORTUNITIES[rule].items():
            e = sum(x['eligible'] for x in items.values())
            d = sum(x['deaths'] for x in items.values())
            assert summ['death_rates'][rule][q]==dict(eligible=e,deaths=d,rate=d/e if e else None)
        means = {i:sum(zlib.decompress(base64.b64decode(v['K_series']))[1921:2049])/128
                 for i,v in traces[rule]['A'].items() if i.startswith('r') and not v['exploded']}
        assert summ['tail_K'][rule]==dict(paths=means,count=len(means),mean=sum(means.values())/len(means) if means else None)
        print(rule,'independent bracket replay and verdicts passed',flush=True)
    efields = ('rule','queue','input_id','variant','history','route','time','N','K')
    for rule in RULES:
        assert summ['candidates'][rule]['events']==Counter(x[1]+'/'+x[5] for x in EVENTS if x[0]==rule)
    assert sorted(EVENTS)==sorted(tuple(x[k] for k in efields) for x in diag['events'])
    result = dict(status='passed',independent_reviewer=False,design_sha256=sha(P/'DESIGN.md'),
                  implementation='bracket strings, path-indexed simultaneous substitutions',
                  cases=len(cases),events=len(EVENTS),**STATS)
    result['preflight']=preflight
    for r in ('S1b',):
        result['round11_'+r] = baseline(r,traces[r],diag['details'][r],summ['candidates'][r],diag['followup'][r],diag['events'])
    result.update(mechanism_checks=True,zero_initial_bits=True,damage_includes_bits=True)
    result.update(nonempty_invariant=True,disjoint_stage2=True,edit_ledgers_match=True)
    root = P.parents[1]
    files = list(root.glob('*.md'))+[root/'atom/README.md']
    folders = [root/'h1',root/'atom/round13_analysis']
    folders.extend(root/f'atom/round{i}' for i in range(1,14))
    folders.extend(root/f'atom/round{i}_agy_blind' for i in range(1,14))
    for folder in folders:
        assert folder.is_dir() and not folder.is_symlink()
        files.extend(p for p in folder.rglob('*') if p.is_file())
    after = {str(f.relative_to(root)):sha(f) for f in files}
    (P/'protected-after.json').write_text(json.dumps(after,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    assert (P/'protected-before.json').read_bytes()==(P/'protected-after.json').read_bytes()
    assert load('protected-before.json')==load('protected-after.json')=={str(f.relative_to(root)):sha(f) for f in files}
    result.update(protected_unchanged=True,protected_files=len(files),
                  protected_rounds=13,protected_blind_rounds=13,analysis_protected=True,opportunity_counts_match=True)
    with zipfile.ZipFile(P/'AGY-blind.zip') as z:
        assert sorted(z.namelist())==['DESIGN.md','REVIEW.md','cases.csv','inputs.json']
        assert z.testzip() is None and all(z.read(f)==(P/f).read_bytes() for f in z.namelist())
        result.update(blind_files=z.namelist(),blind_sha256=sha(P/'AGY-blind.zip'))
    result['hashes'] = {f.name:sha(f) for f in sorted(P.iterdir()) if f.is_file() and f.name not in ('verification.json',)}
    (P/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(STATS,'matched round 11, protected files',len(files))


if __name__=='__main__':
    verify()
