from pathlib import Path
import os,sys,hashlib,struct,json,time,subprocess,runpy
ROOT=Path(__file__).resolve().parents[2]
P=ROOT/'stage2'; H=ROOT/'agy38_host'; src=P/'src';bin2=P/'bin'
sys.path.insert(0,str(ROOT/'src'))
from s1_format import COND,PORT,WHY,ARM,MKEY,parse,sha,digest
import common
common.pin()
os.chdir(ROOT)
PLAN=ROOT.parent/'round53/plan.py'
plan=runpy.run_path(str(PLAN))
idx='f9297d7ba3ce9c46cf5f68faada8a4ce922819cbfeb0f2b902ad86fae76f8fc6'
assert digest(H/'index.csv')==idx
def jread(name):return json.loads((P/name).read_text())
def load(path):return json.loads(Path(path).read_text())
def store(p,obj):
    with Path(p).open('x') as f:
        json.dump(obj,f,ensure_ascii=False,separators=(',',':'),sort_keys=True);f.write('\n')
        f.flush();os.fsync(f.fileno())
def seal(path,items):
    with Path(path).open('x') as f:
        for s in sorted(set(str(Path(k).resolve().relative_to(ROOT)) for k in items)):
            print(digest(s),s,sep='  ',file=f)
def check(p):
    for line in Path(p).read_text().splitlines():
        h,s=line.split('  ',1);assert digest(s)==h,s
def ledger():
    jobs={}
    for g,b,l,n,_ in plan['rows']():
        for a in l.split():
            c,k=a.split('.')
            for r in range(n):
                jobs.setdefault((g,b,r),[]).append((plan['seed'](2,g,b,r),b,COND.index(c),ARM.index(k)))
    for z,l in sorted(jobs.items()):yield z,sorted(l)
def cases():
    for s in (H/'index.csv').read_text().splitlines():
        i,a,c,b,k,g,r,u,seed,cap=s.split(',')
        yield (int(seed),int(b),COND.index(c),ARM.index(k)),(int(i),int(u,2))
cases38=dict(cases())
def packets():
    for sh in jread('manifest.json')['shards']:
        f=P/sh['file']
        assert digest(f)==sh['sha256'] and f.stat().st_size==sh['bytes']<=56*2**20
        assert len(sh['index'])==sh['jobs']<=80 and sh['bytes']+len(json.dumps(sh).encode())<=64*2**20
        with f.open('rb') as stream:
            for k in sh['index']:
                assert k['offset']==stream.tell()
                buf=stream.read(k['bytes']);assert sha(buf)==k['sha256']
                j=parse(buf);assert list(j.key)==k['key'];j.size=len(buf)
                yield j
            assert not stream.read()
def oldcost():
    t=load('stage1/settlement.json')
    return t['wallIncludingDevelopment']+t['extraSealSeconds']
def elapsed():return oldcost()+time.monotonic()-jread('timer.json')['origin']
def guard(limit=7200):
    if elapsed()>=limit:raise SystemExit('Machine budget blocked')
