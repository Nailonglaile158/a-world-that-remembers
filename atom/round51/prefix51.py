"""Independently hash the longest input prefix common to every scored endpoint of a paired block."""
from micro51 import *
def paired(group):
 if group=='4':
  hist=reference(False)[0]
  for b in SS:
   for r in range(64):
    entries=[hist[g,b,r] for g in ('S','M2')]
    stops=[(v['act']+v['attempts'],v['act'],v['attempts']) for item in entries for row in item['rows'] for v in row['runs']]
    yield b,entries[0]['seed'],min(stops)
 else:
  for b in (SS if group=='3' else [18]):
   for r in range(64 if group=='3' else 1):
    ts=[t for t in tasks(group) if t[2:4]==(b,r)]
    assert len(set(t[4] for t in ts))==1 and len(ts)==4
    entries=[loadjob(t) for t in ts]
    assert all((x['cell'],x['word'],x['holes'])==(entries[0]['cell'],entries[0]['word'],entries[0]['holes']) for x in entries)
    stops=[(v['E'],v['A'],v['F']) for item in entries for row in item['rows'] for v in row['runs']]
    yield b,ts[0][4],min(stops)
def process(group):
 start=time.monotonic();out={}
 for b,seed,(e,a,f) in paired(group):
  z=tape(b,seed,e)
  assert z['A']==a and z['F']==f and a+f==e
  out[str(seed)]={'E':e,'A':a,'F':f,'sha256':z['prefix']}
  if len(out)%64==0:print(group,b,len(out),time.monotonic()-start,flush=True)
 put(BATCH/f'prefix_{group}.json',dict(seconds=time.monotonic()-start,blocks=out))
if __name__=='__main__':
 check()
 for group in sys.argv[1:]:process(group)
