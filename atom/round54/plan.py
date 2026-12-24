#!/usr/bin/env python3
"""Round 54 FINAL. Standalone arithmetic only (Python 3.9+). No RNG.
--cases writes the frozen input index only. --audit also cross-checks the local
read-only R53 files. No historical module is imported or executed.
"""
import ast
import csv
import hashlib
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from math import comb, prod
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions are mandatory")
W=(6,10,14,18)
NARROW=256
BASE=Path(__file__).resolve().parent.parent
def sha(x):
    return hashlib.sha256(x).hexdigest()

# Static R53 receipts, not observations in R54.
REFS={
    'round53_run/stage2/work.csv': '60da7a3f70f9f31fe01562898431cf0a1f78ce5b1e32f5cf4e95b7d3ebf95655',
    'round53_run/stage2/test_values.csv': 'a64ecc4539fc7bc733eed1ae530ba978c572d9faa6e2e1581e31c2c095bb4e7a',
    'round53_run/stage2/six_ports.csv': 'ca6055ecc84f3a0beff0eaa0e87c12aff7b3439ce26be169bca89fa1007669d4',
    'round53_run/stage2/ports.csv': 'fe3a3427ea2f914bea9218e9a2859494c64d98d3f6c94c35b8c3c027f3bdeed6',
    'round53/plan.py': 'c228ecaa6395c5894fe0cf8f07c7cab96c5c53b42f99dcb68c6fe7b80cb76512',
    'round53/DESIGN_AND_PREREG_FINAL.md': 'da0e57be9766f1eb2ec05d2fad20c8eb4bf805a80dcdad991a903928c6a700f0',
    'round53_run/EXECUTION_AMENDMENT.md': 'e0b4eeae7695015b7b9870b60ded9b86049ab434ac8809e154cc537a524f87fa',
    'round53_run/GATE1_REPORT.md': '10c523d21bdf7d2292db4e372c3692e668f1b88c4c49bab3f70f7f8efe46883e',
    'round53_run/STAGE2_REPORT.md': '1af46be4ba19756db2b33bf594622f865a12d10dd46e290b54ccf77f95a9a25f',
    'round53_2b_smoke/src/atom.c': '0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d',
    'round50/r50_v3.py': '7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af',
}
# condition, B, arm -> (n53, sum of E6)
COST={
    ('E', 18, 'C'): (40, 1613947624),
    ('E', 18, 'R'): (40, 226399553),
    ('H2', 18, 'C'): (80, 3191659191),
    ('H2', 18, 'R'): (80, 8147469767),
    ('H3', 18, 'C'): (40, 1609880345),
    ('H3', 18, 'R'): (40, 1010415089),
    ('H5', 18, 'C'): (12, 497029005),
    ('H5', 18, 'R'): (12, 44439236),
    ('IE', 18, 'C'): (40, 1614195258),
    ('IE', 18, 'R'): (40, 202412194),
    ('LE', 18, 'C'): (16, 2562305614),
    ('LH3', 18, 'C'): (16, 2556960949),
    ('LS', 18, 'C'): (16, 2555705718),
    ('LW3', 18, 'C'): (16, 2648629281),
    ('NB', 6, 'C'): (96, 114939279),
    ('NB', 6, 'R'): (64, 78281883),
    ('NB', 10, 'C'): (96, 356782606),
    ('NB', 10, 'R'): (64, 219710544),
    ('NB', 14, 'C'): (96, 705767572),
    ('NB', 14, 'R'): (64, 419188092),
    ('NB', 18, 'C'): (96, 1116773661),
    ('NB', 18, 'R'): (64, 696447355),
    ('NB0', 6, 'C'): (16, 20347213),
    ('NB0', 10, 'C'): (16, 58897280),
    ('NB0', 14, 'C'): (16, 118192320),
    ('NB0', 18, 'C'): (16, 175746678),
    ('NN', 6, 'C'): (64, 79191241),
    ('NN', 6, 'R'): (64, 78123255),
    ('NN', 10, 'C'): (64, 214946063),
    ('NN', 10, 'R'): (64, 216415582),
    ('NN', 14, 'C'): (64, 417868796),
    ('NN', 14, 'R'): (64, 417581014),
    ('NN', 18, 'C'): (64, 690800952),
    ('NN', 18, 'R'): (64, 690119194),
    ('P', 6, 'C'): (96, 288058550),
    ('P', 6, 'R'): (16, 17302876),
    ('P', 10, 'C'): (96, 798337574),
    ('P', 10, 'R'): (16, 159372147),
    ('P', 14, 'C'): (96, 2644443494),
    ('P', 14, 'R'): (16, 309847527),
    ('P', 18, 'C'): (96, 6544171072),
    ('P', 18, 'R'): (96, 2604277609),
    ('PNB', 6, 'C'): (16, 55393487),
    ('PNB', 10, 'C'): (16, 133124335),
    ('PNB', 14, 'C'): (16, 279700946),
    ('PNB', 18, 'C'): (96, 2624737425),
    ('S', 6, 'C'): (32, 48168291),
    ('S', 6, 'R'): (32, 3264404),
    ('S', 10, 'C'): (32, 220963759),
    ('S', 10, 'R'): (32, 153966108),
    ('S', 14, 'C'): (32, 605752682),
    ('S', 14, 'R'): (32, 1475800750),
    ('S', 18, 'C'): (80, 3219298967),
    ('S', 18, 'R'): (80, 8860709705),
    ('W2', 18, 'C'): (80, 3262452336),
    ('W2', 18, 'R'): (80, 7853024352),
    ('W3', 18, 'C'): (40, 1664706181),
    ('W3', 18, 'R'): (40, 585341974),
    ('W5', 18, 'C'): (12, 524414486),
    ('W5', 18, 'R'): (12, 36378250),
    ('X', 6, 'C'): (8, 9536910),
    ('X', 6, 'R'): (8, 796616),
    ('X', 10, 'C'): (8, 43632969),
    ('X', 10, 'R'): (8, 39283628),
    ('X', 14, 'C'): (8, 119617837),
    ('X', 14, 'R'): (8, 299560313),
    ('X', 18, 'C'): (80, 2539452993),
    ('X', 18, 'R'): (80, 7003691421),
}
# r-ordered four-input K totals: B6 P2d,P3d, B10 P2d,P3d. Unit: quarter turn.
PAIRS=(
    (0, 0, 11, 11),(0, 0, 3, 3),(0, 1, 6, 4),(0, 0, 8, 9),
    (0, 0, 19, 0),(0, 0, 2, 0),(0, 1, 5, 8),(0, 0, 2, 0),
    (0, 0, 13, 0),(0, 0, 7, 11),(1, 0, 22, 16),(0, 0, 12, 9),
    (0, 0, 7, 4),(0, 0, 0, 6),(1, 0, 9, 9),(0, 0, 8, 3),
    (0, 0, 18, 2),(0, 0, 4, 0),(0, 0, 34, 32),(0, 0, 7, 5),
    (0, 0, 0, 0),(0, 0, 8, 12),(0, 0, 2, 2),(0, 0, 0, 0),
    (0, 0, 2, 0),(0, 0, 4, 4),(0, 0, 13, 7),(0, 0, 0, 0),
    (0, 0, 17, 14),(0, 0, 4, 2),(0, 0, 13, 11),(0, 0, 11, 7),
    (0, 0, 12, 6),(0, 0, 16, 15),(0, 0, 0, 0),(0, 0, 2, 0),
    (0, 0, 9, 5),(0, 0, 0, 5),(0, 0, 0, 0),(0, 0, 4, 5),
    (0, 0, 11, 4),(0, 0, 2, 2),(0, 0, 1, 2),(0, 0, 7, 7),
    (0, 1, 12, 12),(0, 0, 5, 4),(0, 0, 10, 8),(0, 0, 25, 15),
    (0, 0, 8, 3),(0, 0, 0, 8),(0, 0, 0, 2),(0, 0, 8, 0),
    (0, 0, 2, 2),(0, 0, 4, 9),(0, 0, 0, 2),(0, 0, 12, 15),
    (0, 0, 0, 11),(0, 0, 12, 12),(0, 0, 15, 2),(0, 0, 4, 2),
    (1, 0, 0, 0),(0, 1, 0, 0),(1, 0, 6, 2),(0, 0, 5, 1),
    (0, 0, 0, 13),(0, 0, 1, 0),(0, 0, 8, 8),(0, 0, 0, 0),
    (2, 0, 2, 2),(2, 0, 14, 6),(2, 0, 16, 16),(0, 0, 2, 1),
    (0, 0, 31, 11),(1, 0, 6, 11),(0, 0, 3, 0),(0, 0, 0, 0),
    (0, 0, 10, 5),(0, 0, 4, 4),(0, 0, 4, 9),(0, 0, 5, 3),
    (0, 0, 4, 1),(0, 0, 8, 13),(0, 0, 8, 0),(0, 0, 7, 8),
    (2, 0, 8, 10),(0, 0, 5, 2),(0, 0, 6, 3),(0, 0, 8, 7),
    (0, 0, 2, 2),(1, 0, 18, 13),(0, 0, 0, 0),(2, 0, 12, 0),
    (1, 3, 4, 4),(0, 0, 12, 10),(0, 0, 0, 0),(0, 0, 9, 5),
)

def audit():
    for rel,h in REFS.items():
        assert sha((BASE/rel).read_bytes())==h,rel
    src=ast.parse((BASE/'round50/r50_v3.py').read_bytes())
    text=next(ast.literal_eval(node.value) for node in src.body if isinstance(node,ast.Assign)
              and getattr(node.targets[0],'id','')=='V2_C')
    raw=text.split('typedef struct {int a,f',1)[0].encode()
    assert len(raw)==3797 and sha(raw)=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
    def read(s):
        with (BASE/'round53_run/stage2'/(s+'.csv')).open(newline='') as f:
            yield from csv.DictReader(f)
    jobs=defaultdict(dict)
    for q in read('work'):
        key=q['condition'],int(q['B']),q['arm']
        assert q['seed'] not in jobs[key]
        jobs[key][q['seed']]=int(q['E6'])
    assert COST=={k:(len(v),sum(v.values())) for k,v in jobs.items()}
    values={}
    for q in read('ports'):
        if q['condition']=='P' and q['arm']=='C' and q['B'] in ('6','10') and q['port'] in ('P2d','P3d'):
            b=int(q['B'])
            r,zero=divmod(int(q['seed'])-5342060000000-10000*b,10)
            k=(b,q['port'],r,q['input'])
            assert zero==0 and 0<=r<96 and k not in values
            values[k]=int(q['K'])
    assert len(values)==1536
    inputs=('00','01','10','11')
    order=[(b,p) for b in (6,10) for p in ('P2d','P3d')]
    assert tuple(tuple(sum(values[b,p,r,u] for u in inputs) for b,p in order)
                 for r in range(96))==PAIRS
    checked=set()
    for q in read('six_ports'):
        b,p,u=int(q['B']),q['port'],q['input']
        if (b,p) in order and q['condition']=='P' and q['arm']=='C':
            vv=[values[b,p,r,z] for r in range(96) for z in (inputs if u=='all' else [u])]
            for field,num in [('mean',sum(vv)),('Q',vv.count(25)),('atLeastOne',len(vv)-vv.count(0))]:
                assert abs(F(q[field])-F(num,len(vv)))<F(1,10**14)
            checked.add((b,p,u))
    assert len(checked)==20
    tv=list(read('test_values'))
    assert len(tv)==47 and [(q['unit'],q['port']) for q in tv if q['decision']=='False']==[('P10-6','P3d')]
    for i,p in enumerate(('P2d','P3d')):
        x,=[q for q in tv if q['unit']=='P10-6' and q['port']==p]
        assert int(x['n'])==96 and F(x['exactStatistic'])==vstat([F(v[i+2]-v[i],4) for v in PAIRS],0,-25)

# Labels use the same internal condition tokens as R53.
def rows():
    for i,b in enumerate(W):
        yield 0,b,'S.R S.C',80 if b==18 else 32
        yield 1,b,'X.R X.C',80 if b==18 else 8
        yield 6,b,'P.C',NARROW if b<=10 else 96
        yield 6,b,'P.R PNB.C',96 if b==18 else 16
        yield 8,b,'NB.C',96
        yield 8,b,'NB.R NN.R NN.C',64
        yield 8,b,'NB0.C',16
    yield 2,18,'E.R E.C IE.R IE.C',40
    yield 3,18,'W2.R W2.C H2.R H2.C',80
    yield 4,18,'W3.R W3.C H3.R H3.C',40
    yield 5,18,'W5.R W5.C H5.R H5.C',12
    yield 7,18,'LS.C LE.C LW3.C LH3.C',16

def seed(t,j,b,r):
    assert t in (1,2) and 0<=j<=8 and b in W and 0<=r<=255
    k=5440000000000+t*10**9+j*10**7+b*10000+r*10
    assert 10*r+5<10000 and 10000*b+10*r+5<10**7
    return k

F3={'P10-6':(10,'P',6,'P',256),'P14-10':(14,'P',10,'P',96),
    'P18-14':(18,'P',14,'P',96),'P-PNB':(18,'P',18,'PNB',96)}

def pair_ids(t,unit):
    a,ca,b,cb,n=F3[unit]
    return [((seed(t,6,a,r),ca+'.C'),(seed(t,6,b,r),cb+'.C')) for r in range(4 if t==1 else n)]

def matrix(verbose):
    allkeys=set()
    total=F(0)
    assert len(COST)==68 and sum(x[0] for x in COST.values())==3200
    assert sum(x[1] for x in COST.values())==90396151378
    for t in (1,2):
        keys=set()
        jobs=set()
        cells=set()
        cost=Counter()
        count=Counter()
        catalog={}
        for j,b,labels,n2 in rows():
            n=4 if t==1 else n2
            for label in labels.split():
                c,a=label.split('.')
                key=c,b,a
                assert key not in cells
                cells.add(key)
                old,events=COST[key]
                assert n2-old==(160 if label=='P.C' and b in (6,10) else 0)
                catalog.setdefault((c,b),[]).append((j,a,n))
                cost[j]+=F(events*n,old)
                for r in range(n):
                    s=seed(t,j,b,r)
                    assert (s,label) not in jobs
                    jobs.add((s,label))
                    keys.add((j,b,r,s))
                    count[j]+=1
        assert len(cells)==68 and cells==set(COST)
        assert 68*6==408 and 68*67*6==27336
        assert sum(count.values())*24==(6528,84480)[t-1]
        # All B=6,10 C.P jobs, plus exactly the matching C.P18 / R.P18 pair.
        assert all((seed(t,6,18,r),'P.R') in jobs for r in range(4 if t==1 else 96))
        for j,b,r,s in keys:
            for k in range(6):
                z=s+k
                assert z not in allkeys and not str(z).startswith(('522','5310','5320','5330','5335','5341','5342'))
                assert (z//10**9,z//10**7%100,z//10000%1000,z//10%1000,z%10)==(5440+t,j,b,r,k)
                allkeys.add(z)
        uses=Counter()
        for unit,(a,ca,b,cb,n) in F3.items():
            pairs=pair_ids(t,unit)
            assert len(set(pairs))==len(pairs)==(4 if t==1 else n)
            for r,(left,right) in enumerate(pairs):
                assert left in jobs and right in jobs
                assert left==(seed(t,6,a,r),ca+'.C') and right==(seed(t,6,b,r),cb+'.C')
                assert (left[0]==right[0])==(unit=='P-PNB')
                uses.update([left,right])
        for b in W:
            for r in range(4 if t==1 else 256 if b<=10 else 96):
                assert uses[seed(t,6,b,r),'P.C']==(1 if b==6 or (b==10 and r>=96) else 2)
        expected=([32,32,16,16,16,16,48,16,80],[352,208,160,320,160,48,992,64,1216])[t-1]
        assert [count[j] for j in range(9)]==expected
        assert len(jobs)==sum(expected) and len(keys)==(84,1556)[t-1]
        mib=F(len(jobs)*640+count[7]*576,1024)
        assert mib==(179,2236)[t-1]
        total+=sum(cost.values())
        if verbose:
            print('stage',t,'keys/streams/jobs/boards/ports/MiB',len(keys),6*len(keys),len(jobs),len(jobs)*4,len(jobs)*24,mib)
            print('E6 millions j0..8',*[format(float(cost[i]/10**6),'.6f') for i in range(9)],'total',sum(cost.values()))
    assert len(allkeys)==9840
    assert total==F(90396151378)+sum(F(e*4,n) for n,e in COST.values())+F(160*(288058550+798337574),96)
    v=min(F('41.67524'),30)
    minutes=25+total*F(5,4)/(60*10**6*v)
    assert minutes<100 and v==30
    if verbose:print('events',total,'padded',float(total*F(5,4)),'minutes',float(minutes),'120min floor M/s',float(total*F(5,4)/5700000000))
    return catalog,jobs

def case_index(catalog,jobs):
    order='S X NB NN E IE W2 H2 W3 H3 W5 H5 P PNB NB0 LS LE LW3 LH3'.split()
    cells=sorted(catalog,key=lambda q:(order.index(q[0]),q[1]))
    out=[]
    for k,(c,b) in enumerate(cells):
        items=catalog[c,b]
        r=k%min(n for j,a,n in items)
        for j,a,n in sorted(items,key=lambda item:item[1]!='R'):
            s=seed(2,j,b,r)
            assert (s,c+'.'+a) in jobs and r<n
            out.append('%03d,%d,%s,%d,%s,%d,%d,%02d,%d,%d\n' %
                       (len(out)+1,k,c,b,a,j,r,int(format(k%4,'02b')),s,100 if j==7 else 25))
    assert len(cells)==40 and len(out)==68 and len(set(out))==68
    return ''.join(out)

# Fixed-size tests. X values in actual turns, all exact rationals.
LAM=((F(1,2),F(1,5)),(F(9,10),F(3,10)),(F(1),F(1,2)))
def vstat(xs,theta,ell):
    assert ell<theta<25 and xs and all(ell<=x<=25 and (4*F(x)).denominator==1 for x in xs)
    theta=F(theta)
    return sum(w*prod((1+l*(F(x)-theta)/(theta-ell))**k for x,k in Counter(xs).items()) for l,w in LAM)
def binom(n,p):
    assert 0<=p<=1
    a,b=F(p).as_integer_ratio()
    return tuple(F(comb(n,k)*a**k*(b-a)**(n-k),b**n) for k in range(n+1))
def cp_pass(n,k,p,items,upper=False):
    assert 0<=k<=n
    v=binom(n,p)
    return sum(v[:k+1] if upper else v[k:])*20*items<1
def fisher(n,x,y):
    s=x+y
    return F(sum(comb(n,i)*comb(n,s-i) for i in range(x,min(n,s)+1)),comb(2*n,s))
def confirm(label,xs,*,unit=None,dq=None,mean_c=None,mean_gap=None):
    """One Stage 2 F1-F3 item. xs are exact four-input means or paired
    differences in turns (int or Fraction); dq is the exact cap-rate gap.
    F3.gap requires unit='P10-6', 'P14-10' or 'P18-14'. For F3.pnb,
    mean_c and mean_gap refer to P.C and P.C minus P.R at width 18.
    """
    n,lo,t,items={
        'F1a':(80,-25,-2,4),'F1b':(40,-25,0,4),
        'F2.abs2':(80,0,12,16),'F2.abs3':(40,0,12,16),
        'F2.pair2':(80,-25,-2,16),'F2.pair3':(40,-25,0,16),
        'F3.gap':(96,-25,0,8),'F3.pnb':(96,-25,0,8)
    }[label]
    if label=='F3.gap':
        assert unit in ('P10-6','P14-10','P18-14')
        n=F3[unit][-1]
    assert len(xs)==n and all(isinstance(x,(int,F)) for x in xs)
    ok=vstat(xs,t,lo)>20*items
    avg=F(sum(xs),n)
    if label=='F1a':
        assert isinstance(dq,(F,int)) and -1<=dq<=1 and (dq*(4*n))%1==0
        ok=ok and avg>=-1 and dq>=-F(1,20)
    if label=='F1b':ok=ok and avg>=2
    if label=='F2.pair2':ok=ok and avg>=-1
    if label=='F3.pnb':
        assert all(isinstance(q,(F,int)) and (q*(4*n))%1==0 for q in (mean_c,mean_gap))
        ok=ok and mean_c>=12 and mean_gap>=-1
    return ok

def binary_gates(hundred,full,positive,cap):
    """F4 and F5 only, Stage 2. Counts are environment-level. Separate
    hard gates on other controls and on Stage 1 remain mandatory."""
    assert all(len(x)==4 and all(isinstance(v,int) for v in x) for x in (hundred,full,positive,cap))
    assert all(0<=a<=b<=96 for a,b in zip(cap,positive))
    a=[cp_pass(16,x,F(1,2),4) for x in hundred]
    b=[cp_pass(n,x,F(1,2),11) for n,x in zip((32,32,32,80),full)]
    c=[cp_pass(96,x,F(3,50),11,True) for x in cap]
    d=[220*fisher(96,positive[0],x)<1 for x in positive[1:]]
    return all(a+b+c+d) and positive[3]==0 and not any(cap)

def edge_tests():
    assert 4+4+16+8+4+11==47
    assert 47+(8+8+8+3)+(8+4+4)==90
    assert confirm('F1a',[0]*80,dq=F(-1,20))
    assert not confirm('F1a',[0]*80,dq=F(-17,320))
    assert not confirm('F1b',[0]*40) and confirm('F1b',[4]*40)
    assert confirm('F2.pair2',[0]*80) and not confirm('F2.pair3',[0]*40)
    assert confirm('F2.abs2',[25]*80) and not confirm('F2.abs3',[12]*40)
    for u in ('P10-6','P14-10','P18-14'):
        n=F3[u][-1]
        assert not confirm('F3.gap',[0]*n,unit=u)
        assert confirm('F3.gap',[25]*8+[0]*(n-8),unit=u)
        assert not confirm('F3.gap',[25]*7+[0]*(n-7),unit=u)
        try:
            confirm('F3.gap',[25]*(96 if n==256 else 256),unit=u)
        except AssertionError:
            pass
        else:
            raise AssertionError('wrong pairing denominator accepted')
    assert confirm('F3.pnb',[12]*96,mean_c=12,mean_gap=-1)
    assert not confirm('F3.pnb',[12]*96,mean_c=12,mean_gap=F(-385,384))
    for n,m,k in [(16,4,13),(32,11,24),(80,11,53)]:
        assert [x for x in range(n+1) if cp_pass(n,x,F(1,2),m)]==list(range(k,n+1))
    assert [x for x in range(97) if cp_pass(96,x,F(3,50),11,True)]==[0]
    # Check all 97x97 decisions via an independent fixed-margin recurrence.
    for s in range(193):
        tail=0
        for x in range(min(96,s),max(0,s-96)-1,-1):
            tail+=comb(96,x)*comb(96,s-x)
            assert fisher(96,x,s-x)==F(tail,comb(192,s))
        assert tail==comb(192,s)
    def example(p):
        return binary_gates([13]*4,[24,24,24,53],p,[0]*4)
    assert example([8,0,0,0]) and not example([7,0,0,0])
    assert not example([96,0,0,1]) and not example([96,96,0,0])

def sum_cdf(hist,n,t):
    """Pr(sum <= t), exact integer coefficients of a polynomial power.
    A(z)=z^(-min) sum h_i z^i. Differentiate A^n and equate coefficients.
    """
    base=min(hist)
    stop=t-n*base
    if stop<0:return F(0)
    if t>=n*max(hist):return F(1)
    a=hist[base]
    other=sorted((i-base,w) for i,w in hist.items() if i>base)
    c=[a**n]
    for k in range(1,stop+1):
        v=0
        for i,w in other:
            if i>k:break
            v+=((n+1)*i-k)*w*c[k-i]
        q,r=divmod(v,k*a)
        assert r==0 and q>=0
        c.append(q)
    return F(sum(c),sum(hist.values())**n)

def logbin(num,den,M):
    """floor(M log2(num/den)), integer comparisons only."""
    x,y=num**M,den**M
    d=x.bit_length()-y.bit_length()
    return d-int((x<<max(0,-d))<(y<<max(0,d)))

def fail_bounds(hist,n=256):
    """Bounds on exact non-rejection probability for the full mixture.
    Lower: AM-GM for each component at fixed sum. Upper: if Z>=240,
    weighted AM-GM gives V >= .2 sqrt(Z)+.3 Z^.9+.5 Z > 160.
    Rounding each log down widens, never shrinks, the failure event.
    """
    assert min(hist)>-100 and 15**2<240 and 138**10<240**9
    assert 2*15+3*138+5*240>1600
    a,b=n*min(hist),n*max(hist)
    while a<b:
        s=(a+b+1)//2
        if sum(w*(1+l*F(s,100*n))**n for l,w in LAM)<=160:a=s
        else:b=s-1
    lo=sum_cdf(hist,n,a)
    M=1024
    h=Counter()
    for d,w in hist.items():h[logbin(100+d,100,M)]+=w
    hi=sum_cdf(h,n,logbin(240,1,M))
    assert 0<lo<=hi<1
    return lo,hi

def power():
    assert len(PAIRS)==96 and [sum(v) for v in zip(*PAIRS)]==[17,7,680,519]
    assert sum_cdf({-1:2,1:3},3,-1)==F(44,125)
    rates=[]
    for i in (0,1):
        xs=[F(v[i+2]-v[i],4) for v in PAIRS]
        old=vstat(xs,0,-25)
        assert (old>160)==(i==0)
        rates.append(sum(xs)/2400)
        print('R53 P%dd mean gap'% (2+i),sum(xs)/96,'V',float(old),'sensitivity p',rates[-1])
    for mode in ('cross','paired'):
        bounds=[]
        for i in (0,1):
            h=Counter(a[i+2]-b[i] for a in PAIRS for b in (PAIRS if mode=='cross' else (a,)))
            assert F(sum(d*w for d,w in h.items()),100*sum(h.values()))==rates[i]
            bounds.append(fail_bounds(h))
        # Do not assume independent ports.
        joint=max(lo for lo,hi in bounds),sum(hi for lo,hi in bounds)
        for label,(lo,hi) in zip(('P2d','P3d','joint'),bounds+[joint]):
            assert hi<F(1,2*10**26)
            assert lo>F(1,10**50)
            print(mode,label,'failure enclosed (rounded display) %.8e .. %.8e'%(float(lo),float(hi)))
    p,q=rates
    assert p+q<1
    for n in (96,224,240,256):
        # Exactly eight high values required. Exact binomial marginal power.
        assert vstat([25]*7+[0]*(n-7),0,-25)<160<vstat([25]*8+[0]*(n-8),0,-25)
        a,b=[sum(binom(n,x)[8:]) for x in (p,q)]
        lower=max(0,a+b-1)
        # Disjoint high events within each draw: exact joint via multinomial.
        bothfail=sum(comb(n,i)*comb(n-i,j)*p**i*q**j*(1-p-q)**(n-i-j)
                     for i in range(8) for j in range(8))
        disjoint=a+b-1+bothfail
        assert lower<=disjoint<=a*b<=min(a,b)
        assert (min(a,b)>=F(95,100) and lower>=F(92,100))==(n==NARROW)
        print('two-point',n,'P2d P3d joint_L disjoint independent',
              *[format(float(x),'.12f') for x in (a,b,lower,disjoint,a*b)])

INDEX='09ec6478834018bc02053329c2ab58650cac8866afc0def45eb4f28a6a7a2996'
if __name__=='__main__':
    flags=set(sys.argv[1:])
    assert flags<={'--cases','--audit'}
    if '--audit' in flags:audit()
    listing=case_index(*matrix('--cases' not in flags)).encode('ascii')
    assert sha(listing)==INDEX
    if '--cases' in flags:sys.stdout.buffer.write(listing)
    else:
        edge_tests()
        power()
        print('AGY #39',INDEX,'OK. No simulation or formal RNG.')
