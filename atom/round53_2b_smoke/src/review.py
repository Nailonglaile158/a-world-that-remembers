from run import *
import csv,collections
from statistics import mean,median
def write(name,rows):
    with (P/(name+'.csv')).open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0]));wr.writeheader();wr.writerows(rows)
codes=[(0,3856,3266,978,9,3865,3275,987),L]
def decode(t,x):
    ds=[(bin(x^z).count('1'),j) for j,z in enumerate(codes[t]) if t or not ((x^z)&45)]
    winners=[(d,k) for d,k in ds if d<=2]
    assert len(winners)<=1
    return winners[0] if winners else (3,-1)
lookup=[[decode(i,x) for x in range(4096)] for i in range(2)]
assert [sum(d<3 for d,z in T) for T in lookup]==[296,632]
def check(j,q,u,t,s,edges,base):
    b=j.b;D=14*b*b;tab=lookup[int(j.k>0)]
    src=u;prev=[0,0];K=0;last=0;why=None;first=[]
    for i,row in enumerate(s.events):
        e,a,f,z,ph,l,r,x,y,out,kind,target,m,d,one,two,raw=row
        assert not why and last<=a<=s.a and a-last<=1024*D and ph==1-prev[z]
        assert e<=s.e and f<=s.f and target==(4*ph+out if out>=0 else -1)
        words=struct.unpack('<%dH'%b,raw[:2*b]);dd=[tab[v] for v in words]
        if t>=2:
            assert out>=0 and [sum(k==target and v==j0 for v,k in dd) for j0 in range(3)]==[m,one,two]
            assert d==m+one+two and l==r==(m if t<4 else d) and l*2>b
        else:
            aa=[(v>>1)&1 for v in words if (v&5)==ph];bb=[(v>>4)&1 for v in words if (v>>3&5)==ph]
            assert (len(aa),len(bb),sum(aa),sum(bb))==(l,r,x,y) and 4*min(l,r)>=3*b
            assert out==(-1 if x*2==l or y*2==r else 2*(2*x>l)+int(2*y>r))
        prev[z]=ph
        v=(2,2,3,1)[src]
        if z!=i%2:why='order'
        elif out<0:why='tie'
        elif v!=out:why='data'
        else:
            if z:src=v
            elif i:K+=1
            last=a;first.append(a/D)
            if K==25:why='KCAP'
        edges.append(dict(**base,port=PORT[t],idx=i+1,A=a,F=f,event=e,side=z,q=ph,out=out,hard=m,one=one,two=two,correct=int(why in (None,'KCAP')),raw=raw[:2*b].hex()))
    assert K==s.K and (why or 'timeout')==s.why
    if why:assert s.e==s.events[-1][0]
    else:assert s.a-last==1024*D
    raw=struct.unpack('<%dH'%D,s.raw)
    if j.c in (2,3):
        for i,w in enumerate(raw):
            l,k=divmod(i,b*b);x,y=divmod(k,b);cell=(b-1-x if l%2 else x)*b+y
            if cell in j.wound[2:]:assert w==(0xaaa if j.k else 36)
            if j.c==3 and cell==j.wound[0]:assert w==j.wound[1]
    ds=[tab[w][0] for w in raw]
    return dict(**base,port=PORT[t],K=s.K,why=s.why,events=s.n,A=s.a,F=s.f,exact=ds.count(0)/D,ball=1-ds.count(3)/D,first=first[0] if first else '',second=first[1] if len(first)>1 else '',third=first[2] if len(first)>2 else '',rawsha=sha(s.raw))
def review(group):
    ep=[];edges=[];meters=[];frames=[];summary=[]
    for j in jobs(group):
        for u,q in enumerate(j.boards):
            base=dict(cond=j.cond,b=j.b,arm=j.arm,seed=j.seed,input=format(u,'02b'))
            v=q.full.v
            assert v['AOK']+v['LOCKED']==q.final[1]
            if j.k:
                assert v['FIN']==v['INIT']+sum(v[k] for k in ('EDGE_NEW','EMPTY_NEW','NEG_IN','FLIP_IN','X_IN'))-sum(v[k] for k in ('MCLEAR','FLIP_OUT','X_OUT'))
                if j.c not in (8,9):assert v['REJECT']==sum(v[k] for k in ['BREF','BMIX','BSPLIT','C1','C2','C12'])
            meters.append(dict(**base,**v,common_a=q.common.v['AOK'],common_reject=q.common.v['REJECT']))
            for a,ok,re,mix,split,ref,exact,ball,reach in q.frames:
                if a:frames.append(dict(**base,T=a//(14*j.b*j.b),AOK=ok,reject=re,mix=mix,split=split,refuse=ref,exact=exact,ball=ball,reach=reach))
            for t,s in enumerate(q.scores):
                ep.append(check(j,q,u,t,s,edges,base))
    for name,x in [('endpoints',ep),('edges',edges),('meters',meters),('frames',frames)]:write(group+'_'+name,x)
    for c,b,k in sorted({(r['cond'],r['b'],r['arm']) for r in ep}):
        take=lambda ls:[r for r in ls if (r['cond'],r['b'],r['arm'])==(c,b,k)]
        e=take(ep);m=take(meters)
        row=dict(cond=c,b=b,arm=k,n=len(m)//4,boards=len(m))
        for port in PORT:
            s=[r for r in e if r['port']==port]
            row[port]=mean(r['K'] for r in s)
            row[port+'pos']=sum(r['K']>0 for r in s)
            for key in ('first','second','third'):
                times=[r[key] for r in s if r[key]!='']
                row[port+key]=median(times) if times else ''
                row[port+key+'n']=len(times)
            for why in WHY[1:]:row[port+why]=sum(r['why']==why for r in s)
            if port=='P2d':row.update(exact=100*mean(r['exact'] for r in s),ball=100*mean(r['ball'] for r in s))
        for col,den in [('REJECT','AOK'),('common_reject','common_a'),('BSPLIT','AOK'),('BMIX','AOK'),('BREF','AOK')]:
            row[col]=100*sum(r[col] for r in m)/sum(r[den] for r in m)
        summary.append(row)
    write(group+'_summary',summary)
    return summary
if __name__=='__main__':
    for g in sys.argv[1:]:
        for s in review(g):
            print(s['cond'],s['b'],s['arm'],s['P2d'],s['P3d'],round(s['REJECT'],3),round(s['ball'],2))
