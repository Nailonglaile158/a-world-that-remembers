"""No trajectory generation. Deterministic analysis on frozen records."""
from verify import *
import io,statistics
mean=statistics.mean
def save(name,text):
    p=root/name
    if '--check' in sys.argv:assert p.read_text()==text,name
    else:p.write_text(text)
def write(name,rows):
    f=io.StringIO();csv.writer(f,lineterminator='\n').writerows(rows);save(name,f.getvalue())
def loadall():
    js=list(audit('data'))+list(audit('extension'))
    gr=defaultdict(list);jobs=defaultdict(list)
    for j in js:
        jobs[j.c,j.b,j.k].append(j)
        for q in j.boards:
            for t,s in enumerate(q.scores):
                gr[j.c,j.b,j.k,t].append(s)
    assert all(len(v)==16 for v in gr.values())
    return js,jobs,gr
def stat(ss):
    n=len(ss)
    effective=sum(s.v[0] for s in ss);A=sum(s.a for s in ss)
    return dict(n=n,mu=mean(s.K for s in ss),Q=sum(s.why=='KCAP' for s in ss)/n,positive=sum(s.K>0 for s in ss),
        **{h:sum(s.why==h for s in ss) for h in WHY[1:]},A=A,effective=effective,hold=sum(s.v[2] for s in ss),
        reject=sum(s.v[2] for s in ss)/effective,idle=sum(s.v[3] for s in ss)/effective,
        speed=sum(s.K for s in ss)*len(ss[0].raw)/2/A,events=mean(s.e for s in ss),
        first_silent=sum(not s.n for s in ss),paired_wall_mean=mean(s.wall for s in ss))
def rank(gr):
    data=[]
    for g in sorted(set(k[0] for k in gr if k[0]>=6)):
        x=[[stat(gr[g,b,1,p]) for b in widths] for p in (4,5)]
        delta=[a[i+1]['mu']-a[i]['mu'] for a in x for i in range(3)]
        top=max(z['mu'] for a in x for z in a);caps=sum(z['KCAP'] for a in x for z in a)
        data.append(dict(g=g,p=COND[g],gap=min(delta),top=top,caps=caps,valid=min(delta)>0 and top<25,
            strict=min(delta)>0 and not caps,mu=[z['mu'] for a in x for z in a],delta=delta))
    return data
def budget(jobs):
    # Reserve 30 minutes non-pool, 25% event inflation, speed limited to 30 M/s.
    rows=[]
    v=min(30e6,*[sum(j.sig[0] for (g,b,k),v in jobs.items() if (g<11)==(f=='data') for j in v)/
          json.loads((root/f/'manifest.json').read_text())['seconds'] for f in ('data','extension')])
    for g,n in [(0,16),(1,16),(2,16),(3,16),(4,32),(5,32),(idx(400),48),(idx(425),32),(idx(450),48)]:
        for b in ((18,) if g<6 else widths):
            ee=[sum(j.sig[0] for j in jobs[g,b,k])/4 for k in (0,1)]
            size=sum(x['bytes'] for x in json.loads((root/('data' if g<11 else 'extension')/'manifest.json').read_text())['files'] if x['g']==g and x['b']==b)/4
            rows.append(dict(g=g,c=COND[g],b=b,n=n,per_R=ee[0],per_B3=ee[1],allowance=1.25*sum(ee)*n,
                          pool_s=1.25*sum(ee)*n/v,bytes=n*size))
    return dict(rows=rows,v=v,reserve=1800,total=1800+sum(r['pool_s'] for r in rows),
        jobs=sum(r['n']*2 for r in rows),raw=sum(r['bytes'] for r in rows))
def export(data):
    js,jobs,gr=data
    allrows=[];pairs=[];long=[];seg=[];arms=[]
    header=['case','B','arm','port','seed','input']
    ep=[header+['K','stop','A','F','E','clock','pair_elapsed','effective','hold','idle','net_writes','raw_sha']]
    for j in js:
        for i,q in enumerate(j.boards):
            for t,s in enumerate(q.scores):
                ep.append([j.cond,j.b,j.arm,PORT[t],j.seed,format(i,'02b'),s.K,s.why,s.a,s.f,s.e,s.clock,s.wall,
                    s.v[0],s.v[2],s.v[3],s.v[4],sha(s.raw)])
    write('endpoints.csv',ep)
    for (g,b,k,t),ss in gr.items():
        meta=[COND[g],b,ARM[k],PORT[t]]
        row=stat(ss)
        allrows.append(meta+list(row.values()))
        if k:
            rr=gr[g,b,0,t];d=[s.K-r.K for s,r in zip(ss,rr)]
            pairs.append(meta+[mean(d),sum(x>0 for x in d),sum(x==0 for x in d),sum(x<0 for x in d),
                  *[mean(d[i:i+4]) for i in range(0,16,4)]])
        if g<4 and t>=2:
            done=[s for s in ss if s.K==100]
            long.append(meta+[len(done),*[fn(getattr(s,f) for s in done) if done else 'NA'
                        for f in ('e','wall') for fn in (min,mean,max)]])
            for c in (25,50,75,100):
                sample=[s for s in ss if s.K>=c]
                elapsed=[(s.events[c*2][1]-s.events[(c-25)*2][1])/(25*14*b*b) for s in sample]
                seg.append(meta+[c,len(sample),mean(elapsed) if elapsed else 'NA',
                    sum(c-25<=s.K<c for s in ss)])
    head=header[:4]
    write('means.csv',[head+list(row)]+allrows)
    write('paired.csv',[head+['deltaK','up','equal','down','r0','r1','r2','r3']]+pairs)
    write('long.csv',[head+'completed E_min E_mean E_max pair_s_min pair_s_mean pair_s_max'.split()]+long)
    write('segments.csv',[head+'through survivors services_per_D_per_K stopped_in_interval'.split()]+seg)
    for (g,b,k),arr in jobs.items():
        arms.append([COND[g],b,ARM[k],mean(j.sig[0] for j in arr),max(j.sig[0] for j in arr),
                  mean(max(s.wall for q in j.boards for s in q.scores) for j in arr)])
    write('cost.csv',[['case','B','arm','mean_E','max_E','mean_pair_elapsed_to_arm_end']]+arms)
    save('rank.json',json.dumps(rank(gr),indent=1)+'\n')
    save('budget.json',json.dumps(budget(jobs),indent=1)+'\n')
if __name__=='__main__':export(loadall())
