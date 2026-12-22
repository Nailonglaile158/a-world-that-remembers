"""Known NAND / split / merge geometry, followed by a physical delay readhead."""
from itertools import product
from engine import *

LEFT=set(product((-3,-2),(0,3)))
RIGHT=set(product((0,1),(-3,0)))
FIRST=(-62,63);SECOND=(-44,-38)
PORT=(-43,-99)
END=560


def flight(p,t):
    x,y=p
    return x+t*(1-2*(x%2)),y+t*(1-2*(y%2))


def orient(p,k):
    x,y=p
    return (1-x if k&1 else x,1-y if k&2 else y)


def gatepoint(p,k,d):
    x,y=p
    return orient((x+d,y+d+4),k)


def head(p):
    x,y=p
    return y+8,1-x-48


def foundation(delay=0):
    assert delay%4==0
    s={flight(p,-delay) for p in ((12,12),(-180,-180),(-484,-484),(-488,-544))}
    for k,d in ((0,96),(1,128),(2,128)):
        s.update(gatepoint(p,k,d) for p in LEFT|RIGHT)
    s.update(head(p) for p in S)
    s.update(head((x+8,y+4)) for x,y in S)
    assert len(s)==36
    return s

