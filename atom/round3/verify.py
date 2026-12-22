"""Independent local replay with edge sets and prefix codes."""
import csv
import hashlib
import json
import math
from collections import Counter
from functools import lru_cache
from pathlib import Path

P = Path(__file__).resolve().parent
WAYS = ('main','freeze_inner','flatten')


def protect():
    root = P.parents[1]
    paths = [root/'PAPER.md',root/'PAPER-v0.2-draft.md']
    for name in ('h1','atom/round1','atom/round1_agy_blind','atom/round2'):
        for file in (root/name).rglob('*'):
            assert not file.is_symlink()
            if file.is_file():
                paths.append(file)
    after = {str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    assert after == json.loads((P/'protected-before.json').read_text())
    return len(after),hashlib.sha256(json.dumps(after,sort_keys=True).encode()).hexdigest()


def split(t):
    slots = 1
    for i in range(1,len(t)):
        slots += 1 if t[i]=='1' else -1
        if slots==0:
            return t[1:i+1],t[i+1:]
    raise ValueError(t)


@lru_cache(None)
def parens(t):
    if t=='0':
        return '.',0
    l,r = split(t)
    a,h = parens(l)
    b,k = parens(r)
    return '('+a+b+')',1+max(h,k)


def raw(row,branch,mode):
    if row['rule']=='M1':
        return frozenset((i,j) for i,j in row[branch] if mode!='flatten' or 0 in (i,j))
    if mode=='flatten':
        return '100'
    code = row[branch].replace('(','1').replace(')','').replace('.','0')
    assert parens(code)[0]==row[branch]
    return code


def validate(row):
    a,b = (raw(row,q,'main') for q in 'ab')
    if row['rule']=='M1':
        i,j,k = row['edit']
        assert a-b=={(i,j)} and b-a=={(i,k)}
        assert all(0<=x<row['n'] and 0<=y<row['n'] and x!=y for x,y in a|b)
    else:
        path,side = row['edit']
        pre = ''
        post = ''
        node = a
        for c in path:
            x,y = split(node)
            pre += '1'
            if c=='1':
                pre += x
                node = y
            else:
                post = y+post
                node = x
        x,y = split(node)
        if side==0:
            u,v = split(x)
            altered = '1'+u+'1'+v+y
        else:
            u,v = split(y)
            altered = '11'+x+u+v
        assert pre+altered+post == b and a.count('1')==row['m']


@lru_cache(maxsize=8192)
def tree_step(code,mode):
    # Explicit old prefix positions. A rotation changes the position of one
    # internal symbol while preserving the order of all descendant leaves.
    if mode=='flatten':
        return '100',0,0
    end = {}
    for i in reversed(range(len(code))):
        end[i] = i+1 if code[i]=='0' else end[end[i+1]]
    blocked = set()
    lifts = {}
    for i,s in enumerate(code):
        if s=='0' or (mode=='freeze_inner' and i!=0):
            continue
        l,r = i+1,end[i+1]
        if code[l]==code[r]=='0':
            continue
        left = code[r]=='0' or (code[l]=='1' and code[end[l+1]]=='1' and code[r+1]=='1')
        blocked.add(l if left else r)
        if i not in blocked:
            lifts[i] = left
    # Bottom-up prefix substitution at the recorded positions.
    pieces = {}
    for i in reversed(range(len(code))):
        if code[i]=='0':
            pieces[i]='0'
            continue
        l,r = i+1,end[i+1]
        if i not in lifts:
            pieces[i]='1'+pieces[l]+pieces[r]
        elif lifts[i]:
            pieces[i]='1'+pieces[l+1]+'1'+pieces[end[l+1]]+pieces[r]
        else:
            pieces[i]='11'+pieces[l]+pieces[r+1]+pieces[end[r+1]]
    outer = int(0 in lifts)
    return pieces[0],len(lifts)-outer,outer


@lru_cache(maxsize=8192)
def step(n,x,mode):
    if not n:
        return tree_step(x,mode)
    # Direct enumeration of paths, without matrix bit masks.
    y = {(b,a) for a,b in x}
    outgoing = [[] for _ in range(n)]
    for i,j in x:
        outgoing[i].append(j)
    for i,k in x:
        for j in outgoing[k]:
            if i!=j:
                y.symmetric_difference_update(((i,j),))
    if mode!='main':
        y = {edge for edge in y if 0 in edge}
        if mode=='freeze_inner':
            y.update(edge for edge in x if 0 not in edge)
    diff = x ^ y
    outer = sum(0 in edge for edge in diff)
    return frozenset(y),len(diff)-outer,outer


def signature(n,x):
    if not n:
        l,r = split(x)
        return l[0]+r[0]
    return str(sum(i==0 for i,j in x)%2)+str(sum(j==0 for i,j in x)%2)


def probes(n,x,mode):
    if n:
        z = frozenset(edge for edge in x if 0 not in edge)
        pair = (z|{(0,1)},z|{(1,0)})
    else:
        pair = ('110'+x+'0','1010'+x)
    for q in pair:
        result = ''
        for _ in range(16):
            q = step(n,q,mode)[0]
            result += signature(n,q)
        yield result


def natural(row,branch,v,reader):
    n = row.get('n',0)
    x = raw(row,branch,v)
    initial = raw(row,branch,'main')
    loss = len(initial)-len(x)
    count = n or len(x)
    path,sigs,steps,seen = [],[],[],{}
    repeat = None
    inner = outer = total_i = total_o = 0
    for t in range(513):
        if x in seen and repeat is None:
            repeat = [seen[x],t,t-seen[x]]
        seen.setdefault(x,t)
        sigs.append(signature(n,x))
        steps.append(inner)
        total_i += inner
        total_o += outer
        snap = t in (0,16,32,64,128,256,384,512)
        image = ''
        if n:
            if snap:
                image = '/'.join(''.join(str(int((i,j) in x)) for j in range(n)) for i in range(n))
            stats = [n,len(x),'',n*n-n,'']
        else:
            assert len(x)==count
            m = x.count('1')
            text,h = parens(x)
            ways = math.factorial(2*m)//(math.factorial(m)*math.factorial(m+1))
            stats = [len(x),len(x)-1,h,len(x),'%.6f'%math.log2(ways)]
            if snap:
                image = text
        line = [row['id'],row['rule'],v,branch,t,*stats,inner,outer,
                int(t>0 and x!=path[-1]),sigs[-1],image]
        actual = next(reader)
        assert actual==list(map(str,line)), (line,actual)
        path.append(x)
        if t<512:
            x,inner,outer = step(n,x,v)
    changes = sum(path[i]!=path[i-1] for i in range(385,513))
    counts = [sum(k!=0 for k in steps[t+1:t+65]) for t in (384,448)]
    sigchange = [sum(sigs[i]!=sigs[i-1] for i in range(t+1,t+65)) for t in (384,448)]
    witnesses = [None,None]
    if not changes:
        kind = 'frozen'
    elif repeat and repeat[2]<=16:
        kind = 'short_cycle'
    else:
        if v=='main':
            for j,base in enumerate((384,448)):
                for t in range(base,base+61):
                    q = path[t]
                    for d in range(1,5):
                        q = step(n,q,'main' if d>1 else 'freeze_inner')[0]
                        if signature(n,q)!=sigs[t+d]:
                            witnesses[j] = [t,t+d]
                            break
                    if witnesses[j]:
                        break
        kind = 'living_folded' if all(witnesses) and min(counts)>=8 and all(sigchange) else 'unresolved'
    checked = dict(input_id=row['id'],rule=row['rule'],variant=v,branch=branch,
                   projected_edges_removed=loss,nodes=count,growth=0,repeat=repeat,
                   classification=kind,late_changes=changes,inner_steps=counts,signature_steps=sigchange,
                   witness=witnesses,inner_total=total_i,outer_total=total_o)
    return path,checked


def run():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    data = json.loads((P/'inputs.json').read_text())
    summary = json.loads((P/'summary.json').read_text())
    sha = hashlib.sha256((P/'DESIGN.md').read_bytes()).hexdigest()
    assert sha == summary['design_sha256'] == (P/'design.sha256').read_text().split()[0]
    assert len(data)==len({r['id'] for r in data})==66
    for rule,small,sizes in [('M1',3,[8,12]),('M2',2,[8,16])]:
        assert [(r.get('n',r.get('m')),r['seed']) for r in data if r['rule']==rule]==(
            [(small,-1)]+[(s,k) for s in sizes for k in range(16)])
    records = iter(summary['runs'])
    idx = 0
    distances = {}
    with (P/'trajectory.csv').open() as f, (P/'cases.csv').open() as g, (P/'readings.csv').open() as h:
        tr,ca,re = csv.reader(f),csv.reader(g),csv.reader(h)
        next(tr)
        assert next(ca)==next(re)[:6]
        for row in data:
            validate(row)
            n = row.get('n',0)
            for v in WAYS:
                paths = []
                for branch in 'ab':
                    path,info = natural(row,branch,v,tr)
                    actual = next(records)
                    assert actual==info, (actual,info)
                    paths.append(path)
                sham = raw(row,'a',v)
                for t in range(1,257):
                    sham = step(n,sham,v)[0]
                    if t not in (32,128,256):
                        continue
                    case = ['c%04d'%idx,row['id'],row['rule'],v,str(t),'16']
                    assert next(ca)==case
                    a,b = (path[t] for path in paths)
                    A,B = probes(n,a,v)
                    C,D = probes(n,b,v)
                    assert (A,B)==tuple(probes(n,sham,v))
                    nums = [sum(x!=z for x,z in zip(A,C)),sum(y!=w for y,w in zip(B,D)),
                            sum((x!=y)!=(z!=w) for x,y,z,w in zip(A,B,C,D))]
                    cost = ([sum(0 in e for e in x) for x in (a,b)]+[1,0] if n else [0,0,4,4])
                    actual = next(re)
                    assert actual==case+[A,B,C,D]+list(map(str,nums+[0,0,0]+cost)),case
                    distances[row['id'],v,t] = nums
                    idx += 1
        assert idx==594 and all(next(it,None) is None for it in (tr,ca,re,records))
    for g in summary['groups']:
        r,v = g['rule'],g['variant']
        group = [x for x in summary['runs'] if (x['rule'],x['variant'],x['branch'])==(r,v,'a')]
        assert len(group)==33
        assert Counter(x['classification'] for x in group)==g['classes']
        assert Counter(str(x['repeat'][2]) if x['repeat'] else 'unseen' for x in group)==g['periods']
        for t in (32,128,256):
            nums = [distances[x['input_id'],v,t] for x in group]
            registered = g['delays'][str(t)]
            assert registered['hits']==[sum(k>0 for k in col) for col in zip(*nums)]
            assert registered['C_sum']==sum(a[2] for a in nums)
            pairs = [(bool(d[2]),bool(distances[x['input_id'],'main',t][2])) for x,d in zip(group,nums)]
            assert registered['main_only']==pairs.count((False,True))
            assert registered['control_only']==pairs.count((True,False))
            assert registered['live_hit']==sum(x['classification']=='living_folded' and d[2]>0
                                               for x,d in zip(group,nums))
    count,digest = protect()
    result = dict(status='passed',independent_reviewer=False,design_sha256=sha,inputs=len(data),
                  runs=len(summary['runs']),frames=513*len(summary['runs']),cases=idx,
                  readout_bits=idx*128,shams=idx,protected_files=count,protected_unchanged=True,
                  protected_sha256=digest)
    (P/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    run()
