"""Round 20. Pure edge update on Z². A layer is {(x,y,'h'|'n'): 1}."""


def faces(edge):
    x, y, direction = edge
    if direction == 'h':
        return (x, y), (x, y-1)
    if direction == 'n':
        return (x, y), (x-1, y)
    raise ValueError(edge)


def boundary(x, y):
    return ((x, y, 'h'), (x+1, y, 'n'), (x, y+1, 'h'), (x, y, 'n'))


def p(s, x, y):
    return (s.get((x, y, 'h'), 0) ^ s.get((x+1, y, 'n'), 0)
            ^ s.get((x, y+1, 'h'), 0) ^ s.get((x, y, 'n'), 0))


def odd(s):
    candidates = {f for edge in s for f in faces(edge)}
    return {f for f in candidates if p(s, *f)}


def r_h(a, x, y):
    return a.get((x, y, 'h'), 0) ^ (p(a, x, y) & p(a, x, y-1))


def r_n(a, x, y):
    return a.get((x, y, 'n'), 0) ^ (p(a, x, y) & p(a, x-1, y))


def local(a, x, y):
    L, R = r_h(a, x-1, y), r_h(a, x, y)
    D, U = r_n(a, x, y-1), r_n(a, x, y)
    T = R & (D ^ U)
    return L, R, D, U, T, L ^ R ^ T


def incident(x, y):
    return ((x-1, y, 'h'), (x, y, 'h'), (x, y-1, 'n'), (x, y, 'n'))


def G(a):
    # A nonzero corrected edge is either stored or on an odd face.
    # Outside their endpoints all four inputs vanish. No bounding box.
    candidates = set(a)
    for face in odd(a):
        candidates.update(boundary(*face))
    vertices = set()
    for x, y, direction in candidates:
        vertices.add((x, y))
        vertices.add((x + (direction == 'h'), y + (direction == 'n')))
    # Same-frame combinational values only. Compute each output edge by
    # reading the two endpoints, including edges not present in a.
    psi = {v: local(a, *v)[-1] for v in vertices}
    edges = {edge for v in vertices for edge in incident(*v)}
    out = {}
    for x, y, direction in edges:
        other = x + (direction == 'h'), y + (direction == 'n')
        if psi.get((x, y), 0) ^ psi.get(other, 0):
            out[x, y, direction] = 1
    return out


def xor(a, b):
    return dict.fromkeys(a.keys() ^ b.keys(), 1)


def H(a, b):
    return xor(G(a), b), a.copy()


def H_inv(c, d):
    return d.copy(), xor(c, G(d))
