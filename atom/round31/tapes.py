"""Load the binary tapes. Compile common permission histories independently of data."""
from array import array
import zipfile
from raw import *

class Archive:
    def __init__(self):
        with zipfile.ZipFile(ROOT/'AGY-blind.zip') as z:
            assert set(z.namelist())=={'BLIND_SPEC.md','attempts.bin','faults.bin','index.json'}
            assert z.read('BLIND_SPEC.md')==(ROOT/'BLIND_SPEC.md').read_bytes()
            idx=json.loads(z.read('index.json'))
            self.pool=array('I',z.read('attempts.bin'))
            self.faults=z.read('faults.bin')
        self.meta=json.loads((ROOT/'mapping.json').read_bytes())
        self.tapes=idx['tapes']
        self.cases=idx['cases']
    def edits(self,c):
        start,n=c['faults']
        return list(struct.iter_unpack('<QII',self.faults[start*16:(start+n)*16]))
    def part(self,span):
        off,n=span
        return self.pool[off:off+n]
    def small(self,c):
        v=self.tapes[c['tape']]
        grid=Grid(v['box'])
        seq=array('I')
        for span in v['spans']:
            seq.extend(self.part(span))
        return grid,seq

class Plan:
    """Ordered common subarrays for the nested rectangular cuts."""
    def __init__(self,archive,c):
        tape=archive.tapes[c['tape']]
        self.grid=grid=Grid(tape['box'])
        self.offset=len(archive.edits(c))>1
        it=iter(tape['spans'])
        self.ends=[]
        self.stops=[]
        length=0
        for t,pre in enumerate(it):
            start=archive.part(pre)
            mid=next(it)
            end=archive.part(next(it)) if self.offset else array('I')
            if t==0:
                if self.offset:
                    assert tuple(start)==grid.special[1:3]
                    assert tuple(end)==(grid.special[-1],)*2
                    start.insert(0,grid.special[0])
                    end.pop()
                self.order=start+archive.part(mid)+end
                self.rank=array('I',[grid.n])*grid.n
                for j,i in enumerate(self.order):
                    assert self.rank[i]==grid.n
                    self.rank[i]=j
                self.head=start
                self.mid=mid[0]
            assert self.head==start and mid[0]==self.mid
            if self.offset:
                assert end[0]==self.order[-1]
            n=len(start)+mid[1]
            self.ends.append(n)
            length+=n+int(self.offset)
            self.stops.append(length)
        self.T=len(self.ends)
        a,b,y,d=grid.box
        x0,x1,y0,y1=a+3*self.T,b-3*self.T,y+2*self.T,d-2*self.T
        self.core=(x0,x1,y0,y1)
        # Certify complete nested rectangles including the read-only halo.
        for s,n in enumerate(self.ends):
            r=self.T-1-s
            assert n+int(self.offset)==2*(x1-x0+1+6*r)*(y1-y0+1+4*r)
        for j,i in enumerate(self.order):
            x,y,z=grid.pos(i)
            r=max(0,(x-x1+2)//3,(x0-x+2)//3,(y-y1+1)//2,(y0-y+1)//2)
            assert j<self.ends[self.T-1-r] or (self.offset and i==self.order[-1])
        self.shapes={}
        self.levels={}
    def shape(self,t):
        # k after t normal sweeps, using consecutive row runs.
        if t not in self.shapes:
            g=self.grid
            k=bytearray(g.n)
            a,b,c,d=self.core
            r=self.T
            for s in range(1,t+1):
                r-=1
                line=bytes([s])*((b-a+1+6*r)*2)
                for y in range(c-2*r,d+2*r+1):
                    i=g.id((a-3*r,y,0))
                    k[i:i+len(line)]=line
            if self.offset and t:
                k[g.special[0]]-=1
                k[g.special[-1]]+=1
            self.shapes[t]=k
        return self.shapes[t]

class Phases:
    def __init__(self,plan,full,b,flips):
        self.plan=plan
        self.code=CODE[b]
        self.decode=DECODE[b]
        self.flips=flips
        self.first=next((t for t,es in flips.items()
                         if any(self.decode[self.code[t%3]^m]!=t%3 for i,m in es)),plan.T)
        self.bad={}
        self.snaps={}
        self.denied=0
        if self.first<plan.T:
            self.slow(full)
    def snapshot(self,t):
        if t in self.snaps:
            return self.snaps[t]
        k=self.plan.shape(t)
        p=k.translate(bytes(self.code[i%3] for i in range(256)))
        for i,m in self.flips.get(t,()):
            p[i]^=m
        return p,k
    def slow(self,full):
        # After a noncentral decoding, perform every subsequent phase transaction
        # in serial. Data never enter this test. Successful levels are stored.
        plan=self.plan
        g=plan.grid
        adj0,adj1=adj(g.D,full,0),adj(g.D,full,1)
        t=self.first
        p,start=self.snapshot(t)
        k=start.copy()
        level=p.translate(self.decode.ljust(256,b'\x03'))
        nxt=(1,2,0)
        fail=(2,0,1)
        code=self.code
        order=plan.order
        skip=0
        for s in range(t,plan.T):
            if s>t:
                for i,m in self.flips.get(s,()):
                    p[i]^=m
                    level[i]=self.decode[p[i]]
            if s in (32,128):
                self.snaps[s]=(p.copy(),k.copy())
            before=level.copy()
            seq=order[:plan.ends[s]]
            seq.append(order[-1])
            for i in seq:
                c=level[i]
                if c==3:
                    skip+=1
                    continue
                stop=fail[c]
                for t0 in (adj1 if i&1 else adj0):
                    a=level[i+t0]
                    if a==stop or a==3:
                        skip+=1
                        break
                else:
                    level[i]=nxt[c]
                    p[i]=code[nxt[c]]
                    k[i]+=1
            self.bad[s]=(before,level.copy())
        self.snaps[plan.T]=(p,k)
        self.denied=skip

def fault_groups(ar):
    out={}
    for c in ar.cases:
        meta=ar.meta[c['id']]
        if meta[0]!='S4':
            continue
        _,bit,chan,p,seed=meta
        key=(c['wire']=='full',c['bpc'],p,seed) if 'P' in chan else (c['wire']=='full',5,0,0)
        out.setdefault(key,[]).append(c)
    return out

def phase_faults(ar,plan,c):
    es=ar.edits(c)
    shift=c['w']*(1+int(c['wire']=='full'))
    assert len(es)==256
    flips={}
    for t in range(1,129):
        two=es[2*t-2:2*t]
        assert all(j==plan.stops[t-1] for j,i,m in two)
        flips[t]=[(i,m>>shift) for j,i,m in two if m>>shift]
    return flips

def exceptions(ar):
    for key,cs in fault_groups(ar).items():
        full,b,p,seed=key
        c=cs[0]
        shift=c['w']*(1+full)
        if any(pop(m>>shift)>(1 if b==5 else 2) for _,_,m in ar.edits(c)):
            yield key

def phase_file(key):
    return ROOT/'.phase_work'/('_'.join(map(str,key))+'.dat')

def prepare(key):
    # Temporary local cache produced afresh on each run.
    import pickle,zlib
    ar=Archive()
    c=fault_groups(ar)[key][0]
    plan=Plan(ar,c)
    ph=Phases(plan,*key[:2],phase_faults(ar,plan,c))
    with phase_file(key).open('wb') as f:
        for obj in ((ph.denied,ph.first),ph.snaps):
            pickle.dump({k:(zlib.compress(x,1),zlib.compress(y,1)) for k,(x,y) in obj.items()}
                        if isinstance(obj,dict) else obj,f)
        for s,vals in ph.bad.items():
            pickle.dump((s,*(zlib.compress(a,1) for a in vals)),f)
    print('phase',key,ph.denied,flush=True)

def prepare_all():
    import multiprocessing as mp
    (ROOT/'.phase_work').mkdir(exist_ok=True)
    with mp.Pool(6) as workers:
        workers.map(prepare,list(exceptions(Archive())),chunksize=1)


