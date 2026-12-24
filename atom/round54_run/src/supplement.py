"""Post-opening descriptive side tables. No tests added."""
from summarize import *
from analysis54 import paired,plan
def supplement(js):
    assert jread('opened.json')['stage']==1
    long=csvout('laps','condition seed input port block25 circle e A cumulative_AdivD incremental_AdivD')
    groups=defaultdict(list);failures=defaultdict(Counter)
    for j in js:
        for u,q in enumerate(j.boards):
            for p,x in enumerate(q.scores):
                for i in (format(u,'02b'),'all'):groups[j.cond,j.b,j.arm,i,p].append(x)
                if j.cap==100:
                    prev=0
                    for h in range(1,x.K+1):
                        e,a=x.events[h*2][:2]
                        long([j.cond,j.seed,format(u,'02b'),PORT[p],(h-1)//25+1,h,e,a,a/(14*j.b*j.b),(a-prev)/(14*j.b*j.b)])
                        prev=a
    def mean(x):return sum(t.K for t in x)/len(x)
    out=csvout('effect','condition B input side R_m R_d C_m C_d R_d_minus_m C_d_minus_m C_minus_R_m C_minus_R_d delta_delta')
    for c,b,i,p in sorted(set((c,b,i,p) for c,b,a,i,p in groups if p in (2,3))):
        x,y,z,w=[mean(groups[c,b,a,i,k]) if (c,b,a,i,k) in groups else None for a in ARM for k in (p,p+2)]
        diff=lambda x,y:None if x==None or y==None else x-y
        out([c,b,i,p,x,y,z,w,diff(y,x),diff(w,z),diff(z,x),diff(w,y),diff(diff(w,z),diff(y,x))])
    gaps=csvout('gap','unit port r delta')
    for p in (4,5):
        vec={(j.seed,j.cond+'.'+j.arm):[q.scores[p].K for q in j.boards] for j in js}
        for unit in plan['F3']:
            for i,x in enumerate(paired(1,unit,vec)):gaps([unit,PORT[p],i,str(x)])
    z=defaultdict(list)
    for j in js:
        if j.cond in ('NN','NB','PNB','NB0'):
            z[j.cond,j.arm,j.b].append(max(s.K for q in j.boards for s in q.scores[2:]))
    cdf=csvout('control_hist','condition arm B k count Pr_Z_ge_k')
    for key,vals in sorted(z.items()):
        for h in range(26):cdf([*key,h,vals.count(h),sum(t>=h for t in vals)/len(vals)])
    stages=csvout('landmarks','condition B arm input port landmark n observed censored meanAdivD_observed')
    for key,v in sorted(groups.items()):
        c,b,a,u,p=key
        for h in (1,2,3,25,50,75,100):
            if h>3 and not c.startswith('L'):continue
            vals=[]
            for x in v:
                right=x.n-int(x.why in ['order','tie','data'])
                i=h-1 if h<=3 else 2*h
                if right>i:vals.append(x.events[i][1]/(14*b*b))
            stages([c,b,a,u,PORT[p],('edge' if h<=3 else 'lap')+str(h),len(v),len(vals),len(v)-len(vals),sum(vals)/len(vals) if vals else 'NA'])
    costs=csvout('cells_budget','j B unit n2 sumE4 sumE6 A F bytes m_h e_h amount')
    for row in jread('budget.json')['cells']:costs(row)
if __name__=='__main__':supplement(list(packets()))
