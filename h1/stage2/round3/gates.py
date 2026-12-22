"""Known NAND / split / merge geometry, followed by a physical delay readhead."""
from itertools import product
from engine import *
from search import write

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


def foundation():
    s={(12,12),(-180,-180),(-484,-484),(-488,-544)}
    for k,d in ((0,96),(1,128),(2,128)):
        s.update(gatepoint(p,k,d) for p in LEFT|RIGHT)
    s.update(head(p) for p in S)
    s.update(head((x+8,y+4)) for x,y in S)
    assert len(s)==36
    return s


def packets(word):
    # Three logical groups, each supplies exactly two predetermined comparison inputs.
    result=[set(),set(),set()]
    logical=(0,1,0,2,1,2)
    for i,j in enumerate(logical):
        if word[j]=='?':continue
        if word[j]=='0':
            p=(400+4*i,0)
        else:
            k,d,delay=((0,96,0),(1,128,224),(2,128,224))[i//2]
            p=gatepoint(flight((FIRST,SECOND)[i%2],-delay),k,d)
        result[j].add(p)
    return result


def initial(word):
    s=foundation()
    for packet in packets(word):
        assert not s&packet
        s|=packet
    return s


def output(path):
    bits=(int(PORT in path[548]),int(PORT in path[544]))
    return { (1,0):'0',(0,1):'1' }.get(bits,'?'),''.join(map(str,bits))


def main():
    mask_tests();rows=[]
    for letters in product('01',repeat=3):
        word=''.join(letters);h=trace(initial(word),END)
        v,code=output(h)
        rows.append(dict(word=word,n0=len(h[0]),code=code,actual=v,
                         expected=int(word.count('1')>=2),correct=int(v==str(int(word.count('1')>=2))),
                         f437=int((0,0) in h[437]),initial=encode(h[0])))
    write('gate_pilot.csv',rows)
    print('GATE PILOT',[(r['word'],r['code'],r['actual'],r['f437']) for r in rows],flush=True)


if __name__=='__main__':main()
