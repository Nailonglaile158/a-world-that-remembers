"""Frozen primary analysis and simulation."""
from guard40 import ROOT,check
import engine40 as e
import json,sys
from random import Random
from statistics import mean,stdev
from collections import defaultdict
from math import sqrt
def save(name,data):
    (ROOT/name).write_text(json.dumps(data,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n')
def tests():
    e.c.check()
    assert [e.gap('DOUBLE',None,i) for i in range(6)]==[1,2,4,8,16,32]
    audit=dict(clean=e.controls(),unsafe=e.unsafe(),safety=e.safety(),race=e.race(),
               ticket=e.arbitration(),checks=e.scenario_checks())
    r=audit['race']
    assert (r['snapshot'],r['after_commit'],r['stale'],r['alias7'],r['alias_dec'])==(260345,247751,260344,967,2)
    a=e.contest(('hot','both',26000,5),True)
    b=e.contest(('pair','T11+NAR',36000,35),True)
    assert a['first_refresh']==(8,(-1,-5,1),7,0,54,0) and a['clean_damaged']==8
    assert b['repeat_grant']==87 and b['first_turn']==((-5,-3,0),627,1,0)
    audit.update(damage=a,repeat=b)
    # All raw phase words, also check CAS against a changed snapshot.
    z=e.fresh();i=z.ids[0]
    counts=[0]*4
    for x in range(1<<18):
        d=[j for j,v in enumerate(e.c.CODE) if bin(v^x).count('1')<=5]
        a=d[0] if d else 3
        assert e.c.DEC[x]==a
        counts[a]+=1
        z.ph[i]=x;z.lv[i]=a
        assert not e.cas(z,i,x^1) and z.ph[i]==x
        e.cas(z,i,x)
        assert z.ph[i]==(e.c.CODE[a] if d else x)
    audit['phase_counts']=counts
    save('audit.json',audit)

def primary(pair):
    cand=pair['T11+NAR']
    ds={}
    for mode in ['base','dummy']:
        assert [r['seed'] for r in cand]==[r['seed'] for r in pair[mode]]
        for key in ['L_full','K_pre']:
            ds[mode+'/'+key]=[a[key]-b[key] for a,b in zip(cand,pair[mode])]
    rng=Random(40260031)
    samples={k:[] for k in ds}
    for _ in range(20000):
        idx=[rng.randrange(256) for j in range(256)]
        for k,x in ds.items():samples[k].append(sum(x[j] for j in idx)/256)
    out={}
    for k,x in ds.items():
        y=sorted(samples[k])
        out[k]=dict(delta=mean(x),se=stdev(x)/16,CI=[y[249],y[19749]],positive=y[249]>0,
                    signs=[sum(v>0 for v in x),x.count(0),sum(v<0 for v in x)])
    return out

def summarize(data):
    a,b=data
    assert (len(a),len(b))==(7680,11520)
    groups=defaultdict(list)
    for r in a+b:
        scen=r.get('scenario','absence')
        groups[scen,r.get('model',r.get('plan')),r['ppm']].append(r)
        h=e.HA if scen=='absence' else e.HC
        assert r['L_full']==min(r['F'] or h,r['any_bad'] or h,r.get('wrong_refresh') or h)
        assert 0<=r['K_pre']<=r['K_before_event']<=r['Ksuccess']
        if not (r['F'] or r['any_bad'] or r.get('wrong_refresh')):assert r['K_pre']==r['Ksuccess']
    assert len(groups)==75
    for p in e.CP:
        for u,v in zip(groups['pair','dummy',p],groups['pair','NAR',p]):
            assert u['ticket_writes']==9600
            assert all(u[k]==v[k] for k in u if k not in ('model','ticket_writes'))
    table=[]
    for (sc,mode,p),g in sorted(groups.items()):
        assert [r['rep'] for r in g]==list(range(256))
        h=e.HA if sc=='absence' else e.HC
        row=dict(scene=sc,model=mode,ppm=p,N=len(g))
        for key in ['F','D','any_bad','out','wrong_refresh','K_refresh','clean_damaged','skew','repeat_grant','ticket_first']:
            row[key]=sum(bool(x.get(key)) for x in g)
        for key in ['F','D','out']:
            vals=[x[key] or h for x in g]
            row[key+'_mean']=mean(vals)
            row[key+'_se']=stdev(vals)/16
        for key in ['C','success','Ksuccess','K_pre','K_before_event','L_full','ticket_errors','ticket_writes','H1_changes','NAR_changes','H2s_writes']:
            row[key]=mean(x.get(key,0) for x in g)
        row['L']=mean(min(x['F'] or h,x['D'] or h) for x in g)
        for key in ['max_resource_lost','max_logic_denied','max_X_denied']:
            row[key]=max(x.get(key,0) for x in g)
        table.append(row)
    boot=primary({m:groups['pair',m,26000] for m in ('base','dummy','T11+NAR')})
    return dict(groups=table,bootstrap=boot,passed=all(x['positive'] for x in boot.values()),
                C=sum(r['C'] for r in a+b),success=sum(r['success'] for r in a+b),projection_matches=768)
if __name__=='__main__':
    check()
    if sys.argv[1:]==['--summary']:data=json.loads((ROOT/'tracks.json').read_bytes())
    else:
        assert not sys.argv[1:]
        tests()
        print('Safety checks passed',flush=True)
        data=e.sim()
        check()
        save('tracks.json',data)
    result=summarize(data)
    save('summary.json',result)
    print(result['bootstrap'])
