"""Read-only protocol checks, independent from anonymous worker."""
from verify_r54_s1 import *
from analysis54 import ids
from blind import canon,sig
def read(path):return json.loads(Path(path).read_bytes())
def emit(path,x):
    with Path(path).open('xb') as f:f.write(canon(x));f.flush();os.fsync(f.fileno())
def lock(path,items):
    with Path(path).open('x') as f:
        assert not Path(path).stat().st_size
        for x in sorted(set(map(str,items)) - {str(path)}):print(digest(x),x,sep='  ',file=f)
def code(j):return '.'.join(map(str,(j.cond,j.b,j.arm)))
def labels():
    return sorted({f'{COND[c]}.{b}.{ARM[k]}' for _,keys in ledger() for s,b,c,k in keys})
def groups(mapping,js):
    assert sorted(mapping)==labels() and len(set(mapping.values()))==68
    g={v:[[None]*4 for p in PORT] for v in mapping.values()}
    for j in js:
        r=j.seed%10000//10
        for p in range(6):
            rows=g[mapping[code(j)]][p]
            assert rows[r] is None
            rows[r]=[[q.scores[p].K,q.scores[p].why] for q in j.boards]
    return g
def validate(doc,res):
    locked=read('gate1/tasks.json')
    rows=doc['input'];g=doc['groups']
    assert len(locked)==len(rows)==27744 and len(g)==68
    ids(locked,rows);ids(rows,res)
    required={(a,b,p) for a in g for b in [None,*g] if b!=a for p in range(6)}
    for job,z in zip(locked,res):
        a,b,p=job['left'],job['right'],job['port']
        required.remove((a,b,p))
        l=g[a][p];r=g[b][p] if b else []
        assert job['type']==('diff' if b else 'single') and job['n']==len(l)==4 and job['tail']==None
        v=[]
        for i in range(4):
            y=[0,0,0]
            for col,op in [(l,1),(r,-1)]:
                if not col:continue
                assert len(col[i])==4
                for k,why in col[i]:
                    y[0]+=op*k;y[1]+=op*(why=='KCAP');y[2]+=op*(k!=0)
            v.append(y)
        totals=[sum(w[i] for w in v) for i in range(3)]
        counts=[]
        for col in (l,r):
            hist={}
            for env in col:
                for _,w in env:hist[w]=1+hist.get(w,0)
            counts.append(hist)
        expected=dict(job,vector=sig([l,r]),byEnv=v,totals=totals,den=16,stops=counts,
             decision=None,sign=0 if not totals[0] else 1 if totals[0]>0 else -1)
        assert canon(z)==canon(expected),job['id']
    assert not required
    return dict(single=408,dual=27336,unique=len(set(x['id'] for x in rows)),ordered=True,bijective=True,diff=0,cache=False)
def review():
    return validate(jread('anonymous.json'),jread('blind.json'))
def select(js):
    from decision import judge
    d=jread('opened.json');m=d['mapping']
    assert d['stage']==1 and d['blind']==digest(P/'blind.sha256')
    assert d['sha256']==read('custody/s1.commit')['sha256']
    an=jread('anonymous.json')
    assert an['groups']==groups(m,js)
    rev={a:k for k,a in m.items()}
    results={x['id']:x for x in jread('blind.json')}
    assert len(results)==27744
    rows={}
    for task in read('gate1/tasks.json'):
        line=results.pop(task['id'])
        if task['right']:continue
        a=task['left'];c,b,k=rev[a].split('.');p=task['port']
        rows[c,int(b),k,p]=[[v for v,w in env] for env in an['groups'][a][p]]
        assert [sum(x) for x in rows[c,int(b),k,p]]==[t[0] for t in line['byEnv']]
    assert not results
    return judge(rows)
