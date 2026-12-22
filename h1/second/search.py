"""Find initial states with no interventions, no common incoming/outgoing block clashes."""
from channels import ports, free, advance, CORE, RULE, window, walk
from functools import lru_cache
W,R,E=ports()
idx={'W':W,'R':R,'E':E,'0':[(a,c) for a,b,c in R]}
@lru_cache(None)
def track(k,i):
    p,q=idx[k][i][:2]
    path=[p]+list(walk(p | (CORE if k in 'RE' else set()),RULE,16))
    if k in 'RW':
        assert path[-1]==CORE|q
    else:
        assert path[-1]==q
    return path

@lru_cache(None)
def legal(k,i,h,j,gap):
    p,q=idx[k][i][:2]
    a,b=idx[h][j][:2]
    # Outgoing particles must not intersect later incoming packets.
    for t in range(16*gap+16):
        left=track(k,i)[t] if t<16 else free(q,t-16)
        right=free(a,t-gap*16) if t<gap*16 else track(h,j)[t-gap*16]
        if {((x-t)//2,(y-t)//2) for x,y in left}&{((x-t)//2,(y-t)//2) for x,y in right}:
            return False
    return True

def search(order,prior=()):
    if len(order)==len(prior):
        yield prior
        return
    k=order[len(prior)]
    for i in range(len(idx[k])):
        if all(legal(h,j,k,i,gap) for gap,(h,j) in enumerate(prior[::-1],1)):
            yield from search(order,prior+((k,i),))

def seeds(steps):
    return [free(idx[k][j][0],-16*i) for i,(k,j) in enumerate(steps)]

def test(steps):
    parts=seeds(steps)
    s=set.union(*parts)
    for k,j in steps:
        p,q=idx[k][j][:2]
        if not p<=s:return False
        s=advance(s)
        if window(s)!=(CORE if k in 'RW' else set()) or not q<=s:
            return False
    return True

if __name__=='__main__':
    for order in ['WRE0WR']:
        n=0
        for steps in search(order):
            if test(steps):
                print(steps,seeds(steps))
                n+=1
                if n>=3:break
        print(order,n)
