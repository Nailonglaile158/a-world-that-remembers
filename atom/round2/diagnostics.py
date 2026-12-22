"""Post-run interventions on copies. Excluded from registered cases."""
import csv
import json
from collections import Counter, defaultdict

from experiment import (HERE, W, advance, bit, catalysts, distances, translate,
                        frame, links, observe, react, reset, start)


def quartet(pair, rule, v, block=None):
    return [observe(z,rule,v,on,block) for z in pair for on in (0,1)]


def interaction(traces):
    a,b,c,d = [int(t,2) for t in traces]
    return a ^ b ^ c ^ d


def core_test(raw, rule, v):
    # Fixed selection, prior to looking at the result. Surface and stock unchanged.
    s,e = reset(raw,0)
    adj = links(e)
    eligible = [(i,j) for i,j in sorted(e) if min(len(adj[i]),len(adj[j])) >= 2
                and bit(s,i) != bit(s,j)]
    if not eligible:
        return None
    i,j = eligible[0]
    alt = (s ^ (1<<i) ^ (1<<j),e)
    assert frame(alt) == frame((s,e))
    traces = quartet([(s,e),alt],rule,v)
    return dict(edge=[i,j],distances=distances(traces))


def local_flow(raw,rule,v,on):
    state = reset(raw,on)
    inflow = outflow = gated = core_surface = 0
    first_in = None
    for t in range(1,17):
        z,swaps = react(state,rule,v)
        adj = links(state[1])
        for i,j,w in swaps:
            if i not in W and j in W:
                inflow += 1
                first_in = first_in or t
            if i in W and j not in W:
                outflow += 1
            if i in W or j in W:
                gated += w is not None
                core_surface += (max(len(adj[i]),len(adj[j])) >= 2 and
                                 min(len(adj[i]),len(adj[j])) == 1)
        state = z
    return dict(first_in=first_in,inflow=inflow,outflow=outflow,
                window_gates=gated,core_surface=core_surface)


def analyze_case(r, pair):
    rule,v = r['rule'],r['variant']
    traces = quartet(pair,rule,v)
    assert traces == [r[k] for k in ('a0','a1','b0','b1')]
    mask = interaction(traces)
    copies = {}
    for mode in ('boundary','core','catalysis'):
        alt = quartet(pair,rule,v,mode) if mode != 'catalysis' or rule == 'C2' else traces
        copies[mode] = dict(distances=distances(alt),changed_bits=bin(mask ^ interaction(alt)).count('1'))
    return dict(case_id=r['case_id'],input_id=r['input_id'],rule=rule,variant=v,
                delay=int(r['delay']),equal_stock=r['a_removed_ones']==r['b_removed_ones'],
                original=distances(traces),interventions=copies,
                core_swaps=[core_test(raw,rule,v) for raw in pair],
                flows=[local_flow(raw,rule,v,on) for raw in pair for on in (0,1)])


def damage(states,run):
    live = run['classification']=='live'
    t = run['witness'][0] if live else 384
    s,e = states[t]
    if not e:
        return None
    adj = links(e)
    if live:
        _,i,j,k = run['witness']
        targets = {tuple(sorted((i,j))),tuple(sorted((i,k)))}
    else:
        i = max(range(64),key=lambda u:len(adj[u]))
        targets = {tuple(sorted((i,j))) for j in sorted(adj[i])[:2]}
    z = s,e-targets
    keep = e-targets
    recovered = None
    flips = 0
    for dt in range(1,17):
        q = advance(z,run['rule'],run['variant'])
        keep = keep.intersection(q[1])
        flips += bit(q[0]^z[0],i)
        if targets <= q[1] and recovered is None:
            recovered = dt
        z = q
    undamaged = states[t+16]
    return dict(t=t,center=i,cut=sorted(targets),untouched=len(e-targets),
                retained_throughout=len(keep),first_return=recovered,
                present_16=targets <= z[1],control_present_16=targets <= undamaged[1],
                center_flips=flips,identical_16=z == undamaged)


def analyze_run(run,states):
    rule,v = run['rule'],run['variant']
    uses = Counter()
    times = defaultdict(set)
    intact = set(states[384][1])
    for q in states[385:]:
        intact.intersection_update(q[1])
    core_surface = gated = controlled = 0
    for t in range(384,512):
        state = states[t]
        s,e = state
        z,swaps = react(state,rule,v)
        adj = links(e)
        for i,j,w in swaps:
            if min(len(adj[i]),len(adj[j])) == 1 and max(len(adj[i]),len(adj[j])) >= 2:
                core_surface += 1
            if w is not None:
                supporting = set(catalysts(i,j,s,adj))
                assert supporting <= z[1]
                gated += 1
                if len(supporting)==1:
                    controlled += 1
                    edge = next(iter(supporting))
                    uses[edge] += 1
                    times[edge].add(t)
    reuse = sorted([list(edge)+[uses[edge],len(tt)] for edge,tt in times.items()
                    if edge in intact and len(tt) >= 2])
    # Also test motion of occupied labels and actual bonds without requiring
    # the unused substrate contacts to map to themselves.
    drift = []
    if run['late_changes']:
        drift = [[dx,dy] for dx in range(8) for dy in range(8) if (dx or dy)
                 and all(translate(states[t],dx,dy)==states[t+1] for t in range(384,512))]
    return dict(input_id=run['input_id'],rule=rule,variant=v,branch=run['branch'],
                classification=run['classification'],damage=damage(states,run),drift=drift,
                late_core_surface=core_surface,late_gates=gated,unique_support=controlled,
                reused_intact_edges=reuse)


def run():
    summaries = json.loads((HERE/'summary.json').read_text())['runs']
    with (HERE/'readings.csv').open() as f:
        positives = [r for r in csv.DictReader(f) if int(r['C'])]
    inputs = {r['id']:r for r in json.loads((HERE/'inputs.json').read_text())}
    cases, runs = [], []
    def key(r):
        return r['rule'],r['variant'],r['input_id']
    for k in sorted(set(map(key,summaries))):
        rule,v,i = k
        group = [r for r in positives if key(r)==k]
        histories = []
        for branch in 'ab':
            history = [start(inputs[i],branch)]
            for _ in range(512):
                history.append(advance(history[-1],rule,v))
            histories.append(history)
            record = next(r for r in summaries if key(r)==k and r['branch']==branch)
            runs.append(analyze_run(record,history))
        for r in group:
            cases.append(analyze_case(r,[h[int(r['delay'])] for h in histories]))
    assert len(cases)==len(positives)
    out = dict(status='post_hoc_only',cases=cases,runs=runs)
    (HERE/'diagnostics.json').write_text(json.dumps(out,indent=2)+'\n')
    print('Positive cases',len(cases),'diagnosed trajectories',len(runs))


if __name__ == '__main__':
    run()
