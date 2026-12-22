"""Two receivers. Old geometry controls and a single shared history writer."""
from share import (ADDR, START, H, END, PING, ECHO, checked, shifted, memory, move, packet,
                   bit, pattern, column, address, result, output, save, product)
import mixed as old


def control(i,w,dx,whole):
    a = old.address(i)
    r = a+old.gap(i,bit(w,i))
    p = old.column(i,bit(w,i))
    others = old.message(w)-p if whole else set()
    z = memory(a,0)|move(memory(a,0),dx,64)|p|others
    for t in range(1024):
        z = checked(z,t)
    first = memory(r,0)
    second = move(first,dx,64)
    sent = move(p,1016,1024)
    clean = move(others,1024,1024)
    assert first<=z
    return dict(column=i+1,message=pattern(w),all_columns=int(whole),second_x=dx,
                first_ok=int(first<=z),second_ok=int(second<=z),
                selected_forward=int(sent<=z),overlap=len(sent & clean),
                exact_plane=int(z==first|second|sent|clean))


def simple(i,w,probe,n=2):
    # The same history pair travels from one blank to the next. No guards.
    a,r = address(i),result(i,bit(w,i))
    launch = START+(n-2)*H
    read = launch+n*H
    end = read+END
    p = output(w,[0]*8)
    def put(k,q):
        return move(q,(H-4)*k,H*k)
    z = packet(a)|shifted(p,-launch)
    sensors = []
    for k in range(n):
        z |= put(k,memory(0,0))
        sensors.append(next(iter(put(k,{ECHO}))))
        if probe:
            z |= put(k,shifted({PING},-read))
    assert len(z)==(4+probe)*n+18
    hits = [[] for _ in range(n)]
    for t in range(end+1):
        if t in (launch,read,end):
            want = move(packet(a),t-4*n,t)
            counts = [0]*8
            if t>=read:
                counts[i] = n
            want |= shifted(output(w,counts),t-launch)
            for k in range(n):
                q = memory(a if t==launch else r,0)
                if probe:
                    q |= shifted({PING},t-read) if t<=read else shifted({ECHO},END-696+r)
                want |= put(k,q)
            assert z==want,(i,w,t,z^want)
        if t>=read:
            for k,s in enumerate(sensors):
                if s in z:
                    hits[k].append(t-read)
        if t<end:
            z = checked(z,t)
    assert hits==[([696-r] if probe else []) for _ in range(n)]
    return dict(stations=n,column=i+1,message=pattern(w),probes=int(probe),points=len(z),launch=launch,
                state=r,echoes=' '.join(str(h[0]) for h in hits if h),
                decoded=''.join(str(int(h[0]%8==0)) for h in hits if h))


if __name__=='__main__':
    rows = [control(*args) for args in product(ADDR,(0,85,170,255),(64,60),(False,True))]
    save('old_pair',rows)
    rows = [simple(*args) for args in product(ADDR,(0,255),(False,True))]
    rows += [simple(i,105,True,8) for i in (0,7)]
    save('one_writer',rows)
    print('single writer:',len(rows))
