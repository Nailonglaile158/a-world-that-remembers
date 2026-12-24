"""Additional NegB diagnostic, same 32 environments at b=6 as control, new at other widths."""
import run as r
from pathlib import Path
import time,json
def seed(group,b,c,i):return rkey('control',b,c,i)
if __name__=='__main__':
    group='widths';t=time.monotonic()
    rkey=r.key;r.key=seed
    (r.P/group).mkdir(exist_ok=True)
    with r.ThreadPoolExecutor(7) as pool:
        rows=list(pool.map(lambda job:r.one(group,job),[(b,8,i,[1,4]) for b in [6,10,14,18] for i in range(32)]))
    (r.P/group/'manifest.json').write_text(json.dumps(dict(seconds=time.monotonic()-t,blocks=rows,source={f.name:r.digest(f) for f in Path('src').glob('*') if f.is_file()}),indent=1)+'\n')
    for f in (r.P/group).glob('NegB_06*bin'):
        pair=list(r.read(f.read_bytes()))[1];prior=list(r.read((r.P/'control'/f.name).read_bytes()))[1]
        assert all(a.raw==b.raw and a.events==b.events and a.why==b.why and a.K==b.K for x,y in zip(pair.boards,prior.boards) for a,b in zip(x.scores,y.scores))
