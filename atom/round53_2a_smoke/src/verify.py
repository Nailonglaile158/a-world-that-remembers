"""Offline Python check on packet bytes only. Use -B. No writes, no worker launch."""
from pathlib import Path
from types import SimpleNamespace as NS
from collections import Counter,defaultdict
import csv,struct,json,hashlib,math,itertools,sys
root=Path(__file__).resolve().parents[1]
assert __debug__
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
ARM=['R','A1','A2'];PORT='P2s P3s P2m P3m P2d P3d'.split()
COND='S X E IE W3 H3 unused6 unused7 NegB NegN W2 H2'.split()
WHY='live order tie data KCAP timeout H_safe'.split()
METER='effective locked hole hole_illegal empty accepted accepted_illegal extra child blocked parent hole_changed hole_illegal_changed'.split()
def parse(data):
    pos=0
    def get(fmt):
        nonlocal pos
        s=struct.Struct('<'+fmt)
        r=s.unpack_from(data,pos);pos+=s.size
        return r
    seed,b,c,k,*wound=get('Q8i')
    j=NS(seed=seed,b=b,c=c,k=k,key=(seed,b,c,k),arm=ARM[k],cond=COND[c],wound=wound,sig=get('4Qd8Q'),group=get('4Qd8Q'),
        weights=get('%dd'%(b*b)),boards=[])
    for u in range(4):
        q=NS(shared=get('4Qd8Q'),final=get('4Qd8Q'),common=get('13Q'),full=get('13Q'),scores=[])
        for t in range(6):
            e,a,f,bursts,clock,K,why,n=get('4Qd3i4x')
            events=[get('3Q13i36s') for _ in range(n)]
            raw,=get('%ds'%(28*b*b))
            q.scores.append(NS(e=e,a=a,f=f,bursts=bursts,clock=clock,K=K,why=WHY[why],n=n,events=events,raw=raw))
        j.boards.append(q)
    assert pos==len(data);return j
def tables():
    tab=[None]*4096
    for idx in range(8):
        a,c=idx//2%2,idx%2
        w=9*(idx//4)+194*a+784*c+3072*(a^c)
        for d in range(3):
            for err in itertools.combinations([1,4,6,7,8,9,10,11],d):
                h=w^sum(1<<t for t in err)
                assert tab[h] is None
                tab[h]=(idx,d)
    assert tab.count(None)==3800
    return [tab]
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
    if j.c not in (2,3):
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
    w={i:36 for i in holes}
    if j.c==3:w[c]=word
    return state,{((l*b+(b-1-g//b if l%2 else g//b))*b+g%b):v for g,v in w.items() for l in range(14)}
def validate_stream(j,sig,last):
    e,a,f,x,t,*st=sig
    assert e==a+f-3*x and 0<=4*x<=f and t>0
    if j.c!=1:assert not x and st[4]==mix(j.seed+4)
    for h,n in enumerate((f-4*x,a,e,e)):assert st[h]==(mix(j.seed+h)+gamma*n)&mask
    assert st[5]==last
def score(j,q,u,k,s,locks):
    b=j.b;D=14*b*b
    assert len(s.raw)==D*2 and s.e==s.a+s.f-3*s.bursts and s.e<=q.final[0]
    assert 0<s.clock<=q.final[4] and s.n<=51 and s.why!='live'
    board=struct.unpack('<%dH'%D,s.raw)
    assert max(board)<4096 and all(board[i]==w for i,w in locks.items())
    tab=TABLE[0]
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
            if K==25:why='KCAP'
    if why:assert before==(s.e,s.a,s.f)
    elif s.a-last==1024*D:why='timeout'
    elif s.a==65536*D:why='H_safe'
    assert why==s.why and K==s.K
    return K

def audit(folder='data'):
    out=root/folder
    manifest=json.loads((out/'manifest.json').read_text())
    assert sha(out/'lock.json')==manifest['lock']
    lock=json.loads((out/'lock.json').read_text())
    assert all(sha(root/f)==h for f,h in lock['files'].items())
    assert sha(out/'zero.csv')==lock['gate']
    cases=set()
    for a,b,t,y,u,ok,active,*ks in (list(map(int,row)) for row in list(csv.reader((out/'zero.csv').open()))[1:]):
        assert ok==1 and active==8 and ks==[7]*4
        cases.add((a,b,t,y,u))
    assert cases=={(a,b,t,y,u) for b in (6,10,14,18) for a in range(3) for t in range(15 if b==18 else 4)
                      for y in range(2) for u in range(4)}
    assert len(manifest['blocks'])==len(lock['keys'])==44
    labels={x['file']:x for x in manifest['blocks']}
    bykey={};paired=defaultdict(list);groups=defaultdict(list)
    for g,b,r,keys in lock['keys']:
        assert 0<=r<4 and b in ((10,14,18) if g==0 else (6,10,14,18) if g==5 else (18,))
        seed=5310000000000+g*10000000+10000*b+10*r
        assert keys==[[seed,b,c,k] for c in ((0,),(1,),(2,3),(10,11),(4,5),(8,9))[g] for k in range(3)]
        f=out/('g%d-B%02d-r%d.bin'%(g,b,r));h=labels.pop(f.name)
        assert sha(f)==h['sha'] and f.stat().st_size==h['size']
        with f.open('rb') as stream:
            for key in keys:
                n,=struct.unpack('<I',stream.read(4));assert 0<n<=640*1024
                j=parse(stream.read(n));assert list(j.key)==key and j.key not in bykey
                bykey[j.key]=j
                last,locks=damage(j)
                weights=[1/int(j.cond[1]) if j.cond[0] in 'WH' and (i<b or j.cond[0]=='H' and i%b in (0,b-1)) else 1. for i in range(b*b)]
                norm=b*b/math.fsum(weights)
                assert max(abs(w*norm-v) for w,v in zip(weights,j.weights))<=1e-12
                assert abs(math.fsum(j.weights)/(b*b)-1.)<=1e-12
                for sig in (j.sig,j.group):validate_stream(j,sig,last)
                assert j.sig[0]==max(q.final[0] for q in j.boards)
                groups[seed].append((j.group[:-1],j.sig[0]))
                for u,q in enumerate(j.boards):
                    paired[seed,j.c,u].append((q.shared,q.final[0]))
                    for sig,v in ((q.shared,q.common),(q.final,q.full)):
                        validate_stream(j,sig,last)
                        assert v[0]+v[1]==sig[1] and v[3]<=v[2]<=v[4]<=v[0] and v[6]<=v[5]<=v[2]
                        assert v[12]<=v[11]<=v[2] and v[12]<=v[3]
                        if not j.k:assert not v[5] and not v[6] and not v[12]
                        if j.k<2:assert not v[7]
                        if not locks:assert v[1]==v[9]==0
                    assert q.final[0]==max(s.e for s in q.scores)
                    assert all(x<=y for x,y in zip(q.common,q.full))
                    for t,s in enumerate(q.scores):score(j,q,u,t,s,locks)
            assert not stream.read(1)
    assert not labels and len(bykey)==216 and len(groups)==44 and len(paired)==288
    for v in itertools.chain(groups.values(),paired.values()):
        assert len(set(t[0] for t in v))==1 and v[0][0][0]==min(t[1] for t in v)
    return sorted(bykey.values(),key=lambda x:(x.c,x.b,x.k,x.seed))
def group(jobs):
    g=defaultdict(list)
    for j in jobs:
        for q in j.boards:
            for p,s in enumerate(q.scores):
                g[j.arm,j.cond,j.b,PORT[p]].append(s)
    assert len(g)==324 and all(len(ss)==16 for ss in g.values())
    return g
if __name__=='__main__':
    check=root/'SHA256SUMS.txt'
    if check.exists():
        for line in check.read_text().splitlines():
            h,name=line.split('  ',1);assert sha(root/name)==h,name
    jobs=audit();gr=group(jobs)
    if (root/'means.csv').exists():
        entries=list(csv.DictReader((root/'means.csv').open()))
        assert len(entries)==len(gr)
        for r in entries:
            ss=gr[r['arm'],r['case'],int(r['B']),r['port']]
            assert sum(s.K for s in ss)==float(r['mean'])*16 and sum(s.K==25 for s in ss)==float(r['cap'])*16
            for h in WHY[1:]:assert int(r[h])==sum(s.why==h for s in ss)
    print('verified 648 fixtures, 216 jobs, 5184 endpoints')
    print('H_safe',sum(s.why=='H_safe' for ss in gr.values() for s in ss))
    for a in ARM:
        print(a,'negative K>0',sum(s.K>0 for (k,c,b,t),ss in gr.items() if k==a and c.startswith('Neg') and t[-1]!='s' for s in ss))
    if '--means' in sys.argv:
        for key,ss in gr.items():print(*key,sum(s.K for s in ss)/16)

