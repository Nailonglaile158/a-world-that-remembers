"""Exhaust all site, address and bit components. Prove compatible unions by block separation."""
from itertools import product
from math import factorial
from mixed import (ADDR, LAUNCH, READ, STOP, PING, ECHO, address, gap, column, at,
                   expected, prepare, checked, shifted, save)


def certify(probe):
    states = {}
    hits = {}
    sensors = {next(iter(at(k,{ECHO}))):k for k in ADDR}
    for k,i,b in product(ADDR,ADDR,(0,1)):
        z = prepare(k,i) | shifted(column(i,b),-LAUNCH)
        if probe:
            z |= at(k,shifted({PING},-READ))
        assert len(z)==8+probe
        states[k,i,b] = z
        hits[k,i,b] = []
    for t in range(STOP+1):
        occupied = {}
        for key,z in states.items():
            k,i,b = key
            if t in (LAUNCH,READ,STOP):
                assert z==expected(k,i,b,t,probe),(key,t)
            if t>=READ:
                for cell in z:
                    if cell in sensors:
                        assert sensors[cell]==k
                        hits[key].append(t-READ)
            # Two components can coexist iff BOTH station and address differ.
            # Check the exact phase-dependent 2x2 blocks before every update.
            phase = t%2
            blocks = {((x-phase)//2,(y-phase)//2) for x,y in z}
            for block in blocks:
                owners = occupied.setdefault(block,[])
                for other in owners:
                    assert other[0]==k or other[1]==i,(t,block,other,key)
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
    rows = certify(False)+certify(True)
    save('components',rows)
    print(len(rows),'components;',factorial(8)*256,'compatible cases per probe setting')
