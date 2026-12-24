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
    return {(c,b,arm):g for g,b,l,n,m in plan['rows']() for a in l.split() for c,arm in [a.split('.')]}
def compute_index(g,b,n):
    d=hashlib.sha256(('R53B3|boot|2|%d|%d|%d'%(g,b,n)).encode('ascii')).digest()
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
    store(folder/'input.json',dict(groups=raw,tasks=todo,index=index))
def open_once():
    assert not (P/'opened.json').exists()
    check(P/'blind.sha256')
    d=load(commit);assert d['stage']==2 and d['created']<jread('timer.json')['start']
    assert d['sha256']==digest(mapping)
    private=load(mapping)
    assert private['stage']==2
    store(P/'opened.json',dict(stage=2,commit=d['sha256'],opened=time.time(),at=used(),blind=digest(P/'blind.sha256'),cells=private['cells']))
if __name__=='__main__':
    alarm();os.umask(0o077)
    dict(encode=export,open=open_once)[sys.argv[1]]()
