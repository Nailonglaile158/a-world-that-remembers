"""Registered remote lesions and post hoc readout blocks."""
import csv
import json
from collections import Counter, deque

from experiment import P, DELAYS, distances, edit, initial, metrics, probe, read, rotate, sign, star, step, walk


def lesion(rule,s):
    if rule=='L1':
        depth = {0:0}
        todo = deque([0])
        while todo:
            u = todo.popleft()
            for j in s[3*u:3*u+3]:
                if j>=0 and j//3 not in depth:
                    depth[j//3] = depth[u]+1
                    todo.append(j//3)
        possible = []
        for i,j in enumerate(s):
            d = min(depth.get(i//3,-1),depth.get(j//3,-1))
            if i<j and d>=3:
                possible.append((-d,i,j))
        if not possible:
            return None,None
        neg,i,j = min(possible)
        z = list(s)
        z[i] = z[j] = -1
        return tuple(z),[i,j,-neg]
    choices = [(p,i) for p,t in walk(s) if len(p)>=3 for i,k in enumerate(t) if k]
    if not choices:
        return None,None
    p,i = max(choices,key=lambda x:len(x[0]))
    return edit(s,p,lambda t:rotate(t,i)),[p,i,len(p)]


def spans(t):
    result = {}
    def visit(z,left):
        if not z:
            return left
        mid = visit(z[0],left)
        right = visit(z[1],mid+1)
        result[mid] = (left,right)
        return right
    visit(t,0)
    return result


def diff(rule,a,b):
    if rule=='L1':
        def peers(s,i):
            return sorted(j//3 for j in s[i:i+3] if j>=0)
        ports = range(0,len(a),3)
        return (sum(a[i:i+3]!=b[i:i+3] for i in ports),
                sum(peers(a,i)!=peers(b,i) for i in ports))
    x,y = spans(a),spans(b)
    return sum(x[k]!=y[k] for k in x),None


def damage(row,branch,path):
    rule = row['rule']
    q,target = lesion(rule,path[384])
    out = dict(input_id=row['id'],rule=rule,branch=branch,target=target)
    if q is None:
        return dict(out,category='no_target')
    n = len(q)//3 if rule=='L1' else row['m']
    curve,neighbors,beyond,signal = [],[],[],[]
    seen = {}
    period = None
    for dt in range(129):
        assert metrics(rule,q)[0]==metrics(rule,path[384])[0]
        ref = path[384+dt]
        a,b = diff(rule,ref,q)
        signal.append(sign(rule,ref)!=sign(rule,q))
        curve.append(a)
        if b is not None:
            neighbors.append(b)
            endpoints = {target[0]//3,target[1]//3}
            beyond.append(sum(ref[i:i+3]!=q[i:i+3] for i in range(0,len(q),3)
                              if i//3 not in endpoints))
        if period is None and q in seen:
            period = dt-seen[q]
        seen.setdefault(q,dt)
        if dt<128:
            q = step(rule,q,'main')[0]
    collapse = ('frozen' if period==1 else 'short_cycle' if period and period<=16 else None)
    k = curve[16]
    if 2*k>n:
        label = 'chaotic_blender'
    elif not k:
        label = 'zero_spread'
    elif collapse:
        label = 'collapsed'
    elif 20*k<=7*n:
        label = 'localized_living_folded'
    else:
        label = 'intermediate'
    return dict(out,denominator=n,changed=curve,spread=[k/n for k in curve],
                peer_changes=neighbors,spread_16=k/n,spread_64=curve[64]/n,
                peak_16=max(curve[:17])/n,period=period,collapse=collapse,category=label,
                post_hoc=dict(outside_endpoints=beyond,signal_diff_steps=sum(signal),
                              first_signal_diff=signal.index(True) if any(signal) else None))


def run():
    runs = json.loads((P/'summary.json').read_text())['runs']
    items = json.loads((P/'inputs.json').read_text())
    with (P/'readings.csv').open() as f:
        data = list(csv.DictReader(f))
    index = {(r['input_id'],r['variant'],int(r['delay'])):r for r in data}
    key = {(r['input_id'],r['variant'],r['branch']):r for r in runs}
    tests,blocks,match,flat_checks = [],[],[],[]
    for row in items:
        i,rule = row['id'],row['rule']
        for v in ('main','freeze_inner','flatten'):
            paths = []
            for branch in 'ab':
                run_info = key[i,v,branch]
                path = [initial(row,branch,v)]
                for _ in range(512 if run_info['classification']=='living_folded' else 256):
                    path.append(step(rule,path[-1],v)[0])
                if run_info['classification']=='living_folded':
                    assert v=='main'
                    tests.append(damage(row,branch,path))
                paths.append(path)
            for t in DELAYS:
                r = index[i,v,t]
                before = int(r['C'])
                if not before:
                    continue
                traces = [r[name] for name in ('a0','a1','b0','b1')]
                alt = [s for h in paths for s in read(rule,h[t],'freeze_inner' if v=='main' else v)]
                changed_bits = 0
                for a,b in zip(traces,alt):
                    changed_bits ^= int(a,2)^int(b,2)
                d0,d1,c = distances(alt)
                blocks.append(dict(case_id=r['case_id'],input_id=i,rule=rule,variant=v,
                                   delay=t,C=before,blocked_C=c,blocked_D0=d0,blocked_D1=d1,
                                   block_kill_C=c==0,block_chg_C=c!=before,
                                   changed_mask_bits=bin(changed_bits).count('1')))
                # Projection removes inner edges, but a remaining leaf may still
                # permute its ports. Also block those permutations on a copy.
                if v=='flatten' and rule=='L1':
                    extra = []
                    for h in paths:
                        for on in (0,1):
                            z,root = probe(rule,h[t],on)
                            trace = ''
                            for _ in range(16):
                                z = star(step(rule,z,'freeze_inner',root)[0],root)
                                trace += sign(rule,z,root)
                            extra.append(trace)
                    strict = distances(extra)[2]
                    flat_checks.append(dict(case_id=r['case_id'],C=before,blocked_C=strict,
                                            block_kill_C=strict==0,block_chg_C=strict!=before))
        for t in DELAYS:
            a,b,c = [int(index[i,v,t]['C']) for v in ('main','freeze_inner','flatten')]
            match.append(dict(input_id=i,rule=rule,delay=t,main=a,freeze_inner=b,flatten=c,
                              vs_freeze=int(a>0)-int(b>0),vs_flat=int(a>0)-int(c>0)))
    assert len(blocks)==sum(int(x['C'])>0 for x in data)
    assert len(tests)==sum(r['classification']=='living_folded' for r in runs)
    groups = []
    for rule in ('L1','L2'):
        nat = [r for r in tests if r['rule']==rule and r['branch']=='a']
        loc = {r['input_id'] for r in nat if r['category']=='localized_living_folded'}
        scores = {}
        for t in DELAYS:
            q = [x for x in match if x['rule']==rule and x['delay']==t]
            b = [x for x in blocks if (x['rule'],x['variant'],x['delay'])==(rule,'main',t)]
            scores[t] = dict(win=sum(x['vs_freeze']==1 for x in q),
                             loss=sum(x['vs_freeze']==-1 for x in q),
                             C_hits=[sum(x[v]>0 for x in q) for v in ('main','freeze_inner','flatten')],
                             local_C=sum(x['input_id'] in loc for x in b),
                             block_kill_C=sum(x['block_kill_C'] for x in b),
                             block_chg_C=sum(x['block_chg_C'] for x in b))
        wins = all(scores[t]['C_hits'][0]>max(scores[t]['C_hits'][1:]) for t in (128,256))
        groups.append(dict(rule=rule,damage=Counter(x['category'] for x in nat),delays=scores,
                           passed=bool(wins and nat and loc)))
    result = dict(registered_damage=tests,post_hoc_blocks=blocks,paired=match,groups=groups,
                  supplemental_flat_port_blocks=flat_checks)
    (P/'diagnostics.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(groups,indent=2))


if __name__=='__main__':
    run()
