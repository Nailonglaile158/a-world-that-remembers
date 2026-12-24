from s1_format import *
import time,subprocess
start=time.monotonic()
def role(name):
    subprocess.run([sys.executable,'-B','src/custody.py',name],check=True)
role('export')
with (P/'anonymous.json').open('rb') as f,(P/'blind.json').open('xb') as g:
    subprocess.run([sys.executable,'-I','-B','src/blind.py'],stdin=f,stdout=g,check=True)
    g.flush();os.fsync(g.fileno())
result=jread('blind.json')
assert len(result['rows'])==408 and len(result['contrasts'])==408*67
with (P/'blind.sha256').open('x') as f:
    for p in sorted([*P.iterdir(),ROOT/'src/witness.c',ROOT/'src/witness.py',ROOT/'src/verify_r53_s1.py',ROOT/'src/lockblind.py']):
        if p.name!='blind.sha256':print(digest(p),str(p.relative_to(ROOT)),sep='  ',file=f)
    f.flush();os.fsync(f.fileno())
role('unlock')
with (P/'blind_time.json').open('x') as f:json.dump(dict(seconds=time.monotonic()-start),f)
print('Blind seal and single opening OK')
