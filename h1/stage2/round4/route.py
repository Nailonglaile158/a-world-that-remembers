"""Geometric compiler of fixed conditional particle wires; no input-value encoding."""
from itertools import combinations,product
import json
import random
from engine import *
from voter import foundation,flight

TARGETS=[((34,163),(1,-1)),((159,419),(-1,-1)),
         ((52,62),(1,1)),((-158,-418),(1,1)),
         ((-140,131),(1,-1)),((141,-130),(-1,1))]


def add(a,b):return (a[0]+b[0],a[1]+b[1])
def mul(v,t):return (v[0]*t,v[1]*t)
def neg(v):return (-v[0],-v[1])
def det(a):
    return (a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1])
           -a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])
           +a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0]))


def sequences(v,target):
    for n in range(1,5):
        stack=[(v,)]
        for _ in range(n):
            stack=[s+(w,) for s in stack for w in ((s[-1][1],-s[-1][0]),(-s[-1][1],s[-1][0]))]
        for s in stack:
            if s[-1]==target and len(set(s))>=3:
                yield s


def candidates(q,ts,v,p,H,target):
    D=H-ts;delta=(p[0]-q[0],p[1]-q[1])
    rhs=[2*D,2*delta[0],2*delta[1]]
    for seq in sequences(v,target):
        n=len(seq);cols=[[1,w[0],w[1]] for w in seq]
        solve=next((idx for idx in combinations(range(n),3)
                    if det([[cols[k][r] for k in idx] for r in range(3)])),None)
        if solve is None:continue
        free=[k for k in range(n) if k not in solve]
        options=[]
        for k in free:
            odd=k in (0,n-1)
            values={1,4,8,16,32,64,128,256}
            values|={int(D*a/12) for a in range(1,12)}
            options.append(sorted({2*z+int(odd) for z in values if 2*z+int(odd)<2*D}))
        matrix=[[cols[k][r] for k in solve] for r in range(3)];den=det(matrix)
        for choice in product(*options):
            e=[0]*n
            for k,value in zip(free,choice):e[k]=value
            b=[rhs[r]-sum(cols[k][r]*e[k] for k in free) for r in range(3)]
            valid=True
            for j,k in enumerate(solve):
                m=[row[:] for row in matrix]
                for r in range(3):m[r][j]=b[r]
                num=det(m)
                if num%den:valid=False;break
                e[k]=num//den
            if not valid or any(a<(1 if i in (0,n-1) else 2) or a%2!=int(i in (0,n-1)) for i,a in enumerate(e)):
                continue
            # First and last durations half-integral; middle ones integral.
            t=ts;pos=q;turns=[]
            for i in range(n-1):
                duration=(e[i]-1)//2 if i==0 else e[i]//2-1
                # First effective switch occurs at t+duration+1/2; later switch spacing e[i]/2.
                if i==0:ct=t+duration
                else:ct=t+e[i]//2-1
                incoming=seq[i];outgoing=seq[i+1]
                at=add(pos,mul(incoming,ct-t))
                helper=add(at,mul(incoming,ct+1))
                turns.append(dict(t=ct,q=at,vin=incoming,vout=outgoing,helper=helper))
                pos=add(at,((incoming[0]+outgoing[0])//2,(incoming[1]+outgoing[1])//2));t=ct+1
            assert add(pos,mul(seq[-1],H-t))==p
            yield turns


def segment(q,v,start,end):
    return (q,v,start,end)


def wire_segments(q,ts,v,turns,H,end,bit):
    parts=[];allowed=set()
    if bit:
        pos=q;time=ts;vel=v
        for turn in turns:
            t=turn['t'];at=tuple(turn['q']);out=tuple(turn['vout'])
            parts.append(segment(pos,vel,time,t))
            delta=((vel[0]+out[0])//2,(vel[1]+out[1])//2)
            pos=add(at,delta);time=t+1;vel=out
            allowed.add(t)
        parts.append(segment(pos,vel,time,H))
    for turn in turns:
        t=turn['t'];vin=tuple(turn['vin']);out=tuple(turn['vout']);helper=tuple(turn['helper'])
        parts.append(segment(helper,neg(vin),0,t if bit else end))
        if bit:
            at=tuple(turn['q']);garbage=neg(out)
            pos=add(at,((vin[0]+garbage[0])//2,(vin[1]+garbage[1])//2))
            parts.append(segment(pos,garbage,t+1,end))
    return parts,allowed


def block(p,t):return ((p[0]-(t&1))//2,(p[1]-(t&1))//2)


def reserve(parts,allowed,occupied):
    own=set();counts={}
    for q,v,start,end in parts:
        for t in range(start,end+1):
            p=add(q,mul(v,t-start));b=block(p,t);key=(t,b)
            if key in occupied:return None
            if key in own and t not in allowed:return None
            counts[key]=counts.get(key,0)+1
            if counts[key]>2:return None
            own.add(key)
    return own


def base_reservations(H,modules):
    end=H+560;occupied=set();starts=[]
    fixed=foundation(H)
    clocks={flight(p,-H) for p in ((12,12),(-180,-180),(-484,-484),(-488,-544))}
    marks=fixed-clocks
    orbit=trace(marks,4)
    for t in range(end+1):
        occupied.update((t,block(p,t)) for p in orbit[t%4])
        for p in clocks:
            occupied.add((t,block(flight(p,t),t)))
    lanes=[]
    for bx,by,ts in modules:
        c=(bx+ts-28,by+ts-28)
        helper=(bx-ts,by-ts)
        starts.append(dict(center=c,split=[bx,by,ts],helper=helper))
        lane=[]
        for bit in (0,1):
            subset=set()
            s=({add(c,p) for p in S} if bit else set())|{add(c,(-32,-32)),helper}
            h=trace(s,end)
            for t,state in enumerate(h):
                if bit and t>=ts+1:
                    state=state-{add((bx+1,by),mul((1,-1),t-ts-1)),
                                 add((bx,by+1),mul((-1,1),t-ts-1))}
                subset.update((t,block(p,t)) for p in state)
            lane.append(subset)
        lanes.append(lane)
    return occupied,lanes,starts


def main():
    mask_tests()
    H=2048
    modules=[(-900,-500,256),(-500,-900,384),(-1100,300,512)]
    occupied,lanes,starts=base_reservations(H,modules)
    print('Protected',len(occupied),'space-time blocks',flush=True)
    routes=[]
    for j in (2,3,0,1,4,5):
        channel=j//2;branch=j%2;bx,by,ts=modules[channel]
        q=(bx+1,by) if branch==0 else (bx,by+1)
        v=(1,-1) if branch==0 else (-1,1)
        p,target=TARGETS[j]
        accepted=None;tested=0
        obstacles=[]
        for bit in (0,1):
            obs=set(occupied)
            for ch,lane in enumerate(lanes):
                for b,subset in enumerate(lane):
                    if ch!=channel or b==bit:obs|=subset
            obstacles.append(obs)
        for turns in candidates(q,ts+1,v,p,H,target):
            tested+=1;unions=[];ok=True
            for bit in (0,1):
                parts,allowed=wire_segments(q,ts+1,v,turns,H,H+560,bit)
                # Absent-branch helpers may collide with one another. Do not assume
                # their continuation is free; the full CA pilot below must measure it.
                own=reserve(parts,allowed,obstacles[bit]) if bit else set()
                if own is None:ok=False;break
                unions.append(own)
            if ok:
                accepted=turns
                for bit in (0,1):lanes[channel][bit]|=unions[bit]
                break
        print('WIRE',j,'candidates',tested,'accepted',accepted is not None,flush=True)
        if accepted is None:
            (HERE/'routing_failure.json').write_text(json.dumps(dict(wire=j,tested=tested),indent=2)+'\n')
            return
        routes.append(dict(index=j,source=q,time=ts+1,velocity=v,turns=accepted,target=p))
    centers=[a['center'] for a in starts]
    assert len({x+y for x,y in centers})==3 and len({x-y for x,y in centers})==3
    config=dict(H=H,modules=starts,routes=sorted(routes,key=lambda r:r['index']))
    (HERE/'layout.json').write_text(json.dumps(config,indent=2)+'\n')
    print('COMPILED',flush=True)


if __name__=='__main__':main()
