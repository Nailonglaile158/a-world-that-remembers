"""Check a selected double, withholding and diverting individual input particles."""
from itertools import product
from survey import RULE,starts,walk,save,coords,footprint
from channels import advance,free
from pairs import endpoints
from run import GRID

S=next(bg for i,bg in starts(8,2896) if i==2896)
LEFT=frozenset(product((-3,-2),(0,3)))
RIGHT=frozenset(product((0,1),(-3,0)))
QS=(LEFT,RIGHT)
X=(-44,45)
Y=(-62,63)
Q=(-84,-88)
YES=(-19,-23)
NO=(20,16)
INPUTS=list(product((0,1),repeat=2))

def path(w,n=104):
    return [w]+list(walk(w,RULE,n))

def initial(bg,x,y,divert=False,gap=18):
    return (bg | ({X} if x else {(-44,9)} if divert else set())
            | ({(-44-gap,45+gap)} if y else {(-62,27)} if divert else set()))

def output(z):
    return {(True,False):'1',(False,True):'0'}.get((YES in z,NO in z),'?')

def run_gate():
    unforced=path(S)
    for q in QS:
        phases=footprint(q)
        first=next(t for t in range(105) if all(phases[u%4]<=unforced[u] for u in range(t,105)))
        print('First continuous orbit through t=104',coords(q),first)
    table=[]
    for divert in (False,True):
        h={}
        for x,y in INPUTS:
            g=initial(S,x,y,divert)
            f=path(g|{Q})
            h[x,y]=f
            off=path(g)
            assert all(-127<=v<=126 for frame in f for point in frame for v in point)
            assert output(f[-1])==str(1-x*y)
            assert output(off[-1])=='?' and f[-1]^off[-1]==({NO} if x*y else {YES})
            assert all(endpoints(f[t],QS)=='11' for t in (28,32,36,40))
            assert endpoints(f[56],QS)==str(1-x)+'1'
            assert all(endpoints(f[t],QS)==str(1-x)+str(1-x*y) for t in range(80,105,4))
            assert (not x and LEFT<=f[56]) or (x and not LEFT&f[56])
            changed=advance(f[56]^LEFT,48)
            assert output(changed)==str(1-(1-x)*y)
            table.append(dict(divert=int(divert),X=x,Y=y,initial=coords(g|{Q}),
                              t32=endpoints(f[32],QS),t56=endpoints(f[56],QS),
                              t80=endpoints(f[80],QS),t104=endpoints(f[104],QS),
                              output=output(f[-1]),flip_left_at_56=output(changed),
                              probe_delta=coords(f[-1]^off[-1])))
        if not divert:
            for x in (0,1):
                assert all(h[x,0][t]^h[x,1][t]==free({Y},t) for t in range(62 if x else 60))
            inside=lambda z:{p for p in z if max(map(abs,p))<=9}
            for y in (0,1):
                assert inside(h[0,y][56])^inside(h[1,y][56])==LEFT
    save("logic.csv",table)
    delays=[]
    for gap in range(8,33,2):
        outs=''.join(output(path(initial(S,x,y,gap=gap)|{Q})[-1]) for x,y in INPUTS)
        delays.append(dict(gap=gap,truth_00_01_10_11=outs))
    print('timing',delays,flush=True)
    save('timing.csv',delays)

def perturb():
    table=[]
    for remove,add in product(sorted(S),sorted(set(GRID)-S)):
        bg=(S-{remove})|{add}
        truth=''
        correct=True
        for x,y in INPUTS:
            h=path(initial(bg,x,y)|{Q})
            truth+=output(h[-1])
            correct &= (endpoints(h[32],QS)=='11' and endpoints(h[56],QS)==str(1-x)+'1'
                        and endpoints(h[104],QS)==str(1-x)+str(1-x*y))
        table.append(dict(removed=coords([remove]),added=coords([add]),truth_00_01_10_11=truth,
                          nand=int(truth=='1110'),states_and_nand=int(correct and truth=='1110')))
    print('all shifts',len(table),sum(r['nand'] for r in table),sum(r['states_and_nand'] for r in table))
    save('perturb.csv',table)

if __name__=='__main__':
    run_gate()
    perturb()
