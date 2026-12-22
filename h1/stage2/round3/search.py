"""Finite threshold-counter search, with no writes outside round3."""
import csv
from itertools import product
from engine import *


def write(name, rows):
    with (HERE/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)


def shifted(s,dx,dy):
    return {(x+dx,y+dy) for x,y in s}


def pulse(j,gap,value):
    if value=='?':return set()
    return {(-80-j*gap,81+j*gap+(256 if value=='0' else 0))}


def build(word,d,gap,phc,phb,reader=None):
    orbits=trace(S,2)
    b=orbits[phb];c=shifted(orbits[phc],-d,d);a=shifted(b,-8,-4)
    s=a|b|c
    for j,v in enumerate(word):
        p=pulse(j,gap,v)
        assert not p&s
        s|=p
    if reader is not None:
        # P heads SE; Q heads SW, same particles as round15 in A's frame.
        for x,y in ((-92,-96),(89,-100)):
            v=(1 if x%2==0 else -1,1 if y%2==0 else -1)
            p=(x-reader*v[0],y-reader*v[1])
            assert p not in s
            s.add(p)
    return s


def box(s,cx,cy,r=5):
    return {(x,y) for x,y in s if abs(x-cx)<=r and abs(y-cy)<=r}


def main():
    mask_tests();rows=[];passes=[]
    for d,gap,phc,phb in product((8,12,16,24,32),(16,20,24,32,48,64),(0,2),(0,2)):
        end=2*gap+144
        orb=trace(S,end)
        ok=True;tested=0;first=''
        # Unanimous and sparse inputs first allow cheap rejection of bad geometry.
        for word in ('000','100','010','001','110','101','011','111'):
            h=trace(build(word,d,gap,phc,phb),end)
            n=word.count('1');tested+=1
            want_b=orb[(end+phb)%4] if n<2 else set()
            want_c=shifted(orb[(end+phc)%4],-d,d) if n<1 else set()
            want_a=shifted(orb[(end+phb)%4],-8,-4)
            if not (box(h[-1],0,0)==want_b and box(h[-1],-d,d)==want_c and box(h[-1],-8,-4)==want_a):
                ok=False;first=word;break
        row=dict(d=d,gap=gap,phc=phc,phb=phb,tested=tested,passed=int(ok),first_fail=first)
        rows.append(row)
        if ok:
            passes.append(row)
            print('PASS',row,flush=True)
    write('counter_search.csv',rows)
    if passes:write('counter_candidates.csv',passes)
    print('COUNTERS',len(passes),'/',len(rows),flush=True)


if __name__=='__main__':main()
