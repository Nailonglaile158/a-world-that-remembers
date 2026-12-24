"""Read-only verification of the empirical verdict, including failures. No simulation or compilation."""
from s1_tables import *
def decide():
    counts,neg,sums=audit()
    screen=[]
    for c in ('S','X','E','IE','W3','H3'):
        for t in PORT[4:]:
            x=sums['B',c,18,t];y=sums['R',c,18,t];a=average(x);d=a-average(y)
            h=dict(cond=c,port=t,B18=a,R18=average(y),dK=d,positive=sum(v>0 for v in x))
            if c in ('S','X'):
                v=average(sums['B',c,6,t])
                h.update(B6=v,level=a>=12,contrast=d>=-6,increase=a>v,passed=a>=12 and d>=-6 and a>v)
            else:h.update(passed=max(x)>0)
            screen.append(h)
    fail=[];isolated=Counter();events=Counter();n=Counter()
    for j in packets():
        if j.c not in (8,9):continue
        for u,q in enumerate(j.boards):
            for k,s in enumerate(q.scores[2:],2):
                key=j.arm+'/'+j.cond+'/'+PORT[k][2]
                n[key]+=1;isolated[key]+=s.n==1;events[key]+=s.n
                if s.K:fail.append(dict(arm=j.arm,cond=j.cond,B=j.b,seed=j.seed,inp=format(u,'02b'),port=PORT[k],K=s.K,stop=s.why,E=s.e))
    assert sum(neg[a,'hit'] for a in ARM[:2])==len(fail)
    return dict(counts=counts,hard=dict(n),single_edges=dict(isolated),edges=dict(events),violations=sorted(fail,key=lambda h:h['inp']),
         screening=screen,verdict='FAIL' if fail or counts['safe'] or not all(h['passed'] for h in screen) else 'eligible')
def readcsv(name):return list(csv.DictReader((P/name).open()))
def verify_means():
    data=defaultdict(list)
    for j in packets():
        for i,q in enumerate(j.boards):
            for k,s in enumerate(q.scores):
                for u in ('all',format(i,'02b')):
                    data[j.arm,j.cond,str(j.b),u,PORT[k]].append(s)
    for row in readcsv('means.csv'):
        x=data.pop(tuple(row[v] for v in ('arm','cond','B','input','port')))
        assert len(x)==int(row['n']) and sum(s.K for s in x)/len(x)==float(row['meanK'])
        for why in WHY[1:]:assert sum(s.why==why for s in x)==int(row[why])
    assert not data
def verify_cost():
    rows=readcsv('costs.csv')
    assert sum(int(r['n2']) for r in rows)==2832
    ev=sum(float(r['projected_events']) for r in rows)
    v=sum(int(r['E6']) for r in rows)/jread('manifest.json')['seconds']
    z=jread('budget.json')
    assert z['events2']==ev and z['pool2']==ev/min(30000000,v)
    assert z['total']==z['pool2']+z['consumed']+z['reserve'] and z['reserve']>=600
    return z['total']/60
if __name__=='__main__':
    if (ROOT/'STAGE1_SHA256SUMS.txt').exists():check_list('STAGE1_SHA256SUMS.txt')
    check_list('stage1/raw.sha256')
    d=decide()
    assert d==jread('verdict.json')
    verify_means()
    if '--tables' in sys.argv:build(True)
    print('Verified',d['counts'],'Stage 1',d['verdict'],'negative K>0',len(d['violations']),
          'screen',sum(h['passed'] for h in d['screening']),'/ 12','budget min',round(verify_cost(),3))
