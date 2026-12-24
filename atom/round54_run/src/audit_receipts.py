"""Read only. No workers, no key-opening command, no stage-2 RNG."""
from summarize import *
import hashlib
from common import pin
pin()
def read(p):
    return json.loads(Path(p).read_text())
def gate():
    check_list('gate1/seal.sha256')
    assert read('gate1/verdict.json')['pass']
    assert sha(Path('build/r.c').read_bytes()[:3797])=='5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642'
    for name,h in read('gate1/dependencies.json').items():
        if '/' in name:assert digest(ROOT.parent/name)==h
    old=iter(gzip.open('../round52/gate1/G3.jsonl.gz'))
    total=0
    for n,x in enumerate(gzip.open('gate1/G3.jsonl.gz'),1):
        r=json.loads(x);y=json.loads(next(old))
        for k in ('spec','key','services','prefix_sha'):assert r[k]==y[k]
        assert not r['error'] and r['status'][8]>0 and r['status'][9]==0
        for side in (0,1):
            lists=[[e[:4]+e[5:] for e in r['edges'] if e[4]==j and e[3]//2==side] for j in (0,1,2)]
            assert lists[0]==lists[1]==lists[2] and sum(e[1]>=8 for e in lists[0])>=2
            source=int(r['spec']['s'],2)
            for i,e in enumerate(lists[0]):
                if i%2==0:source=(source<4)*4+2*(int(source%4!=3))+source//2%2
                assert e[3]%2==i%2 and e[4]==source
        total+=r['services']
    assert n==8258 and total==285599793 and not next(old,None)
    loops=list(map(json.loads,gzip.open('gate1/G4_cycles.jsonl.gz')))
    assert len(loops)==8856 and all(end-start==6 and min(gains)>=2 for key,start,end,gains,h in loops)
    assert read('gate1/G4_pairs.json')['counts']==[238323600,927202032,431645312,5]
    assert [len(r['actions']) for r in read('gate1/boundary.json')['data']]==[6,809,1337,2221,2227]
    truth={tuple(z['meta']['case']):z for z in map(json.loads,gzip.open('../round52/gate1/R32.jsonl.gz'))}
    for worker in read('gate1/R32.json')['workers']:
        for r in worker['R']:
            x=truth.pop(tuple(r['case']))
            assert r['diff']==0 and r['seed']==x['seed'] and r['rows']==sha(json.dumps(x['rows'],sort_keys=True).encode())
    assert not truth
