"""Additional link and local audit. Invoke with the winner's gate number (3)."""
from common import *
import subprocess
from build import flags
assert sys.argv[1]=='3'
lib.vote.restype=W
# Isolated prior implementation for comparison of legacy V1 (no board).
subprocess.run(flags+['-dynamiclib','src/v1.c','-o','build/v1.dylib'],check=True)
v1=ct.CDLL(str(work/'v1.dylib'));v1.atom.restype=W
def coord(b,i):
    x,y=divmod(i,b)
    return (b-1-x%b if x//b%2 else x%b)*b+y
log={}
for b in widths:
    initial(b);d=14*b*b
    parents=[lib.wire(i)[:17] for i in range(d)]
    single=[0]*d;cells=[0]*(b*b)
    for i,row in enumerate(parents):
        x,y=divmod(i,b)
        assert row==[(x-r)%(14*b)*b+y+s if 0<=y+s<b else -1 for r in (1,2) for s in range(-3,4)]+[i+s if 0<=y+s<b else -1 for s in (-2,2)]+[int(x==0)]
        p=[j for j in row[:7] if j>=0]
        assert len(p)==len(set(coord(b,j) for j in p))
        for j in p:single[j]+=1;cells[coord(b,j)]+=1
        for j in row[:-1]:
            if j<0:continue
            u,v=divmod(coord(b,i),b);a,t=divmod(coord(b,j),b)
            assert max(abs(u-a),abs(v-t))<=3
    assert min(single)==4 and min(cells)==56
    for inp in range(4):
        for rev in (0,1):
            initial(b,inp)
            z=inp
            for j in range(9):
                assert not play(tape(b,rev),1)
                z=4*(1-z//4)+(2,2,3,1)[z%4]
                assert lib.words()[:d]==[L[z]]*d
    log[b]=dict(slots=d,cells=b*b,incidences=sum(single),address_sha=sha(str([single,cells]).encode()))
# Full-ball coverage of one extra damaged pin, reflection and independent slow path.
probes=0
for x in range(4096):
    for p in ([x,E,1,2,3,0,7],[N,N,N,0,0,0,x],[0,0,x,N,N,0,N],[E,x,0,7]):
        a=view(p)
        for m in (a,mirror(a)):
            assert lib.vote(x,m,0)==v1.atom(x,m)
            dst=lib.vote(x,m,3)
            assert dst==lib.vote(x,a,3)==lib.atom(x,m)==lib.reference(x,m,0)&65535
            assert lib.vote(dst,m,3)==dst
            probes+=1
split={}
for k in (4,5):
    for noisy in (0,1):
        ok=0
        for ix in itertools.combinations(range(7),k):
            p=[(N if i in ix else 0)^noisy for i in range(7)]
            ok+=lib.vote(0,view(p),3)==N
        split[str((k,noisy))]=[ok,math.comb(7,k)]
print(log,probes,split)
store('audit.json',dict(address=log,local=probes,split=split))
