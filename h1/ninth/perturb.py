"""Move one occupied point in a single copy of a closed four-site run."""
from collections import Counter
from itertools import product
from relay import MESSAGE, tr, prepare, state, checked, save


def main():
    rows = []
    for key in 'AB':
        original, loc, times, end = prepare(4, key, False)
        t = times[1]+112
        for u in range(t):
            original = checked(original, u)
        beam = tr(MESSAGE[key], loc[1]+46)
        assert beam <= original
        for x,y in sorted(beam):
            for dx,dy in product(range(-4, 5), repeat=2):
                if (x+dx, y+dy) in original:
                    continue
                z = original - {(x, y)} | {(x+dx, y+dy)}
                record = {}
                for u in range(t, end):
                    z = checked(z, u)
                    assert len(z) == len(original)
                    if u+1 == times[2]+48:
                        record['received'] = state(z, loc, u+1)
                    if u+1 == times[3]+48:
                        record['downstream'] = state(z, loc, u+1)
                record['end'] = state(z, loc, end)
                rows.append(dict(input=key, x=x, y=y, dx=dx, dy=dy,
                                 radius=max(abs(dx),abs(dy)), **record))
    save('perturbations', rows)
    for key in 'AB':
        print(key, Counter((r['received'][2],r['downstream'][3],r['end'][3])
                           for r in rows if r['input']==key))


if __name__ == '__main__':
    main()
