"""Full B2 reduction, using independent environment-block draws by stage, width, p."""
from launch import *
import ctypes as ct,math,random,csv,itertools
R=20000;Vec=ct.c_double*(R+1);Matrix=Vec*60
COEFF=['alpha','beta','exp_m4beta','R2','max_abs','res6','res10','res14','res18']
METRICS=['K','T','cap','positive','lambda','lambda_no1','h1','h2_5','h6_15','h16_25']
def compile_stats():
 subprocess.run(['cc',*FLAGS,'-dynamiclib',D/'estimates.c','-o',D/'reduce_b2.dylib'],check=True,env=dict(os.environ,TMPDIR=str(D),CLANG_MODULE_CACHE_PATH=str(D/'cache')))
 lib=ct.CDLL(str(D/'reduce_b2.dylib'))
 for k in ['estimate','interval','fit','contrast']:getattr(lib,k).restype=None
 return lib
def ci(v,den=40):
 a=(ct.c_double*5)()
 lib.interval(v,den,a)
 return [a[0] if math.isfinite(a[0]) else None,a[1] if math.isfinite(a[1]) else None,a[2] if math.isfinite(a[2]) else None,int(a[3]),bool(a[4])]
def indices(stage,p,b,n):
 s=f'R51|boot|{stage}|{p//1000}|{b}'
 seed=int(sha(s.encode()),16)
 rnd=random.Random(seed).random
 draws=bytes(int(n*rnd()) for _ in range(R*n))
 return draws,dict(text=s,seed=str(seed),sha256=sha(draws))
def load_runs(stage,p):
 data=collections.defaultdict(list)
 with gzip.open(D/stage/'runs'/f'{p:06d}.jsonl.gz','rb') as f:
  for line in f:
   x=json.loads(line)
   assert x['p_ppm']==p and x['batch']==stage and x['why']!='H_safe'
   data[x['B'],x['reader']].append(x)
 return data
def level(rows,b,ix,n):
 assert len(rows)==4*n and [(v['r'],v['input']) for v in rows]==list(itertools.product(range(n),base.IN))
 K=[v['K'] for v in rows];A=[v['A'] for v in rows]
 dst=Matrix()
 lib.estimate(n,b,ix,(ct.c_int*len(rows))(*K),(ct.c_int64*len(rows))(*A),dst)
 obj={k:ci(dst[i]) for i,k in enumerate(METRICS)}
 L=sum(v['L'] for v in rows);F=sum(v['delta'] for v in rows)
 assert F==len(rows)-K.count(25) and L==sum(K)+F
 by=collections.Counter(v['why'] for v in rows)
 obs=[];ex=0;surv=1.0;total=0
 for t in range(1,26):
  Y=sum(v['L']>=t for v in rows);d=K.count(t-1)
  ex+=Y
  if Y:surv*=1-d/Y
  else:assert surv==0
  h,s=ci(dst[9+t]),ci(dst[34+t]);total+=s[0]
  assert abs(s[0]-surv)<1e-12 and h[0]==(d/Y if Y else None)
  obs.append(dict(t=t,Y=Y,d=d,h=h,S=s))
 assert ex==L and abs(total-obj['K'][0])<1e-10
 out=dict(**obj,events=F,exposure=L,km=obs,sum_S=total,counts=by,n=n,segments=[])
 for lo,hi in [(1,1),(2,5),(6,15),(16,25),(2,25)]:
  out['segments'].append([lo,hi,sum(z['d'] for z in obs[lo-1:hi]),sum(z['Y'] for z in obs[lo-1:hi])])
 for skip in (0,1):
  z=[v for v in rows if v['L']>skip]
  bad=len(set(v['r'] for v in z if v['delta']))
  active=len(set(v['r'] for v in z))
  out['env'+str(skip)]=dict(active=active,failed=bad,zero_fail_upper95=1-.05**(1/n) if not bad and active==n else None)
 return out,dst
def regression(mm,levels,skip,primary):
 den=80 if primary else 40
 fits=(Vec*9)()
 lib.fit(*(mm[b][4+skip] for b in B),fits)
 cs={k:ci(fits[i],den if i==1 else 40) for i,k in enumerate(COEFF)}
 p=[];reasons=[]
 for b in B:
  v=levels[str(b)];z=v['env'+str(skip)]
  x=v[METRICS[skip+4]][0]
  p.append(dict(B=b,rate=x,active=z['active'],failure_env=z['failed']))
  if z['failed']<5:reasons.append(f'{b}:fail_env<5')
  if x is None or x<=0 or x>=1:reasons.append(f'{b}:rate_outside_open_unit')
 if not reasons and cs['beta'][0] is None:reasons.append('SST=0')
 if cs['beta'][3]<19000:reasons.append('valid<19000')
 decision='INELIGIBLE'
 checks={}
 if not reasons:
  checks=dict(slope=cs['beta'][1]>0,R2=cs['R2'][0]>=.95,residual=cs['max_abs'][0]<=math.log(1.5))
  decision='COMPATIBLE' if all(checks.values()) else 'NOT_COMPATIBLE'
 return dict(confidence=1-2/den,points=p,coef=cs,decision=decision,reasons=reasons,checks=checks)
def crossings(points):
 grid=sorted(int(x) for x in points)
 parts=[]
 for p in grid:
  if not parts or p-parts[-1][-1]!=5000:parts.append([])
  parts[-1].append(p)
 spans=[];common=[]
 for i,a in enumerate(B[:-1]):
  for j,section in enumerate(parts):
   for reader in PORTS[2:]:
    series=[];brackets=[];last=None
    for p in section:
     item=points[str(p)]['ports'][reader]['edges'][i]
     low,hi=item['sim']
     sg=1 if low>0 else -1 if hi<0 else 0
     series.append([p,sg])
     if sg:
      if last is not None and sg!=last[1]:
       brackets.append(dict(left=last[0],right=p,direction=[last[1],sg],inside=[q for q in section if last[0]<q<p]))
      last=[p,sg]
    labels=sorted(set(v for _,v in series if v))
    spans.append(dict(edge=[a,a+4],part=j,reader=reader,signs=series,brackets=brackets,confirmed_signs=labels))
   for l,r in itertools.product(spans[-2]['brackets'],spans[-1]['brackets']):
    left=max(l['left'],r['left']);right=min(l['right'],r['right'])
    if left<=right and l['direction']==r['direction']:
     common.append(dict(edge=[a,a+4],part=j,P2m=l,P3m=r,intersection=[left,right]))
 return dict(parts=parts,curves=spans,common=common)
def process(stage):
 info=load(stage+'/stage.json');n=info['n'];points={};family=Vec()
 assert len(info['jobs'])==len(info['grid'])*4*n
 start=time.monotonic();boots=[]
 assert stage=='1A' or info['grid']==load('selection.json')['selected']
 for p in info['grid']:
  data=load_runs(stage,p)
  idx={}
  for b in B:
   ix,s=indices(stage,p,b,n);idx[b]=ix;boots.append(s)
  ports={}
  for h in PORTS:
   mm={};levels={};edges=[]
   for b in B:
    levels[str(b)],mm[b]=level(data[b,h],b,idx[b],n)
   for a,b in zip(B,B[1:]):
    item=dict(edge=[a,b])
    for k in range(3):
     diff=Vec()
     lib.contrast(mm[a][k],mm[b][k],diff,family,int(stage=='1B' and h in PORTS[2:] and k==0))
     item[METRICS[k]]=ci(diff)
    edges.append(item)
   primary=stage=='1B' and p==110000 and h in PORTS[2:]
   ports[h]=dict(levels=levels,edges=edges,fit=regression(mm,levels,0,primary),sensitivity=regression(mm,levels,1,primary))
  yes=all(v['K'][1]>0 for h in PORTS[2:] for v in ports[h]['edges'])
  neg=[a for i,a in enumerate(B[:-1]) if all(ports[h]['edges'][i]['K'][2]<0 for h in PORTS[2:])]
  zero=[b for b in B if all(ports[h]['levels'][str(b)]['K'][0]==0 for h in PORTS[2:])]
  points[str(p)]=dict(ports=ports,grade='BROKEN' if zero or neg else 'SURVIVED' if yes else 'DEGRADED',all_zero=zero,negative_edges=neg,
   both_compatible=all(ports[h]['fit']['decision']=='COMPATIBLE' for h in PORTS[2:]))
  print('statistics',stage,p,round(time.monotonic()-start,2),flush=True)
 result=dict(stage=stage,points=points,bootstrap=boots,format=['point','lower','upper','n_valid','constant_draws'],nulls='undefined, zero exposure, ineligible fit, or <19000 valid resamples; see reasons')
 if stage=='1B':
  width=sorted(family[1:])[18999]
  for point in points.values():
   for h in PORTS[2:]:
    for z in point['ports'][h]['edges']:
     k=z['K'][0];z['sim']=[k-width,k+width]
  result.update(half_width=width,family_size=len(points)*6,cross=crossings(points))
 result.update(seconds=time.monotonic()-start)
 save(stage+'/stats.json',result)
if __name__=='__main__':
 verify();lib=compile_stats()
 for stage in sys.argv[1:]:
  assert stage in ('1A','1B')
  process(stage)
