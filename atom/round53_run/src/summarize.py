"""Only after opening. Write exhaustive tables and verify both blind directions."""
from verify_r53_s1 import *
from decision import judge
import csv,runpy
from fractions import Fraction as F
def csvout(name,header):
    f=(P/(name+'.csv')).open('x',newline='')
    w=csv.writer(f);w.writerow(header.split())
    return w.writerow
def put(name,obj):
    with (P/name).open('x') as f:json.dump(obj,f,sort_keys=True,indent=1);f.write('\n')
def checkblind(js):
    d=jread('opened.json')
    assert d['stage']==1 and d['blind']==digest(P/'blind.sha256')
    assert d['sha256']==json.loads((ROOT/'custody/s1.commit').read_text())['sha256']
    an=jread('blind.json')
    table={(x['c'],x['a'],x['p']):x for x in an['rows']}
    for i,h,z in an['contrasts']:assert an['rows'][i]['sumK']-an['rows'][h]['sumK']==z
    rows={};causes=defaultdict(Counter)
    for j in js:
        for p in range(6):
            key=(j.cond,j.b,j.arm,p)
            rows.setdefault(key,[None]*4)[j.seed%10000//10]=[q.scores[p].K for q in j.boards]
            causes[key].update(q.scores[p].why for q in j.boards)
    for (c,b,a,p),env in rows.items():
        g,x,y=d['cells'][f'{COND.index(c)}.{b}']
        z=table.pop((g,x if a=='R' else y,p))
        assert sorted(env)==sorted(z['env'].values()) and z['stops']==causes[c,b,a,p]
        assert sum(map(sum,env))==z['sumK']
        if (c,b,'R',p) in rows and (c,b,'C',p) in rows:
            other='C' if a=='R' else 'R'
            assert sum(z['diff'][y if a=='R' else x])==z['sumK']-sum(map(sum,rows[c,b,other,p]))
    assert not table
    return judge(rows)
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
                for who in (u,4):pools[c,b,k,who,p].append(s)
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
        t=Counter(x.why for x in s);n=len(s)
        detail([c,b,k,'all' if u==4 else format(u,'02b'),PORT[p],sum(x.K for x in s)/n,t['KCAP']/n,sum(x.K>0 for x in s)/n,t['KCAP'],sum(x.a for x in s)/(14*b*b*n)]+[t[z] for z in WHY[1:7]])
    return pools,meters,negcount
def budget(js):
    plan=runpy.run_path(str(ROOT.parent/'round53/plan.py'))
    assert digest(ROOT.parent/'round53/plan.py')=='c228ecaa6395c5894fe0cf8f07c7cab96c5c53b42f99dcb68c6fe7b80cb76512'
    m=jread('manifest.json')
    spent={tuple(h['key']):h['wall'] for h in m['blocks']}
    e4=lambda j:max(s.e for q in j.boards for s in q.scores[:4])
    e6=lambda j:j.sig[0]
    t=sum(map(e6,js));v1=t/m['seconds']/1e6;v=min(30,v1)
    raw=csvout('work','seed condition B arm E4 E6 A F burst bytes lastPorts blockSecondsShared')
    for j in js:
        wall=spent[j.seed//10000000%10,j.b,j.seed%10000//10]
        ends=' '.join(str(i)+'/'+PORT[k] for i,q in enumerate(j.boards) for k,s in enumerate(q.scores) if s.e==e6(j))
        raw([j.seed,j.cond,j.b,j.arm,e4(j),*j.sig[:4],j.size,ends,wall])
    track=[];cost=0
    for g,b,labels,n,prior in plan['rows']():
        group=[j for j in js if j.b==b and j.cond+'.'+j.arm in labels.split()]
        assert len(group)==len(labels.split())*4
        observed=F(sum(map(e6,group)),4000000)
        amount=max(prior,observed)*n;cost+=amount
        track.append([g,b,labels,n,sum(map(e4,group)),sum(map(e6,group)),sum(j.sig[1] for j in group),sum(j.sig[2] for j in group),sum(j.size for j in group),float(prior),float(observed),float(amount)])
    assert sum(x[5] for x in track)==t
    nonpool=10
    amounts={'gate1':json.loads((ROOT/'gate1/verdict.json').read_text())['charge'],'pool':m['seconds'],'parser':jread('structure.json')['seconds'],'oracle':jread('witness.json')['seconds'],'blind':jread('blind_time.json')['seconds']}
    # Use wall time since start as an upper envelope for the archive, verification and reporting.
    done=amounts['gate1']+time.time()-m['start_unix']
    assert done>=sum(amounts.values())-1
    minutes=1.25*float(cost)/(60*v)
    total=done/60+nonpool+minutes
    return dict(cells=track,cost=float(cost),v1=v1,v=v,components=amounts,spent=done,E4=sum(map(e4,js)),E6=t,nonpool=nonpool,pool2=minutes,total=total,under100=total<=100,under120=total<=120)
def main():
    assert (P/'opened.json').exists()
    check_list('stage1/blind.sha256')
    js=list(packets())
    checks=checkblind(js)
    put('checks.json',checks)
    pools,mechanisms,neg=census(js)
    put('tables.json',{'scores':[[*key,dict(Counter(x.why for x in data)),sum(x.K for x in data),sum(x.K>0 for x in data)] for key,data in pools.items() if key[3]==4],
                       'mechanisms':[[*key,v] for key,v in mechanisms.items()],'negative':[[*key,v] for key,v in neg.items()]})
    run=budget(js)
    put('budget.json',run)
    print('checks',len(checks),'fail',[x for x in checks if not checks[x]],'total',run['total'])
if __name__=='__main__':main()
