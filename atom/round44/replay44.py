import sys
sys.dont_write_bytecode=True
# Independent anonymous decoder. No simulation module or private mapping imported.
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
from struct import unpack_from,pack
import json,re,zipfile
DIR=Path(__file__).resolve().parent

def ones(a):return bin(a).count('1')
def routes(e):
    x,y,z=e
    def omit(i,j):
        return tuple(k for k in [(i,j,0),(i,j,1),(i,j+1,0),(i+1,j,1)] if k!=e)
    return ((e,),omit(x,y),omit(x-z,y+z-1))

@lru_cache(None)
def wiring(l):
    adj=[set() for _ in range(2*l*l)]
    def index(x,y,z):return (y*l+x)*2+z
    for i in range(len(adj)):
        y,x=divmod(i//2,l)
        for line in routes((x,y,i%2)):
            for u,v,z in line:
                boxes=[(z,2,-1,1),(1-z,1,-1,2) if z else (1,3,-1,0)]
                for a,end,low,high in boxes:
                    for b in range(max(0,u-2),min(l,u+end+1)):
                        for c in range(max(0,v+low),min(l,v+high+1)):
                            j=index(b,c,a)
                            if j!=i:adj[i].add(j);adj[j].add(i)
    return adj

class Local:
    def __init__(self,e):
        self.l=e['side'];self.w=e['width'];self.m=18 if self.w==24 else 42
        centers=[0,260344,247751];aux=[0,15,51]
        self.low=centers
        self.codes=centers if self.m==18 else [centers[i]+(centers[i-1]<<18)+(aux[i-2]<<36) for i in range(3)]
        self.adj=wiring(self.l)
        self.x=[int(p)+(int(d)<<self.m) for p,d in e['start']]
        assert len(self.x)==2*self.l**2 and all(0<=a<2**self.w for a in self.x)
    def snapshot(self):
        return b''.join(v.to_bytes(self.w//8,'little') for v in self.x)
    def noise(self,h):
        i,b=divmod(h,self.w);self.x[i]^=1<<b
    def possible(self):return 0
    @lru_cache(8192)
    def decode(self,x):
        a=x%262144
        short=next((i for i,c in enumerate(self.low) if ones(c^a)<=5),3)
        v=x%(1<<self.m)
        seq=sorted((ones(c^v),i) for i,c in enumerate(self.codes))
        r=short
        if self.m>18:r=seq[0][1] if seq[0][0]<=14 and seq[0][0]<seq[1][0] else 3
        d=x>>self.m
        if self.w==72:
            d=sum(1<<b for b in range(6) if ones(d&sum(1<<(b+6*t) for t in range(5)))>2)
        return r,short if short==r else 3,d
    def evaluate(self,i,r):
        y,x=divmod(i//2,self.l);e=(x,y,i%2)
        readings={};votes={};vertices={}
        def read(h):
            if h in readings:return readings[h]
            a,b,z=h
            if 0<=a<self.l and 0<=b<self.l:
                _,t,w=self.decode(self.x[2*(b*self.l+a)+z])
                ahead=(t-r)%3==1
            else:w=0;ahead=False
            u,v,c,d,f,g=[w>>k&1 for k in range(6)]
            left=u+2*(v^c)+4*d+8*(f^g)
            right=v+2*(u^c)+4*f+8*(d^g)
            readings[h]=(right,left,True) if ahead else (left,right,False)
            return readings[h]
        def count(q,layer):
            total=0
            for path in routes(q):
                val=0
                for h in path:
                    data=read(h);val^=data[layer]
                    if layer and data[2] and grad(h):val^=15
                total+=ones(val)
            return int(total>=7)
        def vote(q):
            if q not in votes:votes[q]=count(q,0)
            return votes[q]
        def vertex(x,y):
            if (x,y) not in vertices:
                a,b,c,d=(vote((x+j,y,0)) for j in (-2,-1,0,1))
                f,g,h,i=(vote((u,v,1)) for u in (x,x-1) for v in (y-1,y))
                vertices[x,y]=a*b*(1-f) ^ c*d ^ f*g*(1-b)*(1-c) ^ h*i*(1-a)*(1-b)
            return vertices[x,y]
        def grad(q):
            x,y,z=q
            return vertex(x,y)^vertex(x+1-z,y+z)
        def encode(a,b):return 9*(a+2*b+4*(a^b))
        v=vote(e);t=grad(e);w=count(e,1)
        return encode(w^t,v),t,encode(v,w)
    def event(self,i,c):
        assert c==0
        r,t,_=self.decode(self.x[i]);data=self.x[i]>>self.m
        if r==3:return 1,0,0,0
        out=(0,0,0)
        if t==3:z=2
        else:
            visible={self.decode(self.x[h])[1] for h in self.adj[i]}
            if 3 in visible:z=3
            elif (r-1)%3 in visible:z=4
            else:
                z=5;out=self.evaluate(i,r);r=(r+1)%3
                data=sum(out[0]<<(6*k) for k in range((self.w-self.m)//6))
        self.x[i]=self.codes[r]+(data<<self.m)
        return (z,)+out

class Planes:
    def __init__(self,e):
        self.l=e['side'];n=self.n=self.l**2
        self.s=[[x]*n for x in e['start']]
        self.touch=[n-1] if e['width']==1 else [n-1,n-2,n-1-self.l]
        self.nbr=[]
        for h in range(n):
            y,x=divmod(h,self.l)
            self.nbr.append([b*self.l+a for a,b in ((x+1,y),(x,y-1),(x-1,y),(x,y+1))
                             if 0<=a<self.l and 0<=b<self.l])
    def snapshot(self):
        return b''.join(sum(v<<j for j,v in enumerate(layer)).to_bytes((self.n+7)//8,'little')
                        for layer in self.s)
    def noise(self,h):
        a,b=divmod(h,self.n);self.s[a][b]^=1
    def pred(self,h):
        if h<self.l:return h-1
        if h%self.l==0:return h-self.l
        return None
    def reach(self,a,v):
        vec=self.s[a]
        if vec[0]==v:return True
        have={j for j,x in enumerate(vec) if x==v}
        while True:
            length=len(have)
            for j in range(1,self.n):
                if j in have:continue
                if self.pred(j) in have or sum(z in have for z in self.nbr[j])>=2:have.add(j)
            if length==len(have):return all(t in have for t in self.touch)
    def possible(self):
        return int(any(all(self.reach(2-d+i,self.s[d+i][0]^(d//2)) for i in (0,1)) for d in (0,2)))
    def event(self,i,c):
        a,h=divmod(i,self.n);vec=self.s[a]
        if h:
            old=vec[h]
            if c:
                assert self.pred(h) is not None
                vec[h]=vec[self.pred(h)]
            elif sum(vec[j]!=old for j in self.nbr[h])>=2:vec[h]^=1
            return 6+int(old!=vec[h]),vec[h],0,0
        assert not c
        d=a-a%2;ok=True
        for j in range(2):
            for t in self.touch:
                if self.s[2-d+j][t]^self.s[d+j][0]!=d//2:ok=False
        if ok:
            # Both conditions imply that each selected source toggles.
            for j in range(2):self.s[d+j][0]^=1
        return 8+int(ok),self.s[d][0],self.s[d+1][0],self.possible()

def replay(path):
    with zipfile.ZipFile(path) as z:
        assert sorted(z.namelist())==['BLIND_SPEC.md','actions.bin','flips.bin','index.json']
        assert not z.comment and all(not t.comment and not t.extra for t in z.infolist())
        assert z.testzip() is None
        spec=z.read('BLIND_SPEC.md').decode()
        info=z.read('index.json').decode()
        for s in (spec,info):
            assert not re.search(r'(?i)\b(?:p|j|j5|m1|v9m4|hold|turn|copy|r\d+|agy|stage\d*)\b|[a-f0-9]{64}|阶段|轮次|预期|斜率|反例|上帝原子|盲审|答案',s)
        cases=json.loads(info);act=z.read('actions.bin');noise=z.read('flips.bin')
    seen=set();lines=[];fa=aa=0
    for e in cases:
        assert set(e)=={'id','kind','side','width','start','windows'}
        name=e['id'];assert name not in seen and name.isdigit();seen.add(name)
        model=(Local if e['kind']==0 else Planes)(e)
        typ=sha256()
        def snap(p):
            lines.append(' '.join((name,str(t),str(p),sha256(model.snapshot()).hexdigest())))
        for t,(fp,fc,ap,ac) in enumerate(e['windows'],1):
            assert fp==fa and ap==aa
            for _ in range(fc):
                model.noise(unpack_from('<I',noise,fa)[0]);fa+=4
            typ.update(pack('<IIH',t,0,65535)+bytes([0,0,0,0,model.possible()]))
            snap(0)
            for p in range(1,ac+1):
                h,c=unpack_from('<HB',act,aa)
                assert c in (0,1)
                z=model.event(h,c)
                typ.update(pack('<II',t,p)+act[aa:aa+3]+bytes(z));aa+=3
            if ac:snap(ac)
        lines.append(name+' stream '+typ.hexdigest())
    assert len(act)==aa and len(noise)==fa
    print('cases, records, actions, flips',len(seen),len(lines),aa//3,fa//4)
    return ('\n'.join(lines)+'\n').encode()

if __name__=='__main__':
    if not __debug__:raise RuntimeError
    raw=replay(DIR/'AGY-blind.zip')
    wanted=(DIR/'frames.sha256').read_bytes()
    if raw!=wanted:
        print(next(((x,y) for x,y in zip(raw.splitlines(),wanted.splitlines()) if x!=y),'length'))
        raise ValueError('different replay')
    print('byte matched',len(raw),sha256(raw).hexdigest())
