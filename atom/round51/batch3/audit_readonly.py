"""Read-only stand-alone audit of module 2. Standard library; no C calls or model runs."""
import sys,hashlib,math,csv,json,gzip,random,struct,itertools,collections,time
from pathlib import Path
D=Path(__file__).resolve().parent
B=(6,10,14,18);H=('P2s','P3s','P2m','P3m');X=('00','01','10','11')
shapes=['center','square','west','border']
MASK=(1<<64)-1
def sha(data):return hashlib.sha256(data).hexdigest()
def read(f):return json.loads((D/f).read_bytes())
def csvrows(f):
 with (D/(f+'.csv')).open() as stream:yield from csv.DictReader(stream)
def check(x,y):
 if x is None or y is None:assert x==y,(x,y)
 else:assert math.isclose(float(x),float(y),rel_tol=2e-12,abs_tol=1e-12),(x,y)
def mix(x):
 x=((x^(x>>30))*0xbf58476d1ce4e5b9)&MASK;x=((x^(x>>27))*0x94d049bb133111eb)&MASK
 return x^(x>>31)
def step(x,k=1):return (x+0x9e3779b97f4a7c15*k)&MASK
def phys(i,b):
 l,r=divmod(i,b*b);u,y=divmod(r,b)
 return (b-1-u if l%2 else u)*b+y
def dist(b,name):
 h=b//2
 def fn(x,y):
  if name=='center':return max(abs(x-h),abs(y-h))
  if name=='square':return max(x-h,h-x-1,y-h,h-y-1,0)
  if name=='west':return x
  return min(x,y,b-y-1)
 return [fn(*divmod(c,b)) for c in range(b*b)]
def layout(i):
 return ('uniform' if i==0 else 'H1' if i==31 else shapes[(i-1)//5] if i<=20 else 'square' if i<=25 else 'border',
  1 if not i else None if i==31 else [1.5,2,2.5,3,5][(i-1)%5])
def weights(v,b,i,seed):
 g,s=layout(i);N=b*b
 assert v['layout']==g and v['s']==s and (v['window']=='window')==(21<=i<=30)
 vals=[math.exp(math.log(16.)*((mix(step(mix(seed+5),k+1))>>11)*2.**-53))*.25 for k in range(N)] if i==31 else [1/s if d==0 else 1. for d in dist(b,g)]
 z=N/sum(vals);assert len(v['weights'])==N
 for x,y in zip(vals,v['weights']):check(x*z,y)
 assert abs(sum(v['weights'])-N)<1e-9
 if i==0:assert v['alias_hash'] is None;return
 L=N*14;cuts=[v['weights'][phys(c,b)] for c in range(L)];alias=list(range(L))
 small=[a for a,x in enumerate(cuts) if x<1]
 large=[a for a,x in enumerate(cuts) if x>=1]
 while small and large:
  x=small.pop();y=large.pop();alias[x]=y;cuts[y]=cuts[y]-(1.-cuts[x])
  (small if cuts[y]<1 else large).append(y)
 for c in large+small:cuts[c]=1.
 assert sha(struct.pack('<%dd%di'%(L,L),*cuts,*alias))==v['alias_hash']
def setup():
 assert __debug__
 for p,h in [('PREREGISTRATION_v1.1.md','4e0bc29ae665514c11ad1ddad56e3dc5d52c71b662b42366793b2e2fc982da64'),('BATCH1_SHA256SUMS.txt','136fe8a49fd9528938d74a7d04f58918e19fdd1ea612d4322a03c1170c1a7999'),('BATCH2_SHA256SUMS.txt','82fa036801464277af9d03d6c35a037e68b0b2c33242f7dbe00e64dd721a7806')]:
  assert sha((D.parent/p).read_bytes())==h
 g=read('gate_b3.json');cfg=read('contract.json')
 assert g['passed'] and g['build']==cfg and cfg['flags']=='-O3 -std=c99 -fno-math-errno -ffp-contract=off'.split()
 for f,h in cfg['files'].items():assert sha((D/f).read_bytes())==h
 assert sha((D/'engine_b3.c').read_bytes()[:3797])==cfg['kernel']=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
 assert g['counts']['ports']==128 and len(g['history'])==8 and len(g['snapshot'])==16
 assert {(x['id'],x['B'],x['seed']) for x in g['snapshot']}=={(i,b,760000000000+1000*b+10*r) for i in [25,30] for b in B for r in range(2)}
 assert all(not v['mismatch'] and v['memcmp_bytes']>0 and v['inherited']==(v['B']==6) for v in g['snapshot'])
 assert {v['B'] for v in g['fast']}==set(B) and all(v['walker_services']>=10**6 and not v['mismatch'] and v['plans']==4*v['walker_services'] for v in g['fast'])
 old={}
 with gzip.open(D.parent/'batch1/runs/2H-000.jsonl.gz') as stream:
  for line in stream:
   v=json.loads(line);old[v['condition'],v['B'],v['input'],v['reader']]=v
 with gzip.open(D.parent/'batch1/edges/2H-000.jsonl.gz') as stream:
  dig=collections.defaultdict(hashlib.sha256)
  for line in stream:
   v=json.loads(line);key=(v['condition'],v['B'],v['input'],v['reader'])
   dig[key].update((json.dumps(v['event'][1:],separators=(',',':'))+'\n').encode())
 for item in g['history']:
  assert item['weight_error']<=1e-12
  for u,h,a,f,k,w,bd,es in item['ports']:
   key=item['model'],item['B'],u,h
   v=old.pop(key)
   assert [a,f,k,w,bd,item['seed']]==[v[t] for t in ('A','F','K','why','board_sha','seed')]
   assert es==dig[key].hexdigest()
 assert not old
 return g
cell=struct.Struct('<8I3d')
def check_cells(x,b,buf,cursor,sets):
 ref=x['cell_ref'];n=b*b
 assert ref[1]==cursor and ref[2]==n*4*56
 durations=x['dt'];check(sum(durations[1:]),x['clock']);check(durations[0],x['clock'])
 a=x['A'];limit=4200*n
 intervals=[(0,a),(0,min(limit,a)),(min(limit,a),min(2*limit,a)),(min(2*limit,a),a)]
 totals=x['totals']
 parts=[]
 for t,(lo,hi) in enumerate(intervals):
  off=cursor+56*n*t
  rows=list(cell.iter_unpack(buf[off:off+n*56]));parts.append(rows)
  dt=durations[t]
  for f,acts,ch,pa,first,last,gap,flags,rb,rs,r in rows:
   if acts:assert lo<first<=last<=hi and first+acts-1<=last
   else:assert first==last==0
   assert ch<=acts and gap<=hi-lo
   head=first-lo-1 if first else hi-lo;tail=hi-last if last else hi-lo
   assert gap>=max(head,tail) and flags==((gap==head)+2*(gap==tail)+4*(not acts))
   assert rb==(f/(168*dt) if dt else -1) and rs==(acts/(14*dt) if dt else -1)
   assert r==(1e6*f/(12*acts) if acts and dt else -1)
  for label,values in totals.items():
   sub=rows if label=='board' else [rows[c] for c in sets[label]]
   m=len(sub);v=values[t]
   assert v[:4]==[sum(c[k] for c in sub) for k in range(4)]
   assert v[4]==sum(c[1]==0 for c in sub) and v[5]==max(c[6] for c in sub)
   f,acts=v[:2]
   assert v[6:]==[f/(168*m*dt) if dt else None,acts/(14*m*dt) if dt else None,1e6*f/(12*acts) if dt and acts else None]
  assert totals['board'][t][1]==hi-lo
 assert totals['board'][0][:2]==[x['F'],x['A']]
 for allrow,pre,mid,post in zip(*parts):
  assert allrow[:4]==tuple(v+w+y for v,w,y in zip(pre[:4],mid[:4],post[:4]))
  # Join the open ends across bin boundaries without using the exporter's implementation.
  first=last=mx=0
  for y in (pre,mid,post):
   mx=max(mx,y[6])
   if y[1]:
    mx=max(mx,y[4]-last-1);last=y[5]
    if not first:first=y[4]
  assert allrow[4:7]==(first,last,max(mx,a-last))
 return cursor+ref[2]
def check_edges(itr,v,b,board,near):
 h=v['reader'];u=v['input'];p=H.index(h);src=int(u,2)
 digest=hashlib.sha256();phase=[0,0];A=F=correct=K=0;fault=None
 for k in range(v['edge_count']):
  row=next(itr)
  assert all(v[t]==row[t] for t in ['seed','condition','B','input','reader','r']) and k==row['index']
  event=row['event'];digest.update((json.dumps(event,separators=(',',':'))+'\n').encode())
  e,a,f,z,q,l,r,x,y,val,raw=event
  assert e==a+f<=v['E'] and A<=a<=v['A'] and F<=f<=v['F'] and not fault
  A=a;F=f
  assert q!=phase[z];phase[z]=q
  off=(7*z+3*(p%2))*b*b;words=struct.unpack('<%dH'%b,bytes.fromhex(raw))
  changed=sorted({phys(pos,b) for pos,old,new in row['changes'] if off<=pos<off+b and old!=new})
  assert row['changed']==changed and row['initiator']==phys(row['target']//(12 if row['kind'] else 1),b)
  if p>=2:
   hi,lo=divmod(val,2);word=9*q+194*hi+784*lo+3072*(hi^lo)
   votes=[phys(off+j,b) for j,w in enumerate(words) if w==word]
   assert votes==row['votes'] and len(votes)==l==r>b//2 and [x,y]==[l*hi,r*lo]
  else:
   channels=[[w>>j for w in words if ((w>>j)&5)==q] for j in (0,3)]
   assert [len(c) for c in channels]==[l,r] and min(l,r)*4>=3*b
   assert [sum(w//2%2 for w in c) for c in channels]==[x,y]
   assert val==(-1 if 2*x==l or 2*y==r else 2*int(2*x>l)+int(2*y>r))
  if k%2==0:expected=(2,2,3,1)[src]
  assert row['expect']==expected
  if z!=k%2:fault='order'
  elif val<0:fault='tie'
  elif val!=expected:fault='data'
  else:
   correct=a
   if z:src=val
   elif k:K+=1
  if p>=2 and changed:
   for mask,N in near[h]:
    d=sum(mask[c]<2 for c in changed)*12//len(changed)
    N[0]+=d;N[1]+=12
    if fault:N[2]+=d;N[3]+=12
  if fault:assert row==v['first_error']
 assert v['K']==K and v['last_correct']==correct and v['edges_sha']==digest.hexdigest()
 if fault or K==25:
  assert v['why']==(fault or 'KCAP') and (A,F)==(v['A'],v['F'])
  assert board[off*2:(off+b)*2].hex()==raw
 else:assert v['why']=='timeout' and v['A']==correct+1024*14*b*b
 t=v['A'];after=v['why']!='timeout' and row['kind']==1
 assert v['phase']==sum(t>lim or (t==lim and after) for lim in [4200*b*b,8400*b*b])
 return K

def audit_width(b,files,jobs,frames):
 observed={};near_raw={};paired={};prefix={};counter=collections.Counter()
 sets={}
 for name in shapes:
  mask=dist(b,name)
  sets[name]=[c for c,d in enumerate(mask) if not d]
  sets['!'+name]=[c for c,d in enumerate(mask) if d]
 for i in range(32):
  def body(part):
   name=f'{part}/{i:02d}-{b:02d}.'+('bin' if part in ('slow','boards') else 'jsonl')+'.gz'
   info=files[name];blob=(D/name).read_bytes()
   assert sha(blob)==info['sha256'] and len(blob)==info['bytes']<=67108864
   raw=gzip.decompress(blob)
   assert sha(raw)==info['raw_sha256'] and len(raw)==info['raw_bytes']
   if part in ('boards','slow'):
    assert info['rows']==768
    return raw
   assert raw.count(b'\n')==info['rows']
   return map(json.loads,raw.splitlines())
  env=body('env');runs=body('runs');edges=body('edges');boards=body('boards');slow=body('slow')
  p1=p2=0
  names=shapes if not i else [layout(i)[0]] if i<31 else []
  for h in H:
   observed[i,b,h]=[]
   if h in H[2:]:
    for name in names:near_raw[i,b,h,name]=[]
  for r in range(48):
   seed=5130000000000+10000*b+10*r
   record=next(env);weights(record,b,i,seed)
   assert [record[k] for k in ['B','r','seed','condition','block_id','p_ppm','j','cap']]==[b,r,seed,i,str(seed),110000,0,25]
   A,F,E=(record[k] for k in ['A','F','events'])
   assert A+F==E
   job=jobs[i,b,r];assert job[2]==seed and job[4:9]==[record['saved_events'],int(record['inherited']),A,F,E]
   draws=[F,A,E,E,0,b*b if i==31 else 0]
   assert record['rng_end']==[step(mix(seed+j),n) for j,n in enumerate(draws)]
   assert (record['saved_events']>0)==(21<=i<=30)
   if record['inherited']:assert E==record['saved_events'] and A<=4200*b*b
   if i==0:prefix[r]=[record['prefix'],E+1]
   assert record['prefix']==prefix[r][0];last=0
   near={h:[(dist(b,name),[0,0,0,0]) for name in names] for h in H[2:]}
   for u,h in itertools.product(X,H):
    v=next(runs)
    assert [v[k] for k in ['B','r','seed','condition','input','reader','block_id','p_ppm','cap']]==[b,r,seed,i,u,h,str(seed),110000,25]
    assert v['A']+v['F']==v['E']<=E and v['F']==v['effective_flips'] and v['bursts']==0
    assert v['delta']==(v['why']!='KCAP') and v['L']==v['K']+v['delta'] and v['clock']==float.fromhex(v['clock_hex'])
    assert v['T']==v['A']/(14*b*b)
    assert v['board_ref']==[f'boards/{i:02d}-{b:02d}.bin.gz',p1,b*b*28]
    bd=boards[p1:p1+28*b*b];p1+=28*b*b;assert sha(bd)==v['board_sha']
    assert v['cell_ref'][0]==f'slow/{i:02d}-{b:02d}.bin.gz'
    p2=check_cells(v,b,slow,p2,sets)
    k=check_edges(edges,v,b,bd,near)
    observed[i,b,h].append(k)
    last=max(last,v['E']);prefix[r][1]=min(prefix[r][1],v['E'])
    counter[v['why']]+=1;counter['edges']+=v['edge_count']
    frame=[f'2_{i}_{b}_{r}_{u}',h,v['edge_count'],v['A'],v['F'],k,v['why'],v['board_sha'],v['edges_sha']]
    if frames is not None:assert next(frames[i])==' '.join(map(str,frame))
    fp=tuple(frame[2:]) if v['phase']==0 else None
    if not i:paired[r,u,h]=fp
    if 21<=i<=30:assert paired[r,u,h]==fp
   assert last==E
   for h,z in near.items():
    for name,(_,counts) in zip(names,z):near_raw[i,b,h,name].append(counts)
  assert p1==len(boards) and p2==len(slow) and all(next(t,None) is None for t in (env,edges,runs))
  del slow,boards
  if i%8==7:print('verified width',b,'conditions',i+1,file=sys.stderr,flush=True)
 assert all(row['E']==e for row,e in prefix.values()) and not counter['H_safe']
 return observed,near_raw,counter
def percent(xs):
 v=sorted(x for x in xs if x is not None);n=len(v)
 return [v[math.ceil(.025*n)-1],v[math.ceil(.975*n)-1]] if n>=19000 else [None,None]
def brackets(rows,attr):
 spans=[];recover=[];start=None;fired=False;waiting=[]
 for r in rows:
  if r['secure']:
   if fired:recover.append(r['s'])
   start=r['s'];waiting=[];fired=False
  elif r[attr] and not fired:
   spans.append({'lo':start,'hi':r['s'],'between':list(waiting)})
   fired=True;start=None;waiting=[]
  elif not fired:waiting.append(r['s'])
 return dict(hits=spans,reentry=recover,open_from=start,confirmed=any(s['lo'] is not None for s in spans))
def recalc(data,near):
 st=read('stats.json');draws={};indices={}
 for b in B:
  rng=random.Random(int(sha(f'R51|boot|2|0|{b}'.encode()),16))
  ix=bytes(rng.choices(range(48),k=48*20000));indices[b]=ix
  assert sha(ix)==st['bootstrap'][str(b)]['index_sha']
  packed=[]
  for r in range(48):
   v=0
   for i,h in itertools.product(range(32),H):
    z=data[i,b,h][4*r:4*r+4]
    v=(v<<32)+(sum(z)<<16)+z.count(25)
   packed.append(v)
  draws[b]=[sum(packed[j] for j in ix[k:k+48]) for k in range(0,len(ix),48)]
 def sums(i,b,h):
  z=data[i,b,h];shift=32*(127-4*i-H.index(h))
  r=[(x>>shift)&0xffffffff for x in draws[b]]
  return [sum(z)]+[x>>16 for x in r],[z.count(25)]+[x&65535 for x in r]
 def rowcheck(r,k,v):
  check(v[0]/192,r[k]);ordered=sorted(v[1:])
  check(ordered[499]/192,r[k+'_lo']);check(ordered[19499]/192,r[k+'_hi'])
  assert int(r[k+'_valid'])==20000 and (ordered[0]==ordered[-1])==(r[k+'_constant']=='True')
 lev={(int(v['id']),int(v['B']),v['reader']):v for v in csvrows('levels')}
 pairs={(int(v['id']),int(v['B']),v['reader']):v for v in csvrows('paired')}
 edges={(int(v['id']),int(v['right']),v['reader']):v for v in csvrows('adjacent')}
 assert len(lev)==len(pairs)==512 and len(edges)==384
 maxima=[[0]*20000 for _ in range(6)];floating=[[0.]*20000 for _ in range(6)];means={}
 def delta(x,y):return [a-b for a,b in zip(x,y)]
 ctrl={}
 for i in range(32):
  for h in H:
   old=None
   for b in B:
    key=i,b,h
    z=sums(i,b,h);means[key]=z[0][0]/192
    if not i:ctrl[b,h]=z
    for k,metric in enumerate(['K','cap']):
     rowcheck(lev[key],metric,z[k])
     rowcheck(pairs[key],'delta_'+metric,delta(z[k],ctrl[b,h][k]))
     if old:rowcheck(edges[key],'delta_'+metric,delta(z[k],old[k]))
    if h.endswith('m') and i!=31:
     members=([delta(z[0],old[0])] if old else [])+([z[0]] if b==18 else [])
     # Second, match binary64 order exactly: divide each width before differencing.
     raw=([[(x/192-y/192) for x,y in zip(z[0],old[0])]] if old else [])+([[x/192 for x in z[0]]] if b==18 else [])
     for fp in raw:
      dev=[abs(x-fp[0]) for x in fp[1:]]
      for j in (range(6) if i==0 else [(i-1)//5]):floating[j]=list(map(max,floating[j],dev))
     for values in members:
      residual=[abs(q-values[0]) for q in values[1:]]
      for j in (range(6) if i==0 else [(i-1)//5]):
       maxima[j]=list(map(max,maxima[j],residual))
    old=z
 widths=[]
 for j,f in enumerate(st['families']):
  exact=sorted(maxima[j])[18999]/192
  width=sorted(floating[j])[18999];widths.append(width)
  assert abs(exact-width)<1e-14 and width==f['half_width']
  assert f['n_items']==48 and [x['id'] for x in f['rows']]==[0]+list(range(1+j*5,6+j*5))
  for row in f['rows']:
   i=row['id']
   vals=[means[i,b,h]-means[i,b-4,h] for h in H[2:] for b in B[1:]]+[means[i,18,h] for h in H[2:]]
   assert row['bands']==[[x,x-width,x+width] for x in vals]
   for x in vals[:6]:
    assert (round(192*x)>round(192*exact))==(x-width>0)
    assert (round(192*x)<-round(192*exact))==(x+width<0)
   for x in vals[6:]:
    assert (round(192*x)-round(192*exact)>192)==(x-width>1)
    assert (round(192*x)+round(192*exact)<=192)==(x+width<=1)
   assert row['keep']==(min(vals[:6])>width) and row['secure']==(min(vals[:6])>width and min(vals[6:])-width>1)
   assert row['reverse']==any(max(x,y)<-width for x,y in zip(vals[:3],vals[3:6]))
   assert row['sample_low']==(max(vals[6:])<=1) and row['confirmed_low']==(max(vals[6:])+width<=1)
  assert brackets(f['rows'],'reverse')==f['reversal'] and brackets(f['rows'],'confirmed_low')==f['confirmed_low']
 ntest=0
 for e in csvrows('enrichment'):
  i,b,h,name=int(e['id']),int(e['B']),e['reader'],e['shape']
  rows=near.pop((i,b,h,name));a,c,d,f=map(sum,zip(*rows))
  m=dist(b,name)
  seen=sum(x<2 for x in m[:b]+m[-b:]);check(seen/(2*b),e['coverage'])
  check(c/12,e['edges']);check(f/12,e['failure'])
  if seen in (0,b*2) or not c or not f:assert e['verdict']=='NA';continue
  check(d/f-a/c,e['delta'])
  pack=[(a<<96)+(c<<64)+(d<<32)+f for a,c,d,f in rows]
  draws0=indices[b];diff=[]
  for n in range(0,len(draws0),48):
   t=sum(pack[w] for w in draws0[n:n+48])
   a,c,d,f=[t>>v & 0xffffffff for v in (96,64,32,0)]
   if f and c:diff.append(d/f-a/c)
  assert len(diff)==int(e['delta_valid'])
  if len(diff)>=19000:
   lo,hi=percent(diff);check(lo,e['delta_lo']);check(hi,e['delta_hi'])
   assert (lo>0)==(e['verdict']=='descriptive')
  else:assert e['verdict']=='NA'
  ntest+=1
 assert not near
 return widths,ntest
def main():
 g=setup()
 follow=sys.argv[1:]==['--follow']
 begin=time.monotonic();waiting=0.
 def ready(f):
  nonlocal waiting
  if (D/f).exists():return
  assert follow,f
  t=time.monotonic()
  while not (D/f).exists():
   assert time.monotonic()-begin<24*3600
   time.sleep(4)
  waiting+=time.monotonic()-t
 data={};near={};cnt=collections.Counter()
 if follow:
  files={};jobs={};flines={}
  for b in reversed(B):
   ready(f'cache/export{b}.json')
   files.update({v['path']:v for v in read(f'cache/export{b}.json')})
   for r in range(48):
    for row in read(f'cache/{b}_{r}.json'):
     jobs[row[0],b,r]=[b,r,5130000000000+10000*b+10*r,*row]
   for i in range(32):flines[i,b]=(D/f'cache/{i:02d}-{b:02d}.frames').read_text().splitlines()
   x,y,z=audit_width(b,files,jobs,{i:iter(flines[i,b]) for i in range(32)})
   data.update(x);near.update(y);cnt.update(z)
  ready('stats.json')
  assert sorted(files.values(),key=lambda x:x['path'])==read('shards.json')
  assert [line for k in sorted(flines) for line in flines[k]]==(D/'frames.sha256').read_text().splitlines()
  assert sorted(jobs.values(),key=lambda x:(x[3],x[0],x[1]))==read('execution.json')['jobs']
  for f,h in files.items():assert sha((D/f).read_bytes())==h['sha256']
 ex=read('execution.json')
 assert ex['start']>=g['end']
 jobs={(v[3],v[0],v[1]):v for v in ex['jobs']}
 assert len(jobs)==len(ex['jobs'])==6144
 assert sum(v[8]-v[4] for v in jobs.values())==ex['executed']
 files={v['path']:v for v in read('shards.json')};assert len(files)==640
 lines=(D/'frames.sha256').read_text().splitlines();assert len(lines)==98304
 if not follow:
  frames={i:iter(lines[i*3072:(i+1)*3072]) for i in range(32)}
  for b in B:
   x,y,z=audit_width(b,files,jobs,frames)
   data.update(x);near.update(y);cnt.update(z)
  assert all(next(x,None) is None for x in frames.values())
 widths,ntest=recalc(data,near)
 if (D/'manifest.json').exists():
  for f,h in read('manifest.json')['sha256'].items():assert sha((D/f).read_bytes())==h,f
 print(json.dumps(dict(jobs=len(jobs),endpoints=len(lines),files=len(files),counts=cnt,half_widths=widths,enrichment_rebuilt=ntest,H_safe=0,missing=0,
   cell_rows=32*48*16*4*sum(b*b for b in B),seconds=time.monotonic()-begin-waiting),sort_keys=True))
if __name__=='__main__':main()
