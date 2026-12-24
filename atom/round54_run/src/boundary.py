from fixture import *
from itertools import combinations
t=time.monotonic()
prior=root.parent/'round53_b3_stress/zero'
doc=json.loads((prior/'minimal.json').read_text())
moves=doc['stuck_moves']
def stuck(seq,slots=(0,1)):
    initial(6,slot=dict.fromkeys(slots,0));assert not play(seq);return lib.scan()
assert stuck(moves)==0 and board().hex()==doc['post']
out=[dict(B=6,locks=[0,1],actions=moves,active=0,post=board().hex(),edges=edges())]
assert all(stuck(seq)>0 for n in range(6) for seq in combinations(moves,n))
assert all(stuck(moves,[i]) for i in (0,1))
minimum=504
for i in range(504):
    seq=array.array('i',[j for j in range(504) if j!=i]+[-1])*8
    for x in L:
        initial(6,slot={i:x});assert not play(seq,1)
        minimum=min(minimum,lib.scan());assert minimum
d=json.loads((prior/'order_min.json').read_text())
for b,holes,delays in [(14,d['holes'],[12]),(14,[0,1,2,3,4,6],[13]),(18,list(range(8)),[17]),(18,list(range(7)),[15,17])]:
    initial(b,holes=holes)
    a=[x for x in tape(b,skip=delays) if x>=0 and lib.words()[x]!=E]
    assert play(a,1)==4
    a=a[:status()[7]+1]
    if delays==[12]:
        assert len(a)==1337
        a=d['actions'];assert len(a)==809
        for i in range(len(a)):
            initial(b,holes=holes)
            assert not play(a[:i]+a[i+1:],1)
    initial(b,holes=holes)
    assert not play(a[:-1],1)
    pre=board().hex();before=lib.scan()
    assert play(a[-1:],1)==4
    tail=edges();post=board().hex()
    assert a[-1]==7*b*b+b//2
    for m in (0,1,2):
        x=next(e for e in tail if e[4]==m and e[3]<2)
        assert x[0]==len(a) and x[3:7]==[1,m,6,b//2+1]
    if delays==[12]:assert (pre,post,tail)==(d['pre'],d['post'],d['log'])
    out.append(dict(B=b,holes=holes,delays=delays,actions=a,pre=pre,post=post,active_before=before,active=lib.scan(),edges=tail))
store('boundary.json',dict(data=out,seconds=time.monotonic()-t,single_min=minimum,subseq=63,deleted=809))
