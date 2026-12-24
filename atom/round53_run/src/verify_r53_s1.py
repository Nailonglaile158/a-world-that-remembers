"""Read-only, Python 3.9. No C import, no physical trajectory or worker launch."""
from s1_format import *
import math,itertools,time
from collections import Counter,defaultdict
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
    if j.c not in (2,3,15):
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
        for yi,x0 in enumerate(w):
            src=(s.origins[h]>>(3*yi))&7
            assert src<=6 and bool(src)==bool(j.k and x0==0xaba)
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
    elif s.a==(65536 if j.cap==25 else 262144)*D:why='H_safe'
    assert why==s.why and K==s.K
    assert s.snaps[0][0]==(s.events[0][0] if s.n else 0) and s.snaps[1][0]==s.e
    for w in s.snaps:
        assert max(w[5:41])<=w[3]<=q.full.v['MAXREJ'] and max(w[41:])<=6
    return K
def meter(j,q,m,sig,locks):
    v=m.v
    assert sum(g[0] for g in m.cells)==sig[1]==v['AOK']+v['LOCKED']
    assert sum(g[1] for g in m.cells)==sig[2]
    assert max(g[2] for g in m.cells)<=sig[1]
    if not locks:assert not v['LOCKED']
    if not j.k:return
    assert v['FIN']-v['INIT']==sum(v[h] for h in ('EDGE_NEW','EMPTY_NEW','NEG_IN','FLIP_IN','X_IN'))-sum(v[h] for h in ('MCLEAR','FLIP_OUT','X_OUT'))
    assert v['FIN']<=v['PEAK']<=14*j.b*j.b
    assert v['EDGE_L']+v['EDGE_R']==v['EDGE_NEW']+v['EDGE_OLD']==v['EDGE_LOCK']+v['EDGE_MIX']+v['EDGE_NO']
    assert v['EDGE_OLD']==v['LEFT_OLD']+v['RIGHT_OLD']
    assert v['NEG_IN']+v['NEG_OLD']==v['NM']+v['NF']<=v['NACT']
    assert v['MKEEP']+v['MCLEAR']==v['MVIS']==sum(g[3] for g in m.cells)
    assert v['C1']+v['C2']+v['C12']>=v['BYPASS']
    assert v['M2E']<=v['MSINGLE']==v['FLIP_OUT'] and v['E2M']<=v['ESINGLE']
    assert v['XM2E']<=v['MX']==v['X_OUT'] and v['XE2M']<=v['EX']
    assert v['NOISE']<=sig[2]-4*sig[3] and v['XNOISE']<=4*sig[3]
    if not locks:assert v['NOISE']==sig[2]-4*sig[3] and v['EDGE_LOCK']==v['EDGE_MIX']==0
    assert v['REJECT']<=v['SAME']<=v['AOK']
    for t,key in enumerate(('MAXREJ','MAXSAME','MAXM')):
        assert v[key]==max(g[(5,6,4)[t]] for g in m.cells)
        assert all(not n or (i+1 if i<=64 else 2**(i-58))<=v[key] for i,n in enumerate(m.hist[t]))
    assert sum(v[k] for k in 'SPECIAL ALLOW ADJ BROKEN NOMAJ TIED WEAK ANCHOR SET EDGE_NEW EDGE_OLD EMPTY_NEW EMPTY_OLD C1 C2 C12 NACT'.split())==v['AOK']
    for h in ('43','52'):
        for a in ('hard','ball'):
            base=h+'_'+a+'_'
            assert v[base+'seen']==sum(v[base+k] for k in ('hold','large','small','M'))
        assert v[h+'_hard_seen']<=v[h+'_ball_seen']
    if sig==q.final:
        end=[s.raw for s in q.scores if s.e==sig[0]]
        assert end and len(set(end))==1 and struct.unpack('<%dH'%(14*j.b**2),end[0]).count(0xaba)==v['FIN']
def check_preflight():
    check_list('gate1/seal.sha256')
    check_list('stage1/raw.sha256')
    m=jread('manifest.json')
    assert m['stage']==1 and m['jobs']==272 and m['preflight']==digest(P/'preflight.json')
    pre=jread('preflight.json')
    assert len(set(pre['workers']))==8 and pre['gate']==digest(ROOT/'gate1/seal.sha256')
    assert pre['commit']==digest(ROOT/'custody/s1.commit')
    assert json.loads((ROOT/'custody/s1.commit').read_text())['created']<m['start_unix']
    assert sum(sh['bytes'] for sh in m['shards'])<=179*2**20
    assert len(set(v[0]+i for k,lst in ledger() for v in lst for i in range(6)))==504
    assert sorted(tuple(z['key']) for z in m['blocks'])==sorted(k for k,v in ledger())
    for sh in m['shards']:
        assert sh['jobs']==len(sh['index'])<=80 and sh['endpoints']==24*sh['jobs'] and sh['bytes']<=56*2**20
def audit():
    check_preflight()
    todo={v for _,vals in ledger() for v in vals}
    assert len(todo)==272
    scopes=defaultdict(list);joint=defaultdict(list);neg=Counter();sums=defaultdict(list)
    counts=Counter()
    for j in packets():
        todo.remove(j.key)
        last,locks=damage(j);b=j.b
        wt=[1/int(j.cond[-1]) if j.c in (4,5,10,11,12,13,16,17) and (i<b or 'H' in j.cond and i%b in (0,b-1)) else 1. for i in range(b*b)]
        den=sum(wt);assert max(abs(w*b*b/den-y) for w,y in zip(wt,j.wt))<=1e-12
        for sig in (j.sig,j.group):validate_stream(j,sig,last)
        assert max(q.final[0] for q in j.boards)==j.sig[0]
        scopes[j.seed].append((j.group[:10]+j.group[11:12],j.sig[0]))
        assert j.size<=(640 if j.cap==25 else 1216)*1024
        assert j.sig[0]>=j.group[0]
        for u,q in enumerate(j.boards):
            for m,sig in ((q.common,q.shared),(q.full,q.final)):
                validate_stream(j,sig,last);meter(j,q,m,sig,locks)
            joint[j.seed,j.c,u].append((q.shared,q.final[0]))
            assert max(s.e for s in q.scores)==q.final[0]
            for k,s in enumerate(q.scores):
                K=score(j,q,u,k,s,locks)
                sums[j.arm,j.cond,b,PORT[k]].append(K)
                counts['ports']+=1;counts['safe']+=int(s.why=='H_safe')
                if j.c in (8,9) and k>=2:
                    neg[j.arm,'checked']+=1;neg[j.arm,'hit']+=K>0
                    if k>=4:neg[j.arm,'d']+=1
            for pair in (0,1):
                idx=pair*4;ev,w,f,g=q.div[idx:idx+4]
                streams=[{(a[0],a[3]):a for a in q.scores[k+pair].events} for k in (2,4)]
                delta=sorted(set(streams[0])^set(streams[1]))
                if not delta:assert not ev
                else:
                    assert (ev,w%2)==delta[0] and w//2==pair
                    assert [f,g]==[int(delta[0] in a) for a in streams]
                    y=pair*36+(w%2)*18
                    assert struct.pack('<%dH'%b,*q.sides[y:y+b])==streams[g][delta[0]][-1][:2*b]
            counts['boards']+=1
        counts['jobs']+=1
    assert not todo and len(scopes)==84 and len(joint)==640
    for items in itertools.chain(scopes.values(),joint.values()):
        assert len({sig for sig,n in items})==1 and min(n for sig,n in items)==items[0][0][0]
    assert all(neg[arm,'checked']==512 and neg[arm,'d']==256 for arm in ARM[:2])
    return dict(counts),neg,sums
def check_list(name):
    entries=(ROOT/name).read_text().splitlines()
    for line in entries:
        h,path=line.split('  ',1);assert digest(ROOT/path)==h,path
    return len(entries)
if __name__=='__main__':
    t=time.monotonic()
    counts,neg,sums=audit()
    assert counts==dict(jobs=272,boards=1088,ports=6528,safe=0)
    if '--seal' in sys.argv:
        with (P/'structure.json').open('x') as f:json.dump({'pass':True,'counts':counts,'seconds':time.monotonic()-t},f)
    elif (P/'opened.json').exists():
        from decision import judge
        check_list('stage1/blind.sha256')
        if (ROOT/'SHA256SUMS.txt').exists():check_list('SHA256SUMS.txt')
        rows={}
        for j in packets():
            for k in range(6):
                rows.setdefault((j.cond,j.b,j.arm,k),[None]*4)[j.seed%10000//10]=[q.scores[k].K for q in j.boards]
        assert judge(rows)==jread('checks.json')
        assert jread('structure.json')['counts']==counts and jread('witness.json')['pass']
    print('structure OK',counts)
