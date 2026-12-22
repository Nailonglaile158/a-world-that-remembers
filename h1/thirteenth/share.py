"""Round 13. Multiple receivers per column in an arbitrary fixed order."""
import csv
from itertools import product
from multiprocessing import Pool
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'twelfth'))
from mixed import ADDR, bit, checked, label, memory, move, packet, pattern, shifted

START, H, END = 1024,768,760
PING, ECHO = (337,-336),(364,-363)
CROSS = (0,1,0,2,1,0,1,0)
ORDER = tuple(ADDR)
WEAVE = (0,1,0,2,3,1,4,2,5,6,3,7,5,4,7,6)
LARGE = tuple((3*k+j)%8 for j in ADDR for k in ADDR)


def save(name,rows):
    out = HERE/'results'
    out.mkdir(exist_ok=True)
    with (out/(name+'.csv')).open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def address(i):
    return 8+40*i


def gap(i,b):
    return 4+80*(7-i)+4*b


def column(i,b):
    x = -294+40*i
    return {(x,-306),(x,-306-gap(i,b))}


def result(i,b):
    return address(i)+gap(i,b)


def output(w,counts):
    return set.union(*(move(column(i,bit(w,i)),-4*counts[i],0) for i in ADDR))


def initial(i):
    a = address(i)
    return memory(0,0)|packet(a)|{(351,351),(351,351-a)}


def debris(i,t):
    a = address(i)
    return shifted({(-18,351),(351,-18),(-18,351-a),(351,-18-a)},t)


def origin(seq,k):
    return (H*k-4*seq[:k].count(seq[k]),H*k)


def at(seq,k,z):
    return move(z,*origin(seq,k))


def checkpoint(seq,w,t,read,probe):
    done = min(len(seq),(t-START)//H)
    counts = [seq[:done].count(i) for i in ADDR]
    z = shifted(output(w,counts),t-START)
    for k,i in enumerate(seq):
        r = result(i,bit(w,i))
        parts = memory(r if k<done else address(i),0)|debris(i,t)
        if probe:
            parts |= shifted({PING},t-read) if t<=read else shifted({ECHO},t-read-(696-r))
        z |= at(seq,k,parts)
    return z


def decode(flying):
    """Use only the 16 flying points. Common translation along (1,1) is immaterial."""
    xs = sorted({x for x,y in flying})
    assert len(xs)==8
    word,counts = [],[]
    for i,x in enumerate(xs):
        back,front = sorted(y for px,y in flying if px==x)
        dist = front-back
        assert dist in (gap(i,0),gap(i,1))
        word.append(str(int(dist==gap(i,1))))
        n,residue = divmod(12+40*i-(x-front),4)
        assert residue==0 and 0<=n<=8
        counts.append(n)
    return ''.join(word),counts


def trial(args):
    seq,w,probe = args
    counts = [seq.count(i) for i in ADDR]
    assert sum(counts)==len(seq) and max(counts)<=8
    read = START+H*len(seq)
    stop = read+END
    z = shifted(output(w,[0]*8),-START)
    sensors = []
    for k,i in enumerate(seq):
        loc = initial(i)
        if probe:
            loc |= shifted({PING},-read)
        z |= at(seq,k,loc)
        sensors.append(next(iter(at(seq,k,{ECHO}))))
    assert len(z)==16+(8+probe)*len(seq)
    hits = [[] for _ in seq]
    for t in range(stop+1):
        if (START<=t<=read and (t-START)%H==0) or t==stop:
            want = checkpoint(seq,w,t,read,probe)
            assert z==want,(seq,w,t,z^want)
        if t>=read:
            for k,s in enumerate(sensors):
                if s in z:
                    hits[k].append(t-read)
        if t<stop:
            z = checked(z,t)
    assert hits==[([696-result(i,bit(w,i))] if probe else []) for i in seq]
    decoded = ''.join(str(int(h[0]%8==0)) for h in hits if h)
    if probe:
        assert decoded==''.join(pattern(w)[i] for i in seq)
    # Isolate the outgoing signal, then hide the time and layout from the decoder.
    dt = stop-START
    flying = {(x,y) for x,y in z if -1200<=x+y-2*dt<=-320}
    recovered,histogram = decode(flying)
    assert recovered==pattern(w) and histogram==counts
    rigid = any(flying==move(output(w,[0]*8),dt-4*j,dt) for j in range(9))
    assert rigid==(len(set(counts))==1)
    return dict(stations=len(seq),order=label(seq),message=pattern(w),probes=int(probe),
                counts=' '.join(map(str,counts)),steps=stop,points=len(z),
                echoes=' '.join(str(h[0]) for h in hits if h),decoded=decoded,
                recovered=recovered,read_counts=' '.join(map(str,histogram)),same_shape=int(rigid))


if __name__=='__main__':
    jobs = [(LARGE,105,True),(LARGE,170,False)]
    jobs += [(s,w,p) for s in (CROSS,ORDER,WEAVE,(0,)*8,(7,)*8)
             for w in (0,85,105,170,255) for p in (True,False)]
    jobs += [((i,i),w,True) for i in ADDR for w in (0,255)]
    jobs += [(CROSS,105^(1<<i),True) for i in ADDR]
    jobs += [(s,105,True) for s in ((0,0,1,1),(0,1,0,1),(1,0,1,0),(0,0,0,1))]
    with Pool(4) as pool:
        rows = list(pool.imap_unordered(trial,jobs))
    save('runs',sorted(rows,key=lambda r:(r['stations'],r['order'],r['message'],r['probes'])))
    print(len(rows),sum(r['steps'] for r in rows))
