"""Round 14. A fixed array reads a column without being given its previous read count."""
import csv
from itertools import product
from multiprocessing import Pool
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'thirteenth'))
from share import (ADDR, START, H, PING, ECHO, address, bit, checked, column, debris,
                   gap, initial, memory, move, pattern, shifted)

EXTRA = 32
READ = START + 8*H
WINDOW = 7680
STOP = READ + WINDOW
DETECTORS = ((1258,-1514),(1260,-1516))


def save(name,rows):
    out = HERE/'results'
    out.mkdir(exist_ok=True)
    with (out/(name+'.csv')).open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def col(i,b,extra=EXTRA):
    return {(x,y-extra if y < -306 else y) for x,y in column(i,b)}


def packet(w,counts):
    return set.union(*(move(col(j,bit(w,j)),-4*counts[j],0) for j in ADDR))


def state(i,b):
    return address(i)+gap(i,b)+EXTRA


def place(k,z):
    # The slot order and spacing are fixed for every word, address and history.
    return move(z,H*k-4*(7-k),H*k)


def probes(i,k):
    # Aim the two possible return lanes at the same two cells for all slots.
    d = 1024+2*(7-k)
    t = d+696-state(i,1)
    q = (ECHO[0]+d+1,ECHO[1]-d-1)
    return {PING}|shifted({q},-t)


def hardware(i,probe):
    return set.union(*(place(k,initial(i)|(shifted(probes(i,k),-READ) if probe else set()))
                       for k in ADDR))


def snapshots(i,w,counts,probe,t):
    """Independent checkpoint formula. No state is changed by this function."""
    done = (t-START)//H
    chosen = 7-counts[i]
    positions = list(counts)
    positions[i] += int(chosen<done)
    want = shifted(packet(w,positions),t-START)
    for k in ADDR:
        r = state(i,bit(w,i)) if k==chosen and k<done else address(i)
        z = memory(r,0) | debris(i,t)
        if probe and t<=READ:
            z |= shifted(probes(i,k),t-READ)
        want |= place(k,z)
    return want


def decode(flying):
    xs = sorted({x for x,y in flying})
    assert len(xs)==8 and len(flying)==16
    counts,word = [],[]
    for j,x in enumerate(xs):
        back,front = sorted(y for a,y in flying if a==x)
        n,r = divmod(12+40*j-(x-front),4)
        g = front-back-EXTRA
        assert r==0 and n in range(9) and g in (gap(j,0),gap(j,1))
        counts.append(n)
        word.append(str(int(g==gap(j,1))))
    return ''.join(word),counts


def trial(args):
    i,w,counts,probe = args
    # Only the input depends on counts. Nothing is inserted after frame zero.
    z = hardware(i,probe)|shifted(packet(w,counts),-START)
    assert len(z)==80+16*probe
    hits = []
    local_hits = []
    sensors = [next(iter(place(k,{ECHO}))) for k in ADDR]
    for t in range(STOP+1):
        if t<STOP and t>=START and (t-START)%H==0 and t<=READ:
            want = snapshots(i,w,counts,probe,t)
            assert z==want,(args,t,z^want)
        for j,cell in enumerate(DETECTORS):
            if cell in z:
                hits.append((t-READ,j))
        if READ<=t<=READ+760:
            for k,s in enumerate(sensors):
                if s in z:
                    local_hits.append((k,t-READ))
        if t<STOP:
            z = checked(z,t)
    chosen = 7-counts[i]
    b = bit(w,i)
    tau = 696-state(i,b)
    expected = [(k,tau if k==chosen else 696-address(i)) for k in ADDR]
    assert sorted(local_hits)==(expected if probe else []),(args,local_hits)
    when = 1241+40*i+H*chosen+2*(1-b)
    assert hits==([(when,b)] if probe else []),(args,hits)
    want = snapshots(i,w,counts,probe,STOP)
    # Final readout rays may collide with one another. Check all non-probe
    # points, as well as the number of remaining points and the observed hits.
    assert want<=z and len(z-want)==16*probe,(args,want-z)
    dt = STOP-START
    flying = {(x,y) for x,y in z if -1232<=x+y-2*dt<=-320}
    recovered,after = decode(flying)
    target = list(counts)
    target[i] += 1
    assert after==target and recovered==pattern(w)
    return dict(column=i+1,word=pattern(w),before=''.join(map(str,counts)),
                probes=int(probe),slot=chosen+1,local_echoes=' '.join(str(v) for _,v in sorted(local_hits)),
                detected=hits[0][1] if hits else '',arrival=hits[0][0] if hits else '',
                restored=recovered,after=''.join(map(str,after)),steps=STOP,points=len(z))


def main():
    jobs = []
    for i,h,b in product(ADDR,ADDR,(0,1)):
        # For a fixed i,b, vary ONLY the horizontal shift of the addressed column.
        w = (105 & ~(1<<i))|(b<<i)
        counts = tuple(h if j==i else (3*j+i)%9 for j in ADDR)
        jobs.append((i,w,counts,True))
        if h in (0,7):
            jobs.append((i,w,counts,False))
    with Pool(5) as pool:
        rows = list(pool.imap_unordered(trial,jobs))
    save('fixed',sorted(rows,key=lambda r:(r['column'],r['word'],r['before'],r['probes'])))
    print(len(rows),'trials',sum(r['steps'] for r in rows),'steps')


if __name__=='__main__':
    main()
