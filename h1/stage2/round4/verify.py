"""Read-only archive replay; uses AGY step directly, no round3 construction or decoder."""
import csv
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'agy'))
from sim import step


def rows(name):
    with (HERE/name).open(newline='') as f:return list(csv.DictReader(f))


def points(s):return {tuple(map(int,p.split(','))) for p in s.split()}


def main():
    cases=rows('cases.csv')
    results={r['id']:r for r in rows('results.csv')}
    frames={(r['id'],int(r['t'])):points(r['occupied']) for r in rows('frames.csv')}
    assert list(cases[0])==['id','start','port','t0','t1','end']
    assert len(cases)==len(results)==len({r['id'] for r in cases})
    # Independent check that truth changes only memory marks, not six input packets.
    clean={r['word']:points(c['start']) for c in cases for r in [results[c['id']]] if r['group']=='clean'}
    base=clean['000']
    mark={(0,-3),(1,-3),(0,0),(1,0)}
    centers=[(-672,-272),(-144,-544),(-616,784)]
    assert len(base)==66
    for word,state in clean.items():
        expected=set(base)
        for bit,(cx,cy) in zip(word,centers):
            if bit=='1':expected|={(cx+x,cy+y) for x,y in mark}
        assert state==expected
    raw_targets=[(34,163),(159,419),(52,62),(-158,-418),(-140,131),(141,-130)]
    forbidden={(x-2048*(1-2*(x%2)),y-2048*(1-2*(y%2))) for x,y in raw_targets}
    updates=snapshots=0
    for c in cases:
        ident=c['id'];s=points(c['start']);port=next(iter(points(c['port'])))
        assert not s&forbidden
        meta=results[ident]
        assert s==(clean[meta['word']]-points(meta['cut']))|points(meta['extra'])
        n0=len(s);assert n0==int(results[ident]['n0'])
        times=(int(c['t0']),int(c['t1']));code=['','']
        for t in range(int(c['end'])+1):
            if (ident,t) in frames:
                assert frames[ident,t]==s,(ident,t)
                snapshots+=1
            for j,a in enumerate(times):
                if t==a:code[j]=str(int(port in s))
            if t==int(c['end']):break
            nxt=step(s,t&1)
            assert len(nxt)==n0 and step(nxt,t&1)==s
            s=nxt;updates+=1
        raw=''.join(code)
        actual={'10':'0','01':'1'}.get(raw,'?')
        r=results[ident]
        assert r['code']==raw and r['actual']==actual
        if r['expected']!='?':assert int(r['correct'])==int(r['expected']==actual)
    assert snapshots==len(frames)
    print('Archive verified:',len(cases),'cases,',updates,'updates,',snapshots,'whole-plane snapshots')


if __name__=='__main__':main()
