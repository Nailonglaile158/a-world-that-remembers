import sys
sys.dont_write_bytecode=True
from run44 import verify,save,ROOT
from core44 import (setup,CODES,HIST,graph,fastgate,inspect_phase,five,cone,toward,grid,
                    passive,locked,predicate,transfer,touch,BS,LS)
import json,hashlib,struct,zipfile,random,collections
R=random.Random(440033)
cases=[]
def put(group,note,kind,side,width,start,tape):
    cases.append((group,note,dict(kind=kind,side=side,width=width,start=start),tape))
def indices(x):
    return [i for i in range(x.bit_length()) if x>>i&1]
def add_port(group,note,L,width,base,seq):
    _,words,x,y=setup(L)
    a=18 if width==24 else 42
    code=CODES if width==24 else HIST
    multi=17043521 if width==72 else 1
    assert width!=72 or multi==sum(1<<(6*i) for i in range(5))
    start=[[str(code[base%3]),str((0 if not w else (45 if base%2==0 else 54))*multi)] for w in words]
    tape=[]
    for flips,ops in seq:
        faults=[h*width+off+b for h,off,mask in flips for b in indices(mask)]
        tape.append((faults,[(op,0) for op in ops]))
    put(group,note,0,L,width,start,tape)

def gen_ports():
    for L in (10,14):
        _,_,x,y=setup(L)
        for w in (24,48,72):
            for txt,base,first,low in [('mid',3,x,2296),('triangle',3,y,967),
                      ('normalized',3,y,CODES[2]),('outer',3,y,975),('delayed',4,x,CODES[1])]:
                r=(base+int(x==first))%3
                prefix=[(x,0,1)] if txt=='delayed' else []
                seq=[(prefix,[first]),([(x,0,low^CODES[r])],[y,x,x])]
                if first==x:seq.append(([],[i for i in range(2*L*L) if i not in (x,y)]+[y,x]))
                add_port(0,txt,L,w,base,seq)
    L=10;_,_,x,y=setup(L)
    for w in (48,72):
        hits=[(h,b+6*j) for h,m in [(x,27),(x-19,3)] for b in indices(m) for j in range(3 if w==72 else 1)]
        for skip in range(-1,len(hits)):
            flips=[(h,42,1<<b) for t,(h,b) in enumerate(hits) if t!=skip]
            add_port(0,['vote',skip],L,w,4,[(flips,[x,y])])
    for w in (48,72):
        for a,b,t in [(0,1,14),(1,0,15),(0,2,13),(0,2,14)]:
            add_port(0,['distance',a,b,t],L,w,3,[([],[x] if a else []),
                     ([(x,0,toward(a,b,t)^HIST[a])],[x,y,x])])
    for L in (6,10,14,22):
        record=cone(L);x=record['X'];adj=graph(L,L,0)[0][x]
        for width in (48,72):
            for low in (2296,967,975,CODES[2]):
                seq=[([(x,0,low)],list(adj)+record['cone_trace']),
                     ([],list(range(x))+list(range(x+1,2*L*L))+[x]),
                     ([],record['return_trace'])]
                # Append multi-window disturbances to selected returned cuts.
                if low==975:
                    for _ in range(4):
                        seq.append(([(R.randrange(2*L*L),0,1<<R.randrange(width)) for j in range(7)],
                                    [R.randrange(2*L*L) for j in range(60)]))
                add_port(1,['resume',low],L,width,3,seq)

def gen_tiles():
    for side in BS:
        n=side*side
        def fill(layer,randomize=False):
            a=list(range(1,n))
            if randomize:
                R.shuffle(a);a.sort(key=lambda i:i%side+i//side)
            return [(layer*n+i,int(i%side==0 or i<side)) for i in a]
        for k in (1,3):
            for mix in (0,1):
                seq=[([] ,[(2*n,0),(n*mix,0),(0,0)])]
                for a in (0,2,0,2):
                    seq.append(([],fill(a+mix,mix)+[(n*(a^2),0)]+fill(a+1-mix,mix)+[(n*((a^2)+mix),0)]))
                for b in (0,1):
                    put(2,['handoff',mix,b],1,side,k,[b,0,b,0],seq)
            b=R.randrange(2);start=[b,0,b,0]
            tap=indices(touch(side,k))
            for name,seq in [
                ('source',[([n if k==3 else 0],[(0,0),(2*n,0)]),([],[])]),
                ('invert',[([0]+[2*n+h for h in tap],[(0,0),(3*n,0)])]),
                ('partial',[([],[(0,0)]+fill(1)),(tap,[(2*n,0)])])]:
                put(3,name,1,side,k,start,seq)
            tape=[]
            for t in range(7):
                ids=[R.randrange(4*n) for j in range(2*n)]
                flips=[h for h in range(4*n) if R.random()<.013]
                actions=[(i,int(bool(grid(side)[0][i][-1]) and R.random()<.5)) for i in ids]
                tape.append((flips,actions))
            put(3,'stream',1,side,k,start,tape)

class Reference:
    def __init__(self,e):
        self.w=e['width'];self.l=e['side'];self.kind=e['kind']
        if self.kind:
            self.s=[v*((1<<(self.l**2))-1) for v in e['start']]
            self.mask=touch(self.l,self.w)
        else:
            self.a=18 if self.w==24 else 42
            self.code=HIST if self.a==42 else CODES
            self.p,self.data=map(list,zip(*[map(int,t) for t in e['start']]))
            self.edges,self.src=graph(self.l,self.l,0)
            self.d=[0]*len(self.p)+[3];self.values=self.d[:-1]+[0]
            for i in range(len(self.p)):self.refresh(i)
    def refresh(self,i):
        self.d[i]=inspect_phase(self.p[i],self.a==42)[0]
        self.values[i]=five(self.data[i]) if self.w==72 else self.data[i]
    def flag(self):
        return int(not locked(self.l,self.s,self.mask)) if self.kind else 0
    def dump(self):
        if self.kind:return b''.join(s.to_bytes((self.l**2+7)//8,'little') for s in self.s)
        return b''.join((p+(v<<self.a)).to_bytes(self.w//8,'little') for p,v in zip(self.p,self.data))
    def flip(self,h):
        if self.kind:
            j,i=divmod(h,self.l**2);self.s[j]^=1<<i
        else:
            i,b=divmod(h,self.w)
            if b<self.a:self.p[i]^=1<<b
            else:self.data[i]^=1<<(b-self.a)
            self.refresh(i)
    def step(self,i,c):
        if self.kind:
            n=self.l**2;j,h=divmod(i,n)
            if h:
                old=self.s[j];self.s[j]=passive(self.l,old,h,c)
                return (6+int(old!=self.s[j]),(self.s[j]>>h)&1,0,0)
            a=j&2;allow=predicate(self.s,a,self.mask)
            if allow:transfer(self.s,a,1<<(n-1))
            return (8+int(allow),self.s[a]&1,self.s[a+1]&1,self.flag())
        z,r=inspect_phase(self.p[i],self.a==42)
        if r==3:return (1,0,0,0)
        out=(0,0,0)
        if z==3:f=2
        elif any(self.d[h]==3 for h in self.edges[i]):f=3
        elif any(self.d[h]==(r-1)%3 for h in self.edges[i]):f=4
        else:
            f=5;out=fastgate(i,self.d,self.values,self.src)
            self.data[i]=out[0]*(17043521 if self.w==72 else 1)
            r=(r+1)%3
        self.p[i]=self.code[r];self.refresh(i)
        return (f,*out)

def main():
    verify();gen_ports();gen_tiles()
    assert collections.Counter(c[0] for c in cases)=={0:64,1:32,2:32,3:32}
    R.shuffle(cases);ids=R.sample(range(100000,1000000),len(cases))
    actions=bytearray();flips=bytearray();index=[];private={};frames=[]
    for uid,(group,note,e,seq) in zip(ids,cases):
        name=str(uid);e.update(id=name,windows=[]);index.append(e)
        state=Reference(e);digest=hashlib.sha256();counts=collections.Counter()
        def snap(t,pos):
            frames.append(f'{name} {t} {pos} '+hashlib.sha256(state.dump()).hexdigest())
        for t,(faults,ops) in enumerate(seq,1):
            e['windows'].append([len(flips),len(faults),len(actions),len(ops)])
            for h in faults:
                flips.extend(struct.pack('<I',h));state.flip(h)
            digest.update(struct.pack('<IIH5B',t,0,65535,0,0,0,0,state.flag()))
            snap(t,0)
            for pos,(i,c) in enumerate(ops,1):
                actions.extend(struct.pack('<HB',i,c));out=state.step(i,c);counts[out[0]]+=1
                digest.update(struct.pack('<IIH5B',t,pos,i,c,*out))
            if ops:snap(t,len(ops))
        if group==2:assert counts[9]==5
        private[name]=dict(group=group,note=note,events=dict(counts))
        frames.append(f'{name} stream '+digest.hexdigest())
    save('mapping.json',private)
    (ROOT/'frames.sha256').write_bytes(('\n'.join(frames)+'\n').encode())
    files={'BLIND_SPEC.md':(ROOT/'BLIND_SPEC.md').read_bytes(),
           'index.json':json.dumps(index,separators=(',',':')).encode(),
           'actions.bin':actions,'flips.bin':flips}
    with zipfile.ZipFile(ROOT/'AGY-blind.zip','w') as z:
        for name,b in files.items():
            entry=zipfile.ZipInfo(name);entry.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(entry,bytes(b))
    print(len(index),len(frames),len(actions)//3,len(flips)//4)
    verify()
if __name__=='__main__':main()
