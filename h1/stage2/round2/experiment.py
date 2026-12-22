"""Frozen-protocol validation and review inputs. Writes only in round2."""
import csv
import json
from itertools import product
from engine import *
from search import write


def hits(path, ports, start):
    times=[[t for t in range(start+64,start+113) if path[t]&p] for p in ports]
    bits=[bool(ts) for ts in times]
    value='0' if bits==[True,False] else '1' if bits==[False,True] else '?'
    return value,times


def configuration():
    rows=list(csv.DictReader((HERE/'oscillator_candidates.csv').open()))
    def score(r):
        s=decode(r['core'])|initial_pulse(decode(r['entrance']),0)
        xs,ys=zip(*s)
        return (len(s),(max(xs)-min(xs)+1)*(max(ys)-min(ys)+1),r['core'],r['entrance'])
    r=min(rows,key=score)
    cfg=dict(core=r['core'],entrance=r['entrance'],ports0=r['ports0'],ports1=r['ports1'],
             window=[64,112],save_times=[112,116,120],selection='fewest points then nominal bbox area then coordinates')
    (HERE/'configuration.json').write_text(json.dumps(cfg,indent=2)+'\n')
    return decode(r['core']),decode(r['entrance']),[decode(r['ports0']),decode(r['ports1'])]


def main():
    mask_tests()
    core,entrance,ports=configuration()
    base_ports=[{(40,40)},{(-43,-43)}]
    cases=[];results=[];events=[];frames=[];costs=[];collisions=[]

    def record(group,bit,c,en,ps,deltas,probe_on=True):
        ident='c%04d'%len(cases)
        initial=set(c) if bit else set()
        for j,d in enumerate(deltas):
            if probe_on:
                pulse=initial_pulse(en,192*j+d)
                # This function's reference epoch grows with j, all future pulses at t=0.
                assert not pulse & initial, (group,bit,deltas,j,encode(pulse & initial))
                initial |= pulse
        end=192*(len(deltas)-1)+120
        path=trace(initial,end)
        clean=trace(c if bit else set(),end)
        cases.append(dict(id=ident,start=encode(initial),ports0=encode(ps[0]),ports1=encode(ps[1]),
                          slots=len(deltas),gap=192,end=end))
        all_read=all_save=True
        for j,d in enumerate(deltas):
            start=192*j
            value,ts=hits(path,ps,start)
            save=all(local(path[start+t])==clean[start+t] for t in (112,116,120))
            all_read &= value==str(bit)
            all_save &= save
            ev=dict(id=ident,slot=j,delta=d,read=value,hits0=' '.join(map(str,ts[0])),
                    hits1=' '.join(map(str,ts[1])),saved=int(save),read_ok=int(value==str(bit)),
                    both_ok=int(save and value==str(bit)))
            events.append(ev)
        results.append(dict(id=ident,group=group,bit=bit,deltas=' '.join(map(str,deltas)),
                            probes=int(probe_on)*len(en)*len(deltas),n0=len(initial),
                            read_ok=int(all_read),save_ok=int(all_save),both_ok=int(all_read and all_save)))
        keep={0,end}
        # Every single-read observation frame is archived; multi-read snapshots around each window.
        for j in range(len(deltas)):
            keep.update(192*j+t for t in ((64,88,112,116,120) if len(deltas)>1 else range(64,121)))
        if bit and deltas==[0,0]:
            for t in range(89,end):
                blocks={}
                for x,y in path[t]:
                    key=((x-(t&1))//2*2+(t&1),(y-(t&1))//2*2+(t&1))
                    blocks.setdefault(key,set()).add((x,y))
                remote=[(o,pts) for o,pts in blocks.items()
                        if len(pts)>1 and all(max(map(abs,p))>10 for p in pts)]
                if remote:
                    for origin,pts in remote:
                        collisions.append(dict(id=ident,t=t,origin=encode({origin}),before=encode(pts),
                                               after=encode(step(pts,t&1))))
                    keep.update(range(t-2,t+4))
                    break
        for t in sorted(keep):
            frames.append(dict(id=ident,t=t,occupied=encode(path[t])))
        xs,ys=zip(*initial) if initial else ((0,),(0,))
        costs.append(dict(id=ident,n0=len(initial),width=max(xs)-min(xs)+1 if initial else 0,
                          height=max(ys)-min(ys)+1 if initial else 0,
                          area=(max(xs)-min(xs)+1)*(max(ys)-min(ys)+1) if initial else 0,
                          end=end,window_end=192*(len(deltas)-1)+112))
        # Record first multi-source collision, preserving exact input/output masks.
        if probe_on and len(deltas)==1 and (deltas[0] in (-2,0,2,11)):
            part=[set(c) if bit else set(), initial_pulse(en,deltas[0])]
            for t in range(end):
                independent_union=set().union(*(step(s,t&1) for s in part))
                if path[t+1]!=independent_union:
                    blocks={}
                    for x,y in path[t]:
                        key=((x-(t&1))//2*2+(t&1),(y-(t&1))//2*2+(t&1))
                        blocks.setdefault(key,set()).add((x,y))
                    for origin,pts in sorted(blocks.items()):
                        if pts & part[0] and pts & part[1]:
                            collisions.append(dict(id=ident,t=t,origin=encode({origin}),before=encode(pts),
                                                   after=encode(step(pts,t&1))))
                    break
                part=[step(s,t&1) for s in part]
        return path

    for name,c,en,ps in [('static',core,entrance,ports),('baseline',S,{(-16,-16)},base_ports)]:
        for bit in (0,1):
            for d in range(-30,31):
                record(name,bit,c,en,ps,[d])
    for bit in (0,1):
        record('no_probe',bit,core,entrance,ports,[0],probe_on=False)
    for ds in product((-4,-2,0,2,4),repeat=2):
        for bit in (0,1):
            record('repeat2',bit,core,entrance,ports,list(ds))
    for ds in product((-4,-2,0,2,4),repeat=3):
        for bit in (0,1):
            record('repeat3',bit,core,entrance,ports,list(ds))
    long_sequences=[[d]*16 for d in (-4,-2,0,2,4)]
    long_sequences += [[-4,4]*8,[4,-4]*8,([-4,-2,0,2,4,2,0,-2]*2)]
    for ds in long_sequences:
        for bit in (0,1):
            record('repeat16',bit,core,entrance,ports,ds)
    write('cases.csv',cases);write('results.csv',results);write('events.csv',events)
    write('frames.csv',frames);write('costs.csv',costs);write('collisions.csv',collisions)
    summary=[]
    for group in sorted({r['group'] for r in results}):
        for bit in (0,1):
            rs=[r for r in results if r['group']==group and r['bit']==bit]
            summary.append(dict(group=group,bit=bit,cases=len(rs),read_fail=sum(not r['read_ok'] for r in rs),
                                save_fail=sum(not r['save_ok'] for r in rs),both_fail=sum(not r['both_ok'] for r in rs)))
    write('summary.csv',summary)
    # Assertions apply only to predeclared primary and derived measured interval, never to odd phases.
    for r in results:
        if r['group']=='static' and int(r['deltas']) in (-4,-2,0,2,4):
            assert r['both_ok']
    print('Recorded',len(cases),'cases,',len(events),'read windows;',
          sum(r['end'] for r in costs),'checked natural updates',flush=True)
    print('Summary:',summary,flush=True)


if __name__=='__main__':
    main()
