"""Compare every frame with a per-site reference. Intervene only in separate copies."""
from itertools import product
from collections import Counter
from cascade import (frames, expect, initial, save, digits, due, read, place, FIRST,
                     flight, REFLECTED, TRANSMITTED, PITCH, TRIGGER)


def reference(z, t):
    out = set()
    for x, y in z:
        xx = x + (1 if (x-t)%2 == 0 else -1)
        yy = y + (1 if (y-t)%2 == 0 else -1)
        if (xx, y) in z or (x, yy) in z:
            out.add((x, y))
        elif (xx, yy) in z:
            out.add((xx, y))
        else:
            out.add((xx, yy))
    return out


def compare(path):
    for t, (a, b) in enumerate(zip(path, path[1:])):
        assert reference(a, t) == b
        assert reference(b, t) == a


def checked(bits, rows):
    n = len(bits)-1
    expected = expect(bits)
    h = list(frames(initial(bits), 0, due(n-1)))
    compare(h)
    assert [read(h[due(i)], i) for i in range(n)] == expected
    for i in range(n-1):
        t = due(i)
        link = place(i, REFLECTED)
        assert link == place(i+1, flight(FIRST, 24))
        changed = h[t] ^ {link}
        downstream = list(frames(changed, t, due(n-1)))
        # t is even, so a copy can restart the comparison at phase zero.
        compare(downstream)
        transport = 0
        for j, alt in enumerate(downstream):
            if alt ^ h[t+j] != {place(i, flight(REFLECTED, j))}:
                break
            transport += 1
        assert transport >= 2
        target = expect([1-expected[i], *bits[i+2:]])
        actual = [read(downstream[PITCH*(k-i)], k) for k in range(i+1, n)]
        assert actual == target
        rows.append(dict(bits=digits(bits),stage=i+1,t=t,wire_xy=str(link),
                         action='remove' if expected[i] else 'add',
                         single_difference_frames=transport,
                         old=digits(expected[i+1:]),predicted=digits(target),
                         actual=digits(actual),next_changed=int(actual[0]!=expected[i+1]),
                         last_changed=int(actual[-1]!=expected[-1])))


def main():
    rows = []
    for bits in product((0, 1), repeat=6):
        checked(bits, rows)
    save('interventions.csv', rows)
    print('verified', len(rows), 'flips',Counter(r['action'] for r in rows),
          'immediate changes',sum(r['next_changed'] for r in rows),
          'final changes',sum(r['last_changed'] for r in rows),
          'free frames',Counter(r['single_difference_frames'] for r in rows))
    for n in (8, 16):
        for bits in ((0,)*(n+1), (1,)*(n+1), (0,)+(1,)*n):
            h = list(frames(initial(bits), 0, due(n-1)))
            compare(h)
            assert [read(h[due(i)], i) for i in range(n)] == expect(bits)
        print('verified three depth', n, 'paths')


if __name__ == '__main__':
    main()
