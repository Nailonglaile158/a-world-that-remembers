"""Eight identical footprints in series. No initial horizontal offsets."""
from receiver import (ADDR, START, READ, H, STOP, DETECTORS, bit, checked, decode, hardware,
                      state, address, memory, debris, place, packet, pattern, probes, shifted,
                      move, save, Pool)
from record import marker,END

PITCH = 8*H
LAST = 7*PITCH
# Interleave visits to the target. Changing h changes upstream history writers only.
PRIORITY = (3,0,6,2,4,1,5)


def group(j,z):
    return move(z,PITCH*j,PITCH*j)


def trial(args):
    h,w = args
    seq = [7 if j in PRIORITY[:h] else 1 for j in range(7)]+[7]
    counts = [0]*8
    slots = []
    z = shifted(packet(w,counts),-START)
    for j,i in enumerate(seq):
        z |= group(j,hardware(i,False))
        slots.append(7-counts[i])
        counts[i] += 1
    read = LAST+READ
    end = LAST+END
    z |= group(7,marker(0,0)|marker(1,0))
    for k in ADDR:
        z |= group(7,place(k,shifted(probes(7,k),-read)))
    assert len(z)==552
    cells = [(x+LAST,y+LAST) for x,y in DETECTORS]
    hits = []
    for t in range(end+1):
        if t>=START and t<=read and (t-START)%PITCH==0:
            done = (t-START)//PITCH
            front = packet(w,[seq[:done].count(i) for i in ADDR])
            expected = shifted(front,t-START)|group(7,marker(0,t)|marker(1,t))
            for j,i in enumerate(seq):
                for k in ADDR:
                    r = state(i,bit(w,i)) if j<done and slots[j]==k else address(i)
                    part = memory(r,t)|debris(i,t)
                    if j==7:
                        part |= shifted(probes(7,k),t-read)
                    expected |= group(j,place(k,part))
            assert z==expected,(args,t,len(z^expected))
        for b,s in enumerate(cells):
            if s in z:
                hits.append((t-read,b))
        if t<end:
            z = checked(z,t)
    b = bit(w,7)
    assert hits==[(1241+40*7+H*(7-h)+2*(1-b),b)],hits
    for j,i in enumerate(seq):
        for k in ADDR:
            r = state(i,bit(w,i)) if slots[j]==k else address(i)
            assert group(j,place(k,memory(r,end)|debris(i,end)))<=z
    flags = ''.join(str(int(group(7,marker(v,end))<=z)) for v in (0,1))
    assert flags==('10' if b else '01')
    dt = end-START
    flying = {(x,y) for x,y in z if -1232<=x+y-2*dt<=-320}
    word,after = decode(flying)
    assert after==counts and word==pattern(w)
    return dict(order=''.join(str(i+1) for i in seq),word=pattern(w),prior=h,
                slots=' '.join(str(k+1) for k in slots),last_slot=slots[-1]+1,
                detector=hits[0][1],arrival=hits[0][0],remaining=flags,
                restored=word,counts=''.join(map(str,after)),steps=end,points=len(z))


if __name__=='__main__':
    with Pool(5) as pool:
        rows = pool.map(trial,[(h,233) for h in ADDR]+[(0,105),(7,105)])
    save('chain',rows)
    print(len(rows),'full chains')
