from base import *
from design import *
from fractions import Fraction as F
from collections import Counter,defaultdict
import csv,math
import anonymous
from escrow import strata,encode,compute_index
def audit_data():
    frames=defaultdict(dict);neg=[];seen=Counter();zgroups=defaultdict(dict)
    with (P/'ports.csv').open() as f:
        for row in csv.DictReader(f):
            c=row['condition'];b=int(row['B']);a=row['arm'];k=(c,b,a);u=int(row['input'],2);p=PORT.index(row['port']);r=int(row['seed'])%10000//10
            score=int(row['K']);why=row['why']
            if r not in frames[k]:frames[k][r]=[[None]*6 for i in range(4)]
            assert frames[k][r][u][p] is None
            frames[k][r][u][p]=[score,why]
            if c in ('NN','NB','NB0','PNB') and p>=2:
                strict=c=='NN' or c=='NB' and (b==18 or a=='R')
                neg.append([c,b,a,int(row['seed']),row['input'],row['port'],score,int(not score),int(score<(1 if strict else 25)),why,int(row['length']),int(row['e'])])
                zgroups[k][r]=max(zgroups[k].get(r,0),score)
    assert len(frames)==68 and sum(len(d) for d in frames.values())==3520
    assert len(neg)==(384+768+64+144)*16
    return {k:[x[r] for r in range(len(x))] for k,x in frames.items()},neg,zgroups
def match(key,frames,checkindex):
    d=jread('anonymous/input.json')
    names={k:encode(key,k) for k in strata()}
    assert len(names)==len(d['groups'])==68
    for k,a in names.items():
        assert [x[1] for x in d['groups'][a]]==frames[k]
    assert sorted(tuple(x['spec']) for x in d['tasks'])==tasks(names)
    if checkindex:
        checked={}
        for k,a in names.items():
            for ns,tag in d['index'].get(a,{}).items():
                z=(strata()[k],k[1],int(ns))
                if z not in checked:
                    checked[z]=tag
                    assert digest(P/'anonymous'/tag)==sha(compute_index(*z))
                assert checked[z]==tag
        assert len(checked)==len(set(checked.values()))
    blind=jread('blind.json')
    from bijection import validate
    assert validate(d,blind,checkindex)==jread('bijection.json')
    return names,{tuple(row['spec']):row for row in blind['results']}
def extract(k,p,frames,n=None):
    return [F(sum(u[p][0] for u in x),4) for x in frames[k][:n]]
def avg(v):return sum(v)/len(v)
def flagcount(k,what,frames):
    return sum(what(x) for x in frames[k])
def decide(checkindex=False):
    o=jread('opened.json')
    assert o['stage']==2 and o['commit']==load('custody/s2.commit')['sha256'] and o['blind']==digest(P/'blind.sha256')
    f,negative,z=audit_data();aid,results=match(o,f,checkindex)
    def Q(k,p):return F(sum(u[p][1]=='KCAP' for r in f[k] for u in r),4*len(f[k]))
    gates=[];negpass=all(a[8] for a in negative)
    counts=defaultdict(list)
    for row in specs():
        family,name,p,mode,n,t,l,m,a,b=row
        y=results[target(row,aid)]
        assert len(f[a])>=n and (not b or len(f[b])>=n)
        assert y['spec']==list(target(row,aid))
        extra={}
        if mode=='mix':
            x=extract(a,p,f,n)
            if b:x=[v-w for v,w in zip(x,extract(b,p,f,n))]
            if family=='F1a':extra['dq']=Q(a,p)-Q(b,p)
            if family=='F3.pnb':
                extra['mean_c']=avg(extract(a,p,f))
                extra['mean_gap']=extra['mean_c']-avg(extract(('P',18,'R'),p,f))
            assert plan['vstat'](x,t,l)==F(y['test'])
            assert F(y['mean'])==avg(x)
            assert y['passed']==(F(y['test'])>20*m)
            if family.startswith('F3'):
                lookup={(plan['seed'](2,6,k[1],r),k[0]+'.'+k[2]):F(sum(y[p][0] for y in u),4) for k in (a,b) for r,u in enumerate(f[k])}
                assert x==[lookup[v]-lookup[w] for v,w in plan['pair_ids'](2,name)]
            ok=plan['confirm'](family,x,unit=name,**extra)
            lim=F(y['bound'],10**9)
            if lim>l:assert plan['vstat'](x,lim,l)>20*m
            if lim+F(1,10**9)<25:assert plan['vstat'](x,lim+F(1,10**9),l)<=20*m
        elif mode in ('cap','all'):
            value=sum(v==25 for v in z[a].values()) if mode=='cap' else flagcount(a,lambda e:all(u[i][1]=='KCAP' for u in e for i in (4,5)),f)
            assert value==y['x']
            counts[family].append(value)
            ok=plan['cp_pass'](n,value,F(3,50) if mode=='cap' else F(1,2),m,mode=='cap')
            assert ok==y['passed']
        else:
            val=[sum(x>0 for x in z[k].values()) for k in (a,b)]
            assert val==[y['x'],y['y']]
            assert F(y['test'])==plan['fisher'](n,*val)
            ok=F(y['test'])*220<1
            assert ok==y['passed']
        gates.append(dict(family=family,name=name,port=PORT[p] if p>=0 else 'env',n=n,point={k:str(v) for k,v in extra.items()},ok=ok,**y))
    pos=[sum(v>0 for v in z['NB',b,'C'].values()) for b in B]
    binpass=plan['binary_gates'](counts['F4'],counts['F5.S'],pos,counts['F5.cap'])
    assert binpass==(all(h['ok'] for h in gates[-15:]) and pos[3]==0 and not any(counts['F5.cap']))
    assert len(gates)==47 and len({(h['family'],h['name'],h['port']) for h in gates})==47
    weak={}
    for c in ('W5','H5'):
        for p in (4,5):
            x=avg(extract((c,18,'C'),p,f));y=avg(extract((c,18,'R'),p,f))
            weak[c+'.'+PORT[p]]=dict(C=str(x),R=str(y),diff=str(x-y),ok=x>=y,over1=x>1)
    return dict(items=gates,weak=weak,binary=binpass,hard=negpass,positive=pos,
        passed=all(h['ok'] for h in gates) and negpass and binpass and all(r['ok'] for r in weak.values())),f,negative,z
if __name__=='__main__':
    from clock2 import alarm
    alarm()
    d,_,_,_=decide(True)
    store(P/'verdict.json',d)
    print('47 decisions locked')
