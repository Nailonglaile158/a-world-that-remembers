"""Fixed-space, two-window search. A nonzero explicit code is required for both values."""
from itertools import combinations,product
import random
from engine import *
from search import write
from local_search import WORDS,MAJ,INPUTS,initial


def find_window(timeline,target):
    best=None
    for lo in range(4,33):
        mask=0
        for hi in range(lo,33):
            mask |= timeline[hi]
            if mask & (255^target):break
            if mask==target:
                candidate=(hi-lo,hi,lo)
                if best is None or candidate<best:best=candidate
                break
    return None if best is None else (best[2],best[1])


def inspect(aux):
    streams={}
    for i,w in enumerate(WORDS):
        for t,s in enumerate(trace(initial(aux,w),32)):
            if t<4:continue
            for p in s:
                streams.setdefault(p,[0]*33)[t] |= 1<<i
    for p,ts in sorted(streams.items()):
        union=0
        for m in ts:union |= m
        if union!=255:continue
        w0=find_window(ts,255^MAJ)
        if w0 is None:continue
        w1=find_window(ts,MAJ)
        if w1 is not None:
            return dict(aux=encode(aux),port=encode({p}),lo0=w0[0],hi0=w0[1],lo1=w1[0],hi1=w1[1])
    return None


def main():
    cells=[p for p in product(range(-2,4),repeat=2) if p not in INPUTS+[(1,1)]]
    rng=random.Random(20261223)
    counts=[];passes=[]
    for n in range(9):
        extras=list(combinations(cells,n)) if n<=3 else sorted({tuple(sorted(rng.sample(cells,n))) for _ in range(512)})
        for extra in extras:
            r=inspect({(1,1)}|set(extra))
            if r:passes.append(r)
        counts.append(dict(extra=n,tested=len(extras),passes=len(passes)))
        write('window_counts.csv',counts)
        print('WINDOW',counts[-1],flush=True)
        if passes:
            write('window_candidates.csv',passes)
            break


if __name__=='__main__':main()
