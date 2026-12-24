from clock2 import *
from verify_r53_s1 import damage,validate_stream,score,meter
from collections import defaultdict,Counter
import itertools
def prior():
    for line in (P/'prior.sha256').read_text().splitlines():
        h,f=line.split('  ',1)
        if f in ('verify.sh','NEXT_FOR_GEMINI.md'):f=P/('prior_verify.sh' if f=='verify.sh' else 'prior_handoff.md')
        assert digest(f)==h,f
    check(P/'build.sha256');check(P/'raw.sha256');check(H/'host.sha256')
    seq=list(ledger());assert json.loads(json.dumps(seq))==jread('ledger.json')
    assert len({s+i for _,l in seq for s,b,c,k in l for i in range(6)})==7416
    assert all(s//10**9==5342 for _,l in seq for s,b,c,k in l)
    m=jread('manifest.json')
    assert m['jobs']==3200 and m['stage']==2 and len(set(m['workers']))==8
    assert sorted(tuple(x['key']) for x in m['blocks'])==[k for k,v in seq]
    assert sum(x['bytes'] for x in m['shards'])<=2036*2**20
    for sh in m['shards']:assert jread(sh['file']+'.json')==sh and sh['endpoints']==24*sh['jobs']
    assert digest(H/'index.csv')==idx and len(cases38)==68
    assert set(H.glob('*.json'))=={H/('%03d.json'%i) for i in range(1,69)}
def hostcheck(j):
    i,u=cases38[j.key];q=j.boards[u]
    r=load(H/('%03d.json'%i))
    assert r['id']=='%03d'%i and r['events']==q.final[0] and len(r['ports'])==6
    assert len(bytes.fromhex(r['trajectory']))==32
    answer=[]
    for p,s in enumerate(q.scores):
        o=r['ports'][p]
        assert (o['port'],o['n'],o['A'],o['F'],o['K'],o['why'])==(PORT[p],s.n,s.a,s.f,s.K,s.why)
        assert o['raw']==s.raw.hex() and o['sha256']==sha(s.raw)
        assert o['edges']==[list(x[:10])+[x[-1][:2*j.b].hex()] for x in s.events]
        hh=hashlib.sha256()
        for e in o['edges']:hh.update((json.dumps(e,separators=(',',':'))+'\n').encode('ascii'))
        answer.append([PORT[p],o['sha256'],hh.hexdigest()])
    return dict(id=r['id'],ports=answer,trajectory=r['trajectory'])
def structural():
    prior()
    todo={v for _,vs in ledger() for v in vs}
    shared=defaultdict(list);pairs=defaultdict(list)
    hosts=[];checks=Counter();mechs=defaultdict(Counter)
    for j in packets():
        todo.remove(j.key)
        b=j.b;last,locks=damage(j)
        cond=j.cond.lstrip('L')
        w=[1/int(cond[-1]) if cond[0] in 'WH' and (g<b or cond[0]=='H' and g%b in (0,b-1)) else 1. for g in range(b*b)]
        den=sum(w)
        assert max(abs(x*b*b/den-y) for x,y in zip(w,j.wt))<=1e-12
        assert j.size<=(640 if j.cap==25 else 1216)*1024
        if j.key in cases38:hosts.append(hostcheck(j))
        for sig in (j.sig,j.group):validate_stream(j,sig,last)
        assert max(q.final[0] for q in j.boards)==j.sig[0]
        shared[j.seed].append((j.group[:10]+j.group[11:12],j.sig[0]))
        checks['E6']+=j.sig[0];checks['E4']+=max(s.e for q in j.boards for s in q.scores[:4])
        for u,q in enumerate(j.boards):
            for cut,m,sig in (('common',q.common,q.shared),('full',q.full,q.final)):
                validate_stream(j,sig,last);meter(j,q,m,sig,locks)
                if j.k:
                    a=mechs[j.cond,j.b,cut]
                    for k,v in m.v.items():
                        if k in ('MAXREJ','MAXM','MAXSAME','PEAK','MSPAN'):a[k]=max(v,a[k])
                        else:a[k]+=v
            pairs[j.seed,j.c,u].append((q.shared,q.final[0]))
            assert max(s.e for s in q.scores)==q.final[0]
            for k,s in enumerate(q.scores):
                score(j,q,u,k,s,locks)
                assert s.why!='H_safe' and s.why in WHY[1:6]
                checks['ports']+=1;checks['edges']+=s.n
            for p in (0,1):
                ev,t,x,y=q.div[4*p:4*p+4]
                streams=[{(e[0],e[3]):e for e in q.scores[k+p].events} for k in (2,4)]
                delta=sorted(set(streams[0])^set(streams[1]))
                if delta:
                    assert (ev,t%2)==delta[0] and t//2==p
                    assert [x,y]==[int(delta[0] in a) for a in streams]
                    ix=p*36+(t%2)*18
                    assert struct.pack('<%dH'%b,*q.sides[ix:ix+b])==streams[y][delta[0]][-1][:2*b]
                else:assert not ev
            checks['boards']+=1
        checks['jobs']+=1
    assert not todo and len(shared)==1236 and len(hosts)==68
    assert [checks[k] for k in ('jobs','boards','ports')]==[3200,12800,76800]
    for items in itertools.chain(shared.values(),pairs.values()):
        assert len({sig for sig,_ in items})==1 and min(n for _,n in items)==items[0][0][0]
    return dict(checks),sorted(hosts,key=lambda x:x['id']),[[*k,v] for k,v in sorted(mechs.items())]
if __name__=='__main__':
    alarm();t=time.monotonic()
    c,h,m=structural()
    store(H/'edge_hashes.txt',h)
    seal(H/'receipt.sha256',[H/'host.sha256',H/'edge_hashes.txt'])
    store(P/'mechanism_totals.json',m)
    store(P/'structure.json',dict(ok=True,seconds=time.monotonic()-t,at=used(),counts=c))
    print('3200 / 12800 / 76800 structure OK',flush=True)
