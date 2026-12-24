"""Seal all raw packet bytes and build provenance before any reporting."""
from verify_stage1 import *
os.chdir(ROOT)
start=time.monotonic()
counts,_,_=audit()
assert counts['jobs']==272 and counts['boards']==1088 and counts['ports']==6528
out={'verified':True,'checked':counts['ports'],'audit_seconds':time.monotonic()-start}
with (P/'validation.json').open('w') as f:json.dump(out,f)
files=[P/name for name in ('preflight.json','manifest.json','validation.json','start.txt')]+list(P.glob('runs-*.bin'))
files+=[ROOT/'src'/n for n in ['s1_seal.py','s1_run.py','s1_r.inc','s1_worker.c','s1_format.py','verify_stage1.py']]
with (P/'raw.sha256').open('x') as f:
    for p in sorted(files):f.write(digest(p)+'  '+str(p.relative_to(ROOT))+'\n')
check_list('stage1/raw.sha256')
print('sealed',digest(P/'raw.sha256'))
