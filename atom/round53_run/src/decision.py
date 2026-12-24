"""Signed §5. No inferential Stage 2 tests."""
def judge(rows):
    # (condition, width, arm, port) -> 4 independent rows x 4 scores
    checks={}
    def test(key,value):checks[key]=bool(value)
    def m(c,p,k='C',b=18):return sum(map(sum,rows[c,b,k,p]))/16
    for (c,b,a,p),env in rows.items():
        if p>=2 and c in ('NB','NN','PNB','NB0'):
            zero=c=='NN' or c=='NB' and (a=='R' or b==18)
            test(f'{c}.{b}.{a}.{p}.'+('zero' if zero else 'noCap'),max(map(max,env))<(1 if zero else 25))
    for p in (4,5):
        for c in 'S X E IE W2 H2 W3 H3'.split():
            test(c+str(p)+' mean',m(c,p)>=12)
            if c in ('S','X'):test(c+str(p)+' difference',m(c,p)-m(c,p,'R')>=-6)
        test('P'+str(p)+' slope',m('P',p)>m('P',p,b=6))
        test('P'+str(p)+' floor',m('P',p)>=6)
        test('P'+str(p)+' paired',m('P',p)>m('PNB',p))
    for c in ('LS','LE','LW3','LH3'):
        test(c,any(min(rows[c,18,'C',p][r][u] for p in (4,5) for u in range(4))==100 for r in range(4)))
    assert len(rows)==408 and len(checks)==126
    return checks
