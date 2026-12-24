"""Anonymous inference only. No project imports, case names or key access."""
import math,json,sys,array,collections,functools
from fractions import Fraction as F
from pathlib import Path
S=10**9
def lower(test,start,end):
    while start+1<end:
        mid=(start+end)//2
        if test(mid):start=mid
        else:end=mid
    return start
def ratio(n,d):return str(F(n,d))
def mix(v,t,l,m):
    # X = v/4, lambda=a/10. Common denominator for all n-fold products.
    h=collections.Counter(v);n=len(v)
    def value(y):
        den=40*(y-l*S)
        num=sum(w*math.prod((den+a*(x*S-4*y))**k for x,k in h.items()) for a,w in ((5,2),(9,3),(10,5)))
        return num,10*den**n
    def passed(y):
        r,d=value(y)
        return r>20*m*d
    return dict(test=ratio(*value(t*S)),passed=passed(t*S),bound=lower(passed,l*S,25*S))
@functools.lru_cache(None)
def cp(n,x,m,up):
    support=range(x+1) if up else range(x,n+1)
    def val(p,d):
        return sum(math.comb(n,i)*p**i*(d-p)**(n-i) for i in support),d**n
    r,d=val(3,50) if up else val(1,2)
    def below(y):
        u,v=val(y,S)
        return u*(20*m)>=v if up else u*(20*m)<v
    bound=(S if x==n else 1+lower(below,0,S)) if up else (0 if not x else lower(below,0,S))
    return dict(x=x,test=ratio(r,d),passed=20*m*r<d,bound=bound)
def fisher(n,x,y,m):
    s=x+y;u=max(0,s-n);v=min(n,s)
    f={i:math.comb(n,i)*math.comb(n,s-i) for i in range(u,v+1)}
    r=sum(f[i] for i in range(x,v+1));d=sum(f.values())
    def below(z):
        terms=[f[i]*z**(i-u)*S**(v-i) for i in range(u,v+1)]
        return sum(terms[x-u:])*20*m<sum(terms)
    lim=S
    while below(lim):lim*=2
    return dict(x=x,y=y,test=ratio(r,d),passed=20*m*r<d,bound=lower(below,0,lim) if x>u else 0)
def analyze(doc,folder):
    assert sys.byteorder=='little'
    groups=doc['groups'];summaries={}
    for a,rows in groups.items():
        summary=[]
        for p in range(6):
            vs=[u[p] for r in rows for u in r[1]]
            summary.append([len(vs),sum(k for k,z in vs),sum(k>0 for k,z in vs),dict(collections.Counter(z for k,z in vs))])
        summaries[a]=summary
    @functools.lru_cache(3)
    def indices(key,n):
        v=array.array('H')
        with (folder/key).open('rb') as f:v.fromfile(f,20000*n);assert not f.read(1)
        assert v.itemsize==2 and max(v)<n
        return v
    def boot(v,key,n):
        if min(v)==max(v):return [v[0]*n]*20000
        idx=indices(key,n)
        return [sum(v[i] for i in idx[t:t+n]) for t in range(0,len(idx),n)]
    cache={}
    out=[]
    for spec in doc['tasks']:
        p,mode,n,t,l,m,a,b=spec
        def metric(env):
            if mode=='mix':return sum(row[p][0] for row in env)
            if mode=='all':return int(all(row[h][1]=='KCAP' for row in env for h in (4,5)))
            if mode=='cap':return int(any(row[h][1]=='KCAP' for row in env for h in range(2,6)))
            assert mode=='positive'
            return int(any(row[h][0]>0 for row in env for h in range(2,6)))
        def sample(k):
            if not k:return [0]*n
            assert len(groups[k])>=n
            return [metric(env) for e,env in groups[k][:n]]
        x,y=sample(a),sample(b)
        v=[i-j for i,j in zip(x,y)]
        r=mix(v,t,l,m) if mode=='mix' else fisher(n,sum(x),sum(y),m) if b else cp(n,sum(x),m,mode=='cap')
        def idof(k):return doc['index'][k][str(n)]
        together=not b or idof(a)==idof(b)
        if together:
            if b:assert [z[0] for z in groups[a][:n]]==[z[0] for z in groups[b][:n]]
            reps=boot(v,idof(a),n)
        else:
            def ref(k,v):
                code=(k,p,mode,n)
                if code not in cache:cache[code]=boot(v,idof(k),n)
                return cache[code]
            reps=[i-j for i,j in zip(ref(a,x),ref(b,y))]
        reps.sort()
        scale=n*(4 if mode=='mix' else 1)
        r.update(spec=spec,mean=ratio(sum(v),scale),boot=[ratio(reps[k],scale) for k in (499,19499)],
            zero=min(v)==max(v),bootZero=reps[0]==reps[-1],paired=together,values=v)
        out.append(r)
    return dict(summary=summaries,results=out)
if __name__=='__main__':json.dump(analyze(json.load(sys.stdin),Path('.')),sys.stdout,sort_keys=True,separators=(',',':'))
