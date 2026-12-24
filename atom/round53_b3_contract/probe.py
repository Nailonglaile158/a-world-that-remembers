"""Exploration only. Reuse the read-only 5320 driver with two literal changes to its control path."""
import csv,os,sys,subprocess,hashlib,tempfile,io
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent
base=root.parent/'round53_2b_smoke'
sys.path.insert(0,str(base/'src'))
from records import parse,PORT,sha
assert __debug__
include=['src/atom.c','src/atom.h','src/records.py','src/worker.c','build/balls.inc','build/r.c']
sums={s.split('  ',1)[1]:s[:64] for s in (base/'SHA256SUMS.txt').read_text().splitlines()}
for s in include:assert sha((base/s).read_bytes())==sums[s]
assert sums['src/atom.c']=='0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d'
src=(base/'src/worker.c').read_text()
def patch(a,b):
    global src
    assert src.count(a)==1
    src=src.replace(a,b)
patch('==5320 &&','==5335 &&')
# arm 3 is just a label. It always takes the single-parent branch, even at NAND.
patch('if(j->neg&&!l->gate)', 'if(j->neg&&(!l->gate||j->arm==3))')
patch('if(hold)next=old;', '''if(hold)next=old;
            else if(l->gate){
                assert(j->arm==3&&j->neg==1&&decode_b(p)<24);
                int z=decode_b(p)&7, a=(z>>1)&1;
                next=L[((z^4)&4)+2*(1-a*(z&1))+a];
            }''')
def run(arg):
    b,r=arg
    seed=5335000000000+10000*b+10*r
    raw=subprocess.check_output([exe,str(b),'8',str(seed),'4','3'])
    rows=[]; jobs=[]
    for arm,label in [(4,'NegB'),(3,'NegB0')]:
        size=int.from_bytes(raw[:4],'little')
        j=parse(raw[4:size+4]);raw=raw[4+size:];jobs.append(j)
        assert j.key==(seed,b,8,arm)
        for u,q in enumerate(j.boards):
            if arm==3:assert q.full.v['NACT']==q.full.v['AOK']
            for p,s in zip(PORT,q.scores):
                assert s.why!='H_safe'
                n=s.n-(s.why in ('order','data','tie'))
                assert s.K==n//2-(n>0 and n%2==0)
                rows.append([b,r,seed,label,format(u,'02b'),p,s.K,s.why,s.n,s.e,s.a,s.f,sha(s.raw)])
    assert not raw and jobs[0].group==jobs[1].group
    assert all(x.shared==y.shared for x,y in zip(jobs[0].boards,jobs[1].boards))
    return rows
with tempfile.TemporaryDirectory(dir=root) as t:
    os.environ.update(TMPDIR=t,CLANG_MODULE_CACHE_PATH=t+'/modules')
    exe=t+'/probe'
    subprocess.run(['clang','-O3','-std=c99','-fno-math-errno','-ffp-contract=off','-I'+str(base/'src'),'-I'+str(base/'build'),base/'src/atom.c',base/'build/r.c','-x','c','-','-o',exe],input=src.encode(),check=True)
    buf=io.StringIO();out=csv.writer(buf,lineterminator='\n')
    out.writerow('B r seed control input port K stop edges events A F terminal_sha256'.split())
    with ThreadPoolExecutor(4) as pool:
        for rows in pool.map(run,[(b,r) for b in (6,10,14,18) for r in range(12)]):out.writerows(rows)
    path=root/'probe.csv'
    if path.exists():assert path.read_bytes()==buf.getvalue().encode()
    else:path.write_bytes(buf.getvalue().encode())
    print('checked 48 paired blocks')
