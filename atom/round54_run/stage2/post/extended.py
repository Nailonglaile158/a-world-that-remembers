"""Stage 2 supplementary descriptive tables derived after opening."""
from results import *
def more(verify=False):
    f,_,_=audit_data()
    def widths():
        for b,n in ((6,256),(10,256),(10,96),(14,96),(18,96)):
            for u in range(5):
                for p in range(6):
                    data=[r[p] for x in f['P',b,'C'][:n] for i,r in enumerate(x) if i==u or u==4]
                    h=Counter(z for k,z in data)
                    assert len(data)==n*(4 if u==4 else 1)
                    yield [b,n,'all' if u==4 else format(u,'02b'),PORT[p],F(sum(k for k,z in data),len(data)),F(h['KCAP'],len(data)),F(sum(k>0 for k,z in data),len(data)),*[h[v] for v in WHY[1:7]]]
    output('pressure_prefix.csv','B n input port mean Q atLeastOne order tie data KCAP timeout H_safe',widths(),verify)
    def gaps():
        for unit,(a,ca,b,cb,n) in plan['F3'].items():
            for p in (4,5):
                for r,((s,_),(t,_)) in enumerate(plan['pair_ids'](2,unit)):
                    assert r<n and s==plan['seed'](2,6,a,r) and t==plan['seed'](2,6,b,r)
                    x,y=[F(sum(u[p][0] for u in f[c,w,'C'][r]),4) for c,w in [(ca,a),(cb,b)]]
                    yield [unit,PORT[p],n,r,s,t,x,y,x-y]
    output('F3_pairs.csv','unit port n r seedA seedB meanA meanB diff',gaps(),verify)
    def laps():
        for j in packets():
            if j.cap!=100:continue
            for u,q in enumerate(j.boards):
                for p,x in enumerate(q.scores):
                    old=0
                    for h in range(1,101):
                        a=x.events[h*2][1] if h<=x.K else None
                        yield [j.cond,j.seed,format(u,'02b'),PORT[p],1+(h-1)//25,h,int(bool(a)),F(a-old,14*j.b*j.b) if a else 'NA',a if a else 'NA']
                        if a:old=a
    output('laps.csv','condition seed input port block circle reached incremental_AdivD A',laps(),verify)
    def runs():
        for c in ('LS','LE','LW3','LH3'):
            for p in range(6):
                for k in (25,50,75,100):
                    v=[u[p][0] for x in f[c,18,'C'] for u in x]
                    yield [c,PORT[p],k,sum(x>=k for x in v),len(v)]
    output('quarters.csv','condition port lap completed total',runs(),verify)
    def firsts():
        cuts=defaultdict(list)
        for x in csvload(P/'slices.csv'):
            key=x['condition'],x['B'],x['arm'],x['port']
            if x['point']!='stop':cuts[key+(x['point'],)].append(float(x['AdivD']))
        for key in sorted(f):
            c,b,a=key
            for name in PORT:
                for q in ('1','2','3','firstError'):
                    data=cuts[c,str(b),a,name,q]
                    yield [c,b,a,name,q,len(data),4*len(f[key])-len(data),sum(data)/len(data) if data else 'NA']
    output('landmarks.csv','condition B arm port point observed notObserved conditionalMeanAdivD',firsts(),verify)
if __name__=='__main__':more()
