"""Static arithmetic only. No draws from reserved seed ranges."""
from math import comb,exp,log
from collections import Counter
from pathlib import Path
import csv
W=(6,10,14,18)
# j, labels grouped on one tape, width, Stage 2 n, six-port million events per whole block
spec=[]
for i,b in enumerate(W):
    spec += [(0,['S.R','S.B'],b,80 if b==18 else 32,[5,24,75,152][i]),
             (1,['X.R','X.B'],b,80 if b==18 else 8,[4,19,59,106][i]),
             (6,['P.R','P.B','PNB.B'],b,96,[8,20,39,69][i])]
    for a,n in [('NB.B',384),('NN.B',64),('NN.R',64),('NB.R',64),('NB0.B',16)]:
        spec.append((8,[a],b,n,[1.5,4,7.5,12.5][i]))
for j,x,n,m in [(2,['E','IE'],40,104),(3,['W2','H2'],80,274),(4,['W3','H3'],80,124),(5,['W5','H5'],12,180)]:
    spec.append((j,[z+'.'+a for z in x for a in ['R','B']],18,n,m))
spec.append((7,['LS.B','LW.B','LH.B'],18,24,520))
allstreams=set();total=0
for t in [1,2]:
    keys=set();jobs=set();cost=Counter();cnt=Counter();long=0
    for j,labels,b,n,m in spec:
        n=4 if t==1 else n
        cnt[j]+=len(labels)*n;cost[j]+=n*m
        if j==7:long+=len(labels)*n
        for r in range(n):
            seed=5340000000000+t*10**9+j*10**7+b*10000+r*10
            assert seed//10**9==5340+t and seed+5<5340000000000+t*10**9+j*10**7+(b+1)*10000
            keys.add((j,b,r,seed))
            for z in labels:
                assert (seed,z) not in jobs
                jobs.add((seed,z))
    for j,b,r,seed in keys:
        for k in range(6):
            assert seed+k not in allstreams
            allstreams.add(seed+k)
    print(t,len(keys),len(jobs),long,4*len(jobs),24*len(jobs),sum(cost.values()),'MiB',(640*(len(jobs)-long)+1216*long)/1024)
    print([cnt[i] for i in range(9)],[cost[i] for i in range(9)])
    total+=sum(cost.values())
print(len(allstreams),total,[round(25+1.25*total/(60*v),3) for v in [25,30,35]],1.25*total/5700)
a=.05/11
print('zero risk',1-a**(1/384),'all',a**(1/32),'n24',(.05/3)**(1/24))
for n in [32,384]:
    print('Fisher vs zero',n,next(k for k in range(1,n+1) if comb(n,k)*220<comb(2*n,k)))
print('Fisher 1/32',32/64)
def mixture(n,constant,lower,theta):
    return sum(w*(1+h*(constant-theta)/(theta-lower))**n for w,h in [(.2,.5),(.3,.9),(.5,1)])
for n,c in [(80,320),(80,80),(96,160),(40,80)]:
    lo=-24;hi=25
    for _ in range(70):
        x=(lo+hi)/2
        if mixture(n,x,-25,0)>c:hi=x
        else:lo=x
    print('constant gain threshold',n,c,hi,'clone',mixture(n,0,-25,-2))
for p in [.01,.02,.03,.05]:
    print('Pr>=8',p,1-sum(comb(384,k)*p**k*(1-p)**(384-k) for k in range(8)))
for b in W:
    def tail(p):return sum(comb(b,k)*p**k*(1-p)**(b-k) for k in range(b//2+1,b+1))
    print(b,[round(tail(p),11) for p in (.86058422564,.4,.3,79/4096)])
for t in [1,2,4,8]:
    p=(1-exp(-.22*t))/2
    print(t,(1-p)**12,sum(comb(12,k)*p**k*(1-p)**(12-k) for k in range(3)))
rows=list(csv.DictReader((Path(__file__).parent/'probe.csv').open()))
assert len(rows)==48*2*24
for b in W:
    for c in ['NegB','NegB0']:
        q=[x for x in rows if x['B']==str(b) and x['control']==c and x['port'][-1]!='s']
        assert len(q)==192
        print(b,c,[sum(int(x['K'])>0 for x in q if x['port'].endswith(k)) for k in 'md'],Counter(max(int(i['K']) for i in q if int(i['r'])==r) for r in range(12)))

# Exact decision tests for the contract (all inputs in quarter-turn units as Fractions).
from fractions import Fraction as F
from math import prod
def vtest(xs,theta,ell,items):
    assert ell<theta<25 and xs and all(ell<=x<=25 for x in xs)
    value=sum(w*prod(1+z*(x-F(theta))/(theta-ell) for x in xs)
              for z,w in [(F(1,2),F(1,5)),(F(9,10),F(3,10)),(F(1),F(1,2))])
    return value>20*items
def fisher(x,y,n=384,m=384):
    s=x+y
    assert 0<=x<=n and 0<=y<=m
    return F(sum(comb(n,k)*comb(m,s-k) for k in range(x,min(n,s)+1)),comb(n+m,s))
def cp_gate(n,x,p,items,upper=False):
    assert 0<=x<=n
    support=range(x+1) if upper else range(x,n+1)
    return 20*items*sum(comb(n,k)*p**k*(1-p)**(n-k) for k in support)<1
assert vtest([0]*80,-2,-25,16) and not vtest([0]*80,0,-25,16)
assert vtest([25]*80,12,0,16) and not vtest([12]*80,12,0,16)
assert not vtest([F(5,4)]*96,0,-25,8) and vtest([F(3,2)]*96,0,-25,8)
assert fisher(8,0)<F(1,220)<fisher(7,0) and fisher(0,0)==1
assert fisher(1,0,32,32)==F(1,2)
assert cp_gate(384,0,F(1,50),11,True)
for n,x,k in [(24,18,3),(32,24,11),(80,53,11)]:
    assert cp_gate(n,x,F(1,2),k) and not cp_gate(n,x-1,F(1,2),k)
# Frozen #38 enumeration. Compare to Stage 2 (seed,label) keys without generating any tape.
index={}
for j,labels,b,n,m in spec:
    for z in labels:index.setdefault((z.split('.')[0],b),[]).append((j,z,n))
cases=[]
for k,((z,b),l) in enumerate(sorted(index.items(),key=lambda q:('S X NB NN E IE W2 H2 W3 H3 W5 H5 P PNB NB0 LS LW LH'.split().index(q[0][0]),q[0][1]))):
    r=k%min(n for j,name,n in l)
    for j,name,n in sorted(l,key=lambda q:q[1][-1]!='R'):
        seed=5342000000000+j*10**7+b*10000+r*10
        assert (seed,name) in jobs
        cases.append((k,name,b,r,k%4))
assert len(index)==39 and len(cases)==len(set(cases))==67
print('Exact decision checks and 39 blind cells / 67 cases OK')
