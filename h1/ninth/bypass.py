"""Retest every delayed endpoint success with cuts and a source swap."""
from relay import (HERE, MESSAGE, CORES, TRIGGER, shifted, checked, tr,
                   state, crop, prepare, save)
import csv


def check(row):
    key = row['input']
    other = 'B' if key == 'A' else 'A'
    x,y,dx,dy = (int(row[k]) for k in ('x','y','dx','dy'))
    z, loc, times, end = prepare(4, key, False)
    for t in range(276):
        z = checked(z, t)
    assert (x,y) in z and (x+dx, y+dy) not in z
    z = (z-{(x,y)}) | {(x+dx, y+dy)}
    # A pulse originally heading for site 3 has an unobstructed path to site 1.
    assert loc[2]+times[2]+64 == 916
    for t in range(276,916):
        assert tr(TRIGGER,916-t) <= z
        z = checked(z,t)
    assert state(z,loc,916) == key+'--S'
    assert crop(z,0,25) == CORES[key] | TRIGGER
    results = []
    for name in ('keep','block_trigger','swap_source','block_forward'):
        u = z
        expect = key
        if name == 'block_trigger':
            u = z-TRIGGER
        if name == 'swap_source':
            u = (z-CORES[key]) | CORES[other]
            expect = other
        at_target = ''
        for t in range(916,end):
            if 964 <= t <= 1868 and name != 'block_trigger':
                pulse = tr(MESSAGE[expect],t-918)
                if t == 964 and name == 'block_forward':
                    assert pulse <= u
                    u = u-pulse
                if name != 'block_forward':
                    assert pulse <= u
            if t == 1196:
                assert state(u,loc,t)[-1] == 'S'
            if t == 1916:
                at_target = state(u,loc,t)
            u = checked(u,t)
        final = state(u,loc,end)
        assert at_target == final == expect+'--'+('S' if name.startswith('block') else expect)
        results.append(dict(input=key, x=x,y=y,dx=dx,dy=dy,action=name,
                            t916=state(z,loc,916), t1916=at_target, t2552=final))
    return results


if __name__ == '__main__':
    with (HERE/'results/perturbations.csv').open() as f:
        rows = [r for r in csv.DictReader(f) if r['end'][-1] == r['input']]
    assert len(rows) == 10
    results = [res for r in rows for res in check(r)]
    save('bypass', results)
    print(len(results), 'late arrival cases and controls checked')
