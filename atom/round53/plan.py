#!/usr/bin/env python3
"""Round 53 FINAL. Python 3.9+. Pure arithmetic. No RNG or execution of reference sources.
Default verifies all local inputs when installed in the project. --standalone skips
the reference tree. --cases prints the canonical external index only, never answers.
"""
import ast, csv, hashlib, json, sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from math import comb, prod
from pathlib import Path

if not __debug__:
    raise SystemExit("enable assertions")
BASE = Path(__file__).resolve().parent.parent
def sha(b):
    return hashlib.sha256(b).hexdigest()
PREFIX = "5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642"
FILES = {
    'round53_b3_stress/STRESS_REPORT.md': 'fc74ed712446ce9b1a77f42d35e8dd9a8b715cd2c777f00b1a322a3ea7031830',
    'round53_b3_stress/budget.json': '5c05c0418c6498b78f6d945c0b5a6015190e0672ddeaf97ec4ec0510bebd4966',
    'round53_b3_stress/cost.csv': '48ff91906d25125da17910b293cf65b05142bc53efc01795b5dd91e59adca9c7',
    'round53_b3_stress/long.csv': '479407e62408bc8fbf21eaa37964e84e7c541ee40802febcb2758bac5123176e',
    'round53_b3_stress/rank.json': '36e45852cec6cad3632ff3071cbf23e9498f72d929018602a4a166dffb5fd2b3',
    'round53_b3_stress/zero/minimal.json': '4d7cd22e5c6ed6ddfa93a3a6557867c517ae53272f7f907d91453f84449cb513',
    'round53_b3_stress/zero/order_min.json': 'ae5315d97e6d70a51008fb6ad6a5cf148a0650c90af666f1d792fa43444a4e22',
    'round53_b3_contract/ROUND53_PREREG_DRAFT.md': '41a69f479bb3a60fc00c881d34a124eb1de295711f0c8acc479605005eb335a5',
    'round53_b3_contract/NEGB_ANALYSIS.md': '381c57c0504566a41487795544d3d5e5413510c4673afb97edea811ca84b828e',
    'round53_2b_smoke/src/atom.c': '0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d',
    'round50/r50_v3.py': '7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af',
}
# mean environment event counts at the actual six-port cutoff, per job
MEASURED = {
    ('S', 18, 'R'): F('438068791.25'),
    ('S', 18, 'B3'): F('159586822.5'),
    ('E', 18, 'R'): F('3057509'),
    ('E', 18, 'B3'): F('160017769.5'),
    ('W3', 18, 'R'): F('13882428.5'),
    ('W3', 18, 'B3'): F('165459370.5'),
    ('H3', 18, 'R'): F('41231861.5'),
    ('H3', 18, 'B3'): F('159716058.5'),
    ('W5', 18, 'R'): F('3049475.75'),
    ('W5', 18, 'B3'): F('43681101'),
    ('H5', 18, 'R'): F('3769141.25'),
    ('H5', 18, 'B3'): F('41324454.75'),
    ('400k', 6, 'R'): F('1105385.75'),
    ('400k', 6, 'B3'): F('2990023.5'),
    ('400k', 10, 'R'): F('13838070.25'),
    ('400k', 10, 'B3'): F('8313284'),
    ('400k', 14, 'R'): F('16295791'),
    ('400k', 14, 'B3'): F('28952765'),
    ('400k', 18, 'R'): F('26951313'),
    ('400k', 18, 'B3'): F('69131707.5'),
}
W = (6, 10, 14, 18)
LONG = ('LS','LE','LW3','LH3')
def verify_sources():
    for f,h in FILES.items():
        assert sha((BASE/f).read_bytes()) == h, f
    src = ast.parse((BASE/'round50/r50_v3.py').read_bytes())
    v = next(ast.literal_eval(a.value) for a in src.body
             if isinstance(a,ast.Assign) and getattr(a.targets[0],'id','')=='V2_C')
    raw = v[:v.index('typedef struct {int a,f')].encode()
    assert len(raw)==3797 and sha(raw)==PREFIX
    p = BASE/'round53_b3_stress'
    def load(name):
        return json.loads((p/(name+'.json')).read_text(),parse_float=F)
    def table(name):
        with (p/(name+'.csv')).open() as stream:
            return list(csv.DictReader(stream))
    cost = {(r['case'],int(r['B']),r['arm']):F(r['mean_E']) for r in table('cost')}
    budget = load('budget')
    assert budget['v']==30000000 and budget['jobs']==1280 and budget['reserve']==1800
    for r in budget['rows']:
        for arm in ('R','B3'):
            k = (r['c'],r['b'],arm)
            assert r['per_'+arm]==cost[k]
        assert r['allowance']==F(5,4)*r['n']*(r['per_R']+r['per_B3'])
    assert abs(sum(r['allowance'] for r in budget['rows'])/budget['v']+1800-budget['total'])<F(1,1000000)
    assert len(MEASURED)==20 and all(cost[k]==x for k,x in MEASURED.items())
    long = [r for r in table('long') if r['arm']=='B3' and r['port'].endswith('d')]
    assert len(long)==8 and all(int(r['completed'])==16 and F(r['E_mean'])<=cost[r['case'],18,'B3'] for r in long)
    rank = {r['p']:r for r in load('rank')}
    for k,r in rank.items():
        u=r['mu']
        assert [u[i+1]-u[i] for i in (0,1,2,4,5,6)]==r['delta']
        assert r['gap']==min(r['delta'])
    assert [rank[t+'k']['caps'] for t in ('135','150','165','180','200')]==[128,128,120,125,128]
    win = max((r for r in rank.values() if r['gap']>0 and all(12<=r['mu'][i]<25 for i in (3,7))),
              key=lambda r:(r['gap'],-int(r['p'][:-1])))
    assert win['p']=='400k' and win['caps']==34 and win['gap']==F(19,8)
    assert win['mu']==[0,2.375,15.625,23.3125,0,2.8125,9.375,23.3125]
    a=load('zero/minimal')
    b=load('zero/order_min')
    assert a['locked_slots']==[0,1] and a['stuck_moves']==[2,3,4,5,10,11]
    assert a['tested_subsequences']==63 and a['legal_single']==4032
    assert len(b['actions'])==a['order_min']==809 and b['one_delete_minimal']
    assert b['actions'][-1]==1379 and len(b['original_first_failure_prefix'])==1337
    assert b['holes']==[0,1,2,3,4,6] and b['first_column_delayed']==[12]

# One row = one common-prefix subgroup. Cost in millions, including all listed jobs.
def rows():
    def obs(c,b,arm):
        return MEASURED[c,b,arm]/10**6
    for i,b in enumerate(W):
        yield 0,b,'S.R S.C',80 if b==18 else 32,[5,24,75,152][i]
        yield 1,b,'X.R X.C',80 if b==18 else 8,[4,19,59,106][i]
        yield 6,b,'P.C',96,obs('400k',b,'B3')
        yield 6,b,'P.R PNB.C',96 if b==18 else 16,obs('400k',b,'R')+[4,10,20,32][i]
        m=F([3,8,15,25][i],2)
        yield 8,b,'NB.C',96,m
        yield 8,b,'NB.R NN.R NN.C',64,3*m
        yield 8,b,'NB0.C',16,m
    yield 2,18,'E.R E.C IE.R IE.C',40,104
    yield 3,18,'W2.R W2.C H2.R H2.C',80,274
    yield 4,18,'W3.R W3.C H3.R H3.C',40,142
    yield 5,18,'W5.R W5.C H5.R H5.C',12,sum(obs(c,18,a) for c in ('W5','H5') for a in ('R','B3'))
    yield 7,18,'LS.C LE.C LW3.C LH3.C',16,sum(obs(c[1:],18,'B3') for c in LONG)

def seed(t,j,b,r):
    assert t in (1,2) and 0<=j<=8 and b in W and 0<=r<96
    x=5340000000000+t*10**9+j*10**7+b*10000+10*r
    assert (x//10**9,x//10**7%100,x//10000%1000,x%10000)==(5340+t,j,b,10*r)
    return x

def matrix(verbose):
    seen=set()
    total=0
    for t in (1,2):
        keys=set()
        jobs=set()
        count=Counter()
        costs=Counter()
        catalog={}
        for j,b,labels,n,m in rows():
            n=4 if t==1 else n
            costs[j]+=m*n
            for label in labels.split():
                c,arm=label.split('.')
                catalog.setdefault((c,b),[]).append((j,arm,n))
                for r in range(n):
                    k=seed(t,j,b,r)
                    keys.add((j,b,r,k))
                    assert (k,label) not in jobs
                    jobs.add((k,label))
                    count[j]+=1
        for j,b,r,k in keys:
            for z in range(k,k+6):
                assert z not in seen and len(str(z))==13 and z//10**9==5340+t
                assert not str(z).startswith(('522','5310','5320','5330','5335'))
                seen.add(z)
        cost=sum(costs.values())
        total+=cost
        mib=(640*len(jobs)+576*count[7])/1024
        expected=([32,32,16,16,16,16,48,16,80],[352,208,160,320,160,48,672,64,1216])[t-1]
        assert [count[i] for i in range(9)]==expected
        assert len(keys)==(84,1236)[t-1] and len(jobs)==sum(expected)
        assert cost==(F('8246.730135'),F('92758.751289'))[t-1]
        assert mib==(179,2036)[t-1]
        if verbose:
            print(t,'keys/streams/jobs/boards/ports/long/MiB',len(keys),len(keys)*6,len(jobs),len(jobs)*4,len(jobs)*24,count[7],mib)
            print('j0..8', [count[i] for i in range(9)],'M', [float(costs[i]) for i in range(9)],float(cost))
    assert len(seen)==7920 and total==F("101005.481424")
    mins=25+total/1440
    assert mins<100 and total*F(5,4)/5700<30
    if verbose:print('streams',len(seen),'M',float(total),'M padded',float(total*F(5,4)),'minutes',float(mins),'v120',float(total*F(5,4)/5700))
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
    assert len(cells)==40 and len(out)==68
    return ''.join(out)

# Fixed-size tests. X values in actual turns, all exact rationals.
LAM=((F(1,2),F(1,5)),(F(9,10),F(3,10)),(F(1),F(1,2)))
def vstat(xs,theta,ell):
    assert ell<theta<25 and xs and all(ell<=x<=25 and (4*F(x)).denominator==1 for x in xs)
    theta=F(theta)
    return sum(w*prod((1+l*(F(x)-theta)/(theta-ell))**k for x,k in Counter(xs).items()) for l,w in LAM)
@lru_cache(None)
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
@lru_cache(None)
def cuts(n,items):
    # Critical largest admissible count on the wider board, for each x.
    vals=[]
    y=-1
    for x in range(n+1):
        while y<n and fisher(n,x,y+1)*20*items<1:y+=1
        assert y<0 or fisher(n,x,y)*20*items<1
        assert y<n and fisher(n,x,y+1)*20*items>=1
        vals.append(y)
    return vals

def decay(n,rates,mode,hard=False):
    # Exact intersection probability by conditioning on the shared count.
    a,b,c,d=(binom(n,p) for p in rates)
    if hard:d=d[:1]+(F(0),)*n # retain probability mass, do not renormalize
    cut=cuts(n,11 if mode=='fan' else 10)
    def below(v,x):return sum(v[:cut[x]+1])
    if mode=='chain': # 6>10 and 10>18
        return sum(b[y]*sum(a[x] for x in range(n+1) if cut[x]>=y)*below(d,y) for y in range(n+1))
    assert mode in ('outer','fan')
    return sum(a[x]*below(c,x)*below(d,x)*(below(b,x) if mode=='fan' else 1) for x in range(n+1))

def confirm(label,xs,*,dq=None,mean_c=None,mean_gap=None):
    """One Stage 2 F1-F3 item. xs are exact four-input means or paired
    differences in turns, dq is the exact cap-rate gap. For F3.pnb,
    mean_c and mean_gap refer to P.C and P.C minus P.R at width 18.
    """
    n,lo,t,items={
        'F1a':(80,-25,-2,4),'F1b':(40,-25,0,4),
        'F2.abs2':(80,0,12,16),'F2.abs3':(40,0,12,16),
        'F2.pair2':(80,-25,-2,16),'F2.pair3':(40,-25,0,16),
        'F3.gap':(96,-25,0,8),'F3.pnb':(96,-25,0,8)
    }[label]
    assert len(xs)==n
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
    assert all(len(x)==4 for x in (hundred,full,positive,cap))
    assert all(0<=a<=b<=96 for a,b in zip(cap,positive))
    a=[cp_pass(16,x,F(1,2),4) for x in hundred]
    b=[cp_pass(n,x,F(1,2),11) for n,x in zip((32,32,32,80),full)]
    c=[cp_pass(96,x,F(3,50),11,True) for x in cap]
    d=[220*fisher(96,positive[0],x)<1 for x in positive[1:]]
    return all(a+b+c+d) and positive[3]==0 and not any(cap)

def edge_tests():
    assert sum([4,4,16,8,4,11])==47
    assert confirm('F1a',[0]*80,dq=F(-1,20))
    assert not confirm('F1a',[0]*80,dq=F(-17,320))
    assert not confirm('F1b',[0]*40) and confirm('F1b',[4]*40)
    assert confirm('F2.pair2',[0]*80) and not confirm('F2.pair3',[0]*40)
    assert confirm('F2.abs2',[25]*80) and not confirm('F2.abs3',[12]*40)
    assert not confirm('F3.gap',[F(5,4)]*96) and confirm('F3.gap',[F(3,2)]*96)
    assert confirm('F3.pnb',[12]*96,mean_c=12,mean_gap=-1)
    assert not confirm('F3.pnb',[12]*96,mean_c=12,mean_gap=F(-385,384))
    for n in (64,96):
        for m in (10,11):
            for x,y in enumerate(cuts(n,m)):
                assert all((fisher(n,x,k)*20*m<1)==(k<=y) for k in range(n+1))
    def example(p):
        return binary_gates([13]*4,[24,24,24,53],p,[0]*4)
    assert example([8,0,0,0]) and not example([7,0,0,0])
    assert not example([96,0,0,1]) and not example([96,96,0,0])
    assert not cp_pass(64,0,F(2,25),11,True)

def decisions():
    # Cases with two support points for prospective marginal power, not observed distributions.
    trials=[
        ('F1a',4,80,-25,-2,-3,3,F(11,20)),
        ('F1b',4,40,-25,0,0,25,F(3,10)),
        ('F2.abs2',16,80,0,12,0,25,F(9,10)),
        ('F2.pair2',16,80,-25,-2,-3,3,F(11,20)),
        ('F2.abs3',16,40,0,12,0,25,F(9,10)),
        ('F2.pair3',16,40,-25,0,0,25,F(7,20)),
        ('F3.gap',8,96,-25,0,0,25,F(19,200)),
        ('F3.pnb',8,96,-25,0,0,25,F(1,5))]
    for name,m,n,lo,t,bad,good,p in trials:
        # Power of a single confidence test only. Companion point gates excluded.
        def passes(k):
            return vstat([bad]*(n-k)+[good]*k,t,lo)>20*m
        crit=next(k for k in range(n+1) if passes(k))
        assert not crit or not passes(crit-1)
        print(name,n,'threshold',20*m,'min high',crit,'power',format(float(sum(binom(n,p)[crit:])),'.9g'))
    for n,m in ((16,4),(32,11),(80,11)):
        k=next(i for i in range(n+1) if cp_pass(n,i,F(1,2),m))
        print('full',n,'need',k,'power(.9)',format(float(sum(binom(n,F(9,10))[k:])) ,'.10g'))
    assert vstat([0]*80,-2,-25)>320 and vstat([0]*80,0,-25)==1
    assert not cp_pass(32,23,F(1,2),11) and cp_pass(32,24,F(1,2),11)
    assert not cp_pass(80,52,F(1,2),11) and cp_pass(80,53,F(1,2),11)
    assert not cp_pass(16,12,F(1,2),4) and cp_pass(16,13,F(1,2),4)
    assert cp_pass(96,0,F(3,50),11,True) and not cp_pass(96,1,F(3,50),11,True)
    assert fisher(32,1,0)==F(1,2) and fisher(96,0,0)==1
    for n in (64,96):
        print('n',n,'zero upper (10,11)',*[round(1-(1/(20*m))**(1/n),9) for m in (10,11)],
              'min pair vs 0',cuts(n,11).index(0),'zero@.002',float(F(499,500)**n))
        for lab,rates in [('5320',[F(k,32) for k in (23,6,1,0)]),
                          ('5335',[F(k,12) for k in (11,4,0,0)]),
                          ('stress',[F(3,5),F(3,10),F(1,20),F(1,500)]),
                          ('clean10',[F(3,5),F(1,20),F(1,100),F(0)])]:
            vals=[decay(n,rates,z) for z in ('outer','chain','fan')]+[decay(n,rates,'fan',True)]
            print(lab,*(format(float(v),'.10f') for v in vals))
        print('no full in all four, risk=.001 per width',float(F(999,1000)**(4*n)))
    print('min vs y=0,1,5,10,20,30 at n=96',
          [next(x for x,y in enumerate(cuts(96,11)) if y>=k) for k in (0,1,5,10,20,30)])
    print('Exact tests OK. Power and upper bounds displayed rounded. No sample generated.')

if __name__=='__main__':
    flags=set(sys.argv[1:])
    assert flags<={'--cases','--standalone'}
    if '--standalone' not in flags:verify_sources()
    listing=case_index(*matrix('--cases' not in flags))
    assert sha(listing.encode('ascii'))=='f9297d7ba3ce9c46cf5f68faada8a4ce922819cbfeb0f2b902ad86fae76f8fc6'
    if '--cases' in flags:sys.stdout.buffer.write(listing.encode('ascii'))
    else:
        edge_tests()
        decisions()
        print('AGY #38',sha(listing.encode('ascii')),'OK')
