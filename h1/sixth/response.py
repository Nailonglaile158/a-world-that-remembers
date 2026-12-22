"""Three identical probes on H1's unbounded lattice. Fixed initial conditions."""
from pathlib import Path
import sys
import csv
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "fifth"))
from feedback import SE, SW, NE, NW, local, B, trace, certify, log, flight
from cascade import frames

OUT = ROOT / 'results'
OUT.mkdir(exist_ok=True)
ENTRY = (12, 12)
AUX = (-11, -11)
ECHO = (16, 16)  # SE-bound feedback at t=450
BOUNCE, THROUGH = (77, 77), (116, 116)
GAP = 720
REBUILD = 1088


def mirror(k, distance):
    phase = (-distance) % 4
    four = list(frames(B, 0, phase))[-1]
    return {local(p, k, distance) for p in four}


TARGET = mirror(SE, 96)


def foundation(m=127):
    return (mirror(SE,96) | mirror(NW,96) | mirror(SW,m) | mirror(NE,m) | {AUX})


def reset_packet():
    # Work backwards from the desired four sites and a fifth point flying away.
    desired = TARGET | {(102,91)}
    reverse = list(frames(desired, 1, 41))[-1]
    packet = {flight(p,40-REBUILD) for p in reverse}
    assert trace(packet,0,REBUILD)[-1] == desired
    return packet


def input_at(t):
    assert t%4 == 0
    return flight(ENTRY,-t)


def read(z):
    return {(True,False):'R',(False,True):'T',(False,False):'-',(True,True):'?'}[
        BOUNCE in z, THROUGH in z]


def region(z):
    return {p for p in z if 90<=p[0]<102 and 94<=p[1]<106}


def coords(z):
    return ' '.join('%d,%d'%p for p in sorted(z))


def save(name, rows):
    with (OUT/name).open('w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)


def trial(n=3, packet=frozenset(), omit=None, cut=False):
    z = foundation() | packet | {input_at(i*GAP) for i in range(n) if i!=omit}
    end = (n-1)*GAP+104
    if not cut:
        return trace(z,0,end)
    h = trace(z,0,450)
    assert ECHO in h[-1]
    return h[:-1]+trace(h[-1]-{ECHO},450,end)


def run():
    packet = reset_packet()
    rows = []
    cases = [('rebuild',3,packet,None,False),('no_rebuild',3,set(),None,False),
             ('cut',2,set(),None,True),('no_second',2,set(),1,False),
             ('cut_no_second',2,set(),1,True),('no_third',3,packet,2,False)]
    cases += [('omit_reset_%d'%i,3,packet-{p},None,False)
              for i,p in enumerate(sorted(packet),1)]
    for name,n,pkg,omit,cut in cases:
        h = trial(n,pkg,omit,cut)
        for i in range(n):
            t=i*GAP
            arrived=all((12+j,12+j) in h[t+j] for j in range(85))
            rows.append(dict(case=name,trial=i+1,entry_t=t,arrived=int(arrived),
                             target=coords(region(h[t])),read_t=t+104,
                             output=read(h[t+104]),points=len(h[0]),initial=coords(h[0])))
        print(name,[(r['arrived'],r['output']) for r in rows[-n:]])
        if name in ('rebuild','no_rebuild','cut'):
            assert all(r['arrived'] for r in rows[-n:])
            assert ''.join(r['output'] for r in rows[-n:])=={
                'rebuild':'RTR','no_rebuild':'RTT','cut':'RR'}[name]
        if name=='rebuild':
            assert h[REBUILD] >= TARGET | {(102,91)}
            assert [region(h[t]) for t in (0,GAP,2*GAP)]==[TARGET,set(),TARGET]
            for dt in range(105):
                crop=lambda z:{p for p in z if 10<=p[0]<=120 and 10<=p[1]<=120}
                assert crop(h[dt])==crop(h[2*GAP+dt])
        if omit is not None:
            assert read(h[omit*GAP+104])=='-'
    save('probes.csv',rows)


def mediation():
    intact = trial(2)
    cut = trial(2,cut=True)
    assert intact[:450]==cut[:450]
    assert intact[450]^cut[450]=={ECHO}
    inside = lambda z:{p for p in z if max(map(abs,p))<=160}
    assert inside(intact[GAP])^inside(cut[GAP]) == TARGET
    rows=[]
    for label,h in [('feedback',intact),('cut',cut)]:
        start=h[GAP]
        only=region(start)
        assert only == (TARGET if label=='cut' else set())
        for variant,z in [('full',start),('swap',start^TARGET),('crop',only|{ENTRY}),
                          ('crop_swap',(only^TARGET)|{ENTRY})]:
            path=trace(z,GAP,GAP+104)
            val=read(path[-1])
            assert val==('R' if TARGET<=z else 'T')
            rows.append(dict(history=label,experiment=variant,step=GAP,
                             target=coords(region(z)),response=val))
        blank=trial(2,omit=1,cut=label=='cut')[-105]
        cert=certify(blank,GAP,4)
        assert not cert['center_events']
        rows.append(dict(history=label,experiment='no_probe_period_4',step=GAP,
                         target=coords(region(blank)),response='-'))
    for dy in (12,16):
        z=(intact[450]-{ECHO})|{(16,16+dy)}
        path=trace(z,450,824)
        assert read(path[-1])=='R' and region(path[270])==TARGET
        rows.append(dict(history='redirect',experiment='shift_y_%d'%dy,step=GAP,
                         target=coords(region(path[270])),response=read(path[-1])))
    save('local.csv',rows)


def timing():
    rows=[]
    for m in range(120,136):
        h=trace(foundation(m)|{ENTRY},0,GAP)
        merge=180+2*m
        arrival=merge+96
        assert log(h[merge])=='NE+SW' and log(h[merge+1])=='NW+SE'
        assert (96,96) in h[arrival]
        assert ENTRY not in h[-1]
        test=trace(h[-1]|{ENTRY},GAP,GAP+104)
        assert all((12+j,12+j) in test[j] for j in range(85))
        assert read(trace(h[-1],GAP,GAP+104)[-1])=='-'
        assert read(test[-1])==('T' if m%2 else 'R')
        rows.append(dict(distance=m,side_phase=(-m)%4,merge=merge,arrival=arrival,
                         phase_shift=(arrival-84)%4,target=coords(region(h[-1])),
                         response=read(test[-1])))
    save('timing.csv',rows)
    rows=[]
    for first in (False, True):
        h=trace(foundation()|({ENTRY} if first else set()),0,1004)
        for t in (720,740,760,800,840,856,880,900):
            test=trace(h[t]|{ENTRY},t,t+104)
            arrived=all((12+j,12+j) in test[j] for j in range(85))
            assert read(h[t+104])=='-'
            if arrived:
                assert read(test[-1])==('T' if first else 'R')
            rows.append(dict(first=int(first),t=t,arrived=int(arrived),
                             target=coords(region(h[t])),response=read(test[-1])))
    save('first.csv',rows)


if __name__=='__main__':
    run()
    mediation()
    timing()
    print('All checks passed')
