"""Independent starts, no injected signals. Identify 4-site rings from t=32 to t=64."""
import sys
from pathlib import Path
import random
from collections import Counter
import csv

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from run import walk, RULES, window, update

RULE=RULES["main"]
CORE=frozenset((x,y) for x in (-5,-2) for y in (-2,-1))

def coords(s):
    return ' '.join('%d,%d'%xy for xy in sorted(s))

def save(file,rows):
    with (HERE/file).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def rings(s):
    # Find the two orientations of the four corners. Keep only actual phase-0 cycles.
    for x,y in sorted(s):
        for w,h in ((3,1),(1,3)):
            if (x+w,y) in s and (x,y+h) in s and (x+w,y+h) in s:
                q=frozenset(((x,y),(x+w,y),(x,y+h),(x+w,y+h)))
                cycle=list(walk(q,RULE,4))
                if cycle[-1]==q and cycle[1]!=q:
                    yield q

def footprint(q):
    return tuple([q]+list(walk(q,RULE,3)))

def candidates(initial,frames):
    out=[]
    for q in rings(frames[0]):
        seq=footprint(q)
        if not all(seq[t%4]<=z for t,z in enumerate(frames)):
            continue
        # Background cannot share a processed 2x2 block with the orbit.
        isolated=True
        for t,z in enumerate(frames[:-1]):
            p=t%2
            occupied={((x-p)//2,(y-p)//2) for x,y in seq[t%4]}
            if any(((x-p)//2,(y-p)//2) in occupied for x,y in z-seq[t%4]):
                isolated=False
                break
        if isolated:
            out.append((q,not any(f<=initial for f in seq)))
    return out

def starts(width,n):
    rng=random.Random(20261223+width)
    grid=[(x,y) for y in range(-width//2,width//2) for x in range(-width//2,width//2)]
    seen=set()
    for i in range(1,n+1):
        while True:
            z=frozenset(rng.sample(grid,width**2//4))
            if z not in seen:
                seen.add(z)
                yield i,z
                break

def main():
    data=[]
    found=[]
    for width,n in [(8,10000),(16,10000)]:
        counts=Counter()
        for idx,s in starts(width,n):
            frames=list(walk(s,RULE,64))[31:]
            items=candidates(s,frames)
            new=sum(f for q,f in items)
            counts[len(items),new]+=1
            data.append(dict(width=width,idx=idx,retained=len(items),new=new))
            for q,f in items:
                found.append(dict(width=width,idx=idx,ring=coords(q),new=int(f)))
        print(width,counts,flush=True)
        save("survey.csv",data)
        save("rings.csv",found)
if __name__=="__main__":
    main()
