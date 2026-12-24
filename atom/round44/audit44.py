import sys
sys.dont_write_bytecode=True
# Post-sampling cross-checks; no regeneration of the registered files.
from pathlib import Path
from random import Random
from collections import Counter
from struct import pack
import json,math
from replay44 import Local
base=Path(__file__).resolve().parent
def read(name):
    return json.loads((base/name).read_bytes())

def alias_trial():
    # Selected after inspecting A: replay all events using scalar local rules.
    row=next(r for r in read('A.json') if (r['L'],r['ppm'],r['rep'],r['mode'])==(14,24000,209,'J5'))
    l=14;n=2*l*l
    live={2*((y+7)*l+x+7)+z for x,y,z in [(-1,0,0),(1,0,0),(0,-1,1),(0,0,1),(1,-1,1),(1,0,1)]}
    zero=(247751<<18)+(15<<36)
    obj=Local(dict(side=l,width=72,start=[[zero,54*17043521 if j in live else 0] for j in range(n)]))
    seed=4414024002090
    rng=[Random(seed+x).random for x in range(5)]
    progress=[3]*n;ctr=Counter();last=0;trail=[]
    for t in range(1,280):
        for stream,(width,offset) in enumerate([(18,0),(6,42),(24,18),(24,48)],1):
            j=-1
            while True:
                j+=1+math.floor(math.log1p(-rng[stream]())/math.log1p(-.024))
                if j>=n*width:break
                i,b=divmod(j,width);obj.noise(i*72+offset+b)
        physical=obj.x[217]%(2**42)
        trail.append([t,physical,bin(physical^obj.codes[progress[217]%3]).count('1')])
        invalid=[i for i in range(n) if obj.decode(obj.x[i])[0]!=progress[i]%3]
        if invalid:
            i=invalid[0];r,d,_=obj.decode(obj.x[i])
            assert t==row['life'] and [i,progress[i],physical,r,d]==row['detail']
            assert ctr[5]==row['K_pre'] and min(progress[i] for i in live)-3==row['K_depth']
            assert ctr[3]==row['isolation'] and ctr[2]==row['repairs'] and ctr[4]==row['slow']
            print('scalar checked',seed,t,i,progress[i],ctr,last,trail[last:],flush=True)
            return
        for _ in range(n):
            i=int(rng[0]()*n);status,*trip=obj.event(i,0);ctr[status]+=1
            if i==217:last=t
            if status==5:
                assert all(progress[h]-progress[i] in (0,1) for h in obj.adj[i])
                true=[0,0,0] if i not in live else ([45,0,54] if progress[i]%2 else [54,0,45])
                assert true==trip
                progress[i]+=1
    raise AssertionError

def intervals(family):
    A=family=='A';rows=read(family+'.json')
    sizes=(6,10,14,18,22) if A else (6,10,14,18)
    fields=('life','K_depth') if A else ('strict_life','trace_complete')
    vec=[]
    for s in sizes:
        if A:
            a={(r['rep'],r['mode']):r for r in rows if r['L']==s and r['ppm']==24000}
            vec.append([[a[i,'J5'][k]-a[i,'J'][k] for i in range(256)] for k in fields])
        else:
            a={r['rep']:r for r in rows if r['B']==s and r['ppm']==250 and r['k']==3 and r['input']==1}
            vec.append([[a[i][k] for i in range(256)] for k in fields])
    sums=[[] for _ in range(10 if A else 6)]
    random=Random(440091 if A else 440092)
    for _ in range(50000):
        last=[0,0]
        for j,v in enumerate(vec):
            ix=pack('<64I',*[random.getrandbits(32) for q in range(64)])
            for k in range(2):
                total=sum(v[k][q] for q in ix)
                if A or j:sums[2*(j-int(not A))+k].append(total-last[k])
                if not A:last[k]=total
    answer=read('summary.json')[family]['bootstrap']
    tail=40*len(sums)
    positions=((50000+tail-1)//tail-1,49999-50000//tail)
    assert [i+1 for i in positions]==answer['rank']
    for series,item in zip(sums,answer['comparisons']):
        series.sort()
        assert [series[q]/256 for q in positions]==[item['lower'],item['upper']]
    print(family,'intervals checked',len(sums),positions)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    if len(sys.argv)==1 or 'alias' in sys.argv:alias_trial()
    if len(sys.argv)==1 or 'intervals' in sys.argv:
        for name in 'AB':intervals(name)
