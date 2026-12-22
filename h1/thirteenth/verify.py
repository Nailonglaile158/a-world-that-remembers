"""Local certificates for the three time intervals in share.py."""
from share import (ADDR, START, H, END, PING, ECHO, address, column, result, initial,
                   debris, product, move, shifted, checked, memory, save)


def bounds(z):
    u = [x+y for x,y in z]
    v = [x-y for x,y in z]
    return min(u),max(u),min(v),max(v)


def preparation(i):
    z = initial(i)
    a = address(i)
    for t in range(START+1):
        lo,hi,left,right = bounds(z)
        assert -320<=lo and hi<=702 and -1680<=left and right<=1968
        if t>=185:
            assert z==memory(a,t)|debris(i,t)
        if t<START:
            z = checked(z,t)


def active(i,b):
    z = memory(address(i),0)|column(i,b)
    touched = set()
    limits = []
    for t in range(H+1):
        limits.append(bounds(z))
        if t<H:
            # Incoming columns consist of even/even cells in the t=0 frame.
            # Subtract t from each block origin to use the free-flight frame.
            touched.update((x-(x-t)%2-t,y-(y-t)%2-t) for x,y in z)
            z = checked(z,t)
    assert z==memory(result(i,b),0)|move(column(i,b),H-4,H)
    lo,hi,left,right = (f(v) for f,v in zip((min,max,min,max),zip(*limits)))
    assert -1168<=lo and hi<=1212 and 8<=left and right<=580
    cases = 0
    for j,c,h in product(ADDR,(0,1),range(-8,8)):
        if j==i:
            continue
        # h = number of previous reads of j minus previous reads of i.
        free = move(column(j,c),-4*h,0)
        assert not (touched & free),(i,b,j,c,h)
        cases += 1
    return dict(column=i+1,bit=b,history=address(i),state=result(i,b),
                u_min=lo,u_max=hi,v_min=left,v_max=right,other_cases=cases)


def observe(i,b):
    r = result(i,b)
    z = memory(r,0)|{PING}
    hits = []
    for t in range(END+1):
        lo,hi,_,_ = bounds(z)
        assert -4<=lo and hi<=2
        if ECHO in z:
            hits.append(t)
        if t<END:
            z = checked(z,t)
    assert hits==[696-r] and int(hits[0]%8==0)==b
    assert z==memory(r,0)|shifted({ECHO},END-hits[0])
    return hits[0]


def main():
    rows = []
    for i in ADDR:
        preparation(i)
        for b in (0,1):
            r = result(i,b)
            for s in (address(i),r):
                for t in range(4):
                    z = memory(s,t)
                    lo,hi,left,right = bounds(z)
                    assert lo>=-4 and hi<=2 and 8<=left and right<=580
                    assert checked(z,t)==memory(s,t+1)
            row = active(i,b)
            row['echo'] = observe(i,b)
            rows.append(row)
    # Bounds include the shifts of every forward column, even one already read eight times.
    lanes = []
    for i in ADDR:
        xs = set()
        for b,n in product((0,1),range(9)):
            c = move(column(i,b),-4*n,0)
            lo,hi,left,right = bounds(c)
            assert -1200<=lo and hi<=-320 and -20<=left and right<=580
            xs.update(x for x,y in c)
        assert all(xs.isdisjoint(lane) for lane in lanes)
        lanes.append(xs)
    save('local',rows)
    print(len(rows),sum(row['other_cases'] for row in rows))


if __name__=='__main__':
    main()
