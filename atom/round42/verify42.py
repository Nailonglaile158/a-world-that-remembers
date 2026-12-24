"""Independent cross-version repeat, mirror, sampler/ZIP and percentile checks."""
from guard42 import check,ROOT
from random import Random
from itertools import product
import json,sys,math
from collections import defaultdict
from functools import lru_cache
from time import sleep

def read(name):return json.loads((ROOT/(name+'.json')).read_bytes())
sizes=[6,10,14,18,22]
rules=['copy','turn','hold']
schedules=['uniform','edge']
doses=(55000,65000,75000,90000)

@lru_cache(None)
def prepare(L,mode,service):
    val=[]
    for i in range(L*L):
        y,x=divmod(i,L)
        whole=x>0 and x+1<L and y>0 and y+1<L
        east=i+1 if x+1<L else -1
        north=i+L if y+1<L else -1
        south=i-L if y else -1
        west=i-1 if x else -1
        adj=[k for k in (east,north,south,west) if k!=-1]
        chosen=[k for k in (east,north) if k!=-1] if mode=='copy' else adj
        q=(2 if mode=='hold' else 1 if len(adj)==2 else 2) if mode!='copy' else max(1,len(chosen))
        val.extend([(i,chosen,q,int(2*x>=L))]*(4 if service=='edge' and not whole else 1))
    return val

def seedof(L,r,s,p,j,f,ct):
    group=sizes.index(L)*48+rules.index(r)*16+schedules.index(s)*8+doses.index(p)*2+(f//2)
    return 42*10**12+ct*10**9+group*256000+j*1000

def independent(L,r,s,p,j,f,ct):
    n=L*L
    seed=seedof(L,r,s,p,j,f,ct)
    noise=Random(seed).random;actions=Random(seed+1).random;ticks=Random(seed+2).random
    original=bytearray(int((i%L)*2<L and f==2) for i in range(n))
    state=original[:]
    table=prepare(L,r,s);count=len(table)
    cutoff=n//(2 if f==0 else 4)
    denom=math.log1p(-p/1e6)
    err=[0,0];calls=0
    for t in range(1,32769):
        i=-1;k=0;time=0.
        while True:
            i+=1+math.floor(math.log1p(-noise())/denom)
            if i>=n:break
            state[i]^=1
            err[int(f!=0 and (i%L)*2>=L)]+=1 if state[i]!=original[i] else -1
        if max(err)>=cutoff:break
        while ct or k<n:
            if ct:
                arrival=time-math.log(1-ticks())/n
                if arrival>=1:break
                time=arrival
            k+=1;calls+=1
            i,neigh,need,side=table[int(actions()*count)]
            a=state[i];diff=0
            for h in neigh:diff+=state[h]^a
            if diff>=need:
                state[i]^=1
                part=side if f else 0
                err[part]+=1 if state[i]!=original[i] else -1
                if err[part]>=cutoff:break
        if max(err)>=cutoff:break
    else:t=k=0
    life=(t-1+time if ct else t) if t else 32768
    return [L,r,s,p,j,f,seed,t,k,sum(err),err[0] if f else 0,hex(sum(int(x)<<i for i,x in enumerate(state))),calls,life]

def repeat():
    rows=[]
    for ct in (0,1):
        for L,r,s,p,f in product(sizes,['hold'] if ct else rules,schedules,[65000] if ct else doses,[0,2]):
            rows.append(independent(L,r,s,p,47,f,ct))
    assert len(rows)==260
    return rows

def crosscheck(test):
    summary=read('summary')
    refs=read('mapping').values()
    boot=defaultdict(list);groups=defaultdict(list)
    mirrored=0;shorts=0;compared=0
    independent_rows={(x[6],x[5]):x for x in test}
    for ct,name in enumerate(('tracks','exponential')):
        rows=read(name)
        bycase={}
        for u,v in zip(rows[::2],rows[1::2]):
            L,r,s,p,j,f,seed,t,k,err,side,mask,calls,life=u
            assert seed==seedof(L,r,s,p,j,f,ct)
            assert (u[:5],u[6:11],u[12:])==(v[:5],v[6:11],v[12:])
            assert int(mask,16)+int(v[11],16)==(1<<(L*L))-1
            assert f in [0,2] and v[5]==f+1
            mirrored+=1
            if j==47:
                fixed=independent_rows[seed,f]
                assert fixed[:-1]==u[:-1] and abs(fixed[-1]-life)<1e-9,(u,fixed)
                compared+=1
                for row in (u,v):bycase[row[0],row[1],row[2],row[5],p]=row
            groups[ct,L,r,s,p,f].append(life)
            if (r,p,f)==('hold',65000,0):boot[ct,s,L].append(life)
        for item in refs:
            if item['group']!=('clock' if ct else 'sample'):continue
            row=bycase[item['L'],item['rule'],item['detail'],item['form'],65000]
            if 0<row[7]<=16:
                assert item['first']==row[7:9] and item['first_state']==row[11]
            else:assert item['first']==[0,0]
            shorts+=1
        for cell in summary[['primary','exponential'][ct]]['cells']:
            a=groups[ct,cell['L'],cell['rule'],cell['schedule'],cell['ppm'],cell['form']]
            assert len(a)==256 and abs(math.fsum(a)/256-cell['mean'])<1e-8
    assert (shorts,mirrored,compared)==(160,66560,260)
    # CPython random() uses the top 27 and 26 bits of two successive words.
    # Read first word's top byte instead, using low-order half of getrandbits(64).
    rng=Random(42065032).getrandbits
    verified=0
    for s in schedules:
        vec=[boot[0,s,L] for L in sizes]
        diff=[[] for _ in range(4)]
        for i in range(50000):
            old=None
            for h,values in enumerate(vec):
                new=sum(values[(rng(64)>>24)&255] for _ in range(256))
                if old is not None:diff[h-1].append(new-old)
                old=new
        for i,d in enumerate(diff):
            r=summary['primary']['contrasts'][verified]
            d.sort()
            assert [d[156]/256,d[-157]/256]==r['ci'] and (sum(vec[i+1])-sum(vec[i]))/256==r['delta']
            verified+=1
    out=dict(python=sys.version.split()[0],cell_means=len(groups),mirror_pairs=mirrored,
             raw_reexecutions=compared,blind_prefix_matches=shorts,intervals=verified)
    print(out)
    (ROOT/'crosscheck.json').write_text(json.dumps(out,sort_keys=True)+'\n')
if __name__=='__main__':
    check()
    results=repeat()
    print('Independent 260 replications generated',flush=True)
    while not (ROOT/'summary.json').exists():sleep(3)
    check()
    crosscheck(results)
