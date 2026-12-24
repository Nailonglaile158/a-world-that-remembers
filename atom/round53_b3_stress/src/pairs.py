from fixture import *
import time,collections
from concurrent.futures import ThreadPoolExecutor
def store(name,data):
    path=root/('zero_replay' if '--replay' in sys.argv else 'zero');path.mkdir(exist_ok=True)
    (path/name).write_text(json.dumps(data,indent=1)+'\n')
def paircheck():
    rad=fan=0
    started=time.monotonic()
    seen=set();roles=collections.Counter();stats=(ct.c_uint64*4)()
    for b in widths:
        initial(b)
        D=14*b*b
        def map_pair(i,j):
            sites={i:0,j:1}
            wire=[]
            for v in (i,j):
                z=lib.wire(v)[:17]
                for k in z[:16]:wire.append(-1 if k<0 else sites.setdefault(k,len(sites)))
                wire.append(z[16])
            # Only the signs of column and row offsets enter the backdrop.
            ys=[int(k%b>i%b) for k in sites]
            xs=[int((k//b-i//b)%(14*b) in (1,2)) for k in sites]
            return tuple(wire),tuple(ys),tuple(xs)
        for i in range(D):
            fan=max(fan,1+sum(j>=0 for j in lib.wire(i)[:16]))
            col,y=divmod(i,b)
            def cell(a):
                layer,r=divmod(a,b*b);x,y=divmod(r,b)
                return (b-1-x if layer%2 else x),y
            expected=[((col-k)%(14*b))*b+y+r if 0<=y+r<b else -1 for k in (1,2) for r in range(-3,4)]
            expected+=[i+r if 0<=y+r<b else -1 for r in (-2,2)]+[int(col==0)]
            assert lib.wire(i)[:17]==expected
            for offset,j in enumerate(lib.wire(i)[:16]):
                if j<0:continue
                a,t=cell(i);u,v=cell(j);rad=max(rad,abs(a-u),abs(t-v))
                assert abs(a-u)<=2 and abs(t-v)<=3
                roles['P' if offset<7 else 'U' if offset<14 else 'H']+=1
                seen.add(map_pair(i,j))
    assert len(seen)==402 and fan==17 and rad==3
    def evaluate(item):
        w,ys,xs=item;n=len(ys);local=(ct.c_uint64*4)()
        lib.pairs((I*34)(*w),n,(I*n)(*ys),(I*n)(*xs),local)
        return list(local)
    with ThreadPoolExecutor(5) as pool:rows=list(pool.map(evaluate,sorted(seen)))
    total=[sum(r[i] for r in rows) for i in range(3)]+[max(r[3] for r in rows)]
    assert total[0]==238323600
    extra=(ct.c_uint64*4)()
    for p,u,h,old,z in vectors:
        v=view(p,u,h)
        i=b*2+(0 if len(p)==4 else 3)
        for loc,j in enumerate(lib.wire(i)[:16]):
            if j<0:continue
            w,ys,xs=map_pair(i,j)
            vals=(W*36)()
            vals[0]=old
            for a,value in zip(w[:16],list(v.p)+list(v.u)+list(v.h)):
                if a>=0:vals[a]=value
            assert lib.atom(old,v)==lib.atom_fast(old,v)
            lib.special((I*34)(*w),vals,extra)
    store('G4_pairs.json',dict(seconds=time.monotonic()-started,topologies=len(seen),
          rad=rad,fan=fan,raw_pairs=roles,counts=total,D=list(extra)))

paircheck()
