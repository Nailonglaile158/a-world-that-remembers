"""Five-stage changes to the apparatus. No mid-flight interventions."""
from itertools import product
from cascade import (frames, initial, expect, place, read, save, digits, due, PITCH,
                     A, B, SOURCE, TRIGGER, SECOND, flight)

RAW = {(-4,-1),(-4,0),(-4,1),(-4,2),(-3,2),(-2,-1),(-2,0),(-1,-4),
       (-1,-2),(0,-4),(0,-1),(0,1),(1,0),(1,3),(2,3),(3,-3)}


def variant(bits, name):
    z = initial(bits)
    if name == 'raw':
        for i in range(5):
            z.difference_update(place(i, p) for p in A | B)
            z.update(place(i, p) for p in RAW)
    elif name == 'straight':
        for i in range(5):
            z.difference_update(place(i, p) for p in SOURCE | {flight(TRIGGER, -80*i)})
            z.add(place(i, flight((-84,-88), -80*i)))
    elif name == 'late2':
        if bits[2]:
            z.remove(place(1, flight(SECOND, -80)))
            z.add(place(1, flight(SECOND, -82)))
    elif name == 'idle':
        z = initial(bits, omit_source=1)
    else:
        raise ValueError(name)
    return z


def main():
    isolated = list(frames(SOURCE | {TRIGGER}, 0, 104))
    assert all((t-84, t-88) in isolated[t] for t in range(31,105))
    save('emission.csv', [dict(t=t, xy=' '.join('%d,%d'%p for p in sorted(z)))
                          for t, z in enumerate(isolated)])
    rows = []
    for name in ('raw', 'straight', 'late2', 'idle'):
        for bits in product((0,1), repeat=6):
            h = list(frames(variant(bits, name), 0, due(4)))
            actual = [read(h[due(i)], i) for i in range(5)]
            rows.append(dict(test=name, bits=digits(bits), expected=digits(expect(bits)),
                             actual=digits(actual), correct=int(actual==expect(bits))))
        print(name, sum(r['correct'] for r in rows if r['test']==name), '/ 64', flush=True)
    save('controls.csv', rows)


if __name__ == '__main__':
    main()
