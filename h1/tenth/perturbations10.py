"""Counterfactuals and phase sensitivity for the unprobed eight-site chain."""
from propagation import (S, GAPS, PERIOD, put, memory, checked, blanks, line, packet,
                  move, shifted, separated, save, encode)


def run(z,start,end):
    for t in range(start,end):
        z = checked(z,t)
    return z


N = 8
END = PERIOD*N+128


def switches():
    rows = []
    for s in GAPS:
        for i in range(1,N-1):
            a = put(i,{(-14,-18)})
            b = put(i,{(-14,-18-s)})
            z0 = blanks(N) | packet(s)
            t = i*PERIOD
            z = run(z0,0,t)
            assert z == line([s]*i+[0]*(N-i)) | a | b
            after = run(z,t,t+48)
            outgoing = put(i,move(packet(s),44,48))
            assert after == line([s]*(i+1)+[0]*(N-i-1)) | outgoing
            trials = [
                ('omit_station',0,z0-put(i,S),[s]*i+[None]+[0]*(N-i-1)),
                ('block_in',t,z-a-b,[s]*i+[0]*(N-i)),
                ('remove_head',t,z-a,[s]*i+[0]*(N-i)),
                ('remove_tail',t,z-b,[s]*i+[None]*(N-i)),
                ('block_out',t+48,after-outgoing,[s]*(i+1)+[0]*(N-i-1)),
            ]
            for name,start,w,exp in trials:
                final = run(w,start,END)
                result = separated(final,N,END)
                assert result == ' '.join('-' if k is None else str(k) for k in exp), (s,i,name,result)
                rows.append(dict(gap=s,site=i+1,action=name,t=start,observed=END,stations=result))
    save('cuts',rows)


def swap():
    rows = []
    i = 3
    t = i*PERIOD+48
    for s in GAPS:
        z = run(blanks(N)|packet(s),0,t)
        for new in GAPS:
            if new == s:
                continue
            for which in ('pulse','memory'):
                if which == 'pulse':
                    remove,add = [put(i,move(packet(k),44,48)) for k in (s,new)]
                    exp = [s]*(i+1)+[new]*(N-i-1)
                else:
                    remove,add = [put(i,memory(k,0)) for k in (s,new)]
                    exp = [s]*N
                    exp[i] = new
                w = (z-remove)|add
                assert remove <= z and len(z)==len(w)
                final = run(w,t,END)
                result = separated(final,N,END)
                assert result == ' '.join(map(str,exp))
                rows.append(dict(gap=s,new=new,action=which,site=i+1,t=t,
                                 removed=encode(remove),added=encode(add),stations=result))
    save('swaps',rows)


def phases():
    rows = []
    # Delay the pair by an even number of steps without changing its direction
    # or the phase of the background at initialization.
    for s in GAPS:
        for delay in (0,2,4,6):
            z = blanks(N) | shifted(packet(s),-delay)
            final = run(z,0,END)
            result = separated(final,N,END)
            assert result == ' '.join([str(s if delay%4==0 else 0)]*N)
            rows.append(dict(gap=s,delay=delay,stations=result,other=encode(final-line([s if delay%4==0 else 0]*N))))
    save('phases',rows)


if __name__ == '__main__':
    phases()
    switches()
    swap()
    print('Phase tests, cuts and swaps passed')
