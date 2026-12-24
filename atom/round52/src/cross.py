"""Second schedule source: compile frozen RED loop with an address sink only.
Recheck evidence via architecture-2 reference for failures and selected fixtures."""
from g3 import *
import re
def cscheduler():
    red=literal("RED")
    loop=red[red.index('for(int pass=0;pass<16;pass++){'):red.index('idx++;nmove[pass]')]
    harness=kernel+b'\n'+br"""
int schedule(int b, int style,U seed,int *banned,int *hold,int *seq){
    B=b;U stream=mix(seed);int idx=0;
"""+loop.encode()+b'seq[idx++]=i;}}seq[idx++]=-1;}return idx;}\n'
    with tempfile.TemporaryDirectory(dir=G) as td:
        libpath=Path(td)/'audit.dylib'
        subprocess.run(['cc',*flags,'-x','c','-','-dynamiclib','-o',str(libpath)],input=harness,check=True)
        f=ct.CDLL(str(libpath)).schedule
        f.argtypes=[I,I,ct.c_uint64,ct.POINTER(I),ct.POINTER(I),ct.POINTER(I)]
        return f
def second(f,c):
    b=c['B'];n=b*b*14
    banned=(I*n)();hold=(I*n)()
    for i in range(n):
        l,rem=divmod(i,b*b);x,y=divmod(rem,b)
        banned[i]=int(((b-1-x) if l%2 else x)*b+y in c['holes'])
    for h in c['held']:hold[h]=1
    seq=array.array('i',[0])*(16*(n+1))
    end=f(b,c['style'],c['seed'],banned,hold,(I*len(seq)).from_buffer(seq))
    del seq[end:]
    return seq
def python_step():
    path=root.parent/'round52_1a'/'RULE_C12_SYMMETRIC.md'
    body=path.read_text().split('### 3.3')[1].split(chr(96)*3+'python')[1].split(chr(96)*3)[0]
    scope={}
    exec(compile(body,'reference-3.3','exec'),scope)
    return scope['step']
def replay(witness,seq):
    c=witness['spec'];b=c['B'];d=14*b*b
    inp=int(c['s'],2);cell=hist('cell');holes=set(c['holes'])
    w=[E if cell(b,i) in holes else L[inp] for i in range(d)]
    step=python_step()
    last=[L[inp]]*4;hits=[0,0];error=None;count=0;turn=0
    edge=[]
    for i in seq:
        if i<0:turn+=1;continue
        count+=1;x,y=divmod(i,b)
        def window(off,ys):
            return {k:w[((x-off)%(14*b))*b+y+k] for k in ys if 0<=y+k<b}
        z=step(w[i],window(1,range(-3,4)),window(2,range(-3,4)),window(0,(-2,2)),x==0)
        if z==w[i]:continue
        w[i]=z
        if x not in (0,7*b,3*b,10*b):continue
        j=(0,7*b,3*b,10*b).index(x)
        row=w[x*b:x*b+b];a,n=collections.Counter(row).most_common(1)[0]
        if a not in L or 2*n<=b or a==last[j]:continue
        v=L.index(last[j]);idx=L.index(a)
        expected=(6,6,7,5,2,2,3,1)[v]
        pair=j//2;side=hits[pair]%2
        edge.append([count,turn,i,j,idx])
        if idx!=expected or side!=j%2:
            error=dict(action=count,sweep=turn+1,address=i,watch=j,expected_side=side,
                       actual_side=j%2,expected_word=L[expected],actual_word=a,votes=n,row=row)
            break
        last[j]=a;hits[pair]+=1
    assert sha(binary(w))==witness['end_sha']
    assert edge==[e[:4]+[e[5]] for e in witness['edges'] if e[4]==0]
    return error
def binary(w):return struct.pack('<%dH'%len(w),*w)
def audit():
    f=cscheduler();t=time.monotonic();num=0;verified=[];total=0
    with gzip.open(G/'G3.jsonl.gz','rt') as stream:
        for (key,c),line in zip(cases(),stream):
            row=json.loads(line);assert key==row['key'] and c==row['spec']
            tape0=second(f,c)[:row['status'][7]+1]
            assert sha(tape0.tobytes())==row['prefix_sha']
            num+=1;total+=row['services']
            if row['error'] or c['r'] in (0,11,19,29):
                verified.append([key,replay(row,tape0)])
            if row['error']:break
    report=json.loads((G/'G3.json').read_text())
    assert num==report['cases'] and total==report['services']
    store('G3_cross.json',dict(cases=num,services=total,reference=verified,seconds=time.monotonic()-t))
if __name__=='__main__':audit()

