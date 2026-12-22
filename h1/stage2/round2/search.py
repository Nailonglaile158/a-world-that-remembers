"""Finite search. Freeze detector sets using only delta=0,2, then validate."""
import csv
from itertools import combinations
from engine import *


def write(name, rows):
    with (HERE/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader(); w.writerows(rows)


def detectors(core, entrance, orbit):
    paths={}
    for bit in (0,1):
        for d in (0,2):
            pulse=initial_pulse(entrance,d)
            assert not pulse & core
            h=trace((core if bit else set()) | pulse)
            if bit and any(local(h[t])!=orbit[t] for t in (112,116,120)):
                return None
            paths[bit,d]=h
    endpoints={b:set().union(*(paths[b,d][88]-local(paths[b,d][88]) for d in (0,2)))
               for b in (0,1)}
    ports={b:{p for p in endpoints[b]-endpoints[1-b] if max(map(abs,p))>=16}
           for b in (0,1)}
    if not all(ports.values()):
        return None
    for (bit,d),h in paths.items():
        hits=[any(h[t]&ports[b] for t in range(64,113)) for b in (0,1)]
        if hits!=[bit==0,bit==1]:
            return None
    return ports


def main():
    mask_tests()
    cores=[]
    for name,core in (('S',S),('A',A),('B',B)):
        orbit=trace(core)
        for phase in (0,2):
            c=orbit[phase]
            cores.append((name+str(phase),c,trace(c)))
    single=[{(-16,-16+k)} for k in range(-12,13,2)]
    double=[]
    for k in range(-12,13,2):
        for gap in (2,4,6,8):
            for k2 in range(-12,13,2):
                double.append({(-16,-16+k),(-16-gap,-16-gap+k2)})
    rows=[]
    for family,pulses in (('single',single),('double',double)):
        n=0
        for name,c,orb in cores:
            for entrance in pulses:
                n+=1
                ports=detectors(c,entrance,orb)
                if ports:
                    rows.append(dict(family=family,core_name=name,core=encode(c),
                                     entrance=encode(entrance),ports0=encode(ports[0]),ports1=encode(ports[1])))
        print(family,'tested',n,'cumulative passes',len(rows),flush=True)
        if rows:
            break
    if rows:
        write('candidates.csv',rows)
    else:
        print('No known-core candidate: next budget is normalized four-point oscillators.',flush=True)
    write('search_counts.csv',[dict(known_cores=len(cores),single=len(single)*len(cores),
                                   double_if_run=len(double)*len(cores),passes=len(rows))])


if __name__=='__main__':
    main()
