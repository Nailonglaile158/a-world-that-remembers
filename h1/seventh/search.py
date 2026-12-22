"""Reconstruct the selected signals in a restricted, post hoc search region."""
from itertools import combinations
from math import comb
from selectivity import CORES, PULSES, END, box, frames, save, encode

SITES = [(x, x-d) for x in range(-10, -19, -2) for d in (-4, 0, 4, 8)]


def run(key, packet):
    for z in frames(CORES[key] | packet, 0, END):
        pass
    return box(z)


def main():
    rows, counts, found = [], [], set()
    for size in range(1, 7):
        write = reset = universal = 0
        for pts in combinations(SITES, size):
            packet = set(pts)
            if size <= 4:
                end = run('S', packet)
                if end in (CORES['A'], CORES['B']) and all(
                        run(k, packet) == CORES[k] for k in 'AB'):
                    key = 'A' if end == CORES['A'] else 'B'
                    write += 1
                    rows.append(dict(size=size, type='write_'+key, points=encode(pts)))
                    if packet == PULSES[key]:
                        found.add(key)
            if all(run(k, packet) == CORES['S'] for k in 'AB'):
                reset += 1
                safe = run('S', packet) == CORES['S']
                universal += int(safe)
                rows.append(dict(size=size, type='reset_all' if safe else 'reset_AB',
                                 points=encode(pts)))
                for k in 'FR':
                    if packet == PULSES[k]:
                        found.add(k)
        counts.append(dict(size=size, tested=comb(len(SITES), size),
                           writes=write if size <= 4 else 'untested',
                           resets_AB=reset, resets_all=universal))
    assert found == set('ABFR')
    save('counts', counts)
    save('candidates', rows)
    print(counts)


if __name__ == '__main__':
    main()
