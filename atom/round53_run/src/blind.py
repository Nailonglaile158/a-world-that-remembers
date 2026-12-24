"""stdin only; no paths, identities, physics, job durations or scores other than K and stop."""
import sys,json,collections,itertools
def compute(rows):
    cells=collections.defaultdict(lambda:collections.defaultdict(dict))
    for c,a,e,u,p,k,z in rows:
        table=cells[c,p][a]
        assert (e,u) not in table
        table[e,u]=(k,z)
    assert len(rows)==6528 and len(cells)==240
    result=[]
    for (c,p),arms in sorted(cells.items()):
        for a,data in arms.items():
            assert len(data)==16
            env={e:[data[e,u][0] for u in range(4)] for e,u in data}
            rec=dict(c=c,p=p,a=a,env=env,sumK=sum(v[0] for v in data.values()),stops=collections.Counter(v[1] for v in data.values()),
                positive=sum(k>0 for k,z in data.values()),caps=sum(z=='KCAP' for k,z in data.values()),diff={})
            for h in arms:
                if h!=a:
                    rec['diff'][h]=[data[k][0]-arms[h][k][0] for k in sorted(data)]
            result.append(rec)
    # Both directions for every compatible same-band cell (including controls) and cross-width means.
    contrasts=[[i,j,x['sumK']-y['sumK']] for i,x in enumerate(result) for j,y in enumerate(result) if x['p']==y['p'] and i!=j]
    return dict(rows=result,contrasts=contrasts)
if __name__=='__main__':json.dump(compute(json.load(sys.stdin)),sys.stdout,separators=(',',':'))
