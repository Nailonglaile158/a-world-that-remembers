"""Read-only controls use separate worlds. Interventions never enter the main runs."""
from feedback import (CASES, SE, NW, SW, NE, expected, digits, trace, initial,
                      log, center, certify, save, PERIOD)


def interventions():
    branches, cuts = [], []
    for b in CASES:
        w,l,r,f=expected(b)
        h=trace(initial(b),0,450)
        for j,pt in enumerate(((-20,21),(21,-20))):
            # At t=416 a reflected wave is 20 updates away from the junction.
            assert (pt in h[416])==bool((l,r)[j])
            alt=trace(h[416]^{pt},416,437)
            left,right = l^(j==0),r^(j==1)
            actual=center(alt[-1])=={SE,NW}
            assert actual==bool(left*right)
            branches.append(dict(bits=digits(b),flip='SW' if j==0 else 'NE',L=left,R=right,
                                 predicted=left*right,actual=int(actual),changed=int(actual!=f)))
        if not f:
            continue
        for mask in (1,2,3):
            remove={p for i,p in enumerate(((14,14),(-13,-13))) if mask & (1<<i)}
            assert remove<=h[450]
            alt=trace(h[450]-remove,450,628)
            cert=certify(alt[-1],628,384)
            assert cert['period']==(4 if mask==3 else 384)
            assert len(center(alt[-1]))==2-len(remove)
            cuts.append(dict(bits=digits(b),cut=('SE','NW','both')[mask-1],
                             t628=log(alt[-1]),**cert))
    save('merge_flips.csv',branches)
    save('cut.csv',cuts)
    print('return flips',len(branches),'changed',sum(row['changed'] for row in branches),
          'wire cuts',len(cuts),flush=True)


def stop():
    rows=[]
    for b in CASES:
        if not expected(b)[-1]:
            continue
        for count in (1,2,3):
            pt=(179+PERIOD*count,16-PERIOD*count)
            z=initial(b)|{pt}
            t=628+PERIOD*count
            h=trace(z,0,t)
            merges=[i for i,zt in enumerate(h) if center(zt)=={SW,NE} and i%2==0]
            assert merges==[436+PERIOD*k for k in range(count)]
            cert=certify(h[-1],t)
            assert not cert['center_events']
            rows.append(dict(bits=digits(b),requested=count,observed=len(merges),
                             stop_x=pt[0],stop_y=pt[1],merge_steps=' '.join(map(str,merges)),
                             check_t=t,**cert))
    save('stop.csv',rows)
    print('timed stops',len(rows),flush=True)


def timing():
    rows=[]
    for shift in range(-12,13,4):
        h=trace(initial((0,)*6,shift),0,1076)
        t=436+shift
        assert {(shift+1,-shift),(shift,1-shift)}<=h[t]
        rows.append(dict(NE_shift=shift,SW_due=436,NE_due=436+2*shift,
                         collision_t=t,block_x=shift,block_y=-shift,
                         t437=log(h[437]),t628=log(h[628]),t1076=log(h[1076])))
    save('timing.csv',rows)
    print('timing controls',len(rows))


if __name__=='__main__':
    interventions()
    timing()
    stop()
