"""One mechanical release of the confirmation grid. Only sealed coarse files are read."""
from launch import D,save,load,C,B,PORTS,sha,digest,enc,now,base,CONTRACT
import collections,json,gzip
def calculate():
 info=load('1A/stage.json');tab=load('1A/table.json')
 assert info['grid']==C and info['n']==24 and len(info['jobs'])==960
 assert info['table_sha']==digest(D/'1A/table.json') and len(tab)==800
 observed={}
 for item in info['files']:
  f=D/item['path'];assert digest(f)==item['sha256']
  buf=gzip.decompress(f.read_bytes());assert sha(buf)==item['raw_sha256']
  if '/runs/' not in item['path']:continue
  for line in buf.splitlines():
   z=json.loads(line)
   k=(z['p_ppm'],z['B'],z['r'],z['reader'],z['input'])
   assert k not in observed and z['why']!='H_safe'
   observed[k]=z['K']
 assert len(observed)==15360
 rows={(x['p'],x['B'],x['reader']):x for x in tab if x['input']=='all'}
 for (p,b,h),x in rows.items():
  assert x['N']==96 and x['K']==sum(observed[p,b,r,h,u] for r in range(24) for u in base.IN)
 assert len(rows)==160
 intervals=[];points={110000};signals=[]
 def add(h,a,b,left,right,kind,values):
  intervals.append(dict(reader=h,width=[a,b],p=[left,right],kind=kind,integer_values=values))
  points.update(range(left,right+1,5000))
 for h in PORTS:
  for a,b in zip(B,B[1:]):
   v=[rows[p,b,h]['K']-rows[p,a,h]['K'] for p in C]
   signals.append(dict(reader=h,width=[a,b],delta_K_times_96=v))
   for i,(x,y) in enumerate(zip(v,v[1:])):
    if x*y<0 or (x==0)!=(y==0):
     add(h,a,b,C[i],C[i+1],'opposite' if x*y<0 else 'one_zero',[x,y])
   idx=[i for i,k in enumerate(v) if k]
   for l,r in zip(idx,idx[1:]):
    if r>l+1 and v[l]*v[r]<0:add(h,a,b,C[l],C[r],'zero_platform',v[l:r+1])
 coverage={}
 for h in PORTS[2:]:
  v=[rows[p,18,h]['K'] for p in C]
  for i,(x,y) in enumerate(zip(v,v[1:])):
   if (x>96)!=(y>96):add(h,18,18,C[i],C[i+1],'mean_K_at_one',[x,y])
  l=rows[30000,18,h]['KCAP']
  coverage[h]=dict(low_cap_count=l,low_ok=l*10>=9*96,high_K_sum=v[-1],high_ok=v[-1]<=96)
 grid=sorted(points)
 assert 110000 in grid and len(grid)<=37 and all(30000<=p<=210000 and p%5000==0 for p in grid)
 return dict(contract=CONTRACT,coarse=C,n_jobs=960,denominator=96,signals=signals,reasons=intervals,
  fixed_points=[110000],selection_readers=list(PORTS),threshold_readers=list(PORTS[2:]),coverage=coverage,selected=grid,
  table_sha256=info['table_sha'],coarse_manifest_sha256=digest(D/'1A/stage.json'),selected_sha256=sha(enc(grid)),
  selected_serialization='sorted integer array, compact JSON + LF',coarse_table='1A/table.json',coarse_totals=list(rows.values()))
def seal():
 import os
 obj=calculate()
 obj.update(sealed_at=now(),script_sha256=digest(__file__))
 save('selection.json',obj,True)
 path=D/'selection.sha256'
 with path.open('x') as f:
  f.write(digest(D/'selection.json')+'  selection.json\n');f.flush();os.fsync(f.fileno())
 path.chmod(0o444)
 print('selection locked',obj['selected'],obj['coverage'],flush=True)
 return obj['selected']
