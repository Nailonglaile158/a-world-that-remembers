"""Counterexamples and supply omissions for the four-receiver apparatus."""
from fanout import (CASES, FOUR, WIRES, initial, outputs, digits, save, targets,
                    wires, track, ROOT_GATE, read)
from collections import Counter


def main():
    rows=[]
    for label,omit in [('prior_port',None),('no_first',0),('no_upper',1),('no_lower',2)]:
        for bits in CASES:
            w=1-bits[0]*bits[1]
            h=track(initial(bits,FOUR,alternate=omit is None,omit=omit),0,352,False)
            actual=outputs(h,0,FOUR)
            signal=wires(h,273)
            baseline=targets(bits,FOUR,[w]*4)
            rows.append(dict(test=label,inputs=digits(bits),root=read(h[104],ROOT_GATE),
                             t113=digits(wires(h,113)),t273=digits(signal),actual=digits(actual),
                             same_four_signals=int(signal==[w]*4),
                             same_outputs=int(actual==baseline)))
        group=[r for r in rows if r['test']==label]
        print(label,Counter(r['t273'] for r in group),sum(r['same_outputs'] for r in group),flush=True)
    save('controls.csv',rows)
    flips=[]
    for bits in CASES:
        h=track(initial(bits,FOUR,alternate=True),0,352,False)
        w=1-bits[0]*bits[1]
        for i,p in enumerate(WIRES[273]):
            downstream=track(h[273]^{p},273,352,False)
            observed=outputs(downstream,273,FOUR)
            target=targets(bits, FOUR, [w^(k==i) for k in range(4)])
            flips.append(dict(inputs=digits(bits),wire=i+1,predicted=digits(target),
                              actual=digits(observed),correct=int(target==observed)))
    print('prior port',sum(r['correct'] for r in flips),'/',len(flips),flush=True)
    save('prior_port_flips.csv',flips)


if __name__=='__main__':
    main()
