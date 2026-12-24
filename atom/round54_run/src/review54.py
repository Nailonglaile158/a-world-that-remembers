"""Offline receipt and data audit. No worker imports or key parsing."""
from audit_receipts import gate
from protocol import *
from analysis54 import plan,fixtures,matrix,paired
from decision import judge
from fractions import Fraction as F
import csv
def rows(name):
    with (P/(name+'.csv')).open(newline='') as f:yield from csv.DictReader(f)
def engineering():
    gate()
    fixtures1=fixtures();old=read('gate1/fixtures.json')
    for x in [fixtures1,old]:del x['seconds']
    assert old==json.loads(canon(fixtures1))
    assert read('gate1/G1.json')['data']['ballot']==[10,35,15,21]
    g2=read('gate1/G2.json')['data']
    assert len(g2['A'])==256 and len(g2['C'])==12 and g2['counts']==[2816,357632]
    assert len(read('gate1/G0.json')['data'])==4
    assert read('gate1/G4_pairs.json')['D'][0]==380
    assert read('gate1/verdict.json')['permutations']==9184
    assert all(digest('build/'+k)==h for k,h in read('gate1/build.json')['binary'].items())
    assert all(len(w['R'])==4 and w['G']['diff']==0 for w in read('gate1/R32.json')['workers'])
    assert len(read('gate1/R32.json')['workers'])==8
    for r in read('gate1/boundary.json')['data'][1:]:
        assert r['actions'][-1]==7*r['B']**2+r['B']//2
        for h in range(3):
            e=next(e for e in r['edges'] if e[4]==h and e[3]<2)
            assert e[0]==len(r['actions']) and e[3:7]==[1,h,6,r['B']//2+1]
    assert not list(Path('custody').glob('s2*')) and not Path('stage2').exists()
    assert len(matrix(1))==84
    plan['audit']()
    check_list('stage1/exceptions.sha256');check_list('stage1/blind.sha256')
    assert read('custody/s1.commit')['created']<jread('manifest.json')['start_unix']<jread('blind_time.json')['at']<jread('opened.json')['opened']
    assert read('custody/s1.commit')['tasks']==digest('gate1/tasks.json')
    assert read('custody/s1.commit')['sealed']==digest('gate1/seal.sha256')
    assert read('custody/s1.commit')['queue']==digest('gate1/queue.json')
    assert review()==jread('id_audit.json')
    for sh in jread('manifest.json')['shards']:
        assert sh['bytes']+len(canon(sh))<64*2**20
    print('G0–G4 / R32 / boundary / 96+256 synthetic / ID audit OK')
def data(js):
    w=jread('witness.json');d={tuple(row['key']):row for row in w['rows']}
    assert w['pass'] and len(d)==272 and sum(bool(z['oracle']) for z in d.values())==19
    s1={};census=defaultdict(list);neg={};bad=[];zset={};endpoints={};mechanisms=defaultdict(Counter)
    for j in js:
        name=(j.cond,str(j.b),j.arm)
        row=d.pop(j.key)
        assert row['events']==j.sig[0] and len(row['address'])==64
        sample=j.k and j.b==18 and j.seed%10000==0
        assert row['oracle']==(j.boards[0].final[0] if sample else 0)
        if sample:assert row['edges']==sum(x.n for x in j.boards[0].scores) and len(row['six'])==64
        negative=j.cond in ('NB','NN','PNB','NB0')
        zero=j.cond=='NN' or j.cond=='NB' and (j.arm=='R' or j.b==18)
        for u,q in enumerate(j.boards):
            if j.k:
                for cut,obj in [('full',q.full),('common',q.common)]:mechanisms[j.cond,j.b,cut].update(obj.v)
            for p,x in enumerate(q.scores):
                if x.why!='KCAP':bad.append([list(j.key),u,p,x.e,x.a,x.f,x.K,x.why,x.n,sha(x.raw)])
                for inp in ['all',format(u,'02b')]:census[name+(inp,PORT[p])].append(x)
                key=name+(str(j.seed),format(u,'02b'),PORT[p])
                endpoints[key]=[x.K,x.why,x.n,x.e,x.a,x.f,x.bursts,sha(x.raw)]
                if p>=2 and negative:
                    neg[key]=(x.K,int(x.K==0),int(x.K==0 if zero else x.K<25))
                    zset[key[:4]]=max(x.K,zset.get(key[:4],0))
                s1.setdefault((j.cond,j.b,j.arm,p),[[None]*4 for _ in range(4)])[j.seed%10000//10][u]=x.K
    assert not d and bad==jread('exceptions.json')
    assert {(c,b,u):v for c,b,u,v in jread('tables.json')['mechanisms']}==mechanisms
    assert select(js)==judge(s1)==jread('checks.json')
    assert len(endpoints)==6528 and len(neg)==1536 and len(zset)==96
    for file,entries,items in [('negative',neg,'K oldPass newPass'),('ports',endpoints,'K why length e a f bursts board_sha')]:
        for r in rows(file):
            key=tuple(r[k] for k in 'condition B arm seed input port'.split())
            assert list(map(str,entries.pop(key)))==[r[k] for k in items.split()]
        assert not entries
    for r in rows('Z'):
        z=zset.pop(tuple(r[k] for k in 'condition B arm seed'.split()))
        assert int(r['Z'])==z and all(int(r['Zge'+str(i)])==int(z>=i) for i in range(1,26))
    assert not zset
    for r in rows('six_ports'):
        data=census.pop(tuple(r[k] for k in 'condition B arm input port'.split()))
        assert sum(x.K for x in data)==float(r['mean'])*len(data)
        assert sum(x.K>0 for x in data)==float(r['atLeastOne'])*len(data)
        assert sum(x.why=='KCAP' for x in data)==float(r['Q'])*len(data)
        assert all(sum(x.why==w for x in data)==int(r[w]) for w in WHY[1:7])
    assert not census
    assert jread('host_signatures.json')==json.loads(canon([[j.key,j.sig,j.group,[[q.final,q.shared,[sha(s.raw) for s in q.scores]] for q in j.boards]] for j in js]))
    print('272 tape receipts, 19 oracle receipts, 6528 endpoints, 1536 controls and 126 tests OK')
def budget_check(js):
    c=jread('budget.json')
    costs=F(0);v=0;sample=0
    d={(c,b,a):n for j,b,ls,n in plan['rows']() for l in ls.split() for c,a in [l.split('.')]}
    for g,b,l,n,e4,e6,A,F0,size,m,e,val in c['cells']:
        name,a=l.split('.');key=name,b,a
        assert d.pop(key)==n
        grp=[j for j in js if (j.cond,j.b,j.arm)==key]
        assert len(grp)==4 and size==sum(j.size for j in grp)
        assert [e4,e6]==[sum(max(s.e for q in j.boards for s in q.scores[:k]) for j in grp) for k in (4,6)]
        assert [A,F0]==[sum(j.sig[i] for j in grp) for i in (1,2)]
        n0,total=plan['COST'][key]
        assert F(m)==F(total,n0) and F(e)==F(e6,4)
        assert F(val)==n*max(F(m),F(e))
        v+=e6;sample+=n;costs+=F(val)
    assert not d and v==c['E6'] and sample==3520 and costs==F(c['cost'])
    assert c['E4']==sum(x[4] for x in c['cells'])
    rate=v/jread('manifest.json')['seconds']/1e6
    assert abs(rate-c['v1'])<1e-9 and c['nonpool']>=10
    assert c['spent']==c['mark']-int(Path('gate1/start').read_text()) and c['mark']>=jread('opened.json')['opened']
    mins=c['spent']/60+c['nonpool']+float(costs)/(48000000*min(30,rate))
    assert abs(c['total']-mins)<1e-8 and c['under100']==(mins<=100) and c['under120']==(mins<=120)
    print('68 budget cells OK, %.4f min'%mins)
if __name__=='__main__':
    engineering()
    js=list(packets());data(js);budget_check(js)
