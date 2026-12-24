#!/usr/bin/env python3
"""Read-only reconciliation for the two locked rounds. No project imports or PRNG."""
import os, sys, ast, re, json, math, csv, hashlib, shutil, subprocess, argparse
from fractions import Fraction as F
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

P=Path(__file__).resolve().parents[1]
ROOT=P.parent
BUILD=P/'.build'
BUILD.mkdir(exist_ok=True)
os.chdir(P)
sys.dont_write_bytecode=True
sys.path.insert(0,str(BUILD/'py'))
for name,part in [('HOME','.'),('TMPDIR','.'),('MPLCONFIGDIR','mpl'),('XDG_CACHE_HOME','cache'),('XDG_CONFIG_HOME','config')]:
    os.environ[name]=str(BUILD/part)
args=argparse.ArgumentParser()
args.add_argument('--no-compile',action='store_true')
args.add_argument('--no-plots',action='store_true')
opt=args.parse_args()
audit={'status':'in progress','inputs':{},'rounds':{},'checks':0,
       'scope':'Raw archive manifests, exported endpoints and exact statistics. No execution of historical code, no independent rerun of physical simulations or Lean.'}
def save():
    (P/'number_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2,default=str)+'\n')
def check(flag,*what):
    audit['checks']+=1
    if not flag:
        raise ValueError(what)
def failure(t,e,tb):
    audit.update(status='ERROR',error=str(e))
    save()
    sys.__excepthook__(t,e,tb)
sys.excepthook=failure
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()
def remember(p):
    key=os.path.relpath(p,ROOT)
    if key not in audit['inputs']:audit['inputs'][key]=sha(p)
    return p
def read(p):return remember(p).read_text()
def js(p):return json.loads(read(p))
def csvrows(p):
    with remember(p).open(newline='') as f:yield from csv.DictReader(f)
def manifest(base,f):
    lines=read(f).splitlines()
    for line in lines:
        h,k=line.split(None,1)
        p=remember(base/k.lstrip('*'))
        check(audit['inputs'][os.path.relpath(p,ROOT)]==h,'manifest',p)
    return len(lines)
def digest(b):return hashlib.sha256(b).hexdigest()
def fmt(v):return format(int(v),',')
def dec(v,d=3):return ('%.*f'%(d,float(v)))
def latexnum(v):
    s='%.5g'%float(v)
    if 'e' in s:
        m,k=s.split('e')
        return m+r'\cdot10^{'+str(int(k))+'}'
    return s
B=(6,10,14,18)
dports=('P2d','P3d')
mp=('P2m','P3m')+dports
ports=('P2s','P3s')+mp
long=('LS','LE','LW3','LH3')
core=('S','X','E','IE','W2','H2','W3','H3')
slow=('W5','H5')
neg=('NB','NN','NB0','PNB')
G=10**9
def mix(x,t,l=0):
    hist=Counter(x)
    return sum(w*math.prod((1+a*(z/4-t)/(t-l))**k for z,k in hist.items())
               for a,w in [(F(1,2),F(1,5)),(F(9,10),F(3,10)),(1,F(1,2))])
def binom(n,x,p,up=False):
    return sum(math.comb(n,j)*p**j*(1-p)**(n-j) for j in (range(x+1) if up else range(x,n+1)))
def fisher(n,x,y,odds):
    s=x+y
    terms={i:math.comb(n,i)*math.comb(n,s-i)*odds**i for i in range(max(0,s-n),min(n,s)+1)}
    return F(sum(v for i,v in terms.items() if i>=x),sum(terms.values()))
def matrix(r,t):
    m={}
    def add(j,conds,arms,ns,widths=B):
        for b,n in zip(widths,ns):
            for c in conds:
                for a in arms:m[c,b,a]=(j,n if t==2 else 4)
    n=96 if r==53 else 256
    add(0,['S'],'RC',[32]*3+[80])
    add(1,['X'],'RC',[8]*3+[80])
    for j,c,h in [(2,['E','IE'],40),(3,['W2','H2'],80),(4,['W3','H3'],40),(5,slow,12)]:add(j,c,'RC',[h],[18])
    add(6,['P'],'C',[n,n,96,96])
    add(6,['P'],'R',[16]*3+[96])
    add(6,['PNB'],'C',[16]*3+[96])
    add(7,long,'C',[16],[18])
    add(8,['NB'],'C',[96]*4)
    add(8,['NB'],'R',[64]*4)
    add(8,['NN'],'RC',[64]*4)
    add(8,['NB0'],'C',[16]*4)
    return m
def seed(r,t,j,b,i):return (10*r+4)*10**10+t*10**9+j*10**7+b*10000+10*i
class Round:
    def __init__(self,r):
        self.r=r
        self.base=ROOT/('round%d_run'%r)
        self.stage=self.base/'stage2'
        self.out=audit['rounds'][r]={}
        contract=ROOT/('round%d'%r)/'DESIGN_AND_PREREG_FINAL.md'
        self.contract=read(contract)
        for h in audit['kernels'].values():check(h in self.contract,'kernel',r)
        for f in ('STAGE1_REPORT.md','STAGE2_REPORT.md','GATE1_REPORT.md'):read(self.base/f)
        for f in ('SHA256SUMS.txt','stage2/raw.sha256','stage1/raw.sha256'):
            if (self.base/f).exists():manifest(self.base,self.base/f)
        self.gates()
        self.raw={}
        self.summary={}
        self.out['controls']={}
        for t in (1,2):self.endpoints(t)
        self.tests()
        self.mechanisms()
        self.blind()
        print('R%d verified'%r,flush=True)
    def gates(self):
        p=self.base/'gate1'
        def get(k):return js(p/(k+'.json'))
        check(get('verdict')['pass'],'G0–4')
        g0,g1,g2=[get('G'+str(i))['data'] for i in range(3)]
        g3,g4,local=get('G3'),get('G4_release'),get('G4_pairs')
        check(g1['B']==[8,96,528,3464] and g1['R_d']==296 and g1['ballot']==[10,35,15,21],'decoder')
        check(g3['verdict']=='PASS' and g4['cycles']=={'6':g4['closed']},'g3/4')
        u=get('boundary')
        red=[]
        for i,d in enumerate(u['data']):
            if not i:check(d['active']==0 and len(d['actions'])==6,'absorbing')
            else:
                e=d['edges'][-1]
                check(e[0]==len(d['actions']) and e[2]==d['actions'][-1] and e[3]==1 and e[-1].count('ef00')==d['B']//2+1,'order')
            red.append([d['B'],d.get('holes',d.get('locks')),d.get('delays'),len(d['actions']),d['actions'][-1],d['actions'] if not i else e[-1].count('ef00')])
        check(len(red)==5 and u['deleted']==red[1][3],'boundary')
        report=read(self.base/'GATE1_REPORT.md')
        check(all(str(32*4*h) in report for h in (4,6)) and 'R32' in report,'regression')
        get('R32')
        self.out['gates']=dict(cases=g3['cases'],services=g3['services'],closed=g4['closed'],pairs=local['counts'][0],
            shapes=local['topologies'],subseq=u['subseq'],red=red,A=len(g2['A']),C=len(g2['C']),
            distances=[g2['B'][str(b)]['d_erase'] for b in B],stuck=[g2['B'][str(b)]['d_stuck'] for b in B],
            regression=[32*4*h for h in (4,6)],widths=list(g0))
    def endpoints(self,t):
        r=self.r
        p=self.base/('stage%d'%t)
        design=matrix(r,t)
        jobs={(c,b,a,seed(r,t,j,b,i)) for (c,b,a),(j,n) in design.items() for i in range(n)}
        rows={}
        controls=defaultdict(list)
        data=defaultdict(list)
        for h in csvrows(p/'ports.csv'):
            c,b,a,s,inp,o=h['condition'],int(h['B']),h['arm'],int(h['seed']),h['input'],h['port']
            k=int(h['K'])
            key=c,b,a,s,inp,o
            cap=100 if c in long else 25
            check(key not in rows and key[:4] in jobs and inp in ('00','01','10','11') and o in ports,'endpoint',key)
            check(0<=k<=cap and (k==cap)==(h['why']=='KCAP') and h['why']!='H_safe','cap',key)
            check(int(h['e'])==int(h['a'])+int(h['f'])-3*int(h['bursts']),'events',key)
            rows[key]=h
            if c in neg and o in mp:controls[c,b,a].append(k)
            if t==2:
                for z in ('all',inp):data[c,b,a,z,o].append(h)
                self.raw[c,b,a,s%10000//10,inp,o]=k
        count=js(p/'structure.json')['counts']
        check(len(jobs)==count['jobs'] and len(rows)==count['ports']==24*len(jobs),'matrix',r,t,len(jobs),count)
        self.out['stage%d'%t]=count
        ctl={}
        for (c,b,a),ks in controls.items():
            hard=(c=='NN' or c=='NB' and (a=='R' or b==18))
            check(max(ks)<(1 if hard else 25),'negative',c,b,a)
            ctl[a+c+str(b)]=[len(ks),sum(k>0 for k in ks),max(ks)]
        self.out['controls'][t]=ctl
        for z in csvrows(self.stage/'negative_summary.csv'):
            if int(z['stage'])!=t:continue
            check(ctl[z['arm']+z['condition']+z['B']]==[int(z[k]) for k in ('endpoints','oldViolations','maximum')] and int(z['newViolations'])==0,'neg',z)
        if t==1:
            def values(c,o,b=18,a='C'):
                return [int(h['K']) for (task,w,arm,key,idx,port),h in rows.items() if (task,w,arm,port)==(c,b,a,o)]
            for o in dports:
                for c in core:
                    v=mean(values(c,o))
                    check(v>=12 and (c not in ('S','X') or v-mean(values(c,o,18,'R'))>=-6),'screen',r,c,o)
                v=mean(values('P',o))
                check(v>=6 and v>max(mean(values('P',o,6)),mean(values('PNB',o))),'pressure screen')
            for c in long:
                byseed=defaultdict(list)
                for (task,w,arm,key,idx,o),h in rows.items():
                    if task==c and o in dports:byseed[key].append(int(h['K']))
                check(max(min(z) for z in byseed.values())==100,'long screen',c)
            self.out['screen']='PASS'
            return
        self.rows=rows
        work=list(csvrows(p/'work.csv'))
        check(len(work)==len(jobs) and sum(int(x['E6']) for x in work)==count['E6'],'E6')
        for w in work:
            group=w['condition'],int(w['B']),w['arm'],int(w['seed'])
            lengths=[max(int(rows[group+(i,o)]['e']) for o in ports) for i in ('00','01','10','11')]
            check(max(lengths)==int(w['E6'])==int(w['A'])+int(w['F'])-3*int(w['bursts']),'work',w)
        for x in csvrows(p/'six_ports.csv'):
            group=x['condition'],int(x['B']),x['arm'],x['input'],x['port']
            hs=data.pop(group)
            ks=[int(h['K']) for h in hs]
            counts=Counter(h['why'] for h in hs)
            for col,v in [('mean',mean(ks)),('atLeastOne',mean(int(k>0) for k in ks)),('Q',counts['KCAP']/len(ks)),
                          ('meanStopAdivD',mean(int(h['a']) for h in hs)/(14*group[1]**2))]:
                check(math.isclose(float(x[col]),v,abs_tol=1e-9),'six',group,col,v,x[col])
            check(all(counts[k]==int(x[k]) for k in ('order','tie','data','KCAP','timeout','H_safe')) and counts['KCAP']==int(x['censored']),'stop',group)
            if x['input']=='all':self.summary[group[:3]+(group[4],)]=[F(sum(ks),len(ks)),counts['KCAP'],len(ks)]
        check(not data,'missing cells')
        self.out['six_ports']={'/'.join(map(str,k)):v for k,v in self.summary.items()}
        bill=js(p/'settled.json')
        check(math.isclose(bill['total'],sum(bill[k] for k in ('previous','preflight','wall','reserve'))) and bill['total']<7200,'clock')
        self.out['settled_seconds']=bill['total']
        self.out['exceptions']=[]
        for key,h in rows.items():
            c,b,a,s,inp,o=key
            if a=='C' and b==18 and o in dports and c in core+slow+long and h['why']!='KCAP':
                self.out['exceptions'].append([c,s%10000//10,inp,o,int(h['K']),h['why']])
    def seq(self,c,o,b=18,a='C'):
        return [sum(self.raw[c,b,a,i,z,o] for z in ('00','01','10','11')) for i in range(matrix(self.r,2)[c,b,a][1])]
    def stats(self,c,o,b=18,a='C'):return self.summary[c,b,a,o]
    def env(self,c,b=18):
        return [list(v) for v in zip(*(self.seq(c,o,b) for o in dports))]
    def full(self,c,b=18):return sum(min(pair)==(400 if c in long else 100) for pair in self.env(c,b))
    def z(self,b):
        return [max(self.raw['NB',b,'C',i,k,o] for k in ('00','01','10','11') for o in mp) for i in range(96)]
    def tests(self):
        p=self.stage
        rows=list(csvrows(p/'test_values.csv'))
        v=js(p/'verdict.json')
        items=self.out['items']=[]
        pairs={}
        for row,y0 in zip(rows,v['items']):
            g,u,o=[row[k] for k in ('family','unit','port')]
            n=int(row['n'])
            m={'F1a':4,'F1b':4,'F2':16,'F3':8,'F4':4,'F5':11}[g.split('.')[0]]
            lim=20*m
            bnd=int(row['lowerOrUpper_1e9'])
            point=True
            if g[:2] in ('F1','F2','F3'):
                l=0 if 'abs' in g else -25
                t=12 if l==0 else (-2 if g in ('F1a','F2.pair2') else 0)
                if g.startswith('F3'):
                    a,b=(map(int,u[1:].split('-')) if 'gap' in g else (18,18))
                    w='P' if 'gap' in g else 'PNB'
                    x1,x2=self.seq('P',o,a),self.seq(w,o,b)
                    for i,(q,z) in enumerate(zip(x1,x2)):
                        pairs[u,o,i]=(seed(self.r,2,6,a,i),seed(self.r,2,6,b,i),F(q,4),F(z,4),F(q-z,4))
                    if w=='PNB':
                        point=self.stats('P',o)[0]>=12 and self.stats('P',o)[0]-self.stats('P',o,18,'R')[0]>=-1
                else:
                    x1=self.seq(u,o)
                    x2=[0]*n if not l else self.seq(u,o,18,'R')
                x=[F(h-k) for h,k in zip(x1,x2)]
                mu=sum(x)/(4*n)
                check(len(x)==n and mu==F(y0['mean']),'means',g,u,o)
                if g=='F1a':
                    point=mu>=-1 and self.stats(u,o)[1]-self.stats(u,o,18,'R')[1]>=F(-n*4,20)
                if g=='F1b':point=mu>=2
                if g=='F2.pair2':point=mu>=-1
                val=mix(x,F(t),l)
                accept=val>lim
                ok=lambda z:mix(x,F(z,G),l)>lim
                check(ok(bnd) and not ok(bnd+1),'V inversion',g,o,u,bnd)
            else:
                up=g=='F5.cap'
                y=None
                if g=='F4':x=self.full(u)
                elif g=='F5.S':x=self.full('S',int(u[1:]))
                elif up:x=self.z(int(u[2:])).count(25)
                else:
                    x=sum(k>0 for k in self.z(6))
                    y=sum(k>0 for k in self.z(int(u.split('>')[1])))
                check(x==int(row['x']) and (str(y) if y is not None else '')==row['y'],'binary',g,u)
                if y is None:
                    val=binom(n,x,F(3,50) if up else F(1,2),up)
                    ok=lambda z:binom(n,x,F(z,G),up)*lim<1
                else:
                    val=fisher(n,x,y,F(1))
                    ok=lambda z:fisher(n,x,y,F(z,G))*lim<1
                check(ok(bnd) and not ok(bnd+(-1 if up else 1)),'tail inversion',g,u)
                accept=val*lim<1
                mu=str(x)+('/'+str(n) if y is None else ' vs '+str(y))
            check(val==F(row['exactStatistic']) and str(accept)==row['statisticalGate'] and str(accept and point)==row['decision']
                  and y0['bound']==bnd and y0['passed']==(accept and point),'gate',g,u,o)
            items.append(dict(family=g,unit=u,port=o,n=n,estimate=mu,stat=val,bound=F(bnd,G),passed=accept and point))
        check(len(items)==len(rows)==len(v['items'])==47 and v['hard'] and all(i['passed'] for i in items)==v['passed'],'verdict')
        check(all(self.stats(c,o)[0]>=self.stats(c,o,18,'R')[0] for c in slow for o in dports),'guard')
        self.out['wins']=sum(h['passed'] for h in items)
        self.out['Z']=[dict(Counter(self.z(b))) for b in B]
        if self.r==54:
            for h in csvrows(p/'F3_pairs.csv'):
                z=pairs.pop((h['unit'],h['port'],int(h['r'])))
                check(tuple(F(h[k]) for k in ('seedA','seedB','meanA','meanB','diff'))==z,'pair',h,z)
            check(not pairs,'pair completeness')
            for h in csvrows(p/'pressure_prefix.csv'):
                b,n=int(h['B']),int(h['n'])
                xs=[self.raw['P',b,'C',i,z,h['port']] for i in range(n) for z in ('00','01','10','11') if h['input'] in (z,'all')]
                check(F(sum(xs),len(xs))==F(h['mean']),'prefix',h)
            self.laps()
            z=js(p/'bijection.json')
            check(z['unique']==z['count']==90 and z['differences']==0 and not z['cache'],'identity')
            self.out['labels']=[z['count'],z['unique']]
            read(p/'post/OUTPUT_NOTE.md')
        else:
            z=js(p/'identity_audit.json')
            check(not z['numerical_changes'] and all(t['constant'] in (0,1) for t in z['labels']),'labels')
            self.out['labels']=[z['rows'],len(z['labels'])]
            read(self.base/'EXECUTION_AMENDMENT.md')
    def laps(self):
        times=defaultdict(list)
        last=defaultdict(int)
        for h in csvrows(self.stage/'laps.csv'):
            c,o,i,k=h['condition'],h['port'],h['input'],int(h['circle'])
            s=int(h['seed'])
            key=c,s,i,o
            check((k<=self.raw[c,18,'C',s%10000//10,i,o])==bool(int(h['reached'])),'reached',key,k)
            if int(h['reached']):
                v=int(h['A'])
                check(F(v-last[key],4536)==F(h['incremental_AdivD']),'lap delta',h)
                last[key]=v
                times[c,o,(k-1)//25].append(F(h['incremental_AdivD']))
        for h in csvrows(self.stage/'quarters.csv'):
            c,o,k=h['condition'],h['port'],int(h['lap'])
            check(sum(z>=k for (a,b,d,r,i,p),z in self.raw.items() if a==c and p==o)==int(h['completed']),'quarter')
        self.out['quarter_cost']={c:[mean(times[c,dports[0],j]+times[c,dports[1],j]) for j in range(4)] for c in long}
        check(all(len(times[c,o,j])==1600 for c in long for o in dports for j in range(4)),'quarters')
    def mechanisms(self):
        keys='INIT FIN EDGE_NEW EMPTY_NEW NEG_IN FLIP_IN X_IN MCLEAR FLIP_OUT X_OUT'.split()
        win=[i+'_'+j for i in ('43_ball','52_ball','43_hard','52_hard') for j in ('large','small','hold','seen','M')]
        totals=defaultdict(Counter)
        byboard=defaultdict(Counter)
        for h in csvrows(self.stage/'mechanisms.csv'):
            k=h['key']
            if k in keys+win and h['arm']=='C':
                group=h['condition'],int(h['B']),h['cut']
                totals[group][k]+=int(h['numerator'])
                if k in keys:byboard[group+(h['seed'],h['input'])][k]+=int(h['numerator'])
        for z,u in byboard.items():
            check(u['FIN']-u['INIT']==sum(u[h] for h in keys[2:7])-sum(u[h] for h in keys[7:]),'M',z,u)
        both=defaultdict(Counter)
        for c,b,cut,d in js(self.stage/'mechanism_totals.json'):
            u=totals.pop((c,b,cut))
            check(all(d[k]==u[k] for k in keys+win),'mechanism',c,b,cut)
            both[cut].update(u)
        check(not totals and byboard,'M coverage')
        self.out['ledger']=dict(both)
    def blind(self):
        idx=self.r-15
        host=self.base/('agy%d_host'%idx)
        root=ROOT.parents[1]/'agy_blind_sandbox'
        prefix='r%d_agy%d_'%(self.r,idx)
        package,ret=[root/(prefix+k) for k in ('blind','return')]
        for d,f in [(package,'BLIND_MANIFEST.sha256'),(ret,'RETURN_MANIFEST.sha256'),(self.base,host/'host.sha256')]:
            manifest(d,d/f)
        cases=js(package/'cases.json')
        result={d['id']:d for d in js(ret/'return.json')}
        ix=read(host/'index.csv').splitlines()
        check(len(ix)==len(cases)==len(result)==68 and sha(host/'index.csv') in self.contract,'index',idx)
        events=edges=ep=0
        for case,line in zip(cases,ix):
            check(line==','.join(str(case[k]) for k in 'id k task B arm j r input seed KCAP'.split()),'case',line)
            d=js(host/(case['id']+'.json'))
            external=result[d['id']]
            events+=d['events']
            for h in external['ports']:
                edges+=len(h['edges'])
                ep+=1
                check(digest(bytes.fromhex(h['raw']))==h['sha256'] and digest(''.join(json.dumps(z,separators=(',',':'))+'\n' for z in h['edges']).encode())==h.pop('edge_sha256'),'external digest',case['id'])
                row=self.rows[case['task'],case['B'],case['arm'],case['seed'],case['input'],h['port']]
                check(int(row['K'])==h['K'] and row['board_sha']==h['sha256'],'local linkage',case['id'])
            for q in (d,external):q['ports'].sort(key=lambda h:h['port'])
            check(d==external and len(d['ports'])==6,'blind',case['id'])
        self.out['blind']=dict(id=idx,cases=len(ix),ports=ep,edges=edges,events=events,discrepancies=0)
def execute():
    src=ast.parse(read(ROOT/'round50/r50_v3.py'))
    prefix=next(ast.literal_eval(n.value) for n in src.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='V2_C').split('typedef struct {int a,f')[0].encode()
    check(len(prefix)==3797,'R length')
    audit['kernels']={'R':digest(prefix),'C':sha(remember(ROOT/'round53_2b_smoke/src/atom.c'))}
    return [Round(v) for v in (53,54)]
a,b=execute()
check(a.out['gates']==b.out['gates'],'same coverage')
g=b.out['gates']
def total(q,cases):
    stats=[q.stats(c,o) for c in cases for o in dports]
    return '%d/%d'%(sum(t[1] for t in stats),sum(t[2] for t in stats))
def nb(q):return [sum(k>0 for k in q.z(i)) for i in B]
def old(q,t,ext=False):
    return sum(v[1] for k,v in q.out['controls'][t].items() if ext or re.match(r'[RC]N[BN][1-9]',k))
def gap(q,o):return next(i for i in q.out['items'] if i['unit']=='P10-6' and i['port']==o)
def power(n):
    ps=[gap(a,o)['estimate']/25 for o in dports]
    check(mix([F(100)]*7,F(0),-25)<=160<mix([F(100)]*8,F(0),-25),'threshold')
    z=[binom(n,8,k) for k in ps]
    return z+[max(F(0),sum(z)-1)]
def prefix(o):return F(sum(b.seq('P',o,10)[:96]),384)
def score(q):return '%d/%d'%(q.out['wins'],len(q.out['items']))
def chain(q):return '/'.join(map(str,nb(q)))
def audit_context():
    code=ROOT/'round53_2b_smoke/src'
    hdr=read(code/'atom.h')
    words=[int(k,0) for k in re.search(r'L\[8\]=\{([^}]+)',hdr)[1].split(',')]
    distance=lambda x,y:bin(x^y).count('1')
    dmin=min(distance(x,y) for x in words for y in words if x!=y)
    counts=Counter()
    for x in range(4096):
        ds=[distance(x,y) for y in words]
        check(sum(k<=2 for k in ds)<=1,'balls',x)
        counts[min(min(ds),3)]+=1
    check(dmin==6 and [counts[i] for i in range(4)]==[8,96,528,3464] and all(min(distance(x,y) for y in words)>2 for x in (0xaaa,0xaba)),'geometry')
    audit['codebook']=['%03X'%w for w in words]
    skill=read(ROOT/'skills/preregistered-blind-research/SKILL.md')
    audit['project_count']=int(re.search(r'(\d+) consecutive zero-diff',skill)[1])
    lean=read(ROOT/'formal/lean4/GodAtomB3.lean')
    for t in ('uniqueBall','sizes','reflection','idempotent','noNewE','locality'):check('theorem '+t in lean,'lean source',t)
    read(ROOT/'formal/lean4/README.md')
    check('Build completed successfully' in read(ROOT/'formal/lean4/build.log'),'formal log')
    check('CC BY 4.0' in read(ROOT.parent/'LICENSE.md'),'text license')
    for q in (a,b):
        check(q.out['gates']['stuck']==[2]*4 and all(k in read(q.base/'GATE1_REPORT.md') for k in ('10/35','15/21','35/35','21/21')),'hard splits')
        check(all(sum(z[1] for k,z in q.out['controls'][2].items() if k.startswith(name))==0 for name in ('CPNB','RNB','RNN','CNN')),'silent controls')
        check(q.out['blind']['ports']==408 and q.out['blind']['cases']==68 and q.out['stage1']['jobs']==272,'coverage')
        check(all(q.out['ledger']['full'][k+'_M']==0 for k in ('43_ball','43_hard','52_ball','52_hard')),'M branches')
    check(a.out['exceptions'][0]==['LS',11,'10','P2d',75,'order'] and all(x[0]=='W5' for x in a.out['exceptions'][1:]),'LS')
    check(a.stats('LS','P2m')[0]==100,'exact LS')
    audit['design_power']={n:power(n) for n in (96,224,256)}
    for k in power(256):check(dec(k,6)[1:] in b.contract,'power')
    check(a.out['wins']==46 and b.out['wins']==47 and not gap(a,'P3d')['passed'],'interpretation')
    check(len(a.out['exceptions'])==4 and len(b.out['exceptions'])==4,'exception count')
    for q in (a,b):
        check(nb(q)==js(q.stage/'verdict.json')['positive'],'NB')
        check(all(old(q,t)>0 for t in (1,2)),'old R52')
    check(all(x[0]=='H2' and x[1:2]==[47] and x[3:]==['P3d',5,'order'] for x in b.out['exceptions']),'H2 cluster')
    check(total(b,long)=='512/512','F4')
    for q in (a,b):
        for cut,w in q.out['ledger'].items():
            for k in ('43_hard','52_hard','43_ball','52_ball'):
                check(sum(w[k+'_'+s] for s in ('large','small','hold','M'))==w[k+'_seen'],'bins')
audit_context()
save()
figs=['core','pressure','controls','long']
def plots():
    if opt.no_plots:return 'Skipped by request'
    try:
        import matplotlib as mpl
        mpl.use('Agg')
        import matplotlib.pyplot as plt
        import numpy as np
    except ImportError as ex:return 'Unavailable: '+str(ex)
    out=P/'figures'
    out.mkdir(exist_ok=True)
    mpl.rcParams.update({'font.size':9,'axes.spines.right':False,'axes.spines.top':False,'axes.edgecolor':'#89949D','axes.labelcolor':'#172836',
       'text.color':'#172836','axes.titlecolor':'#172836','axes.titleweight':'bold','axes.titlesize':10,'axes.axisbelow':True,
       'legend.frameon':False,'pdf.fonttype':42,'xtick.major.size':0,'ytick.major.size':0,'lines.linewidth':1.65,'lines.markersize':5})
    cyan,red,navy,gold='#007E81','#B4421D','#284568','#97560D'
    def new():return plt.subplots(1,2,figsize=(7.15,2.78),layout='constrained')
    def savefig(f,j):
        f.savefig(out/(figs[j]+'.pdf'),metadata={'CreationDate':None,'Creator':'A World That Remembers'})
        f.savefig(out/(figs[j]+'.png'),dpi=320)
        plt.close(f)
    def axis(ax,title,y,ymax=26):
        ax.set_title(title,loc='left',pad=8)
        ax.set_ylabel(y)
        ax.grid(axis='y',color='#DEE5E9',linewidth=.65)
        ax.set_ylim(0,ymax)
    f,axs=new()
    for ax,o in zip(axs,dports):
        cats=core+slow
        pos=np.arange(len(cats))
        for arm,d,name,color in [('R',-.19,'1.0',navy),('C',.19,'2.0-B3',cyan)]:
            ax.bar(pos+d,[float(b.stats(c,o,18,arm)[0]) for c in cats],width=.36,color=color,label=name)
        ax.axvline(7.5,color='#818F99',lw=.8,ls='--')
        axis(ax,'(%s)  %s'%('ab'[int(o[1])-2],o),'Mean capped laps',31)
        ax.set_yticks(range(0,26,5))
        ax.set_xticks(pos,cats,rotation=40)
        ax.legend(loc='upper left',ncol=2,fontsize=8,borderaxespad=.1)
    savefig(f,0)
    f,axs=new()
    for ax,o in zip(axs,dports):
        axis(ax,'(%s)  %s'%('ab'[int(o[1])-2],o),'Mean capped laps',26)
        ax.plot(B,[float(a.stats('P',o,i)[0]) for i in B],'o--',mfc='white',color=red,label='R53')
        y=[float(b.stats('P',o,i)[0]) for i in B]
        ax.plot(B[:2],y[:2],'s-',color=cyan,label='R54 full')
        ax.plot(B[1:],[float(prefix(o))]+y[2:],'-',color=cyan)
        ax.plot(B[2:],y[2:],'s',color=cyan)
        ax.scatter([10],[float(prefix(o))],marker='D',s=19,facecolor='white',edgecolor=navy,zorder=5,label='R54 prefix')
        ax.set_xticks(B)
        ax.set_xlabel('Width B')
        ax.legend(loc='upper left',fontsize=8)
    savefig(f,1)
    f,axs=new()
    for ax,q in zip(axs,(a,b)):
        axis(ax,'(%s)  Round %d'%('ab'[q.r-53],q.r),'Environment fraction',1.06)
        for vals,col,label,mark in [([v/96 for v in nb(q)],red,'NB: any positive','o-'),
             ([q.full('S',i)/matrix(q.r,2)['S',i,'C'][1] for i in B],cyan,'S: all eight full','s--')]:
            ax.plot(B,vals,mark,color=col,label=label)
        ax.set_ylim(-.055,1.06)
        ax.set_xticks(B)
        ax.set_xlabel('Width B')
        ax.legend(loc='center right',fontsize=8)
    savefig(f,2)
    f,(ax,ay)=new()
    axis(ax,'(a)  Long runs, decoded','Laps per 1,000 service sweeps')
    ax.set_ylim(6.22,6.72)
    for c,col,mark in zip(long,[navy,cyan,red,gold],['o-','s--','D-.','^:']):
        ax.plot(range(4),[1000/float(x) for x in b.out['quarter_cost'][c]],mark,label=c,color=col)
    ax.set_xticks(range(4),['1–25','26–50','51–75','76–100'],fontsize=8)
    ax.legend(ncol=2,loc='lower left',fontsize=8,borderaxespad=.1)
    ax.set_xlabel('Lap interval')
    axis(ay,'(b)  Receiver dependence','Mean capped laps',30)
    cats=('W3','H3','W5','H5','P')
    for j,col,label,oset in [(-.18,red,'Exact m',mp[:2]),(.18,cyan,'Decoded d',dports)]:
        ay.bar(np.arange(5)+j,[float(mean(b.stats(c,o)[0] for o in oset)) for c in cats],width=.34,color=col,label=label)
    ay.set_xticks(np.arange(5),cats)
    ay.set_xlabel('Short runs at width 18')
    ay.set_yticks(range(0,26,5))
    ay.legend(ncol=2,loc='upper left',fontsize=8,borderaxespad=.05)
    savefig(f,3)
    return 'matplotlib '+mpl.__version__+', 4 PDF + 4 PNG (320 dpi)'
audit['figures']=plots()
def tex():
    out=['% Generated from sealed run data. Edit scripts/verify_and_plot.py, not this file.']
    def put(k,s):out.append('\\newcommand{\\'+k+'}{'+str(s)+'}')
    def table(k,align,head,rows):
        line=lambda row:' & '.join(map(str,row))+r' \\'
        check(all(len(row)==len(head) for row in rows),'table',k)
        put(k,'\n'.join([r'\begin{tabular}{@{}'+align+r'@{}}',r'\toprule',line(head),r'\midrule']+[line(row) for row in rows]+[r'\bottomrule',r'\end{tabular}']))
    for key,val in {'SlowOld':total(a,slow),'SlowNew':total(b,slow),'ScoreOld':score(a),'ScoreNew':score(b),'CoreOld':total(a,core),'CoreNew':total(b,core),'LongOld':total(a,long),'LongNew':total(b,long),
        'NBnew':chain(b),'NBoth':audit['project_count'],'Services':fmt(g['services']),'SkewCases':fmt(g['cases']),'Loops':fmt(g['closed']),
        'PairCount':fmt(g['pairs']),'Shapes':g['shapes'],'Shorter':g['subseq'],'GateA':g['A'],'GateC':g['C'],'Erase':'/'.join(map(str,g['distances'])),
        'Locked':', '.join(map(str,g['red'][0][-1])),'RegOld':g['regression'][0],'RegNew':g['regression'][1],
        'GapOld':dec(gap(a,'P3d')['estimate'],4),'ValueOld':dec(gap(a,'P3d')['stat'],2),'BoundOld':dec(gap(a,'P3d')['bound'],4),
        'GapNew':dec(gap(b,'P3d')['estimate'],4),'ValueNew':fmt(round(gap(b,'P3d')['stat'])),'BoundNew':dec(gap(b,'P3d')['bound'],4),
        'Henv':b.out['exceptions'][0][1],'Hlap':b.out['exceptions'][0][4],'Llap':a.out['exceptions'][0][4],
        'NLabs':a.out['labels'][0],'Aliases':a.out['labels'][1],'UniqueOld':a.out['labels'][0]-a.out['labels'][1],'UniqueNew':b.out['labels'][1],
        'BlindN':b.out['blind']['cases'],'BlindPorts':b.out['blind']['ports'],'PoolN':b.out['stage1']['jobs'],
        'CapBound':dec(next(z['bound'] for z in b.out['items'] if z['family']=='F5.cap'),9),
        'PowerOld':dec(power(96)[1],3),'PowerNew':dec(power(256)[1],3),'PowerPair':dec(power(256)[2],3),
        'BothPorts':', '.join(dec(gap(b,o)['bound'],4) for o in dports)}.items():put(key,val)
    table('Boundary','rllrrl',['$B$','Fixed damage','Delay','Steps','Last slot','Outcome'],
        [[i,'slots 0, 1' if not t else '$y='+','.join(map(str,h))+'$',','.join(map(str,t)) if t else '--',fmt(n),fmt(k),'absorbed' if not t else 'P2, '+str(v)+'/'+str(i)] for i,h,t,n,k,v in g['red']])
    table('Runs','lrrrrrrr',['Round','Jobs','Boards','Ports','Events','Min.','Audit','Audit events'],
        [[q.r]+[fmt(q.out['stage2'][k]) for k in ('jobs','boards','ports','E6')]+[dec(q.out['settled_seconds']/60,2),r'\#'+str(q.r-15),fmt(q.out['blind']['events'])] for q in (a,b)])
    table('Topline','lrrrrrrrr',['Round','F1a','F1b','F2','F3','F4','F5','All','Core full'],
        [[q.r]+['%d/%d'%(sum(h['passed'] for h in v),len(v)) for v in [[h for h in q.out['items'] if h['family'].startswith(k)] for k in ('F1a','F1b','F2','F3','F4','F5')]]+[score(q),total(q,core)] for q in (a,b)])
    def pair(q,c,arm='C',m=False,i=18):return ' / '.join(dec(q.stats(c,o,i,arm)[0],3) for o in (mp[:2] if m else dports))
    table('Core','lrrrrr',['Task','$n$','R53 R.d','R53 C.d','R54 R.d','R54 C.d'],
        [[c,matrix(54,2)[c,18,'C'][1]]+[pair(q,c,h) for q in (a,b) for h in 'RC'] for c in core+slow])
    table('Separation','lrrrr',['Task','R53 C.m','R53 C.d','R54 C.m','R54 C.d'],
        [[c]+[pair(q,c,'C',m) for q in (a,b) for m in (True,False)] for c in ('W3','H3','W5','H5','P')+long])
    pressure=[]
    for i in B:
        pressure.append([i,96]+[dec(a.stats('P',o,i)[0],6) for o in dports]+[matrix(54,2)['P',i,'C'][1]]+[dec(b.stats('P',o,i)[0],6) for o in dports])
        if i==10:pressure.append(['10 prefix','--','--','--',96]+[dec(prefix(o),6) for o in dports])
    table('Pressure','lrrrrrr',['Width','$n_{53}$','R53 P2d','R53 P3d','$n_{54}$','R54 P2d','R54 P3d'],pressure)
    table('Control','lrrrrrr',['Round','$B$','NB env.','NB ports','Max $K$','NB0 ports','S full env.'],
        [[q.r,i,'%d/96'%nb(q)[j]]+['%d/%d'%(z[1],z[0]) if isinstance(z,list) else z for z in
           [q.out['controls'][2]['CNB'+str(i)],max(q.z(i)),q.out['controls'][2]['CNB0'+str(i)]]]+['%d/%d'%(q.full('S',i),len(q.env('S',i)))] for q in (a,b) for j,i in enumerate(B)])
    table('Legacy','llrrrr',['Round','Stage','NB/NN hits','Expanded hits','Old veto','Current violations'],
        [[q.r,t,old(q,t),old(q,t,True),'Fail' if old(q,t) else 'Pass',0] for q in (a,b) for t in (1,2)])
    table('Windows','llrrrr',['Round','Split','Windows','Larger','Smaller','Hold'],
        [[q.r,k.replace('_',' ')]+[fmt(q.out['ledger']['full'][k+'_'+x]) for x in ('seen','large','small','hold')] for q in (a,b) for k in ('43_ball','43_hard','52_ball','52_hard')])
    def flux(q):
        d=q.out['ledger']['full']
        return [q.r]+[fmt(sum(d[h] for h in keys.split())) for keys in ('INIT','EDGE_NEW EMPTY_NEW','NEG_IN','FLIP_IN X_IN','MCLEAR','FLIP_OUT X_OUT','FIN')]
    table('Flux','lrrrrrrr',['Round','Start','Rule $+$','Ctrl $+$','Noise $+$','Clear','Noise $-$','End'],[flux(q) for q in (a,b)])
    table('Costs','lrrrr',['Task','1--25','26--50','51--75','76--100'],[[c]+[dec(1000/y,4) for y in v] for c,v in b.out['quarter_cost'].items()])
    for q,name in [(a,'OldTests'),(b,'NewTests')]:
        tab=[]
        for z in q.out['items']:
            v=z['estimate']
            tab.append([z['family'],z['unit'].replace('>',r'$>$'),z['port'],z['n'],dec(v,5) if isinstance(v,F) else v,
                        '$'+latexnum(z['stat'])+'$',dec(z['bound'],6),'pass' if z['passed'] else r'\textbf{FAIL}'])
        table(name,'lllrrrrl',['Family','Task','Unit','$n$','Mean or count','$V$ or tail','Limit','Decision'],tab)
    if audit['figures'].startswith('matplotlib'):
        put('PlotsReady','yes')
    text='\n'.join(out)+'\n'
    (P/'generated_tables.tex').write_text(text)
    check((P/'generated_tables.tex').read_text()==text,'generated output')
tex()
def check_text():
    # Freeze the reviewed narrative, including all design constants. Measured
    # numbers are interpolated by generated_tables.tex for every build.
    p=P/'main.tex'
    src=p.read_text()
    check(sha(p)=='d4dc0ed893d02f769417ad1c2090713818c66d8884ff829e7169f2ce1952c6d0',
          'Manuscript changed. Reconcile narrative and design constants before renewing its digest.')
    check(sha(P/'refs.bib')=='f6c3b65bdc8bd992dfcc1de9454e95dd2fa79d0ea1e23c01aba7003ff677e2fa','review bibliography')
    check(all(w in src for w in audit['codebook']),'codebook text')
    tables=(P/'generated_tables.tex').read_text()
    for k in ('Topline','Core','Boundary','Runs','Pressure','Control','Legacy','Windows','Separation','Flux','Costs','OldTests','NewTests'):
        check(len(re.findall(r'\\'+k+r'(?![A-Za-z])',src))==1 and '\\newcommand{\\'+k+'}' in tables,'table inclusion',k)
    check(tables.count(' & pass ')==sum(q.out['wins'] for q in (a,b)) and tables.count('textbf{FAIL}')==1,'typeset decisions')
    for q in (a,b):
        check(all(q.stats('P',o,18,'R')[0]==q.stats('PNB',o)[0]==0 for o in dports),'width-18 pressure comparators')
        check(q.out['stage1']['jobs']==272 and len(matrix(q.r,2))==68,'matrix size')
        check(all(q.out['ledger'][cut]['INIT']==0 for cut in ('common','full')),'M initial')
    check(audit['project_count']==39 and len(a.out['items'])==len(b.out['items'])==47,'scope')
    audit['rendering']='Main text and references pinned. Measured entries generated from reconciled records. Exact ratios in rounds/items, reported bounds checked within adjacent 1e-9 grids.'
check_text()

def build():
    if opt.no_compile:return 'Skipped by request'
    if shutil.which('tectonic'):
        engine='Tectonic'
        commands=[['tectonic','-k','--keep-logs','-o',str(BUILD),'main.tex']]
    elif shutil.which('pdflatex') and shutil.which('bibtex'):
        engine='pdfLaTeX + BibTeX'
        run=['pdflatex','-interaction=nonstopmode','-halt-on-error','-output-directory='+str(BUILD),'main.tex']
        commands=[run,['bibtex','main'],run,run]
        os.environ['BIBINPUTS']=str(P)+os.pathsep
    else:return 'Unavailable: need Tectonic or pdflatex + bibtex'
    log=BUILD/'compile.txt'
    with log.open('w') as dest:
        for cmd in commands:
            result=subprocess.run(cmd,cwd=BUILD if cmd[0]=='bibtex' else P,stdout=dest,stderr=subprocess.STDOUT)
            if result.returncode:
                return 'ERROR: '+engine+' failed. See .build/compile.txt'
    t=(BUILD/'main.log').read_text(errors='replace')
    warnings=[s for s in t.splitlines() if re.search('Overfull|undefined references|Citation .* undefined|Missing character',s)]
    audit['tex_warnings']=warnings
    if warnings:return 'ERROR: check TeX diagnostics'
    check((BUILD/'main.bbl').read_text().count(r'\bibitem')==7,'references')
    shutil.copyfile(BUILD/'main.pdf',P/'main.pdf')
    return engine+' OK'
audit['build']=build()
audit['pdflatex']=bool(shutil.which('pdflatex'))
audit['python']=sys.version.split()[0]
audit['numerical_discrepancies']=0
audit['status']='PASS' if not audit['build'].startswith('ERROR') else 'NUMBERS PASS / BUILD ERROR'
def table(cols,rows):
    row=lambda v:'| '+' | '.join(map(str,v))+' |'
    return '\n'.join([row(cols),row(['---']*len(cols))]+[row(v) for v in rows])
def pairs(q,c,aa='C',oset=dports,i=18):
    return ' / '.join(dec(q.stats(c,o,i,aa)[0],4) for o in oset)
def zh():
    def picture(j):
        if not audit['figures'].startswith('matplotlib'):return '本次未重绘，见数字表。'
        return '![图%d](figures/%s.png)'%(j+1,figs[j])
    result=table(['轮次','正式作业','正式板','端点','正式事件','本地结算分钟','通过项'],
        [[q.r]+[fmt(q.out['stage2'][k]) for k in ('jobs','boards','ports','E6')]+[dec(q.out['settled_seconds']/60,2),score(q)] for q in (a,b)])
    boundaries=table(['宽度','故障','延迟 y','活服务步','末槽','结果'],[
        [i,'锁槽 0、1' if not t else '西列整格孔 '+','.join(map(str,h)),','.join(map(str,t)) if t else '无',n,k,'吸收' if not t else 'P2 侧 1 抢发，%d/%d'%(v,i)]
        for i,h,t,n,k,v in g['red']])
    primary=table(['题目','环境数','R53 R.d','R53 C.d','R54 R.d','R54 C.d'],
        [[c,matrix(54,2)[c,18,'C'][1]]+[pairs(q,c,v) for q in (a,b) for v in 'RC'] for c in core+slow])
    pressure=table(['宽度','R53 n','R53 P2d / P3d','R54 n','R54 P2d / P3d'],[
        [i,96,pairs(a,'P',i=i),matrix(54,2)['P',i,'C'][1],pairs(b,'P',i=i)] if i else
        ['10 前缀','—','—',96,' / '.join(dec(prefix(o),6) for o in dports)] for i in (6,10,0,14,18)])
    comparison=table(['轮次','主口','10−6 均差','V(0)','下界','判决'],
       [[q.r,o,dec(z['estimate'],6),dec(z['stat'],6),dec(z['bound'],9),'过' if z['passed'] else '未过'] for q in (a,b) for o in dports for z in [gap(q,o)]])
    ctr=table(['轮次','宽度','NB 阳性环境','NB 阳性端点','NB 最大圈数','NB0 阳性端点','S 全满环境'],
        [[q.r,i,'%d/96'%nb(q)[j],'%d/%d'%(d[1],d[0]),d[2],'%d/%d'%(e[1],e[0]),'%d/%d'%(q.full('S',i),len(q.env('S',i)))]
        for q in (a,b) for j,i in enumerate(B) for d,e in [(q.out['controls'][2]['CNB'+str(i)],q.out['controls'][2]['CNB0'+str(i)])]])
    split=table(['题目','R54 C.m','R54 C.d'],[[c,pairs(b,c,oset=mp[:2]),pairs(b,c)] for c in ('W3','H3','W5','H5','P')+long])
    replay=table(['盲审','案例','口','沿','事件','差异'],[[z[k] for k in ('id','cases','ports','edges','events','discrepancies')] for z in [a.out['blind'],b.out['blind']]])
    win=table(['R54 窗口','遇见','取大侧','取小侧','保持'],[[k]+[fmt(b.out['ledger']['full'][k+'_'+x]) for x in ('seen','large','small','hold')] for k in ('43_ball','43_hard','52_ball','52_hard')])
    ctrl=lambda q:'/'.join(str(old(q,t)) for t in (1,2))
    def cost(c):return ' / '.join(dec(1000/v,4) for v in b.out['quarter_cost'][c])
    return f"""# 一个会记得的世界
## 连续比特翻转下，单槽异步 NAND 回路能可靠运行多久？

[英文论文](main.tex) · [全量检验表](generated_tables.tex) · [机器核验](number_audit.json)

### 摘要

本研究比较历史规则 1.0（R）与冻结的 2.0-B3（C）。C 只写被服务的一个 12 位槽。在没有绝对坐标、全局时钟、规则内尺寸上限及外部免费燃料的约束下，系统依靠联合编码、局部投票和无状态译码接收口 d 推进有序计算。**Round 53 仅过 {score(a)}，按原约保留 1.0。Round 54 使用独立新带，过 {score(b)}，按新一轮合同晋级。** 两轮数据分开，前一轮只为后续设计提供先验。这个结论限定在预注册宽度、有限程长、指定接收方式与分层负控下。

{result}

作业覆盖一题、一臂、一宽度和一个环境。正式阶段的事件按共享流计到该作业最后一个口停止。机时是含前置门控与结算预留的全轮本地计时，外审另计。

### 1　研究问题

Toom 的二维同步稳定性、Berman 与 Simon 的容错网络、Wang 的异步二维构造和 Gács 的一维分层构造给出了不同条件下的理论背景。本研究问的是，在小字长、单槽写权限和持续噪声下，一项具体计算能保持多久的正确次序。回路的数据更新为 (a,c) → (1−ac,a)，00 与 01 一步后合流，随后进入 10→11→01→10。加上每次折返翻相，形成六步循环。后期状态无法区分全部原始输入。

### 2　模型、端口与成本

每个物理格叠 14 层，全板 D=14B² 槽。展开方向首尾相接，横向开边界。首接头做 NAND，其他位置直通。R 可以同时修复父格。C 只读本槽、上游两列七针窗和同列两侧针。八个合法字为 {' '.join(audit['codebook'])}，最小码距 6。每个二位纠错球有 79 串，合计 632 串。E 为 AAA，M 为 ABA，均在球外。服务按边缘标记、交叉否决、近空标记、硬票特例、全硬相邻异议检查、软票唯一胜者依序决策。软票按距中心 0、1、2 位分别计 4、3、2 分。保持旧值可能保留已有孔。新写入只能是合法中心或 M。

s 是旧位投影，m 只收精确字，d 先译码再要求同一完整字严格过半。R.d 与 C.d 的接收域不同。孔和弃权不缩分母。P2、P3 各看一对截面，首个正确侧 0 只启动，此后每个正确侧 0 计一圈。首次错序、平票、错数据或超时即停该口。达到上限的实际寿命仍未知。四条公理约束局部更新，计分器不能反馈。服务需要工作量，模型没有测量物理能耗。

### 3　确定性证据及反例

每轮生产构建重验 G0–G4。G3 共 {fmt(g['cases'])} 个调度、{fmt(g['services'])} 次活服务。G4 检查 {fmt(g['pairs'])} 组局部双槽构型，{fmt(g['closed'])} 个续扫末态进入有推进的六扫闭环。R32 的 {g['regression'][0]} 个历史端点和 {g['regression'][1]} 个六口端点零差异。规定扫描的擦除距离按宽度依次为 {'/'.join(map(str,g['distances']))}。以下五条失败均保留。

{boundaries}

首行服务序列为 {', '.join(map(str,g['red'][0][-1]))}，{g['subseq']} 条真子序列均未重现吸收。第二行使用删减后的动作序列。只证明这些见证的已核性质。后四行的错误前缀都能接公平无限尾，因而不能推广为对任意公平调度安全。

### 4　为何重开一轮

三闸门依次是确定性验收、每单元四环境筛查和新带终审。两轮种子分别为 5341/5342、5441/5442。先按环境平均四输入，双口各判，严禁把相关端点当独立重复。F1a、F1b、F2、F3、F4、F5 各有 4、4、16、8、4、11 项。各小族内以 0.05 除以项数分配尾额 a，全族取交。固定混合乘积 V 严格超过 1/a 才拒绝，避免封顶样本自举时方差为零。二项界用精确 Clopper–Pearson，负控衰减用单侧 Fisher。逐轮错误率控制不等于可重复尝试的全项目统一错误率控制。

{comparison}

R53 的 P3d 窄宽点差为正，证据没越过 160。后续对历史环境向量和保均值的两点模型分别做设计检查。若增益只能为 0 或 25，P3d 功效由 n=96 的 {dec(power(96)[1],6)} 提高到 n=256 的 {dec(power(256)[1],6)}，后者两口联合下界为 {dec(power(256)[2],6)}。真实增益可以为负，该功效依赖模型。只扩 C.P 的宽 6 和 10，保留 400k、候选、基线、判线。10−6 取全体同号配对，14−10 固定用宽 10 的前 96 个环境，18−14 与宽 18 PNB 对照均用 96 个环境。

两轮均为同机分程序、分阶段承诺、封原片与双向盲表后一次开钥。账户权限和成绩形态可能泄露身份。R53 开带前修正取证索引与 LE 流检查，盲态修正解析变量、回放链接及辅助 R.NB 样本量检查。开钥后 {a.out['labels'][1]} 个常数行匿名标签重名，按封存次序复算无数值变更。R54 禁用缓存，{b.out['labels'][1]} 个标识各异，开钥后输出组装因重复 n 参数中止，逐行核对后用适配器去除重复参数。均未二次开钥、补样或换判线。

### 5　结果与四幅图

**图 1　宽 18 的 110k 核心八题和五倍防退。** 下表均值按 P2 / P3 排列。S 为独立翻位，X 为等预期通量的单翻加突发，E 为三孔，IE 再加一格锁定旧非法字。W 慢西列，H 再慢上下边。110k 表示单位时间每位泊松率 0.11。R53、R54 的核心 C.d 满程分别为 {total(a,core)}、{total(b,core)}。R54 所有短缺都来自 H2 的 r={b.out['exceptions'][0][1]}，四输入 P3d 均在 K={b.out['exceptions'][0][4]} 错序。两轮五倍 d 满程分别为 {total(a,slow)}、{total(b,slow)}，只要求样本均差非负。

{primary}

{picture(0)}

**图 2　400k 的有限宽度效应。** 宽 10 的两个估计嵌套。R54 两口三段相邻增益均通过。两轮宽 18 的 R.P 和 C.PNB 两个 d 口均为零。扩大 B 同时改变路径、体积和多数决门槛，不能据此确定临界指数。

{pressure}

{picture(1)}

**图 3　原单父负控的短暂滑行。** NB 保留完整首接头，其余只按单父 d 复制，NN 改为精确复制，NB0 连首接头也只读单父，PNB 为高压 NB。小宽度下少数同时正确就能发沿。阳性环境只需四输入四主口之一 K>0，S 全满要求同环境所有八个 d 端点达 25。衰减只检验宽 6 分别高于 10、14、18。

{ctr}

旧 R52 对 NB/NN 任一主口 K>0 即否决。两阶段违规端点数按 Stage 1 / Stage 2 排列，R53 为 {ctrl(a)}，R54 为 {ctrl(b)}，均失败。现行硬门在两轮两阶段均无违规，全部负控无满程。短暂阳性仍须披露。

{picture(2)}

**图 4　百圈分段吞吐与接收口分离。** 两轮长题 C.d 满程为 {total(a,long)} 和 {total(b,long)}。R53 的 LS 有一个 P2d 端点在 K={a.out['exceptions'][0][4]} 错序，精确口仍满程。R54 每千 D 次服务的圈数按四个连续 25 圈窗口计算，LW3 为 {cost('LW3')}。首段含启动开销。所有 R54 长程 d 口均右截尾。W3/H3、W5/H5 和高压 P 中 m 提前失败，不能用 d 推断精确字也胜出。

{split}

{picture(3)}

**机制账本。** 逐板及共同前缀均核对 M 的期末减期初等于所有新增减所有退出。R54 全程合计期初为 {b.out['ledger']['full']['INIT']}，期末为 {fmt(b.out['ledger']['full']['FIN'])}，包含负控和长程。43 和 52 分别表示异相 4 比 3、5 比 2。球内窗包含全硬窗。大票侧未必是新波前，频次也不能替代消融实验。

{win}

### 6　复现范围、局限与后续

{replay}

逐例比对独立回传与主机的发沿、停因、计数、终板原片和轨迹摘要。逐事件轨迹按散列核对。抽取案例不增加统计样本。项目方法论 Skill 记录累计 {audit['project_count']}/{audit['project_count']}，本稿直接比对最后两轮。Lean 4 包覆盖本地值语义、码球、反射、幂等和禁止新写孔，未证明编译后二进制等价或随机可靠性。

复现需要项目研究树及独立盲包目录。文本许可与代码许可分开，完整公开归档和第三方实现再分发权限仍须投稿前确认。下一步可固定回路长度单独改变横截面，做匹配接收口的因素消融，扩展高维拓扑，并研究宽度增长时相位滑移和静默时间的解析界。
"""
(P/'SUMMARY_ZH.md').write_text(zh())
artifacts=['main.tex','refs.bib','scripts/verify_and_plot.py','generated_tables.tex','SUMMARY_ZH.md']
if audit['figures'].startswith('matplotlib'):artifacts += ['figures/'+f+'.'+k for f in figs for k in ('pdf','png')]
if audit['build'].endswith(' OK'):artifacts.append('main.pdf')
audit['outputs']={k:sha(P/k) for k in sorted(artifacts)}
save()
def handoff():
    inventory=table(['文件','SHA-256'],[[k,h] for k,h in sorted({**audit['outputs'],'number_audit.json':sha(P/'number_audit.json')}.items())])
    ident=table(['轮次','裁决','核心满程','百圈满程','审计号','案例','口','复核事件'],[
        [q.r,score(q),total(q,core),total(q,long),z['id'],z['cases'],z['ports'],fmt(z['events'])] for q in (a,b) for z in [q.out['blind']]])
    return f"""# 给 Gemini 的论文初稿交接

目录为 {P}。入口为 main.tex 与 SUMMARY_ZH.md。正文六节，附录分轮列出每个必要检验。NEXT_FOR_GEMINI.md 是本交接文件，不写自身散列。

{ident}

## 数字和工程状态

- number_audit.json 记录 {fmt(audit['checks'])} 次检查，数值差异 {audit['numerical_discrepancies']}。从 Stage 1/2 逐口表核矩阵和硬门，Stage 2 重建六口、环境簇、配对、全部有理统计量与相邻十亿分之一网格界。核对原片封条、逐板 M 收支、R54 分段、两份独立回传。未重跑历史模拟器。比较轨迹摘要与终板字节，不等同于逐事件重演全部样本。
- 图表生成状态为 {audit['figures']}。编译状态为 {audit['build']}。本次 Python 为 {audit['python']}，pdflatex 可用性为 {audit['pdflatex']}。本地 .build/ 存放依赖、字体缓存、编译副产物与日志，不属于稿件。干净环境建议安装 matplotlib 3.9.4 和 Tectonic 或 pdfLaTeX 与 BibTeX。首次获取 TeX 宏包可能需要网络。
- R53 P3d 首段 V 为 {dec(gap(a,'P3d')['stat'],6)}，未越 160。R54 相应 V 为 {dec(gap(b,'P3d')['stat'],6)}。不合并两轮。R54 C.NB 为 {chain(b)}，分母各 96。旧 R52 线仍失败。
- 复核重点包括宽 10 前缀、同一 H2 环境的相关失败、五倍仅防退、精确口分离和五条调度反例。两轮同机托管的限制、R53 缓存标签与 R54 重复参数适配见英文第四节。项目累计 {audit['project_count']}/{audit['project_count']} 是项目记录。
- 投稿前确认作者署名、公开存档、软件与独立外审材料的授权。Lean 只核来源和已有构建记录。脚本锁定本稿正文和书目摘要，编辑后需复审常量并更新 check_text 中的摘要。

## 一键复核

~~~sh
cd "{P}" && /usr/bin/python3 -B scripts/verify_and_plot.py
~~~

仅读取研究资产。外审输入另需 {ROOT.parents[1]/'agy_blind_sandbox'} 下两轮的 blind、return 目录。缺少这些证据时脚本会显式报错。无绘图库或编译器时数值核对仍执行，产出状态按本次实际生成内容列出。PDF 元数据可能导致重编散列变化。脚本不执行历史工程。

## 本次交付清单

{inventory}
"""
(P/'NEXT_FOR_GEMINI.md').write_text(handoff())
print(audit['status'],audit['checks'],'checks, 0 numerical discrepancies.',audit['figures'],audit['build'])
if audit['build'].startswith('ERROR'):sys.exit(2)
