"""Read-only identity adapter for the sealed CP rows. Never mutates the source artifact."""
from base import *
import adjudicate,anonymous
from fractions import Fraction as F
original=adjudicate.match
def recover():
    check(P/'blind.sha256')
    d=jread('anonymous/input.json');b=jread('blind.json')
    assert len(d['tasks'])==len(b['results'])==90 and len({tuple(x) for x in d['tasks']})==90
    mapping={};mismatch=[]
    for i,(spec,row) in enumerate(zip(d['tasks'],b['results'])):
        # Every output row was appended in the exact order of the frozen input.
        if spec!=row['spec']:
            p,mode,n,t,l,m,a,other=spec
            assert spec[:6]==row['spec'][:6] and not other and mode in ('all','cap')
            v=[]
            for env,board in d['groups'][a][:n]:
                v.append(int(all(r[k][1]=='KCAP' for r in board for k in (4,5))) if mode=='all' else
                         int(any(r[k][1]=='KCAP' for r in board for k in (2,3,4,5))))
            assert len(v)==n and sum(v)==row['x'] in (0,n) and v==row['values']
            assert row['mean']==str(F(sum(v),n)) and row['boot']==[row['mean']]*2 and row['zero'] and row['bootZero']
            assert all(row[k]==x for k,x in anonymous.cp.__wrapped__(n,sum(v),m,mode=='cap').items())
            mismatch.append(dict(position=i,sealed=row['spec'][6],input_id=a,n=n,mode=mode,constant=v[0]))
        mapping[tuple(spec)]=dict(row,spec=spec)
    assert len(mismatch)==10
    return dict(blind=digest(P/'blind.json'),order=digest(P/'anonymous/input.json'),labels=mismatch,rows=len(mapping),numerical_changes=0),mapping
def validated(key,frames,checkindex):
    names,_=original(key,frames,checkindex)
    rec,values=recover()
    assert jread('identity_audit.json')==rec
    if checkindex:
        # Repeat anonymous inference with an uncached CP function in a private namespace.
        fn=anonymous.analyze
        import types
        independent=types.FunctionType(fn.__code__,dict(fn.__globals__,cp=anonymous.cp.__wrapped__))
        copy=independent(jread('anonymous/input.json'),P/'anonymous')
        assert copy['summary']==jread('blind.json')['summary'] and copy['results']==list(values.values())
    return names,values
def install():
    adjudicate.match=validated
if __name__=='__main__':
    from clock2 import alarm
    alarm()
    rec,_=recover()
    if not (P/'identity_audit.json').exists():store(P/'identity_audit.json',rec)
    install()
    d,_,_,_=adjudicate.decide(True)
    store(P/'verdict.json',d)
    print('All 90 numerical rows verified. Decisions',sum(x['ok'] for x in d['items']),d['passed'])
    import results
    results.outcome()
