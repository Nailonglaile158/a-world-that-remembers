"""Read-only structural recount and arithmetic, no dispatch, replay or key service."""
from results import *
import audit2,purity
def review():
    common.pin()
    import extended
    check(P/'prelock.sha256');check(P/'exceptions.sha256')
    commit=load('custody/s2.commit')
    assert commit['stage']==2 and commit['created']<jread('dispatch.json')['start'] and commit['keyCreated']<=commit['created']
    assert commit['sha256']==digest('custody/s2.key')!=load('custody/s1.commit')['sha256']
    assert commit['tasks']==digest(P/'tasks.json') and commit['programs']==digest(P/'prelock.sha256')
    assert jread('bijection.json')['unique']==90 and jread('bijection.json')['differences']==0
    assert all(jread('../stage1/checks.json').values())
    assert sorted(jread('queue.json'))==jread('ledger.json')
    assert subprocess.check_output([sys.executable,'-B',PLAN,'--cases'])==(H/'index.csv').read_bytes()
    assert jread('fixtures.json')['bad90Rejected']==4 and jread('fixtures.json')['synthetic']==24

    check(P/'blind.sha256')
    check(H/'receipt.sha256')
    assert purity.inspect()==jread('purity.json')
    assert digest(P/'bin'/'check.dylib')==digest(ROOT/'build/check.dylib')
    assert (src/'worker.c').read_text().split('#include "trace.inc"')[0]==Path('src/s1_worker.c').read_text().split('static void block')[0]
    assert jread('opened.json')['opened']>=jread('preopen.json')['prepared']
    assert jread('opened.json')['at']>=jread('preopen.json')['at']>jread('replay.json')['at']>jread('structure.json')['at']>jread('manifest.json')['at']
    counts,hosts,mechanisms=audit2.structural()
    assert counts==jread('structure.json')['counts'] and hosts==load(H/'edge_hashes.txt')
    assert mechanisms==jread('mechanism_totals.json')
    v,f,neg,z=decide(True)
    assert v==jread('verdict.json')
    a=tables(v,f,True)
    assert not any(val['new'] for key,val in a.items() if key[0]==1)
    assert (not any(val['new'] for key,val in a.items() if key[0]==2))==v['hard']
    saved=iter(csvload(P/'ports.csv'));ns=iter(csvload(P/'negative.csv'));wit=iter(jread('replay.json')['rows'])
    sums=defaultdict(list)
    def recount():
        for j in packets():
            w=next(wit)
            assert tuple(w['key'])==j.key and w['events']==j.sig[0] and len(bytes.fromhex(w['address']))==32
            assert w['oracle']==(j.boards[0].final[0] if j.k and j.b==18 and j.seed%10000==0 else 0)
            if w['oracle']:assert len(bytes.fromhex(w['six']))==32 and w['edges']==sum(s.n for s in j.boards[0].scores)
            for u,q in enumerate(j.boards):
                for p,s in enumerate(q.scores):
                    row=list(next(saved).values())
                    key=[j.cond,j.b,j.arm,j.seed,format(u,'02b'),PORT[p],s.K]
                    assert row==list(map(str,key+[s.why,s.n,s.e,s.a,s.f,s.bursts,s.clock,sha(s.raw)]))
                    if j.cond in ('NB','NN','NB0','PNB') and p>=2:
                        row=list(next(ns).values())
                        assert row[:7]==list(map(str,key)) and row[9:]==list(map(str,[s.why,s.n,s.events[0][0] if s.n else '',s.e]))
                    for uid in (format(u,'02b'),'all'):
                        sums[j.cond,str(j.b),j.arm,uid,PORT[p]].append((s.K,s.why,s.a))
            yield j
    output('work.csv','seed condition B arm E4 E6 A F bursts bytes last',measure(recount()),True)
    assert next(saved,None)==next(ns,None)==next(wit,None)==None
    for r in csvload(P/'six_ports.csv'):
        c,b,k,u,p,mean,Q,pos,cen,t,*why=r.values()
        vals=sums.pop((c,b,k,u,p));n=len(vals)
        assert float(mean)==sum(x[0] for x in vals)/n and float(pos)==sum(x[0]>0 for x in vals)/n
        causes=Counter(x[1] for x in vals)
        assert int(cen)==causes['KCAP'] and float(Q)==int(cen)/n
        assert list(map(int,why))==[causes[h] for h in WHY[1:7]]
        assert float(t)==sum(x[2] for x in vals)/(14*int(b)**2*n)
    assert not sums
    extended.more(True)
    assert sum(bool(x['oracle']) for x in jread('replay.json')['rows'])==19
    with (P/'exceptions.csv').open() as stream:
        tail=iter(csv.DictReader(stream))
        for x in csvload(P/'ports.csv'):
            if x['why']!='KCAP':assert x==next(tail)
        assert next(tail,None) is None

    if (P/'settled.json').exists():
        z=jread('settled.json')
        assert z['previous']==600 and abs(z['total']-z['previous']-z['preflight']-z['wall']-z['reserve'])<1e-5 and z['total']<=7200
        assert z['lastPool']==jread('manifest.json')['at'] and abs(z['total']-z['reserve']-(z['asOf']-jread('timer.json')['start']+600))<1e-5
        assert z['asOf']>jread('opened.json')['opened']
        assert z['stopDispatch']==6900 and z['lastPool']<6900 and z['wall']>=jread('manifest.json')['seconds']
        assert z['verdict']==v['passed']
    print('Stage 2 OK: receipts, 84480 stops, 408 host ports, blind statistics, 47 decisions, controls, budget and external isolation')
if __name__=='__main__':review()
