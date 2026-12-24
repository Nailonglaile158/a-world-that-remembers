"""New, held-out seeds. Only a diagnostic; original any-K veto remains binding.
Fix prospective alternative: per-environment maximum across m,d and four inputs >=3.
B=6, 128 NegB and 8 S environments, paired R and B3. S and NegB share first 8 tapes.
"""
import run as r
from pathlib import Path
import time,json
def seed(group,b,c,i):return 5320400060000+10*i
if __name__=='__main__':
    group='validation';t=time.monotonic()
    r.key=seed
    (r.P/group).mkdir(exist_ok=True)
    with r.ThreadPoolExecutor(7) as pool:
        rows=list(pool.map(lambda job:r.one(group,job),[(6,8,i,[0,4]) for i in range(128)]+[(6,0,i,[0,4]) for i in range(8)]))
    (r.P/group/'manifest.json').write_text(json.dumps(dict(seconds=time.monotonic()-t,blocks=rows,source={f.name:r.digest(f) for f in Path('src').glob('*') if f.is_file()}),indent=1)+'\n')
