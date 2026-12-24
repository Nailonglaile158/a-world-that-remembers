"""Separate write-protection and observer fixtures, no sampling."""
from common import *
def test():
    tic=time.monotonic()
    addon=compile_gate(['atom','oracle','pages'])
    data={}
    for b in widths:
        data[b]=[]
        for strip in (0,1):
            rec=(I*4)()
            addon.pagecheck(b,strip,rec)
            assert rec[0]==sum(rec[1:]) and all(rec)
            data[b].append(list(rec))
    # Exercise observation for all widths and all 4096 inputs.
    # One modified slot at the exact threshold. Projection-incompatible
    # inputs on s are retained, not treated as clean logical observations.
    checks=0
    for b in widths:
        initial(b)
        for prev in (0,1):
            for w in range(4096):
                i=lib.decode_b(w)
                hot=L[(1-prev)*4+((i&3) if i<24 else 0)]
                base=[hot]*(b//2)+[w]+[M]*(b//2-1)
                raw=(W*b)(*base)
                for t in [1,2,3]:
                    res=lib.checkrow(raw,t,prev)
                    if t!=3:assert res==(L.index(hot) if i<(8 if t==1 else 24) and L[i&7]==hot else -2)
                    checks+=1
        # One simultaneous four-bit flip dispersed across four slots.
        # Only the committed final row is observable. m and d may diverge.
        before=[0xef]*(b//2+1)+[M]*(b-b//2-1)
        for j in range(4):before[j]^=1
        raw=(W*b)(*before)
        assert lib.checkrow(raw,1,0)==-2 and lib.checkrow(raw,2,0)==6
        # exact tie and half quorum
        assert lib.checkrow((W*b)(*([9,11]*(b//2))),3,0)==-1
        assert lib.checkrow((W*b)(*([0xef,M]*(b//2))),1,0)==-2
    # An m / d divergence from a single legal code-neighbor.  Compare to
    # independent per-input construction on every control bit combination.
    store('pages.json',dict(counts=data,checks=checks,seconds=time.monotonic()-tic,
          page_bytes=os.sysconf('SC_PAGE_SIZE'),timing='not included in replay'))
if __name__=='__main__':test()

