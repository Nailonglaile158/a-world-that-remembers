"""Recheck existing rows without adding replicates to any estimate."""
from freeze38 import check,ROOT,sha256
from importance38 import sample,NS,GRID,gate_hashes
import engine38 as e
from itertools import product,combinations
import csv,json
from collections import Counter

def run():
    check()
    c=json.loads((ROOT/'calibration.json').read_text())
    assert c['passed'] and gate_hashes()==c['hashes']
    phase=[]
    for code in e.core.CODE:
        phase.append(sum(e.core.DEC[code^sum(1<<i for i in u)]==3 for u in combinations(range(18),6)))
    assert phase==[18564]*3
    cases=[]
    for task in product(NS,e.PLANS,GRID[1:],(0,1)):
        row=sample(task)
        raw=sample(task,all_actions=True)
        assert row==raw
        cases.append(row)
    with (ROOT/'calibration_naive.csv').open() as fp:
        naive=[x for x in csv.DictReader(fp) if x['rep']=='0']
    for x in naive:
        args=('NN',int(x['n']),x['plan'],0,int(x['ppm']),0,int(x['seed']))
        raw=e.run(args,True)
        for k,v in raw.items():
            if k in ('seconds','checks'):continue
            assert (x[k] if type(v)==str else json.loads(x[k]))==json.loads(json.dumps(v))
    out=dict(full_low=cases,plain_raw_seeds=[int(x['seed']) for x in naive],six_phase_invalid=phase)
    (ROOT/'crosscheck.json').write_text(json.dumps(out,indent=2)+'\n')
    print(len(cases),Counter(x['kind'] for x in cases),len(naive),phase)
if __name__=='__main__':run()
