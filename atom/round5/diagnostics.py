"""Registered damage, paired controls, and readout-only intervention."""
import csv
import json
from collections import Counter
from experiment import (P, encode, RULES, VAR, DELAYS, LIMIT, guard, save, walk, rotate,
                        edit, sign, step, size, read, interaction, natural)


def graph_records(g):
    keys,z = g
    return {u:tuple(None if j<0 else (keys[j//3],j%3) for j in z[i*3:i*3+3])
            for i,u in enumerate(keys)}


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


def injury(rule,state):
    if rule=='G1':
        keys,z = state
        dist = {0:0}
        queue = [0]
        for u in queue:
            for p in z[u*3:u*3+3]:
                if p>=0 and p//3 not in dist:
                    dist[p//3] = dist[u]+1
                    queue.append(p//3)
        edges = [(-min(dist[i//3],dist[j//3]),i,j) for i,j in enumerate(z)
                 if i<j and min(dist.get(i//3,-1),dist.get(j//3,-1))>=3]
        if not edges:
            return None
        d,i,j = min(edges)
        out = list(z)
        out[i] = out[j] = -1
        return (keys,tuple(out)),[i,j,-d],{keys[i//3],keys[j//3]}
    sites = [(p,i) for p,t in walk(state) if len(p)>=3 for i,c in enumerate(t) if c]
    if not sites:
        return None
    p,i = max(sites,key=lambda e:len(e[0]))
    keys = intervals(state)[1]
    return edit(state,p,lambda t:rotate(t,i)),[p,i,len(p)],{keys[p],keys[p+str(i)]}


def compare(rule,a,b,exclude):
    records = graph_records if rule=='G1' else lambda s:intervals(s)[0]
    x,y = records(a),records(b)
    equal = {k for k in x.keys() & y.keys() if x[k]==y[k]}
    den = max(len(x),len(y))
    num = den-len(equal)
    outside = max(len(x.keys()-exclude),len(y.keys()-exclude))-len(equal-exclude)
    return dict(diff=num,den=den,spread=num/den,outside_affected=outside,
                surface_diff=int(sign(rule,a)!=sign(rule,b)))


def smallest_difference(a,b):
    """Post hoc only: strip common siblings to locate the differing subtree."""
    if a==b:
        return None
    while a and b and (a[0]==b[0] or a[1]==b[1]):
        side = int(a[0]==b[0])
        a,b = a[side],b[side]
    return encode(a),encode(b)


def damage(info,path):
    rule,v = info['rule'],info['variant']
    obj = {k:info[k] for k in ('input_id','rule','variant','branch')}
    hit = injury(rule,path[384])
    if not hit:
        return dict(obj,status='no_target',curve=[])
    z,target,exclude = hit
    curve,seen,repeat = [],{},None
    differences = Counter()
    for dt in range(129):
        if repeat is None and z in seen:
            repeat = [seen[z],dt,dt-seen[z]]
        seen.setdefault(z,dt)
        curve.append(compare(rule,path[384+dt],z,exclude))
        if rule=='G2':
            differences[smallest_difference(path[384+dt],z)] += 1
        exploded = size(rule,z)>=LIMIT
        if exploded or dt==128:
            break
        z = step(rule,z,v)[0]
    assert curve[0]['diff']==2 and curve[0]['outside_affected']==0
    collapse = None
    if repeat and repeat[2]<=16:
        collapse = 'frozen' if repeat[2]==1 else 'short_cycle'
    s = curve[64] if len(curve)>64 else None
    if exploded or 2*s['diff']>s['den']:
        tag = 'chaotic_blender'
    elif not s['outside_affected']:
        tag = 'isolated_island'
    elif collapse:
        tag = 'collapsed'
    elif 0<100*s['diff']<=35*s['den']:
        tag = 'true_localized_64'
    else:
        tag = 'intermediate'
    if rule=='G2' and tag=='true_localized_64':
        obj['post_hoc_minimal_subtrees'] = [dict(pair=k,frames=n) for k,n in differences.items()]
    return dict(obj,target=target,endpoints=sorted(exclude),repeat=repeat,
                collapse=collapse,exploded=exploded,status=tag,stop=dt,
                surface_steps=sum(x['surface_diff'] for x in curve),
                peak_16=max(x['spread'] for x in curve[:17]),
                spread_16=curve[16]['spread'] if dt>=16 else None,
                spread_64=s['spread'] if s else None,
                outside_affected=s['outside_affected'] if s else None,curve=curve)


def block(row,v,pair,r):
    t = int(r['delay'])
    traces = [r[k] for k in ('a0','a1','b0','b1')]
    orig = interaction(traces)[2]
    test = [z for p in pair for z in read(row['rule'],p[t],v,row.get('n'),True)]
    obj = dict(case_id=r['case_id'],input_id=row['id'],variant=v,delay=t,
               C=int(r['C']),traces=test,exploded=not all(test))
    if not all(test):
        return dict(obj,kill=False,changed=False)
    out = interaction(test)[2]
    return dict(obj,blocked_C=bin(out).count('1'),kill=out==0,
                changed=bin(out).count('1')!=int(r['C']),xor_changes=bin(orig^out).count('1'))


def run():
    guard()
    rows = json.loads((P/'inputs.json').read_text())
    summary = json.loads((P/'summary.json').read_text())
    runs = {(r['input_id'],r['variant'],r['branch']):r for r in summary['runs']}
    with (P/'readings.csv').open() as f:
        obs = {(r['input_id'],r['variant'],int(r['delay'])):r for r in csv.DictReader(f)}
    blocks,damages,paired,groups,gates = [],[],[],[],{}
    for rule in RULES:
        ids = [r['id'] for r in rows if r['rule']==rule]
        for v in VAR:
            damaged = []
            for row in rows:
                if row['rule']!=rule:
                    continue
                i = row['id']
                pair = []
                for b in 'ab':
                    path,x = natural(row,b,v)
                    assert x==runs[i,v,b]
                    pair.append(path)
                    if x['classification']=='living_folded':
                        d = damage(x,path)
                        damages.append(d)
                        if b=='a':
                            damaged.append(d)
                for t in DELAYS:
                    r = obs[i,v,t]
                    if int(r['C']):
                        blocks.append(block(row,v,pair,r))
            g = next(g for g in summary['groups'] if g['rule']==rule and g['variant']==v)
            g['damage'] = Counter(d['status'] for d in damaged)
            g['zero_spread_64'] = sum(d.get('spread_64')==0 for d in damaged)
            growth = {i for i in ids if runs[i,v,'a']['self_regulated_growth']}
            living = {d['input_id'] for d in damaged}
            local = {d['input_id'] for d in damaged if d['status']=='true_localized_64'}
            both,both_kill = set(ids),set(ids)
            assert len(living)==g['classes'].get('living_folded',0)
            for t in DELAYS:
                q = [x for x in blocks if x['variant']==v and x['delay']==t and x['input_id'] in ids]
                hits = {x['input_id'] for x in q}
                kills = {x['input_id'] for x in q if x['kill']}
                if t>32:
                    both &= hits
                    both_kill &= kills
                h = g['delays'][str(t)]
                assert len(q)==h['hits']['C']
                h.update(block_kill_C=len(kills),block_chg_C=sum(x['changed'] for x in q),
                         block_exploded=sum(x['exploded'] for x in q),
                         living_hit=sorted(living&hits),localized_hit=sorted(local&hits))
                if v=='main':
                    continue
                records = []
                for i in ids:
                    a,b = [int(obs[i,u,t]['C']) for u in ('main',v)]
                    x,y = [runs[i,u,'a'] for u in ('main',v)]
                    records.append(dict(input_id=i,C=[a,b],delta=a-b,
                                   result='win' if a and not b else 'loss' if b and not a else 'tie',
                                   growth=[x['self_regulated_growth'],y['self_regulated_growth']],
                                   classes=[x['classification'],y['classification']]))
                paired.append(dict(rule=rule,control=v,delay=t,
                                   outcomes=Counter(x['result'] for x in records),samples=records))
            g.update(growth_living=sorted(growth&living),growth_local=sorted(growth&local),
                     joint_late=sorted(growth&local&both),joint_late_kill=sorted(growth&local&both_kill))
            groups.append(g)
        main,freeze,fixed,flat = groups[-4:]
        def hits(g,t):
            return g['delays'][str(t)]['hits']['C']
        checks = dict(late=all(hits(main,t)>max(hits(freeze,t),hits(flat,t)) for t in (128,256)),
                      growth=main['self_regulated_growth']>0,
                      living=main['classes'].get('living_folded',0)>0,
                      localized=main['damage'].get('true_localized_64',0)>0)
        gates[rule] = dict(checks,passed=all(checks.values()))
    result = dict(gates=gates,groups=groups,minimal=[x for x in runs.values() if x['input_id'][1:]=='00'],
                  registered_damage=damages,post_hoc_blocks=blocks,paired=paired)
    save('diagnostics.json',result)
    # Complete the group summary with damage outcomes after diagnostic replay.
    summary['gates'] = gates
    summary['groups'] = groups
    save('summary.json',summary)
    print('diagnostics',len(damages),'living (a+b)',len(blocks),'blocks',gates)
    guard()


if __name__=='__main__':
    run()
