"""Stage 6C. Two raw edge simulators. Python 3.9+, standard library only."""
import csv
import io
import json
import hashlib
import random
import sys
import time
import zipfile
from array import array
from collections import Counter
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / 'AGY-blind.zip'
FULL, ZERO = 'phase5_full', 'phase5_zero_prev'
CODE = (0,28,19)
DEC = {c ^ e: s for s,c in enumerate(CODE) for e in (0,1,2,4,8,16)}
POPC = [bin(x).count('1') for x in range(32)]
# Frozen R28 raw starts. Only these bits are used for initialization.
SEEDS = {"R110":["v9",{"a":[[-4,1,"h"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[18,-1,"h"],[19,-2,"n"],[19,-1,"h"],[19,-1,"n"]],"b":[[-5,1,"h"],[-4,0,"n"],[-4,1,"h"],[-4,1,"n"],[19,-1,"h"],[20,-2,"n"],[20,-1,"h"],[20,-1,"n"]]}],"R113":["v9",{"a":[[-4,1,"h"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[-1,0,"h"],[0,-1,"n"],[0,0,"n"],[1,-1,"n"],[1,0,"h"],[1,0,"n"],[18,-1,"h"],[19,-2,"n"],[19,-1,"h"],[19,-1,"n"]],"b":[[-5,1,"h"],[-4,0,"n"],[-4,1,"h"],[-4,1,"n"],[19,-1,"h"],[20,-2,"n"],[20,-1,"h"],[20,-1,"n"]]}],"R139":["v9",{"a":[[-1,-2,"h"],[-1,2,"h"],[0,-3,"n"],[0,-2,"n"],[0,1,"n"],[0,2,"n"],[1,-3,"n"],[1,-2,"h"],[1,-2,"n"],[1,1,"n"],[1,2,"h"],[1,2,"n"]],"b":[]}],"R140":["v9",{"a":[[-7,0,"h"],[-6,-1,"n"],[-6,0,"h"],[-6,0,"n"],[-1,-2,"h"],[-1,2,"h"],[0,-3,"n"],[0,-2,"n"],[0,1,"n"],[0,2,"n"],[1,-3,"n"],[1,-2,"h"],[1,-2,"n"],[1,1,"n"],[1,2,"h"],[1,2,"n"]],"b":[[-8,0,"h"],[-7,-1,"n"],[-7,0,"h"],[-7,0,"n"]]}],"R189":["v9",{"a":[[-31,2,"h"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-15,1,"h"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"]],"b":[[-32,2,"h"],[-31,1,"n"],[-31,2,"h"],[-31,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"h"],[-15,1,"n"]]}],"R190":["v9",{"a":[[-31,2,"h"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-15,1,"h"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[37,3,"h"],[38,2,"n"],[38,3,"h"],[38,3,"n"]],"b":[[-32,2,"h"],[-31,1,"n"],[-31,2,"h"],[-31,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"h"],[-15,1,"n"],[38,3,"h"],[39,2,"n"],[39,3,"h"],[39,3,"n"]]}],"R195":["v9",{"a":[[-31,2,"h"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-15,1,"h"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[-4,1,"h"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[2,-1,"h"],[3,-2,"n"],[3,-1,"h"],[3,-1,"n"]],"b":[[-32,2,"h"],[-31,1,"n"],[-31,2,"h"],[-31,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"h"],[-15,1,"n"],[-5,1,"h"],[-4,0,"n"],[-4,1,"h"],[-4,1,"n"],[3,-1,"h"],[4,-2,"n"],[4,-1,"h"],[4,-1,"n"]]}],"R196":["v9",{"a":[[-31,2,"h"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-15,1,"h"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[-4,1,"h"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[2,-1,"h"],[3,-2,"n"],[3,-1,"h"],[3,-1,"n"],[37,3,"h"],[38,2,"n"],[38,3,"h"],[38,3,"n"]],"b":[[-32,2,"h"],[-31,1,"n"],[-31,2,"h"],[-31,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"h"],[-15,1,"n"],[-5,1,"h"],[-4,0,"n"],[-4,1,"h"],[-4,1,"n"],[3,-1,"h"],[4,-2,"n"],[4,-1,"h"],[4,-1,"n"],[38,3,"h"],[39,2,"n"],[39,3,"h"],[39,3,"n"]]}],"R308":["v9c",{"a":[[-4,1,"h"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[18,-1,"h"],[19,-2,"n"],[19,-1,"h"],[19,-1,"n"]],"b":[[-5,1,"h"],[-4,0,"n"],[-4,1,"h"],[-4,1,"n"],[19,-1,"h"],[20,-2,"n"],[20,-1,"h"],[20,-1,"n"]],"c":[[-5,1,"h"],[-4,0,"n"],[-4,1,"n"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[18,-1,"h"],[19,-2,"n"],[19,-1,"n"],[20,-2,"n"],[20,-1,"h"],[20,-1,"n"]]}],"R311":["v9c",{"a":[[-4,1,"h"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[-1,0,"h"],[0,-1,"n"],[0,0,"n"],[1,-1,"n"],[1,0,"h"],[1,0,"n"],[18,-1,"h"],[19,-2,"n"],[19,-1,"h"],[19,-1,"n"]],"b":[[-5,1,"h"],[-4,0,"n"],[-4,1,"h"],[-4,1,"n"],[19,-1,"h"],[20,-2,"n"],[20,-1,"h"],[20,-1,"n"]],"c":[[-5,1,"h"],[-4,0,"n"],[-4,1,"n"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[-1,0,"h"],[0,-1,"n"],[0,0,"n"],[1,-1,"n"],[1,0,"h"],[1,0,"n"],[18,-1,"h"],[19,-2,"n"],[19,-1,"n"],[20,-2,"n"],[20,-1,"h"],[20,-1,"n"]]}],"R337":["v9c",{"a":[[-1,-2,"h"],[-1,2,"h"],[0,-3,"n"],[0,-2,"n"],[0,1,"n"],[0,2,"n"],[1,-3,"n"],[1,-2,"h"],[1,-2,"n"],[1,1,"n"],[1,2,"h"],[1,2,"n"]],"b":[],"c":[[-1,-2,"h"],[-1,2,"h"],[0,-3,"n"],[0,-2,"n"],[0,1,"n"],[0,2,"n"],[1,-3,"n"],[1,-2,"h"],[1,-2,"n"],[1,1,"n"],[1,2,"h"],[1,2,"n"]]}],"R338":["v9c",{"a":[[-7,0,"h"],[-6,-1,"n"],[-6,0,"h"],[-6,0,"n"],[-1,-2,"h"],[-1,2,"h"],[0,-3,"n"],[0,-2,"n"],[0,1,"n"],[0,2,"n"],[1,-3,"n"],[1,-2,"h"],[1,-2,"n"],[1,1,"n"],[1,2,"h"],[1,2,"n"]],"b":[[-8,0,"h"],[-7,-1,"n"],[-7,0,"h"],[-7,0,"n"]],"c":[[-8,0,"h"],[-7,-1,"n"],[-7,0,"n"],[-6,-1,"n"],[-6,0,"h"],[-6,0,"n"],[-1,-2,"h"],[-1,2,"h"],[0,-3,"n"],[0,-2,"n"],[0,1,"n"],[0,2,"n"],[1,-3,"n"],[1,-2,"h"],[1,-2,"n"],[1,1,"n"],[1,2,"h"],[1,2,"n"]]}],"R387":["v9c",{"a":[[-31,2,"h"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-15,1,"h"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"]],"b":[[-32,2,"h"],[-31,1,"n"],[-31,2,"h"],[-31,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"h"],[-15,1,"n"]],"c":[[-32,2,"h"],[-31,1,"n"],[-31,2,"n"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"n"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"]]}],"R388":["v9c",{"a":[[-31,2,"h"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-15,1,"h"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[37,3,"h"],[38,2,"n"],[38,3,"h"],[38,3,"n"]],"b":[[-32,2,"h"],[-31,1,"n"],[-31,2,"h"],[-31,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"h"],[-15,1,"n"],[38,3,"h"],[39,2,"n"],[39,3,"h"],[39,3,"n"]],"c":[[-32,2,"h"],[-31,1,"n"],[-31,2,"n"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"n"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[37,3,"h"],[38,2,"n"],[38,3,"n"],[39,2,"n"],[39,3,"h"],[39,3,"n"]]}],"R393":["v9c",{"a":[[-31,2,"h"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-15,1,"h"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[-4,1,"h"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[2,-1,"h"],[3,-2,"n"],[3,-1,"h"],[3,-1,"n"]],"b":[[-32,2,"h"],[-31,1,"n"],[-31,2,"h"],[-31,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"h"],[-15,1,"n"],[-5,1,"h"],[-4,0,"n"],[-4,1,"h"],[-4,1,"n"],[3,-1,"h"],[4,-2,"n"],[4,-1,"h"],[4,-1,"n"]],"c":[[-32,2,"h"],[-31,1,"n"],[-31,2,"n"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"n"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[-5,1,"h"],[-4,0,"n"],[-4,1,"n"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[2,-1,"h"],[3,-2,"n"],[3,-1,"n"],[4,-2,"n"],[4,-1,"h"],[4,-1,"n"]]}],"R394":["v9c",{"a":[[-31,2,"h"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-15,1,"h"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[-4,1,"h"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[2,-1,"h"],[3,-2,"n"],[3,-1,"h"],[3,-1,"n"],[37,3,"h"],[38,2,"n"],[38,3,"h"],[38,3,"n"]],"b":[[-32,2,"h"],[-31,1,"n"],[-31,2,"h"],[-31,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"h"],[-15,1,"n"],[-5,1,"h"],[-4,0,"n"],[-4,1,"h"],[-4,1,"n"],[3,-1,"h"],[4,-2,"n"],[4,-1,"h"],[4,-1,"n"],[38,3,"h"],[39,2,"n"],[39,3,"h"],[39,3,"n"]],"c":[[-32,2,"h"],[-31,1,"n"],[-31,2,"n"],[-30,1,"n"],[-30,2,"h"],[-30,2,"n"],[-16,1,"h"],[-15,0,"n"],[-15,1,"n"],[-14,0,"n"],[-14,1,"h"],[-14,1,"n"],[-5,1,"h"],[-4,0,"n"],[-4,1,"n"],[-3,0,"n"],[-3,1,"h"],[-3,1,"n"],[2,-1,"h"],[3,-2,"n"],[3,-1,"n"],[4,-2,"n"],[4,-1,"h"],[4,-1,"n"],[37,3,"h"],[38,2,"n"],[38,3,"n"],[39,2,"n"],[39,3,"h"],[39,3,"n"]]}]}

def ensure(test, info):
    if not test:
        raise ValueError(info)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(obj, indent=None):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=indent,
                       separators=(',', ':') if indent is None else None)+'\n').encode()


def say(*args):
    print(*args, flush=True)


def rect(l, r, b, t, z):
    return {(i,j,z) for i in range(l,r+1) for j in range(b,t+1)}


def stencil(z):
    direct = rect(-2,2,-1,1,z)
    if z == 0:
        direct |= rect(-2,3,-1,0,1)
        both = direct | rect(-1,2,-2,1,1)
    else:
        direct |= rect(-2,1,-1,2,0)
        both = direct | rect(-3,2,0,1,0)
    return sorted(direct), sorted(both-{(0,0,z)})


class Grid:
    def __init__(self, bounds):
        self.l, self.r, self.b, self.t = bounds
        self.width = self.r-self.l+1
        self.size = 2*self.width*(self.t-self.b+1)
        self.adj, self.data = [], []
        for z in range(2):
            data, both = stencil(z)
            self.adj.append(tuple(2*(y*self.width+x)+w-z for x,y,w in both))
            self.data.append(tuple(2*(y*self.width+x)+w-z for x,y,w in data))
            ensure(len(both)==34, 'degree')

    def at(self, x, y, z='h'):
        ensure(self.l <= x <= self.r and self.b <= y <= self.t, (x,y,z))
        return 2*((y-self.b)*self.width+x-self.l)+(z=='n')

    def point(self, i):
        y,x = divmod(i//2,self.width)
        return [x+self.l,y+self.b,'hn'[i&1]]


def heights(grid, core, target):
    # Backward closure in the undirected handshake graph. Padding exceeds
    # target * the maximum offset. The outer shell never needs a commit.
    a,b,c,d = core
    front = [grid.at(x,y)+z for y in range(c,d+1) for x in range(a,b+1) for z in (0,1)]
    required = bytearray(grid.size)
    for k in range(target,0,-1):
        for i in front:
            required[i] = k
        if k > 1:
            fringe = set()
            for i in front:
                for off in grid.adj[i&1]:
                    if not required[i+off]:
                        fringe.add(i+off)
            front = sorted(fringe)
    return required


def schedule(name):
    # Test fixture only. Every proposal still reads actual local registers.
    T,core,k0,x,y = {
        'P': (24,[-25,25,-6,6],9,0,0),
        'Q': (55,[-58,58,-6,7],37,1,2),
        'U': (11,[-20,20,-5,5],9,0,0)}[name]
    l,r,b,t = core
    bounds = [l-3*T,r+3*T,b-2*T,t+2*T]
    g = Grid(bounds)
    required = heights(g,core,T)
    prng = random.Random(29000+ord(name))
    # A bounded random offset on a slanted ordering yields a topological
    # order: the change across an edge is <= 3*4+17 < 32.
    buckets = {}
    first, nxt = g.at(x,y),g.at(x+1,y)
    tri = [g.at(-1,0),g.at(0,0),g.at(1,0)]
    for i,n in enumerate(required):
        if not n:
            continue
        xx,yy,_ = g.point(i)
        score = 4*(xx+yy)
        for k in range(1,n+1):
            jitter = prng.randrange(18)
            if k == k0 and i in (first,nxt):
                jitter = 0
            if k == k0 and i == g.at(x+2,y):
                jitter = 17
            if k == k0+1 and i in tri:
                jitter = 0 if i==tri[0] else 17
            buckets.setdefault(32*k+score+jitter,[]).append(i)
    stream = array('I')
    k = bytearray(g.size)
    mark = {}
    done = 0
    for label in sorted(buckets):
        chunk = buckets.pop(label)
        prng.shuffle(chunk)
        for i in chunk:
            stream.append(i)
            k[i] += 1
            done += 1
            if i==nxt and k[i]==k0:
                ensure(k[first]==k0 and k[g.at(x+2,y)]==k0-1, 'flip cut')
                mark['cut'] = len(stream)
            if i==first and k[i]==k0+1:
                mark['repair'] = len(stream)
            if name=='U' and i==tri[0] and k[i]==10:
                ensure([k[j] for j in tri]==[10,9,9], 'triangle cut')
                mark['cut'] = len(stream)
                break
            # Additional attempts at a just advanced interior site.
            if done % 131 == 0 and k[i] < required[i] and any(
                    k[i+off] < k[i] for off in g.adj[i&1]):
                stream.append(i)
        else:
            continue
        break
    if name=='U':
        # Include other enabled activity as well as repeated local requests.
        rest = [j for j in range(g.size) if required[j]>k[j] and
                abs(g.point(j)[0])>=7 and min(k[j+o] for o in g.adj[j&1])>=k[j]]
        ensure(len(rest)>=15,'periphery')
        for turn in range(5):
            group = tri+rest[3*turn:3*turn+3]
            prng.shuffle(group)
            stream.extend(group)
    else:
        ensure(k==required,'closure')
    meta = dict(bounds=bounds,core=core,target=T,mark=mark,focus=first,
                neighbour=nxt,triangle=tri,cut_k=k0,domain_points=g.size,
                requested=sum(required),active=sum(bool(i) for i in required))
    return meta,stream


def design(plans):
    public, local = [], {}
    def add(group, source, name, event, paired=True):
        model,start = SEEDS[source]
        a = plans[name]
        u,v = a['focus'],a['neighbour']
        flips = {'none':[], 'phase':[[u,'phase',0 if name=='P' else 3]],
                 'prev':[[u,'prev','a']], 'one':[[u,'curr','a']],
                 'same':[[u,'curr','a'],[v,'curr','a']],
                 'cross':[[u,'curr','a'],[v,'curr','b']],
                 'limit':[[u,'phase',0],[u,'phase',3]]}[event]
        cut = a['mark']['cut']
        end = a['length']
        checks = sorted(set([0,cut,end]+([cut+1,cut+7,end//2+1,end+1] if flips else [end//2])
                        + ([a['mark']['repair']+bool(flips)] if name!='U' else [])))
        key = 'D%02d'%(len(public)+1)
        public.append(dict(id=key,model=model,initial=start,tape=name,
                           protocols=[FULL,ZERO] if paired else [FULL],
                           changes=[[cut,flips]] if flips else [], checkpoints=checks))
        local[key] = dict(group=group,r28=source,event=event)
    for src in (110,113,139,140,189,190,195,196):
        for off in (0,198):
            add('A',f'R{src+off:03}','P' if src<180 else 'Q','none')
    for src,name in ((140,'P'),(196,'Q')):
        for off in (0,198):
            for ev in (['phase','prev','one'] if not off else ['phase','prev','same','cross']):
                add('B',f'R{src+off:03}',name,ev,ev!='prev')
    add('C','R338','U','limit')
    return public,local


SPEC = r"""# R29 · 原始边寄存器回放

## 输入

inputs.json 含 tapes 和 cases。tapes 的每个键对应一条提交尝试流，file 为包内文件名，length 为尝试数，bounds=[xmin,xmax,ymin,ymax] 为闭区间。矩形内每个整数点有 h,n 两条边求值器。宽 W=xmax−xmin+1。按 y 递增、同一行 x 递增、同一坐标 h 再 n 枚举，点号 i 从 0 起，为 2((y−ymin)W+x−xmin)+z，h 的 z=0，n 的 z=1。文件无头，每四个字节为一个无符号小端 32 位点号，逐项尝试该点一次，严格按文件顺序，不自行重试、补步或跳过重复点。

cases 按数组顺序回放。每条记录的 id、model、initial、tape、protocols、changes、checkpoints 分别指定编号、模型、初态、尝试流键、协议列表、翻位表和采样步。列表中的每个协议从相同原始初态重新开始，互不取值。initial 按 a,b 或 a,b,c 列出所有置位边 [x,y,方向]。未列为零。

changes 的每项为 [j,edits]。在流中前 j 次尝试都执行完之后、下一次尝试之前插入一个动作，同时异或 edits 中全部指定位。每次翻位动作只占一步。每项编辑为 [点号,寄存器,位]。phase 的位从左到右编号 0…4，curr 和 prev 的位名为 a、b 或 c。翻位只改指定原始位。每次提交尝试无论结果如何都占一步。checkpoints 按已完成的动作总数 s 采样，0 为初态，计入所有插入动作。

## 局部提交

无限二维网格局部端口 E=(1,0)、N=(0,1)。h(v) 为 v 与 v+E 间的无向物理边，n(v) 为 v 与 v+N 间的边。坐标只供寻址和归档。无界面回绕或外源输入。矩形只定义本次显式记录范围，所有尝试及其完整邻域均在域内，外部无动作。每点仅按相对接线和当前寄存器求值，不读取全局时刻、奇偶、点号、范围或观察器计数。

Data 包含本边。下表列输入边起点相对输出边起点的偏移，区间均含端点。Γ 为 Data 与其反向依赖的并集去掉本边，共 34 邻点。仅补反向的邻点也检查相位。

```text
输出   h 输入                  n 输入
h     [−2,2]×[−1,1]           [−2,3]×[−1,0]
n     [−2,1]×[−1,2]           [−2,2]×[−1,1]
```

每点 curr 装载该物理边各位，phase 初始 00000。phase5_full 的 prev 初始为 curr 的副本。phase5_zero_prev 没有 prev。相位 0,1,2 的码字依次为 00000、11100、10011。读原始字时取唯一汉明距不超过 1 的码字对应相位，否则为非法。一次尝试是一个原子事务。先读本点 i 和 Γ 邻点的相位。任一非法或存在 δ=(邻点相位−本点相位) mod 3 为 2 时本次不提交，所有寄存器不变。其余情况按以下旧值计算，再一次性写入本点。

自身与 δ=0 的数据邻点取 curr。phase5_full 对 δ=1 取该邻点 prev。v9 从选定字读 a，v9c 读 a 与 d=b⊕c。phase5_zero_prev 对 δ=1 从邻点 curr 取 b 作为读入 a，v9c 同时取 a⊕c 作为读入 d。自身旁路始终取本点旧 curr。每点成功次数 k 初始为 0，只作为归档观察量，每次成功该点加 1。

## 数据计算

位加法为异或，位乘法为与。面 F(v) 的边界为 h(v),n(v+E),h(v+N),n(v)。f=h(w) 的邻面为 F(w),F(w−N)，f=n(w) 的为 F(w),F(w−E)。对上述本地选取的层 s，V_f(s) 的三票依次为 s[f] 及两个邻面分别排除 f 后其余三边的异或。v9 的 q_f 取 V_f(a) 的多数。v9c 取 V_f(a) 和 V_f(d) 六票中 1 的个数至少为 4 的指示位，平票取 0。

```text
L2=q_h(v−2E)  L=q_h(v−E)  R=q_h(v)  R2=q_h(v+E)
D=q_n(v−N)    U=q_n(v)    Dm=q_n(v−E−N)  Um=q_n(v−E)
ψ(v)=L2 L (1+D) + R R2 + D U (1+L)(1+R) + Dm Um (1+L2)(1+L)
g=ψ(v)+ψ(w)     对本边 {v,w}
v9   新 curr = (g+b_i, a_i)
v9c  新 curr = (g+b_i, a_i, c_i+g)
```

成功时若有 prev 则写入本点旧 curr，同时发布新 curr 与本点解码相位加 1 模 3 的标准码。未指定的寄存器不变。

## 检查点字节

每个检查点按点号递增记录整个矩形内全部求值器，包括未尝试点和零字。一次快照为以下各段原始字节直接拼接，每段按相同顺序每点一字节，**无文件头、分隔符、换行、文本编码或补齐**。

1. phase 原始五位码对应的无符号数，左端是高位。
2. k 的无符号数。本次输入均在单字节范围内。
3. curr 的无符号数 a+2b 或 a+2b+4c，这里使用普通整数加法。
4. 仅 phase5_full 写 prev，整段编码同 curr。省槽版完全省去这段。

每快照独立计算 SHA-256 小写十六进制。blind_frames.sha256 按 cases 数组顺序、每条 protocols 列表顺序、再按 checkpoints 升序逐行写入 `摘要  id/protocol/s\n`，摘要后恰两个 ASCII 空格，s 为十进制无多余前导零。UTF-8 无 BOM，无标题，每行含末行以 LF 结束。
"""
R28 = {'R110': 'c6f14ccb7117e28da08eacd9925b94ccbc28385a65f585724027053be53d91c7', 'R113': '607d98c9a7844f73c3e9471eb6a05b93ebb573ea1cfe33f662baf55c61eed2dd', 'R139': 'a20d89013b61c30209e0579ffe43269667c35b055e01cb7483f5ffc4b7d0fd8c', 'R140': '36d4321e8551c26fb29e15e9f3d6b74f99b98d9ef10b1fa97f97001aaaf9bede', 'R189': '9e4ebb2a215454406271d9720bf6991b245f8c14d353ef3ad9eccf7737e1b14b', 'R190': 'b9f0f0518bb682ff49e414aa22db0fa7afb8de8e8c2f54aba56b0c706b0c31cb', 'R195': '82ad9530439b832c3f04b3af53559db39cdcf736b28a8c239a4559db78d557ed', 'R196': '512d43574331c6a7e03ae7cd5368f62a74d570dcbf1c79057bc7d431c654e05c', 'R308': '8d8e5bfa67712b2a896f03cafbc739acec382aeadd551604af42dc63f7a6ac05', 'R311': 'ddb5e454223e752ee3a3f2af195242c0cd9b6f532a49194c6e283c62d25e4bc2', 'R337': '156d0f3c114a48e5d6fb6ddbc083e564d87ee7fc21671c775b25ca6f36ebfb64', 'R338': 'a2bccb29232faee6400521245979dd2b924fd6df0228bf55859e83ebba4b21ca', 'R387': '2c7568f6d87d254403a45f644d54e92e2f322b372663d937eb829174b72f1368', 'R388': 'f85ea534843fb36ff6d4992d57edc25d29b0ee17c48eb849436340d681f6dc9b', 'R393': '78a3e1946ad22a2cfa71e6acfca0f5684eaa575c0697868faad36e4646b6b8a2', 'R394': '83178a0b1b76c1598b8c906c7f293a263a9904f5d92c6b6f531740bad148a79f'}

README = """请仅使用本包的输入和规则，独立实现原始边寄存器回放。
按 SPEC.md 输出 blind_frames.sha256，并独立保留每例尝试、提交、阻塞、重试、翻位、进度与读槽记录。
请另行独立设计并运行 20 例红队压测，包含随机乱序异步调度与边界故障测试。
红队的输入、判据、随机种子及结果单独归档，不混入主索引。先冻结代码、结果与校验清单，再交回比对。
"""
def build():
    plans,files = {}, {}
    for name in 'PQU':
        a,stream = schedule(name)
        a.update(length=len(stream),file=name+'.bin')
        plans[name]=a
        ensure(stream.itemsize==4,'uint32')
        if sys.byteorder!='little':
            stream.byteswap()
        files[a['file']]=stream.tobytes()
    public,local=design(plans)
    obj=dict(tapes={k:{s:a[s] for s in ('bounds','file','length')} for k,a in plans.items()},
             cases=public)
    files.update({'SPEC.md':SPEC.encode(),'inputs.json':dump(obj),'BLIND_README.txt':README.encode()})
    with zipfile.ZipFile(ARCHIVE,'w') as out:
        for key in sorted(files):
            z=zipfile.ZipInfo(key)
            z.create_system=3
            z.external_attr=0o100644 << 16
            out.writestr(z,files[key],compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(ARCHIVE) as f:
        ensure(f.namelist()==sorted(files) and not f.testzip() and not f.comment,'archive')
        for m in f.infolist():
            ensure(not m.extra and not m.comment and f.read(m)==files[m.filename],m.filename)
    return plans,public,local,files


# Synchronous observer on infinite raw edge sets. No phase machine reads it.
def sync(start,T,source,grid):
    layers=[{tuple(e) for e in start[z]} for z in sorted(start)]
    state=[]
    hashes=[]
    for _ in range(T+1):
        words={}
        lines=[]
        for j,edges in enumerate(layers):
            for x,y,z in sorted(edges):
                i=grid.at(x,y,z)
                words[i]=words.get(i,0) | (1<<j)
                lines.append(f'H,{"abc"[j]},{x},{y},{z}\n')
        hashes.append(sha(''.join(lines).encode()))
        state.append(words)
        a,b=layers[:2]
        h={(x,y) for x,y,z in a if z=='h'}
        n={(x,y) for x,y,z in a if z=='n'}
        # All R28 uninjured sources are face even. Check before simplifying.
        odd=set()
        for x,y,z in a:
            odd ^= {(x,y),(x-(z=='n'),y-(z=='h'))}
        ensure(not odd and (len(layers)==2 or layers[2]==a^b),'reference')
        pairs={(x,y) for x,y in h if (x+1,y) in h}
        c={(x,y) for x,y in n if (x,y-1) in n and (x,y) not in h and (x-1,y) not in h}
        pts=pairs ^ {(x+2,y) for x,y in pairs if (x+2,y-1) not in n} ^ c ^ {(x+1,y) for x,y in c}
        g=set()
        for x,y in pts:
            g ^= {(x-1,y,'h'),(x,y,'h'),(x,y-1,'n'),(x,y,'n')}
        layers=[g^b,a]+([layers[2]^g] if len(layers)==3 else [])
    if T in (24,55):
        ensure(sha(''.join(hashes).encode())==R28[source],source)
    return state,hashes


def circuit(z):
    ports=stencil(z)[0]
    rings,orders=[],[]
    for x,y in ((0,0),(1-z,z)):
        order=[]
        for u,v,w in ((x-2,y,0),(x-1,y,0),(x,y,0),(x+1,y,0),
                      (x,y-1,1),(x,y,1),(x-1,y-1,1),(x-1,y,1)):
            faces=[]
            for i,j in ((u,v),(u-w,v-1+w)):
                f=tuple(ports.index(e) for e in ((i,j,0),(i+1,j,1),(i,j+1,0),(i,j,1)))
                if f not in rings:
                    rings.append(f)
                faces.append(rings.index(f))
            order.append((ports.index((u,v,w)),*faces))
        orders.append(order)
    return rings,orders


WIRE=[circuit(z) for z in range(2)]
NOW=[(w&1) | ((w^(w>>1))&2) for w in range(8)]
OLD=[((w>>1)&1) | (((w<<1)^(w>>1))&2) for w in range(8)]


@lru_cache(65536)
def operator1(z,coded,s):
    rings,orders=WIRE[z]
    p=[s[i]^s[j]^s[k]^s[l] for i,j,k,l in rings]
    g=0
    for order in orders:
        if coded:
            q=[int(POPC[s[i]]+POPC[s[i]^p[f]]+POPC[s[i]^p[r]]>=4) for i,f,r in order]
        else:
            q=[(s[i]^(p[f]&p[r]))&1 for i,f,r in order]
        ll,l,r,rr,d,u,dm,um=q
        g ^= ll*l*(1-d) ^ r*rr ^ d*u*(1-l)*(1-r) ^ dm*um*(1-ll)*(1-l)
    return g


# Second implementation derives direct wires from the two endpoint formulas
# and the two explicit three-edge detours, not the rectangular port table.
def routes(z):
    orders=[]
    portset=set()
    for i,j in [(0,0),((z+1)%2,z)]:
        order=[]
        for x,y,w in [(i+t,j,0) for t in (-2,-1,0,1)]+[(i+t,j+s,1)
                       for t in (0,-1) for s in (-1,0)]:
            if w:
                paths=[[(x-1,y,1),(x-1,y,0),(x-1,y+1,0)],
                       [(x+1,y,1),(x,y,0),(x,y+1,0)]]
            else:
                paths=[[(x,y-1,0),(x,y-1,1),(x+1,y-1,1)],
                       [(x,y+1,0),(x,y,1),(x+1,y,1)]]
            seq=[(x,y,w)]+paths[0]+paths[1]
            portset.update(seq)
            order.append(seq)
        orders.append(order)
    ports=sorted(portset)
    return ports,[[tuple(ports.index(e) for e in seq) for seq in order] for order in orders]


ALT=[routes(z) for z in range(2)]


@lru_cache(65536)
def operator2(z,coded,s):
    def vertex(order):
        bits=[]
        for a,b,c,d,e,f,h in order:
            direct=s[a]
            left=s[b]^s[c]^s[d]
            right=s[e]^s[f]^s[h]
            count=(direct&1)+(left&1)+(right&1)
            if coded:
                count+=(direct>>1)+(left>>1)+(right>>1)
            bits.append(count >= (4 if coded else 2))
        ll,l,r,rr,d,u,dm,um=bits
        return int((ll and l and not d) ^ (r and rr) ^ (d and u and not l and not r)
                   ^ (dm and um and not ll and not l))
    one,two=ALT[z][1]
    return vertex(one)^vertex(two)


def second_wiring(grid):
    data,adj=[],[]
    for z in (0,1):
        direct=ALT[z][0]
        back={(-i,-j,w) for w in (0,1) for i,j,t in ALT[w][0] if t==z}
        both=back.union(direct)-{(0,0,z)}
        data.append(tuple((grid.width*j+i)*2+w-z for i,j,w in direct))
        adj.append(tuple((grid.width*j+i)*2+w-z for i,j,w in sorted(both)))
    return data,adj


def nearest(w):
    matches=[i for i,c in enumerate([0b00000,0b11100,0b10011]) if bin(w^c).count('1')<=1]
    return matches[0] if len(matches)==1 else -1


ALT_DEC=[nearest(i) for i in range(32)]
PHASE_MAP=bytes([CODE[i%3] for i in range(256)])


def controller(grid,stream,rows):
    # Phase depends on no data bits. All decodable one-bit perturbations
    # share the same decoded trace. A raw overlay is retained until write.
    changes={}
    snapshots={0}
    overlay=[]
    for r in rows:
        cut=r['changes'][0][0] if r['changes'] else None
        for s in r['checkpoints']:
            snapshots.add(s-int(cut is not None and s>cut))
        if cut is not None:
            phase=[(i,v) for i,reg,v in r['changes'][0][1] if reg=='phase']
            if len(phase)==2:
                changes[cut]=phase
            elif phase:
                overlay.append((cut,*phase[0]))
    n=grid.size
    phase=bytearray(n)
    k=bytearray(n)
    state={0:(bytes(phase),bytes(k))}
    status=bytearray(len(stream))
    adj=grid.adj
    decode= [DEC.get(i,-1) for i in range(32)]
    # Store physical phases for the shared stream. At a cut with a two-bit
    # injection the cached snapshot at that index is the pre-flip state.
    changed={}
    blocked=down=recovered=retry=0
    previous=-1
    wait=set()
    attempts=Counter()
    witness=None
    lastblock={}
    bylevel=Counter()
    lead=0
    for step,i in enumerate(stream,1):
        v=decode[phase[i]]
        near=adj[i&1]
        vals=[phase[i+j] for j in near]
        denied=CODE[(v-1)%3]
        # Only standard codewords on the base stream, except at a double edit.
        allow=v>=0 and denied not in vals
        if changes:
            allow=v>=0 and all(decode[p] in (v,(v+1)%3) for p in vals)
        if allow:
            level=k[i]
            ensure(level%3==v,('progress',i,level,v))
            lead+=sum(decode[p]==(v+1)%3 for p in vals) if changes else vals.count(CODE[(v+1)%3])
            status[step-1]=level
            down+=previous>level
            previous=level
            bylevel[level]+=1
            if i in wait:
                recovered+=1
                wait.remove(i)
                if witness and witness['point']==i and 'retry' not in witness:
                    witness['retry']=step
            phase[i]=CODE[(v+1)%3]
            k[i]+=1
        else:
            status[step-1]=255
            blocked+=1
            retry+=i in wait
            attempts[i]+=1
            wait.add(i)
            if witness is None:
                blocker=next(i+o for o in near if (decode[phase[i+o]]-v)%3==2)
                witness=dict(proposal=step,point=i,source=grid.point(i),wait_for=grid.point(blocker),
                             source_k=k[i],other_k=k[blocker],codes=[phase[i],phase[blocker]])
            if changes:
                lastblock[i]=[i+j for j in near if (decode[phase[i+j]]-v)%3==2]
        if step in snapshots:
            state[step]=(bytes(phase),bytes(k))
        if step in changes:
            for j,b in changes[step]:
                phase[j]^=16>>b
            changed[step]=bytes(phase)
    for cut,i,b in overlay:
        w=state[cut][0][i]
        ensure(decode[w^(16>>b)]==decode[w],('overlay',w,b))
    stats=dict(success=len(stream)-blocked,blocked=blocked,blocked_again=retry,
               retry_success=recovered,unresolved=len(wait),order_descents=down,
               leading_handshakes=lead,level_counts=dict(sorted(bylevel.items())),
               first_block=witness,status_sha256=sha(status))
    if changes:
        stats['blocked_tail']={str(i):[grid.point(j) for j in lastblock[i]] for i in sorted(wait)}
        stats['cycle_tries']={str(i):attempts[i] for i in sorted(wait)}
    return status,state,changed,stats


def delta(raw, ref):
    if raw==ref:
        return []
    return [(i,a^b) for i,(a,b) in enumerate(zip(raw,ref)) if a!=b]


def swap_mask(w, age):
    return ((w&4)|((w&1)<<1)|((w&2)>>1)) if age%2 else w


class Lane:
    def __init__(self,r,proto,grid):
        self.r=r
        self.proto=proto
        self.grid=grid
        self.code=r['model']=='v9c'
        self.idx=r['id']+'/'+proto
        self.curr=bytearray(grid.size)
        self.prev=bytearray(grid.size) if proto==FULL else None
        self.delta={}
        self.pdelta={}
        self.phdelta={}
        self.book=[]
        self.logs=bytearray()
        self.pairlog=bytearray()
        self.nonzero={}
        self.first_reads=[]
        self.input_errors={}
        self.repaired=[]
        self.pending=set()
        self.checks=[]
        self.snap={}
        self.stats=Counter()
        self.flips=[]
        self.nflips=0
        self.cut,self.edits=r['changes'][0] if r['changes'] else (None,[])
        self.direct=set()
        self.hot=set()
        touched=set()
        for bit,key in enumerate('abc' if self.code else 'ab'):
            for point in r['initial'][key]:
                i=grid.at(*point)
                self.curr[i] |= 1<<bit
                touched.add(i)
        if self.prev is not None:
            self.prev[:]=self.curr
        self.seeds=touched

    def track(self,i,old,previous,step):
        new=self.curr[i]
        after=0 if self.prev is None else self.prev[i]
        if old!=new or previous!=after:
            header=step.to_bytes(4,'little')+i.to_bytes(4,'little')
            self.logs.extend(header+bytes([new,after]))
            if old!=new:
                self.pairlog.extend(header+bytes([new]))

    def inject(self,step,phase,k,arm):
        self.nflips=1
        for i,reg,bit in self.edits:
            old=self.curr[i]
            prev=self.prev[i] if self.prev is not None else 0
            if reg=='phase':
                mask=16>>bit
                prior=phase[i]^self.phdelta.get(i,0)
                self.phdelta[i]=self.phdelta.get(i,0)^mask
            else:
                mask=1<<'abc'.index(bit)
                prior=old if reg=='curr' else prev
                if reg=='prev':
                    self.prev[i]^=mask
                    self.pdelta[i]=mask
                else:
                    self.curr[i]^=mask
                    self.delta[i]=(mask,k[i])
                self.track(i,old,prev,step)
            self.flips.append(dict(point=self.grid.point(i),id=i,k=k[i],reg=reg,bit=bit,
                                   before=prior,after=prior^mask,step=step))
            self.pending.add(i)
            arm(i,self)
        for i,mask in self.phdelta.items():
            word=phase[i]^mask
            decoder=DEC
            if POPC[mask]==1:
                ensure(decoder[word]==decoder[phase[i]],'single phase')
            else:
                ensure(decoder[word]==2,'invalid limit edit')
        if self.ref:
            self.book.append(dict(step=step,event='flip',edits=self.flips))

    def after_write(self,i,step,level,old,prev,g,new,phase):
        self.track(i,old,prev,step)
        if i in self.pending:
            self.pending.remove(i)
            self.repaired.append(dict(step=step,point=self.grid.point(i),k=level+1,
                                      phase=CODE[(level+1)%3],curr=new,
                                      prev=self.prev[i] if self.prev is not None else None))
            self.phdelta.pop(i,None)
            self.pdelta.pop(i,None)
        if not self.ref:
            return
        prior=self.ref[level].get(i,0)
        target=self.ref[level+1].get(i,0)
        ensure(g==((target^(prior>>1))&1),('gate',self.idx,step))
        wound,age=self.delta.get(i,(0,level))
        before=swap_mask(wound,level-age)
        after=swap_mask(wound,level+1-age)
        ensure(old^prior==before and new^target==after,('current',self.idx,step))
        if target:
            self.nonzero[(level+1,i)]=new^after
        if wound:
            self.book.append(dict(step=step,event='advance',point=self.grid.point(i),
                                  k=level+1,curr_xor=after,prev_xor=before if self.prev is not None else 0))

    def snapshot(self,step,ph,k):
        actual=bytearray(ph)
        for i,w in self.phdelta.items():
            actual[i]^=w
        h=hashlib.sha256()
        for buf in (actual,k,self.curr,self.prev):
            if buf is not None:
                h.update(buf)
        result=h.hexdigest()
        self.snap[step]=result
        if self.ref is None:
            return
        cur,pre=bytearray(len(k)),bytearray(len(k))
        for t,values in enumerate(self.ref):
            for i,v in values.items():
                if k[i]==t:
                    cur[i]=v
                if k[i]==t+1 or t==k[i]==0:
                    pre[i]=v
        cd=delta(self.curr,cur)
        pd=delta(self.prev,pre) if self.prev is not None else []
        hd=delta(actual,k.translate(PHASE_MAP))
        exp=sorted((i,swap_mask(mask,k[i]-t)) for i,(mask,t) in self.delta.items())
        old=dict(self.pdelta)
        if self.prev is not None:
            for i,(w,t) in self.delta.items():
                if k[i]>t:
                    old[i]=swap_mask(w,k[i]-1-t)
        ensure(cd==exp and pd==sorted(old.items()) and hd==sorted(self.phdelta.items()),
               ('registers',self.idx,step,cd[:3],pd[:3],hd[:3]))
        ds=[sum(POPC[w] for _,w in vec) for vec in (cd,pd,hd)]
        self.checks.append(dict(step=step,curr=ds[0],prev=ds[1],phase=ds[2],physical=sum(ds),
                                progress_histogram=dict(Counter(k)),
                                unexplained=0,raw_xor=[cd,pd,hd],maximum_k=max(k)))

    def publish(self,i,level,step,ids,leading,phase,progress,arm):
        # ids includes the local bypass. No register write until samples are frozen.
        raw=self.curr
        backup=self.prev
        old=raw[i]
        prev=backup[i] if backup is not None else 0
        if backup is None:
            s=bytes(OLD[raw[j]] if use_old else NOW[raw[j]] for j,use_old in zip(ids,leading))
        else:
            s=bytes(NOW[backup[j] if use_old else raw[j]] for j,use_old in zip(ids,leading))
        g=operator1(i&1,self.code,s)
        new=((old>>1)&1)^g^((old&1)<<1)
        if self.code:
            new|=(old&4)^(g<<2)
        self.stats['evaluations']+=1
        self.stats['leading_evaluated']+=sum(leading)
        if self.nflips:
            for j,reg,bit in self.edits:
                if j not in ids or j==i:
                    continue
                h=ids.index(j)
                active=(reg=='prev' and leading[h] and j in self.pending or
                        reg=='phase' and j in self.pending or reg=='curr')
                if not active:
                    continue
                self.stats[reg+'_reads']+=1
                if reg=='prev':
                    self.direct.add(i)
                word=self.ref[level].get(j,0)
                mask=3 if self.code else 1
                diff=(s[h]^NOW[word])&mask
                self.stats['altered_samples']+=int(diff!=0)
                if diff:
                    self.input_errors[step,j]=diff
                if len(self.first_reads)<4:
                    self.first_reads.append(dict(step=step,reader=self.grid.point(i),k=level,
                                                 source=self.grid.point(j),source_k=progress[j],
                                                 old=bool(leading[h]),sample_xor=diff))
        if backup is not None:
            backup[i]=old
        raw[i]=new
        if new:
            arm(i,self)
        self.after_write(i,step,level,old,prev,g,new,phase)


def run_stream(grid,stream,rows,local):
    # No data input to the handshake controller. Fold identical decoded
    # phase histories once, including the genuine two-bit tape separately.
    status,states,changed,stats=controller(grid,stream,rows)
    data,adj=grid.data,grid.adj
    lanes=[]
    refcache={}
    eventmap={}
    orders={}
    for r in rows:
        for p in r['protocols']:
            x=Lane(r,p,grid)
            lanes.append(x)
            src=local[r['id']]['r28']
            if src not in refcache:
                refcache[src]=sync(r['initial'],max(states[len(stream)][1]),src,grid)
            x.ref,x.hashes=refcache[src]
            if x.cut is not None:
                eventmap.setdefault(x.cut,[]).append(x)
            for s in r['checkpoints']:
                j=s-int(x.cut is not None and s>x.cut)
                orders.setdefault(j,[]).append((x,s))
    # A site is skipped for data only while its entire stencil has always
    # been zero. Phase, progress, blocked attempts and snapshots are dense.
    readers={}
    def arm(i,x):
        if i in x.hot:
            return
        x.hot.add(i)
        readers.setdefault(i,set()).add(x)
        for off in adj[i&1]:
            readers.setdefault(i+off,set()).add(x)
    phase=bytearray(grid.size)
    k=bytearray(grid.size)
    for lane in lanes:
        for i in lane.seeds:
            arm(i,lane)
        lane.snapshot(0,phase,k)
    def checkpoint(j):
        # Snapshots immediately before and immediately after the edit
        # can have the same number of tape proposals.
        raw=phase
        if changed and j>min(changed):
            raw=bytearray(phase)
            for i,w in lanes[0].phdelta.items():
                raw[i]^=w
        ensure(states[j]==(raw,k),('controller replay',j))
        for lane,num in orders.get(j,[]):
            if num==j:
                lane.snapshot(num,phase,k)
        for lane in eventmap.get(j,[]):
            lane.inject(j+1,phase,k,arm)
        for lane,num in orders.get(j,[]):
            if num!=j:
                lane.snapshot(num,phase,k)
    for j,i in enumerate(stream,1):
        level=status[j-1]
        if level!=255:
            if i in readers:
                ids=[i+o for o in data[i&1]]
                dest=CODE[(DEC[phase[i]]+1)%3]
                leading=[phase[h]==dest for h in ids]
                ensure(all(k[h]==level+sel for h,sel in zip(ids,leading)),('selection',j))
                for x in tuple(readers[i]):
                    x.publish(i,level,j+x.nflips,ids,leading,phase,k,arm)
            phase[i]=CODE[(DEC[phase[i]]+1)%3]
            k[i]+=1
        if j in orders:
            checkpoint(j)
    ensure(k==states[len(stream)][1],'progress')
    for x in lanes:
        ensure(list(x.snap)==x.r['checkpoints'],('sampling',x.idx))
        expected={(t,i):word for t,ref in enumerate(x.ref) if t for i,word in ref.items() if k[i]>=t}
        ensure(x.nonzero==expected,('commit coverage',x.idx))
        x.last_k=k
        x.last_phase=phase
    return lanes,stats,bytes(status)


def check_pairs(lanes):
    pairs=[]
    for x in lanes:
        if x.proto==ZERO:
            f=next(l for l in lanes if l.r['id']==x.r['id'] and l.proto==FULL)
            ensure(f.pairlog==x.pairlog and f.curr==x.curr and f.phdelta==x.phdelta and
                   [(a["step"],a["phase"]) for a in f.repaired]==[(a["step"],a["phase"]) for a in x.repaired],('pair',x.idx))
            # Only explicitly damaged sources can have different sampled values
            # when the published current words match. Missing entries mean clean.
            diffs=sorted((s,i,f.input_errors.get((s,i),0),x.input_errors.get((s,i),0))
                         for s,i in set(f.input_errors)|set(x.input_errors)
                         if f.input_errors.get((s,i),0)!=x.input_errors.get((s,i),0))
            pairs.append(dict(id=x.r['id'],curr_changes=len(x.pairlog)//9,trace=sha(x.pairlog),
                              different_actions=0,unequal_input_samples=len(diffs),
                              first_input_diff=diffs[:1]))
    return pairs


def independent(path,tape):
    """Input only from ZIP. Single-pass, direct detours, separate updates and encoding."""
    import struct
    with zipfile.ZipFile(path) as z:
        doc=json.loads(z.read('inputs.json'))
        info=doc['tapes'][tape]
        attempts=z.read(info['file'])
    left,right,bottom,top=info['bounds']
    class Layout:
        width=right-left+1
    width=Layout.width
    count=2*width*(top-bottom+1)
    data,adj=second_wiring(Layout)
    accesses={}
    pool=[]
    triggers={}
    cuts={}
    outputs={}
    histories={}
    patches={}
    def activate(pt,number):
        if pt in pool[number][6]:
            return
        pool[number][6].add(pt)
        # Reverse data ports only.
        for source in (0,1):
            for shift in data[source]:
                if ((pt-shift)&1)==source:
                    dest=pt-shift
                    if 0 <= dest < count:
                        accesses.setdefault(dest,set()).add(number)
    for rec in doc['cases']:
        if rec['tape']!=tape:
            continue
        for protocol in rec['protocols']:
            tag=rec['id']+'/'+protocol
            buf=bytearray(count)
            original=set()
            for label,coords in rec['initial'].items():
                for x,y,dr in coords:
                    index=2*((y-bottom)*width+x-left)+int(dr=='n')
                    buf[index] += dict(a=1,b=2,c=4)[label]
                    original.add(index)
            past=buf.copy() if protocol=='phase5_full' else None
            num=len(pool)
            pool.append([buf,past,rec['model']=='v9c',tag,{},0,set()])
            histories[tag]=bytearray()
            outputs[tag]={}
            for pt in original:
                activate(pt,num)
            for j,edits in rec['changes']:
                triggers.setdefault(j,[]).append((num,edits))
            for s in rec['checkpoints']:
                j=s-sum(s>c for c,_ in rec['changes'])
                cuts.setdefault(j,[]).append((num,s))
    w=bytearray(count)
    progress=bytearray(count)
    trace=bytearray()
    def write(num,seq,i):
        a,b,_,tag=pool[num][:4]
        histories[tag].extend(struct.pack('<IIBB',seq,i,a[i],b[i] if b is not None else 0))
    def savepoint(num,s):
        a,b,_,tag,extra=pool[num][:5]
        raw=w.copy()
        for i,p in extra.items():
            raw[i]=p
        stream=raw+progress+a
        if b is not None:
            stream+=b
        outputs[tag][s]=hashlib.sha256(stream).hexdigest()
    def boundary(j):
        for num,s in cuts.get(j,()):
            if s==j:
                savepoint(num,s)
        changed={}
        for num,edits in triggers.get(j,()):
            a,b,_,tag,extra=pool[num][:5]
            pool[num][5]+=1
            for i,reg,bit in edits:
                if reg=='phase':
                    extra[i]=extra.get(i,w[i])^(1<<(4-bit))
                else:
                    (a if reg=='curr' else b)[i]^={'a':1,'b':2,'c':4}[bit]
                    write(num,j+1,i)
                    activate(i,num)
            for i,raw in extra.items():
                if ALT_DEC[raw]!=ALT_DEC[w[i]]:
                    changed.setdefault(i,[]).append(raw)
                else:
                    patches.setdefault(i,[]).append(num)
        for i,values in changed.items():
            ensure(len(values)==len(pool) and len(set(values))==1,'separate non-equivalent tapes')
            w[i]=values[0]
            for entry in pool:
                del entry[4][i]
        for num,s in cuts.get(j,()):
            if s!=j:
                savepoint(num,s)
    boundary(0)
    lead_count=0
    for step,(i,) in enumerate(struct.iter_unpack('<I',attempts),1):
        ports=adj[i&1]
        phase=ALT_DEC[w[i]]
        other=[ALT_DEC[w[i+o]] for o in ports]
        if phase<0 or -1 in other or (phase+2)%3 in other:
            trace.append(255)
        else:
            oldlevel=progress[i]
            # Progress only audits register selection, never grants permission.
            if oldlevel%3!=phase or not all(progress[i+o]-oldlevel in (0,1) for o in ports):
                raise ValueError(('wrong version',step))
            trace.append(oldlevel)
            lead_count+=other.count((phase+1)%3)
            if i in accesses:
                ids=[i+o for o in data[i&1]]
                old=[ALT_DEC[w[j]]!=phase for j in ids]
                for num in tuple(accesses[i]):
                    a,b,three,tag,extra,injected,_=pool[num]
                    s=bytearray()
                    for j,prev in zip(ids,old):
                        m=b[j] if prev and b is not None else a[j]
                        p,q,r=m&1,(m>>1)&1,m>>2
                        if prev and b is None:
                            p,q=q,p
                        s.append(p+2*(q^r) if three else p)
                    g=operator2(i&1,three,bytes(s))
                    prior=a[i]
                    result=2*(prior&1)+(((prior>>1)&1)^g)
                    if three:
                        result+=4*((prior>>2)^g)
                    changed=result!=prior or b is not None and b[i]!=prior
                    if b is not None:
                        b[i]=prior
                    a[i]=result
                    if changed:
                        write(num,step+injected,i)
                    if result:
                        activate(i,num)
            for num in patches.pop(i,()):
                ensure(ALT_DEC[pool[num][4].pop(i)]==phase,'phase equivalence')
            w[i]=(28,19,0)[phase]
            progress[i]+=1
        if step in cuts or step in triggers:
            boundary(step)
    ensure(len(trace)==info['length'],'second stream')
    return outputs,histories,trace,lead_count


def ports_and_window(x,a,src):
    grid=x.grid
    level=a['target']
    group=(int(src[1:])-1)%198+1
    edge=grid.at
    width=22 if level==24 else 54
    w=grid.width
    stride=2*w
    ref=x.ref[level]
    raw=x.curr
    # Independent terminal observer. For b, interchange a and b in the votes.
    def read(i,bit):
        if i&1:
            rings=[(i-2,i-3,i-3+stride),(i+2,i-1,i-1+stride)]
        else:
            rings=[(i-stride,i-stride+1,i-stride+3),(i+stride,i+1,i+3)]
        words=[raw[i]]+[raw[u]^raw[v]^raw[q] for u,v,q in rings]
        count=sum((s>>bit)&1 for s in words)
        if x.code:
            count+=sum(((s>>(1-bit))^(s>>2))&1 for s in words)
        return int(count >= (4 if x.code else 2))
    inner={edge(i,j)+z for i in range(-width,width+1) for j in range(-4,5) for z in (0,1)}
    ensure(set(ref)<=inner,('support',src))
    wrong=0
    for i in inner:
        value=read(i,0)+2*read(i,1)
        wrong+=POPC[(value^ref.get(i,0))&3]
    ensure(not wrong,('output discrepancy',x.idx,wrong))
    if group<=113:
        tests=[(7,0,0),(7,0,1)]
        wanted=[int(group==110),0]
    elif group<=140:
        tests=[(18,0,0),(-8,0,0)]
        wanted=[int(group==140)]*2
    else:
        tests=[(25,2,0),(24,2,1)]
        wanted=[int(group!=190)]*2
    observed=[read(edge(i,j),b) for i,j,b in tests]
    direct=[(raw[edge(i,j)]>>b)&1 for i,j,b in tests]
    ensure(observed==wanted and direct==wanted,('ports',x.idx,observed,direct))
    return dict(h_xy_layer=tests,raw=direct,voted=observed,reference=wanted,
                inner_points=len(inner),inner_decoded_ab_d=wrong,
                raw_d=sum(POPC[raw[i]^ref.get(i,0)] for i in inner))


def evidence(x,a,src,ev,stream,trace):
    grid=x.grid
    final=x.checks[-1]
    if ev=='limit':
        tri=a['triangle']
        codes=[x.last_phase[i]^x.phdelta.get(i,0) for i in tri]
        decoded=[DEC[v] for v in codes]
        ensure(codes==[28,18,0] and [x.last_k[i] for i in tri]==[10,9,9],'cycle codes')
        waits=[]
        for i,j in ((0,2),(2,1),(1,0)):
            ensure(tri[j]-tri[i] in grid.adj[0] and (decoded[j]-decoded[i])%3==2,'wait')
            waits.append([grid.point(tri[i]),grid.point(tri[j])])
        tail=[(j+2,grid.point(stream[j]),trace[j]==255) for j in range(x.cut,len(stream))]
        for i in tri:
            seen=[trace[j] for j in range(x.cut,len(stream)) if stream[j]==i]
            ensure(seen==[255]*5,'triangle retries')
        ensure(sum(not b for _,_,b in tail)==15,'outside progress')
        return dict(points=[grid.point(i) for i in tri],k=[x.last_k[i] for i in tri],
                    raw_phase=codes,decoded=decoded,waits=waits,tail_step_point_blocked=tail,
                    outside_success=15,closed=True)
    ensure(not x.pending and not x.phdelta and not x.pdelta,'pending')
    if ev=='phase':
        ensure(x.stats['phase_reads'] and len(x.repaired)==1 and final['phase']==0,'clear')
    if ev=='prev':
        ensure(len(x.direct)>0 and final['prev']==0 and not final['curr'],'prev')
    wounds={'one':1,'cross':2,'same':2}.get(ev,0)
    ensure(final['curr']==wounds and final['prev']==(wounds if x.prev is not None else 0),'weight')
    return ports_and_window(x,a,src)


def evaluate_plan(name,a,public,local,files):
    grid=Grid(a['bounds'])
    stream=array('I')
    stream.frombytes(files[a['file']])
    if sys.byteorder!='little':
        stream.byteswap()
    rows=[r for r in public if r['tape']==name]
    lanes,stats,trace=run_stream(grid,stream,rows,local)
    pairs=check_pairs(lanes)
    independent_results,logs,trace2,leads=independent(ARCHIVE,name)
    ensure(trace==trace2 and leads==stats['leading_handshakes'],'phase replay')
    ensure(stats['order_descents'] and stats['retry_success'],'interleaving')
    k=lanes[0].last_k
    core=a['core']
    required=heights(grid,core,a['target'])
    ensure(all(required[i] for i in set(stream)),'outside')
    for i in set(stream):
        xx,yy,z=grid.point(i)
        ensure(grid.l+3<=xx<=grid.r-3 and grid.b+2<=yy<=grid.t-2,'apron')
    if name!='U':
        ensure(k==required and not stats['unresolved'],'coverage')
    a['controller']=stats
    a['core_points']=2*(core[1]-core[0]+1)*(core[3]-core[2]+1)
    a['heights_met']=k==required
    a['protocol_runs']=len(lanes)
    records={}
    for x in lanes:
        ensure(x.snap==independent_results[x.idx] and x.logs==logs[x.idx],('zip replay',x.idx))
        label=local[x.r['id']]
        src=label['r28']
        observations=evidence(x,a,src,label['event'],stream,trace)
        final=x.checks[-1]
        basic=dict(**label,model=x.r['model'],protocol=x.proto,tape=name,
                   bits_per_cell=(6 if x.code else 4)*(1+int(x.prev is not None))+10,
                   attempts=len(stream),success=stats['success'],blocked=stats['blocked'],
                   retry_success=stats['retry_success'],order_descents=stats['order_descents'],
                   flip_actions=x.nflips,flipped_bits=len(x.edits),actions=len(stream)+x.nflips,
                   snapshots=len(x.snap),curr_d=final['curr'],prev_d=final['prev'],
                   phase_d=final['phase'],physical=final['physical'],wrong_slots=0,
                   unexpected_register_bits=0,completed=a['heights_met'],observation=observations)
        detail=dict(counts=dict(x.stats),full_domain=x.checks,flips=x.flips,
                    next_writes=x.repaired,read_witnesses=x.first_reads,
                    distinct_prev_readers=len(x.direct),wound_ledger=x.book,
                    data_trace_sha256=sha(x.logs),nonzero_commits=len(x.nonzero),
                    synchronous_hashes=x.hashes,checkpoint_hashes=x.snap,
                    action_disagreements=0,wrong_g=0)
        records[x.idx]=(basic,detail,x.snap,independent_results[x.idx])
    return records,pairs


def main():
    t=time.monotonic()
    plans,public,local,files=build()
    summary,detail,all_records,pairs={},{},{},[]
    for name,a in plans.items():
        records,matching=evaluate_plan(name,a,public,local,files)
        all_records.update(records)
        pairs.extend(matching)
        say(name,a['controller']['success'],a['controller']['blocked'],'time',round(time.monotonic()-t,1))
    lines=[]
    other=[]
    table=io.StringIO(newline='')
    writer=csv.writer(table,lineterminator='\n')
    writer.writerow('id model protocol group r28 event tape t_target proposals edit_after edits checkpoints'.split())
    for r in public:
        a=plans[r['tape']]
        for protocol in r['protocols']:
            key=r['id']+'/'+protocol
            basic,info,snaps,second=all_records[key]
            summary[key]=basic
            detail[key]=info
            for s in r['checkpoints']:
                lines.append(f'{snaps[s]}  {key}/{s}\n')
            for s in sorted(second):
                other.append('%s  %s/%d\n'%(second[s],key,s))
            cut,edits=r['changes'][0] if r['changes'] else ('',[])
            writer.writerow([r['id'],r['model'],protocol,basic['group'],basic['r28'],basic['event'],
                             r['tape'],a['target'] if basic['group']!='C' else '',
                             a['length'],cut,json.dumps(edits),json.dumps(r['checkpoints'])])
    ensure(lines==other and len(summary)==58 and len(pairs)==27,'final matrix')
    index=''.join(lines).encode()
    (ROOT/'frames.sha256').write_bytes(index)
    (ROOT/'cases.csv').write_bytes(table.getvalue().encode())
    totals={}
    for group in ('A','B','C','all'):
        runs=[row for row in summary.values() if group=='all' or row['group']==group]
        totals[group]=dict(runs=len(runs),**{k:sum(row[k] for row in runs) for k in
                  'actions success blocked order_descents retry_success flip_actions flipped_bits snapshots'.split()})
    (ROOT/'summary.json').write_bytes(dump(dict(conditions=len(public),totals=totals,runs=summary),2))
    report=dict(plans=plans,pairs=pairs,frames=len(lines),frames_sha256=sha(index),
                zip_sha256=sha(ARCHIVE.read_bytes()),members=sorted(files),zip_replay_equal=True,
                records=detail)
    (ROOT/'verification.json').write_bytes(dump(report,2))
    say(totals)
    say('archive',report['zip_sha256'],'frames',report['frames_sha256'])
    say('PASS: internal replay and registered checks, including the closed wait witness.')


if __name__=='__main__':
    main()

