"""Second predeclared budget: normalized four-point periodic structures."""
from itertools import combinations, product
from engine import *
from search import detectors, write


def main():
    raw=periodic=tested=0
    passing=[]
    cells=list(product(range(5),repeat=2))
    for points in combinations(cells,4):
        if min(x for x,y in points) or min(y for x,y in points):
            continue
        for ox,oy in product((0,1),repeat=2):
            core={(x+ox,y+oy) for x,y in points}
            raw+=1
            h=trace(core,8)
            if not any(h[p]==core for p in (2,4,6,8)):
                continue
            periodic+=1
            orbit=trace(core)
            if any(local(s)!=s for s in orbit):
                continue
            for k in range(-12,13,2):
                entrance={(-16,-16+k)}
                tested+=1
                ports=detectors(core,entrance,orbit)
                if ports:
                    passing.append(dict(family='osc_single',core_name='o%d'%raw,
                                        core=encode(core),entrance=encode(entrance),
                                        ports0=encode(ports[0]),ports1=encode(ports[1])))
        if raw%2000==0:
            print('scanned',raw,'periodic',periodic,'probe tests',tested,'passes',len(passing),flush=True)
    write('oscillator_counts.csv',[dict(normalized=raw,periodic=periodic,probe_tests=tested,passes=len(passing))])
    if passing:
        write('oscillator_candidates.csv',passing)
    print('DONE',raw,periodic,tested,len(passing),flush=True)


if __name__=='__main__':
    main()
