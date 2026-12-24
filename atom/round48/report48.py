import sys
sys.dont_write_bytecode=True
if not __debug__:raise RuntimeError('No -O')
import json,hashlib,struct,zlib,base64,math
from pathlib import Path
from collections import Counter
from random import Random
from statistics import mean
from run48 import guard
root=Path(__file__).resolve().parent
def read(name):return json.loads((root/name).read_bytes())
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def archive_check(rows):
    # Reconstruct from the two independent compressed snapshots, including labels.
    seen=set()
    for a in rows:
        v=a['mirror']
        raw=lambda r,k:zlib.decompress(base64.b64decode(r[k],validate=True))
        w=raw(a,'state');q=raw(v,'state');m=raw(a,'tags');s=raw(a,'stamps')
        assert all((j^2)==k for j,k in zip(w,q)) and len(w)==len(q)==len(m)
        assert m==raw(v,'tags') and s==raw(v,'stamps')
        assert a['outputs']==v['outputs'][::-1] and a['b']==0 and v['b']==1
        assert all(a[k]==v[k] for k in ('position','T','K','Te','Ke','attempts','lineage','reason','proof_loss','first'))
        stamp=list(struct.unpack('<%di'%len(w),s))
        assert hashlib.sha256(str(stamp).encode()).hexdigest()==a['lineage']
        B=a['B'];retry=a['mode']=='retry'
        assert len(w)==(150 if retry else 14)*B*B
        assert a['seed']==(5800000000000 if retry else 4800000000000)+10**9*B+10000*a['ppm']+2*a['rep']
        assert a['seed'] not in seen;seen.update((a['seed'],a['seed']+1))
        if not retry:
            assert all(h==-1 or (v==7 and x==3*(h%2)) for h,v,x in zip(stamp,m,w))
            assert sum(a['outputs'])==a['epoch']-1
        assert a['attempts']==(a['T']-1)*len(w)+a['position']
        assert 0<=a['Ke']<=a['K'] and 1<=a['Te']<=a['T']<=a['H']
    assert len(rows)==3648 and len(seen)==7296

def verify_ci(rows,intervals):
    for item in intervals:
        seed=item['seed'];rng=Random(seed)
        bags=[]
        for B in (item['L'],item['R']):
            g=sorted((a for a in rows if a['mode']=='spatial' and a['ppm']==21000 and a['B']==B),key=lambda a:a['rep'])
            assert len(g)==(128 if B==18 else 512)
            bags.append([(a['Te'],a['Ke']) for a in g])
        xs=[];ys=[]
        for _ in range(50000):
            # choices with equal weights, separate implementation of the index loop
            left,right=(rng.choices(g,k=len(g)) for g in bags)
            lt,lk=zip(*left);rt,rk=zip(*right)
            xs.append(sum(rt)/len(rt)-sum(lt)/len(lt))
            ys.append(sum(rk)/len(rk)-sum(lk)/len(lk))
        lo,hi=item['indices']
        for values,key in [(xs,'Te'),(ys,'Ke')]:
            values.sort()
            assert item[key][1:]==[values[lo],values[hi]]

def report():
    fp=guard();data=read('results.json');assert data['freeze']==fp
    a=read('audit.json');m=read('mapping.json');rows=data['rows']
    summary=data['summary'];ci=summary['intervals'];g=summary['groups']
    assert len(g)==17 and len(ci)==3
    archive_check(rows);verify_ci(rows,ci)
    sandbox=Path('/Users/wang/Documents/agy_blind_sandbox/round48/AGY-blind.zip')
    assert sha(sandbox)==sha(root/'AGY-blind.zip')
    assert [p.name for p in sandbox.parent.iterdir()]==['AGY-blind.zip']
    assert Counter(x['group'] for x in m.values())=={i:32 for i in range(1,7)}
    lines=[]
    def put(s=''):lines.append(s)
    def table(header):
        put();put('|'+header+'|');put('|'+'---|'*(1+header.count('|')))
    def line(*args):put('|'+'|'.join(map(str,args))+'|')
    put('''# 《一个会记得的世界》阶段 9B-5 · R48 正式冻结报告

## 1　结论、故障范围与反例

**故障范围限定为独立物理位翻转与报缺席的永久整格擦除。** 随机矩阵只施加翻位，缺口与混合攻击另做确定性验收。结果针对反馈反相原语，不外推到通用电路、无限片或任意调度下的寿命均值。

### 1.1 未标记永久卡值仍有单点否决权

**槽 0 反例。** 将槽 0 固定在初字，保持在场且永不更新。其余槽逐列串行服务一次，B=6、10、14 分别只有 15、45、91 个槽改变。逐个检查所有可服务槽都已不能改变。首个截面少一条可动行，后方形成消失的楔形。即便公平续跑也无法再进展。若把未标记卡值算作一伤，联合保护立刻降为 1。规则没有加入超时、外部清扫或失联猜测。

### 1.2 正式裁决
''')
    passed=all(z[k][1]>0 for z in ci[:2] for k in ('Te','Ke'))
    assert passed==summary['passed']
    put('**主检验'+('通过。** 四个双侧 98.75% 区间的下限都严格为正。在冻结尺度和截止下，两个有证指标同步上升。' if passed else '未通过。** 至少一个校正区间下限未能严格超过零。'))
    put('主档均值依 B=6、10、14 排列。T证 为 '+'、'.join(str(next(t['Te'][0] for t in g if t['mode']=='spatial' and t['B']==B and t['ppm']==21000)) for B in (6,10,14))+' 窗，K证 为 '+'、'.join(str(next(t['Ke'][0] for t in g if t['mode']=='spatial' and t['B']==B and t['ppm']==21000)) for B in (6,10,14))+' 圈。所有结果均按预定截止计算。没有删掉零圈环境、追加样本或延长窗口。')
    put('''
三个主档均无右删失。实际有证圈总数分别为 3、194、1223，完成至少一圈的环境分别有 3、127、348 个。小尺寸的稀疏计数使尾部不确定性尤其值得留意，百分位区间是按预注册算法计算的有限样本近似。主档 1536 个环境中，1516 个以静止入口失多数为严格首因。此次改善主要体现在故障前能工作更久，首要风险仍然是静止端口失去严格多数。''')
    put('''
## 2　物理规则与计分边界

每格 14 个端口，固定 42 位。每端口物理字 q+2v+4e，q 为相位，v 为数据，e 为空位标记。初始全为 2b。将折返布线展开为 x=0..14B−1，行 y=0..B−1，槽 i=xB+y，位地址 3i+u。层 l、层内列 c 满足 x=lB+c。东行层的物理列为 c，西行层为 B−1−c，从首层东行逐层换向。折返只在同一物理侧连接，末层在西边接入首层。

|公理|实现与核对|
|---|---|
|零绝对坐标|父端口只取前一截面本行及相邻两行，横纵物理偏移至多一格。首层西侧缺入邻的局部接头反相。展开编号只服务于布线和观察。|
|零全局时钟|层方向是固定接线。动作有放回、逐槽原子写，无切相、广播或棋盘调度。窗只定义噪声和统计。|
|无尺寸上限|三字本地表 512 项。局部门不读 B、全局阈值、往返数或可达性。|
|零外部免费燃料|开边无环面，不重置、不补包、不钳位。所有 42B² 位每窗等 p 独立翻转。|

物理缺口删除同一格全部层，缺席父槽和 e=1 父槽均不参与。无父字时只把本端 e 置 1。父字分歧时不动作。全同则写共同字，首层入口异或 3。初态后没有外部请求。单次动作只写被选中端口。

### 2.1 事务与路径

西、东分别观察第 0、7 层入口列和 B² 整面。下游交付探针在 3、10 层入口，提前警戒在 5、12 层入口。入口及整面严格过半才合格，缺口不缩小分母。初始东端保持原字，西端先交付反相字，东端接收同字，西端再交付下一代才计一次往返。交付由真实下游多数触发。每批噪声后和每次相关字改变后依次判静止入口、静止整面、提前穿越、异字多数、交付探针。探针满足后先对源证锁存，再判交付入口和面，随后判探针、入口和整面证。首次事务失败终止运行，缺证只停止严格计数。

每槽离线维护三位掩码与路径代数。初始全有效、代 0，翻位删对应位证并撤整字证。真实一致写入即便同值也重驱动。依本行、上、下次序继承第一条可用证，反相处加一。无证或写空不获证。源端和目的端的入口列及面均要求正确代的严格多数，另要求交付探针至少一条有效本代路径。计分机只读物理结果。T、T证 取首次事务、首次事务或缺证的受限窗号。K、K证 取对应故障前的完成数。截止未发病单独计删失，末窗发病仍计故障。

### 2.2 在线可达性

每个尚未终止的随机状态用全体在场且同字的一个截面作构造性证书。固定它，逐列串行写完一圈即可反相，反复执行构成持续推进的公平后缀。批翻后及证书列受损时重查，未影响证书时沿用。若没有现成同字列，离线副本从两个起点模拟至多两圈寻找可到达同字列，失败立即抛错。证书只保证仍存在物理进展路径，不替代正确性或因果计分。旧对照用强字整列与每组至少 21 张同一合法字类票构造逐组重写后缀，非终态失去证书即中断。
''')
    put('本批主方案进入备用搜索 '+str(sum(t['fallback'] for t in g))+' 次，无未判明样本。')
    put('''
## 3　理论边界摘要

从统一初态计总伤 F，每次翻一物理位或永久删除一个整格计一伤。取 F<B/2，把历史中所有受伤物理位置在各层都标为可疑。至少 B−F 行未伤，称净行。标记只用于证明。每条净行始终有在场的同向父槽，只有一个可改变前沿，每次有效变化仅令该前沿前移一格。同向路径优先使净行的证随实际代数前进。

**进度差。** 记净行前移数 p。任意从净行出发的无伤有向路径都保持在场。每条边的目的变化次数不超过父变化次数加反相指示，因相邻两次改变间父必改变。令 g=x+14B(h−1)，h 为槽改变次数，则沿边 g 增量至多一。对相邻净行 A、C，距离 r、夹有 f 个可疑位置。若 A 快，对 X=p_C+r 至 p_A−1 的每条从 C 到 A 的逐列斜线，必有可疑位置，否则 g 逼迫 C 已完成事件 X−r。任意 2B 个连续终点中一个可疑位置至多命中两条斜线，因其横移步固定而布线每 2B 列折返两次。故差至多 r+2f。相加得全净行进度跨度 ≤B−1+2F<2B。

探针多数必有净行到达。它距本次交付面末列 2B+1，故所有净行已通过该面，形成真实同代多数。监视位比探针再远 2B，首条净行越过时所有净行已通过探针。相邻交付截面相隔 7B，换侧前源面仍静止，归纳排除跨代错拍。

**公平活性。** 若一条净行有界，则全部最终停止。删除可疑点后，从净行可达集合在下一截面的缺数 u′ ≤ max(0,u−1)+f′，其中 f′ 为下一列可疑点数。因非空纵向集合每步扩张至少一格。按 2B 周期求和，正反向各至多 2F 列不满，因 4F<2B，每周期至少一列双向全可达。正反路径可各限长 2B，从净行种子出发若一直未满，末端缺数至多 3F−2B<0。选一双向全列离所有停止前沿两侧各超过 2B，14B 的路长足够。两侧路径上的 g 不等式将全列夹成同一确定代。最后一伤后公平服务会把该字或空位逐列传遍全圈，净行不空，反相与停止矛盾。

故联合最小伤重下界为 ⌈B/2⌉。初始东端入口使半数数据翻转或删去相应物理格，静止入口失严格多数，达到此界。此界含平票，并非永久几何断路数、无限时间寿命指数或未标记卡值保护阶数。

## 4　冻结、抽样与推断
''')
    put('冻结清单 SHA-256 为 `'+fp+'`。启动和运行结束均校验 SPEC.md、core48.py、run48.py，统计脚本、规则、红队与种子均已纳入。盲包和报告另行生成，不参与选样。')
    put('''
主方案种子 4800000000000+10⁹B+10000·ppm+2r，旧组首项改为 5800000000000，r 自 0 递增。翻位几何间距取 floor(log1p(−U)/log1p(−p))，首个零基位置取该间距，后续加一再加新间距。动作种子加一，每次取 floor(U·端口数)。同环境两输入各自实跑。无噪 H=1300，其他 H=16384。老组 6 层每组 25 个双位字，21 票强读、17 票局部重试，保留旧分裂计分。结构对照与主方案面积、故障合同均不同。

每格按 r 升序，左右独立重抽。Python Random 每次先抽完左格再右格，各按本格环境数 n 有放回取 int(n·random())，两指标共用索引。固定 50000 次，差为大减小。四项主族 Bonferroni 双侧 98.75% 百分位，升序零基 312、49687。14→18 双侧 95% 零基 1249、48749，不入主族。另用独立的 Random.choices 实现复核全部区间。''')
    table('比较|种子|指标|均值差|区间下限|区间上限|范围')
    for z in ci:
        for key,label in [('Te','T证'),('Ke','K证')]:
            line(str(z['L'])+'→'+str(z['R']),z['seed'],label,*z[key],'主族' if z['R']<18 else '外推')
    put('''
## 5　主副表与外推

单位为独立环境。每个均值后括号为样本标准误 s/√n。零圈及删失分别按事务和路径口径排列，分子为环境数。所有表均为预定截止内的受限统计量。''')
    g=sorted(g,key=lambda z:(z['mode']!='spatial',-z['ppm'],z['B']))
    name=lambda t:('旧' if t['mode']=='retry' else '主' if t['ppm']==21000 and t['B']<18 else '外' if t['B']==18 and t['ppm'] else '净' if not t['ppm'] else '副')
    def label(t):return name(t)+' '+str(t['ppm'])+' / '+str(t['B'])
    def ratio(t,k):return '%d (%.2f%%)'%(t[k],100*t[k]/t['N'])
    table('组 ppm / B|环境|T|K|T证|K证|零圈|零圈证|删失|删失证')
    for t in g:
        line(label(t),t['N'],*['%.5f (%.5f)'%tuple(t[k]) for k in ('T','K','Te','Ke')],*[ratio(t,k) for k in ('zero','zero_e','censored','censored_e')])
    high=[label(t) for t in g if t['ppm'] and max(t['censored'],t['censored_e'])>.05*t['N']]
    put('\n右删失超过 5% 的有噪组为 '+('、'.join(high) or '无')+'。不作完整均值估计。')
    put('\n**外推单列。** B=18 相对 B=14 的两项区间'+('下限都为正。' if all(ci[-1][k][1]>0 for k in ('Te','Ke')) else '未能同时排除零及负值。')+'该组不改变主族裁决。')
    put('\n### 5.1 互斥首因')
    table('组 ppm / B|事务首因|严格首因')
    for t in g:
        line(label(t),*[' · '.join('%s × %d'%(k,v) for k,v in sorted(t[key].items())) for key in ('causes','strict')])
        assert sum(t['causes'].values())==sum(t['strict'].values())==t['N']
    put('''
H 为截至观察末未失败。static_edge、static_plane 为静止入口、静止面失多数。premature 为提前穿越，alien_marker 为异字多数。delivery_edge、delivery_plane 为到达后入口或面失多数。tag_source、tag_marker、tag_edge、tag_plane 分别为源、探针、目的入口、目的面缺证。split 为旧组合法字类少于 21 票。每列首因互斥，缺证后仍可观察后续事务故障。
''')
    lost=[r for r in rows if r['proof_loss']]
    put('全样本出现路径证据先失或先锁存的环境数为 '+str(len(lost))+'。以下按原始档案顺序最多列出前十个，完整记录见 results.json。')
    table('B|ppm|r|种子|缺证 [窗,位置,类型]|T / K|T证 / K证')
    for a0 in lost[:10]:line(a0['B'],a0['ppm'],a0['rep'],a0['seed'],a0['proof_loss'],str(a0['T'])+' / '+str(a0['K']),str(a0['Te'])+' / '+str(a0['Ke']))
    put('''
### 5.2 吞吐与真实资源成本

事务吞吐为 1000ΣK/ΣT，严格吞吐为 1000ΣK证/ΣT证。每圈位窗为物理位数乘 ΣT证 再除 ΣK证，动作预算同理。实际动作仅计至首个严格终点，批翻故障窗记零次动作。未完成任何有证圈时成本无定义。旧组按实际 300B² 位及 150B² 次动作折算，主方案为 42B² 位及 14B² 动作。''')
    table('组 ppm / B|总位数|动作/窗|圈/千窗|有证圈/千窗|位窗/有证圈|预算动作/有证圈|实际动作/有证圈')
    for t in g:
        line(label(t),t['bits'],t['actions'],*['—' if t[k] is None else '%.5f'%t[k] for k in ('throughput','strict_rate','bit_windows','action_budget','action_cost')])
    primary=[x for x in g if name(x)=='主']
    put('\n主档每千窗有证圈数依尺度依次为 '+'、'.join('%.5f'%x['strict_rate'] for x in primary)+'。一次计算的累计产出、瞬时推进速度和每圈成本是三种不同指标。主检验没有要求后两者改善。21000 ppm 下从 B=14 到 18，严格吞吐从 1.56138 降至 1.42411 圈/千窗，每个有证圈实际动作从约 176 万升至 318 万。外推组的受限累计收益伴随更高的资源代价。')
    put('''
## 6　确定性与红队账本

小图从统一初态枚举全部可达物理状态，每条边为改变物理字的单次动作。逐状态断言每行只有一个待变点。''')
    table('B|可达状态|变化边|吸收态')
    for u in a['small']:line(u['B'],u['states'],u['edges'],u['absorbing'])
    put('''
无伤相邻行进度差至多 1，只服务 w<B 行不能完成交付。贴边带第 x 列上界 max(0,w−x)，内带为 max(0,w−2x)。逐列实际触发达到该界后受限集合不再有变化。B=6、10、14 分别枚举 20、54、104 种带宽起点组合，均含双输入与预激发重放，全宽对照可推进。
''')
    table('B|缺口边长|全位置通过|另做乱序')
    for B,h in sorted(set((z[0],z[1]) for z in a['holes'])):
        subs=[z for z in a['holes'] if z[:2]==[B,h]]
        line(B,h,len(subs),sum(len(z)>5 for z in subs))
    put('''
固定序列均按原门一次只改一槽，四遍完成三次有证往返。另选四个位置有放回乱序至两圈，共 20 处。矩形缺口的额外解释是宽 w 高 h 的矩形在两次折返中最多挡住 2(w+h−1) 个斜线终点。若 h<B/2 且 2(w+h−1)<B+1，跨度仍小于 2B。只要最长无洞列段至少 2h+1，段内有列可向前后接到净行。B=14 时 3×3 也满足这一更细条件。
''')
    table('B|联合 d|静止数据翻位地址|整格缺席编号|去一伤恢复对数|槽 0 卡值变化槽数|初态不可重启伤重')
    for z,p in zip(a['attacks'],a['pressure']):
        line(z['B'],z['d'],z['bits'],z['cells'],sum(v[1]>=0 for v in z['drop']),z['stuck_extent'],p['deleted'])
    put('''
每种完整攻击均命中 static_edge。30 个去一伤环境全恢复到 K=K证=3。纯几何断路需至少 B 格，因 B 条直行路线不交，移走整条横坐标 B/2 的竖列达到此界。统一初态单批翻位、所有续跑都不能物理重启的最小重量另为 14B。在每截面 y=0 翻 v，令前两行永远互相否决，剩余部分只能形成有限楔形。若少一伤，至少一个截面原样，可串行驱动整圈。压力测试逐一删除每个伤并验证两圈。

伪造 x=5B 和 3B 的半数加一行双位脉冲分别命中 premature 和 delivery_edge，只翻 3B 同样行数的 q 命中 alien_marker。旧组 0x155 触发 20 对 5 分裂。三尺度各 48 个混合攻击共 144 对，含缺口和乱序触发，累计 d−1 伤，至少三次有证往返。双输入同态异史在 D 端前 d 个数据位连翻两次，禁止中途重写它们。两者物理终态相同，对照 K/K证 为 1/1，攻击为 1/0，第 3 窗动作 1 首次缺入口证。

## 7　复算与隔离

随机轨道 3648 对，共 7296 条。输入 b=0 存于 rows 元素，b=1 在 mirror。state、tags、stamps 均为 base64(zlib(bytes))，分别是逐槽字、有效位掩码和有符号小端 32 位代数。全体二次解压验证物理逐槽 XOR 2，掩码及路径代数完全相等，输出互换，首因、位置及双口径结果一致。随机快循环还与显式短带循环在四尺度和两输入逐字段交叉核验。

盲带分六类各 32 条，私下 mapping.json 保留输入及分组、终态和检查点定位。构造器从冻结主门取得参考摘要。verify_blind.py 不导入主引擎，只按压缩包输入另建拓扑、门、路径和事务状态，全部构造结束才打开私下摘要。包内只含 BLIND_SPEC.md、index.json、input.bin、CHECKSUMS.txt。校验文件只验输入。全局乱序，包内无私下映射、参考代码或预期输出。''')
    frames=(root/'frames.sha256').read_bytes().splitlines()
    assert len(frames)==sum(x['frames'] for x in m.values())
    put('\n本地独立回放 '+str(len(frames))+' 行零字节差异。外部盲审尚待回传。隔离目录只有 AGY-blind.zip，源与目标 SHA-256 均为 `'+sha(sandbox)+'`。')
    probes=read("sample_replay.json")
    assert len(probes)==8
    put("\n另将 21000 ppm、r=0 的四个尺度双输入按原始随机种子交给独立回放器，全长重建到各自终点。动作通过等权 choices 生成，双输入终态三数组、终止位置及事务计分相符。sample_replay.json 给出尺度、输入、种子、各自事务流摘要。")
    table("B|种子|终止位置 [窗,动作]|事务 T / K|严格 T / K")
    for B in (6,10,14,18):
        u,=[r for r in rows if r["B"]==B and r["ppm"]==21000 and r["rep"]==0 and r["mode"]=="spatial"]
        line(B,u["seed"],[u["T"],u["position"]],[u["T"],u["K"]],[u["Te"],u["Ke"]])
    put('''
### 7.1 复算命令

在归档副本目录中使用 Python 3.9+，不加优化选项。正式运行使用 Python 3.12。脚本不读取历史文件，结果顺序确定。不同运行库的压缩字节可能不同，复核可直接比较解压后的数组。以下命令先验现有归档，再按需从头重算。

```sh
shasum -a 256 -c SHA256SUMS.txt
shasum -a 256 -c FREEZE.sha256
python3.12 -B verify_blind.py
python3.12 -B run48.py stats
python3.12 -B replay_samples.py
python3.12 -B run48.py audit
python3.12 -B run48.py
python3.12 -B build_blind.py
```

默认盲包重建只写本地，显式 --deliver 才投递。report48.py 核验目标副本并重建报告。SHA256SUMS.txt 覆盖本目录全部文件，除清单自身。报告和最终清单的摘要在交付消息中另列以免自引用。
''')
    table('归档文件|SHA-256')
    for p in sorted(root.iterdir()):
        if p.name not in ('ROUND48_REPORT.md','SHA256SUMS.txt'):
            assert p.is_file() and not p.name.endswith('.part')
            line(p.name,'`'+sha(p)+'`')
    (root/'ROUND48_REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
    print('raw, CIs, archive and report OK')
if __name__=='__main__':report()
