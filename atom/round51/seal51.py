from tables51 import *
from build51 import *
def sourcefiles():
 return sorted([p for p in Path('.').iterdir() if p.suffix in ('.py','.c')])
def artifacts():
 return sorted(p for p in BATCH.rglob('*') if p.is_file() and p.name!='manifest.json')
def keep_receipt():
 info=engine_id()
 assert info==read(BATCH/'build.json')
 assert read(BATCH/'gate3.json')['passed']
 jobs=[];cost={};logs=[]
 for g in GROUPS:
  r=read(BATCH/f'{g}.json')
  assert r['jobs']==len(list(tasks(g))) and r['passed']
  cost[g]=r
  for t in tasks(g):jobs.append(list(t))
  logs+=read(BATCH/f'files_{g}.json')['shards']
 logs+=read(BATCH/'trace/witness.json')['files']
 assert len(jobs)==2572 and len(set(tuple(t[:4]) for t in jobs))==2572
 put(BATCH/'jobs.json',dict(columns=['batch','condition','B','r','seed','model','K_cap','arm','trace_id'],jobs=jobs))
 info.update(batch=1,version='1.1',scope=['0H','2H','0N','3micro','3','4'],jobs='jobs.json',job_count=len(jobs),blocks=1545,
  rng='SplitMix64: mix(seed+k), k=0..5; PREREGISTRATION_v1.1.md B1',bootstrap='20000 environment resamples; B2 and historical 0H',
  stages=cost,shards=logs,files={str(p):digest(p) for p in artifacts()},sources={str(f):digest(f) for f in sourcefiles()},frozen=FILES,
  missing=[],restarts=[],selection='Not applicable: no 1A or 1B',full_seal=False,
  forms={'board_ref':['gzip path','uncompressed byte offset','bytes'],'edge_event':['E','A','F','side','phase','l','r','x','y','out','raw_hex_LE'],
  'kind':'0 service, 1 single bit, 4 burst. For bursts target is the first bit, all changed words are recorded.',
  'changes':'[slot,old,new], in observed order. C2 event digest uses slot order.',
  'mechanism':'cap25; parent_short <=16 service increments; recovered means first expected-word majority within D, not a score change.',
  'timing':'C timer includes worker I/O, history audits and writing working spool, excludes later export and bootstrap. A stage-wide wall time is in each env record.',
  'prefix':'pair: common_tape over minimum E of all endpoints, independently regenerated. prefix_key is a descriptor hash only.',
  'null':'nonapplicable or unobserved; no crossing before diagnostic D is censored. H_safe not treated as KCAP.'},
  clock_end=datetime.datetime.now().astimezone().isoformat(),tools={'reduce.dylib':digest('work/reduce.dylib'),'tape':digest('work/tape')})
 put(BATCH/'manifest.json',info)
def timing():
 r=read(BATCH/'manifest.json')
 tt,events,secs=report_cost()
 g1=read(BATCH/'gate1.json')
 first=(BATCH/'build.json').stat().st_mtime
 end=datetime.datetime.fromisoformat(r['clock_end']).timestamp()
 data=[p for p in BATCH.rglob('*') if p.is_file()]
 return dict(wall=end-first,events=events,seconds=secs,rate=events/secs/10000,bytes=sum(p.stat().st_size for p in data),allocated=sum(p.stat().st_blocks*512 for p in data),
  files=len(data),start=datetime.datetime.fromtimestamp(first).astimezone().isoformat(),end=r['clock_end'],gate1=g1['seconds'],gate2=read(BATCH/'gate2.json')['seconds'])
def hashes():
 files=[Path(x) for x in ('PREREGISTRATION.md','PREREGISTRATION_v1.1.md','NEXT_FOR_GEMINI_v1.md','BATCH1_REPORT.md')]
 files+=sourcefiles()+artifacts()+[BATCH/'manifest.json']
 file=Path('BATCH1_SHA256SUMS.txt')
 file.write_text(''.join(f'{digest(p)}  {p}\n' for p in sorted(files)))
 return [file]+sorted(files)
if __name__=='__main__':keep_receipt();print(timing())
