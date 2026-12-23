"""Round 15. Integer rings, simultaneous edits on old slots. No external imports."""
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
from collections import defaultdict
from io import TextIOWrapper

ROOT = Path(__file__).resolve().parent
ALPHA = {'A':'01ab', 'C':'01RF'}
WINDOW = {'A':(128,64), 'C':(1024,512)}
RULE = {(2,0):[3], (2,1):[0,0,2], (3,0):[1,2], (3,1):[1,0,2]}


def locked():
    for manifest in ('design.sha256','spec.sha256'):
        for line in Path(manifest).read_text().splitlines():
            value, name = line.split()
            assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == value
    for name, value in json.loads(Path('protected-before.json').read_text()).items():
        assert hashlib.sha256((ROOT.parent.parent / name).read_bytes()).hexdigest() == value, name


def dump(name, data):
    Path(name+'.json').write_text(json.dumps(data, indent=2, sort_keys=True)+'\n')


def parse(line, w):
    return [ALPHA[line].index(c) for c in w]


def word(line, ring):
    return ''.join(ALPHA[line][x] for x in ring)


def mass(r):
    return len(r) + sum(x & 1 for x in r)


def canonical(line, w):
    return min(w[i:]+w[:i] for i in range(len(w))) if line=='A' else w


def polar(r):
    # Slot zero is always the marked right mover, never a second member.
    out, hits, i, marker = [], [], 0, 0
    while i < len(r):
        j = (i+1) % len(r)
        pair = (r[i],r[j])
        if pair in RULE:
            assert j != 0
            hits.append(word('A',pair))
            out.extend(RULE[pair])
            if i == 0:
                marker = len(out)-1
            i += 2
        else:
            out.append(r[i])
            i += 1
    assert len(out)-len(r)==hits.count('a1')+hits.count('b1')-hits.count('a0')
    return out[marker:]+out[:marker], '+'.join(hits) or 'idle'


def ants(r):
    n = len(r)
    f = r.index(3)
    def trail(i, direction):
        t = []
        for dist in (1,2,3):
            bit = r[(i-direction*dist) % n]
            if bit >= 2:
                break
            t.append(bit)
        return t
    tr, tf = trail(0,1), trail(f,-1)
    # Output fragments belong to old positions. Recut at the unique R.
    slots = [[v] for v in r]
    if f <= 2:
        def born(t):
            return [0, int(t in ([0,1,0],[1,0,1]))]
        slots[0] = born(tf)[::-1]+[3]
        slots[f] = [2]+born(tr)
        if f == 2:
            slots[1] = [1-r[1]]
        ev, delta = 'meet'+str(f-1), 4
    else:
        flags = []
        for src, dst, t in ((0,1,tr),(f,f-1,tf)):
            drop = r[dst]==1 and t[:2]==[0,0]
            slots[src] = [] if drop else [1-r[dst]]
            slots[dst] = [r[src]]
            flags.append(int(drop))
        ev, delta = 'walk'+''.join(map(str,flags)), -sum(flags)
    flat = [x for part in slots for x in part]
    i = flat.index(2)
    out = flat[i:]+flat[:i]
    assert len(out)-n == delta
    if f>2:
        assert out.index(3)==f-2
    return out, ev


def highway(r):
    if len(r)<10 or len(r)%2 or r[-1]!=3:
        return False
    m = len(r)//2
    for half in (r[1:m],r[-2:m-1:-1]):
        if half[:4]!=[0,1,0,1] or half[-4:]!=[0,1,0,1]:
            return False
        if any(x==y==z for x,y,z in zip(half,half[1:],half[2:])):
            return False
    return True


def dynamics(line, words, events, period):
    sizes = list(map(len,words))
    begin,width = WINDOW[line]
    goal, deadline = (8,64) if line=='A' else (16,256)
    complete = len(words)==begin+2*width+1 and sizes[-1]<128
    stats = []
    for a in (begin,begin+width):
        b = a+width
        window = sizes[a:b]
        jumps = [sizes[j+1]-sizes[j] for j in range(a,min(b,len(sizes)-1))]
        stats.append(dict(total=sum(window), band=sum(16<=n<=64 for n in window),
                          up=sum(x>0 for x in jumps), down=sum(x<0 for x in jumps)))
    tests = dict(complete=complete,growth=max(sizes[:deadline+1])>=goal,
                 long=period is None or period>16,
                 turnover=all(w['up']>0 and w['down']>0 for w in stats))
    if line=='A':
        tests['active']='idle' not in events and polar(parse('A',words[-1]))[1]!='idle'
    else:
        tests['band']=all(w['band']>=256 for w in stats)
        tests['drift']=complete and abs(stats[0]['total']-stats[1]['total'])<=2048
    return dict(windows=stats,tests=tests,passed=all(tests.values()))


class Archive:
    def __init__(self, stream):
        self.writer = csv.writer(stream,lineterminator='\n')
        self.writer.writerow(['path','offset','state','outgoing','highway'])
        self.info = {}

    def trace(self, path, line, initial, steps, kind):
        assert path not in self.info
        r = parse(line,initial)
        q,h = mass(r), sum(x>=2 for x in r)
        highway_at = limit = repeat = period = None
        seen, seq, actions = {}, [], []
        digest = hashlib.sha256()
        for t in range(steps+1):
            # The successor of the last index is 0: one flat cycle by construction.
            assert r and r[0]>=2 and all(0<=x<4 for x in r)
            if line=='A':
                assert sum(x>=2 for x in r)==h and mass(r)==q
            else:
                assert r[0]==2 and r.count(2)==r.count(3)==1
            state = word(line,r)
            seq.append(state)
            digest.update((state+'\n').encode('ascii'))
            key = canonical(line,state)
            if key in seen and repeat is None:
                repeat = [seen[key],t]
                period = t-seen[key]
            seen.setdefault(key,t)
            hit = line=='C' and highway(r)
            if hit and highway_at is None:
                highway_at = t
            if line=='C' and len(r)>=128:
                limit = t
            ev = ''
            if limit is None and t<steps:
                r,ev = polar(r) if line=='A' else ants(r)
                actions.append(ev)
            self.writer.writerow([path,t,state,ev,int(hit)])
            if limit is not None:
                break
        info = dict(kind=kind,line=line,end=t,peak=max(map(len,seq)),last=seq[-1],
                    repeat=repeat,period=period,highway=highway_at,limit=limit,
                    sha256=digest.hexdigest())
        if kind=='natural':
            info['dynamics']=dynamics(line,seq,actions,period)
        self.info[path]=info
        return seq,actions


def observe(line,w):
    r = parse(line,w)
    if line=='A':
        return str(r[0]&1)+str(r[1%len(r)]&1)
    return ''.join('1' if r[i]==1 else '0' for i in (1,-1))


def valid(seq,t):
    return seq[t] if t<len(seq) and len(seq[t])<128 else None


def read(archive,base,line,w):
    result = dict(state=w,N='',P0='',P1='',J='',noop0='',noop1='')
    if not w:
        return result
    for name,num in [('N',32),('P0',16),('P1',16)]:
        ring = parse(line,w)
        if name!='N':
            j = (-1 if name=='P0' else 1)%len(ring)
            if line=='A':
                switch = (ring[0]^ring[j])&1
                ring[0] ^= switch
                ring[j] ^= switch
            elif ring[j]<2:
                ring[j] ^= 1
            result['noop'+name[-1]] = int(word(line,ring)==w)
        frames,_ = archive.trace(base+'/'+name,line,word(line,ring),num-1,'read')
        if valid(frames,num-1):
            result[name]=''.join(observe(line,y) for y in frames)
    if result['P0'] and result['P1']:
        result['J']=result['P0']+result['P1']
    return result


def edit(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a):
        cur=[i+1]
        for j,y in enumerate(b):
            cur.append(min(cur[-1]+1,row[j+1]+1,row[j]+(x!=y)))
        row=cur
    return [row[-1],max(len(a),len(b)),len(b)-len(a)]


def damage(archive,path,line,nat,T):
    clean,acts = nat
    start=T-64
    w=valid(clean,start)
    k=2 if line=='A' else 4
    record=dict(target=False,deltaQ=None,edits=[],delete_diff=None,meet_diff=None)
    if w is None or len(w)<2*k or (line=='C' and w[k] in 'RF'):
        return record,None
    r = parse(line,w)
    r[k] ^= 1
    record['target']=True
    if line=='A':
        record['deltaQ']=mass(r)-mass(parse(line,w))
    hurt,events=archive.trace(path,line,word(line,r),64,'damage')
    for dt in (16,64):
        a,b=valid(clean,start+dt),valid(hurt,dt)
        record['edits'].append(edit(a,b) if a and b else None)
    if line=='C':
        for dt,(a,b) in enumerate(zip(acts[start:T],events),1):
            if record['meet_diff'] is None and a.startswith('meet')!=b.startswith('meet'):
                record['meet_diff']=dt
            if record['delete_diff'] is None and a.count('1')*(a[0]=='w')!=b.count('1')*(b[0]=='w'):
                record['delete_diff']=dt
    return record,valid(hurt,64)


def ham(a,b):
    return sum(x!=y for x,y in zip(a,b)) if a and b and len(a)==len(b) else None


def judge(line,pair):
    a,b=[x['clean'] for x in pair]
    full=bool(a['state'] and b['state'])
    states=full and canonical(line,a['state'])!=canonical(line,b['state'])
    probes=[item[p] for item in (a,b) for p in ('P0','P1')]
    xor=''.join(str(col.count('1')%2) for col in zip(*probes))
    flags=dict(marked=full and a['state']!=b['state'],distinct=states,
               N=bool(a['N'] and b['N'] and a['N']!=b['N']),
               J=bool(a['J'] and b['J'] and a['J']!=b['J']),interaction='1' in xor)
    fail=next((k for k,v in flags.items() if not v),None)
    for i,row in enumerate(pair):
        scores={}
        ok=len(row['edits'])==2 and all(e and 2*e[0]<=e[1] for e in row['edits'])
        for name in ('N','J'):
            ds=[ham(row['hurt'][name],pair[j]['clean'][name]) for j in (i,1-i)]
            scores[name]=ds
            if None in ds or ds[0]>=ds[1] or (line=='C' and ds[0]>16):
                ok=False
        row['scores']=scores
        row['pass_damage']=bool(ok)
    return dict(flags=flags,first_failure=fail,xor=xor,read_ok=fail is None,
                damage_ok=all(x['pass_damage'] for x in pair))


def papers(log,inputs,cases):
    tracks={}
    for case in cases:
        for key in (case['seed'],case['alt']):
            if key:
                tracks[key]=log.trace(key,'C',inputs[key],int(case['t']),'check')
    seq=tracks['K9'][0]
    assert seq[:9]=='R1111F R11F00 RF00 R000000F R0000F11 R00F1111 RF111111 R0011111100F R01111110F11'.split()
    assert seq[13]=='R000011110000F'
    assert seq[20]==seq[29]=='R0000111111110000F' and seq[20] not in seq[21:29]
    g,ev=tracks['K10']
    for i in range(31):
        assert g[i*i+4*i]=='R'+'01'*(2+i)+'10'*(2+i)+'F'
    assert set(ev)<={'walk00','meet0'} and log.info['K10']['highway']==0
    assert log.info['K10']['limit']==1020 and list(map(len,g[-2:]))==[126,130]
    rows=[tracks['K98'+str(i)] for i in (0,1)]
    assert [i for i,(a,b) in enumerate(zip(*(x[0][0] for x in rows))) if a!=b]==[59]
    strings=[]
    for b,(ss,es) in enumerate(rows):
        assert [i+1 for i,e in enumerate(es[:48]) if e!='walk00']==([38] if b else [])
        if b:
            assert es[37]=='walk01'
        assert len(ss[48])==98-b and [i+1 for i,e in enumerate(es) if e.startswith('meet')]==[49,100-b]
        strings.append(''.join(observe('C',w) for w in ss[64:96]))
    assert ham(*strings)==64
    return {'K9':{'frames':[20,29],'period':9},'K10':{'limit':1020,'lengths':[126,130]},
            'K98':{'N':strings,'hamming':ham(*strings)}}


def summarize(log,groups):
    result={}
    for line in 'AC':
        summaries=[x for x in log.info.values() if x['line']==line and x['kind']=='natural']
        active=sorted(g for g in groups if g[0]==line)
        names=('dynamics','reading','damage')
        solo,cumulative={},{}
        prior=active
        for name in names:
            solo[name]=[g for g in active if groups[g]['passes'][name]]
            prior=[g for g in prior if g in solo[name]]
            cumulative[name]=prior
        verdict=dict(natural=len(summaries),single=solo,cumulative=cumulative,
                     dynamics_individual=sum(x['dynamics']['passed'] for x in summaries))
        veto=False
        if line=='C':
            for kind in ('natural','derived'):
                sub={k:x for k,x in log.info.items() if x['line']==line and
                     (x['kind'] in ('read','damage') if kind=='derived' else x['kind']==kind)}
                hits={k:sorted(b for b,x in sub.items() if x[k] is not None) for k in ('highway','limit')}
                hits['either']=sorted(set(hits['highway']+hits['limit']))
                veto |= bool(hits['either'])
                verdict[kind+'_safety']=dict(paths=len(sub),**hits)
            verdict['gate1']=not veto
        verdict['decision']='PASS' if not veto and len(prior)>=2 else 'FAIL'
        result[line]=verdict
    return result


def execute(log):
    inputs=json.loads(Path('inputs.json').read_text())
    with open('cases.csv',newline='') as f:
        cases=list(csv.DictReader(f))
    assert len(cases)==196
    tests=papers(log,inputs['checks'],[c for c in cases if c['task']=='check'])
    naturals={}
    for c in cases:
        if c['task']=='natural':
            key=c['seed']
            naturals[key]=log.trace(key,c['line'],inputs['natural'][key],int(c['t']),'natural')
    assert len(naturals)==145
    pairs=defaultdict(dict)
    readings=[]
    for c in cases:
        if c['task']!='read':
            continue
        line,seed,g,T,h=c['line'],c['seed'],c['group'],int(c['t']),int(c['history'])
        base=f'{seed}@{T}'
        nat=naturals[seed]
        row,injured=damage(log,base+'/injury',line,nat,T)
        row['seed']=seed
        for arm,w in [('clean',valid(nat[0],T)),('hurt',injured)]:
            data=read(log,base+'/'+arm,line,w)
            row[arm]=data
            readings.append(dict(group=g,history=h,seed=seed,T=T,arm=arm,**data))
        pairs[g,T][h]=row
    assert len(readings)==96
    groups={}
    for (g,T),both in pairs.items():
        rows=[both[0],both[1]]
        gr=groups.setdefault(g,dict(times={},seeds=[x['seed'] for x in rows]))
        assert gr['seeds']==[x['seed'] for x in rows]
        gr['times'][T]=dict(histories=rows,**judge(g[0],rows))
    for gr in groups.values():
        gr['passes']=dict(dynamics=all(log.info[x]['dynamics']['passed'] for x in gr['seeds']),
                          reading=all(t['read_ok'] for t in gr['times'].values()),
                          damage=all(t['damage_ok'] for t in gr['times'].values()))
    assert len(groups)==16
    with open('readings.csv','w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(readings[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(readings)
    dump('trajectories_summary',log.info)
    dump('diagnostics',dict(groups=groups,papers=tests))
    summary=summarize(log,groups)
    dump('summary',summary)
    lines=['Round 15 | design '+Path('design.sha256').read_text().split()[0],
           'locked specifications and protected files checked',
           'K9 K10 K98: all mathematical checks passed',
           f'paths={len(log.info)} frames={sum(x["end"]+1 for x in log.info.values())} readings={len(readings)}']
    for line,v in summary.items():
        lines.append(f'{line}: {v["natural"]} natural | {v["decision"]}')
        if line=='C':
            for key in ['natural_safety','derived_safety']:
                section=v[key]
                lines.append(f'{key} {section["paths"]} paths: '+', '.join(f'{name}={len(section[name])}' for name in ('limit','highway','either')))
        for k in v['single']:
            lines.append(f'{k} single={len(v["single"][k])}/8 cumulative={len(v["cumulative"][k])}/8')
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    os.chdir(ROOT)
    if not __debug__:
        raise RuntimeError('Assertions required')
    locked()
    with gzip.GzipFile('frames.csv.gz','wb',mtime=0) as out:
        with TextIOWrapper(out,encoding='ascii',newline='') as stream:
            report=execute(Archive(stream))
    Path('run.log').write_text(report)
    print(report,end='')
