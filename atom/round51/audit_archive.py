"""Offline independent checks using only delivered JSONL/TSV files and Python 3.9 stdlib.
Run /usr/bin/python3 -B audit_archive.py 0 3 4 after the corresponding exports."""
from pathlib import Path
import gzip,json,random,hashlib,itertools,sys,collections,struct
root=Path(__file__).resolve().parent/'batch1'
def read(name):return json.loads((root/name).read_bytes())
def stream(folder,stage):
 for f in sorted((root/folder).glob(stage+'-*.jsonl.gz')):
  with gzip.open(f,'rb') as g:
   for line in g:yield json.loads(line)
def seed(batch,j,B):return int.from_bytes(hashlib.sha256(f'R51|boot|{batch}|{j}|{B}'.encode()).digest(),'big')
def matrix(stage):
 d=collections.defaultdict(lambda:[0]*64)
 for x in stream('runs',stage):
  if x['reader'].endswith('m'):
   d[x['condition'],x['reader'],x['B']][x['r']]+=x['K']
 return d
def packed(data,batch,j,b,cols):
 # Each base-2^16 field holds the sum of four integers over 64 environments (<=6400).
 code=[sum(data[c,p,b][r]<<(16*k) for k,(c,p) in enumerate(cols)) for r in range(64)]
 choice=random.Random(seed(batch,j,b)).choices
 for i in range(20000):
  n=sum(choice(code,k=64))
  yield [(n>>(16*k))&65535 for k in range(len(cols))]
def test(family,draws):
 err=[0]*20000
 for x,col in zip(family,draws):
  v=x['ci'][0]*256
  for j,n in enumerate(col):err[j]=max(err[j],abs(n-v))
  s=sorted(col)
  assert x['ci'][1:]==[s[499]/256,s[19499]/256]
 radius=sorted(err)[18999]/256
 for x in family:assert x['sim'][1:]==[x['ci'][0]-radius,x['ci'][0]+radius]
 return radius
def test0():
 d=matrix('0N');out=read('comparison0.json')
 family=[x for x in out['edges'] if 'sim' in x]
 assert len(family)==12
 vals={};cols=[]
 for j,c in enumerate(('S','X')):
  for b in (6,10,14,18):
   vals[c,b]=list(zip(*packed(d,'0N',j,b,[(c,'P2m'),(c,'P3m')])))
 for x in family:
  c=x['group'];p=x['reader'];a,b=x['edge'];k=int(p=='P3m')
  assert x['ci'][0]==(sum(d[c,p,b])-sum(d[c,p,a]))/256
  cols.append([r-l for l,r in zip(vals[c,a][k],vals[c,b][k])])
 return {'family':len(family),'radius':test(family,cols),'lower_positive':sum(x['sim'][1]>0 for x in family)}
def test3():
 d=matrix('3');out=read('factor/effects.json')
 family=[x for x in out['rows'] if 'sim' in x]
 assert len(family)==40
 coeff=dict(C=[1,0,0,0],I=[0,1,0,0],E=[0,0,1,0],IE=[0,0,0,1],L_I=[1,-1,0,0],L_E=[1,0,-1,0],L_IE=[1,0,0,-1],Gamma=[-1,1,1,-1])
 coeff['I-IE']=[0,1,0,-1];coeff['E-IE']=[0,0,1,-1]
 arms=['Ctrl','I','E','IE']
 vals={};cols=[]
 for b in (14,18):
  for p in ('P2m','P3m'):
   vals[p,b]=list(packed(d,'3',0,b,[(c,p) for c in arms]))
 for x in family:
  co=coeff[x['metric']];p=x['reader'];b=x['B']
  assert x['ci'][0]==sum(t*sum(d[c,p,b]) for t,c in zip(co,arms))/256
  cols.append([sum(t*u for t,u in zip(co,v)) for v in vals[p,b]])
 return {'family':40,'radius':test(family,cols)}
def test4():
 a=read('trace/witness.json');end=0
 for i,part in enumerate(a['files']):
  raw=gzip.decompress((root.parent/part['path']).read_bytes())
  ptr=A=F=0;w=bytearray(9072);checks=0;den=0
  full=hashlib.sha256()
  for ix in a['checkpoints']:
   while A+F<ix['E']:
    t,n=struct.unpack_from('<HH',raw,ptr);ptr+=4
    if t<4536:A+=1
    else:F+=1
    for _ in range(n):
     site,old,new=struct.unpack_from('<HHH',raw,ptr);ptr+=6
     assert struct.unpack_from('<H',w,site*2)[0]==old
     struct.pack_into('<H',w,site*2,new)
   assert (A,F)==(ix['A'],ix['F'])
   assert hashlib.sha256(w).hexdigest()==ix['hashes'][i]
   checks+=1
  assert ptr==len(raw) and checks==6
  end+=checks
 tally=collections.Counter()
 for stage in ('3','4'):
  for z in stream('mechanism',stage):
   t=z['why']
   if t=='data':
    w=z['w'];k=z['B']//2
    assert z['pre'].count(w)<=k<z['post'].count(w)
    parent=z['undo'].count(w)<=k
    short=z['lost'] is not None and z['lost']['A']-z['A']<=16
    assert parent==z['parent']
    assert (parent and short)==(z['category']=='parent_short')
   tally[z['condition'],z['reader'],z['category']]+=1
 for row in read('mechanism/summary.json')['results']:
  if row['set']=='all' and row['B']==0:
   for k in ('parent_short','parent_other','order','timeout','residue','flip','child_mixed'):
    assert row['counts'][k]==tally[row['condition'],row['reader'],k]
 return {'checkpoint_boards':end,'classified':sum(tally.values())}
if __name__=='__main__':
 assert __debug__
 for name in sys.argv[1:]:
  print(name,{'0':test0,'3':test3,'4':test4}[name](),flush=True)
