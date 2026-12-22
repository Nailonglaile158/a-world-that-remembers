"""H1 v1.0. Run from anywhere with Python 3.9+, standard library only."""
from pathlib import Path
from collections import Counter, defaultdict
import random
import csv
import sys

OUT = Path(__file__).resolve().parent
SEED = 20261222
DELAYS = (32, 48, 64)
A, B, PORT = (-14,-14), (-14,-12), (-10,-10)
GRID = [(x,y) for y in range(-4,4) for x in range(-4,4)]
READ = [(x,y) for y in range(6,11) for x in range(6,11)]
RULES = {'main': {1:8, 8:1, 2:4, 4:2, 9:6, 6:9},
         'no_swap': {1:8, 8:1, 2:4, 4:2}}
CELLS = [[(i%2, i//2) for i in range(4) if m & (1<<i)] for m in range(16)]

def wrap(n):
    return (n+128)%256-128

def update(state, phase, rule, reverse=False):
    # Positions relative to (128,128). Anchor -129 is equivalent to 127.
    p = phase ^ int(reverse)
    blocks = {}
    for x,y in state:
        i,j = (x-p)&1, (y-p)&1
        key = (wrap(x-i),wrap(y-j))
        blocks[key] = blocks.get(key,0) | (1 << (i+2*j))
    new = {(wrap(x+i),wrap(y+j)) for (x,y),m in blocks.items()
           for i,j in CELLS[rule.get(m,m)]}
    assert len(new)==len(state)
    return new, phase^1

def walk(state, rule, n, p=0):
    for _ in range(n):
        state,p = update(state,p,rule)
        yield state

def window(state, dx=0):
    return {(x,y) for x,y in state if -6+dx<=x<6+dx and -6<=y<6}

def probe(state, p, rule, port=PORT):
    reads = []
    for s in (state-{port}, state|{port}):
        bits = ''.join('1' if pt in z else '0'
                       for t,z in enumerate(walk(s,rule,20,p),1) if t>=16 for pt in READ)
        reads.append(bits)
    return reads

def measure(states, p, rule, port=PORT):
    a,b = states
    reads = probe(a,p,rule,port)+probe(b,p,rule,port)
    count = sum(sum(bit=='1' for bit in group)%2 for group in zip(*reads))
    return dict(diff=count, s=count/125, probe_port_A=int(port in a),
                probe_port_B=int(port in b), **dict(zip(('A0','A1','B0','B1'),reads)))

def histories(bg, rule, writes=(A,B), end=64):
    return zip(*(walk(bg|{q},rule,end) for q in writes))

def trial(bg, idx, label, rule, writes=(A,B)):
    for t,states in enumerate(histories(bg,rule,writes),1):
        if t not in DELAYS:
            continue
        for branch,pair in [('world',states),('window',tuple(map(window,states)))]:
            yield dict(rule=label,background_id=idx, delay=t,branch=branch,
                       **measure(pair,t%2,rule))

def checks():
    rng = random.Random(43)
    for name,rule in RULES.items():
        for p in (0,1):
            for m in range(16):
                corners = [(wrap(126+p+i),wrap(126+p+j)) for j in range(2) for i in range(2)]
                s = {pt for i,pt in enumerate(corners) if m>>i&1}
                z,q = update(s,p,rule)
                expected = set(s)
                if len(s)==1:
                    expected = {corners[3-corners.index(next(iter(s)))]}
                elif name=='main' and m in (6,9):
                    expected = set(corners)-s
                assert z==expected and q==1-p
                assert update(z,q,rule,True)==(s,p)
            s = {(rng.randrange(-128,128),rng.randrange(-128,128)) for _ in range(700)}
            z,q = s,p
            for _ in range(80):
                z,q = update(z,q,rule)
            for _ in range(80):
                z,q = update(z,q,rule,True)
            assert (z,q)==(s,p)
        assert list(walk({(0,0)},rule,2))==[{(1,1)},{(2,2)}]
        for x,y in (A,B):
            for t,z in enumerate(walk({(x,y)},rule,64),1):
                assert z=={(x+t,y+t)}
                if t in DELAYS:
                    assert not window(z)
        assert probe(set(),0,rule)==['0'*125, ''.join('1' if i%31==0 else '0' for i in range(125))]
    print("PASS blocks, phases, boundaries, 80-step reversal, free flight and probe")

def backgrounds(n):
    rng = random.Random(SEED)
    seen = set()
    while len(seen)<n:
        s = frozenset(rng.sample(GRID,16))
        if s not in seen:
            seen.add(s)
            yield len(seen),set(s)

def save(file, rows):
    with (OUT/file).open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def counts(rows):
    groups = defaultdict(dict)
    for row in rows:
        groups[row['rule'],row['background_id'],row['delay']][row['branch']]=int(row['diff']>0)
    summary = []
    for label in dict.fromkeys(r['rule'] for r in rows):
        hits = Counter()
        for t in DELAYS:
            c = Counter()
            for (k,i,d),pair in groups.items():
                if k==label and d==t:
                    key = str(pair['world'])+str(pair['window'])
                    c[key]+=1
                    if key=='11':
                        hits[i]+=1
            summary.append(dict(rule=label,delay=t,n=sum(c.values()),
                                **{'n'+k:c[k] for k in ('00','10','01','11')}))
            print(summary[-1])
        print('persistent', [i for i,k in hits.items() if k==3])
    return summary

def main():
    assert __debug__, "Run without -O"
    checks()
    print(sys.version)
    bgs = list(backgrounds(100))
    save('backgrounds.csv',[dict(background_id=i,bitmap=''.join(str(int(pt in bg)) for pt in GRID))
                            for i,bg in bgs])
    rows = []
    for label,rule in RULES.items():
        for i,bg in bgs:
            rows.extend(trial(bg,i,label,rule))
    for i,bg in bgs:
        rows.extend(trial(bg,i,'sham',RULES['main'],(A,A)))
    rows.extend(trial(set(),0,'empty',RULES['main']))
    assert all(r['diff']==0 for r in rows if r['rule'] in ('sham','empty'))
    save('readings.csv',rows)
    save('summary.csv',counts(rows))

if __name__=='__main__':
    main()
