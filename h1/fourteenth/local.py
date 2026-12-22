"""Finite local checks for column transport, independent of the output circuit."""
from receiver import (ADDR, EXTRA, H, address, checked, col, gap, move, memory,
                      product, save)


def audit(i,b,extra,active):
    a = address(i)
    r = a+gap(i,b)+extra
    z = memory(a,0)
    if active:
        z |= col(i,b,extra)
    touched = set()
    for t in range(H):
        for x,y in z:
            # Translate each block's top-left corner into the frame of the
            # freely flying even/even inputs. Only these blocks can interact.
            touched.add((x-t-(x-t)%2,y-t-(y-t)%2))
            assert -1200<=x+y<=1212 and 8<=x-y<=612
        z = checked(z,t)
    want = memory(a,0)
    if active:
        want = memory(r,0)|move(col(i,b,extra),H-4,H)
    assert z==want
    for s in (a,r):
        for t in range(4):
            assert checked(memory(s,t),t)==memory(s,t+1)
            assert all(-4<=x+y<=2 and 8<=x-y<=612 for x,y in memory(s,t))
    count = 0
    failures = []
    for j,c,diff in product(ADDR,(0,1),range(-7,9)):
        if i==j:
            # A previously read column has already shifted once more.
            # It cannot arrive one step below the current offset.
            if active or diff in (0,1):
                continue
        free = move(col(j,c,extra),-4*diff,0)
        count += 1
        if free & touched:
            failures.append(f'{j+1}/{c}/{diff}')
    if extra==EXTRA:
        assert not failures
    return dict(extra=extra,column=i+1,phase='active' if active else 'bypass',
                bit=b if active else '',tested=count,overlaps=len(failures),
                examples=' '.join(failures))


if __name__=='__main__':
    rows = [audit(i,b,extra,active) for extra,i in product(range(0,33,4),ADDR)
            for b,active in [(0,False),(0,True),(1,True)]]
    save('local',rows)
    for d in range(0,33,4):
        sub = [r for r in rows if r['extra']==d]
        print(d,sum(r['tested'] for r in sub),sum(r['overlaps'] for r in sub))
