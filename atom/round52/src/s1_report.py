"""Generate report from sealed evidence. No simulation."""
from s1_review import *
def dump(name,x):(P/name).write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def budget(jobs,costs,elapsed):
    m=jread('manifest.json')
    a=sum(map(e4,jobs));e=sum(j.sig[0] for j in jobs)
    b4=sum(r[-2] for r in costs[1:]);b6=sum(r[-1] for r in costs[1:])
    n=sum(r[10] for r in costs[1:]);ev=sum(r[11] for r in costs[1:])
    v=e/m['seconds'];tau=(e-a)/a
    used=dict(Gate1=json.loads((ROOT/'gate1/manifest.json').read_text())['elapsed'],
       preflight=jread('preflight.json')['seconds'],pool=m['seconds'],seal=jread('validation.json')['audit_seconds'],
       witness=jread('witness.json')['elapsed'],analysis=elapsed,extra_allowance=120)
    charge=sum(used.values())
    est=ev/min(v,30e6)
    return dict(E4=a,E6=e,board4=b4,board6=b6,tau=tau,board_tau=b6/b4-1,speed=v,charged=used,consumed=charge,
        reserve=600,total=est+charge+600,pool2=est,events2=ev,n2=n,bytes2=sum(r[13] for r in costs[1:]),
        bytes1=sum(j.size for j in jobs),planning_minutes=25+105968*(1+tau)/(60*v/1e6))
def fmt(v):return ('%.6f'%v).rstrip('0').rstrip('.') if isinstance(v,float) else str(v)
def yn(a):return '是' if a else '否'
def pack(x):
    s=stats(x)
    return f'{fmt(s[2])} · {fmt(100*s[3])}% · '+ '/'.join(str(v) for v in s[5:10])
def report(jobs,ports,meters,costs,diag,d,z):
    text=[]
    def say(s=''):text.append(s)
    def table(header,rows):
        say();say('| '+' | '.join(header)+' |');say('|'+'---|'*len(header))
        for row in rows:
            assert len(row)==len(header),(row,header)
            say('| '+' | '.join(map(fmt,row))+' |')
        say()
    p=jread('preflight.json');m=jread('manifest.json')
    say("""# Round 52 闸门 2 · Stage 1 摸底报告

**FAIL，依 FINAL §5.3 止于摸底。** 工程交付完整。B 臂 NegB 在同一宽 6 环境出现 2 个 d 口阳性，已独立构成否决。正例的 12 个筛选项也全部未通过。没有执行 Stage 2，没有制作 AGY #38 盲包。

## 1　证据范围与运行次序

仅 t=1。R、B 各 128 作业，B_noU 仅四题各 4 作业。92 个独立基础种子、552 个流入口，共 272 作业、1,088 板、6,528 端点。四输入与同板读口不能充作独立重复。没有改码、改门、补抽、换题或合并历史样本。

- FINAL SHA-256 为 a96b9dc98dc9463d966af3645e262b43ab702418ce203a87dcbbdd34e73b6ac2。逐项验证闸门 1 清单。R 在独立编译单元直接拼接 R50 的 3,797 字节前缀，SHA-256 为 5f3ec12add63e8529202bf700af3f1724b3c214cef27aaf907bdf864f6b03642。B 与 B_noU 直接调用封存的 atom.c，分类只读同一服务前截面。""")
    say(f"""- {p['hardware'].replace(chr(10),' / ')}{p['compiler'].splitlines()[0]}，Python {p['python'].split()[0]}。编译固定为 {' '.join(p['flags'])}。8 个常驻进程，每作业 memset。跨臂各持独立 JobState，锁格不补抽。直通负控只看正对父，首接头保留完整规则。
- 同一生产池先对拍闸门 1 的 R32 共 768 个端点，覆盖 {sum(h['events'] for w in p['workers'] for h in w['R']):,} 个环境事件。种子、A/F、突发、九位时钟、K、停因、逐沿与原片、终板全同。G3 抽样 8 局共 {sum(w['G']['services'] for w in p['workers']):,} 次服务，调度前缀、物理多数和 m/d/s 沿及终板逐一一致。样本键、进程、构建摘要见 [preflight.json](stage1/preflight.json)。首次试编遇到 getw 与系统函数同名，改用 slot_word，额外历史预演通过。
- 原片先全部落盘，再由独立 Python 译码器重数原片、计分、检查终板及锁址、流状态和机制守恒。之后写入并自验 [原始封条](stage1/raw.sha256)，SHA-256 为 {digest(P/'raw.sha256')}，最后才汇总解盲。负控阳性属于实验判决，封条仅表明产物完整。
- 缺轨 0，H_safe 0。92 组映射前及 512 组同工况同输入的共同前缀失配均为 0。运行中每动作核对时钟、类型、A/F、突发、目标、各流状态。服务先比高 53 位，同工况再比 Walker 后地址。每板留最早同输入六口全停截面，工况组另留首作业全停截面。滚动摘要仅辅助诊断，文件及每作业另用 SHA-256。未发沿的完整性仅在独立回放子集核实。
""")
    table(['原片','作业','端点','字节','SHA-256'],[[x['file'],x['jobs'],x['endpoints'],x['bytes'],x['sha256']] for x in m['shards']])
    say(f"最大单作业 {max(j.size for j in jobs):,} 字节。片内键、偏移、长度及逐包哈希见 [manifest.json](stage1/manifest.json)。每片至多 80 作业，原始负载低于 56 MiB，含索引仍低于 64 MiB。")
    say("""
## 2　阴性否决与固定证据

每臂 m、d 各 256 个硬判端点，合计 512。R 为 0/512，B 为 2/512，其中 B.d 为 2/256。下表单沿指终止时仅记录一条沿，包含首沿即错。全体首停与所有孤立沿见 [negatives.csv](stage1/negatives.csv)，另含 s 诊断。""")
    rows=[]
    for key,n in sorted(d['hard'].items()):
        arm,c,t=key.split('/')
        ss=[s for width in (6,10,14,18) for pair in ['P2','P3'] for s in ports[arm,c,width,'all',pair+t]]
        rows.append([arm,c,t,n,sum(s.K>0 for s in ss),d['single_edges'][key],d['edges'][key],*[sum(s.why==why for s in ss) for why in WHY[1:6]]])
    table('臂 负控 尺 n 阳性 单沿 总沿 order tie data KCAP timeout'.split(),rows)
    say("""两例均为 B / NegB / 宽 6 / r=1 / seed 5221060060010。输入 01 的 P3d 在第 3、5 沿得圈，末沿 data，K=2。输入 10 的 P2d 在第 3 沿得圈，末沿 order，K=1。两条轨迹共用环境，不能当成两份独立证据。以下每行均达 4/6，末沿仍按首错停。票列为同一目标的 0、1、2 位距离分票。""")
    rows=[]
    for x in d['violations']:
        j=next(j for j in jobs if j.seed==x['seed'] and j.arm==x['arm'] and j.cond==x['cond'])
        s=j.boards[int(x['inp'],2)].scores[PORT.index(x['port'])]
        for ix,e in enumerate(s.events):
            rows.append([x['inp'],x['port'],ix+1,*e[:5],format(e[9],'02b'),f'{e[12]}/{e[14]}/{e[15]}',e[-1][:2*j.b].hex()])
    table('输入 口 沿 E A F 侧 相 数据 分票 小端原片'.split(),rows)
    say("""独立见证回放仅重数已封存的 4 个截止前缀，未新增样本。使用闸门 1 的朴素 oracle.c、直接 Hamming 计算、独立抽址和重数，未链接生产池。两条阳性及宽 18 S、r=0、输入 00 的 B 与 B_noU 两个 P2d 端点均逐沿、A/F、原片和终板一致，后两者还核对了拒写和标记分支。详见 [witness.json](stage1/witness.json)。不能由样本推断总体概率恒定。

## 3　筛选逐项判定

均值等权平均四环境中各自的四输入。差值为 B.d−R.d，同带配对。S/X 依次要求宽 18 均 K≥12、差≥−6、宽 18 严格高于宽 6，其余四题要求各口至少一个 K>0。""")
    table('工况 口 B18 R18 差 B6 达12 差达标 严格上升 阳性数/16 通过'.split(),
        [[x['cond'],x['port'],x['B18'],x['R18'],x['dK'],x.get('B6','—'),*[yn(x[h]) if h in x else '—' for h in ('level','contrast','increase')],x['positive'],yn(x['passed'])] for x in d['screening']])
    say("""B 的 96 个非阴性正式作业中，384 板的 m 和 d 四口合计 1,536 个端点全部 K=0。宽 18 的 S 和 X 各 16 板，P2d 均只有一条沿，P3d 均无沿。无足够的跨段推进来完成第一圈。四宽全零不能解读为守成或反转。以下数据仅作摸底，不检验终审非劣、优效或渐近尺度律。

## 4　全工况端点表

每格为 **均 K · 满圈率 · order/tie/data/KCAP/timeout 计数**，每格 16 端点，H_safe 全零。W 表示西列，H 表示 H2 边带，末位表示倍率。135k、150k 为均匀高压。s 只作投影诊断。[六口汇总](stage1/means.csv) 含逐输入细表、至少一圈率、停因比例、首沿等待或右删失服务数与删失数量。[同带差值](stage1/comparison.csv) 单列 m、d 和交互。""")
    for arm in ARM:
        say('### '+arm)
        keys=list(dict.fromkeys((j.cond,j.b) for j in jobs if j.arm==arm))
        table(['工况','宽',*PORT[2:]],[[c,b,*[pack(ports[arm,c,b,'all',t]) for t in PORT[2:]]] for c,b in keys])
    say('### 5 倍慢带的绝对读数')
    table(['臂','条件','口','均 K','严格大于 1','至少一圈率'],[[a,c,t,fmt(s[2]),yn(s[2]>1),fmt(s[4])] for a in ARM[:2] for c in ('W5','H5') for t in PORT[2:] for s in [stats(ports[a,c,18,'all',t])]])
    say("上表仅列样本读数。R 的满圈天花板和 B 的全零地板都限制比较，5 倍不作优效宣称。")


    say("""
## 5　M 机制与消融

full 为单板在场直到六口全停，common 为同工况同输入的各臂最早六口全停，两套次数分别汇总，不能相加。负控另列，避免正对父复制 M 的计数混入主规则。下表最大值类取逐槽最大，其他项求和。每板两前缀分别做守恒核查。""")
    vs={}
    for label,k,neg in [('B 非阴性',1,False),('B 阴性',1,True),('B_noU',2,False)]:
        for scope in ('full','common'):
            vs[label+' '+scope]=extended(total(getattr(q,scope).v for j in jobs if j.k==k and (j.c in (8,9))==neg for q in j.boards))
    table(['计数','率分母',*vs],[[key,denom(key) or '—',*[v[key] for v in vs.values()]] for key in next(iter(vs.values()))])
    say("""AOK 是有效服务，LOCKED 是锁子空服务。EDGE_L/R 按偏移负/正，LEFT/RIGHT_OLD 是同值命中，LOCK/MIX/NO 为四处 E 证据全锁、部分锁、无锁。EMPTY 为无源。C1/C2 为各自独占，C12 为重叠，BYPASS 为跳过②后可 SET 合法字的次数。NEG_IN/OLD 是直通负控的 M 新增/保持，NACT 是负控直通有效服务，其中 NM/NF 分别为正父 M/E。PHY 记录物理多数变更计数。

MCLEAR 为 M 经服务转 L，MKEEP 为保持，MVIS 为有效服务前遇 M。FLIP 与 X 的 IN/OUT 区分单翻与整次突发的净出入，NOISE/XNOISE 为有效单翻和突发实际触及的不同未锁槽机会数。MSINGLE、ESINGLE、MX、EX 是各自旧字的机会。单翻 M2E、E2M 在运行时均断言异或为 0x010。XM2E、XE2M 另列。计数器没有把 X 拆为顺序单翻。REJECT 为 HOLD，SAME 为无净改服务，MAXM 为连续 M 暴露，MSPAN 是已退出 M 的最大服务时长，MCOL/MBRD 是单列/整板全 M 见证次数。PEAK 为单板最大同时 M 数。

born = EDGE_NEW + EMPTY_NEW + NEG_IN + FLIP_IN + X_IN，lost = MCLEAR + FLIP_OUT + X_OUT。B 与 B_noU 共 576 板、1,152 个计量截面，全部 FIN−INIT−born+lost=0。完整在场最后终板另由字节重数 M。分子、分母与每百万率见 [rates.csv.gz](stage1/rates.csv.gz)，分母为零记 NA。逐环境输入见 [mechanisms.csv](stage1/mechanisms.csv)，逐工况见 [mechanism_groups.csv](stage1/mechanism_groups.csv)。

### 同带诊断

以下各题均为宽 18、四环境、每环境四板。差值按 B−B_noU。共同前缀下每个环境的两个 d 口及两个 m 口均 K 差、满圈差、首停变化、暴露和最长拒写差均为零。下表次数为 B 在两臂外加 R 共同截止时的计数。""")
    rows=[]
    for c in ('S','E','W3','H3'):
        a=extended(total(meters['B',c,18,'common']))
        rows.append([c,a['AOK'],a['EDGE'],a['EMPTY'],a['C1'],a['C2'],a['C12'],a['BYPASS'],a['M2E'],a['MVIS'],a['MAXREJ'],100*a['REJECT']/a['AOK']])
    table('条件 有效服务 边缘 无源 仅一 仅二 双真 可写 M→E M暴露 最长拒写 拒写%'.split(),rows)
    same=[0]*6;rows=[]
    for c in (0,2,4,5):
        js=[j for j in jobs if j.k==1 and j.c==c and j.b==18]
        hs=[j for j in jobs if j.k==2 and j.c==c and j.b==18]
        for j,h in zip(js,hs):
            assert j.seed==h.seed
            for q,r in zip(j.boards,h.boards):
                for k,(s,t) in enumerate(zip(q.scores,r.scores)):same[k]+=vars(s)==vars(t)
                for scope in ('common','full'):
                    assert all(getattr(q,scope).v[y]==getattr(r,scope).v[y] for y in MKEY if y not in ('C1','C2','C12'))
        v=extended(total(meters['B',COND[c],18,'full']))
        rows.append([COND[c],v['C_union'],v['BYPASS'],v['FLIP_IN'],v['M2E'],v['E2M'],v['MAXM'],v['MAXREJ'],v['MAXSAME'],100*v['REJECT']/v['AOK']])
    table('条件 全程C并集 可写 单翻造M M→E E→M 最长M 最长拒写 最长无净改 拒写%'.split(),rows)
    assert same==[64]*6
    say("""[逐环境消融表](stage1/diagnostic.csv) 按 m、d 口分列。64 对板的全部 384 对端点，含沿、停点、终板和时窗，逐项相同。四题全程共 38 次交叉否决。逐次在原截面跳过否决，可写合法目标的次数为 0。边缘和无源 M 均未命中。B_noU 仍会经噪声形成 M，且保留无源判断，所以此消融不能检验完全删除 M 字的反事实。就这四题，U/H、边缘标记和交叉否决合在一起没有观测到净收益或净损失。不能外推为所有工况均无影响。""")
    # Output descriptive terminal counts from actual endpoint bytes, not inferred from the vote threshold.
    rows=[]
    for a in ('R','B','B_noU'):
        for c in ('S','X','E','W3','H3'):
            ss=ports.get((a,c,18,'all','P2d'))
            if not ss:continue
            counts=Counter(TABLE[a!='R'][w] for s in ss for w in struct.unpack('<4536H',s.raw))
            n=4536*len(ss)
            rows.append([a,c,n,100*sum(v for k,v in counts.items() if k and not k[1])/n,100*(n-counts[None])/n,sum(s.n==0 for s in ss)])
    say("""
### 事后描述性检查，不参与判决

逐板重读 P2d 截止的全板字节。分母包含锁格，末态时刻可不同。球内指任意合法中心，不能等同目标字正确率。""")
    table('臂 条件 槽数 精确% 球内% 无首沿板'.split(),rows)
    say("""宽 18 的 B 在 S 上拒写约 97.7%，P2d 截止终板的精确和球内占比接近均匀 12 位串的 8/4096 与 632/4096。结合 P2d 有启动沿而 P3d 没有发沿、B_noU 同样失效，更值得查的是纯 P 在活父精确票稀薄后是否丧失刷新能力。末态与累计计数不能确定最早因果顺序，也不能证明全板已独立均匀随机化或进入吸收态。下一版宜预先锁定分层硬票、软票、HOLD 分支与前沿推进量的时序观测。保留本轮失败记录，不在本带回调规则或放宽负控。
""")
    say(f"""## 6　实测耗时与终审预算

[成本明细](stage1/costs.csv) 按臂、条件、宽列 E₄、E₆、τ、字节、基础下限与预测量。[共带执行块](stage1/blocks.csv) 保存 92 个分组的进程号索引、实测墙时、事件数和字节。同一进程交错执行配对作业，不能把共带耗时重复计给每个臂。at_v_seconds 只表示按全池速折算的份额。

- 同池预检 {p['seconds']:.3f} 秒，生产含写盘、分片校验 {m['seconds']:.3f} 秒，原始有效负载 {z['bytes1']:,} 字节。初次封前复核 {z['charged']['seal']:.3f} 秒，四端点见证回放含编译 {z['charged']['witness']:.3f} 秒。按工作量除实际并行墙时，六口池速 v={z['speed']/1e4:.3f} 万环境事件/秒。没有把四输入算四次。
- 作业按最晚停板计一次，E₄={z['E4']:,}，E₆={z['E6']:,}，τ={100*z['tau']:.6f}%。另按同板分别取 s+m 最晚、六口最晚后再加总，ΣE₄={z['board4']:,}，ΣE₆={z['board6']:,}，板级 τ={100*z['board_tau']:.6f}%。作业口径代入初始公式 25+105968(1+τ)/(60v)，v 用百万/秒，得 {z['planning_minutes']:.3f} 分钟。这只是初始模型更新。
- 正式预算逐单元取 max(摸底平均 E₆, 基础×1.25)，乘各自 n₂ 后共 {z['n2']} 作业、{z['events2']:,.0f} 事件，不再乘尾段因子。速度封顶 min(v,3000 万/秒)，终审池时 {z['pool2']:.3f} 秒，即 {z['pool2']/60:.3f} 分钟。同单元样本平均写盘推算 {z['bytes2']:,.0f} 字节，原片上界 1770 MiB，另留索引和分析空间。
- [预算账](stage1/budget.json) 保守计入闸门 1 清单墙时 {z['charged']['Gate1']:.2f} 秒（含其开发与重试）、本次同池预检、生产、封前检查、见证及复核制表 {z['charged']['analysis']:.3f} 秒，另为预演、试编与重复检查加计 120 秒。已耗计费合计 {z['consumed']:.3f} 秒，再留 600 秒非池开销，累计预测 **{z['total']/60:.3f} 分钟，{'满足' if z['total']<=7200 else '超出'} 120 分钟预算**，余 {120-z['total']/60:.3f} 分钟。未另计本轮代码开发和人工审核。四环境均值与大量早停使预测存在不确定性，预算通过不能豁免两项实证失败。

## 7　复算入口与数据字典

- 在 round52 运行 python3 -B src/s1_review.py --tables。只读重编所有统计表到内存，核对判决和清单。返回成功表示复现 FAIL。底层 verify_stage1.py 单独直接执行时会因阳性断言非零退出，这是有意保留的硬门。
- src/s1_format.py 的 parse 是定长字段与变长沿解析定义。按 manifest 索引读小端包。每板依次 s、m、d，各自 P2 后 P3。每沿保存 E/A/F、侧相、两组票与数据、动作 0/1/4、目标、精确及球内票和距离 1/2 票、最多 18 槽原片。终板存 14B² 个小端 uint16。见 endpoints.csv、edges.csv.gz、prefixes.csv 和 injury.csv，伤字同时记旧原字与新球归属。
- cells.csv.gz、regions.csv 保存逐格、G/非 G 和全板尝试 a/f、10⁶ f/(12a)、含首尾的最大无自身服务间隔、M 占用和最长拒写等。R 不适用 M 机制，零填充无物理含义。histograms.csv.gz 的完成段 1 至 64 精确，其后 65–127、128–255 等倍增桶。拒写按槽自身服务计，SET 同值清零，噪声与锁子不改变拒写段。windows.csv.gz 存首沿及停时两侧未完段与末次 M 形成来源，0 未见、1/2 边缘负/正、3 无源、4 单翻、5 突发、6 负控复制。无首沿只存停时。
- 本次为架构对架构，物理编码、布线、写集及 d 口均不同。无法把差额单独归因于单槽性。封存数据允许核验发沿、首停、终板及聚合计数，未保存所有事件的中间板。除四项见证外未独立穷举所有未发沿。""")
    (ROOT/'STAGE1_REPORT.md').write_text('\n'.join(text)+'\n')
if __name__=='__main__':
    start=time.monotonic()
    d=decide();assert d==jread('verdict.json')
    args=build(True)
    if not (P/'budget.json').exists():dump('budget.json',budget(args[0],args[3],time.monotonic()-start))
    report(*args,d,jread('budget.json'))

