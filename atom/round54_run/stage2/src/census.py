from base import *
from verify_r54_s1 import TABLE
from collections import Counter,defaultdict
import csv
def csvout(name,header):
    f=(P/(name+'.csv')).open('x',newline='')
    w=csv.writer(f);w.writerow(header.split())
    return w.writerow
def ppm(n,d):return 'NA' if not d else round(n*1e6/d,6)
def census(js):
    endpoint=csvout('ports','condition B arm seed input port K why length e a f bursts clock board_sha')
    neg=csvout('negative','condition B arm seed input port K oldPass newPass why edges firstEvent stopEvent')
    curves=csvout('Z','condition B arm seed Z '+ ' '.join('Zge'+str(k) for k in range(1,26)))
    cell=csvout('cells','condition B arm seed input cut area a f ppm maxGap Mvis maxM maxReject maxIdle')
    divergence=csvout('divergence','condition B arm seed input pair event side m d row0 row1')
    windows=csvout('slices','condition B arm seed input port point event AdivD side target exact r1 r2 otherCenters abstain M markSources row')
    meter=csvout('mechanisms','condition B arm seed input cut key numerator denominator ppm')
    detail=csvout('six_ports','condition B arm input port mean Q atLeastOne censored meanStopAdivD order tie data KCAP timeout H_safe')
    pools=defaultdict(list);meters=defaultdict(Counter);negcount=defaultdict(Counter)
    def slice0(key,name,e,a,z,target,w,orig,table):
        hist=Counter(table[x] for x in w)
        correct=[hist[target,i] for i in range(3)]
        marks=w.count(0xaba) if key[2]=='C' else 0
        origins='.'.join(str((orig>>(3*i))&7) for i,x in enumerate(w) if x==0xaba) if marks else ''
        windows(key+[name,e,a/(14*len(w)**2),z,target,*correct,len(w)-hist[None]-sum(correct),hist[None],marks,origins,struct.pack('<%dH'%len(w),*w).hex()])
    for j in js:
        c,b,k=j.cond,j.b,j.arm
        isneg=c in ('NB','NN','NB0','PNB')
        zero=c=='NN' or c=='NB' and (k=='R' or b==18)
        if isneg:
            Z=max(s.K for q in j.boards for s in q.scores[2:])
            curves([c,b,k,j.seed,Z]+[int(Z>=t) for t in range(1,26)])
        for u,q in enumerate(j.boards):
            base=[c,b,k,j.seed,format(u,'02b')]
            for p,s in enumerate(q.scores):
                key=base+[PORT[p]]
                endpoint(key+[s.K,s.why,s.n,s.e,s.a,s.f,s.bursts,s.clock,sha(s.raw)])
                for who in (u,4):pools[c,b,k,who,p].append((s.why,s.K,s.a))
                if isneg and p>=2:
                    neg(key+[s.K,int(not s.K),int(s.K<(1 if zero else 25)),s.why,s.n,s.events[0][0] if s.n else '',s.e])
                    n=negcount[c,b,k];n['total']+=1;n['old']+=s.K>0;n['new']+=s.K>=(1 if zero else 25);n['cap']+=s.K==25
                for t,x in enumerate(s.events):
                    bad=t==s.n-1 and s.why in ('tie','data','order')
                    if t<3 or bad:
                        slice0(key,'firstError' if bad else t+1,x[0],x[1],x[3],x[11],struct.unpack('<%dH'%b,x[-1][:b*2]),s.origins[t],TABLE[j.k])
                for z in (0,1):
                    off=(3*(p%2)+7*z)*b*b*2
                    origins=sum(v<<(3*i) for i,v in enumerate(s.snaps[1][41+18*z:41+18*z+b]))
                    seq=[e for e in s.events if e[3]==z]
                    word=seq[-1][11] if seq else -1
                    slice0(key,'stop',s.e,s.a,z,word,struct.unpack_from('<%dH'%b,s.raw,off),origins,TABLE[j.k])
            for t in range(2):
                e,w,m,d=q.div[4*t:4*t+4]
                y=t*36
                divergence(base+[2+t,e,w%2 if e else '',m,d]+[struct.pack('<%dH'%b,*q.sides[i:i+b]).hex() if e else '' for i in (y,y+18)])
            for cut,info in [('full',q.full),('common',q.common)]:
                v=info.v
                if j.k:
                    meters[c,b,cut].update(v)
                    for name,num in v.items():
                        den='AOK'
                        if name in ('FLIP_IN','FLIP_OUT','MSINGLE','ESINGLE'):den='NOISE'
                        if name in ('X_IN','X_OUT','MX','EX'):den='XNOISE'
                        if name in ('M2E','E2M','XM2E','XE2M'):den=dict(M2E='MSINGLE',E2M='ESINGLE',XM2E='MX',XE2M='EX')[name]
                        h=v[den]
                        if name in 'MAXREJ MAXSAME MAXM PEAK MSPAN INIT FIN'.split():h=0
                        meter(base+[cut,name,num,h,ppm(num,h)])
                agg=defaultdict(list)
                for ix,vals in enumerate(info.cells):
                    sub=c.lstrip('L')
                    G=sub[0] in 'WH' and (ix<b or sub[0]=='H' and ix%b in (0,b-1))
                    agg['G' if G else 'rest'].append(vals);agg['all'].append(vals)
                    a,f,*more=vals
                    cell(base+[cut,ix,a,f,ppm(f,12*a),*more])
                for name,items in agg.items():
                    a,f,gap,M,streak,rej,idle=[(sum if h in (0,1,3) else max)(w) for h,w in enumerate(zip(*items))]
                    cell(base+[cut,name,a,f,ppm(f,12*a),gap,M,streak,rej,idle])
    for (c,b,k,u,p),s in sorted(pools.items()):
        t=Counter(x[0] for x in s);n=len(s)
        detail([c,b,k,'all' if u==4 else format(u,'02b'),PORT[p],sum(x[1] for x in s)/n,t['KCAP']/n,sum(x[1]>0 for x in s)/n,t['KCAP'],sum(x[2] for x in s)/(14*b*b*n)]+[t[z] for z in WHY[1:7]])
    return pools,meters,negcount
