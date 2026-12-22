"""Post hoc tests. Does not write registered data."""
import csv
import json
from collections import defaultdict

from experiment import (HERE, DELAYS, step, sign, measure, initial, read, weight,
                        block_witness, walk, rotate, change)


def path(rule,s,v,n):
    states = [s]
    for _ in range(n):
        states.append(step(rule,states[-1],v)[0])
    return states


def degrees(s):
    return [(weight(x),sum(y>>i & 1 for y in s)) for i,x in enumerate(s)]


def same_graph(x,y):
    # Search all bijections preserving degrees and both directed incidences.
    a,b = degrees(x),degrees(y)
    choices = [[j for j,v in enumerate(b) if u==v] for u in a]
    order = sorted(range(len(x)),key=lambda i:len(choices[i]))
    assigned = {}

    def visit(k):
        if k==len(order):
            return True
        i = order[k]
        for j in choices[i]:
            if j in assigned.values():
                continue
            if all(((x[i]>>p) & 1)==((y[j]>>q) & 1) and
                   ((x[p]>>i) & 1)==((y[q]>>j) & 1) for p,q in assigned.items()):
                assigned[i] = j
                if visit(k+1):
                    return True
                del assigned[i]
        return False
    return visit(0)


def unlabelled_repeat(states):
    buckets = defaultdict(list)
    for t,s in enumerate(states):
        key = tuple(sorted(degrees(s)))
        for u in buckets[key]:
            if same_graph(states[u],s):
                return [u,t,t-u]
        buckets[key].append(t)
    return None


def harm(rule,s):
    if rule=='M1':
        for i in range(1,len(s)):
            row = s[i] & ~1
            if row:
                target = row & -row
                z = list(s)
                z[i] ^= target
                return tuple(z),[i,target.bit_length()-1]
    else:
        for p,q in walk(s):
            if p:
                for side,sub in enumerate(q):
                    if sub:
                        return change(s,p,lambda x:rotate(x,side)),[p,side]
    return None,None


def late(rule,states):
    counts = [sum(step(rule,z,'main')[1]>0 for z in states[t:t+64]) for t in (0,64)]
    sig = [sign(rule,s) for s in states]
    activity = [sum(sig[i]!=sig[i+1] for i in range(t,t+64)) for t in (0,64)]
    witnesses = [block_witness(rule,states,t) for t in (0,64)]
    short = any(states[i]==states[j] for i in range(129) for j in range(i+1,min(129,i+17)))
    return dict(inner=counts,signal=activity,witness_relative=witnesses,short_repeat=short,
                passes_local_test=bool(min(counts)>=8 and min(activity) and all(witnesses) and not short))


def living(record,states):
    rule = record['rule']
    natural = states[384:]
    blocked = path(rule,natural[0],'freeze_inner',128)
    altered,edit = harm(rule,natural[0])
    def comparison(other):
        return dict(first_signal_change=next((i for i,(x,y) in enumerate(zip(natural,other))
                    if sign(rule,x)!=sign(rule,y)),None),
                    changed_frames=sum(sign(rule,x)!=sign(rule,y) for x,y in zip(natural,other)),
                    exact_16=natural[16]==other[16],exact_128=natural[128]==other[128])
    result = dict(input_id=record['input_id'],rule=rule,branch=record['branch'],
                  blocked=comparison(blocked),damage_target=edit)
    if rule=='M1':
        result['first_isomorphic_pair'] = unlabelled_repeat(states)
    if altered is not None:
        damaged = path(rule,altered,'main',128)
        result['damage'] = dict(comparison(damaged),**late(rule,damaged))
        if rule=='M1':
            i,j = edit
            result['damage']['edge_return'] = next((k for k,z in enumerate(damaged) if z[i]>>j&1),None)
    return result


def case(r,pair):
    rule,v = r['rule'],r['variant']
    traces = [s for z in pair for s in read(rule,z,v)]
    assert traces==[r[q] for q in ('a0','a1','b0','b1')]
    alt = [s for z in pair for s in read(rule,z,'freeze_inner' if v=='main' else v)]
    # Damage copies before applying the registered surface reset.
    edits = []
    for i,z in enumerate(pair):
        altered,target = harm(rule,z)
        dist = None
        if altered is not None:
            obs = traces.copy()
            obs[2*i:2*i+2] = read(rule,altered,v)
            dist = measure(obs)
        edits.append(dict(target=target,distances=dist))
    diff = 0
    for a,b in zip(traces,alt):
        diff ^= int(a,2)^int(b,2)
    out = dict(case_id=r['case_id'],input_id=r['input_id'],rule=rule,variant=v,
               delay=int(r['delay']),original=measure(traces),blocked=measure(alt),
               interaction_mask_changes=weight(diff),unilateral_damage=edits)
    if rule=='M1':
        out['inner_edge_counts'] = [sum(weight(x & ~1) for x in z[1:]) for z in pair]
        out['root_neighbors_before'] = [sum(bool(z[0]>>i&1 or z[i]&1)
                                              for i in range(1,len(z))) for z in pair]
    return out


def run():
    rows = {r['id']:r for r in json.loads((HERE/'inputs.json').read_text())}
    runs = json.loads((HERE/'summary.json').read_text())['runs']
    with (HERE/'readings.csv').open() as f:
        positives = [r for r in csv.DictReader(f) if int(r['C'])]
    hits,live,cross = [],[],[]
    for i,v in sorted({(r['input_id'],r['variant']) for r in runs}):
        row = rows[i]
        histories = []
        for branch in 'ab':
            record = next(r for r in runs if (r['input_id'],r['variant'],r['branch'])==(i,v,branch))
            history = path(row['rule'],initial(row,branch,v),v,512)
            if record['classification']=='living_folded':
                live.append(living(record,history))
            histories.append(history)
        if v!='flatten':
            # Full crossover including negative cases, not just survivors.
            for t in DELAYS:
                record = dict(input_id=i,rule=row['rule'],before=v,delay=t)
                for after in ('main','freeze_inner'):
                    traces = [q for h in histories for q in read(row['rule'],h[t],after)]
                    record[after] = measure(traces)
                cross.append(record)
        for r in positives:
            if (r['input_id'],r['variant'])==(i,v):
                hits.append(case(r,[h[int(r['delay'])] for h in histories]))
    assert len(hits)==len(positives)
    assert len(live)==sum(r['classification']=='living_folded' for r in runs)
    results = dict(status='post_hoc_only',positive_cases=hits,living=live,crossover=cross)
    (HERE/'diagnostics.json').write_text(json.dumps(results,indent=2)+'\n')
    print(len(hits),'positive cases',len(live),'living trajectories')


if __name__=='__main__':
    run()
