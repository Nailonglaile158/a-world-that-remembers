from plots import *
def f(v):
    if isinstance(v,float):return ('%.6f'%v).rstrip('0').rstrip('.')
    return str(v)
def table(head,rows):
    out=['','| '+' | '.join(head)+' |','|'+'---|'*len(head)]
    for r in rows:
        assert len(r)==len(head)
        out.append('| '+' | '.join(map(f,r))+' |')
    return '\n'.join(out)+'\n'
def js(path):return json.loads((root/path).read_text())
def csvread(name):return list(csv.DictReader((root/name).open()))
def metric(ss):
    z=stat(ss)
    return f"{f(z['mu'])} · {f(z['Q']*100)}% · "+'/'.join(str(z[k]) for k in WHY[1:])+f" · {100*z['reject']:.3f}% · {1000*z['speed']:.3f}"
def both(gr,g,b,k,ps):return ' / '.join(f(stat(gr[g,b,k,t])['mu']) for t in ps)
def report():
    data=loadall();jobs,jg,gr=data
    export(data);plot(gr)
    z=zero();red=js('zero/red.json');pairs=js('zero/G4_pairs.json');rc=js('recount.json')
    zero_stats=[]
    for mode in dict.fromkeys(x['mode'] for x in z):
        a=[x for x in z if x['mode']==mode]
        zero_stats.append([mode,len(a),sum(x['services'] for x in a),min(x['active'] for x in a),sum(not x['active'] for x in a),
            sum(bool(x['cycle_bad']) for x in a),sum(x['period']!=6 for x in a),min(min(x['release']) for x in a),sum(bool(x['stale']) for x in a)])
    assert all(not x['bad'] and not x['cycle_bad'] and x['closed'] for x in z)
    assert all(x['gains']==([12]*6 if x['period']==6 else [0]*6) for x in z)
    assert all(x['counts']==[[28,28]]*3 and not x['bad'] and len(set(x['states']))==1 for x in red['cycles'])
    counts=[len(z),sum(x['services'] for x in z),sum(x['total'] for x in z)]
    out=[];add=out.append
    add("""# Round 53 · B3 独立交叉验证与极限压力测试

**建议立项验证 B3 的纠错读口表现，同时保留反例作为硬边界。** 探索性探底，不计入正式终审。若正式要求双卡仍无吸收、任意有限延迟绝无错序，当前 B3 已有反例，不能签字通过。

- 110k、宽 18 的 W5/H5，R 四口均 K=0。B3 的 64 个 d 端点全部到 25 圈，同板 64 个 m 端点全部以 order 停在 0 圈。跨过 5 倍慢带的是纠错观察下的整套系统。精确口没有跨过。
- S、E、W3、H3 百圈的 B3.d 为 128/128 满圈，未见 30–50 圈掉链。B3.m 在 S、E 也全满，W3、H3 则全部早停。百圈右截尾无法证明无限寿命。
- 请求的 135–200k 双 d 口在宽 18 全部封顶。因而单列额外 5330… 探索带。**按四宽均值未封顶，首选 400k；按所有端点均未封顶，只有 450k 同时严格递增，但首段增量极小。** 建议加 425k 作为中间压力对照。未找到既无任何封顶、又能让两个主口三段都有大幅增益的点。
- 零噪声 66 个手工布局和 8,192 个新偏斜调度无误。扩大到单双卡等压力题后，64 个双卡夹具吸收。另有 72 个定向红队布局出现抢发。不可将总体写成零失效。

## 1　代码与物理隔离

只读核对 ../round53_2b_smoke/src/atom.c 的 SHA-256 为 0ac082f6cf61f3f0722686826976543800f882c7b60ee7a3a7716f67293cbc8d。头文件默认 VERSION=1，生产与确定性检查均显式编译为 **-DVERSION=3**，包装层编译期断言。R 独立单元原样拼入 round50/r50_v3.py 的 3,797 字节前缀，散列 5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642。未导入另一架构员的工作池或结果。复用 Round 52 的布线、观察器、G3/G4 框架和原始投票复核思路，重新实现 B3 参照函数、采样驱动与统计。
""")
    add(table(['检查','代码事实及范围'],[
        ['绝对坐标为零','核接收旧字与按值 View，只有固定 NAND 接头类型。P/U 是前一列和前两列各 ±3，H 是本列 ±2。位置、宽度、锁表、种子与慢区均在外层。'],
        ['全局时钟为零','核不读 A、时刻、代数或全局相位。时钟与计数只驱动外部事件、停止和测量。'],
        ['规则内无尺寸上限','每槽 12 位。四宽逐针检查折返和共享物理格，最大切比雪夫半径 3、含自身最多 17 槽。驱动数组上界不是物理核输入。'],
        ['无免费燃料','y 开边界，蛇形展开首尾在同一西侧物理边接续。单翻均匀覆盖 12D 位，孔和 M 无免噪特权。题设永久锁位空翻空服务、不补抽。无外部重置。'],
        ['纯单槽','classify 只读值参数和常量表，无地址、持久缓存或其他槽写接口。包装器返回 Word 与外部原因码，唯一提交点 q→w[i]。独立门控对拍朴素、快路和参照，目标只能为空或 i。R 的多槽更新另列。']]))
    add(f"""8 个中心为 000、3D2、C33、FE1、CDC、F0E、0EF、33D。4096 原字与缺针哨兵经直接距离核对，距 0/1/2/球外计 8/96/528/3464。真实判决顺序先看边缘标记与交叉否决，再看无源 M、硬票特例、带孔全硬分歧和无孔全硬分界。全硬分界下多数反对票在物理针位上相邻时拒写。只有余下情形才以 4/3/2 求唯一最高分，至少两票，带 E/M 时还需一张距≤1 票。核与 d 观察器不共享投票状态。

独立噪声复算另编译 src/oracle.c 的直接距离实现，不链接 atom.c 和生产池。重放 S、W5、H5、200k、400k、450k 各自宽 18、r=0、输入 00 共 {sum(x['E'] for x in rc['rows']):,} 个事件，逐沿动作号、A/F、侧、目标、票数、原片、拒写数和 24 张终板全部相同。见 [recount.json](recount.json)。全量原片独立重计沿与停因，未对所有未发沿单独回放。

## 2　零噪声调度、闭环与攻击

[逐局证据](zero/cases.jsonl.gz) 含布局、种子、调度摘要、板摘要、活性、沿计数、闭环与错误。使用 R50 的 66 个手工布局、case 生成逻辑和 scheduled/RED 调度。改用 5330… 新带，因此不声称复刻历史 285,599,793 服务原序列。前八扫有行序、列偏移、held 延迟和抽漏，后八扫释放。iid 另用每轮 D 次有放回随机抽址。随后继续完整升序公平扫，至整板、上次多数、两侧 prev、源与侧序在相同扫边界重复。物理多数、m、d 分别查相位、数据与先后。IE 的软残码允许 d 与 m 不同步，仍校验各自沿。s 不作硬判。

共 {counts[0]:,} 局。前 16 扫 {counts[1]:,} 次活槽服务，含续扫共 **{counts[2]:,}** 次。原框架两组共 {sum(x['services'] for x in z[:8258]):,} 次。表中最小活性为第 16 扫后可净改的未锁槽数，最少释放沿取后八扫各对各尺的最小值。异字列记含同相异数据的局数，包括人为卡字本身。错沿统计不替代无推进判断。""")
    add(table('类别 局数 16扫服务 最小活性 吸收 错沿局 非六扫周期 最少释放沿 异字局'.split(),zero_stats))
    add(f"""10,050 局回到有进展的六扫周期，每周期物理、m、d 各对均新增 12 沿。余下 64 局为周期 1、零写、零新沿。均在 double 中，即各宽前 16 个相邻锁旧字设计。不能将 64/256 当作随机双卡失效率。单卡与双卡的同相异数据另重放核查，250 个残留票均在锁槽，健康槽为零。正常、局部初伤、固定洞、单卡、随机延迟、有放回与 IE 组均无吸收。IE 只测宽 18 的三孔加一固定旧非法整格。以上为有限夹具结论。

两槽交替检查覆盖 {pairs['topologies']} 类实际针型，P/U/H 有向出现数为 56,224 / 56,224 / 15,680。每类固定外邻，遍历双起手、15 字母的两槽初态、同字与分界背景及单外邻替换。{pairs['counts'][0]:,} 组、{pairs['counts'][1]:,} 步，另有 18 组局部向量衍生的 {pairs['D'][0]} 个双起手夹具。逐步核对反射、固定邻域幂等、新合法字的 P 来源与直接距离实现。全部最晚第 {pairs['counts'][3]} 步达到连续两次不改。两槽静止不等于全板静止。另跑三组周期攻击 × 镜像 × 正逆行序共 12 局，均 14 扫各对 28 沿，扫 2/8/14 状态一致。见 [两槽记录](zero/G4_pairs.json) 和 [红队记录](zero/red.json)。

### 可复现反例

1. **双卡吸收。** 宽 6、全 000、槽 0 和 1 锁 000。只需依次服务零基槽 2、3、4、5、10、11 即进入活动数 0，后续公平更新无法恢复。首列形成 O O N N N N，下一列仅末两槽推进，O=000、N=0EF。紧邻的两张异议票挡住后续波前。6 次中的所有 63 个真子序列均未吸收。相同初态和升序八扫下，去任一锁恢复；穷举 504×8 种单槽合法卡字也全部保有活性。见 [最小见证](zero/minimal.json) 与 [去伤对照](zero/stuck.json)。最小性限定于上述初态、动作删减与单卡检查。
2. **移动孔与延迟抢发。** 宽 14、全 000，西侧全层孔为 0、1、2、3、4、6，首扫延后第 0 列 y=12。原升序活服务 1,337 次后 P2 侧 1 抢发。先枚举该孔和延迟集合的子集，再删减动作，得到 [809 动作见证](zero/order_min.json)。最后槽 1379，侧 1 的 N 得 8/14，物理、m、d 同报 order。文件含原前缀、缩减后动作、首错前后板和原片。删除任一单动作不能保留同类首错，未证明跨所有调度全局最短。有限坏前缀后可接无限公平扫，不能回改首错。
3. 历史形状 [14 延后 13](zero/cone14.json) 和 [18 延后 17](zero/cone18.json) 同样失守。以下为全硬延后和移孔红队的独立搜索计数，含同类布局，不能与随机组相加估算概率。小宽搜索更密，大宽仅枚举结构化子集。""")
    add(table('宽 纯硬布局 错序 带孔布局 错序'.split(),[[b,h['hard'],h.get('bad_hard',0),h['with_hole'],h.get('bad_hole',0)] for b,h in red['probes']]))


    add("""## 3　同带工况与计量

每点四环境，每环境四输入、六口，同一环境内部非独立。噪声种子 5330000000000 + 10⁷g + 10000B + 10r，r=0…3。g=0…5 依次是 S、E、W3、H3、W5、H5；6…10 为 135、150、165、180、200k。补扫 g=11+(p千ppm−205)/5。零噪声偏斜、手工与扩展调度分别从 533020、533021、533030… 分段，未用历史竞争带。R/B3 每作业独立清零，同一输入共同前缀逐动作比时刻、计数、地址和流状态。K=25 或 100，首错即停，不回改。1024D 无正确沿超时，65536D 为安全停。D=14B²。

S 与故障题 110k，均匀噪声为每位 p、服务总率 D。E 依旧抽旧非法格和码并跳过它们，另取三格全层锁孔。W 为西列，H 为西列与上下边行并集，慢区权重 1/s 后按整板均值归一。R/B3 各用自身码本，m 严格精确，d 分别为控制位合规的八数据位半径二与全字半径二，观察不反馈。两臂均按同一目标字严格过半。读口强弱差异是系统比较的一部分。

下列完整对照每格为 **均 K · 满圈率 · order/tie/data/KCAP/timeout/H_safe 计数 · 拒写率 · 速度**。拒写率为各口到自身首停的 HOLD 总数 / 未锁服务总数。R 另用只读诊断路径区分拒绝和同值，B3 以规则分支判定。速度为 1000D×ΣK/ΣA，单位每千次全板等效服务的得圈数，含启动和失败暴露。首停前暴露不同会影响两项比率。[六口表](means.csv) 同列无净写率，[配对差](paired.csv) 含四环境各自均差，[端点表](endpoints.csv) 含实际计数、秒数和终板散列。

### 110k 慢带及百圈""")
    def compare(keys):
        return table(['条件','宽','口','R','B3'],[[COND[g],b,PORT[t],*[metric(gr[g,b,k,t]) for k in range(2)]] for g,b in keys for t in range(2,6)])
    add(compare([(g,18) for g in (4,5,0,1,2,3)]))
    add("""### 百圈真实成本和分段速度

每行只统计真正打满的端点，事件数和墙时均为从该对作业开始到该端点截止的均值。R 与 B3 在同一个工作进程中交错推进，端点同时共享大量动作，**秒数不能相加**。完整极值见 [long.csv](long.csv)，每作业成本见 [cost.csv](cost.csv)。""")
    add(table('题 臂 口 满圈数/16 平均事件 平均配对经过秒'.split(),[[r['case'],r['arm'],r['port'],r['completed'],
                    *[round(float(r[k]),3) if r[k]!='NA' else '—' for k in ('E_mean','pair_s_mean')]] for r in csvread('long.csv')]))
    add("""按完成各段的幸存端点，计算两条正确侧 0 沿之间的服务差，除以 25D。每格为一圈所需全板等效服务数，越小越快。B3.d 各段均为 16 板，无幸存者流失。其他组见 [segments.csv](segments.csv)。""")
    seg=csvread('segments.csv')
    add(table('条件 口 1–25 26–50 51–75 76–100'.split(),[[c,p,*[round(float(r['services_per_D_per_K']),3) for r in seg if r['case']==c and r['arm']=='B3' and r['port']==p]] for c in COND[:4] for p in PORT[4:]]))
    add("""B3.d 的四段用时没有出现与 30–50 圈相伴的持续大幅减速。W3、H3 的 B3.m 共 64 个端点则全部以 order 首停。不能把 d 的整齐满圈写成原始精确多数始终稳健，也不能排除更稀有或更晚失效。

## 4　高压相图与选点

![B3 均匀噪声扫描](pressure.svg)

请求网格按 180k 宽 18 任一 d 口 K>0 即加测 200k 的规则执行。结果 200k 四宽四口均打满。为寻找有辨别力的试题，看到原网格后另立 [补扫规则](extension/lock.json)，使用与主网格不同的 5330… 环境。先测 225 到 400k、步长 25k，400k 仍有正圈，再补至 600k。以宽 18 两 d 口合并均值首次≤18 的粗点 425k 为中心，在 ±25k 以 5k 加密，去重。扩展全是探索数据，不能把筛选后的点当作确认性重复。图中折线只连观测点。

均值判据为双 d 口各自满足 μ₆<μ₁₀<μ₁₄<μ₁₈<25，按六个相邻差的最小值从高到低，平手取低 p。更严格一列要求 128 个端点中无人达到 25。下表每宽均为 P2d / P3d，末列依次为均值判据 / 无任一封顶判据。""")
    rk=rank(gr)
    add(table('ppm 宽6 宽10 宽14 宽18 最小差 满圈数 判据'.split(),[[x['p'],*[both(gr,x['g'],b,1,(4,5)) for b in widths],x['gap'],x['caps'],
        ('是' if x['valid'] else '否')+'/'+('是' if x['strict'] else '否')] for x in rk]))
    add("""400k 的最小增益为 2.375 圈，但有 34/128 个满圈，其中宽 18 为 26/32。425k 仅 9/128 个满圈，宽 18 有明显判别空间。450k 两口均无满圈，P3d 宽 10 仅比宽 6 多一个端点圈数，当前不能承诺复现。400k 的宽 6 同样触底。宽 18 在 415k 与 435k 回升，说明小样本曲线不单调。450k 后持续低产，600k 全零。这里定位的是有限时间、有限尺寸的试题区间，不是渐近临界阈值。两 m 口未展现同等的严格尺度特征。

### 原网格四宽全表""")
    add(compare([(g,b) for g in range(6,11) for b in widths]))
    add("""## 5　正式预注册建议与算力

1. 建议把 400k 定为均值尺度反转主试题，425k 为固定过渡点。若正式要求零端点封顶，主试题改取 450k 并承认低功效，须在看新数据前二选一。450k 的宽 6→10 不能以摸底点值替代新带置信下限。
2. 预先把宽度差、对 R 的同带差和 m/d 分开报告。每环境先合并四输入，共带比较在环境内配对；不同宽度分别重抽环境。以两个 d 口、三段差为一个联合判别族，不以最强一段替代最弱一段。K 上限是右截尾，另报每圈风险和满圈率。S/E 百圈做守成，W3/H3 百圈考慢性失速，W5/H5 固定 25 圈考极端读口分离。绝不要求精确口和纠错口混合计胜。
3. 保留移动孔、邻接双卡两条反例，并单列正常域和攻击域。若要求修补反例，另立物理版本重新验收，不在本次 B3 上静默改票。正式确认另分配新种子，负控与其他必考模块应单独计费，当前成本仅涵盖表内建议题单。
""")
    times=[]
    for folder in ['data','extension']:
        m=js(folder+'/manifest.json')
        v=[j for j in jobs if (j.c<=10)==(folder=='data')];ev=sum(j.sig[0] for j in v)
        times.append([folder,len(v)//2,len(v),24*len(v),ev,round(m['seconds'],3),round(ev/m['seconds']/1e4,2),sum(x['bytes'] for x in m['files'])])
    add(table('池 环境 作业 端点 环境事件 秒 万事件/秒 片字节'.split(),times))
    budget_info=budget(jg);v=budget_info['v']
    add(f"""Apple M4，8 个常驻 C99 进程，按块调度，每作业 memset 清零。编译参数 {' '.join(flags)}，Python 3.9.6。共 {len(jobs)} 作业、{24*len(jobs):,} 端点，0 缺轨、0 共带失配、0 H_safe。两池墙时含启动与分片校验，可能与确定性审计并行。零噪声主压测 {js('zero/timing.json')['seconds']:.2f} 秒，G4 局部检查 {pairs['seconds']:.2f} 秒，定向攻击 {red['seconds']:.2f} 秒。只计运行，不含代码开发。

下表 n 是每宽全新独立环境数，每环境各跑 R 与 B3 一作业。按每条件每宽两臂实测作业平均 E 之和乘 n，再放大 25%，池速取两次实测与 3000 万事件/秒中的最小值。各作业以六口最晚截止计一次。另留 30 分钟给门控、归档、统计和复核。未计外部盲审。""")
    add(table('题 宽 n 单环境两臂百万事件 预留后池秒'.split(),[[r['c'],r['b'],r['n'],round((r['per_R']+r['per_B3'])/1e6,3),round(r['pool_s'],2)] for r in budget_info['rows']]))
    add(f"""合计 {budget_info['jobs']} 作业，按 {v/1e4:.0f} 万事件/秒得池时 {(budget_info['total']-1800)/60:.2f} 分钟，**累计预测 {budget_info['total']/60:.2f} 分钟**，离 120 分钟有 {120-budget_info['total']/60:.2f} 分钟余量。原片按单元均值约 {budget_info['raw']/2**20:.1f} MiB，按每作业 1 MiB 驱动上限另留 {budget_info['jobs']} MiB。按相同膨胀后的事件量，池速若低于 {(budget_info['total']-1800)*v/5400/1e4:.1f} 万事件/秒就会超时。小样本的实际停时、并发争用与新增模块均可改变成本。建议预设检查点并在预算不足时整批暂停。详见 [预算](budget.json)。

## 附录　额外探索带四口全表

列定义同第 3 节。原片、复算与校验入口见 [交接](NEXT_FOR_GEMINI.md)。""")
    add(compare([(x['g'],b) for x in rk if x['g']>=11 for b in widths]))
    save('STRESS_REPORT.md','\n\n'.join(out)+'\n')
if __name__=='__main__':report()
