"""Follow-up on selected H1 examples. No changes to the primary run."""
from run import (A,B,PORT,READ,DELAYS,RULES,backgrounds,window,histories,walk,
                 measure,save,trial)
rule = RULES['main']

def coords(s):
    return ' '.join('%d,%d'%xy for xy in sorted(s))

def repeat(idx,pair):
    rows = []
    for t in (32,52,72,92):
        assert all(PORT not in z for z in pair)
        result=measure(pair,0,rule)
        after=tuple(list(walk(z|{PORT},rule,20))[-1] for z in pair)
        assert all(max(abs(x),abs(y))<127 for z in after for x,y in z)
        rows.append(dict(background_id=idx,delay=t,after_A=coords(window(after[0])),
                         after_B=coords(window(after[1])),**result))
        pair=after
    return rows

def main():
    trace, repeated, reduced = [],[],[]
    for idx,bg in backgrounds(100):
        if idx not in (4,19,44):
            continue
        base=list(walk(bg,rule,64))
        for t,pair in enumerate(histories(bg,rule),1):
            if t<32:
                continue
            w=tuple(map(window,pair))
            def diff(z):
                return measure(z,t%2,rule)['diff']
            trace.append(dict(background_id=idx,t=t,window_A=coords(w[0]),window_B=coords(w[1]),
                              no_write=coords(window(base[t-1])),world=diff(pair),center=diff(w),
                              left=diff([window(z,-1) for z in pair]),
                              right=diff([window(z,1) for z in pair]),
                              wide=diff([{(x,y) for x,y in z if -8<=x<8 and -8<=y<8} for z in pair])))
            if idx==19:
                continue
            assert sorted(map(len,w))==[0,4] and window(base[t-1]) in w
            if t==32:
                repeated.extend(repeat(idx,pair))
                core=window(base[t-1])
                cycle=list(walk(core,rule,4))
                assert cycle[-1]==core and cycle[1]!=core
                print(idx,'cycle',*[coords(z) for z in cycle])
                small=list(trial(core,idx,'four_points',rule))
                original=list(trial(bg,idx,'main',rule))
                for a,b in zip(small,original):
                    assert all(a[key]==b[key] for key in ('A0','A1','B0','B1'))
                reduced.extend(small)
            assert window(base[t-1])==cycle[(t-33)%4]
    save('steps.csv',trace)
    save('repeat.csv',repeated)
    save('reduced.csv',reduced)
    print('repeated',[(r['background_id'],r['delay'],r['diff']) for r in repeated])
    print('19 larger window', [r['wide'] for r in trace if r['background_id']==19 and r['t'] in DELAYS])
if __name__=='__main__':
    main()
