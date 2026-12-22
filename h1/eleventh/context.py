"""Round 11. The first pair selects one bit of a later eight-column signal."""
import csv
from multiprocessing import Pool
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'tenth'))
from propagation import GAPS, blanks, checked, line, move, packet, put, shifted

N = 8
DELAY = 64*N + 128
CLEAR = 128*N + 256
PING = (81, -80)
ECHO = (108, -107)
END = 208
ADDR = range(8)


def save(name, rows):
    out = HERE / 'results'
    out.mkdir(exist_ok=True)
    with (out / (name + '.csv')).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def bit(word, j):
    return (word >> j) & 1


def gap(word, j):
    return 88 - 12*j + 4*bit(word, j)


def column(word, j):
    x = -42 + 4*j
    return {(x, -50), (x, -50-gap(word, j))}


def signal(word):
    return set.union(*(column(word, j) for j in ADDR))


def probes(point):
    return set.union(*(put(k, {point}) for k in range(N)))


def tail(a, t):
    return move(packet(a), t-4*N, t) if a else set()


def debris(word, i, t):
    """All 16 non-memory points at late even t, relative to signal arrival."""
    free = signal(word) - column(word, i)
    for j in range(i):
        free.remove((-42+4*j, -50))
        free.add((49+124*j, 45-4*i+128*j))
    free |= move(column(word, i), -4*N, 0)
    assert len(free) == 16
    return shifted(free, t)


def trial(args):
    word, i, read = args
    a = GAPS[i]
    r = a + gap(word, i)
    p = signal(word)
    read_at = DELAY + CLEAR
    end = read_at + END if read else read_at
    z = blanks(N) | packet(a) | shifted(p, -DELAY)
    if read:
        z |= shifted(probes(PING), -read_at)
    assert len(z) == 4*N + 18 + N*read
    hits = [[] for _ in range(N)]
    sensors = [(ECHO[0]+60*j, ECHO[1]+64*j) for j in range(N)]
    for t in range(end+1):
        if t == DELAY:
            expected = line([a]*N) | tail(a,t) | p
            if read:
                expected |= shifted(probes(PING), -CLEAR)
            assert z == expected, (word,i,t,z^expected)
        if t == read_at or t == end:
            expected = line([r]*N) | tail(a,t) | debris(word,i,t-DELAY)
            if read:
                expected |= probes(PING) if t == read_at else shifted(probes(ECHO), END-(184-r))
            assert z == expected, (word,i,t,z^expected)
        if read and t >= read_at:
            for j, sensor in enumerate(sensors):
                if sensor in z:
                    hits[j].append(t-read_at)
        if t < end:
            z = checked(z,t)
    decoded = ''
    if read:
        assert hits == [[184-r]]*N, (word,i,hits)
        decoded = int(hits[0][0] % 8 == 0)
        assert decoded == bit(word,i)
    return dict(columns=format(word,'08b')[::-1], address=i+1, history=a,
                gap=gap(word,i), result=r, probes=int(read), steps=end,
                echoes=' '.join(str(h[0]) for h in hits if h), decoded=decoded)


def main():
    jobs = [(w,i,True) for w in range(256) for i in ADDR]
    jobs.extend((w,i,False) for w in (0,85,170,255) for i in ADDR)
    rows = []
    with Pool(5) as workers:
        for row in workers.imap(trial,jobs,chunksize=4):
            rows.append(row)
            if len(rows)%256 == 0:
                print(len(rows), flush=True)
    save('runs', rows)
    # Every undirected one-bit change of input, compared at all eight addresses.
    changes = []
    for j in ADDR:
        for i in ADDR:
            pairs = [(rows[8*w+i], rows[8*(w | (1<<j))+i]) for w in range(256) if not bit(w,j)]
            flips = sum(a['decoded'] != b['decoded'] for a,b in pairs)
            assert flips == (128 if i == j else 0)
            changes.append(dict(changed_column=j+1,address=i+1,pairs=len(pairs),flips=flips))
    save('changes', changes)
    print(len(rows),sum(r['steps'] for r in rows),sum(r['flips'] for r in changes))


if __name__ == '__main__':
    main()
