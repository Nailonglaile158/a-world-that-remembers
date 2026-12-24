from common import *
def audit1():
    R=[0,3856,3266,978,9,3865,3275,987]
    bins=[0]*4;d=0
    for w in range(4096):
        hits=[(bin(w^v).count('1'),i) for i,v in enumerate(L) if bin(w^v).count('1')<=2]
        assert len(hits)<=1
        k,i=hits[0] if hits else (3,0)
        bins[k]+=1;assert lib.decode_b(w)==k*8+i
        rs=[j for j,v in enumerate(R) if not ((w^v)&45) and bin((w^v)&4050).count('1')<=2]
        assert len(rs)<=1;d+=bool(rs)
        for tight in (0,1):
            idx=rs[0] if rs and (not tight or w in R) else -1
            assert lib.decode_r(w,tight)==idx
            for old in (0,0xfff):
                assert lib.rneg(old,w,tight)==(old|36 if w&36 else R[idx] if idx>=0 else old)
                assert lib.negative(old,w,tight)==(M if w in (E,M) else L[i] if k<=(0 if tight else 2) else old)
        a=view([w,E,1,2,3,0,7],[M,0,1,2,N,0,0])
        for fn in (lib.atom,lib.atom_fast):
            assert fn(w,a)==fn(w,mirror(a))==lib.reference(w,a,0)&65535
        assert lib.no_u(w,a,0)==lib.no_u(w,a,1)==lib.reference(w,a,1)&65535
    assert bins==[8,96,528,3464] and d==296 and lib.decode_b(0x3c0)==17
    results=[]
    for p,u,h,old,z in vectors:
        a=view(p,u,h)
        for v in (a,mirror(a)):
            assert lib.atom(old,v)==lib.atom_fast(old,v)==lib.atom(z,v)==z==lib.reference(old,v,0)&65535
            assert lib.no_u(old,v,1)==lib.reference(old,v,1)&65535
        results.append([old,z,lib.reason(old,a,0,0)])
    initial(14)
    for t in (0,1,2,3):
        for v in (N,236,0x3c0,7,E,M,1):
            for k in range(15):
                lib.checkrow((W*14)(*([v]*k+[0]*(14-k))),t,0)
    a=(W*14)(*([N]*7+[236]+[E]*6))
    assert lib.checkrow(a,2,0)==6 and lib.checkrow(a,1,0)==-2
    return dict(B=bins,R_d=d,R_abstain=4096-d,negative_table=4096,noU=4096,D=results,misdecode='3C0->3D2')
def masks(b):
    cnt=0;mask=(1<<b)-1
    for a in range(1<<b):
        k=bin(a).count('1')
        if 2*k>=b:continue
        cnt+=1
        # centers of a full seven-window, or of wholly missing clipped parents
        good=mask^a;miss=a
        for i in (1,2,3):miss&=~((good<<i)|(good>>i))
        edge=0
        for d in (-1,1):
            def shift(x,j):return (x>>j if j>=0 else x<<-j)&mask
            row=shift(a,2*d)&shift(a,3*d)
            for j in range(-3,2):row&=shift(good,j*d)
            edge|=row
        assert bin(edge).count('1')<=min(4,k)
        assert bin(miss).count('1')<=max(0,k-3)
        if miss:assert bin(edge|miss).count('1')<=k-2
    return cnt
def audit2():
    data={'A':[],'B':{},'C':[],'IE':[]}
    b=14
    targets=[[7,5,3,1,0,0,0,0],[7,6,4,1,0,0,0,0],[7,7,5,1,0,0,0,0],[7,8,6,1,0,0,0,0],[7,9,8,3,0,0,0,0],[7,9,8,3,0,0,0,0],[7,10,12,7,4,2,0,0],[7,10,13,10,6,3,1,0]]
    for hi,inp,rev,fill in itertools.product((0,8),range(4),range(2),range(2)):
        holes=set(range(hi,hi+6))
        for y in sorted(set(range(14))-holes):
            initial(b,inp,holes)
            assert not play(tape(b,rev,{y},(98,y) if fill else None),1)
            w=lib.words()[:14*b*b]
            assert set(w[12*b:])<={L[inp],E,M}
            assert not edges() if not fill else all(e[3]==0 and e[2]==y for e in edges())
            if not fill:
                new=L[(6,6,7,5)[inp]]
                counts=[w[i*b:(i+1)*b].count(new) for i in range(8)]
                assert counts==targets[7-y if hi else y-6],(hi,y,counts)
            assert not play(tape(b,rev)*3,1)
            log=validate(inp,6)
            data['A'].append([hi,inp,rev,fill,y,sha(board()),sha(str(log).encode())])
    combos=ie=0
    legacy=[v for v in range(4096) if not v&36 and lib.decode_r(v,1)<0]
    assert len(legacy)==1016 and not set(legacy)&set(L+(E,M))
    assert collections.Counter(lib.decode_b(v)//8 for v in legacy)=={1:24,2:130,3:862}
    for n,g,x in itertools.product(range(4,8),range(2),range(8)):
        z=L[((6,6,7,5,2,2,3,1)[x] if g else x)]
        for k in range(n):
            for v in L:
                p=[L[x]]*n;p[k]=v
                assert lib.atom(0,view(p,g=g))==z
                combos+=1
            a=view([L[x]]*k+[E]*(n-1-k)+[0],g=g)
            for v in legacy:
                a.p[(3 if n==4 else 0)+n-1]=v
                assert lib.atom(0,a)==(z if k else M)
                ie+=1
    assert (combos,ie)==(2816,357632)
    data['counts']=[combos,ie]
    for b,count in zip(widths,(28,1001,38760,1562275)):
        assert lib.certify(b)==count
        data['B'][b]=dict(column_vectors=count,masks=masks(b),d_erase=b//2,d_stuck=2)
        for rev,inp in itertools.product(range(2),range(4)):
            acts=tape(b,rev)
            for n in (0,b//2-1,b//2):
                initial(b,inp,range(b*b-b,b*b-b+n))
                assert not play(acts*(9 if not n else 4))
                if n<b//2:validate(inp,18 if not n else 8)
                else:assert not any(e[3]==1 and e[4]<3 for e in edges())
            for two in ((0,1),(b-1,b-2)):
                for mode in ('slot','lock'):
                    initial(b,inp,**{mode:dict.fromkeys(two,L[inp])})
                    assert not play(acts*8) and not lib.scan()
                    for y in two:
                        initial(b,inp,**{mode:{y:L[inp]}})
                        assert not play(acts*5,1)
                        validate(inp,10)
                        assert status()[60]==(14*b*b-(1 if mode=='slot' else 14))*5
    for val,rev in itertools.product((1,3,11,0x3d3,0xcb),range(2)):
        initial(18,holes=[0,1,2],lock={3:val})
        for j in range(6):
            assert not play(tape(18,rev))
            w=lib.words()[:4536]
            assert min(w[i:i+18].count(L[(6,3,5,2,7,1)[j]]) for i in range(0,4536,18))>=14
        log=validate(0,12,False)
        rows=[next(e for e in log if e[4]==t and e[3]==0) for t in [1,2]]
        if val==203 and not rev:assert [a[2] for a in rows]==[13,12]
        data['IE'].append([val,rev,rows,sha(board())])
    for b,k,h in [(14,6,4),(18,7,5),(18,8,6)]:
        for mirror0,rev in itertools.product(range(2),repeat=2):
            initial(b,holes=range(2*b-k,2*b) if mirror0 else range(b,b+k))
            skip={l*b*b+(b-1-y if mirror0 else y) for l in [0,10] for y in range(h)}
            snap=[]
            for j in range(1,15):
                assert not play(tape(b,rev,skip if j%2 else ()),1)
                if j in (2,8,14):snap.append(state())
            assert snap[0]==snap[1]==snap[2]
            log=validate(0,28)
            data['C'].append([b,k,h,mirror0,rev,[sha(s) for s in snap],sha(str(log).encode())])
    return data

if __name__=='__main__':
    d=audit1()
    for n in (4,5):
        a=view([N,0,N,0,N,0 if n==4 else N,N],[0]*7)
        assert lib.atom(0,a)==lib.atom(0,mirror(a))==N
    g=audit2()
    store("gate"+sys.argv[1]+".json",dict(D=d,G=g))
    print(sys.argv[1],"PASS",len(g['A']),len(g['C']))
