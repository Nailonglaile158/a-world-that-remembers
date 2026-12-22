"""Small collision-cell search. Truth-table masks are search criteria only."""
from itertools import combinations,product
from engine import *
from search import write

INPUTS=[(0,0),(1,0),(0,1)]
WORDS=[''.join(w) for w in product('01',repeat=3)]
MAJ=sum(1<<i for i,w in enumerate(WORDS) if w.count('1')>=2)


def initial(aux,word):
    s=set(aux)
    for j,v in enumerate(word):
        if v=='?':continue
        p=INPUTS[j] if v=='1' else (80+4*j,80)
        assert p not in s
        s.add(p)
    return s


def main():
    mask_tests()
    cells=[p for p in product(range(-2,4),repeat=2) if p not in INPUTS+[(1,1)]]
    counts=[];candidates=[]
    for n in range(4):
        tested=0
        for extra in combinations(cells,n):
            aux={(1,1)}|set(extra)
            masks={}
            for i,w in enumerate(WORDS):
                h=trace(initial(aux,w),32)
                for t in range(4,33):
                    for p in h[t]:
                        masks[t,p]=masks.get((t,p),0)|(1<<i)
            good={b:{} for b in (0,1)}
            for (t,p),m in masks.items():
                for b,target in ((0,255^MAJ),(1,MAJ)):
                    if m==target:
                        good[b].setdefault(p,[]).append(t)
            for p in good[0].keys() & good[1].keys():
                t0=min(good[0][p]);t1=min(good[1][p])
                candidates.append(dict(aux=encode(aux),port=encode({p}),t0=t0,t1=t1))
            tested+=1
        counts.append(dict(extra=n,cases=tested,passes=len(candidates)))
        write('local_counts.csv',counts)
        print('LOCAL',counts[-1],flush=True)
        if candidates:
            candidates.sort(key=lambda r:(max(r['t0'],r['t1']),r['port'],r['aux']))
            write('local_candidates.csv',candidates)
            break


if __name__=='__main__':main()
