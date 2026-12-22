"""Round five. Split, conditional reflections, recombination, feedback."""
from itertools import combinations, product
from pathlib import Path
import csv
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent/'third'))
from cascade import A, B, FIRST, SECOND, REFLECTED, TRANSMITTED, digits, flight, frames
from verify_chain import reference

OUT = ROOT/'results'
OUT.mkdir(exist_ok=True)
SPLIT, MERGE, PERIOD = 180, 436, 448
CASES = list(product((0,1), repeat=6))
SE, SW, NE, NW = range(4)


def orient(p, k):
    x, y = p
    return (1-x if k & 1 else x, 1-y if k & 2 else y)


def local(p, k, distance):
    x, y = p
    return orient((x+distance, y+distance+4), k)


def gate(k, distance, delay, inputs):
    # A directly arriving pulse replaces the emitter of round three.
    s = set(A | B)
    for active, port in zip(inputs, (FIRST, SECOND)):
        if active:
            s.add(flight(port, -delay))
    return {local(p,k,distance) for p in s}


def initial(b, shift=0):
    assert shift%4 == 0
    z = {(12,12), (-11,-11)}
    z.update(local(p,NW,96) for p in B)
    z.update(gate(SE,96,0,b[:2]))
    z.update(gate(SW,128,224,b[2:4]))
    z.update(gate(NE,128+shift,224+shift,b[4:]))
    assert len(z) == 30+sum(b)
    return z


def center(z):
    return {i for i in range(4) if orient((1,1),i) in z}


def log(z):
    return '+'.join(['SE','SW','NE','NW'][i] for i in sorted(center(z), reverse=True)) or '-'


def expected(b):
    w = 1-b[0]*b[1]
    left = w*(1-b[2]*b[3])
    right = w*(1-b[4]*b[5])
    return w, left, right, left*right


def trace(z, start, end):
    h = list(frames(z,start,end))
    for t,(x,y) in enumerate(zip(h,h[1:]),start):
        assert reference(x,t)==y
        assert reference(y,t)==x
    return h


def save(name, rows):
    with (OUT/name).open('w', newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)


def certify(z, t, period=PERIOD):
    """Prove a confined orbit plus escaping points by a finite geometric check."""
    assert t%2 == period%2 == 0
    core = {p for p in z if max(map(abs,p))<=160}
    far = z-core
    # Each far point has an outward component beyond the box.
    for p in far:
        assert any(abs(x)>160 and abs(y)>abs(x) for x,y in zip(p,flight(p,1)))
    # Each pair has a separating coordinate that will never close.
    for p,q in combinations(far,2):
        assert any(abs(a-b)>1 and (a-b)*(c-d)>= (a-b)**2
                   for a,b,c,d in zip(p,q,flight(p,1),flight(q,1)))
    orbit=trace(core,t,t+period)
    radius=max((max(map(abs,p)) for zt in orbit for p in zt),default=0)
    assert radius<159 and orbit[0]==orbit[-1]
    minimal=next(k for k in range(2,period+1,2) if orbit[k]==core)
    events=[(j,log(v)) for j,v in enumerate(orbit[:-1]) if center(v)]
    return dict(core=len(core),far=len(far),radius=radius,period=minimal,
                center_events=' '.join('%d=%s'%e for e in events))


def main():
    rows=[]
    for b in CASES:
        z=initial(b)
        w,l,r,f=expected(b)
        h=trace(z,0,1076)
        for k,t,dist,hit,miss in [(SE,104,96,w,1-w),(SW,328,128,l,w-l),(NE,328,128,r,w-r)]:
            assert (local(REFLECTED,k,dist) in h[t])==bool(hit)
            assert (local(TRANSMITTED,k,dist) in h[t])==bool(miss)
        assert center(h[180])==({SE,NW} if w else {NW})
        assert center(h[181])==({SW,NE} if w else {SE})
        assert center(h[436])==(({SW} if l else set())|({NE} if r else set()))
        assert center(h[437])==({SE,NW} if f else ({NE} if l else {SW} if r else set()))
        assert center(h[628])==({SE,NW} if f else set())
        cert=certify(h[628],628)
        assert cert['period']==(448 if f else 4)
        assert bool(cert['center_events'])==bool(f)
        if not any(b):
            assert h[0]==h[448]
        rows.append(dict(bits=digits(b),points=len(z),W=w,L=l,R=r,F=f,
                         **{'t%d'%t:log(h[t]) for t in (180,181,436,437,628,884,1076)},
                         **cert,initial=' '.join('%d,%d'%p for p in sorted(z))))
    save('network.csv',rows)
    print('64 complete trajectories verified, circulating:',sum(row['F'] for row in rows))


if __name__=='__main__':
    main()
