from run51 import *
import ctypes as ct,functools,math,array
N=20000
def build():
 compile_c(Path('reduce.c').read_bytes(),'reduce.dylib',['-dynamiclib'])
@functools.lru_cache(None)
def lib():return ct.CDLL(str(ROOT/'work/reduce.dylib'))
@functools.lru_cache(None)
def indices(batch,j,b,n=64):
 seed=int(sha(f'R51|boot|{batch}|{j}|{b}'.encode()),16)
 draw=random.Random(seed).random
 return bytes(int(n*draw()) for _ in range(N*n))
def hist_ix(label,a,b):
 seed=(760000000 if label=='S' else 761000000)+100*a+b
 draw=random.Random(seed).choices
 buf=[bytearray(),bytearray()]
 for _ in range(N):
  for row in buf:row.extend(draw(range(64),k=64))
 return seed,buf
def sums(idx,cols):
 n=len(cols[0]);m=len(cols)
 assert len(idx)==N*n and all(len(x)==n for x in cols)
 src=(ct.c_int64*(n*m))(*itertools.chain.from_iterable(cols))
 out=((ct.c_int64*N)*m)()
 lib().sumblocks(n,m,N,bytes(idx),src,out)
 return out
def sort(x):
 a=array.array('d',x)
 lib().sortd((ct.c_double*len(a)).from_buffer(a),len(a))
 return a
def ci(est,values):
 a=sort(v for v in values if v is not None);n=len(a)
 return [est,a[math.ceil(n*.025)-1],a[math.ceil(n*.975)-1]] if n>=19000 else [est,None,None]
def groupinfo(batch):
 ans=collections.defaultdict(list)
 for t in tasks(batch):
  ob=loadjob(t);b=t[2]
  ans[(t[1],b)].append([[dict(K=v['K'],act=v['A'],cap=int(v['why']=='KCAP'),why=v['why']) for v in row['runs']] for row in ob['rows']])
 return ans
def vector(rows):
 return [[sum(z[h][k] for z in env) for env in rows] for h in range(4) for k in ('K','act','cap')]
def his():
 assert read(BATCH/'0H.json')['checks']['ports']==8192 and read(BATCH/'2H.json')['checks']['ports']==128
 ref=reference(True)[1];jobs=groupinfo('0H')
 out={'summary':{},'edges':{}}
 for g in ('S','X'):
  out['summary'][g]={};out['edges'][g]={}
  for b in SS:
   data=jobs[g,b];one={}
   for j,name in enumerate(READ):
    row=[i[j] for env in data for i in env];assert len(row)==256
    cnt=collections.Counter(t['why'] for t in row)
    one[name]=dict(K=sum(t['K'] for t in row)/256,T=sum(t['act'] for t in row)/(14*b*b*256),cap=cnt['KCAP']/256,why=dict(cnt),positive=sum(t['K']>0 for t in row))
   assert one==ref['summary'][g][str(b)],(g,b,one)
   out['summary'][g][str(b)]=one
  for a,b in zip(SS,SS[1:]):
   z=f'{a}-{b}';seed,ix=hist_ix(g,a,b);ans={'seed':seed}
   L,R=vector(jobs[g,a]),vector(jobs[g,b]);left,right=sums(ix[0],L),sums(ix[1],R)
   for i in range(12):
    u,v=(14*a*a,14*b*b) if i%3==1 else (1,1)
    d=u*v*256
    vec=ci((sum(R[i])*u-sum(L[i])*v)/d,((y*u-x*v)/d for x,y in zip(left[i],right[i])))
    ans.setdefault(READ[i//3],{})[('K','T','cap')[i%3]]=vec
   assert ans==ref['edges'][g][z],(g,z,ans,ref['edges'][g][z])
   out['edges'][g][z]=ans
 put(BATCH/'historical_stats.json',out)
 put(BATCH/'gate3.json',dict(passed=True,contract=CONTRACT,comparisons=['seed','config','inject','edges, including side, phase, votes, output, raw slice, zero atomic stage','K,A,F,eff,bursts,clock,why','terminal uint16 LE','summary','bootstrap intervals'],summary_cells=32,intervals=72,stats=digest(BATCH/'historical_stats.json'),stages=[read(BATCH/(g+'.json')) for g in ('0H','2H')]))
def new():
 assert read(BATCH/'gate3.json')['passed']
 stream('0N',None)
 ref,_=reference(False)
 stream('3micro',validator(ref))
 stream('3',None)
 stream('4',validator(ref))
if __name__=='__main__':
 build()
 his()
 print('GATE 3 PASS',flush=True)
 new()
