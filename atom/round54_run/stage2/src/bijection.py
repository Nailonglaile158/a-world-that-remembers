"""Independent pre-opening task validator. No access to escrow."""
from base import *
import anonymous
from fractions import Fraction as F
from collections import Counter
def vector(row,groups):
    p,mode,n,t,l,m,a,b=row['spec']
    return sha(canonical([groups[a][:n],groups[b][:n] if b else []]))
def bind(rows,groups):
    return [dict(x,vector=vector(x,groups)) for x in rows]
def identity(request,response):
    x=[t['id'] for t in request];y=[r['id'] for r in response]
    assert len(set(x))==len(set(y))==len(x)==len(y)==90
    assert set(x)==set(y) and x==y
    assert len({tuple(t['spec']) for t in request})==90
    for i,(t,r) in enumerate(zip(request,response)):
        assert i==t['ordinal'] and all(r[key]==value for key,value in t.items()),(i,t['id'])
        p,mode,n,theta,l,m,a,b=t['spec']
        assert (t['n'],t['direction'],t['tail'],t['type'])==(n,[a,b],f'1/{20*m}',mode)
def validate(d,result,full=True):
    req=d['tasks'];rows=result['results']
    assert req==bind(jread('tasks.json'),d['groups'])
    identity(req,rows)
    assert len(d['groups'])==len(result['summary'])==68
    if full:
        fresh=anonymous.analyze(d,P/'anonymous')
        identity(req,fresh['results'])
        assert fresh['summary']==result['summary']
        for x,y in zip(rows,fresh['results']):assert canonical(x)==canonical(y),x['id']
    for item in rows:
        p,kind,n,t,l,m,a,b=item['spec']
        def metric(key):
            if not key:return [0]*n
            assert len(d['groups'][key])>=n
            data=[]
            for _,env in d['groups'][key][:n]:
                if kind=='mix':v=sum(u[p][0] for u in env)
                elif kind=='all':v=int(all(u[h][1]=='KCAP' for h in (4,5) for u in env))
                elif kind=='positive':v=int(max(u[h][0] for h in range(2,6) for u in env)>0)
                else:
                    assert kind=='cap'
                    v=int(any(u[h][1]=='KCAP' for h in range(2,6) for u in env))
                data.append(v)
            return data
        x,y=metric(a),metric(b)
        v=[h-k for h,k in zip(x,y)]
        assert v==item['values'] and F(item['mean'])==F(sum(v),n*(4 if kind=='mix' else 1))
        if kind=='mix':
            q=plan['vstat']([F(k,4) for k in v],t,l)
            ok=q>20*m
        else:
            assert sum(x)==item['x']
            if b:
                assert item['y']==sum(y)
                q=plan['fisher'](n,sum(x),sum(y))
            else:
                prob=plan['binom'](n,F(3,50) if kind=='cap' else F(1,2))
                q=sum(prob[:1+sum(x)] if kind=='cap' else prob[sum(x):])
            ok=q*20*m<1
        assert q==F(item['test']) and ok==item['passed'],item['id']
    return dict(count=len(rows),unique=90,ordered=True,bijection=True,differences=0,cache=False,inputs=sha(canonical(req)),outputs=sha(canonical(rows)))
def fixture():
    from analysis54 import fixtures
    f=fixtures()
    dummy=[dict(id=f'x{i}',ordinal=i,spec=[4,'mix',n,0,-25,8,str(i),'b'],direction=[str(i),'b'],type='mix',n=n,tail='1/160') for i in range(90) for n in [256 if i%2 else 96]]
    identity(dummy,dummy)
    for bad in (dummy[:-1],dummy[1:]+[dummy[-1]],dummy[::-1],[dict(dummy[0],direction=['b','0'])]+dummy[1:]):
        try:identity(dummy,bad)
        except AssertionError:continue
        raise AssertionError('invalid task accepted')
    f['bad90Rejected']=4
    return f
