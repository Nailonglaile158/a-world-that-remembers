"""Turn the two return paths into a persistent local difference at a fixed time."""
from receiver import (ADDR, START, READ, STOP, DETECTORS, H, hardware, checked, shifted,
                      packet, snapshots, memory, bit, pattern, move, save, product, Pool)

MARKERS = ((1002,-1766),(1130,-1646))
END = STOP+256


def marker(b,t):
    return move(memory(0,t),*MARKERS[b])


def trial(args):
    i,h,b = args
    w = (170 & ~(1<<i)) | (b<<i)
    counts = tuple(h if j==i else (j*5+2)%9 for j in ADDR)
    z = hardware(i,True)|marker(0,0)|marker(1,0)
    incoming = packet(w,counts)
    if h<0:
        # Remove the addressed pair, keeping the other seven columns.
        incoming = packet(w,[0]*8)
        incoming = {(x,y) for x,y in incoming if x!=-294+40*i}
    z |= shifted(incoming,-START)
    assert len(z)==(104 if h>=0 else 102)
    hits = []
    for t in range(END+1):
        if h>=0 and START<=t<=READ and (t-START)%H==0:
            assert z==snapshots(i,w,counts,True,t)|marker(0,t)|marker(1,t)
        for j,s in enumerate(DETECTORS):
            if s in z:
                hits.append((t-READ,j))
        if STOP<=t:
            for j,(x,y) in enumerate(MARKERS):
                local = {(u,v) for u,v in z if abs(u-x)<=6 and abs(v-y)<=6}
                expected = set() if h>=0 and j==b else marker(j,t)
                assert local==expected,(args,t,j,local,expected)
        if t<END:
            z = checked(z,t)
    flags = ''.join(str(int(marker(j,END)<=z)) for j in (0,1))
    decoded = {'11':'missing','01':'0','10':'1'}[flags]
    if h>=0:
        assert decoded==str(b)
        assert hits==[(1241+40*i+H*(7-h)+2*(1-b),b)]
        assert snapshots(i,w,counts,True,END)<=z
    else:
        assert decoded=='missing' and not hits
    return dict(column=i+1,word=pattern(w) if h>=0 else pattern(w)[:i]+'-'+pattern(w)[i+1:],
                prior=h if h>=0 else '',detector=hits[0][1] if hits else '',
                arrival=hits[0][0] if hits else '',remaining=flags,result=decoded,steps=END)


if __name__=='__main__':
    jobs = list(product(ADDR,ADDR,(0,1)))+[(i,-1,0) for i in ADDR]
    with Pool(5) as pool:
        rows = pool.map(trial,jobs)
    save('record',rows)
    print('record',len(rows))
