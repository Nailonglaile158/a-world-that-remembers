"""Round 27 finite witnesses. Python 3 standard library. No output files."""
from itertools import product


def S(x, y=0):
    return {(0, x-1, y), (0, x, y), (1, x, y-1), (1, x, y)}


def K(x, y=0):
    return S(x, y) ^ S(x+1, y)


def add(*states):
    a, b = set(), set()
    for u, v in states:
        a ^= u
        b ^= v
    return a, b


def box(x=0, y=0, p=1):
    return K(x, y) if p & 1 else set(), K(x, y) if p & 2 else set()


def ray(x, y=0, d=1):
    return S(x, y), S(x-d, y)


def faces(a):
    odd = set()
    for z, x, y in a:
        odd.symmetric_difference_update(((x, y), (x-z, y-1+z)))
    return odd


def corrected(a):
    p = faces(a)
    return a ^ {(z, x, y) for x, y in p for z in (0, 1)
                if (x-z, y-1+z) in p}


def votes(s):
    # Start with three copies of the direct vote. Toggle each detour
    # independently on the four sides of every odd face.
    counts = dict.fromkeys(s, 3)
    for x, y in faces(s):
        for f in ((0, x, y), (0, x, y+1), (1, x, y), (1, x+1, y)):
            counts[f] = counts.get(f, 0) + (-1 if f in s else 1)
    return counts


def six(a, b, c):
    v, w = votes(a), votes(b ^ c)
    return {f for f in v.keys() | w.keys() if v.get(f, 0)+w.get(f, 0) >= 4}


def gates(q):
    h = {(x, y) for z, x, y in q if not z}
    n = {(x, y) for z, x, y in q if z}
    west = {(x, y) for x, y in h if (x+1, y) in h}
    east = {(x+2, y) for x, y in west if (x+2, y-1) not in n}
    c = {(x, y) for x, y in n if (x, y-1) in n and
         (x-1, y) not in h and (x, y) not in h}
    return west ^ east ^ c ^ {(x+1, y) for x, y in c}, c


def grad(points):
    g = set()
    for x, y in points:
        g ^= S(x, y)
    return g


def tick(state):
    a, b = state[:2]
    if len(state) == 2:
        return b ^ grad(gates(corrected(a))[0]), a
    c = state[2]
    g = grad(gates(six(a, b, c))[0])
    return b ^ g, a, c ^ g


def history(start, end):
    state = start
    triple = (*start, start[0] ^ start[1])
    out = []
    for _ in range(end+1):
        a, b = state
        assert not faces(a) and not faces(b)
        assert triple == (a, b, a ^ b)
        out.append(state)
        state, triple = tick(state), tick(triple)
    return out


def dist(u, v):
    assert len(u) == len(v)
    return sum(len(a ^ b) for a, b in zip(u, v))


def check_boxes():
    for vertical, d, p, q in product((0, 1), range(1, 7), (1, 2, 3), (1, 2, 3)):
        u = add(box(p=p), box(d*(1-vertical), d*vertical, q))
        ok = (not (p & q)) or (d != 2 if vertical else d >= 4)
        assert (tick(u) == u[::-1] and tick(u[::-1]) == u) == ok
    for d, wt in enumerate((10, 8, 4, 0), 1):
        assert len(tick(add(box(), box(d)))[0]) == wt
    assert tick(add(box(), box(0, 2)))[0] == S(0, 1) ^ S(2, 1)
    for p, w in product(range(4), (18, 19, 21)):
        u = history(add(ray(-3, 1), box(p=p), ray(w, -1, -1)), 24)
        dest = {18: add(), 19: box(8), 21: box(9, 0, 2)}[w] if not p else add()
        upper = ray(21, 1) if not p else ray(-19 if p == 2 else -21, 1, -1)
        assert u[24] == add(box(p=p), dest, upper, ray(w-24, -1, -1))
    for p in (1, 2, 3):
        u = history(add(ray(-3, 1), box(8, -1, p)), 16)
        assert u[16] == add(ray(13, 1), box(8, -1, p),
                            box(9, 0, 2) if p == 1 else box(8))
    print("box pairs 108, links 12, stationary/oscillating write aids 3")


def one_box():
    # Signed direction is supplied separately from the outgoing centre.
    table = [
        [(26, 2)]*3 + [(-25, 2)]*3,
        [(26, 2), (26, 2), (26, 1), (-25, 2), (-25, 2), (-25, 1)],
        [(-28, 2), (-22, 2), (26, 4), (29, 2), (23, 2), (23, 1)],
        [(-24, 2), (-26, 2), (-26, 1), (17, 2), (25, 4), (19, 1)],
        [(26, 2), (26, 2), (26, 2), (25, 8), (23, 4), (25, 8)]]
    for y, line in enumerate(table, -2):
        for i, (x, period) in enumerate(line):
            inc = ray(-6, y) if i < 3 else ray(7, y, -1)
            u = history(add(inc, box(p=i % 3+1)), 32+period)
            d = 1 if x > 0 else -1
            rem = add(u[32], ray(x, y, d))
            for s in range(1, period+1):
                assert all(-5 <= j <= 5 for slot in rem for _, j, _ in slot)
                rem = tick(rem)
                assert u[32+s] == add(rem, ray(x+d*s, y, d))
                assert (rem == add(u[32], ray(x, y, d))) == (s == period)
    print("one isolated box + one star: 30 outgoing rays and residual cycles")


def crossing():
    for y, z, r in product((0, 1, 2, 3), (0, 1), (4, 5)):
        top = y if z else 0
        bot = y-top
        u = history(add(ray(-4, top), ray(r, bot, -1)), 26)
        free = [add(ray(-4+t, top), ray(r-t, bot, -1)) for t in range(27)]
        same = y >= 3 or (y == 1 and r == 4) or (y == 2 and r == 5)
        assert (u == free) == same
        if y == 0:
            assert u[26] == (add(ray(6), ray(-6, 0, -1)) if r == 4 else
                             add(ray(23), ray(-22, 0, -1)))
        print("cross", top, bot, r, "first difference / distance",
              next(((t, dist(a, b)) for t, (a, b) in enumerate(zip(u, free))
                    if a != b), None))
    for gap in (11, 12, 13, 14):
        u = history(add(ray(-3, 1), ray(-3-gap, 1), box()), 40)
        x = -38 if gap in (11, 13) else -21
        assert u[40] == add(box(), ray(x, 1, -1), ray(x+gap, 1, -1))


def splitter():
    base = add(box(0, -2), box(0, 2))
    for bit in (0, 1):
        start = add(base, ray(-6) if bit else add())
        u = history(start, 44)
        for t in range(18, 45):
            ref = base if t % 2 == 0 else base[::-1]  # observer only
            if bit:
                ref = add(ref, ray(t-6), ray(16-t, 0, -1),
                          box(2, 0, 2 if t % 2 == 0 else 1))
            assert u[t] == ref
        print("split", bit, "weight at 24", dist(u[24], add()))
        v = history(add(start, ray(50, 2, -1), ray(-50, -2)), 44)
        ref = add(base, ray(-6, -2))
        if bit:
            ref = add(ref, ray(38), ray(-14), ray(30, 2), box(2, 0, 2),
                      box(-17, -1), box(22, 1, 2))
        else:
            ref = add(ref, ray(6, 2, -1))
        assert v[44] == ref
    # Initial storage flips on a one-box control and on the splitter.
    for copies in (1, 2):
        state = add(*[box(0, y) for y in (-2, 2)[:copies]], ray(-6))
        u = history(state, 24)
        for mask in [((0, -1, 0),), ((0, -1, 0), (1, 0, -1))]:
            a, b = state
            hurt = (a ^ set(mask), b) if len(mask) == 1 else (a ^ set(mask), b, a ^ b)
            for a, b in u:
                ref = (a, b) if len(mask) == 1 else (a, b, a ^ b)
                assert dist(hurt, ref) == len(mask)
                hurt = tick(hurt)


def logic():
    for a, b, c in product(range(2), repeat=3):
        pair = add(ray(-3) if a else add(), ray(3, 2, -1) if b else add())
        u = history(add(pair, ray(35, 4, -1) if c else add()), 36)
        ab, abc = a*b, a*b*c
        ref = add(ray(33) if a else add(), box(0, 1) if ab else add(),
                  ray(25, 2) if ab else ray(-33, 2, -1) if b else add(),
                  box(12, 3) if abc else add(),
                  ray(17, 4) if abc else ray(-1, 4, -1) if c else add())
        assert u[36] == ref
        start = add(ray(-3, 1) if a else add(), ray(3, -1, -1) if b else add(),
                    ray(-14, 1), ray(38, 3, -1) if c else add())
        v = history(start, 38)
        z = (1-ab)*c
        ref = add(ray(35, 1) if a else add(), ray(-35, -1, -1) if b else add(),
                  add(box(), ray(-22, 1, -1)) if ab else ray(24, 1),
                  add(box(12, 2, 2), ray(16, 3)) if z else ray(0, 3, -1) if c else add())
        assert v[38] == ref
        assert ((0, 6, 1) in v[20][0]) == bool(1-ab)
        assert ((0, 16, 3) in v[38][0]) == bool(z)
        w = history(add(start, ray(-30, 2)), 55)
        # Full state, including the extra oscillator and outgoing rays in 111.
        ref = add(ray(52, 1) if a else add(), ray(-52, -1, -1) if b else add(),
                  add(box(p=2), ray(-39, 1, -1)) if ab else ray(41, 1),
                  add(ray(3, 2, -1), box(12, 2), ray(33, 3)) if z else ray(25, 2))
        if abc:
            ref = add(ref, ray(18, 1), ray(5, 3), (S(0, 1), K(0, 1)), box(1, 2, 2))
        elif ab:
            ref = add(ref, box(0, 1))
        assert w[55] == ref
        assert ((0, 25, 2) in w[55][0]) == bool(1-z)
        assert ((0, 24, 2) in w[55][1]) == bool(1-z)
        idx = 4*a + 2*b + c
        assert dist(ref, add()) == (16, 30, 24, 38, 24, 38, 44, 64)[idx]
        assert sum(map(len, ref)) + len(ref[0] ^ ref[1]) == (28, 54, 42, 68, 42, 68, 76, 112)[idx]
        print("ABC", a, b, c, "AND-AND / NAND-AND / NAND-NAND / weight",
              abc, z, 1-z, dist(ref, add()))
    bad = history(add(ray(-14, 1), ray(38, 3, -1), ray(-29, 3)), 50)
    assert bad[50] == add(ray(36, 1), ray(5, 3, -1), ray(28, 3), box(12, 2, 2))
    bad = history(add(ray(-3, 1), ray(3, -1, -1), ray(-14, 1),
                      ray(38, 3, -1), ray(-29, 3)), 50)
    assert bad[50] == add(ray(47, 1), ray(-47, -1, -1), box(),
                          ray(-34, 1, -1), ray(-13, 3, -1), ray(22, 3))


def rotate(a):
    return {(1-z, y, x) for z, x, y in a}


def turn(h, v):
    # Optional two-field candidate. Both channels sample the same old state.
    def read(u):
        return corrected(u[0]) if len(u) == 2 else six(*u)

    def publish(u, points):
        g = grad(points)
        pair = (u[1] ^ g, u[0])
        return pair if len(u) == 2 else (*pair, u[2] ^ g)

    qh, qv = read(h), read(v)
    marks = {(x-1, y+1) for z, x, y in qv if z}
    ih = {(x, y) for x, y in marks if (0, x-1, y) in qh and (0, x, y) in qh}
    iv = {(x, y) for x, y in marks if (1, x, y-1) in qv and (1, x, y) in qv}
    gh = gates(qh)[0] ^ {(x+1, y) for x, y in ih} ^ iv
    gv = {(y, x) for x, y in gates(rotate(qv))[0]} ^ ih ^ {(x, y-1) for x, y in iv}
    return publish(h, gh), publish(v, gv)


def check_turn():
    k = rotate(K(-2, 1))

    def expected(case, t):
        if case == 1:
            return ray(t-3), add()
        if case == 2:
            return add(), (k, k)
        if case == 3:
            return add(), (S(0, t), S(0, t-1))
        h = ray(t-3) if t <= 3 else (set(), S(0)) if t == 4 else add()
        v = add((k, k), (S(0, t-4) if t >= 4 else set(),
                         S(0, t-5) if t >= 5 else set()))
        return h, v

    def encode(pair, coded):
        return tuple((a, b, a ^ b) if coded else (a, b) for a, b in pair)

    for case, coded in product(range(4), (False, True)):
        state = encode(expected(case, 0), coded)
        for t in range(17):
            assert state == encode(expected(case, t), coded)
            state = turn(*state)
    print("optional turn and controls: 4 cases x 2 models x 17 frames")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run with assertions enabled")
    check_boxes()
    one_box()
    crossing()
    splitter()
    logic()
    check_turn()
    print("All witness checks passed")
