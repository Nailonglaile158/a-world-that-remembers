"""Unblind sealed packets. All summaries are deterministic; --check compares in memory."""
from verify_stage1 import *
import csv,io
def average(a):return sum(a)/len(a)
def ratio(n,d):return n/d if d else 'NA'
def total(vs):
    v=Counter()
    for vals in vs:
        for k,n in vals.items():
            if k in ('MAXREJ','MAXM','MAXSAME','PEAK','MSPAN'):v[k]=max(v[k],n)
            else:v[k]+=n
    return v
def extended(v):
    a=dict(v)
    a['EDGE_L_NEW']=v['EDGE_L']-v['LEFT_OLD'];a['EDGE_R_NEW']=v['EDGE_R']-v['RIGHT_OLD']
    a['C_union']=v['C1']+v['C2']+v['C12']
    a['EMPTY']=v['EMPTY_NEW']+v['EMPTY_OLD']
    a['EDGE']=v['EDGE_L']+v['EDGE_R']
    a['born']=v['EDGE_NEW']+v['EMPTY_NEW']+v['NEG_IN']+v['FLIP_IN']+v['X_IN']
    a['lost']=v['MCLEAR']+v['FLIP_OUT']+v['X_OUT']
    a['balance']=a['FIN']-a['INIT']-a['born']+a['lost']
    a['attempts']=a['AOK']+a['LOCKED']
    return a
def denom(k):
    if k in ('M2E','E2M','XM2E','XE2M'):return dict(M2E='MSINGLE',E2M='ESINGLE',XM2E='MX',XE2M='EX')[k]
    if k in ('FLIP_IN','FLIP_OUT','MSINGLE','ESINGLE'):return 'NOISE'
    if k in ('X_IN','X_OUT','MX','EX'):return 'XNOISE'
    if k in ('LOCKED','AOK','PHY'):return 'attempts'
    if k in ('INIT','FIN','PEAK','MSPAN','MAXREJ','MAXSAME','MAXM','balance','attempts','NOISE','XNOISE','born','lost'):return None
    return 'AOK'
def region(j,i):
    return j.cond[0] in 'WH' and (i<j.b or j.cond.startswith('H') and i%j.b in (0,j.b-1))
def field(j,i):
    if j.c not in (2,3):return ''
    if i in j.wound[2:]:return 'E'
    return 'I' if j.c==3 and i==j.wound[0] else ''
def write(name,rows,check):
    f=io.StringIO();out=csv.writer(f,lineterminator='\n')
    for row in rows:out.writerow(row)
    data=f.getvalue().encode()
    if name.endswith('.gz'):data=gzip.compress(data,compresslevel=4,mtime=0)
    if check:assert (P/name).read_bytes()==data,name
    else:(P/name).write_bytes(data)
def label(j):return [j.arm,j.cond,j.b,(j.seed%10000)//10,j.seed]
def stats(ss):
    n=len(ss);z=Counter(s.why for s in ss)
    return [n,sum(s.K for s in ss),average([s.K for s in ss]),z['KCAP']/n,sum(s.K>0 for s in ss)/n,
        *[z[h] for h in WHY[1:]],*[z[h]/n for h in WHY[1:]],sum(s.n==0 for s in ss),
        average([s.events[0][1] if s.n else s.a for s in ss]),sum(s.n for s in ss)]
def n2(c,b):
    if c<2:return 80 if b==18 else 64
    return [36,36,80,80,10,10,64,64,12,12,12,12][c-2]
def base(j):return 95 if j.k==2 else 37 if j.c<2 else 24 if j.c in (6,7) else 6 if j.c in (8,9) else 80
def e4(j):return max(s.e for q in j.boards for s in q.scores[:4])
def build(check):
    check_list('stage1/raw.sha256')
    jobs=sorted(packets(),key=lambda j:(j.k,j.c,j.b,j.seed))
    grouped=defaultdict(list);allports=defaultdict(list);meters=defaultdict(list)
    key='arm cond B r seed'.split()
    sig='E A F bursts clock rng0 rng1 rng2 rng3 rng4 rng5 base64roll actual64roll'.split()
    hdr=key+['input','port','K','stop','edges','E','A','F','bursts','clock','board_sha256','first_A_or_NA','censored']
    ends=[hdr];edges=[key+'input port seq E A F side phase left right x y out kind target exact ball dist1 dist2 LE_hex'.split()]
    neg=[hdr+['sequence_E_side_phase_data_votes']]
    wint=[key+'input port moment E M_current rejects max_reject max_idle open_runs_0_1 last_M_sources_0_1'.split()]
    prefixes=[key+['input','scope']+sig]
    mech=[key+['input','scope']+list(extended(dict.fromkeys(MKEY,0)))]
    hist=[key+['input','scope','metric']+list(range(1,65))+['65-127']+['%d-%d'%(2**k,2**(k+1)-1) for k in range(7,38)]]
    metric=[key+['input','scope','counter','n','denom','exposure','per_M']]
    exposure=[key+'input scope region a f ppm max_gap M_services max_streak max_reject max_same'.split()]
    damage_rows=[key+['c','old_hex','B_decode','distance','hole1','hole2','hole3']]
    for j in jobs:
        grouped[j.k,j.c,j.b].append(j);tag=label(j)
        prefixes.extend([tag+['ALL',scope,*s] for scope,s in [('group',j.group),('job',j.sig)]])
        if j.c in (2,3):
            c,w,*holes=j.wound
            damage_rows.append(tag+[c,'%03X'%w,*(TABLE[1][w] or ('NA','NA')),*holes])
        for u,q in enumerate(j.boards):
            src=tag+[format(u,'02b')]
            for k,s in enumerate(q.scores):
                for z in ('all',format(u,'02b')):allports[j.arm,j.cond,j.b,z,PORT[k]].append(s)
                start=src+[PORT[k]]
                row=start+[s.K,s.why,s.n,s.e,s.a,s.f,s.bursts,s.clock,sha(s.raw),s.events[0][1] if s.n else 'NA',int(s.n==0)]
                ends.append(row)
                if j.c in (8,9):
                    neg.append(row+[' '.join('%d/%d/%d/%d/%d'%(e[0],e[3],e[4],e[9],e[5]) for e in s.events)])
                for i,e in enumerate(s.events):edges.append(start+[i,*e[:-1],e[-1][:j.b*2].hex()])
                for i,w in enumerate(s.snaps):
                    if not w[0]:continue
                    def fmt(arr):return '/'.join(' '.join(map(str,arr[t:t+j.b])) for t in (0,18))
                    wint.append(start+[['first','stop'][i],*w[:5],fmt(w[5:41]),fmt(w[41:])])
            for t,m,ss in [('common',q.common,q.shared),('full',q.full,q.final)]:
                it=src+[t];prefixes.append(it+list(ss))
                if j.k:
                    meters[j.arm,j.cond,j.b,t].append(m.v)
                    v=extended(m.v)
                    mech.append(it+list(v.values()))
                    for name,a in v.items():
                        den=denom(name)
                        if den:metric.append(it+[name,a,den,v[den],ratio(1e6*a,v[den])])
                    for name,h in zip(('reject','same','M'),m.hist):hist.append(it+[name,*h])
                for area in (['all','G','nonG'] if j.cond[0] in 'WH' else ['all']):
                    cells=[x for i,x in enumerate(m.cells) if area=='all' or (area=='G')==region(j,i)]
                    a,f,g,occ,st,mr,mi=zip(*cells)
                    exposure.append(it+[area,sum(a),sum(f),ratio(1e6*sum(f),12*sum(a)),max(g),sum(occ),max(st),max(mr),max(mi)])
    def cells():
        yield key+'input scope cell G lock weight a f ppm gap M_services max_M max_reject max_same'.split()
        for j in jobs:
            for u,q in enumerate(j.boards):
                for name,m in [('common',q.common),('full',q.full)]:
                    for i,(a,f,*rest) in enumerate(m.cells):
                        yield label(j)+[format(u,'02b'),name,i,int(region(j,i)),field(j,i),j.wt[i],a,f,ratio(1e6*f,12*a),*rest]
    means=[['arm','cond','B','input','port','n','sumK','meanK','cap_rate','positive',*WHY[1:],
        *['p_'+x for x in WHY[1:]],'censored','first_A_or_censor_mean','edges']]
    for tag,ss in allports.items():means.append([*tag,*stats(ss)])
    for name,data in [('endpoints.csv',ends),('negatives.csv',neg),('edges.csv.gz',edges),('windows.csv.gz',wint),
        ('means.csv',means),('prefixes.csv',prefixes),('mechanisms.csv',mech),('rates.csv.gz',metric),
        ('histograms.csv.gz',hist),('cells.csv.gz',cells()),('regions.csv',exposure),('injury.csv',damage_rows)]:
        write(name,data,check)
    agg=[['arm','cond','B','scope']+mech[0][7:]]
    for tag,vs in meters.items():agg.append([*tag,*extended(total(vs)).values()])
    write('mechanism_groups.csv',agg,check)
    diag=[['cond','B','r','seed','port','scope','dK','dQ','K_B','K_noU','stop_B','stop_noU',
          'dMvis','dMvis_perM','dMaxReject','dMaxSame','dReject','dReject_perM','boards_end_equal']]
    for c in (0,2,4,5):
        for j,h in zip(grouped[1,c,18],grouped[2,c,18]):
            assert j.seed==h.seed
            for t in ('full','common'):
                v,w=[total(getattr(q,t).v for q in item.boards) for item in (j,h)]
                for k in range(2,6):
                    x,y=[[q.scores[k] for q in z.boards] for z in (j,h)]
                    a=stats(x);d=stats(y)
                    rate=lambda name:1e6*(v[name]/v['AOK']-w[name]/w['AOK'])
                    diag.append(label(j)[1:]+[PORT[k],t,a[2]-d[2],a[3]-d[3],a[2],d[2],
                          *[' '.join(s.why for s in z) for z in (x,y)],v['MVIS']-w['MVIS'],rate('MVIS'),
                          v['MAXREJ']-w['MAXREJ'],v['MAXSAME']-w['MAXSAME'],v['REJECT']-w['REJECT'],rate('REJECT'),
                          sum(l.raw==r.raw for l,r in zip(x,y))])
    write('diagnostic.csv',diag,check)
    compare=[['cond','B','pair','B.m-R.m','B.d-R.d','R.d-R.m','B.d-B.m','interaction',
            'd_first_R','d_first_B','d_error_earlier_R','d_error_earlier_B','only_d_cap_R','only_d_cap_B','silent_R','silent_B']]
    for (k,c,b),arr in grouped.items():
        if k:continue
        for t in (2,3):
            rm,rd,bm,bd=[allports[a,COND[c],b,'all',PORT[h]] for a in ARM[:2] for h in (t,t+2)]
            x,y,z,w=[stats(ss)[2] for ss in (rm,rd,bm,bd)]
            compare.append([COND[c],b,PORT[t][:2],z-x,w-y,y-x,w-z,w-z-y+x,*[
                sum(test(m,d) for m,d in zip(ms,ds)) for test in (
                lambda m,d:d.n>0 and (not m.n or d.events[0][0]<m.events[0][0]),
                lambda m,d:d.why in ('order','tie','data') and d.e<m.e,
                lambda m,d:d.K==25 and m.K!=25,lambda m,d:m.n+d.n==0)
                for ms,ds in ((rm,rd),(bm,bd))]])
    write('comparison.csv',compare,check)
    costs=[['arm','cond','B','n','E4','E6','tau','bytes','mean_E6','base125','n2','projected_events','at_v_seconds','projected_bytes','sum_board_E4','sum_board_E6']]
    m=jread('manifest.json');e6=sum(j.sig[0] for j in jobs);e_4=sum(map(e4,jobs));speed=e6/m['seconds']
    for (k,c,b),arr in grouped.items():
        a=sum(map(e4,arr));f=sum(j.sig[0] for j in arr);n=0 if k==2 else n2(c,b)
        floor=1250000*base(arr[0]);size=sum(j.size for j in arr)
        costs.append([ARM[k],COND[c],b,len(arr),a,f,(f-a)/a,size,f/4,floor,n,n*max(f/4,floor),f/speed,n*size/4,
                    *[sum(max(s.e for s in q.scores[:t]) for j in arr for q in j.boards) for t in (4,6)]])
    write('costs.csv',costs,check)
    blocks=[['j','B','r','pid_index','n','E6','bytes','seconds','worker_events_per_s']]
    for z in m['blocks']:
        g,b,r=z['key'];arr=[j for j in jobs if j.seed==5221000000000+10000000*g+10000*b+10*r]
        ev=sum(j.sig[0] for j in arr)
        blocks.append([g,b,r,z['worker'],len(arr),ev,sum(j.size for j in arr),z['wall'],ev/z['wall']])
    write('blocks.csv',blocks,check)
    assert sum(c[10] for c in costs[1:])==2832
    return jobs,allports,meters,costs,diag
if __name__=='__main__':build('--check' in sys.argv)
