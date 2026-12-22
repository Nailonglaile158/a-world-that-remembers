"""Geometry and coding controls, with just the addressed column incident."""
from receiver import (ADDR,H,address,checked,col,gap,memory,move,product,save,Pool)


def control(args):
    i,b,h,layout,extra = args
    offsets = {'single':[0], 'ascending':list(ADDR), 'descending':list(reversed(ADDR))}[layout]
    a = address(i)
    r = a+gap(i,b)+extra
    p = move(col(i,b,extra),-4*h,0)
    z = p.copy()
    slots = []
    for k,j in enumerate(offsets):
        # Single-station controls stay in one place for every input.
        x,y = H*k-4*j,H*k
        old = move(memory(a,0),x,y)
        new = move(memory(r,0),x,y)
        z |= old
        slots.append((old,new))
    end = H*len(slots)
    for t in range(end):
        z = checked(z,t)
    marks = ''.join('R' if new<=z else '.' if old<=z else '?' for old,new in slots)
    forwarded = move(p,end-4,end)<=z
    expected = 0 if layout=='single' else offsets.index(h)
    read = marks[expected]=='R'
    ok = forwarded and read and marks.count('.')==len(slots)-1
    return dict(column=i+1,bit=b,prior=h,layout=layout,extra_gap=extra,states=marks,
                read=int(read),forwarded=int(forwarded),exact=int(ok))


if __name__=='__main__':
    jobs = [(i,b,h,layout,extra) for i,b,h in product(ADDR,(0,1),ADDR)
            for layout,extra in [('single',0),('single',32),('descending',0),('descending',32)]]
    jobs += [(i,b,h,'ascending',32) for i,b,h in product((0,7),(0,1),ADDR)]
    with Pool(3) as pool:
        rows = pool.map(control,jobs)
    save('controls',rows)
    print(len(rows),'controls')
