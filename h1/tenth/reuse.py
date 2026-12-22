"""Separate controls: launch two pairs at the head of the same eight-site chain."""
from itertools import product
from propagation import GAPS, ECHO, PING, blanks, line, put, packet, move, shifted, checked, separated, save

N = 8
READ = 768


def trial(a, b, reference, probe=False):
    # reference predicts which circulating state the first message will leave.
    h = reference//2
    start = 128+h
    second = move(packet(b), h, -h)
    z = blanks(N) | packet(a) | shifted(second, -start)
    if probe:
        z |= shifted(set.union(*(put(i,{PING}) for i in range(N))),-READ)
    assert len(z) == 4*N+4+N*probe
    hits = [[] for _ in range(N)]
    for t in range(READ+129):
        if reference == a:
            for i in range(N):
                if t == 64*i + 48:
                    assert put(i,line([a],t)) <= z
                if t == 64*i + start:
                    assert put(i,second) <= z
                if t == 64*i + start+48:
                    assert put(i,line([a+b],t)) <= z
        if t == READ:
            before = separated(z,N,t)
            if reference == a:
                full = line([a+b]*N)
                full |= move(packet(a), t-4*N, t)
                full |= move(second, t-start-4*N, t-start)
                if probe:
                    full |= set.union(*(put(i,{PING}) for i in range(N)))
                assert z == full
        if 64 <= t-READ <= 112:
            for i in range(N):
                if put(i,{ECHO}) <= z:
                    hits[i].append(t-READ)
        if t < READ+128:
            z = checked(z,t)
    final = separated(z,N,READ+128)
    if reference == a:
        assert final == before == ' '.join([str(a+b)]*N)
        assert all(v == ([104-a-b] if probe else []) for v in hits)
    return dict(first=a, second=b, reference=reference, delay=start, probe=int(probe),
                at768=before, at896=final, hits=' '.join(str(v[0]) for v in hits if v))


if __name__ == '__main__':
    rows = [trial(a,b,a,r) for a,b in product(GAPS,repeat=2) if a+b<=32 for r in (False,True)]
    controls = [trial(a,b,0) for a,b in product(GAPS,repeat=2) if a+b<=32]
    save('reuse',rows)
    save('fixed_entry',controls)
    print(len(rows),'aligned runs;',sum(r['at896']==' '.join([str(r['first']+r['second'])]*N)
                                        for r in controls),'of',len(controls),'fixed entries matched.')
