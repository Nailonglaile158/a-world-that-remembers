"""Separate local service for encoding only before the seal, then one irreversible public opening."""
from clock2 import *
from design import *
import array,random
from collections import defaultdict
vault=ROOT/'custody'
mapping=vault/'s2.key'
commit=vault/'s2.commit'
folder=P/'anonymous'
def entry(label):
    c,b,h=label
    return str(COND.index(c))+'.'+str(b),ARM.index(h)+1
def encode(key,label):
    group,i=entry(label)
    return key['cells'][group][i]
def strata():
    return {(c,b,arm):g for g,b,l,n in plan['rows']() for a in l.split() for c,arm in [a.split('.')]}
def compute_index(g,b,n):
    d=hashlib.sha256(('R54B3|boot|2|%d|%d|%d'%(g,b,n)).encode('ascii')).digest()
    random0=random.Random(int.from_bytes(d,'big')).random
    a=array.array('H',(int(n*random0()) for _ in range(n*20000)))
    assert sys.byteorder=='little' and a.itemsize==2
    return a.tobytes()
def export():
    assert jread('structure.json')['ok'] and jread('replay.json')['ok']
    assert not (P/'blind.sha256').exists() and not (P/'opened.json').exists()
    check(P/'raw.sha256');check(H/'receipt.sha256')
    folder.mkdir(mode=0o700)
    # Only this private role touches the mapping; no decoded values sent to the statistician.
    check(P/'exceptions.sha256')
    secret=load(mapping)
    assert secret['stage']==2
    groups=defaultdict(dict);index=defaultdict(dict);strata0=strata()
    aliases={k:encode(secret,k) for k in strata0}
    todo=tasks(aliases)
    assert len(set(aliases.values()))==68
    inverse={v:k for k,v in aliases.items()}
    for p,mode,n,t,l,m,a,b in todo:
        for id0 in (a,b):
            if not id0:continue
            k=inverse[id0]
            j=strata0[k];width=k[1]
            slot=str(4*j+B.index(width))
            tag=sha((secret['salt']+'|'+slot+'|'+str(n)).encode())[:32]
            f=folder/tag
            if not f.exists():f.write_bytes(compute_index(j,width,n))
            index[id0][str(n)]=tag
    for j in packets():
        k=(j.cond,j.b,j.arm)
        r=j.seed%10000//10
        slot=4*strata0[k]+B.index(j.b)
        groups[aliases[k]][r]=[secret['env'][str(slot)][r],[[[s.K,s.why] for s in q.scores] for q in j.boards]]
    raw={h:[r[i] for i in range(len(r))] for h,r in groups.items()}
    from bijection import bind
    req=jread('tasks.json')
    assert sorted(tuple(t['spec']) for t in req)==todo
    store(folder/'input.json',dict(groups=raw,tasks=bind(req,raw),index=index))
def create():
    import secrets
    from bijection import fixture
    assert not mapping.exists() and not commit.exists() and not (P/'dispatch.json').exists()
    check('gate1/seal.sha256');check('stage1/blind.sha256')
    store(P/'fixtures.json',fixture())
    def weight(block):
        return -sum(plan['COST'][COND[c],b,ARM[k]][1]/plan['COST'][COND[c],b,ARM[k]][0] for s,b,c,k in block[1])
    store(P/'queue.json',sorted(ledger(),key=weight))
    cells={};env={}
    for c,b,h in sorted(strata()):
        group,i=entry((c,b,h))
        cells.setdefault(group,[secrets.token_hex(16) for _ in range(3)])
        slot=str(4*strata()[c,b,h]+B.index(b))
        if slot not in env:env[slot]=[secrets.token_hex(12) for _ in range(256)]
    labels={k:encode({'cells':cells},k) for k in strata()}
    assert len(set(labels.values()))==68
    todo=tasks(labels)
    random.SystemRandom().shuffle(todo)
    jobs=[dict(id=secrets.token_hex(16),ordinal=i,spec=x,type=x[1],n=x[2],tail='1/'+str(20*x[5]),direction=x[6:]) for i,x in enumerate(todo)]
    assert len({x['id'] for x in jobs})==90
    store(P/'tasks.json',jobs)
    seal(P/'prelock.sha256',[*bin2.iterdir(),*src.glob('*.*'),*ROOT.glob('src/*.*'),H/'index.csv',P/'timer.json',P/'build.json',P/'ledger.json',P/'queue.json',P/'fixtures.json',P/'tasks.json',P/'prior.sha256'])
    check(P/'prelock.sha256')
    key=dict(version='R54.1',stage=2,tasks=digest(P/'tasks.json'),salt=secrets.token_hex(32),cells=cells,env=env)
    at=time.time()
    with mapping.open('xb') as f:
        f.write(canonical(key));f.flush();os.fsync(f.fileno())
    os.chmod(mapping,0o400)
    store(commit,dict(stage=2,keyCreated=at,created=time.time(),sha256=digest(mapping),tasks=key['tasks'],programs=digest(P/'prelock.sha256')))
if __name__=='__main__':
    alarm();os.umask(0o077)
    {'create':create,'encode':export}[sys.argv[1]]()
