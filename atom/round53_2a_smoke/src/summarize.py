"""Generate arm, input, and paired summaries, retaining all R52-style six ports."""
from verify import *
import io
def mean(vals):return sum(vals)/len(vals)
def write(name,rows):
    buf=io.StringIO()
    csv.writer(buf,lineterminator='\n').writerows(rows)
    raw=buf.getvalue().encode()
    if '--check' in sys.argv:assert (root/name).read_bytes()==raw,name
    else:(root/name).write_bytes(raw)
def stats(ss):
    return [len(ss),mean([s.K for s in ss]),mean([s.K==25 for s in ss]),sum(s.K>0 for s in ss),
            *[sum(s.why==h for s in ss) for h in WHY[1:]],sum(s.n==0 for s in ss)]
def pair(x,y):
    d=[i.K-j.K for i,j in zip(x,y)]
    return [mean(d),sum((i.K==25)-(j.K==25) for i,j in zip(x,y))/len(d),sum(v>0 for v in d),
        sum(v==0 for v in d),sum(v<0 for v in d),min(d),max(d)]
def summary(jobs):
    g=group(jobs)
    key=['arm','case','B','port']
    means=[key+['n','mean','cap','positive',*WHY[1:],'silent']]
    fields=['delta','delta_cap','up','equal','down','worst','best']
    paired=[key+['ref']+fields+['env0','env1','env2','env3']]
    for (a,c,b,t),ss in g.items():
        means.append([a,c,b,t,*stats(ss)])
        for ref in ARM[:ARM.index(a)]:
            rr=g[ref,c,b,t]
            paired.append([a,c,b,t,ref,*pair(ss,rr),*[pair(ss[i:i+4],rr[i:i+4])[0] for i in range(0,16,4)]])
    hdr=['arm','case','B','seed','input']
    ep=[hdr+['port','K','stop','edges','E','A','F','bursts','clock','final_sha256']]
    mechanism=[hdr+['prefix','events',*METER]]
    injuries=[['r','seed','illegal_cell','word','hole1','hole2','hole3']]
    for j in jobs:
        if j.c==2 and j.k==0:injuries.append([j.seed%10000//10,j.seed,*j.wound])
        for u,q in enumerate(j.boards):
            row=[j.arm,j.cond,j.b,j.seed,format(u,'02b')]
            for t,s in enumerate(q.scores):
                ep.append(row+[PORT[t],s.K,s.why,s.n,s.e,s.a,s.f,s.bursts,s.clock,hashlib.sha256(s.raw).hexdigest()])
            for name,v,sig in (('common',q.common,q.shared),('full',q.full,q.final)):
                mechanism.append(row+[name,sig[0],*v])
    for name,rows in [('means',means),('paired',paired),('endpoints',ep),('mechanism',mechanism),('injuries',injuries)]:
        write(name+'.csv',rows)
    return g
if __name__=='__main__':summary(audit())
