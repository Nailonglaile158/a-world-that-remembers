from summarize import *
assert jread('opened.json')['stage']==1
bgt=jread('budget.json');ct=jread('checks.json');data=jread('tables.json')
m=jread('manifest.json');w=jread('witness.json')['rows']
out=[]
def line(s=''):out.append(s)
def table(head,body):
    def row(lst):line('| '+' | '.join(map(str,lst))+' |')
    row(head.split());row(['---']*len(head.split()))
    for a in body:row(a)
    line()
def fmt(x):return f'{x:.5f}'.rstrip('0').rstrip('.')
S={(c,b,k,p):(d,s/16,n) for c,b,k,_,p,d,s,n in data['scores']}
def score(c,b,k,p):return S[c,b,k,p][1]
def pair(c,b=18,k='C',p=4):
    return ' / '.join(fmt(score(c,b,k,i)) for i in (p,p+1))
def show(c,b,k,p):
    ends,v,n=S[c,b,k,p]
    assert sum(ends.values())==16
    return fmt(v)+' · '+ ' '.join(letter+str(ends[name]) for letter,name in zip('FOIDTS',('KCAP','order','tie','data','timeout','H_safe')) if ends.get(name))
order=['S','X','E','IE','W2','H2','W3','H3','W5','H5','P','PNB','LS','LE','LW3','LH3','NB','NN','NB0']
keys=sorted({x[:3] for x in S},key=lambda a:(order.index(a[0]),a[1],a[2]!='R'))
negs=sorted(data['negative'],key=lambda a:(a[0],a[1],a[2]))
assert all(ct.values()) and bgt['under100']
line("""# Round 53 · 闸门 2 正式摸底

**Stage 1 通过，建议提交书面放行审核。** 闸门 1 已通过。仅执行 5341，未运行 5342，未制作或发送 #38。四环境筛选不作终审推断。

- 110k 宽 18 的八项必考，C 的 P2d/P3d 共 256/256 达 25。四项百圈共 128/128 达 100。终点右截尾，不能外推无限时长。
- 400k 宽 18 的 C.d 为 25 / 24.5625。五倍 W5、H5 的 C.d 共 63/64 封顶。两项各有一次数据首错。W3、H3 和五倍均未在 C.m 同步守住，不得把 d 口结果外推至精确字。
- 现行负控硬门通过。按 R52 的任一主端点 K>0 即否决，C 在原 NB/NN 内有 20 个违规端点。把同一标准扩展至 NB0、PNB 则为 26 个，全部 K=1。不能宣称负控全域为零。

## 证据链与隔离

依 EXECUTION_AMENDMENT.md，以同机独立程序替代签前第三方托管。开带前两份独立盐与映射分别承诺。统计程序独立进程只接收去标识的组、臂、环境、输入、口、K 与停因，计算配对双方向差及所有同口均值对比。物理执行者仍可识别体系，同一操作系统账户能接触钥，无法获得第三方隔离保证。未读取第二阶段钥作判读。

原片按 stage1/raw.sha256 封条核验。结构、直距回放、匿名表完成后形成 stage1/blind.sha256，再开一次 Stage 1 钥。开钥后比对所有 408 个臂组口和 27336 条双向均值对比，按预封存的 src/decision.py 判定。空口也保存终板。""")
line(f"""
共 84 键 / 504 入口 / 272 作业 / 1088 输入板 / 6528 六口端点。8 常驻进程，四片 80、80、80、32 作业，原片共 {sum(h['bytes'] for h in m['shards']):,} 字节，最大 {max(h['bytes'] for h in m['shards'])/2**20:.3f} MiB。无缺轨、尾截断、H_safe、静态冲突、共带失配、非法写或未解释差异。

- Python 独立重建球表、伤址、锁字、权重（绝对容差 1e−12）、逐沿票数、顺序、停因、终板和 M 守恒。共带键按最短截止核实际抽数、种类及状态，异映射核映射前量，LE 独用流 5。同题同输入核最短共同前缀及实址。
- 独立 C 程序重放全部 {bgt['E6']:,} 个外生事件，核 {sum(r['checkpoints'] for r in w)} 个检查点的时钟、动作与地址摘要、停点、锁服务和逐格计数。另用 oracle.c 对事先选定的 C 全 19 题宽 18、r=0、00，重演物理 {sum(r['oracle'] for r in w):,} 事件，{sum(r.get('edges',0) for r in w)} 沿及 114 个终板零差异。未逐事件独立重算其余板的物理，摘要匹配也不能证明绝对无碰撞。
- 第一版结构解析器的 M 来源下标覆盖了票数变量 y，已更名并从原始封条重核。独立回放首次链接时缺少 oracle 表测试所引用的 decode_b，已在见证程序中按直距单独实现。两项均在盲态修正，未改物理、分片、样本或判线。

## §5 筛选

每口先按环境等权四输入，再等权四环境。下表两数依次为 P2d / P3d，两个口各自判。详细布尔值见 stage1/checks.json，其中数字后缀 4、5 为两 d 口，负控 2、3 为两 m 口。126/126 成立。
""")
table('题 B C.d均K R.d均K C减R 判定',([c,18,pair(c),pair(c,18,'R'),' / '.join(fmt(score(c,18,'C',i)-score(c,18,'R',i)) for i in (4,5)),('均≥12、差≥−6 通过' if c in ('S','X') else '均≥12 通过' if c not in ('W5','H5') else '五倍仅报告')] for c in order[:10]))
table('400k宽度 C.P.d C.PNB.d R.P.d',([b,pair('P',b),pair('PNB',b),pair('P',b,'R')] for b in (6,10,14,18)))
line("""两口 P 的宽 18 都严格超过宽 6、均≥6 且高于同期 PNB。LS、LE、LW3、LH3 每题 4/4 环境的四输入双 d 全达 100，所需至少 1/4。没有在本阶段检验 F5。

### 两个重要数据首错

- W5，5341050180020，输入 10，P2d，K=14，事件 25156963、A=10845653。侧 1 的中心 4 得 10/18，精确、距一、距二为 5、4、1。
- P，5341060180030，输入 11，P3d，K=18，事件 52469422、A=9041632。侧 0 的中心 1 得 10/18，分距为 3、2、5，另 8 弃权。两例对应当时截面均未出现 M，不能排除早先标记的间接影响。详见 slices.csv 的 firstError 与 ports.csv。后续其他口的成绩不更改首错。

## 全题成绩与首停

每格为均 K、其后为 16 端点的互斥停因计数。F 封顶，O 错序，I 平票，D 数据错，T 超时，S 安全停，省略的为零。满圈率为 F/16。六口逐输入精确比例见 stage1/six_ports.csv。每行内的 16 端点只有四个独立环境。
""")
table('题 B 臂 P2m P3m P2d P3d',([c,b,k,*[show(c,b,k,i) for i in range(2,6)]] for c,b,k in keys))
line("""## 阴性硬门与旧判决并排

每行 64 个 m+d 端点，合计 1536。原 R52 按四个主口任一 K>0 判，NB0 与 PNB 是追加题，旧列仅反事实套用。Z.csv 保留各环境四输入四主口最大圈数及全部生存指示。negative.csv 逐端点含孤立沿长度、首发与首停，所有正圈均保留。
""")
table('题 B 臂 现行要求 达25 现行违规 旧违规 旧判',([c,b,a,'全零' if c=='NN' or c=='NB' and (a=='R' or b==18) else '无封顶',v['cap'],v['new'],v['old'],'否决' if v['old'] else '过'] for c,b,a,v in negs))
line('## M、投票及暴露')
line('下表汇总所有 C 题，含负控、长题。共同表示同题同输入两臂中最短前缀，单臂题等于自身。累计数按板相加，极值按板取最大。该混合账用于核守恒，不能把长题暴露量当作独立样本。')
stats={}
for key in ('full','common'):
    z=Counter()
    for c,b,t,v in data['mechanisms']:
        if t==key:z.update(v)
    stats[key]=z
mx='MAXREJ MAXSAME MAXM PEAK MSPAN'.split()
for row in csv.DictReader((P/'mechanisms.csv').open()):
    if row['key'] in mx:
        rowkey=(row['cut'],row['key'])
        stats[row['cut']][rowkey]=max(stats[row['cut']][rowkey],int(row['numerator']))
for t,a in stats.items():
    for h in mx:a[h]=a[t,h]
def count(keys):
    return [[name,*[sum(stats[k][x] for x in name.split('+')) for k in ('full','common')]] for name in keys.split()]
table('计数 全程 共同',count('AOK+LOCKED AOK LOCKED EDGE_L EDGE_R EDGE_OLD EDGE_NEW EDGE_LOCK EDGE_MIX EDGE_NO LEFT_OLD RIGHT_OLD EMPTY_OLD EMPTY_NEW C1 C2 C12 C1+C2+C12 BYPASS NEG_IN NEG_OLD NACT NM NF MKEEP MCLEAR FLIP_IN FLIP_OUT M2E E2M X_IN X_OUT XM2E XE2M NOISE XNOISE MSINGLE ESINGLE MX EX REJECT SAME MVIS MAXREJ MAXSAME MAXM MCOL MBRD PEAK MSPAN INIT FIN SPECIAL ALLOW ADJ NOMAJ BROKEN TIED WEAK ANCHOR SET'))
line('EDGE_L/R 为边缘标记，EMPTY 为无源，C1/C2 仅单命中，C12 双命中，BYPASS 为跳过交叉时本可写合法字。NEG_IN/OLD 单父传 M 新增/同值，M2E 单翻 bit 4，X 整动作，MCOL/MBRD 全 M 列/板。SPECIAL 硬票特例，ALLOW 全硬多数放行，ADJ 相邻否决，NOMAJ 全硬无多数，BROKEN 带洞硬冲突，TIED 无票或平局，WEAK 支持不足，ANCHOR 缺锚，SET 为软支写合法目标（含同值）。')
for t,a in stats.items():
    inc=sum(a[k] for k in 'EDGE_NEW EMPTY_NEW NEG_IN FLIP_IN X_IN'.split())
    dec=sum(a[k] for k in 'MCLEAR FLIP_OUT X_OUT'.split())
    assert inc-dec==a['FIN']-a['INIT']
    line(f"\n{t} 守恒通过，新增 {inc} − 退出 {dec} = {inc-dec}。显式拒写率 {a['REJECT']/a['AOK']:.5%}。")
line('\n完整七针异相二中心窗口。全硬是球内的子集。保持指规则 HOLD，写按所选目标归类并含同值。大、小侧仅按票数区分，没有世代标签。')
table('账 窗 口径 遇见 保持 写大侧 写小侧 M',([t,h,l,*[a[h+'_'+l+'_'+k] for k in ('seen','hold','large','small','M')]] for t,a in stats.items() for h in ('43','52') for l in ('ball','hard')))
line("""没有观测到边缘与无源 M 分支触发。单翻与突发造 M 和负控传 M 有实际暴露，交叉否决也非零。4∶3 球内可选少数侧，不能将权重胜出等同于因果正确。此次无独立消融，无法给标记净收益作因果归因。

stage1/mechanisms.csv 有分项暴露分母及 ppm，极值与起止量只读数值，分母零记 NA。cells.csv 含逐物理格、慢区 G、余区及全板噪刷比与空档。slices.csv 给每口首三正确沿、首错及截止两侧的 A/D、分距、其他中心、弃权与 M 来源。截止按该侧最后目标计，未发用 −1。来源 1/2 左右、3 无源、4 单翻、5 突发、6 单父。divergence.csv 给 m/d 首个不同发沿时刻及两侧完整截面，事件 0 表示未分叉。原片另存拒写直方图和首沿/停口未完段。两口中先停者的物理记分永不重启。

## §7.2 预算
""")
line(f"""E4 合计 {bgt['E4']:,}，E6 合计 {bgt['E6']:,}，尾增 {bgt['E6']/bgt['E4']-1:.4%}。8 进程池墙时 {m['seconds']:.6f} 秒，v₁={bgt['v1']:.6f} 百万事件/秒，封顶取 {bgt['v']}。四输入共用同作业事件，不累加端点墙时。每行 E4/E6、A/F、字节均是本批四环境行内各作业总和，m、e 为每环境百万事件。stage1/work.csv 逐作业给出末口、I/O 和共享块实耗，块耗时不可重复相加。""")
table('j B 题 n₂ E4 E6 A F 字节 m e n₂×max',([*r[:9],*[f'{z:.8f}' for z in r[9:]]] for r in bgt['cells']))
line(f"""合同 33 个预算单元按未舍入值逐项取大，共 {bgt['cost']:.6f} 百万事件。3200 作业纯池含 25% 余量为 {bgt['pool2']:.6f} 分钟。计费截点取解盲后首次完整出表，闸门 1 含预检保守计 195 秒，后续自工作池启动连续计墙时，含复算、整理及中间间隔，共 {bgt['spent']:.3f} 秒。其后至少预留 {bgt['nonpool']} 分钟非池开销。按 §7.2 全程预测 **{bgt['total']:.6f} 分钟**，≤100 通过，≤120 通过。实际预测依赖后续吞吐、长尾与核验成本，115 分钟停派和 120 分钟硬停仍适用。

**Go 仅表示建议送审。** 等待 Gemini 核验和项目方书面放行。小宽负控、慢带精确口失效与固定反例必须随结果披露。未执行任何终审推断，未晋级。""")
assert len(bgt['cells'])==33
(ROOT/'STAGE1_REPORT.md').write_text('\n'.join(out)+'\n')
