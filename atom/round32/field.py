"""Bit-sliced raw gates and scalar geometry for R32. No lifetime transition data."""
from raw import *
from random import Random
from itertools import combinations
from functools import lru_cache
from math import comb

VPLUS=K+(U,(-1,-1,0),(0,-1,0),(1,-1,0),(0,1,0),
         (-1,-1,1),(-1,0,1),(2,-1,1),(2,0,1))
LEFT=((-1,-2,0),(1,1,0))
RIGHT=((3,-2,1),(-2,0,1),(-2,1,0),(4,0,0))
GRID=Grid([-12,12,-9,9])
D=GRID.D
CORE=tuple((x,y,z) for y in range(-5,6) for x in range(-7,8) for z in (0,1))
ORD=tuple(i for i in CORE if i not in LEFT+RIGHT)
def bit(e):
    return 1<<GRID.id(e)
def bits(ee):
    return sum(map(bit,ee))
def indices(m):
    while m:
        b=m&-m
        yield b
        m-=b

H=((1<<GRID.n)-1)//3
KM=bits(K)
LM,RM,OM=map(bits,(LEFT,RIGHT,ORD))
EMPTY=(0,0,0)

def graph(e,full):
    return {GRID.pos(GRID.id(e)+d) for d in adj(D,full,e[2])}

def guards(V,full):
    assert set(VPLUS)==set.union(*(window(j) for j in K))-{(-1,1,0),(1,1,0)}
    assert all(not (graph(l,full)&set(RIGHT)) for l in LEFT)
    out={}
    for e in V:
        near=graph(e,full)
        assert near<=set(CORE)
        pairs=[]
        for group in (LEFT,RIGHT):
            pairs.append(next((j,i) for j in group if j in near for i in
                        sorted((graph(j,full)&near)-set(LEFT+RIGHT+VPLUS))))
        out[e]=pairs
    return out

def ref(w,bright):
    return (KM if bright else 0,0 if bright else KM,KM if w==3 else 0)

def swap(x):
    return x[1],x[0],x[2]

def damage(u,v):
    return (u[0]^v[0])|(u[1]^v[1])|(u[2]^v[2])

def xor(u,v):
    return u[0]^v[0],u[1]^v[1],u[2]^v[2]

def weight(u):
    return sum(map(pop,u))

def mask_words(m,V,w):
    q=[0]*3
    for v in indices(m):
        i,j=divmod(v.bit_length()-1,w)
        q[j]|=bit(V[i])
    return tuple(q)

def planes(words,shift=0):
    return tuple(sum(1<<i for i,v in words.items() if v&(1<<(shift+h))) for h in range(3))

def paths_bits(x):
    # At the low (h) position of each cell put its plaquette syndrome.
    p=(x^(x>>1)^(x>>3)^(x>>D))&H
    return x,x^p^(p<<1),x^(p<<D)^(p<<3)

@lru_cache(32768)
def vote(x,d):
    a,b,c=paths_bits(x)
    hi=(a&b)|((a^b)&c)
    if d<0:
        return hi
    e,f,g=paths_bits(d)
    top=(e&f)|((e^f)&g)
    # carry out of two two-bit partial counts
    return (hi&top)|((hi^top)&(a^b^c)&(e^f^g))

@lru_cache(16384)
def gradient(A):
    x=A&H
    l=x<<2
    ll=x<<4
    u=(A>>1)&H
    d=u<<D
    c=d&u&~(l|x)
    psi=(ll&l&~d)^(x&(x>>2))^c^(c<<2)
    return (psi^(psi>>2))|((psi^(psi>>D))<<1)

def probe(w,u):
    a,b,c=u
    return vote(a,b^c if w==3 else -1),vote(b,a^c if w==3 else -1)

def evaluate(w,u,leaders):
    # u carries the first and second samples before the zero-slot g correction.
    a,b,c=u
    A=vote(a,b^c if w==3 else -1)
    g=gradient(A)
    fix=g&leaders
    B=vote(b^fix,a^c^fix if w==3 else -1)
    return A,B,g

def blend(old,new,where):
    return tuple(x^((x^y)&where) for x,y in zip(old,new))

def to_word(w,a,b):
    return (a,b,a^b if w==3 else 0)

def order(rng,V,priority=0):
    seq=list(ORD)
    rng.shuffle(seq)
    if priority:
        seq=list(K if priority==1 else K[::-1])+[j for j in seq if j not in K]
    l=list(LEFT)
    r=list(RIGHT)
    rng.shuffle(l)
    rng.shuffle(r)
    return l,seq,r

def audit_pass(w,full,cur,prev,bright,seq):
    # Full post-failure data, including propagation. Each batch ends at the
    # first transaction that could change a later reader's aligned register.
    clean=ref(w,bright)
    prior=swap(clean)
    err=0
    for group,start,leaders in ((seq[0],prior,OM),(seq[1],clean,RM),(seq[2],prior,0)):
        remaining=bits(group)
        leader=leaders
        cursor=0
        while remaining:
            u=blend(cur,prev if full else swap(cur),leader)
            A,B,g=evaluate(w,u,0 if full else leader)
            old=to_word(w,A,B)
            new=to_word(w,B^g,A)
            delta=damage(old if full else swap(new),u)
            # In zero, a newly leading address uses the same g in B reads
            # until another raw sample changes, so old==u suffices.
            if not full:
                delta=damage(old,u)
            mask=remaining
            if delta&remaining:
                mask=0
                while cursor<len(group):
                    j=bit(group[cursor])
                    cursor+=1
                    mask|=j
                    if delta&j:
                        break
            err|=(g|damage(old,start))&mask
            cur=blend(cur,new,mask)
            if full:
                prev=blend(prev,old,mask)
            leader|=mask
            remaining^=mask
    return cur,prev,err

def signature(w,full,cur,prev,bright,result):
    post,history,err=result
    delta=xor(post,ref(w,not bright))
    prior=xor(history,ref(w,bright)) if full else EMPTY
    return delta,prior,err

def sparse(x):
    return [[GRID.pos(b.bit_length()-1) for b in indices(v)] for v in x]

def literal(w,full,cur,prev,bright,seq):
    dev=Device(GRID,w,full,1,8)
    s=2 if bright else 3
    k=bytearray([s])*GRID.n
    for e in LEFT:
        k[GRID.id(e)]-=1
    for e in RIGHT:
        k[GRID.id(e)]+=1
    level=bytearray(i%3 for i in k)
    phase=bytearray(CODE[8][i] for i in level)
    words={}
    for h,p in enumerate(cur+prev):
        for b in indices(p):
            i=b.bit_length()-1
            words[i]=words.get(i,0)|(1<<h)
    err=0
    for group in seq:
        for e in group:
            i=GRID.id(e)
            v,g,old=dev.local[e[2]](i,words,level,level[i])
            if g or old!=(pack(w,int(bright),int(not bright)) if e in K else 0):
                err|=bit(e)
            ok=dev.step(i,words,phase,level,k)
            assert ok
    return planes(words),planes(words,3),err
