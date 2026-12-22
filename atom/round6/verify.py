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

P = Path(__file__).resolve().parent
VARS = ['main','freeze_inner','no_growth','flatten']
TIMES = [32,128,256]
K = '(..)'
COUNTS = 'inner outer deep birth_in death_in birth_out death_out'.split()
cache = lru_cache(maxsize=32768)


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


def generate(row,index):
    j = index%33
    seed = (j-3)%15 if j>=3 else -1-j
    prefix = 'ab'[index//33]
    assert row['seed']==seed and row['id']==prefix+'%02d'%j
    n = [2,3,3][j] if j<3 else 6 if j<18 else 12
    assert row['rule']=='G2'+prefix and row['m']==n
    t = '.'
    if j>=3:
        rng = random.Random(seed)
        for i in range(n):
            k = rng.choice([q for q,c in enumerate(t) if c=='.'])
            t = t[:k]+K+t[k+1:]
        p,d = rng.choice([(p,d) for p,z in branches(t) for d,x in enumerate(split(z)) if x!='.'])
    else:
        t,p,d = [join(K,'.'),join(K,K),join(join(K,'.'),'.')][j],'',0
    assert [p,d]==row['edit'] and row['a']==t and rotation(t,p,d)==row['b']
    return t,row['b']


def repeated(path):
    first = {}
    for i,z in enumerate(path):
        if z in first:
            return [first[z],i,i-first[z]]
        first[z] = i


def replay(row,v,b,raw,info,tr):
    s = raw if v!='flatten' else K
    assert info['lost_nodes']==stats(raw)[1]-stats(s)[1]
    assert info['lost_edges']==stats(raw)[2]-stats(s)[2]
    states,counts,signs,sz = [],[],[],[]
    c = (0,)*7
    for t in range(513):
        n = stats(s)[0]
        assert n<128, 'unexpected threshold hit in archived cohort'
        snap = s if t in (0,16,32,64,128,256,384,400,448,512) else ''
        expected = [row['id'],row['rule'],v,b,t,*stats(s),*c,int(t>0 and states[-1]!=s),sig(s),snap]
        actual = next(tr)
        assert list(map(str,expected))==actual,(actual,expected)
        states.append(s)
        signs.append(sig(s))
        sz.append(n)
        counts.append(c)
        if t<512:
            s,c = advance(s,v,row['rule'])
    rep = repeated(states)
    assert info['repeat']==rep and info['stop']==512
    assert info['totals']==dict(zip(COUNTS,map(sum,zip(*counts))))
    assert (info['init_size'],info['peak_size'],info['final_size'])==(sz[0],max(sz),sz[-1])
    delta = [sz[t]-sz[t-1] for t in range(385,513)]
    tail = sz[-128:]
    assert info['late']==dict(min=min(tail),max=max(tail),rises=sum(x>0 for x in delta),
           falls=sum(x<0 for x in delta),changes=sum(states[i]!=states[i-1] for i in range(385,513)),
           births=sum(c[3]+c[5] for c in counts[-128:]),deaths=sum(c[4]+c[6] for c in counts[-128:]))
    cycle = rep[-1] if rep else 513
    is_live = True
    for h,start in enumerate([384,448]):
        occ = range(start+1,start+65)
        x,y,z = (sum(bool(counts[i][0]) for i in occ),sum(signs[i]!=signs[i-1] for i in occ),
                 sum(counts[i][2] for i in occ))
        assert [x,y,z]==info['halves'][h]
        proof = None
        if cycle>16:
            for t in range(start,start+61):
                a = states[t]
                for i in range(1,5):
                    a = advance(a,v,row['rule'],skip=i==1)[0]
                    if stats(a)[0]>=128:
                        break
                    if sig(a)!=signs[t+i]:
                        proof = [t,t+i]
                        break
                if proof:
                    break
        assert info['witness'][h]==proof
        is_live &= bool(proof and x>=8 and y>0)
    kind = ('frozen' if cycle==1 else 'short_cycle' if cycle<=16 else
            'living_folded' if is_live else 'unresolved')
    assert info['classification']==kind
    growth = (cycle>16 and max(sz)/sz[0]>=1.5 and sz[-1]>sz[0] and
              all(min(d)<0<max(d) for d in (delta[:64],delta[64:])) and
              max(tail)<=2*min(tail) and
              abs(Fraction(sum(tail[-32:]),sum(tail[:32]))-1)<=Fraction(1,5))
    assert growth==info['self_regulated_growth']
    return states



def testing(s,rule,v,block):
    strings = []
    for z in (join(K,s),join(s,K)):
        assert sig(z)=='11' and stats(z)[0]==stats(s)[0]+2 and stats(z)[0]<128
        bits = ''
        for _ in range(16):
            z = advance(z,v,rule,block)[0]
            assert stats(z)[0]<128
            bits += sig(z)
        strings.append(bits)
    return strings


def weights(bits):
    d0,d1 = [],[]
    for a,b,x,y in zip(*bits):
        d0.append(a!=x)
        d1.append(b!=y)
    mask = [a!=b for a,b in zip(d0,d1)]
    return [sum(d0),sum(d1),sum(mask)],mask


def measurement(row,v,t,pair,c,r,blocks,contacts):
    assert list(r.values())[:6]==c and r['status']=='ok'
    a,b = [p[t] for p in pair]
    rule = row['rule']
    cost = ('removed_a','removed_b','added_edges','added_nodes','added_forks','added_leaves')
    assert [int(r[k]) for k in cost]==[0,0,4,4,2,2]
    if v=='main':
        actual = contacts.pop(c[0])
        for branch,s in zip('ab',(a,b)):
            for i,z in enumerate((join(K,s),join(s,K))):
                first = advance(z,v,rule)[0]
                second = advance(first,v,rule)[0]
                assert actual[branch+str(i)]==[z,first,second]
                if s==K:
                    assert first==join(join('.',K),join('.',K))
                elif i==0:
                    assert sig(first)=='1'+sig(s)[0]
                else:
                    left,right = split(first)
                    assert left==join('.',K) and right!=K and sig(second)=='1'+sig(right)[0]
    readings = testing(a,rule,v,False)+testing(b,rule,v,False)
    assert readings==[r[k] for k in ('a0','a1','b0','b1')]
    d,mask = weights(readings)
    assert d==[int(r[k]) for k in ('D0','D1','C')]
    ctrl = pair[0][0]
    for _ in range(t):
        ctrl = advance(ctrl,v,rule)[0]
    assert weights(readings[:2]+testing(ctrl,rule,v,False))[0]==[int(r['sham_'+k]) for k in ('D0','D1','C')]==[0]*3
    if d[2]:
        z = blocks.pop(c[0])
        test = testing(a,rule,v,True)+testing(b,rule,v,True)
        e,mask2 = weights(test)
        assert z['traces']==test and z['C']==d[2] and z['blocked_C']==e[2]
        assert z['kill']==(e[2]==0) and z['changed']==(e[2]!=d[2]) and not z['exploded']
        assert z['xor_changes']==sum(x!=y for x,y in zip(mask,mask2))
    return sum(map(len,readings))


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


def disrupt(s):
    sites = [(len(p),p,d) for p,z in branches(s) for d,y in enumerate(split(z))
             if y!='.' and len(p)>=3]
    depth,p,d = min(sites,key=lambda a:(-a[0],a[1],a[2]))
    a = rotation(s,p,d)
    excluded = {k for k,x in gaps(a).items() if gaps(s)[k]!=x}
    return a,[p,d,depth],excluded


def verify_damage(path,v,d):
    a,target,dead = disrupt(path[384])
    assert len(dead)==2 and target==d['target'] and json.loads(json.dumps(sorted(dead)))==d['endpoints']
    damaged = []
    for dt,s in enumerate(path[384:]):
        if dt:
            a = advance(a,v,d['rule'])[0]
        assert stats(a)[0]<128
        damaged.append(a)
        l,r = [gaps(z).copy() for z in (s,a)]
        def missing():
            return max(len(l.items()-r.items()),len(r.items()-l.items()))
        diff,den = missing(),max(len(l),len(r))
        for k in dead:
            l.pop(k,None)
            r.pop(k,None)
        assert d['curve'][dt]==dict(diff=diff,den=den,spread=diff/den,
                  outside_affected=missing(),surface_diff=int(sig(s)!=sig(a)))
    rep = repeated(damaged)
    assert rep==d['repeat'] and not d['exploded'] and d['stop']==128
    coll = None if not rep or rep[2]>16 else 'short_cycle' if rep[2]>1 else 'frozen'
    assert d['collapse']==coll and d['surface_steps']==sum(x['surface_diff'] for x in d['curve'])
    assert d['peak_16']==max(x['spread'] for x in d['curve'][:17])
    assert d['spread_16']==d['curve'][16]['spread']
    x = d['curve'][64]
    q = Fraction(x['diff'],x['den'])
    assert d['spread_64']==float(q) and d['outside_affected']==x['outside_affected']
    assert d['outside_first16']==any(z['outside_affected'] for z in d['curve'][1:17])
    assert d['first_equal']==next((i for i,z in enumerate(damaged) if z==path[384+i]),None)
    if q>Fraction(1,2):
        kind = 'chaotic_blender'
    elif (q and not x['outside_affected']) or (not q and not d['peak_16']):
        kind = 'true_dead_island'
    elif coll:
        kind = 'collapsed'
    elif not q:
        kind = 'self_healed'
    else:
        kind = 'true_localized_64' if q<=Fraction(35,100) else 'intermediate'
    assert d['status']==kind


def aggregates(summary,diag,readings):
    records = {(r['input_id'],r['variant'],int(r['delay'])):int(r['C']) for r in readings}
    for g,h in zip(summary['groups'],diag['groups']):
        rule,v = g['rule'],g['variant']
        runs = [x for x in summary['runs'] if (x['rule'],x['variant'],x['branch'])==(rule,v,'a')]
        assert len(runs)==33 and Counter(x['classification'] for x in runs)==g['classes']==h['classes']
        assert sum(x['self_regulated_growth'] for x in runs)==g['self_regulated_growth']==h['self_regulated_growth']
        damage = [x for x in diag['registered_damage'] if (x['rule'],x['variant'],x['branch'])==(rule,v,'a')]
        assert Counter(x['status'] for x in damage)==h['damage']
        ids = {x['input_id'] for x in runs if x['self_regulated_growth'] and
               x['classification']=='living_folded' and all(records[x['input_id'],v,t]>0 for t in (128,256))}
        joint = set()
        for name,status in [('strict','true_localized_64'),('healed','self_healed')]:
            hits = ids & {x['input_id'] for x in damage if x['status']==status}
            assert sorted(hits)==h['joint_late_'+name]
            joint |= hits
        assert sorted(joint)==h['joint_late']
        assert h['localized_plus_healed']==sum(x['status'] in ('true_localized_64','self_healed') for x in damage)
        assert sorted(i for i in joint if sum(x['kill'] for x in diag['post_hoc_blocks']
                      if x['input_id']==i and x['variant']==v and x['delay']>32)==2)==h['joint_late_kill']
        for t in TIMES:
            q = [x for x in readings if (x['rule'],x['variant'],int(x['delay']))==(rule,v,t)]
            obs = g['delays'][str(t)]
            detail = h['delays'][str(t)]
            assert len(q)==obs['sham_checked']==33
            assert {k:sum(int(x[k])>0 for x in q) for k in ('D0','D1','C')}==obs['hits']==detail['hits']
            assert sum(int(x['C']) for x in q)==obs['C_sum']==detail['C_sum']
            ids = {x['case_id'] for x in q}
            blocks = [x for x in diag['post_hoc_blocks'] if x['case_id'] in ids]
            assert sum(z['kill'] for z in blocks)==detail['block_kill_C']
            assert sum(z['changed'] for z in blocks)==detail['block_chg_C']
    for group in diag['paired']:
        for x in group['samples']:
            a,b = [records[x['input_id'],v,group['delay']] for v in ('main',group['control'])]
            assert [a,b]==x['C'] and a-b==x['delta']
            assert x['result']==['tie','win','loss'][int(a>0)-int(b>0)]
        assert Counter(x['result'] for x in group['samples'])==group['outcomes']
    for rule in ('G2a','G2b'):
        g,f,n,z = [h for h in diag['groups'] if h['rule']==rule]
        def c(h,t):
            return h['delays'][str(t)]['hits']['C']
        checks = dict(late=all(c(g,t)>c(h,t) for h in (f,z) for t in (128,256)),
                      living=bool(g['classes'].get('living_folded')),growth=bool(g['self_regulated_growth']),
                      localized=bool(g['damage'].get('true_localized_64')))
        assert diag['gates'][rule]==dict(checks,passed=all(checks.values()))



def continuity(inputs):
    # 1 shared minimal pair + 30 random pairs; all variants and both arms.
    old = P.parent/'round5'
    mapping = {}
    for x in json.loads((old/'inputs.json').read_text()):
        if x['rule']=='G2' and x['seed']<15:
            y, = [y for y in inputs if y['rule']=='G2a' and
                  (x['seed'],x['m'])==(y['seed'],y['m'])]
            assert all(x[k]==y[k] for k in ['a','b','edit'])
            mapping[x['id']] = y['id']
    assert len(mapping)==31
    count = 0
    with (old/'trajectory.csv').open() as f,(P/'trajectory.csv').open() as g:
        a = (r for r in csv.reader(f) if r[0] in mapping)
        b = (r for r in csv.reader(g) if r[0] in mapping.values())
        for x in a:
            y = next(b)
            assert mapping[x[0]]==y[0] and x[2:]==y[2:]
            count += 1
        assert next(b,None) is None and count==31*8*513
    return count


def run():
    if not __debug__:
        raise RuntimeError('Run without -O')
    summary,diag = load('summary.json'),load('diagnostics.json')
    inputs = load('inputs.json')
    assert len(inputs)==66
    assert sha(P/'DESIGN.md')==summary['design_sha256']==(P/'design.sha256').read_text().split()[0]
    root = P.parent.parent
    files = [root/x for x in ['README.md','PAPER.md','PAPER-v0.2-draft.md','atom/README.md']]
    for d in [root/'h1']+[P.parent/('round%d%s'%(i,k)) for i in range(1,6) for k in ('','_agy_blind')]:
        files.extend(f for f in d.rglob('*') if f.is_file())
    assert {str(f.relative_to(root)):sha(f) for f in files}==load('protected-before.json')
    def key(x):
        return x['input_id'],x['variant'],x['branch']
    info = {key(x):x for x in summary['runs']}
    damage = {key(x):x for x in diag['registered_damage']}
    blocks = {x['case_id']:x for x in diag['post_hoc_blocks']}
    with (P/'readings.csv').open() as f:
        readings = list(csv.DictReader(f))
    with (P/'cases.csv').open() as f:
        cases = list(csv.reader(f))
    assert cases.pop(0)=='case_id input_id rule variant delay duration'.split()
    assert len(cases)==len(readings)==792 and len(info)==528
    contacts = {x['case_id']:x['frames'] for x in diag['probe_contact']}
    assert len(contacts)==198
    bits = index = 0
    with (P/'trajectory.csv').open() as f:
        tr = csv.reader(f)
        next(tr)
        for j,row in enumerate(inputs):
            ab = generate(row,j)
            for v in VARS:
                pair = []
                for b,raw in zip('ab',ab):
                    k = row['id'],v,b
                    x = info.pop(k)
                    path = replay(row,v,b,raw,x,tr)
                    pair.append(path)
                    if x['classification']=='living_folded':
                        verify_damage(path,v,damage.pop(k))
                for t in TIMES:
                    c = cases[index]
                    assert c==['c%04d'%index,row['id'],row['rule'],v,str(t),'16']
                    bits += measurement(row,v,t,pair,c,readings[index],blocks,contacts)
                    index += 1
        assert next(tr,None) is None and not info and not damage and not blocks and not contacts
    aggregates(summary,diag,readings)
    assert summary['groups']==diag['groups'] and summary['gates']==diag['gates']
    report = dict(status='passed',independent_reviewer=False,design_sha256=sha(P/'DESIGN.md'),
                  inputs=len(inputs),runs=528,frames=528*513,cases=index,readout_bits=bits,
                  round5_matching_frames=continuity(inputs),probe_contact_traces=792,
                  shams=index,damage_runs=len(diag['registered_damage']),
                  block_cases=len(diag['post_hoc_blocks']),protected_files=len(files),
                  protected_unchanged=True,protected_sha256=sha(P/'protected-before.json'),
                  hashes={f:sha(P/f) for f in ['inputs.json','cases.csv','readings.csv','trajectory.csv',
                                              'summary.json','diagnostics.json','experiment.py','diagnostics.py','verify.py']})
    archive = P/'AGY-blind.zip'
    if archive.exists():
        with zipfile.ZipFile(archive) as z:
            assert sorted(z.namelist())==['DESIGN.md','REVIEW.md','cases.csv','inputs.json']
            assert all(z.read(f)==(P/f).read_bytes() for f in z.namelist())
            report.update(blind_archive_sha256=sha(archive),blind_files=z.namelist())
    (P/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
    print('Local verification passed',bits,'readout bits',len(files),'protected files')


if __name__=='__main__':
    run()
