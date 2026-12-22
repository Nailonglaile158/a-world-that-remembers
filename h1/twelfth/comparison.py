"""Geometry controls, starting with the local memories already in place."""
from multiprocessing import Pool
from mixed import ORDER, SHUFFLE, bit, label, pattern, memory, move, checked, save
import context as old
from mixed import address, message, gap


def trial(args):
    layout,p,w = args
    new = layout.startswith('new')
    dx = int(layout[-2:])
    a = [(address(i) if new else old.GAPS[i]) for i in p]
    target = [v+(gap(i,bit(w,i)) if new else old.gap(w,i)) for v,i in zip(a,p)]
    def local(k,v):
        return move(memory(v,0),k*dx,k*64)
    z = message(w) if new else old.signal(w)
    z |= set.union(*(local(k,v) for k,v in enumerate(a)))
    assert len(z)==48
    for t in range(1280):
        z = checked(z,t)
    found = []
    for k in ORDER:
        strip = {(x,y) for x,y in z if -4<=x+y-k*(64+dx)<=2}
        found.append(next((str(v) for v in range(0,185,4) if strip==local(k,v)),
                          '?' if strip else '-'))
    match = ''.join(str(int(str(v)==s)) for v,s in zip(target,found))
    return dict(layout=layout,order=label(p),message=pattern(w),expected=' '.join(map(str,target)),
                states=' '.join(found),match=match,correct=match.count('1'))


if __name__=='__main__':
    jobs = [('old60',ORDER,w) for w in range(256)]
    jobs += [(s,p,w) for s in ('old60','old64','new60','new64')
             for p in (ORDER,ORDER[::-1],SHUFFLE) for w in (0,85,170,255,105)
             if not (s=='old60' and p==ORDER)]
    jobs += [('new64',(i,)*8,w) for i in ORDER for w in (0,85,170,255)]
    with Pool(4) as pool:
        rows = pool.map(trial,jobs)
    save('comparison',rows)
    print(len(rows),'controls')
