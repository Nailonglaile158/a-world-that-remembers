"""Deterministic reconstruction, exhaustive small graphs and deletion tests."""
from engine42 import SIZES,RULES,word,pop,flip,frame
from collections import deque
from random import Random
from itertools import combinations,product
def pin(L,rule,s):
    return all(not flip(rule,L,i,s) for i in range(L*L))
def grow(L,rule,seeds,initial=0,region=None):
    # A finite hostile order only: choose one eligible new wrong bit at a time.
    rng=Random(42019)
    s=initial|word(seeds)
    cells=range(L*L) if region is None else region
    order=[]
    while True:
        live=[i for i in cells if not (s>>i)&1 and flip(rule,L,i,s)]
        if not live:break
        i=rng.choice(live)
        s|=1<<i;order.append(i)
    return s,order

def burst_bound(L,r,b):
    # Upper envelope from rectangle semiperimeter charges, including disjoint clusters.
    f=[0]
    for s in range(1,b+1):
        caps=[s*s]
        if r=='turn':
            caps.append(s*(s+1))
            if 2*s+2>=L+1:caps.append(L*(2*s+2-L))
            if 2*s+4>=2*L:caps.append(L*L)
        caps.extend(f[t]+f[s-t] for t in range(1,s))
        f.append(max(caps))
    return f

def attack(L,r):
    n=L*L;full=(1<<n)-1;half=n//2
    initial=word(y*L+x for y in range(L) for x in range(L//2,L))
    assert pin(L,r,0) and pin(L,r,full)
    if r=='copy':
        seeds=[n-1]
        z,a=grow(L,r,seeds)
        assert z==full
        v,b=grow(L,r,[],initial)
        assert v==full
        return dict(L=L,rule=r,d=1,burst=1,mask=hex(word(seeds)),seeds=seeds,
                    activation=a,split_burst=0,split_clean_fixed=False,split_path=b,split_d=0)
    assert pin(L,r,initial)
    cap=burst_bound(L,r,L)
    b=next(i for i in range(L+1) if cap[i]>=half)
    seeds=[j*L+j+int(r=='turn') for j in range(b)]
    z,a=grow(L,r,seeds)
    assert pop(z)>=half and cap[b-1]<half
    # First stable spanning band. Then expand by a single fresh fault at a time.
    h=1 if r=='hold' else 2
    start=(list(range(0,L,2))+[L-1] if h==1 else list(range(1,L-2,2))+[2*L-2])
    v,build=grow(L,r,start,region=list(range(h*L)))
    assert v==(1<<(h*L))-1 and pin(L,r,v)
    runs=[]
    while pop(v)<half:
        v,path=grow(L,r,[h*L],v,range(h*L,(h+1)*L))
        assert pop(v)==(h+1)*L and pin(L,r,v)
        runs.append([h*L,path]);h+=1
    # Initial right half occupied. Grow into the left by two columns per seed.
    q=(L+7)//8
    split_seeds=[L//2-2-2*j for j in range(q)]
    u,g=grow(L,r,split_seeds,initial)
    assert pop(u^initial)>=n//4 and 2*(q-1)*L<n//4
    u=initial;slide=[]
    for x in range(L//2-1,-1,-1):
        u,seq=grow(L,r,[x],u,[y*L+x for y in range(L)])
        slide.append([x,seq])
        if pop(u^initial)>=n//4:break
        assert pin(L,r,u)
    assert pop(u^initial)>=n//4
    # Remove any one fault from the exact minimum witnesses.
    for i in range(b):
        v,_=grow(L,r,seeds[:i]+seeds[i+1:])
        assert pop(v)<half
    for i in range(len(start)):
        v,_=grow(L,r,start[:i]+start[i+1:])
        assert pop(v)<L or not all(v>>j&1 for j in range(L))
    return dict(L=L,rule=r,d=len(start),span_seeds=start,span_mask=hex(word(start)),
        span_build=build,span_extensions=runs,burst=b,cap=cap,mask=hex(word(seeds)),
        seeds=seeds,activation=a,area=pop(z),split_burst=q,split_seeds=split_seeds,
        split_path=g,split_clean_fixed=True,split_d=1,split_extensions=slide)

def small_check():
    # Independent exhaustive reachability at 4x4. Transitions cost zero, bit errors cost one.
    L=4;n=L*L
    outputs=[]
    for rule in RULES:
        cost=[n+1]*(1<<n);cost[0]=0
        todo=deque([0])
        while todo:
            v=todo.popleft()
            for i in range(n):
                b=v^(1<<i)
                x=int(not flip(rule,L,i,v))
                if cost[b]>cost[v]+x:
                    cost[b]=cost[v]+x
                    if x:todo.append(b)
                    else:todo.appendleft(b)
        target=min(c for v,c in enumerate(cost) if pop(v)>=n//2)
        stuck=min(c for v,c in enumerate(cost) if v and pin(L,rule,v))
        assert (target,stuck)=={'copy':(1,1),'hold':(3,3),'turn':(2,2)}[rule]
        outputs.append(dict(rule=rule,L=4,loss=target,stable=stuck))
    return outputs

def closure_check():
    # Independent bit-parallel proof search, observer only, not a time step of any rule.
    L=6;n=L*L;allbits=(1<<n)-1
    west=word(range(0,n,L));east=west<<(L-1)
    top=((1<<L)-1)<<(n-L);bottom=(1<<L)-1
    outputs=[]
    for rule,weight in [('hold',5),('turn',4)]:
        extra=(west|east)&(top|bottom) if rule=='turn' else 0
        mine=count=0
        for size in range(weight):
            for seeds in combinations(range(n),size):
                count+=1;v=word(seeds)
                while True:
                    a=(v<<L)&allbits;b=v>>L;c=(v&~east)<<1;d=(v&~west)>>1
                    w=v|(a&b)|(c&d)|((a|b)&(c|d))|(extra&(a|b|c|d))
                    if w==v:break
                    v=w
                mine=max(mine,pop(v))
        assert mine<n//2
        outputs.append(dict(L=L,rule=rule,checked=count,max_area=mine,max_weight=weight-1))
    return outputs

def verify(L,r):
    a=attack(L,r)
    n=L*L;full=(1<<n)-1
    def replay(state,ops):
        for i in ops:
            assert not (state>>i&1) and flip(r,L,i,state) and flip(r,L,i,state^full)
            state^=1<<i
        return state
    target=frame(L)[2][3]
    x=replay(word(a['seeds']),a['activation'])
    assert pop(x)>=n//2
    a['area']=pop(x)
    a.setdefault('split_seeds',[])
    y=replay(target|word(a['split_seeds']),a['split_path'])
    assert pop(y^target)>=n//4
    a['deleted']={}
    for k in ('seeds','split_seeds','span_seeds'):
        base=target if k=='split_seeds' else 0
        test=[]
        for i,_ in enumerate(a.get(k,[])):
            v=a[k][:i]+a[k][i+1:]
            state,path=grow(L,r,v,base)
            assert replay(base|word(v),path)==state
            assert pop(state^base)<n//(4 if base else 2)
            test.append(dict(omit=i,weight=len(v),area=pop(state^base),path=path))
        a['deleted'][k]=test
    if r!='copy':
        assert a['d']==L//2+int(r=='hold')
        assert a['burst']==({'turn':[4,7,10,13,16],'hold':[5,8,10,13,16]}[r][SIZES.index(L)])
        for key,state,begin in [('span',0,'span_seeds'),('split',target,None)]:
            if begin:state=replay(word(a[begin]),a['span_build'])
            assert pin(L,r,state)
            for i,path in a[key+'_extensions']:
                assert not state>>i&1
                state=replay(state^(1<<i),path)
                assert pin(L,r,state) or (key=='split' and pop(state^target)>=n//4)
            assert pop(state^(0 if begin else target))>=n//(2 if begin else 4)
    return a

def audit():
    return dict(small=small_check(),six=closure_check(),
                witnesses=[verify(L,r) for L,r in product(SIZES,RULES)])
