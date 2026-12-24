"""Round 51 / module 2. All samples organized by original environmental block."""
from export import *
import csv
R=20000
Vec=ct.c_double*(R+1)
names=['K','T','cap','positive']
def save_csv(name,rows):
 with (P/(name+'.csv')).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
  w.writeheader()
  for row in rows:
   assert row.keys()==rows[0].keys()
   w.writerow({k:('NA' if v is None else v) for k,v in row.items()})
def ci(x):
 z=(ct.c_double*5)();lib().ci(x,z)
 return [(v if math.isfinite(v) else None) for v in z[:3]]+[int(z[3]),bool(z[4])]
def combine(x,y,op='diff'):
 z=Vec();getattr(lib(),op)(x,y,z);return z
def arrays(b,columns,scales):
 n=len(columns);assert len(scales)==n and all(len(x)==48 for x in columns)
 src=(ct.c_int64*(48*n))(*itertools.chain.from_iterable(columns));out=(Vec*n)()
 lib().sums(n,indices('2',0,b,48),src,(ct.c_double*n)(*scales),out)
 return out
def vec(r,k,x):
 for field,v in zip(['','_lo','_hi','_valid','_constant'],x):r[k+field]=v
def records(what,i,b):
 with gzip.open(P/what/f'{i:02d}-{b:02d}.jsonl.gz') as f:
  for x in f:yield json.loads(x)
def visible(b):
 return list(range(b))+list(range(b*b-b,b*b))
def fraction(a,b):return a/b if b else None
def exposure_rows(b,i,h,raw,table):
 # Pool only within a single width, arm, reader, and time stratum.
 for label in raw[0]['totals']:
  shape=design[i][0]
  m=b*b if label=='board' else mask(b,label.strip('!')).count(0)
  if label.startswith('!'):m=b*b-m
  for t in range(4):
   y=[x['totals'][label][t] for x in raw]
   dur=sum(x['dt'][t] for x in raw)
   f,a,ch,pa,zero=[sum(z[k] for z in y) for k in range(5)]
   table.append(dict(id=i,B=b,reader=h,region=label,period=['all','pre','window','post'][t],cells=m,
    endpoints=len(y),exposed=sum(x['dt'][t]>0 for x in raw),time=dur,f=f,actual_flip=f,a=a,child=ch,parent=pa,
    per_bit=fraction(f,168*m*dur),per_slot=fraction(a,14*m*dur),ppm=fraction(1e6*f,12*a),
    zero_cells=zero,zero_exposed=sum(z[4] for z,x in zip(y,raw) if x['dt'][t]>0),max_gap=max(z[5] for z in y)))
def endpoint_rows(b,i,h,raw,out):
 for u in ['all',*IN]:
  z=raw if u=='all' else [v for v in raw if v['input']==u]
  n=len(z);cnt=collections.Counter(x['why'] for x in z);err=n-cnt['KCAP']
  k=sum(v['K'] for v in z);a=sum(v['A'] for v in z);pos=sum(v['K']>0 for v in z)
  row=dict(id=i,B=b,reader=h,input=u,n=n,fail=err,K_sum=k,K=k/n,A=a,T=a/(14*b*b*n),at_least_one=pos,positive_rate=pos/n)
  for w in WHY[1:]:
   row[w]=cnt[w];row[w+'_frac']=cnt[w]/n
   if w!='KCAP':row[w+'_in_fail']=fraction(cnt[w],err)
  out.append(row)
def window_rows(b,i,h,raw,out):
 for k in [0,1,2]:
  group=[v for v in raw if v['phase']>=k];n=len(group)
  d=dict(id=i,B=b,reader=h,at=['start','after300D','after600D'][k],total=192,n=n,stopped_before=192-n,
   env=len({v['r'] for v in group}),K=fraction(sum(v['K'] for v in group),n),cap=fraction(sum(v['why']=='KCAP' for v in group),n))
  for ph in range(3):
   sub=[v for v in group if v['phase']==ph]
   count=sum(v['delta'] for v in sub)
   d[f'fail{ph}']=count;d[f'rate{ph}']=fraction(count,n);d[f'cap{ph}']=len(sub)-count
  out.append(d)
def edge_counts(i,b,loc,h1):
 labels=shapes if i==0 else [design[i][0]] if i<31 else []
 # Accumulate exact units of 1/12. One action changes at most three distinct cells.
 bins={(h,name):[[0]*6 for _ in range(48)] for h in READ[2:] for name in labels}
 cells=collections.Counter()
 by_h=[v for v in records('env',i,b)] if i==31 else []
 for e in records('edges',i,b):
  h=e['reader'];r=e['r'];u=e['input'];addresses=e['changed']
  if not addresses:continue
  assert 12%len(addresses)==0
  fail=(h,u,r,e['index']) in loc
  for c in addresses:
   if i==31:
    cells[r,h,c,0]+=12//len(addresses)
    if fail:cells[r,h,c,1]+=12//len(addresses)
   elif h in READ[2:]:
    for name in labels:
     x=bins[h,name][r];s=mask(b,name)[c];x[s]+=12//len(addresses)
     if fail:x[3+s]+=12//len(addresses)
 if i==31:
  with gzip.open(P/'slow'/f'31-{b:02d}.bin.gz') as stream:
   records_per_stop=b*b*4
   data=stream.read()
   cell=struct.Struct('<8I3d')
   assert len(data)==768*records_per_stop*cell.size
  for e in by_h:
   w=e['weights'];r=e['r']
   for c,v in enumerate(w):
    row=dict(B=b,r=r,cell=c,u=c//b,y=c%b,w=v,theory_ppm=110000/v,span=max(w)/min(w))
    for j,h in enumerate(READ):
     rec=[cell.unpack_from(data,((16*r+4*u+j)*records_per_stop+c)*cell.size) for u in range(4)]
     f,a,ch,pa=[sum(z[k] for z in rec) for k in range(4)]
     for label,value in zip(('f','a','child','parent','ppm','max_gap','no_service'),(f,a,ch,pa,fraction(1e6*f,12*a),max(z[6] for z in rec),sum(z[1]==0 for z in rec))):
      row[h+'_'+label]=value
     row[h+'_edge']=cells[r,h,c,0]/12;row[h+'_error']=cells[r,h,c,1]/12
    h1.append(row)
 return bins
def enrich(i,b,bins,near,fail):
 for (h,name),z in bins.items():
  visible_cells=visible(b);m=mask(b,name)
  seen=sum(m[c]<2 for c in visible_cells)
  col=[list(x) for x in zip(*z)]
  nums=[[a+b for a,b in zip(col[k],col[k+1])] for k in (0,3)]
  totals=[[a+b for a,b in zip(x,col[k])] for x,k in zip(nums,(2,5))]
  draws=arrays(b,[nums[0],totals[0],nums[1],totals[1]],[1]*4)
  rates=[combine(draws[k],draws[k+1],'ratio') for k in (0,2)]
  difference=ci(combine(rates[1],rates[0]))
  r=dict(id=i,B=b,reader=h,shape=name,visible=len(visible_cells),near_visible=seen,coverage=seen/len(visible_cells),
    all_fail=fail[h],no_location=fail[h]-sum(totals[1])/12)
  for k,name0 in enumerate(['edges','failure']):
   r[name0]=sum(totals[k])/12
   for m1,l in enumerate(['inside','neighbor','far']):r[name0+'_'+l]=sum(col[3*k+m1])/12
   vec(r,name0+'_near',ci(rates[k]))
  why='invisible' if not seen else 'complete' if seen==len(visible_cells) else 'no_denominator' if difference[0] is None else 'too_few_draws' if difference[1] is None else ''
  vec(r,'delta',difference if why not in ('invisible','complete') else [None,None,None,0,False])
  r.update(reason=why,verdict='NA' if why else 'descriptive' if difference[1]>0 else 'not_confirmed')
  near.append(r)
def interval(rows,key):
 spans=[];restored=[];left=None;already=False;last=None
 for k,r in enumerate(rows):
  if r['secure']:
   if already:restored.append(r['s'])
   left=k;already=False
  elif r[key] and not already:
   spans.append(dict(lo=rows[left]['s'] if left is not None else None,hi=r['s'],between=[x['s'] for x in rows[(left+1 if left is not None else 0):k]]))
   already=True;left=None
 return dict(hits=spans,reentry=restored,open_from=rows[left]['s'] if left is not None else None,
   confirmed=any(z['lo'] is not None for z in spans))
def family(name,window,ids,store):
 v=Vec();a=[]
 for i in ids:
  six=[combine(store[i,b,h][0],store[i,b-4,h][0]) for h in READ[2:] for b in SS[1:]]
  items=six+[store[i,18,h][0] for h in READ[2:]]
  for x in items:lib().update(x,v)
  a.append([x[0] for x in items])
 q=ct.c_double();lib().radius(v,ct.byref(q));rad=q.value
 rows=[]
 for i,points in zip(ids,a):
  bands=[[x,x-rad,x+rad] for x in points];km=bands[-2:]
  keep=min(x[1] for x in bands[:6])>0
  reverse=[SS[t] for t in range(3) if max(bands[t][2],bands[t+3][2])<0]
  rows.append(dict(id=i,s=design[i][2],bands=bands,keep=keep,secure=keep and min(x[1] for x in km)>1,
    reverse=bool(reverse),negative_from=reverse,sample_low=max(x[0] for x in km)<=1,confirmed_low=max(x[2] for x in km)<=1,
    loss18=[a[0][t]-points[t] for t in (6,7)]))
 switches=[[x['s'],y['s'],y['sample_low']] for x,y in zip(rows,rows[1:]) if x['sample_low']!=y['sample_low']]
 return dict(shape=name,window=window,half_width=rad,n_items=48,rows=rows,
  reversal=interval(rows,'reverse'),confirmed_low=interval(rows,'confirmed_low'),sample_switches=switches)
def process():
 tic=time.monotonic()
 assert read(P/'execution.json')['executed']>0
 for b in SS:assert sha(indices('2',0,b,48))==read(P/'contract.json')['bootstrap'][str(b)]['index_sha']
 endpoint=[];conditions=[];contrast=[];near=[];windows=[];local=[];h1=[];paired=[];grades=[]
 store={};den=[192.,1.,192.,192.]
 for i in range(32):
  allzero=[];neg=[];lo=[]
  for b in SS:
   rows=list(records('runs',i,b))
   assert len(rows)==768 and not any(z['why']=='H_safe' for z in rows)
   loc={(x['reader'],x['input'],x['r'],x['edge_count']-1) for x in rows if x['why'] in ('order','data')}
   fail=collections.Counter(x['reader'] for x in rows if x['delta'])
   enrich(i,b,edge_counts(i,b,loc,h1),near,fail)
   den[1]=192.*14*b*b
   for j,h in enumerate(READ):
    raw=rows[j::4];assert all(x['reader']==h for x in raw)
    endpoint_rows(b,i,h,raw,endpoint);window_rows(b,i,h,raw,windows);exposure_rows(b,i,h,raw,local)
    cols=[[sum(fn(v) for v in raw[z:z+4]) for z in range(0,192,4)] for fn in (lambda x:x['K'],lambda x:x['A'],lambda x:int(x['why']=='KCAP'),lambda x:int(x['K']>0))]
    draws=arrays(b,cols,den);store[i,b,h]=draws
    row=dict(id=i,B=b,reader=h,n_env=48,zero_positive_upper95=1-.05**(1/48) if not sum(cols[-1]) else None,
      zero_fail_upper95=1-.05**(1/48) if sum(cols[2])==192 else None)
    for t,n in enumerate(names):vec(row,n,ci(draws[t]))
    conditions.append(row)
    r=dict(id=i,B=b,reader=h)
    for k in (0,2):vec(r,'delta_'+names[k],ci(combine(draws[k],store[0,b,h][k])))
    paired.append(r)
    if b>6:
     r=dict(id=i,reader=h,left=b-4,right=b)
     for k in range(3):vec(r,'delta_'+names[k],ci(combine(draws[k],store[i,b-4,h][k])))
     contrast.append(r)
     if j>=2:lo.append(r['delta_K_lo'])
   if all(store[i,b,h][0][0]==0 for h in READ[2:]):allzero.append(b)
   if b>6 and all(r['delta_K_hi']<0 for r in contrast[-2:]):neg.append(b-4)
  grades.append(dict(id=i,grade='BROKEN' if neg or allzero else 'SURVIVED' if min(lo)>0 else 'DEGRADED',
    zero_B=allzero,negative_from=neg))
  print('stats',i,round(time.monotonic()-tic,1),flush=True)
 families=[family(shape,w,[0]+list(range(5*j+1,5*j+6)),store) for j,(shape,w) in enumerate(profiles)]
 for fname,rows in [('endpoints',endpoint),('levels',conditions),('adjacent',contrast),('paired',paired),('enrichment',near),('window',windows),('exposure',local),('H1',h1)]:
  save_csv(fname,rows)
 put(P/'stats.json',dict(bootstrap=read(P/'contract.json')['bootstrap'],grades=grades,families=families,
   order=['P2m6-10','P2m10-14','P2m14-18','P3m6-10','P3m10-14','P3m14-18','P2m18','P3m18'],seconds=time.monotonic()-tic))
if __name__=='__main__':process()
