"""One receiver, three inputs. Only the explicitly named interventions edit a running world."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'ninth'))
from relay import checked

A = {(0,-3),(1,-3),(0,0),(1,0)}
B = {(x+8,y+4) for x,y in A}
SIGNAL = {'0': {(31,29)}, '1': {(31,25)}, 'missing': set()}
SIGNAL['both'] = SIGNAL['0'] | SIGNAL['1']
P, Q, TURN, TEST = (-84,-92), (97,-96), (179,97), (-224,-224)
COMMON = A | B | {P,Q,TURN,TEST}
MEMORY = {'01': B, '10': A, '11': A|B}
PORTS = {(-43,-43): 'reflected', (40,40): 'straight'}
CUT = {'return': (35,-34), 'away': (48,-34)}


def cases():
    for name in ('0','1','missing'):
        z = COMMON | SIGNAL[name]
        yield name,'main',z,''
        yield name,'no_trigger',z-{P,Q},''
        yield name,'no_turn',z-{TURN},''
        yield name,'no_test',z-{TEST},''
        for bits in MEMORY:
            if bits != {'0':'01','1':'10','missing':'11'}[name]:
                yield name,'replace_'+bits,z,bits
    yield 'missing','no_P',COMMON-{P},''
    yield 'missing','no_Q',COMMON-{Q},''
    yield 'missing','shift_turn',COMMON-{TURN}|{(177,97)},''
    for branch in CUT:
        yield 'missing','cut_'+branch,COMMON,branch
    yield 'both','invalid',COMMON|SIGNAL['both'],''


def advance(z,t):
    u = checked(z,t)
    assert checked(u,t)==z and len(z)==len(u)
    return u


def trace(z,edit):
    path = [z]
    for t in range(264):
        z = advance(z,t)
        if t+1==64 and edit in MEMORY:
            assert local(z) in MEMORY.values()
            z = (z-local(z)) | MEMORY[edit]
        if t+1==144 and edit in CUT:
            assert CUT[edit] in z
            z = z-{CUT[edit]}
        path.append(z)
    return path


def local(z):
    return {(x,y) for x,y in z if max(abs(x),abs(y))<=12}


def flags(z):
    return next((k for k,v in MEMORY.items() if local(z)==v),'?')


def band(z):
    return {(x,y) for x,y in z if 16<=max(abs(x),abs(y))<=48}


def action(path):
    start = band(path[128])
    # At even t, an isolated even coordinate increases, an odd one decreases.
    velocities = {(x,y):(1-2*(x%2),1-2*(y%2)) for x,y in start}
    assert {(x+vx,y+vy) for (x,y),(vx,vy) in velocities.items()}<=path[129]
    if len(start)!=2:
        return 'none' if not start else 'incomplete'
    total = tuple(map(sum,zip(*velocities.values())))
    return {(-2,0):'west',(2,0):'east',(0,-2):'north',(0,2):'south'}.get(total,'other')


def points(z):
    return ' '.join(f'{x},{y}' for x,y in sorted(z))


def write(name,rows):
    with (HERE/(name+'.csv')).open('w',newline='') as f:
        w = csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def main():
    inputs,results,frames = [],[],[]
    paths = {}
    for name,variant,z,edit in cases():
        path = trace(z,edit)
        paths[name,variant] = path
        inputs.append(dict(signal=name,variant=variant,start=points(z),edit=edit))
        ports = [value for p,value in PORTS.items() if p in path[264]]
        assert len(ports)<=1
        results.append(dict(signal=name,variant=variant,n0=len(z),n264=len(path[264]),
                            t64=flags(path[64]),out128=points(band(path[128])),
                            action=action(path),t208=flags(path[208]),
                            test264=ports[0] if ports else 'none',t264=flags(path[264])))
        if variant=='main':
            for t in (0,56,64,92,94,96,97,100,128,129,137,138,144,177,178,208,264):
                frames.append(dict(signal=name,t=t,occupied=points(path[t])))
    # Expectations are checked after measurement and never passed to the rule.
    acts = {'01':'west','10':'east','11':'north'}
    for r in results:
        name,v = r['signal'],r['variant']
        path = paths[name,v]
        if v=='invalid':
            continue
        before = {'0':'01','1':'10','missing':'11'}[name]
        if v.startswith('replace_'):
            before = v[-2:]
        assert r['t64']==before==flags(path[128])
        if v=='no_trigger':
            assert r['action']=='none'
        elif v in ('no_P','no_Q'):
            assert r['action']=='incomplete'
        else:
            assert r['action']==acts[before]
        feedback = before=='11' and v in ('main','replace_11','cut_away','no_test')
        after = '01' if feedback else before
        assert r['t208']==r['t264']==after
        assert r['test264']==('none' if v=='no_test' else
                              'straight' if after=='01' else 'reflected')
        if v=='main':
            assert all(flags(path[t])==before for t in range(56,77,4))
            # Counterfactual with the action pair removed: exact full-plane difference.
            base = paths[name,'no_trigger']
            assert base[128]<=path[128] and path[128]-base[128]==band(path[128])
            assert all(paths[name,'no_test'][t]==path[t]-{(-224+t,-224+t)}
                       for t in range(209))
    miss = paths['missing','main']
    assert {(41,-40),(42,-40)}<=miss[137] & miss[138]
    assert all(p in miss[144] for p in CUT.values())
    # Mid-flight cuts are matched in time and point count.
    for branch,p in CUT.items():
        cut = paths['missing','cut_'+branch]
        assert cut[:144]==miss[:144] and cut[144]==miss[144]-{p}
    # Check the two incoming paths at the round 14 observation coordinates.
    # A simultaneous arrival in the local frame follows one or three NW steps.
    for i,(x,y) in enumerate(((1258,-1514),(1260,-1516))):
        d = 1+2*i
        assert SIGNAL[str(i)]=={(x-d-1226,y-d+1544)}
    assert len(results)==24
    write('cases',inputs)
    write('results',results)
    write('frames',frames)
    print(len(results),'cases checked at 264 steps each')


if __name__=='__main__':
    main()
