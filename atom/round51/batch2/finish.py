"""Batch 2 numerical seal. Only in a new Batch 2 working copy with both stats files."""
from pathlib import Path
import gzip,hashlib,sys,datetime as dt,json,collections,subprocess,time,csv,xml.etree.ElementTree as xml
from publish import D,B,H,read,tables,picture
root=D.parent
M=H[2:];groups=('1A','1B')
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def now():return dt.datetime.now().astimezone().isoformat()
def save(path,obj):
 with (D/path).open('x') as stream:
  stream.write(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n')
def inventory():return sorted(p for p in D.rglob('*') if p.is_file())
def check_b1():
 assert sha(root/'BATCH1_SHA256SUMS.txt')=='136fe8a49fd9528938d74a7d04f58918e19fdd1ea612d4322a03c1170c1a7999'
 assert sha(root/'NEXT_FOR_GEMINI_b1.md')=='89d298681a6adc88aae7abd4ead8a1917d5c2e7d65f0b4bd65ab2ebc66ce5f92'
 for line in (root/'BATCH1_SHA256SUMS.txt').read_text().splitlines():
  h,f=line.split('  ',1);assert sha(root/f)==h
def fmt(v,n=4):return 'NA' if v is None else f'{v:.{n}f}'
def cv(v,n=4):return fmt(v[0],n)+' ['+fmt(v[1],n)+', '+fmt(v[2],n)+']'
def table(cols,rows):
 def line(r):return '| '+' | '.join(map(str,r))+' |'
 return '\n'.join([line(cols),line(['---']*len(cols))]+[line(r) for r in rows])
def duration(s):return str(dt.timedelta(seconds=round(s)))
def brackets(c):
 return '；'.join(f"[{x['left']}, {x['right']}] "+('正→负' if x['direction'][0]>0 else '负→正') for x in c['brackets']) or '未定位'
def seal():
 assert __debug__ and sys.version_info[:3]==(3,9,6) and Path.cwd()==root
 assert not (D/'manifest.json').exists()
 check_b1()
 gate=read('gate_b2.json');sel=read('selection.json')
 stages={g:read(g+'/stage.json') for g in groups}
 stats={g:read(g+'/stats.json') for g in groups}
 a,b=stages.values()
 assert gate['end']<=a['start']<=a['end']<=sel['sealed_at']<=b['start']<=b['end']
 assert len(a['jobs'])==960 and len(b['jobs'])==128*len(sel['selected'])
 assert b['grid']==sel['selected']
 tables(stats);picture(stats);xml.parse(D/'phase.svg')
 for group,st in stages.items():
  with (D/group/'frames.sha256').open('w') as out:
   for ppm in st['grid']:
    with gzip.open(D/group/'runs'/f'{ppm:06d}.jsonl.gz') as f:
     for line in f:
      v=json.loads(line)
      key='_'.join(str(v[k]) for k in ('batch','condition','j','B','r','input'))
      print(key,*(v[k] for k in ('reader','edge_count','A','F','K','why','board_sha','edges_sha')),file=out)
 counts={}
 for k,n in [('endpoints',80),('levels',16),('edges',12),('survival',400),('fits',8),('grades',1)]:
  with (D/(k+'.csv')).open() as f:counts[k]=sum(1 for _ in csv.DictReader(f))
  assert counts[k]==n*(len(sel['coarse'])+len(sel['selected']))
 if not (D/'audit.json').exists():
  print('Starting independent offline audit',now(),flush=True)
  start=now();tic=time.monotonic()
  result=subprocess.run([sys.executable,'-B',D/'audit_readonly.py'],stdout=subprocess.PIPE,check=True)
  audit=dict(start=start,end=now(),seconds=time.monotonic()-tic,script=sha(D/'audit_readonly.py'),checks=json.loads(result.stdout))
  save('audit.json',audit)
 audit=read('audit.json')
 assert audit['script']==sha(D/'audit_readonly.py') and audit['checks']['selected']==b['grid']
 for g in groups:assert audit['checks'][g]['jobs']==len(stages[g]['jobs'])
 print('Verified',audit['checks'],flush=True)
 events=a['events']+b['events'];seconds=a['seconds']+b['seconds'];jobs=len(a['jobs'])+len(b['jobs'])
 wall=(dt.datetime.fromisoformat(audit['end'])-dt.datetime.fromisoformat(gate['start'])).total_seconds()
 files=a['files']+b['files'];assert all(z['bytes']<=67108864 for z in files)
 assert not any('cache' in str(p.relative_to(D)) for p in inventory())
 check_b1()
 m=dict(version='Round 51 / Batch 2 / v1.1',stages=groups,build=gate['build'],gate='gate_b2.json',
  baseline_sums=sha(root/'BATCH1_SHA256SUMS.txt'),previous_handover=sha(root/'NEXT_FOR_GEMINI_b1.md'),
  inputs={p:sha(root/p) for p in ('PREREGISTRATION_v1.1.md','build51.py','run51.py','export51.py')},
  schedule='S only, atomic observations, cap 25; 4 inputs x 4 readers per environment, B=6,10,14,18',
  seed='5100000000000+10000000000*m+1000000*(p_ppm//1000)+10000*B+10*r; m=1/2 for 1A/1B; block_id=str(seed); k=0..5',
  exact_selection=sel,selection_sha256=sha(D/'selection.json'),prefix_bytes=3797,readers=H,
  block_bootstrap='R51|boot|stage|p_ppm//1000|B decimal; SHA-256 big-endian, Python random.Random, int(n*random()), 20000 x n; index hashes in stats.json',
  index={g:dict(path=g+'/stage.json',jobs=len(stages[g]['jobs']),grid=stages[g]['grid'],n=stages[g]['n'],stats=g+'/stats.json',
    events=stages[g]['events'],seconds=stages[g]['seconds'],statistics_seconds=stats[g]['seconds'],
    start=stages[g]['start'],end=stages[g]['end']) for g in groups},
  jobs_schema=a['job_columns'],task_lists=['1A/stage.json#jobs','1B/stage.json#jobs'],shards=files,
  n_jobs=jobs,events=events,pool_seconds=seconds,pool_events_per_second=events/seconds,
  start=gate['start'],end=audit['end'],wall_seconds=wall,wall_scope='gate through independent audit; excludes report and final checksums',
  csv_rows=counts,missing=[],restarts=[],offline_check_log=['First offline check at 16:38:27 local stopped on checker variable shadowing (negative shift at 1B 110000). Renamed reader index, reran offline checks from all archived shards. No trajectory or statistical changes.'],H_safe=0,audit=audit,
  nulls='env S: no lock or slow configuration; statistical null: empty risk set, undefined fit, or fewer than 19000 valid draws. See valid counts and reasons.',
  hashes_relative_to='batch2/',sha256={p.relative_to(D).as_posix():sha(p) for p in inventory()})
 save('manifest.json',m)
 return m
if __name__=='__main__':seal()

