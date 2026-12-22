"""Second implementation: edge substitutions and binary prefix expressions."""
import csv
import hashlib
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

P = Path(__file__).resolve().parent
V = ('main','freeze_inner','flatten')
TIMES = (32,128,256)


def pair(a,b):
    return (a,b) if a<b else (b,a)


def endpoints(edges):
    return {a:b for i,j in edges for a,b in ((i,j),(j,i))}


def select(edges,r):
    return frozenset((a,b) for a,b in edges if r in (a//3,b//3))


@lru_cache(maxsize=4096)
def net(n,e,v,r):
    ends = endpoints(e)
    rename = {}
    deep = inner = outer = 0
    if v!='freeze_inner':
        for i,j in e:
            if i%3 or j%3 or i+1 not in ends or j+1 not in ends:
                continue
            x,y = ends[i+1],ends[j+1]
            points = {p//3 for p in (x,y,i,j)}
            if 1 not in (x%3,y%3) and len(points)==4:
                rename[i+1] = j+1
                rename[j+1] = i+1
                inner += 1
                deep += r not in points
    moves = {}
    for u in ([r] if v=='freeze_inner' else range(n)):
        a = u*3
        if a not in ends:
            continue
        neighbor,d = divmod(ends[a],3)
        q = ends.get(neighbor*3+(1,2,0)[d],d)%3
        if q!=2:
            for k,target in enumerate(((2,0,1),(1,0,2))[q]):
                moves[a+k] = a+target
            inner += u!=r
            outer += u==r
    def image(p):
        q = rename.get(p,p)
        return moves.get(q,q)
    fresh = frozenset(pair(image(i),image(j)) for i,j in e)
    assert len(fresh)==len(e)
    return (select(fresh,r) if v=='flatten' else fresh),inner,outer,deep


def parts(code):
    # Exclusive end of each subtree of a prefix expression.
    end = [0]*len(code)
    for i in reversed(range(len(code))):
        end[i] = i+1 if code[i]=='0' else end[end[i+1]]
    assert end[0]==len(code)
    return end


@lru_cache(maxsize=16384)
def tree(code,v):
    end = parts(code)
    skip = set()
    rotations = {}
    for i,ch in enumerate(code):
        if ch=='0' or (v=='freeze_inner' and i):
            continue
        l,h = i+1,end[i+1]
        target = h if code[h]=='1' else l
        if code[target]=='1':
            skip.add(target)
            if i not in skip:
                rotations[i] = target
    built = {}
    for i in reversed(range(len(code))):
        if code[i]=='0':
            built[i]='0'
            continue
        l,h = i+1,end[i+1]
        if i not in rotations:
            built[i]='1'+built[l]+built[h]
        elif rotations[i]==h:
            built[i]='11'+built[l]+built[end[h+1]]+built[h+1]
        else:
            built[i]='1'+built[end[l+1]]+'1'+built[l+1]+'0'
    top = int(0 in rotations)
    return ('100' if v=='flatten' else built[0]),len(rotations)-top,top,0


def evolve(n,x,v,r=0):
    return net(n,x,v,r) if n else tree(x,v)


def load(row,branch,v):
    a = row[branch]
    if 'n' in row:
        edges = frozenset((i,j) for i,j in enumerate(a) if i<j)
        assert len(a)==3*row['n'] and len(edges)*2==len(a)
        assert all(a[j]==i and i//3!=j//3 for i,j in enumerate(a))
        return select(edges,0) if v=='flatten' else edges
    code = a.replace('(','1').replace(')','').replace('.','0')
    assert code.count('1')==row['m'] and render(code)[0]==a
    return '100' if v=='flatten' else code


def validate(row):
    a,b = (load(row,q,'main') for q in 'ab')
    if 'n' in row:
        u = 3*row['edit']
        subst = {u:u+1,u+1:u}
        assert {pair(subst.get(i,i),subst.get(j,j)) for i,j in a}==b
    else:
        path,d = row['edit']
        end = parts(a)
        i = 0
        for c in path:
            i = i+1 if c=='0' else end[i+1]
        left,right = i+1,end[i+1]
        if d==0:
            x = end[left+1]
            replacement = '1'+a[left+1:x]+'1'+a[x:end[i]]
        else:
            x = end[right+1]
            replacement = '11'+a[left:right]+a[right+1:x]+a[x:end[i]]
        assert a[:i]+replacement+a[end[i]:]==b


@lru_cache(maxsize=8192)
def render(code):
    if code=='0':
        return '.',0
    cut = parts(code)[1]
    a,h = render(code[1:cut])
    b,k = render(code[cut:])
    return '('+a+b+')',1+max(h,k)


def readout(n,x,r=0):
    if n:
        digits = ['00']*3
        for i,j in x:
            if i//3==r:
                digits[i%3] = format(1+j%3,'02b')
            if j//3==r:
                digits[j%3] = format(1+i%3,'02b')
        return ''.join(digits)
    return x[1]+x[parts(x)[1]]


def probe(n,x,v,on):
    if n:
        base = 3*n
        old = {(a,b) for a,b in x if a!=0}
        old.update([(0,base),(base+1,base+(5 if on else 4)),(base+2,base+(7 if on else 8))])
        z = frozenset(old)
        root,size = n,n+3
    else:
        z = ('1010'+x) if on else ('110'+x+'0')
        root = size = 0
    sig = readout(size,z,root)
    trace = ''
    for _ in range(16):
        if v=='flat_block':
            z = select(evolve(size,z,'freeze_inner',root)[0],root)
        else:
            z = evolve(size,z,v,root)[0]
        trace += readout(size,z,root)
    return sig,trace


def compare(n,a,b,v):
    raw = [probe(n,x,v,p) for x in (a,b) for p in (0,1)]
    assert raw[0][0]==raw[2][0] and raw[1][0]==raw[3][0]
    traces = [z[1] for z in raw]
    w,x,y,z = traces
    scores = [sum(i!=j for i,j in zip(w,y)),sum(i!=j for i,j in zip(x,z)),
              sum((i!=j)!=(k!=l) for i,j,k,l in zip(w,x,y,z))]
    return traces,scores


def check_path(row,branch,v,reader):
    n = row.get('n',0)
    x = load(row,branch,v)
    full = load(row,branch,'main')
    diff = len(full)-len(x)
    nodes = n or len(x)
    history,signatures,events = [],[],[]
    seen,repeat = {},None
    inner = outer = deep = 0
    for t in range(513):
        if x in seen and repeat is None:
            repeat = [seen[x],t,t-seen[x]]
        seen.setdefault(x,t)
        signatures.append(readout(n,x))
        events.append((inner,outer,deep))
        snap = t in (0,16,32,64,128,256,384,400,448,512)
        text = ''
        if n:
            m = endpoints(x)
            assert len(m)==2*len(x) and all(i//3!=j//3 and 0<=i<j<3*n for i,j in x)
            stats = [n,len(x),max(Counter(i//3 for i in m).values(),default=0),'',3*n*(3*n).bit_length()]
            if snap:
                text = ' '.join(str(m.get(i,-1)) for i in range(3*n))
        else:
            assert len(x)==nodes
            word,h = render(x)
            stats = [nodes,nodes-1,3 if nodes>3 else 2,h,nodes]
            text = word if snap else ''
        line = [row['id'],row['rule'],v,branch,t,*stats,inner,outer,deep if n else '',
                int(t>0 and x!=history[-1]),signatures[-1],text]
        actual = next(reader)
        assert actual==list(map(str,line)),(actual,line)
        history.append(x)
        if t<512:
            x,inner,outer,deep = evolve(n,x,v)
    late = sum(history[i]!=history[i-1] for i in range(385,513))
    halves = []
    for t in (385,449):
        window = range(t,t+64)
        halves.append([sum(events[i][0]!=0 for i in window),
                       sum(signatures[i]!=signatures[i-1] for i in window),
                       sum(events[i][2] for i in window)])
    wits = [None,None]
    if not late or (repeat and repeat[2]==1):
        label = 'frozen'
    elif repeat and repeat[2]<=16:
        label = 'short_cycle'
    else:
        if v=='main':
            for k,base in enumerate((384,448)):
                for t in range(base,base+61):
                    z = history[t]
                    for dt in range(1,5):
                        z = evolve(n,z,'freeze_inner' if dt==1 else 'main')[0]
                        if readout(n,z)!=signatures[t+dt]:
                            wits[k] = [t,t+dt]
                            break
                    if wits[k]:
                        break
        ok = all(wits) and all(i>=8 and j>0 and (not n or k>0) for i,j,k in halves)
        label = 'living_folded' if ok else 'unresolved'
    result = dict(input_id=row['id'],rule=row['rule'],variant=v,branch=branch,
                  lost_nodes=0 if n else diff,lost_edges=diff,nodes=nodes,growth=0,
                  classification=label,repeat=repeat,late_changes=late,halves=halves,
                  witness=wits,totals=list(map(sum,zip(*events))))
    return history,result


def cut(n,x):
    if n:
        dist = {0:0}
        while True:
            new = {}
            for a,b in x:
                i,j = a//3,b//3
                if i in dist and j not in dist:
                    new[j]=dist[i]+1
                if j in dist and i not in dist:
                    new[i]=dist[j]+1
            if not new:
                break
            dist.update(new)
        best = 2
        selected = None
        for i,j in sorted(x):
            depth = min(dist.get(i//3,0),dist.get(j//3,0))
            if depth>best:
                best = depth
                selected = (i,j)
        if selected is None:
            return None,None
        return x-{selected},[*selected,best]
    end = parts(x)
    paths = {0:''}
    chosen = ''
    for i,c in enumerate(x):
        if c=='0':
            continue
        l,r = i+1,end[i+1]
        paths[l],paths[r] = paths[i]+'0',paths[i]+'1'
        if len(paths[i])>=3 and len(paths[i])>len(chosen):
            if x[l]=='1':
                chosen,side = paths[i],0
                z = x[:i]+'1'+x[l+1:end[l+1]]+'1'+x[end[l+1]:]
            elif x[r]=='1':
                chosen,side = paths[i],1
                z = x[:i]+'11'+x[l:r]+x[r+1:]
    return (z,[chosen,side,len(chosen)]) if chosen else (None,None)


def spans(code):
    # A prefix subtree with l leaves covers [offset, offset+l-1].
    end = parts(code)
    intervals = {}
    for i,c in enumerate(code):
        if c=='1':
            start = code.count('0',0,i)
            mid = code.count('0',0,end[i+1])-1
            finish = code.count('0',0,end[i])-1
            intervals[mid]=(start,finish)
    return intervals


def check_damage(n,history,r):
    x,target = cut(n,history[384])
    assert r['target']==target
    if target is None:
        assert r['category']=='no_target'
        return
    den = n or x.count('1')
    seen = {}
    period = None
    diffs = []
    for dt in range(129):
        if period is None and x in seen:
            period = dt-seen[x]
        seen.setdefault(x,dt)
        y = history[384+dt]
        if n:
            touched = {u//3 for e in (x^y) for u in e}
            assert r['post_hoc']['outside_endpoints'][dt]==len(touched-{target[0]//3,target[1]//3})
            def adj(graph):
                bags = [Counter() for _ in range(n)]
                for i,j in graph:
                    bags[i//3][j//3]+=1
                    bags[j//3][i//3]+=1
                return bags
            assert r['peer_changes'][dt]==sum(a!=b for a,b in zip(adj(x),adj(y)))
            k = len(touched)
        else:
            a,b = spans(x),spans(y)
            k = len(set(a.items())-set(b.items()))
        diffs.append(k)
        assert r['spread'][dt]==k/den
        if dt<128:
            x = evolve(n,x,'main')[0]
    assert diffs==r['changed'] and den==r['denominator'] and period==r['period']
    p = diffs[16]/den
    assert p==r['spread_16'] and diffs[64]/den==r['spread_64'] and max(diffs[:17])/den==r['peak_16']
    collapse = 'frozen' if period==1 else ('short_cycle' if period and period<=16 else None)
    label = ('chaotic_blender' if p>0.5 else 'zero_spread' if p==0 else 'collapsed' if collapse
             else 'localized_living_folded' if p<=0.35 else 'intermediate')
    assert r['category']==label and r['collapse']==collapse


def run():
    if not __debug__:
        raise RuntimeError('Run with assertions')
    data = json.loads((P/'inputs.json').read_text())
    summary = json.loads((P/'summary.json').read_text())
    diag = json.loads((P/'diagnostics.json').read_text())
    sha = hashlib.sha256((P/'DESIGN.md').read_bytes()).hexdigest()
    assert sha==summary['design_sha256']==(P/'design.sha256').read_text().split()[0]
    lesions = {(x['input_id'],x['branch']):x for x in diag['registered_damage']}
    blocks = {x['case_id']:x for x in diag['post_hoc_blocks']}
    flat = {x['case_id']:x for x in diag['supplemental_flat_port_blocks']}
    assert len(data)==len({r['id'] for r in data})==66
    for rule,sizes in [('L1',[32,48]),('L2',[16,24])]:
        assert [(r.get('n',r.get('m')),r['seed']) for r in data if r['rule']==rule]==(
            [(2,-1)]+[(s,k) for s in sizes for k in range(16)])
    summaries = iter(summary['runs'])
    idx = bits = 0
    scores = {}
    with (P/'trajectory.csv').open() as f, (P/'cases.csv').open() as g, (P/'readings.csv').open() as h:
        tr,ca,re = csv.reader(f),csv.reader(g),csv.reader(h)
        next(tr)
        assert next(ca)==next(re)[:6]
        for row in data:
            validate(row)
            n = row.get('n',0)
            for v in V:
                histories = []
                for branch in 'ab':
                    path,info = check_path(row,branch,v,tr)
                    actual = next(summaries)
                    assert info==actual,(info,actual)
                    if info['classification']=='living_folded':
                        check_damage(n,path,lesions.pop((row['id'],branch)))
                    histories.append(path)
                sham = load(row,'a',v)
                for t in range(1,257):
                    sham = evolve(n,sham,v)[0]
                    if t not in TIMES:
                        continue
                    a,b = (z[t] for z in histories)
                    case = ['c%04d'%idx,row['id'],row['rule'],v,str(t),'16']
                    assert next(ca)==case
                    traces,dist = compare(n,a,b,v)
                    assert sham==a and [probe(n,sham,v,j)[1] for j in (0,1)]==traces[:2]
                    cost = [int(0 in endpoints(a)),int(0 in endpoints(b)),3,3] if n else [0,0,4,4]
                    assert next(re)==case+traces+list(map(str,dist+[0,0,0]+cost)),case
                    scores[row['id'],v,t]=dist
                    if dist[2]:
                        alt,d = compare(n,a,b,'freeze_inner' if v=='main' else v)
                        check = blocks.pop(case[0])
                        assert d==[check['blocked_D0'],check['blocked_D1'],check['blocked_C']]
                        assert check['block_chg_C']==(dist[2]!=d[2]) and check['block_kill_C']==(d[2]==0)
                        assert check['changed_mask_bits']==sum(col.count('1')%2 for col in zip(*traces,*alt))
                        if n and v=='flatten':
                            extra = flat.pop(case[0])
                            z = compare(n,a,b,'flat_block')[1][2]
                            assert extra['blocked_C']==z and extra['block_kill_C']==(z==0)
                            assert extra['block_chg_C']==(z!=dist[2])
                    bits += sum(map(len,traces))
                    idx+=1
        assert idx==594 and all(next(it,None) is None for it in (tr,ca,re,summaries))
    assert not lesions and not blocks and not flat
    for x in diag['paired']:
        for v in V:
            assert x[v]==scores[x['input_id'],v,x['delay']][2]
        assert x['vs_freeze']==int(x['main']>0)-int(x['freeze_inner']>0)
        assert x['vs_flat']==int(x['main']>0)-int(x['flatten']>0)
    for g in summary['groups']:
        r,v = g['rule'],g['variant']
        group = [x for x in summary['runs'] if (x['rule'],x['variant'],x['branch'])==(r,v,'a')]
        assert len(group)==sum(g['classes'].values())==33
        assert Counter(x['classification'] for x in group)==g['classes']
        assert Counter(str(x['repeat'][2]) if x['repeat'] else 'unseen' for x in group)==g['periods']
        for t in TIMES:
            rows = [scores[x['input_id'],v,t] for x in group]
            assert g['delays'][str(t)]['hits']==[sum(k>0 for k in col) for col in zip(*rows)]
            assert g['delays'][str(t)]['C_sum']==sum(d[2] for d in rows)
    old,digest = protect()
    result = dict(status='passed',independent_reviewer=False,design_sha256=sha,inputs=len(data),
                  runs=len(summary['runs']),frames=513*len(summary['runs']),cases=idx,
                  readout_bits=bits,shams=idx,damage_runs=len(diag['registered_damage']),
                  block_cases=len(diag['post_hoc_blocks']),protected_files=old,
                  protected_unchanged=True,protected_sha256=digest)
    (P/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


def protect():
    root = P.parents[1]
    paths = [root/'PAPER.md',root/'PAPER-v0.2-draft.md']
    for name in ('h1','atom/round1','atom/round1_agy_blind','atom/round2',
                 'atom/round2_agy_blind','atom/round3','atom/round3_agy_blind'):
        for file in (root/name).rglob('*'):
            assert not file.is_symlink()
            if file.is_file():
                paths.append(file)
    after = {str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    assert after==json.loads((P/'protected-before.json').read_text())
    return len(after),hashlib.sha256(json.dumps(after,sort_keys=True).encode()).hexdigest()


if __name__=='__main__':
    run()
