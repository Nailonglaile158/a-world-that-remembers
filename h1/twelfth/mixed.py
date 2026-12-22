"""H1 round 12. A shared signal and eight independently written receivers."""
import csv
from itertools import product
from multiprocessing import Pool
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'eleventh'))
from context import ADDR, bit, checked, move, packet, shifted
from propagation import memory

ORDER = tuple(ADDR)
SHUFFLE = (3,0,6,5,2,1,4,7)
LAUNCH, READ, STOP = 768, 1792, 2048
PING, ECHO = (121,-120), (148,-147)


def save(name, rows):
    out = HERE/'results'
    out.mkdir(exist_ok=True)
    with (out/(name+'.csv')).open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def at(k,z):
    return move(z,64*k,64*k)


def address(i):
    return 8*(i+1)


def gap(i,b):
    return 4+24*(7-i)+4*b


def column(i,b):
    x = -70+8*i
    return {(x,-82),(x,-82-gap(i,b))}


def message(w):
    return set.union(*(column(i,bit(w,i)) for i in ADDR))


def pattern(w):
    return format(w,'08b')[::-1]


def label(p):
    return ''.join(str(i+1) for i in p)


def prepare(k,i):
    return at(k,memory(0,0)|packet(address(i)))


def expected(k,i,b,t,probe=True):
    """Contribution to the full plane at one of three checkpoints."""
    assert t in (LAUNCH,READ,STOP)
    a = address(i)
    r = a+gap(i,b)
    world = at(k,memory(a if t==LAUNCH else r,0)|move(packet(a),t-4,t))
    world |= move(column(i,b), t-LAUNCH-(4 if t>=READ else 0),t-LAUNCH)
    if probe:
        point = shifted({PING},t-READ) if t<=READ else shifted({ECHO},t-READ-(264-r))
        world |= at(k,point)
    assert len(world)==8+probe
    return world


def full(args):
    seq,w,probe = args
    assert sorted(seq)==list(ADDR)
    # Put one whole signal on the plane, irrespective of the address permutation.
    z = shifted(message(w),-LAUNCH)
    for k,i in enumerate(seq):
        z |= prepare(k,i)
        if probe:
            z |= at(k,shifted({PING},-READ))
    assert len(z)==64+8*probe
    hits = [[] for _ in ADDR]
    sensors = [next(iter(at(k,{ECHO}))) for k in ADDR]
    for t in range(STOP+1):
        if t in (LAUNCH,READ,STOP):
            want = set.union(*(expected(k,i,bit(w,i),t,probe) for k,i in enumerate(seq)))
            assert z==want,(seq,w,t,z^want)
        if t>=READ:
            for k,s in enumerate(sensors):
                if s in z:
                    hits[k].append(t-READ)
        if t<STOP:
            z = checked(z,t)
    assert hits==[([264-address(i)-gap(i,bit(w,i))] if probe else []) for i in seq]
    decoded = ''.join(str(int(h[0]%8==0)) for h in hits if h)
    if probe:
        assert decoded==''.join(pattern(w)[i] for i in seq)
    return dict(order=label(seq),message=pattern(w),probes=int(probe),
                times=' '.join(str(h[0]) for h in hits if h),output=decoded,points=len(z))


def main():
    jobs = [(SHUFFLE,w,True) for w in range(256)]
    jobs += [(p,w,r) for p in (ORDER,ORDER[::-1],SHUFFLE)
             for w in (0,85,170,255,105) for r in (True,False) if not (r and p==SHUFFLE)]
    with Pool(4) as pool:
        rows = pool.map(full,jobs)
    save('whole',rows)
    print('whole planes:',len(rows))


if __name__=='__main__':
    main()
