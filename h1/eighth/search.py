"""Post hoc search over a fixed set of incoming lanes. Full checks in transfer.py."""
from itertools import combinations
from math import comb
from transfer import COPY, MOVE, CORES, S, branch, core, encode, save, shifted
from cascade import frames

SITES = [(x, x-d) for x in (-16, -18, -20, -22) for d in (-4, 0, 4, 8)]


def evolve(z):
    for z in frames(z, 0, 48):
        pass
    return z


def crop(z, x=0, y=0):
    return {(a, b) for a, b in z if max(abs(x-a), abs(y-b)) <= 7}


def check(packet, dest):
    # A receiver isolated at time 128, after free flight from time 48.
    sites = 'NE' if dest == 'copy' else 'T'
    for k in 'AB':
        out = evolve(CORES[k] | packet)
        if crop(out) != (CORES[k] if dest == 'copy' else S):
            return False
        for site in sites:
            incoming = shifted(branch(out, site), 80)
            if len(incoming) < 2:
                return False
            final = evolve(core(site, 'S', 128) | incoming)
            offset = -128 if site == 'N' else 128
            if crop(final, offset, offset) != core(site, k, 128):
                return False
    return True


def main():
    rows, counts = [], []
    for size in range(1, 8):
        count = {'size': size, 'tested': comb(len(SITES), size), 'copy': 0, 'move': 0}
        for pts in combinations(SITES, size):
            packet = set(pts)
            for dest in ('copy', 'move'):
                if check(packet, dest):
                    count[dest] += 1
                    rows.append(dict(mode=dest, size=size, pulse=encode(packet),
                                     chosen=int(packet == (COPY if dest == 'copy' else MOVE))))
        print(count, flush=True)
        counts.append(count)
    assert sum(r['chosen'] for r in rows) == 2
    save('counts', counts)
    save('candidates', rows)


if __name__ == '__main__':
    main()
