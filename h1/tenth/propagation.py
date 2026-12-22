"""Round ten: one pair, a line of blank oscillators, no launch schedule."""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'ninth'))
from relay import CORES, S, CYCLE, checked, shifted, encode

GAPS = tuple(range(4, 33, 4))
PERIOD = 64
PING, ECHO = (41, -40), (68, -67)


def save(name, rows):
    folder = HERE/'results'
    folder.mkdir(exist_ok=True)
    with (folder/(name+'.csv')).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def move(z, x, y):
    return {(a+x, b+y) for a,b in z}


def put(i, z):
    return move(z, (PERIOD-4)*i, PERIOD*i)


def packet(s):
    return {(-14, -18), (-14, -18-s)}


def memory(s, t):
    # The incoming gap determines both the spatial shift and the phase.
    h = s//2
    return move(CYCLE['S'][(t-h) % 4], h, -h)


def line(values, t=0):
    return set().union(*(put(i, memory(s, t)) for i, s in enumerate(values) if s is not None))


def blanks(n):
    return line([0]*n)


def separated(z, n, t):
    values = []
    for i in range(n):
        x, y = (PERIOD-4)*i, PERIOD*i
        local = {(a-x,b-y) for a,b in z if abs(a-x) <= 22 and abs(b-y) <= 22}
        match = next((str(s) for s in (0,)+GAPS if local == memory(s,t)), None)
        values.append(match if match is not None else ('?' if local else '-'))
    return ' '.join(values)


def verify_cell():
    rows = []
    # Exact finite transition used in the length induction.
    for s in GAPS:
        z = S | packet(s)
        sums = []
        for t in range(PERIOD+1):
            sums.extend(x+y for x,y in z)
            if t >= 18+s//2:
                assert z == memory(s,t) | move(packet(s), t-4, t)
            if t < PERIOD:
                z = checked(z,t)
        assert min(sums) >= -64 and max(sums) <= 92
        assert z == memory(s,0) | put(1,packet(s))
        assert memory(s,0) != memory(s,2)
        for t in range(4):
            assert checked(memory(s,t),t) == memory(s,t+1)
        rows.append(dict(gap=s, input=encode(packet(s)), split=18+s//2,
                         output_64=encode(z-memory(s,0)), state_64=encode(memory(s,0)),
                         u_min=min(sums), u_max=max(sums)))
    assert len({frozenset(memory(s,0)) for s in (0,)+GAPS}) == 9
    assert move(CORES['A'],4,-4) == memory(12,0)
    assert move(CORES['B'],4,-4) == memory(4,0)
    assert all(-4 <= a+b <= 2 for s in (0,)+GAPS for t in range(4) for a,b in memory(s,t))
    save('cell',rows)


def trial(n, s, delay=0, read=False):
    assert delay % 4 == 0
    z = blanks(n)
    if s:
        z |= shifted(packet(s), -delay)
    end = delay+n*PERIOD
    read_at = end+64
    if read:
        z |= shifted(set.union(*(put(i,{PING}) for i in range(n))), -read_at)
    count = len(z)
    assert count == 4*n + 2*bool(s) + n*read
    final = read_at+128 if read else end
    hits = [[] for i in range(n)]
    handoffs = []
    expected = line([s]*n)
    for t in range(final+1):
        if delay <= t <= end and (t-delay) % PERIOD == 0:
            i = (t-delay)//PERIOD
            predicted = line([s]*i + [0]*(n-i))
            if s:
                predicted |= put(i, packet(s))
            if read:
                predicted |= shifted(set.union(*(put(j,{PING}) for j in range(n))), t-read_at)
            assert z == predicted, (n,s,t,z^predicted)
            handoffs.append(t)
        # Verify the full plane also at each local writing event.
        if s and delay <= t < end and (t-delay) % PERIOD == 18+s//2:
            i = (t-delay)//PERIOD
            predicted = line([s]*(i+1)+[0]*(n-i-1), t)
            predicted |= put(i,move(packet(s),14+s//2,18+s//2))
            if read:
                predicted |= shifted(set.union(*(put(j,{PING}) for j in range(n))), t-read_at)
            assert z == predicted
        if read and t == read_at:
            assert all(put(i,{PING}) <= z for i in range(n))
        if read and 64 <= t-read_at <= 112:
            for i in range(n):
                if (ECHO[0]+(PERIOD-4)*i,ECHO[1]+PERIOD*i) in z:
                    hits[i].append(t-read_at)
        if t < final:
            z = checked(z,t)
    assert len(handoffs) == n+1
    assert all(v == ([104-s] if read else []) for v in hits)
    # Compare all points, including the final onward signal and every reflected probe.
    if s:
        expected |= shifted(put(n, packet(s)), final-end)
    if read:
        expected |= shifted(set.union(*(put(j,{ECHO}) for j in range(n))), 128-(104-s))
    assert z == expected
    return dict(stations=n, gap=s, delay=delay, probes=int(read), points=count,
                first=delay, last_arrival=delay+(n-1)*PERIOD if s else '',
                last_written=delay+(n-1)*PERIOD+18+s//2 if s else '',
                exit=end if s else '', steps=final, echoes=' '.join(str(v[0]) for v in hits if v))


def main():
    verify_cell()
    runs = []
    for n in (3,8,32,64):
        for s in (0,)+GAPS:
            for read in (False,True):
                runs.append(trial(n,s,read=read))
        print('verified',n,flush=True)
    save('runs',runs)
    delays = [trial(8,s,d) for s in GAPS for d in (4,28,128,1024)]
    save('delays',delays)
    print(len(runs),len(delays),sum(r['steps'] for r in runs+delays))


if __name__ == '__main__':
    main()
