from common import *
from extension import p_at,idx,refine
from collections import Counter,defaultdict
import itertools,csv,gzip
assert __debug__
def tables():
    result=[]
    for arm in range(2):
        t=[None]*4096
        for q,a,c in itertools.product(range(2),repeat=3):
            w=(q*0xcdc ^ a*0xc33 ^ c*0x3d2) if arm else 9*q+194*a+784*c+3072*(a^c)
            for d in range(3):
                for comb in itertools.combinations([k for k in range(12) if arm or k not in (0,2,3,5)],d):
                    x=w^sum(1<<bit for bit in comb)
                    assert t[x] is None
                    t[x]=(4*q+2*a+c,d)
        assert sum(i is not None for i in t)==(632 if arm else 296)
        result.append(t)
    return result
TABLE=tables()
mask=(1<<64)-1
gamma=0x9e3779b97f4a7c15
def mix(x):
    x=((x^(x>>30))*0xbf58476d1ce4e5b9)&mask
    x=((x^(x>>27))*0x94d049bb133111eb)&mask
    return x^(x>>31)
def damage(j):
    b=j.b
    state=mix(j.seed+5)
    if j.c!=1:
        assert j.wound==[-1]*5
        return state,{}
    def pick(n):
        nonlocal state
        state=(state+gamma)&mask
        return int(((mix(state)>>11)*2.**-53)*n)
    c=pick(b*b)
    while True:
        word=pick(4096)
        if not word&36 and (TABLE[0][word] is None or TABLE[0][word][1]!=0):break
    holes=[]
    while len(holes)<3:
        g=pick(b*b)
        if g!=c and g not in holes:holes.append(g)
    assert [c,word]+holes==j.wound
    w={i:0xaaa if j.k else 36 for i in holes}

    return state,{((l*b+(b-1-g//b if l%2 else g//b))*b+g%b):v for g,v in w.items() for l in range(14)}
def validate_stream(j,sig,last):
    e,a,f,x,t,*st=sig
    assert e==a+f-3*x and 0<=4*x<=f and t>0
    assert not x and st[4]==mix(j.seed+4)
    for h,n in enumerate((f-4*x,a,e,e)):assert st[h]==(mix(j.seed+h)+gamma*n)&mask
    assert st[5]==last
def score(j,q,u,k,s,locks):
    b=j.b;D=14*b*b
    assert len(s.raw)==D*2 and s.e==s.a+s.f-3*s.bursts and s.e<=q.final[0]
    assert 0<s.clock<=q.final[4] and s.n<=2*j.cap+1 and s.why!='live'
    board=struct.unpack('<%dH'%D,s.raw)
    assert max(board)<4096 and all(board[i]==w for i,w in locks.items())
    tab=TABLE[bool(j.k)]
    prev=[0,0];K=last=0;why=None;source=u;before=(0,0,0)
    for h,row in enumerate(s.events):
        e,a,f,z,p,l,r,x,y,d,kind,target,m,dc,n1,n2,cut=row
        assert not why and z in (0,1) and p==1-prev[z] and kind in (0,1,4)
        prev[z]=p
        assert before[0]<=e<=s.e and before[1]<=a<=s.a and before[2]<=f<=s.f
        assert a-last<=1024*D and (a-last<1024*D or not kind)
        assert (a+f-e)%3==0 and 0<=a+f-e<=3*s.bursts
        before=e,a,f
        w=struct.unpack('<%dH'%b,cut[:2*b])
        assert not any(cut[2*b:]) and max(w)<4096
        start=(7*z+3*(k%2))*b*b
        if e==s.e:assert board[start:start+b]==w
        assert all(v==locks.get(start+t,v) for t,v in enumerate(w))
        dist=Counter(tab[v] for v in w)
        if k<2:
            parts=[[v>>shift for v in w if (v>>shift)&5==p] for shift in (0,3)]
            A,B=map(len,parts);X,Y=[sum(v>>1&1 for v in part) for part in parts]
            assert min(A,B)*4>=3*b
            out=-1 if 2*X==A or 2*Y==B else 2*(2*X>A)+(2*Y>B)
        else:
            votes=[sum(dist[4*p+i,h] for h in range(1 if k<4 else 3)) for i in range(4)]
            A=B=max(votes);assert 2*A>b
            out=votes.index(A);X=out//2*A;Y=out%2*A
        assert (A,B,X,Y,out)==(l,r,x,y,d)
        assert target==(-1 if d==-1 else 4*p+d)
        assert (m,n1,n2)==tuple(dist[target,h] for h in range(3)) and dc==m+n1+n2
        nxt=2*(1-(source//2)*(source%2))+source//2
        if z!=h%2:why='order'
        elif d<0:why='tie'
        elif d!=nxt:why='data'
        else:
            if z:source=d
            elif h:K+=1
            last=a
            if K==j.cap:why='KCAP'
    if why:assert before==(s.e,s.a,s.f)
    elif s.a-last==1024*D:why='timeout'
    elif s.a==65536*D:why='H_safe'
    assert why==s.why and K==s.K
    return K

def measure(v,sig,k):
    assert v[0]+v[1]==sig[1] and v[2]<=v[3]<=v[0]
    assert v[4]>=v[0]-v[3] and v[4]<=3*(v[0]-v[3])
    if k:assert sum(v[6:])==v[0] and not v[5] and v[4]+v[3]==v[0]
def audit(folder):
    pin()
    path=root/folder
    m=json.loads((path/'manifest.json').read_text());lock=json.loads((path/'lock.json').read_text())
    assert digest(path/'lock.json')==m['lock']
    if folder in ('data','replay'):
        for f in [orig/'atom.c',orig/'atom.h',src/'pool.c',src/'r.inc',src/'common.py',src/'build.py',src/'launch.py',src/'b.c',r50]:
            assert digest(f)==lock['files'][f.name]
        assert m['extra']==extend(path)
        want=ledger(range(11 if m['extra'] else 10))
    else:
        assert digest(src/'extension.py')==lock['launch'] and digest(src/'pool.c')==lock['pool'] and digest(orig/'atom.c')==lock['atom']
        grid=list(range(225,401,25))
        if any(s.K for r in range(4) for j in readpair(path,idx(400),18,r) if j.k for q in j.boards for s in q.scores[4:]):
            grid+=list(range(425,601,25))
        assert grid==m['grid'] and refine(path,grid)==m['fine']
        want=ledger(map(idx,sorted(grid+m['fine'])))
    assert sorted((x['g'],x['b'],x['r']) for x in m['files'])==sorted(want)
    for x in m['files']:
        f=path/x['file'];assert digest(f)==x['sha'] and f.stat().st_size==x['bytes']
    for g,b,r in want:
        pair=list(readpair(path,g,b,r))
        assert pair[0].group==pair[1].group and pair[0].group[0]==min(j.sig[0] for j in pair)
        for a,h in zip(pair[0].boards,pair[1].boards):assert a.shared==h.shared and a.shared[0]==min(a.final[0],h.final[0])
        for j in pair:
            last,locks=damage(j)
            wt=[1/int(j.cond[1]) if j.cond[0] in 'WH' and (i<b or j.cond[0]=='H' and i%b in (0,b-1)) else 1. for i in range(b*b)]
            norm=b*b/math.fsum(wt)
            assert max(abs(w*norm-v) for w,v in zip(wt,j.weights))<=1e-12
            for sig in (j.sig,j.group):validate_stream(j,sig,last)
            assert j.sig[0]==max(q.final[0] for q in j.boards)
            for u,q in enumerate(j.boards):
                for v,sig in ((q.common,q.shared),(q.full,q.final)):
                    validate_stream(j,sig,last);measure(v,sig,j.k)
                assert all(x<=y for x,y in zip(q.common,q.full))
                assert q.final[0]==max(s.e for s in q.scores)
                for t,s in enumerate(q.scores):
                    score(j,q,u,t,s,locks);measure(s.v,(s.e,s.a),j.k)
                    assert all(x<=y for x,y in zip(s.v,q.full))
                    assert 0<s.wall
            yield j
def zero():
    rows=[json.loads(x) for x in gzip.open(root/'zero/cases.jsonl.gz')]
    assert len(rows)==10114 and len({r['spec']['seed'] for r in rows})==10114
    assert all(str(r['spec']['seed']).startswith('5330') for r in rows)
    assert not set(r['spec']['seed'] for r in rows)&set(seedof(*z)+i for z in ledger(range(91)) for i in range(6))
    for r in rows:
        assert r['closed'] and len(r['gains'])==6
        assert (r['period']==1)==(not r['cycle_active'])
    return rows
def check():
    if (root/'SHA256SUMS.txt').exists():
        for l in (root/'SHA256SUMS.txt').read_text().splitlines():
            h,f=l.split('  ',1);assert digest(root/f)==h,f
    for p in ['data','extension']:
        jobs=list(audit(p));print(p,len(jobs),'jobs',sum(s.why=='H_safe' for j in jobs for q in j.boards for s in q.scores),'H_safe')
    z=zero()
    print(len(z),'zero fixtures',sum(r['total'] for r in z),'services',sum(not r['active'] for r in z),'absorptions')
if __name__=='__main__':check()
