"""Collapse temporary C captures into independent condition-width shards, ordered r/input/reader."""
from launch import *
from export51 import rejudge,ah
import ctypes as ct,math,functools
def compile_lib():
 subprocess.run(['cc',*FLAGS,'-dynamiclib',P/'exposure.c',P/'prefix.c',P/'stats.c','-o',P/'reduction.dylib'],check=True,
  env=dict(os.environ,TMPDIR=str(C),CLANG_MODULE_CACHE_PATH=str(C/'clang')))
@functools.lru_cache(None)
def lib():
 z=ct.CDLL(str(P/'reduction.dylib'))
 for fn in ['expand','prefix','sums','ci','ratio','diff','update','radius']:getattr(z,fn).restype=None
 return z
def unpack(b,r,i):
 rs=seed(b,r);raw=gzip.decompress((C/f'{b}_{r}_{i}.gz').read_bytes())
 meta=read(C/f'{b}_{r}.json')[i];assert meta[0]==i and sha(raw)==meta[-1]
 n=struct.unpack_from('<I',raw)[0]
 job=parse(('2',i,b,r,rs,0,25,0,0),raw[4:n+4]);data=raw[n+4:]
 assert [job['A'],job['F'],job['events']]==meta[3:6]
 return job,data,meta
def prefix(b,r):
 endpoints=[];stops=[]
 for i in range(32):
  job,_,row=unpack(b,r,i)
  z=[v for u in job['rows'] for v in u['runs']]
  endpoints.extend((v['E'],v['A'],v['F']) for v in z)
  stops.append([(v['E'],v['A'],v['F'],v['K'],v['why'],v['clock'],v['board'],v['edges']) if v['A']<300*14*b*b or (v['A']==300*14*b*b and v['edges'] and v['edges'][-1][12]==0) else None for v in z])
  if i in range(21,31):
   assert stops[0]==stops[-1]
   if row[2]:assert row[1]==job['events'] and None not in stops[-1]
 e,a,f=min(endpoints)
 out=ct.create_string_buffer(32);counts=(ct.c_int*2)()
 lib().prefix(b,ct.c_uint64(seed(b,r)),e,out,counts)
 assert list(counts)==[a,f]
 return dict(A=a,F=f,E=e,sha256=out.raw.hex())
def phys(b,i):
 l,u=divmod(i//b,b);return (b-1-u if l%2 else u)*b+i%b
@functools.lru_cache(None)
def mask(b,name):
 h=b//2
 g={0:[(h,h)],1:list(itertools.product([h-1,h],repeat=2)),2:[(0,y) for y in range(b)],3:[(x,y) for x in range(b) for y in range(b) if not x or y in (0,b-1)]}[shapes.index(name)]
 return [min(2,min(max(abs(x-u),abs(y-v)) for u,v in g)) for x in range(b) for y in range(b)]
def support(e,b,j):
 a,f,z,q,l,r,x,y,v,raw,serial,expect,kind,target,changes=e
 layer=(0,7,3,10)[(j%2)*2+z];p=layer*b*b
 coords=[phys(b,p+k) for k in range(b)]
 changed=sorted({phys(b,i) for i,before,after in changes if p<=i<p+b and before!=after})
 who=phys(b,target if kind==0 else target//12)
 words=struct.unpack('<%dH'%b,bytes.fromhex(raw))
 if j>=2:
  d,t=divmod(v,2);code=9*q+194*d+784*t+3072*(d^t)
  votes=[c for c,w in zip(coords,words) if w==code];assert len(votes)==l
 else:
  votes=[[[],[]],[[],[]]]
  for c,w in zip(coords,words):
   for k in (0,1):
    u=w>>(3*k)
    if u&5==q:votes[k][u//2%2].append(c)
 return dict(initiator=who,changed=changed,votes=votes)
def phases(v,b):
 a=v['A'];D=14*b*b
 # a flip with A=tD occurs after the tD service.
 flip=v['why']!='timeout' and v['edges'] and v['edges'][-1][12]==1
 return sum(a>k*D or (a==k*D and bool(flip)) for k in [300,600])
def expand(b,n,v,data,shape):
 size=b*b*4*56;dst=ct.create_string_buffer(size);sums=(ct.c_uint32*216)();ts=(ct.c_double*4)()
 lib().expand(b,n,v['A'],v['F'],ct.c_double(float.fromhex(v['clock'])),data,dst,sums,ts)
 labels=shapes if shape=='uniform' else [] if shape=='H1' else [shape]
 cols=[(0,b*b,'board')]
 for label in labels:
  ng=mask(b,label).count(0);i=shapes.index(label)
  cols.extend([(2*i+1,ng,label),(2*i+2,b*b-ng,'!'+label)])
 agg={}
 for index,m,name in cols:
  array=[]
  for t in range(4):
   i=6*(t*9+index);f,a,ch,pa,zero,gap=sums[i:i+6];dt=ts[t]
   array.append([f,a,ch,pa,zero,gap,f/(168*m*dt) if dt else None,a/(14*m*dt) if dt else None,1e6*f/(12*a) if a and dt else None])
  agg[name]=array
 return dst.raw,list(ts),agg
def write_shard(b,i,pr):
 name,w,s=design[i];suffix=f'{i:02d}-{b:02d}';columns=('env','runs','edges','boards','slow')
 paths={k:f"{k}/{suffix}."+('bin' if k in ('slow','boards') else 'jsonl')+'.gz' for k in columns}
 buf={k:bytearray() for k in columns};rows=collections.Counter();frames=[]
 def add(k,x):
  if not isinstance(x,bytes):x=enc(x)
  off=len(buf[k]);buf[k].extend(x);rows[k]+=1
  return [paths[k],off,len(x)]
 for r in range(48):
  job,data,meta=unpack(b,r,i);d=14*b*b
  common=dict(batch='2',condition=i,j=0,B=b,r=r,seed=seed(b,r),block_id=str(seed(b,r)),p_ppm=110000,cap=25)
  state=struct.unpack_from('<6Q',data,d*12);bits=data[12*d+48:]
  alias=sha(data[4*d:12*d]+data[:4*d]) if i else None
  assert alias==ah(b,job['weights'])
  if not i:job['weights']=[1.]*b**2
  env={k:v for k,v in job.items() if k!='rows'}
  env.update(common)
  env.update(layout=name,s=s,window=w,alias_hash=alias,injK=[],lock_by_input=[],seconds=meta[6],saved_events=meta[1],inherited=bool(meta[2]),prefix=pr[r],rng_end=state)
  add('env',env)
  for u,x in enumerate(job['rows']):
   for j,v in enumerate(x['runs']):
    rejudge(v,b,j,u)
    assert v['E']==v['A']+v['F'] and v['eff']==v['F'] and v['bursts']==0 and v['why']!='H_safe'
    key=dict(**common,input=x['input'],reader=READ[j]);fault=None
    h=hashlib.sha256()
    for k,e in enumerate(v['edges']):
     event=[e[10],*e[:10]];h.update(enc(event))
     changed=support(e,b,j)
     item=dict(**key,index=k,event=event,expect=e[11],kind=e[12],target=e[13],changes=e[14],**changed)
     add('edges',item)
     if k==len(v['edges'])-1 and v['why'] in ('order','data','tie'):fault=item
    if v['why']=='timeout':fault=dict(kind='timeout',changed=[],initiator=None,votes=[])
    board=bytes.fromhex(v['board']);info=add('boards',board)
    cells,dt,agg=expand(b,4*u+j,v,bits,name)
    cellref=add('slow',cells)
    ph=phases(v,b);delta=int(v['why']!='KCAP')
    run=dict(**key,A=v['A'],F=v['F'],E=v['E'],K=v['K'],why=v['why'],T=v['A']/d,clock_hex=v['clock'],clock=float.fromhex(v['clock']),delta=delta,L=v['K']+delta,
      effective_flips=v['eff'],bursts=0,stop_stage='timeout' if v['why']=='timeout' else 'observe',at_inject=None,last_correct=v['last'],
      edge_count=len(v['edges']),edges_sha=h.hexdigest(),board_ref=info,board_sha=sha(board),cell_ref=cellref,dt=dt,totals=agg,phase=ph,
      first_error=fault)
    add('runs',run)
    frames.append(' '.join(map(str,[f"2_{i}_{b}_{r}_{x['input']}",READ[j],len(v['edges']),v['A'],v['F'],v['K'],v['why'],sha(board),h.hexdigest()])))
 assert len(frames)==768
 (C/f'{suffix}.frames').write_text('\n'.join(frames)+'\n')
 files=[]
 for k in columns:
  path=P/paths[k];path.parent.mkdir(exist_ok=True)
  raw=buf[k];blob=gzip.compress(raw,compresslevel=2,mtime=0)
  assert len(blob)<=64*1024**2
  path.write_bytes(blob)
  files.append(dict(path=paths[k],bytes=len(blob),raw_bytes=len(raw),sha256=sha(blob),raw_sha256=sha(raw),rows=rows[k]))
 return files
def export_width(b):
 pr=[prefix(b,r) for r in range(48)]
 files=[]
 for i in range(32):
  files.extend(write_shard(b,i,pr))
  if i%4==3:print(now(),b,i+1,flush=True)
 put(C/f'export{b}.json',files)
def main():
 assert read(P/'gate_b3.json')['passed']
 import argparse
 opt=argparse.ArgumentParser();opt.add_argument('--wait',type=int)
 arg=opt.parse_args()
 compile_lib()
 for b in reversed(SS):
  if (C/f'export{b}.json').exists():continue
  while not all((C/f'{b}_{r}.json').exists() for r in range(48)):
   if not arg.wait:raise RuntimeError('width incomplete')
   os.kill(arg.wait,0);time.sleep(8)
  export_width(b)
 files=sorted([z for b in SS for z in read(C/f'export{b}.json')],key=lambda z:z['path'])
 (P/'frames.sha256').write_bytes(b''.join(f.read_bytes() for f in sorted(C.glob('*.frames'))))
 lock('shards.json',files)
if __name__=='__main__':main()
