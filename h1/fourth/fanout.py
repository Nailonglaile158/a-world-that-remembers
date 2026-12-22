"""H1 round four. One unbounded sparse plane, interventions only on copies."""
import csv
from itertools import product
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'third'))
from cascade import (A, B, SOURCE, TRIGGER, FIRST, SECOND, REFLECTED, TRANSMITTED,
                     digits, flight, frames)
from verify_chain import reference

OUT = ROOT / 'results'
OUT.mkdir(exist_ok=True)

# (offset x, offset y, local x axis, local y axis, clock delay)
ROOT_GATE = (0, 0, (1,0), (0,1), 0)
CHAINS = (
    (10, -70, (1,0), (0,1), 88),
    (-65, 7, (-1,0), (0,-1), 88),
    (-47, -132, (-1,0), (0,1), 168),
    (-8, 69, (1,0), (0,-1), 168),
)
FOUR = (
    (94, -229, (0,-1), (1,0), 248),
    (171, -154, (0,1), (-1,0), 248),
    (-226, 91, (0,-1), (1,0), 248),
    (-149, 166, (0,1), (-1,0), 248),
)
FEED = ((-140,-144), (405,-464), (-460,401))
WIRES = {
    104: (REFLECTED,),
    113: ((-27,-32), (-28,-31)),
    273: ((132,-192), (133,-191), (-188,128), (-187,129)),
}
CASES = list(product((0,1), repeat=6))


def point(gate, p):
    x, y, u, v, _ = gate
    return x+u[0]*p[0]+v[0]*p[1], y+u[1]*p[0]+v[1]*p[1]


def initial(bits, gates, alternate=False, omit=None):
    feeds = FEED if gates == FOUR else FEED[:1]
    z = {p for i,p in enumerate(feeds) if i != omit}
    if bits[0]:
        z.add(FIRST)
    for i, gate in enumerate((ROOT_GATE,) + gates):
        local = A | B | SOURCE | {flight(TRIGGER, -gate[-1])}
        if bits[i+1]:
            port = (-44,45) if i==0 and gates==FOUR and not alternate else SECOND
            local |= {flight(port, -gate[-1])}
        z.update(point(gate,p) for p in local)
    assert len(z)==65+len(feeds)+sum(bits)-int(omit is not None)
    return z


def read(frame, gate):
    yes = point(gate, REFLECTED) in frame
    no = point(gate, TRANSMITTED) in frame
    return int(yes) if yes != no else -1


def targets(bits, gates, w):
    if gates == FOUR:
        return [1-a*b for a,b in zip(w,bits[2:])]
    pair = [1-a*b for a,b in zip(w,bits[2:4])]
    return pair + [1-a*b for a,b in zip(pair,bits[4:])]


def track(z, start, end, verify=True):
    h = list(frames(z, start, end))
    if verify:
        for t,(before,after) in enumerate(zip(h,h[1:]),start):
            assert reference(before,t)==after
            assert reference(after,t)==before
    return h


def outputs(h, start, gates):
    return [read(h[104+g[-1]-start],g) for g in gates]


def wires(h,t):
    return [int(p in h[t]) for p in WIRES[t]]


def save(file, rows):
    with (OUT/file).open('w', newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def run(gates,name):
    results, interventions = [], []
    end = 104+gates[-1][-1]
    for bits in CASES:
        z=initial(bits,gates)
        h=track(z,0,end)
        w=1-bits[0]*bits[1]
        assert read(h[104],ROOT_GATE)==w
        assert all(wires(h,t)==[w]*len(WIRES[t]) for t in WIRES if t<end)
        # Confirm an unobstructed path between the first and second splitters.
        if gates==FOUR:
            for t in range(113,273):
                assert ((t-140,81-t) in h[t])==bool(w)
                assert ((85-t,t-144) in h[t])==bool(w)
        actual=outputs(h,0,gates)
        n=4 if gates==FOUR else 2
        expected=targets(bits,gates,[w]*n)
        assert actual==expected
        results.append(dict(inputs=digits(bits),points=len(z),root=w,t113=digits(wires(h,113)),
                            t273=digits(wires(h,273)) if n==4 else '',
                            predicted=digits(expected),actual=digits(actual),
                            initial=' '.join('%d,%d'%p for p in sorted(z))))
        for t,links in WIRES.items():
            if t>=end:
                continue
            for k,p in enumerate(links):
                copy=track(h[t]^{p},t,end)
                changed=outputs(copy,t,gates)
                mask=[int(j*len(links)//n==k) for j in range(n)]
                target=targets(bits,gates,[w^m for m in mask])
                assert changed==target
                unaffected=[j for j in range(4) if not mask[j%n]]
                assert all(changed[j]==actual[j] for j in unaffected)
                interventions.append(dict(inputs=digits(bits),step=t,channel=k+1,
                                          x=p[0],y=p[1],action='remove' if w else 'add',
                                          original=digits(actual),predicted=digits(target),
                                          actual=digits(changed),other_changed=0))
    save(name+'.csv',results)
    save(name+'_flips.csv',interventions)
    print(name, len(results), 'primary and',len(interventions),'interventions verified',flush=True)


if __name__=='__main__':
    run(CHAINS,'chains')
    run(FOUR,'four')
