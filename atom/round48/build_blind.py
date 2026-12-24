import sys
sys.dont_write_bytecode=True
if not __debug__:raise RuntimeError('No -O')
from run48 import guard,save
from core48 import *
import zipfile,subprocess,shutil
from hashlib import sha256
ZIP=ROOT/'AGY-blind.zip'
DEST=Path('/Users/wang/Documents/agy_blind_sandbox/round48/AGY-blind.zip')
def make_cases():
    rng=Random(4834001);rows=[]
    def add(family,name,B,b,tape,a=(),f=()):
        rows.append((family,name,B,b,tape,sorted(a),sorted(f)))
    def sweep(B):
        z=[]
        for i in range(0,14*B*B,B):
            c=list(range(i,i+B));rng.shuffle(c)
            z.extend(c);z.append(rng.randrange(14*B*B))
        return z
    for j in range(16):
        B=(6,10,14,18)[j%4];N=14*B*B
        if j in (0,4):
            tape=[([],[rng.randrange(N) for _ in range(N)]) for _ in range(480)]
        else:tape=[([],sweep(B)) for _ in range(4)]
        for b in (0,1):add(1,'loop_'+str(j),B,b,tape)
    for j in range(32):
        B=14 if j<28 else (6,10,18,18)[j-28]
        width=1+j//2 if j<28 else (6,10,17,18)[j-28]
        start=(B-width)//2 if j%2 else (B-width if j%4 else 0)
        action=[x*B+y for x in range(14*B) for y in range(start,start+width)]
        add(2,'band_%d_%d'%(start,width),B,j%2,[([],action)]*3)
    for j in range(32):
        B,h=[(6,1),(10,2),(14,3),(20,3)][j%4];m=B-h
        x,y=[(0,0),(0,m),(m,0),(m,m),(m//2,m//2),(m//2,0),(m,m//2),(1,m-1)][j//4]
        holes=[a*B+b for a in range(x,x+h) for b in range(y,y+h)]
        add(3,'hole_%d_%d_%d'%(x,y,h),B,j%2,[([],sweep(B)) for _ in range(4)],holes)
    for B in SIZES:
        for e in range(1 if B==6 else 2):
            for skip in range(-1,B//2):
                ys=[y for y in range(B//2) if y!=skip]
                holes=[(B-1)*B+y for y in ys] if e else []
                flips=[] if e else [3*(7*B*B+y)+1 for y in ys]
                add(4,'cut_%d_drop_%d'%(e,skip),B,rng.randrange(2),[(flips,[])]+[([],range(14*B*B))]*3,holes)
    for j in range(8):
        B=(6,10,14,18)[j//2];n=B*B;end=3*n+B//2
        for bad in (0,1):
            f=[3*y+1 for y in range(B//2)] if bad else []
            add(5,'history_%d_%d'%(j,bad),B,j%2,[([],range(end)),(f,[]),(f,[end]),([],range(end+1,14*n)),([],range(14*n))])
    for j in range(16):
        B=(6,10,14,18)[j%4];n=B*B
        x,l=[(5,2),(3,1),(3,2),(12,1)][j//4]
        f=[3*(x*n+y)+u for y in range(B//2+1) for u in range(l)]
        add(5,'pulse_%d_%d'%(x,l),B,j%2,[(f,[0])])
    for j in range(16):
        B=(6,10,14,18)[j%4];N=14*B*B
        tape=[]
        for k in range(10):
            flips=list(fault_positions(rng.random,math.log1p(-.019),3*N))
            tape.append((flips,[rng.randrange(N) for _ in range(N)]))
        add(6,'noise_'+str(j),B,j%2,tape)
    for j in range(8):
        B=(6,10,14,18)[j//2];N=14*B*B
        add(6,'closed',B,j%2,[([3*i+1 for i in range(0,N,B)],range(N)),([],range(N))])
        add(6,'frozen',B,j%2,[([],range(N))]*2,(),[0])
    assert Counter(r[0] for r in rows)=={k:32 for k in range(1,7)}
    rng.shuffle(rows)
    for row in rows:yield '%016x'%rng.getrandbits(64),row

def digest(data):return sha256(data).hexdigest()
def make():
    index=[];binary=bytearray();private={};lines=[]
    loops={};history={}
    for uid,(family,name,B,b,tape,holes,fixed) in make_cases():
        assert uid not in private
        info=dict(id=uid,n=B,u=b,a=holes,f=fixed,w=[])
        for flips,actions in tape:
            info['w'].append([len(binary),len(flips),len(actions)])
            for seq in (flips,actions):binary.extend(struct.pack('<%dH'%len(seq),*seq))
        index.append(info)
        start=len(lines);stream=sha256();last=None
        def tap(t,pos,w,v,g,state):
            nonlocal last
            if last!=state:
                last=state
                reason=[None,'static_edge','static_plane','premature','alien_marker','delivery_edge','delivery_plane'].index(state[8])
                loss=state[9] or [0,0,None]
                proof=[None,'source','marker','edge','plane'].index(loss[2])
                stream.update(struct.pack('<14I',t,pos,*state[:8],reason,loss[0],loss[1],proof))
            if pos==0 or state[8] or pos==len(tape[t-1][1]):
                lines.append(' '.join(map(str,[uid,len(lines)-start,t,pos,digest(w),digest(v),
                    digest(struct.pack('<%di'%len(g),*g)),stream.hexdigest()]))+'\n')
        r=trial((B,0,0,b,len(tape)),holes,tape,tap=tap,stuck=fixed)
        if family==1:
            assert r['Ke']>0 and not r['reason']
            if name in loops:mirror(*sorted([loops.pop(name),r],key=lambda s:s['b']))
            else:loops[name]=r
        if family==3:assert r['Ke']>0 and not r['reason']
        if family==4:assert (r['reason']=='static_edge')==name.endswith('_-1')
        if name.startswith('history'):
            key=name.rsplit('_',1)[0]
            assert r['K']==1 and r['Ke']==1-int(name[-1])
            if key in history:assert history.pop(key)==r['state']
            else:history[key]=r['state']
        if name in ('closed','frozen'):
            w=bytes.fromhex(r['state']);p=layout(B)[0]
            assert all(local(w,i,p,B)==w[i] for i in range(len(w)) if i not in fixed)
        private[uid]=dict(group=family,case=name,input=info,begin=start,frames=len(lines)-start,
                          result={k:v for k,v in r.items() if k not in ('tags','state','stamps','seed')},terminal=lines[-1].strip())
    assert not loops and not history
    payload={'BLIND_SPEC.md':(ROOT/'BLIND_SPEC.md').read_bytes(),
             'index.json':(json.dumps(index,separators=(',',':'))+'\n').encode(),'input.bin':bytes(binary)}
    payload['CHECKSUMS.txt']=''.join(digest(data)+'  '+file+'\n' for file,data in payload.items()).encode()
    with zipfile.ZipFile(ZIP,'w') as out:
        for file,data in payload.items():
            meta=zipfile.ZipInfo(file,(1980,1,1,0,0,0));meta.create_system=3;meta.external_attr=0o100644<<16
            out.writestr(meta,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    save(ROOT/'mapping.json',private)
    (ROOT/'frames.sha256').write_bytes(''.join(lines).encode())
    print('cases',len(index),'frames',len(lines),digest(ZIP.read_bytes()))

if __name__=='__main__':
    fp=guard();make();assert guard()==fp
    subprocess.run([sys.executable,'-B',str(ROOT/'verify_blind.py')],check=True)
    if '--deliver' in sys.argv:
        DEST.parent.mkdir(exist_ok=True,parents=True)
        assert not DEST.is_symlink() and not DEST.parent.is_symlink()
        assert all(p==DEST for p in DEST.parent.iterdir())
        if DEST.exists():assert DEST.read_bytes()==ZIP.read_bytes()
        else:shutil.copyfile(ZIP,DEST)
        assert digest(DEST.read_bytes())==digest(ZIP.read_bytes())
        print('sandbox',digest(DEST.read_bytes()))
