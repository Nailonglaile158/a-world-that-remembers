"""Two groups of eight. Compare preloaded deflection against the same setup without it."""
from multiprocessing import Pool
from mixed import (ORDER, SHUFFLE, PING, ECHO, address, gap, bit, pattern, label, move,
                   packet, shifted, memory, checked, message, save)

LAUNCH, READ, STOP = 2304,4864,5120


HANDOFF = LAUNCH+1064


def place(k,z):
    return move(z,128*k-4*(k//8),128*k)


def guard(a):
    return {(95,95-a)}


def remnants(k,a,t):
    # At t=56 a head-on pair is diagonal in a block and leaves sideways.
    if k<8:
        free = {(-18,-18),(95,-18-a),(-18,95-a)}
    else:
        free = move(packet(a),-4,0)
    return place(k,shifted(free,t))


def trial(args):
    first,second,w,protect,probe = args
    seq = first+second
    bits = [bit(w,i) for i in seq]
    initial = [address(i) for i in seq]
    final = [a+gap(i,b) for a,i,b in zip(initial,seq,bits)]
    p = message(w)
    z = shifted(p,-LAUNCH)
    sensors = []
    for k,a in enumerate(initial):
        q = memory(0,0)|packet(a)
        if k<8 and protect:
            q |= guard(a)
        if probe:
            q |= shifted({PING},-READ)
        z |= place(k,q)
        sensors.append(next(iter(place(k,{ECHO}))))
    assert len(z)==112+8*protect+16*probe
    hits = [[] for _ in seq]
    checks = []
    for t in range(STOP+1):
        if t==HANDOFF:
            middle = move(p,1060,1064)
            between = middle<=z
            if protect:
                for k,a in enumerate(initial):
                    middle |= place(k,memory(final[k] if k<8 else a,0)) | remnants(k,a,t)
                    if probe:
                        middle |= place(k,shifted({PING},t-READ))
                assert z==middle,(args,t,z^middle)
        if t in (LAUNCH,READ,STOP):
            expected = move(p,t-LAUNCH-(8 if t>=READ else 0),t-LAUNCH)
            intact = expected<=z
            matches = ''
            for k,a in enumerate(initial):
                r = final[k]
                local = place(k,memory(a if t==LAUNCH else r,0))
                matches += str(int(local<=z))
                expected |= local | remnants(k,a,t)
                if probe:
                    point = shifted({PING},t-READ) if t<=READ else shifted({ECHO},t-READ-(264-r))
                    expected |= place(k,point)
            checks.append((matches,intact))
            if protect:
                assert z==expected,(args,t,z^expected)
        if t>=READ:
            for k,s in enumerate(sensors):
                if s in z:
                    hits[k].append(t-READ)
        if t<STOP:
            z = checked(z,t)
    out = ''
    if protect and probe:
        assert hits==[[264-r] for r in final]
        out = ''.join(str(int(h[0]%8==0)) for h in hits)
        assert out==''.join(map(str,bits))
    return dict(first=label(first),second=label(second),message=pattern(w),
                guards=int(protect),probes=int(probe),points=len(z),
                correct_history=checks[0][0],input_intact=int(checks[0][1]),
                between_intact=int(between),correct_final=checks[1][0],output_intact=int(checks[2][1]),
                times=' '.join(','.join(map(str,h)) or '-' for h in hits) if probe else '',
                decoded=out)


if __name__=='__main__':
    jobs = [(p,q,w,g,r) for p,q in ((ORDER,ORDER[::-1]),(SHUFFLE,ORDER),(ORDER[::-1],SHUFFLE))
            for w in (0,85,170,255,105) for g,r in ((True,True),(True,False),(False,False))]
    with Pool(4) as pool:
        rows = pool.map(trial,jobs)
    save('forward',rows)
    print('two groups:',len(rows))
