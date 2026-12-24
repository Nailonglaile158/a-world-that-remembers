"""Read exported shards, independent of the engine's temporary spool."""
from run51 import *
import math
GROUPS=['0H','0N','2H','3micro','3','4']
def shardcheck(group):
 manifest=read(BATCH/f'files_{group}.json')
 seen=collections.defaultdict(list)
 for x in manifest['shards']:
  p=Path(x['path'])
  assert p.stat().st_size==x['bytes']<=64*1024**2 and digest(p)==x['sha256']
  raw=gzip.decompress(p.read_bytes())
  assert sha(raw)==x['raw_sha256'] and len(raw)==x['raw_size']
  if '.jsonl.' in p.name:assert raw.count(b'\n')==x['rows']
  seen[p.parent.name].append(p)
 def entries(t):
  for p in seen[t]:
   with gzip.open(p,'rb') as f:
    for row in f:yield json.loads(row)
 envs=list(entries('env'))
 jobs=list(tasks(group))
 assert len(envs)==len(jobs)
 runs=iter(entries('runs'));edges=iter(entries('edges'));mechanism=iter(entries('mechanism'))
 checked=collections.Counter()
 boards={str(p):gzip.decompress(p.read_bytes()) for p in seen['boards']}
 for env,t in zip(envs,jobs):
  assert [env[k] for k in ('batch','condition','B','r','seed')]==list(t[:5])
  for u,i in enumerate(IN):
   for j,r in enumerate(READ):
    v=next(runs);k0=('batch','condition','B','r','seed','input','reader')
    fk=[*t[:5],i,r]
    assert [v[k] for k in k0]==fk
    p,a,n=v['board_ref']
    assert sha(boards[p][a:a+n])==v['board_sha'] and n==28*t[2]**2
    h=hashlib.sha256();previous=0;count=0
    for index in range(v['edge_count']):
     z=next(edges)
     assert z['index']==index and [z[k] for k in k0]==fk
     e=z['event'];h.update(enc(e))
     assert previous<=e[0]<=v['E'] and e[1]<=v['A'] and e[2]<=v['F']
     previous=e[0];checked['edges']+=1
     if index==50:assert v['cap_view']['E']==e[0]
    assert h.hexdigest()==v['edges_sha']
    if group in ('3','3micro','4') and j>=2:
     m=next(mechanism);assert [m[k] for k in k0]==fk and m['why']==v['cap_view']['why']
     if m['why']=='data':
      assert m['parent']==(m['undo'].count(m['w'])<=t[2]//2 and m['trigger'][0]==0 and bool(m['parent_ids']))
      assert m['post'].count(m['w'])>t[2]//2 and m['pre'].count(m['w'])<=t[2]//2
      if m['source']=='unexplained':checked['unexplained']+=1
     checked['diagnoses']+=1
    checked[v['why']]+=1;checked['ports']+=1
 assert next(runs,None)==next(edges,None)==next(mechanism,None)==None
 print(group,dict(checked),flush=True)
 return checked
def verify_seeds():
 reserved=set()
 def insert(seed):
  for j in range(6):
   assert seed+j not in reserved
   reserved.add(seed+j)
 for g in GROUPS:
  for seed in sorted(set(t[4] for t in tasks(g))):insert(seed)
 here=len(reserved)//6
 for b in SS:
  for m,points,n in ((1,range(30,211,20),24),(2,range(30,211,5),32),(3,[0],48)):
   for j in points:
    for r in range(n):insert(5100000000000+10**10*m+10**6*j+10000*b+10*r)
 assert len(reserved)==44598
 return here
def validate_trace():
 q=read(BATCH/'trace/witness.json')
 for x in q['files']:
  p=Path(x['path']);raw=gzip.decompress(p.read_bytes())
  assert p.stat().st_size<=64*1024**2 and sha(raw)==x['raw_sha256'] and digest(p)==x['sha256']
 assert len(q['checkpoints'])==6
def verify_all():
 check();cnt=verify_seeds();start=time.monotonic()
 logs={g:shardcheck(g) for g in GROUPS}
 assert sum(a['ports'] for a in logs.values())==2572*16
 validate_trace()
 assert len(read(BATCH/'factor/effects.json')['rows'])==320
 assert len(read(BATCH/'comparison0.json')['edges'])==72
 assert len(read(BATCH/'mechanism/summary.json')['results'])==80
 put(BATCH/'verification.json',dict(stages=logs,seconds=time.monotonic()-start,base_seeds=cnt,reserved=44598))
if __name__=='__main__':
 if len(sys.argv)==1:verify_all()
 else:
  print(verify_seeds())
  for g in sys.argv[1:]:shardcheck(g)
