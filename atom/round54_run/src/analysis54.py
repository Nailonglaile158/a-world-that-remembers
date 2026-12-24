"""Analysis interfaces. Only synthetic fixtures are executed at Gate 1."""
from s1_format import *
import random, array, runpy, time
from fractions import Fraction as F
from design import specs,tasks
from inference import cp,mix,fisher
plan=runpy.run_path(str(ROOT.parent/'round54/plan.py'))
def boot(t,j,b,n):
    seed=int.from_bytes(hashlib.sha256(f'R54B3|boot|{t}|{j}|{b}|{n}'.encode('ascii')).digest(),'big')
    u=random.Random(seed).random
    data=array.array('H',(int(n*u()) for _ in range(n*20000)))
    assert data.itemsize==2 and sys.byteorder=='little' and 0<=min(data)<=max(data)<n
    return data.tobytes()
def matrix(t):
    grouped={}
    for g,b,labs,n in plan['rows']():
        for label in labs.split():
            c,a=label.split('.')
            for r in range(4 if t==1 else n):
                grouped.setdefault((g,b,r),[]).append((plan['seed'](t,g,b,r),b,COND.index(c),ARM.index(a)))
    return {k:sorted(v,key=lambda x:x[2:]) for k,v in grouped.items()}
def paired(t,unit,table):
    keys=plan['pair_ids'](t,unit)
    assert len(keys)==(4 if t==1 else plan['F3'][unit][-1])
    return [F(sum(table[a])-sum(table[b]),4) for a,b in keys]
def gap(unit,xs):
    return plan['confirm']('F3.gap',xs,unit=unit)
def ids(req,out):
    left=[x['id'] for x in req];right=[x['id'] for x in out]
    assert len(left)==len(set(left))==len(set(right))==len(right)
    assert set(left)==set(right) and left==right
    assert all(x['ordinal']==i for i,x in enumerate(req))
    for x,y in zip(req,out):
        assert all(y[k]==v for k,v in x.items())
def fixtures():
    start=time.time()
    assert matrix(1)==dict(ledger())
    future=matrix(2)
    assert len(future)==1556 and sum(map(len,future.values()))==3520
    group={(c,b,a):i for i,(c,b,a) in enumerate(sorted(plan['COST']),1)}
    shape=tasks({k:str(v) for k,v in group.items()})
    assert len(shape)==90 and len(list(specs()))==47
    for name in plan['F3']:
        pairs=plan['pair_ids'](2,name)
        tab={k:[i%20]*4 for i,pair in enumerate(pairs) for k in pair}
        for i,(a,b) in enumerate(pairs):
            assert a[0]%10000//10==b[0]%10000//10==i
            tab[a]=[i%20+4]*4
        xs=paired(2,name,tab)
        assert xs==[4]*len(pairs)
        if name!='P-PNB':assert gap(name,xs)==mix([16]*len(xs),0,-25,8)['passed']
    samples=[];res=[];obj=[]
    for n in (96,256):
        for x in (0,0,n,n,1,1):
            for up in (True,False):
                i=len(samples);row=dict(id=f'test{i}',ordinal=i,n=n,x=x,direction=up,tail='1/220')
                samples.append(row)
                data=cp(n,x,11,up);obj.append(data)
                res.append(dict(row,**data))
                p=F(3,50) if up else F(1,2)
                probs=plan['binom'](n,p)
                truth=sum(probs[:x+1] if up else probs[x:])
                assert F(data['test'])==truth and data['passed']==(truth*220<1)
    assert len(set(map(id,obj)))==len(samples)
    ids(samples,res)
    for x in res:assert dict(x,**cp(x['n'],x['x'],11,x['direction']))==x
    for bad in [res[:-1],res[:1]+res[:-1],res[::-1],[dict(res[0],direction=False)]+res[1:]]:
        try:ids(samples,bad)
        except AssertionError:continue
        raise AssertionError('accepted corrupt fixture')
    proofs={}
    for n in (96,256):
        a=boot(1,6,10,n)
        assert len(a)==40000*n and max(array.array('H',a))==n-1
        proofs[n]=[len(a),sha(a)]
    return dict(passID=True,synthetic=len(samples),rejected=4,cache=False,boot=proofs,layout=len(shape),
      pairs={k:v[-1] for k,v in plan['F3'].items()},static=[len(future),sum(map(len,future.values()))],seconds=time.time()-start)
if __name__=='__main__':
    with open('gate1/fixtures.json','x') as f:json.dump(fixtures(),f,indent=2)
