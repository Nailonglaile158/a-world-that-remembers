"""Independent full-torus replay, including all intermediate states of the selected constructions."""
from gate import INPUTS,S,Q,LEFT,RIGHT,initial,path,output
from search import seeds,search,test
from survey import save,coords,window,CORE
from pairs import doubles
import numpy as np

def dense(sparse,phase=0):
    a=np.zeros((256,256),dtype=np.uint8)
    for x,y in sparse[0]:
        a[128+y,128+x]=1
    for t,expected in enumerate(sparse):
        assert a.sum()==len(expected) and all(a[y+128,x+128] for x,y in expected)
        p=(t+phase)%2
        b=np.roll(a,(-p,-p),axis=(0,1))
        tl,tr,bl,br=[b[j::2,i::2] for j in range(2) for i in range(2)]
        one=tl+tr+bl+br==1
        diag=(tl==br)&(tr==bl)&(tl!=tr)
        views=tl,tr,bl,br
        new=[np.where(one,bits,old)^diag for old,bits in zip(views,views[::-1])]
        for arr,next_arr in zip(views,new):
            arr[:]=next_arr
        a=np.roll(b,(p,p),axis=(0,1))

def rewrite():
    steps=next(s for s in search('WRE0WR') if test(s))
    parts=seeds(steps)
    assert len(set.union(*parts))==14
    rows=[]
    for omit in (None,*range(6)):
        z=set.union(*(p for i,p in enumerate(parts) if i!=omit))
        h=path(z,96)
        dense(h)
        assert not window(z)
        assert max(abs(v) for frame in h for p in frame for v in p)<127
        if omit is None:
            ref=h
            assert [window(h[t]) for t in range(16,97,16)]==[CORE,CORE,set(),set(),CORE,CORE]
        elif omit in (1,3,5):
            t=(omit+1)*16
            assert ref[t]^h[t]==[{(-13,-9)},{(2,-9)},{(-13,6)}][omit//2]
        for i,t in enumerate(range(16,97,16)):
            rows.append(dict(omit='none' if omit is None else omit+1,step=t,operation=steps[i][0],
                             port_index=steps[i][1],packet_at_start=coords(parts[i]),
                             center=coords(window(h[t])),full=coords(h[t])))
    save('rewrite.csv',rows)
    print("Write, read, erase, empty read, rewrite, read verified, including 6 omissions",steps)

def verify_logic():
    for divert in (False,True):
        for x,y in INPUTS:
            bg=initial(S,x,y,divert)
            h=path(bg|{Q})
            dense(h)
            dense(path(bg))
            dense(path(h[56]^LEFT,48))
    for (width,i),s,z,qs in doubles():
        dense(path(s,64))
    print('Both input modes, probe omissions, core flips and 5 paired backgrounds verified')
if __name__=='__main__':
    rewrite()
    verify_logic()
