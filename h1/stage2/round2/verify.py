"""Read-only replay of the serialized review input using the existing AGY engine.

Does not import the round2 simulator, layout builder, decoder or search.
"""
import csv
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'agy'))
from sim import step


def load(name):
    with (HERE/name).open(newline='') as f:
        return list(csv.DictReader(f))


def coords(value):
    return {tuple(map(int,p.split(','))) for p in value.split()}


def main():
    cases=load('cases.csv')
    expected_events={(r['id'],int(r['slot'])):r for r in load('events.csv')}
    frames={(r['id'],int(r['t'])):coords(r['occupied']) for r in load('frames.csv')}
    results={r['id']:r for r in load('results.csv')}
    assert list(cases[0])==['id','start','ports0','ports1','slots','gap','end']
    assert len(results)==len(cases)==len({r['id'] for r in cases})
    updates=observations=snapshots=0
    for case in cases:
        ident=case['id'];s=coords(case['start']);n0=len(s)
        assert n0==int(results[ident]['n0'])
        ps=[coords(case['ports0']),coords(case['ports1'])]
        assert not ps[0]&ps[1]
        slots=int(case['slots']);gap=int(case['gap']);end=int(case['end'])
        windows=[[[],[]] for _ in range(slots)]
        meta=results[ident]
        bit=int(meta['bit'])
        reference=({(0,-3),(1,-3),(0,0),(1,0)} if meta['group']=='baseline' else
                   {(0,1),(0,2),(1,1),(1,2)}) if bit else set()
        saves=[True]*slots
        for t in range(end+1):
            if bit and meta['group']!='baseline':
                assert reference<=s,(ident,t,'static marker lost a cell')
            if (ident,t) in frames:
                assert s==frames[ident,t],(ident,t,'snapshot')
                snapshots+=1
            for j in range(slots):
                if gap*j+64<=t<=gap*j+112:
                    for b,p in enumerate(ps):
                        if s&p:
                            windows[j][b].append(t)
                if t-gap*j in (112,116,120):
                    local={(x,y) for x,y in s if max(abs(x),abs(y))<=10}
                    saves[j] &= local==reference
            if t==end:
                break
            nxt=step(s,t&1)
            assert len(nxt)==n0 and step(nxt,t&1)==s
            s=nxt;updates+=1
        for j,ts in enumerate(windows):
            r=expected_events[ident,j]
            bits=list(map(bool,ts))
            value='0' if bits==[True,False] else '1' if bits==[False,True] else '?'
            assert value==r['read']
            assert [' '.join(map(str,a)) for a in ts]==[r['hits0'],r['hits1']]
            assert int(r['saved'])==int(saves[j])
            assert int(r['read_ok'])==int(value==str(bit))
            assert int(r['both_ok'])==int(saves[j] and value==str(bit))
            observations+=1
        own_events=[expected_events[ident,j] for j in range(slots)]
        assert int(meta['read_ok'])==int(all(int(e['read_ok']) for e in own_events))
        assert int(meta['save_ok'])==int(all(saves))
        assert int(meta['both_ok'])==int(all(int(e['both_ok']) for e in own_events))
    assert snapshots==len(frames) and observations==len(expected_events)
    print('Archive replay OK:',len(cases),'cases,',updates,'updates,',
          observations,'read windows,',snapshots,'whole-plane snapshots')


if __name__=='__main__':
    main()
