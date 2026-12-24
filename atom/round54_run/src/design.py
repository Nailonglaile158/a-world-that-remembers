"""Locked analysis topology. No result inputs."""
B=(6,10,14,18)
def specs():
    for fam,names,n,theta in [('F1a',['S','X'],80,-2),('F1b',['E','IE'],40,0)]:
        for c in names:
            for p in (4,5):yield fam,c,p,'mix',n,theta,-25,4,(c,18,'C'),(c,18,'R')
    for c in ('W2','H2','W3','H3'):
        n=80 if c[-1]=='2' else 40
        for p in (4,5):
            yield 'F2.abs'+c[-1],c,p,'mix',n,12,0,16,(c,18,'C'),None
            yield 'F2.pair'+c[-1],c,p,'mix',n,-2 if n==80 else 0,-25,16,(c,18,'C'),(c,18,'R')
    for p in (4,5):
        for a,b in zip(B,B[1:]):
            yield 'F3.gap',f'P{b}-{a}',p,'mix',256 if b==10 else 96,0,-25,8,('P',b,'C'),('P',a,'C')
        yield 'F3.pnb','P-PNB',p,'mix',96,0,-25,8,('P',18,'C'),('PNB',18,'C')
    for c in ('LS','LE','LW3','LH3'):
        yield 'F4',c,-1,'all',16,0,0,4,(c,18,'C'),None
    for b in B:
        yield 'F5.S','S'+str(b),-1,'all',80 if b==18 else 32,0,0,11,('S',b,'C'),None
        yield 'F5.cap','NB'+str(b),-1,'cap',96,0,0,11,('NB',b,'C'),None
    for b in B[1:]:
        yield 'F5.fisher','NB6>'+str(b),-1,'positive',96,0,0,11,('NB',6,'C'),('NB',b,'C')
def target(x,aid,reverse=False):
    fam,name,p,mode,n,t,l,m,a,b=x
    if reverse:a,b=b,a
    return (p,mode,n,t,l,m,aid[a],aid[b] if b else '')
def tasks(aid):
    out=[]
    for x in specs():
        out.append(target(x,aid))
        if x[-1]:out.append(target(x,aid,True))
        elif x[-2][2]=='C':
            a=x[-2][:2]+('R',)
            if a in aid:
                # Auxiliary opposite-arm column only: R.NB has 64 environments.
                # The contracted C.NB cap test always uses all 96.
                aux=x[:-2]+(a,None)
                if x[0]=='F5.cap':aux=aux[:4]+(64,)+aux[5:]
                out.append(target(aux,aid))
    assert len(set(out))==len(out)==90
    return sorted(out)

