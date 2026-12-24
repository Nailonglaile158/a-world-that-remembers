"""Read only. No workers, no key-opening command, no stage-2 RNG."""
from summarize import *
from blind import compute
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
def stage():
    check_list('stage1/raw.sha256');check_list('stage1/blind.sha256')
    assert compute(jread('anonymous.json'))==jread('blind.json')
    js=list(packets())
    assert checkblind(js)==jread('checks.json') and all(jread('checks.json').values())
    t=jread('tables.json')
    for c,b,k,_,port,ends,s,n in t['scores']:
        samples=[q.scores[port] for j in js if (j.cond,j.b,j.arm)==(c,b,k) for q in j.boards]
        assert len(samples)==16 and sum(z.K for z in samples)==s and sum(z.K>0 for z in samples)==n and Counter(z.why for z in samples)==ends
    rs=list(csv.DictReader((P/'negative.csv').open()))
    assert len(rs)==1536 and sum(int(x['newPass']) for x in rs)==1536
    assert Counter(int(x['K']) for x in rs)=={0:1510,1:26}
    assert sum(x['condition']=='NB' and x['K']=='1' for x in rs)==20
    b=jread('budget.json');cells=runpy.run_path(str(ROOT.parent/'round53/plan.py'))['rows']()
    costs=0;events=0;count=0
    for g,width,labels,n,estimate in cells:
        sel=[j for j in js if j.b==width and j.cond+'.'+j.arm in labels.split()]
        val=sum(max(s.e for q in j.boards for s in q.scores) for j in sel)
        events+=val;costs+=max(estimate,F(val,4000000))*n;count+=n*len(labels.split())
    assert events==b['E6'] and count==3200 and float(costs)==b['cost']
    assert sum(max(s.e for q in j.boards for s in q.scores[:4]) for j in js)==b['E4']
    v=min(30,events/1e6/jread('manifest.json')['seconds'])
    assert b['nonpool']>=10 and abs(b['total']-(b['spent']/60+b['nonpool']+float(costs)/48/v))<1e-9
    assert b['under100'] and b['under120'] and b['total']<=100
    print('G0–G4 receipts, R32, blind tables, decisions and budget OK')
gate();stage()
