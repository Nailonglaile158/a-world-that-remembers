"""Composition proof for two groups. Change the partition of the common signal once."""
from itertools import product
from math import factorial
from multiprocessing import Pool
from mixed import ADDR, column, save
from forward import (LAUNCH, HANDOFF, READ, STOP, ECHO, PING, address, gap, guard,
                     remnants, packet, memory, move, place, checked, shifted)


def at_cut(key,t,probe,after=False):
    k,i,b = key
    a = address(i)
    r = a+gap(i,b)
    done = t>=READ or (t==HANDOFF and k<8)
    z = place(k,memory(r if done else a,0)) | remnants(k,a,t)
    if probe:
        h = shifted({PING},t-READ) if t<=READ else shifted({ECHO},t-READ-(264-r))
        z |= place(k,h)
    # At the handoff both partitions cover exactly the same 16 signal points.
    if (k>=8)==after:
        dx = {LAUNCH:0,HANDOFF:4,READ:8,STOP:8}[t]
        z |= move(column(i,b),t-LAUNCH-dx,t-LAUNCH)
    return z


def certify(probe):
    states,hits = {},{}
    sensors = {next(iter(place(k,{ECHO}))):k for k in range(16)}
    for k,i,b in product(range(16),ADDR,(0,1)):
        a = address(i)
        z = memory(0,0)|packet(a)
        if probe:
            z |= shifted({PING},-READ)
        if k<8:
            z |= guard(a)
        z = place(k,z)
        if k<8:
            z |= shifted(column(i,b),-LAUNCH)
        assert len(z)==6+probe+3*(k<8)
        states[k,i,b] = z
        hits[k,i,b] = []
    for t in range(STOP+1):
        occupied = {}
        for key,z in states.items():
            k,i,b = key
            if t in (LAUNCH,HANDOFF,READ,STOP):
                assert z==at_cut(key,t,probe,t>HANDOFF),(key,t)
                if t==HANDOFF:
                    # Analysis only. Across each complete permutation, subtracting
                    # the eight columns and reassigning them leaves the union fixed.
                    z = at_cut(key,t,probe,True)
            if t>=READ:
                for cell in z:
                    if cell in sensors:
                        assert sensors[cell]==k
                        hits[key].append(t-READ)
            phase = t%2
            for block in {((x-phase)//2,(y-phase)//2) for x,y in z}:
                owners = occupied.setdefault(block,[])
                for l,j,c in owners:
                    # Within a group, addresses are distinct. Between groups,
                    # even incompatible bit choices are checked for separation.
                    assert l//8==k//8 and (l==k or i==j),(key,(l,j,c),block,t)
                owners.append(key)
            if t<STOP:
                states[key] = checked(z,t)
    rows = []
    for (k,i,b),times in hits.items():
        r = address(i)+gap(i,b)
        assert times==([264-r] if probe else [])
        if probe:
            assert int(times[0]%8==0)==b
        rows.append(dict(probes=int(probe),site=k+1,column=i+1,bit=b,history=address(i),
                         result=r,echo=times[0] if probe else '',frames=STOP+1))
    return rows


if __name__=='__main__':
    with Pool(2) as pool:
        off,on = pool.map(certify,[False,True])
    save('two_components',off+on)
    print(len(off+on),'components;',factorial(8)**2*256,'compatible cases per probe setting')
