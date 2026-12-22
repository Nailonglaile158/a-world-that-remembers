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


def join(a,b):
    return '('+a+b+')'


@cache
def split(t):
    if t=='.':
        return ()
    depth = 0
    for i,c in enumerate(t[1:],1):
        depth += (c=='(')-(c==')')
        if not depth:
            return t[1:i+1],t[i+1:-1]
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
        return join(*c)
    a,b = split(t)
    if j==0:
        x,y = split(a)
        return join(x,join(y,b))
    x,y = split(b)
    return join(join(a,x),y)


def change_tree(t,blocked,grow,depth):
    tree = dict(branches(t))
    targets = {p:p+('1' if p+'1' in tree else '0') for p in tree if tree[p]!=K}
    actions = set(targets)-set(targets.values())
    if blocked:
        actions &= {''}
    result = {}
    for p in reversed(tree):
        a,b = [result.get(p+i,'.') for i in '01']
        y = join(a,b)
        if p in actions:
            if targets[p]==p+'1':
                u,v = split(b)
                if v=='.' and a=='.' and u!='.':
                    y = join(join(a,u),v)
                elif v==u=='.' and a!='.':
                    y = join(b,a)
                else:
                    y = join(join(a,v),u)
            else:
                u,v = split(a)
                y = join('.',a) if u=='.' and v!='.' else join(v,join(u,'.'))
        result[p] = y
    out = result['']
    assert out.count('(')==t.count('(') and out.count(K)==t.count(K)
    add,drop = set(),set()
    if grow:
        tmp = dict(branches(out))
        singles = {p for p,z in tmp.items() if '.' in split(z) and z!=K}
        for p,z in tmp.items():
            if z!=K:
                continue
            if len(p)>=depth and all(p[:-i] in singles for i in range(1,depth+1)):
                if not blocked:
                    drop.add(p[:-1])
            elif not blocked or p=='':
                add.add(p)
        result.clear()
        for p in reversed(tmp):
            result[p] = (K if p in drop else join('.',K) if p in add else
                         join(result.get(p+'0','.'),result.get(p+'1','.')))
        out = result['']
    return out,(len(actions-{''})+len(add-{''})+len(drop),int('' in actions)+int('' in add),
                0,len(add-{''}),len(drop),int('' in add),0)



@cache
def advance(s,v,rule,skip=False):
    out,c = change_tree(s,skip or v=='freeze_inner',v!='no_growth',2 if rule=='G2a' else 3)
    if v=='flatten' and out.count('(')<128:
        out = K
    return out,c


@cache
def sig(s):
    return ''.join(str(int(z!='.')) for z in split(s))


@cache
def stats(s):
    n = s.count('(')
    return n,2*n+1,2*n,min(n+1,3),max(len(p)+1 for p,z in branches(s)),2*n+1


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
    for token in t:
        if token=='(':
            stack.append([pos+1])
            continue
        if token=='.':
            pos += 1
        else:
            lo,k = stack.pop()
            found[k] = (lo,pos)
        if stack and len(stack[-1])==1:
            stack[-1].append(pos)
    return found


from itertools import combinations
from os.path import commonprefix
import math

P = Path(__file__).resolve().parent
H = [format(i,'03b') for i in range(8)]
TIMES = (128,256,512,1024)
SYSTEMS = ['G2a','G2b','R110_64','R110_128','R30_64','R30_128']
TABLE = {'R110':'01110110','R30':'01111000'}  # index 000 through 111


def flip(s,j):
    return s[:j]+str(1-int(s[j]))+s[j+1:]


def cell_step(s,rule):
    lookup = TABLE[rule.split('_')[0]]
    a = s[-1]+s+s[0]
    return ''.join(lookup[int(a[i:i+3],2)] for i in range(len(s)))


def over(s):
    return s.count('(')>=128


def observe(s):
    return sig(s) if s[0]=='(' else s[:2]


def runpath(s,r,n):
    path,inners = [s],[0]
    for _ in range(n):
        if over(s):
            break
        if r.startswith('G'):
            s,c = advance(s,'main',r)
            inners.append(c[0])
        else:
            s = cell_step(s,r)
        path.append(s)
    return path,inners


def verify_inputs(rows):
    assert len(rows)==126
    old = {x['id']:x['a'] for x in load('../round6/inputs.json')}
    for x in rows:
        a = x['base']
        if a[0]=='(':
            assert old[x['id']]==a
            if a.count('(')!=12:
                assert not x['cohort']
                continue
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
        else:
            n = int(x['system'].split('_')[1])
            rng = random.Random(x['seed'])
            assert a==''.join(rng.choice('01') for _ in range(n))
            for h in H:
                assert [j for j,c in enumerate(x['histories'][h]) if c!=a[j]]==[
                    i*n//3 for i,bit in enumerate(h) if bit=='1']
        assert x['cohort'] and len(set(x['histories'].values()))==8


def check_base(row,x,prior):
    rule = row['system']
    path,inner = runpath(row['base'],rule,2048)
    assert x['stop']==len(path)-1
    assert all(path[int(k)]==v for k,v in x['snapshots'].items())
    for k,q in x['checkpoints'].items():
        h = int(k)
        rep = repeated(path[:h+1])
        assert rep==q['repeat']
        if len(path)<=h or over(path[h]):
            status = 'runaway_explosion'
        elif rep and rep[2]<=16:
            status = 'frozen' if rep[2]==1 else 'short_cycle'
        elif rule.startswith('R'):
            status = 'long_cycle' if rep else 'unrepeated'
        else:
            ok = True
            for j,start in enumerate((h-128,h-64)):
                proof = None
                for t in range(start,start+61):
                    a = path[t]
                    for u in range(t+1,t+5):
                        a = advance(a,'main',rule,u==t+1)[0]
                        if over(a):
                            break
                        if sig(a)!=sig(path[u]):
                            proof = [t,u]
                            break
                    if proof:
                        break
                count = sum(bool(i) for i in inner[start+1:start+65])
                changes = sum(sig(path[t])!=sig(path[t+1]) for t in range(start,start+64))
                assert q['halves'][j]==dict(inner=count,surface=changes,witness=proof)
                ok &= bool(count>=8 and changes and proof)
            status = 'living_folded' if ok else 'unresolved'
        assert q['classification']==status
        if rule.startswith('G') and h==512:
            old = prior[x['id']]
            assert status==old['classification'] and rep==old['repeat']
            assert [u['witness'] for u in q.get('halves',[])]==old['witness'] or status=='short_cycle'
    check_damage(rule,path,x['damage'],256,[])


def check_damage(rule,path,d,n,edges):
    t = path[384]
    if t[0]=='(':
        sites = [(p,j) for p,z in branches(t) if len(p)>=3 for j,c in enumerate(split(z)) if c!='.']
        if not sites:
            assert d['status']=='no_target'
            return []
        old = [q for p,j in edges for q in (p,p+str(j))]
        def rank(z):
            p,j = z
            dis = [len(u)+len(v)-2*len(commonprefix([u,v])) for u in old for v in (p,p+str(j))]
            return (-len(p),-min(dis or [0]),p,j)
        p,j = min(sites,key=rank)
        a = rotation(t,p,j)
        assert d['target']==[p,j,len(p),-rank((p,j))[1]]
        dead = {k for k,v in gaps(a).items() if gaps(t)[k]!=v}
        assert len(dead)==2
    else:
        dead = {len(t)//2}
        a = flip(t,len(t)//2)
    assert d['wounded_start']==a and sorted(dead)==d['endpoints']
    hurt,_ = runpath(a,rule,n)
    rep = repeated(hurt)
    assert d['repeat']==rep and len(d['curve'])==len(hurt)==n+1
    for delta,b in enumerate(hurt):
        u = path[384+delta]
        if b[0]=='(':
            left,right = gaps(u).copy(),gaps(b).copy()
            def unmatched():
                return max(len(left.items()-right.items()),len(right.items()-left.items()))
            num,den = unmatched(),max(len(left),len(right))
            for pos in dead:
                left.pop(pos,None)
                right.pop(pos,None)
            outside = unmatched()
        else:
            changed = {k for k in range(len(u)) if u[k]!=b[k]}
            num,den,outside = len(changed),len(u),len(changed-dead)
        q = Fraction(num,den)
        assert d['curve'][delta]==dict(diff=num,den=den,spread=float(q),outside_affected=outside,
                                       surface_diff=int(observe(u)!=observe(b)))
        if delta in (64,128,256):
            if q>Fraction(1,2):
                label = 'chaotic_blender'
            elif rep and rep[1]<=delta and rep[2]<=16:
                label = 'collapsed'
            elif not q:
                label = 'self_healed'
            elif not outside:
                label = 'dead_island'
            elif q<=Fraction(7,20):
                label = 'true_localized'
            else:
                label = 'intermediate'
            assert d['class_'+str(delta)]==label+'_'+str(delta)
    assert d['peak_16']==max(x['spread'] for x in d['curve'][:17])
    return hurt


def check_read(path,rule,t,x):
    if len(path)<=t or over(path[t]):
        assert x['status']=='exploded_before_delay' and not any(x[k] for k in ['N','P0','P1'])
        assert json.loads(x['events'])==[['base',len(path)-1,path[-1].count('(')]]
        return
    s = path[t]
    assert s==x['state'] and x['status']=='ok'
    assert x['N']==''.join(map(observe,path[t+1:t+33])) and len(x['N'])==64
    for j in range(2):
        a = (join(s,K) if j else join(K,s)) if s[0]=='(' else flip(s,j)
        states,_ = runpath(a,rule,16)
        assert x['P'+str(j)]==''.join(map(observe,states[1:])) and len(states)==17


def check_numbers(group,obs):
    for task,t in [('clean',x) for x in TIMES]+[('injured',512)]:
        q = group['clean'][str(t)] if task=='clean' else group['injured']
        readings = [obs[group['id'],task,h,t] for h in H]
        for mode in ('N','P0','P1','J'):
            def val(x):
                return x[mode] if mode!='J' else x['P0']+x['P1']
            codes = list(map(val,readings))
            if not all(codes):
                assert q[mode] is None
                continue
            y = q[mode]
            assert y['distinct_8']==len(set(codes))
            vals = [int(z,2) for z in codes]
            weights = [bin(a^b).count('1') for a,b in combinations(vals,2)]
            assert sum(weights)==y['hamming_sum'] and 28-weights.count(0)==y['nonzero_pairs']
            if mode=='J':
                mask = (1<<32)-1
                xor = [(v>>32)^(v&mask) for v in vals]
                assert q['interaction']['weights']==[bin(a^b).count('1') for a,b in combinations(xor,2)]
            if task=='injured':
                targets = [int(val(obs[group['id'],'clean',h,512]),2) for h in H]
                total = 0
                credit = Fraction()
                truth = group['identity'][mode]
                for i,a in enumerate(vals):
                    weights = [bin(a^b).count('1') for b in targets]
                    best = [j for j,w in enumerate(weights) if w==min(weights)]
                    assert truth['matches'][i]['nearest']==[H[j] for j in best]
                    total += best==[i]
                    credit += Fraction(int(i in best),len(best))
                assert truth['strict']==total and truth['fractional']==float(credit)


def audit_summary(s,d):
    for k in s:
        assert s[k]==d[k]
    for system in SYSTEMS:
        g = s['table'][system]
        q = [x for x in d['groups'] if x['system']==system]
        bases = [x for x in d['long_runs'] if x['system']==system]
        assert len(q)==15 and len(bases)==(33 if system.startswith('G') else 15)
        for h in ['384','512','1024','2048']:
            assert g['survival'][h]['classes']==Counter(x['checkpoints'][h]['classification'] for x in bases)
        for t in map(str,TIMES):
            for m in ['N','P0','P1','J']:
                scores = [(x['clean'][t][m] or {}).get('distinct_8',0) for x in q]
                cell = g['memory'][t][m]
                assert sum(scores)/15==cell['mean_distinct']
                if 'significant' in cell:
                    assert cell['significant']==(math.prod(scores)>=160*2**15)
        for m in ['N','P0','P1','J']:
            assert g['identity'][m]['all']['strict']==sum(x['identity'][m]['strict'] for x in q)
            assert g['injured'][m]['distinct_total']==sum(x['injured'][m]['distinct_8'] for x in q)
    for r,vs in s['comparisons'].items():
        for c,v in vs.items():
            assert len(set(v['loss']+v['win']+v['tie']))==15
            for k,a in s['table'][r]['benchmark'].items():
                b = s['table'][c]['benchmark'][k]
                assert k in v['tie' if a==b else 'win' if (a>b)!=(k=='spread_256') else 'loss']


def main():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    assert sha(P/'DESIGN.md')==(P/'design.sha256').read_text().split()[0]
    old = (P.parent/'round6/DESIGN.md').read_text()
    assert old[old.index('## 动力学'):old.index('## 初态与观测')] in (P/'DESIGN.md').read_text()
    rows = load('inputs.json')
    verify_inputs(rows)
    prior = {x['input_id']:x for x in load('../round6/summary.json')['runs']
             if x['branch']=='a' and x['variant']=='main'}
    data,summary,diag = load('trajectories.json'),load('summary.json'),load('diagnostics.json')
    long = {x['id']:x for x in data['long']}
    hist = {(x['id'],x['history']):x for x in data['hist']}
    with (P/'readings.csv').open() as f:
        obs = {(x['input_id'],x['task'],x['history'],int(x['delay'])):x for x in csv.DictReader(f)}
    with (P/'cases.csv').open() as f:
        cases = [tuple(x) for x in list(csv.reader(f))[1:]]
    assert len(cases)==len(set(cases))==3852 and len(obs)==3600
    assert set(cases)=={tuple(list(x.values())[:6]) for x in obs.values()}|{
        (row['id'],row['system'],task,'base',str(t),str(n)) for row in rows
        for task,t,n in [('long',0,2048),('damage',384,256)]}
    for row in rows:
        i,r = row['id'],row['system']
        check_base(row,long[i],prior)
        if not row['cohort']:
            continue
        for h in H:
            x = hist[i,h]
            path,_ = runpath(row['histories'][h],r,1056)
            assert len(path)-1==x['stop'] and x['explosion']==(len(path)-1 if over(path[-1]) else None)
            for t in TIMES:
                check_read(path,r,t,obs[i,'clean',h,t])
            hurt = check_damage(r,path,x['damage'],128,row['sites'])
            hurt += runpath(hurt[-1],r,32)[0][1:]
            check_read(hurt,r,128,obs[i,'injured',h,512])
    for g in diag['groups']:
        check_numbers(g,obs)
    audit_summary(summary,diag)
    result = dict(status='passed',independent_reviewer=False,bases=len(long),histories=len(hist),
                  cases=len(cases),readings=len(obs),groups=len(diag['groups']),
                  damage_frames=sum(len(x['damage'].get('curve',[])) for x in data['long']+data['hist']),
                  late_history_explosions=sum(x['explosion'] is not None for x in hist.values()),
                  round6_a_matched=len(prior),design_sha256=sha(P/'DESIGN.md'))
    if (P/'AGY-blind.zip').exists():
        with zipfile.ZipFile(P/'AGY-blind.zip') as z:
            assert sorted(z.namelist())==['DESIGN.md','REVIEW.md','cases.csv','inputs.json']
            assert z.testzip() is None and all(z.read(n)==(P/n).read_bytes() for n in z.namelist())
            result.update(blind_files=z.namelist(),zip_sha256=sha(P/'AGY-blind.zip'))
    root = P.parents[1]
    paths = set(root.glob('*.md'))|{root/'atom/README.md'}
    for folder in [root/'h1']+[root/f'atom/round{i}{suffix}' for i in range(1,7)
                              for suffix in ('','_agy_blind')]:
        paths.update(x for x in folder.rglob('*') if x.is_file())
    after = {str(x.relative_to(root)):sha(x) for x in sorted(paths)}
    (P/'protected-after.json').write_text(json.dumps(after,indent=2,sort_keys=True)+'\n')
    assert after==load('protected-before.json')
    result.update(protected_files=len(after),protected_unchanged=True,
                  hashes={f.name:sha(f) for f in sorted(P.iterdir()) if f.is_file() and
                          f.name not in ('run.log','verification.json')})
    (P/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print('Local cross-check passed',len(obs),'readings,',len(after),'protected files')


if __name__=='__main__':
    main()
