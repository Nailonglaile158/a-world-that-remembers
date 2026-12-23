"""Compare first-passage decisions with serial raw commits on independent fixtures."""
from direct import *
def tests():
    rng=Random(3200991)
    gates=whole=0
    for V in (K,VPLUS):
        for full in (0,1):
            guards(V,full)
            for w in (2,3):
                for j in range(2000):
                    bright=bool(j%2)
                    N=w*len(V)
                    m=sum(1<<i for i in rng.sample(range(N*(1+full)),rng.randrange(1,9)))
                    cur=xor(ref(w,bright),mask_words(m% (1<<N),V,w))
                    prev=xor(ref(w,not bright),mask_words(m>>N,V,w)) if full else EMPTY
                    keys=Priorities(rng,LB+RB+tuple(map(bit,V)))
                    seq=keys.order()
                    result=audit_pass(w,full,cur,prev,bright,seq)
                    if j<48:
                        assert literal(w,full,cur,prev,bright,seq)==result,(w,full,j)
                        whole+=1
                    a,b,e=result
                    res,why=move(w,full,1,cur,prev,bright,keys)
                    if why!='literal':
                        assert bool(res)==(not e and a==ref(w,not bright) and (not full or b==ref(w,bright))),(w,full,j,m,why)
                        if res:
                            assert res==(a,b)
                    gates+=1
    print('cross-check',whole,gates,flush=True)
    return [whole,gates]
if __name__=='__main__':
    tests()
