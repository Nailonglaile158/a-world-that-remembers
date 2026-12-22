"""Round 11. Separate the first signal in flight from the state it left behind."""
from context import (ADDR, CLEAR, DELAY, GAPS, N, blanks, checked, debris, gap,
                     line, packet, save, shifted, signal, tail)

WORD = 170  # left to right 01010101
STATES = (0,) + GAPS


def advance(z, start, end):
    for t in range(start, end):
        z = checked(z,t)
    return z


def classify(z):
    # At the end, all other occupied points must be receding outside this strip.
    local = {(x,y) for x,y in z if -4 <= x+y <= 124*(N-1)+2}
    for x,y in z-local:
        assert ((x+y > 124*(N-1)+4 and x%2 == y%2 == 0) or
                (x+y < -6 and x%2 == y%2 == 1))
    matches = [r for r in range(0,97,4) if line([r]*N) == local]
    assert len(matches) == 1
    return matches[0]


def main():
    p = signal(WORD)
    rows = []
    for original in STATES:
        start = blanks(N) | (packet(original) if original else set())
        waiting = advance(start | shifted(p, -DELAY), 0, DELAY)
        assert waiting == line([original]*N) | tail(original,DELAY) | p
        for a in STATES:
            # A separate counterfactual branch. Replace just the eight local cores.
            z = (waiting - line([original]*N)) | line([a]*N)
            assert len(z) == len(waiting)
            z = advance(z, DELAY, DELAY+CLEAR)
            r = classify(z)
            if a:
                i = GAPS.index(a)
                assert r == a + gap(WORD,i)
                rest = debris(WORD,i,CLEAR)
            else:
                assert r == 0
                rest = shifted(p,CLEAR)
            assert z == line([r]*N) | tail(original,DELAY+CLEAR) | rest
            rows.append(dict(first=original, memory_at_640=a, replacement=int(a!=original),
                             result=r, columns='01010101'))
    save('swaps', rows)
    rows = []
    for a in STATES:
        for offset in (None, 0, 2, 4, 128):
            z = blanks(N) | (packet(a) if a else set())
            if offset is not None:
                z |= shifted(p, -DELAY-offset)
            z = advance(z,0,DELAY+CLEAR)
            r = classify(z)
            if not a or offset in (None,2):
                assert r == a
            else:
                assert r == a + gap(WORD,GAPS.index(a))
            rows.append(dict(first=a, second_delay='' if offset is None else DELAY+offset,
                             result=r, points=len(z)))
    save('timing', rows)
    print('81 branches and 45 timing controls passed')


if __name__ == '__main__':
    main()
