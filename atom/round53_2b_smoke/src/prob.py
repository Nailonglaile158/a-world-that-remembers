"""Exact fractions for ideal stationary S refresh, plus a finite independent snapshot check."""
from fractions import Fraction as F
from math import comb as C
import csv
from records import P,L
def h(w,k):
    return sum((-1)**i*C(k,i)*C(12-k,j)*w/(w+F(11,50)*(i+j)) for i in range(k+1) for j in range(13-k))/4096
def mass(w):
    v=[h(w,k) for k in range(13)]
    assert sum(C(12,k)*v[k] for k in range(13))==1
    def shell(d,r):
        return sum(C(d,i)*C(12-d,r-i)*v[d+r-2*i] for i in range(min(d,r)+1))
    D=[bin(x).count('1') for x in L]
    m=[[shell(d,r) for r in range(3)] for d in D]
    for weights in [(1,0,0),(1,1,0),(1,1,1),(2,2,1),(4,3,2)]:
        prob=[sum(x*k for x,k in zip(z,weights))/weights[0] for z in m]
        yield (str(w),''.join(map(str,weights)),*(float(x) for x in (prob[0],sum(prob[1:4]),sum(prob[4:]),sum(prob[1:]),1-sum(prob))))
if __name__=='__main__':
    with (P/'probability.csv').open('w') as f:
        wr=csv.writer(f);wr.writerow('w weights correct same_wrong opposite_wrong wrong remainder'.split())
        for w in [F(1),F(18,35),F(9,26),F(81,217),F(1,3)]:
            vals=list(mass(w));wr.writerows(vals)
            for row in vals[1:3]:print(row[:2],*[round(x,8) for x in row[2:]])
