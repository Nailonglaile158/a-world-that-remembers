import sys
sys.dont_write_bytecode=True
import hashlib,json
from pathlib import Path
from random import Random
from collections import Counter
from statistics import mean
ROOT=Path(__file__).resolve().parent

def verify():
    if not __debug__:raise RuntimeError('assertions required')
    lines=(ROOT/'FREEZE.sha256').read_text().splitlines()
    assert [x.split()[1] for x in lines]==['SPEC.md','core44.py','run44.py']
    for line in lines:
        h,f=line.split()
        assert hashlib.sha256((ROOT/f).read_bytes()).hexdigest()==h,f

def save(name,obj):
    (ROOT/name).write_text(json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n',encoding='utf8')

def bootstrap(rows,A):
    from core44 import LS,BS
    sizes=LS if A else BS
    mode='L' if A else 'B'
    keys=('life','K_depth') if A else ('strict_life','trace_complete')
    seed,lo,hi=(440091,125,49875) if A else (440092,209,49792)
    rng=Random(seed)
    cells=[]
    for s in sizes:
        cut=[r for r in rows if r[mode]==s and r['ppm']==(24000 if A else 250)]
        def both(code):
            sub=[r for r in cut if (r['mode']==code if A else r['k']==3 and r['input']==0)]
            assert [r['rep'] for r in sub]==list(range(256))
            return [[r[k] for r in sub] for k in keys]
        a=both('J5')
        if A:a=[[x-y for x,y in zip(u,v)] for u,v in zip(a,both('J'))]
        cells.append(a)
    labels=sizes if A else sizes[1:]
    res=[[[],[]] for _ in labels]
    for _ in range(50000):
        last=(0,0)
        for j,(u,v) in enumerate(cells):
            draw=rng.getrandbits(2048).to_bytes(256,'little')
            x=sum(map(u.__getitem__,draw));y=sum(map(v.__getitem__,draw))
            if A or j:
                dest=res[j if A else j-1]
                dest[0].append(x-last[0]);dest[1].append(y-last[1])
            if not A:last=(x,y)
    stats=[]
    for j,rec in enumerate(res):
        for a,vec in enumerate(rec):
            vec.sort()
            point=mean(cells[j][a]) if A else mean(cells[j+1][a])-mean(cells[j][a])
            stats.append(dict(size=labels[j],metric=keys[a],delta=point,
                              lower=vec[lo-1]/256,upper=vec[hi-1]/256))
    return dict(seed=seed,rank=[lo,hi],comparisons=stats,passed=all(v['lower']>0 for v in stats))

def gates():
    from core44 import (evidence,cone,unsafe_skip,tile_checks,LS,Random,five)
    rng=Random(440090)
    for _ in range(20000):
        x=rng.getrandbits(30)
        assert five(x)==sum(1<<j for j in range(6) if sum(x>>(6*r+j)&1 for r in range(5))>=3)
    return dict(port=evidence(),isolation=[cone(l) for l in LS],unsafe=unsafe_skip(),tile=tile_checks())

def analyze(rows,A):
    from core44 import summarize,LS,BS,PS,TPS,MODES
    if A:
        assert len(rows)==11550
        assert [(r['L'],r['ppm'],r['rep'],r['mode']) for r in rows]==[
            (s,p,i,m) for s in LS for p in (0,)+PS for i in range(256 if p else 2) for m in sorted(MODES)]
        for a,b,c in zip(rows[::3],rows[1::3],rows[2::3]):
            assert a['seed']==b['seed']==c['seed']
            if not a['ppm']:
                for k in ('fail','K_pre','core_pre','progress','K_depth'):assert a[k]==b[k]==c[k]
                assert not a['fail']
        cells=summarize(rows,('L','ppm','mode'),('life','K_pre','K_depth','core_pre','attempts','isolation','repairs','slow'))
    else:
        assert len(rows)==16448
        assert [(r['B'],r['k'],r['ppm'],r['rep'],r['input']) for r in rows]==[
            (s,k,p,i,b) for s in BS for k in (1,3) for p in (0,)+TPS for i in range(256 if p else 4) for b in (0,1)]
        for a,b in zip(rows[::2],rows[1::2]):
            for k in a.keys()-{'input','footer','first_transfer','outputs','failed_commit'}:assert a[k]==b[k]
            assert a['outputs']==b['outputs'][::-1]
            for h,(x,y) in enumerate(zip(a['footer'],b['footer'])):
                assert int(x,16)^int(y,16)==(0 if h%2 else (1<<(a['B']**2))-1)
            if not a['ppm']:assert not a['fail'] and not a['first_untraced'] and a['complete']>0
        cells=summarize(rows[::2],('B','ppm','k'),('life','complete','strict_life','trace_complete','receive','contacts','attempted','attempts'))
    for c in cells:c['censored']=c['failures'].get('censored',0)/c['n']
    return dict(cells=cells,bootstrap=bootstrap(rows,A),tracks=len(rows),checks=len(rows)//(3 if A else 2))

if __name__=='__main__':
    verify()
    import core44 as engine
    task=sys.argv[1] if len(sys.argv)>1 else 'all'
    assert task in ('A','B','all','stats')
    if task in ('all','stats','A'):save('witnesses.json',gates())
    for name,job in [('A',engine.port_jobs),('B',engine.tile_jobs)]:
        if task in ('all',name):
            verify()
            values=job()
            verify()
            save(name+'.json',values)
    if task in ('all','stats'):
        save('summary.json',{s:analyze(json.loads((ROOT/(s+'.json')).read_bytes()),s=='A') for s in 'AB'})
    verify()
