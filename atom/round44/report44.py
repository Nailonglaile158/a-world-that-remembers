import sys
sys.dont_write_bytecode=True
import json,hashlib,zipfile,collections
from run44 import ROOT,verify
verify()
def h(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(f):return json.loads((ROOT/f).read_bytes())
z=read('summary.json');proof=read('witnesses.json')
a=z['A'];b=z['B']
arc=ROOT/'AGY-blind.zip'
other=ROOT.parents[2]/'agy_blind_sandbox'/'round44'/arc.name
assert arc.read_bytes()==other.read_bytes()
assert a['tracks']==11550 and b['tracks']==16448
def lookup(tab,s,p,m):
    return next(c for c in tab['cells'] if c.get('L',c.get('B'))==s and c['ppm']==p and c.get('mode',c.get('k'))==m)
def line(values):return '|'+'|'.join(map(str,values))+'|'
doc=[]
def put(t=''):doc.append(t)
def title(s):
    put();put(line(s.split()));put(line(['---']*len(s.split())))
def row(*args):put(line(args))
def pct(x):return '%.2f'%(100*x)
def f(v):return '%.3f'%v
def seq(tab,key,sizes,p,m):return '、'.join(f(lookup(tab,s,p,m)[key]) for s in sizes)
def counts(r,keys):return '/'.join(str(r['failures'].get(k,0)) for k in keys.split())
def decision(tab):return '通过' if tab['bootstrap']['passed'] else '未通过'
def ci(tab):
    title('比较 指标 均值差 下限 上限 下限>0')
    for x in tab['bootstrap']['comparisons']:
        s=x['size']
        row('L='+str(s) if tab is a else f'{s-4}→{s}',x['metric'],*(format(x[k],'.8f') for k in ('delta','lower','upper')),'是' if x['lower']>0 else '否')
    put()
sizes=(6,10,14,18)
lo=min(x['lower'] for x in a['bootstrap']['comparisons'])
neg=sum(x['upper']<0 for x in b['bootstrap']['comparisons'] if x['metric']=='trace_complete')
put(f"""# R44　局部历史安全回归与固定接触瓶颈

## 1　正式裁决

**A 族{decision(a)}。** 主档 0.024，五尺寸的 J5−J 寿命及六亮口最小正确深度共十个同时检验，寿命差最小下限 140.78125 窗，深度差最小下限 {lo:.8f} 次。这是固定宽度工程改进。两者使用相同的联合历史，增益对应数据五副本及其受噪成本。不能单凭这组差将收益归给历史，也不能推出计算尺度反转。

**B 族{decision(b)}。** 250 ppm，三触点 B=6、10、14、18 的受限 T证 为 {seq(b,'strict_life',sizes,250,3)}，K证 为 {seq(b,'trace_complete',sizes,250,3)}。三个 T证 差区间均含零，K证 三组相邻差中 {neg} 组区间整体为负。零完整往返的事务环境从 26/256 增至 133/256。一个源位翻转就能截断授权。结论只约束这里的固定接触实现，分布式耦合尚待研究。

两族共 27904 条含噪和 94 条无噪，合计 27998 条。预定样本全部保留，无补抽、无事后切换主指标。B 族镜像分别实跑，只有一个输入计入环境样本。第 33 轮匿名包完成本地独立解包及隔离投放，外部盲审结论待回传。

## 2　冻结与边界

采样前写定 SPEC.md、core44.py 和 run44.py 三项，启动前、各家族采样前后及统计结束校验。以下为预注册清单原文。

~~~text
{(ROOT/'FREEZE.sha256').read_text().strip()}
~~~

FREEZE.sha256 自身的 SHA-256 为 {h(ROOT/'FREEZE.sha256')}。物理门、确定性核验、观察计分、种子与 bootstrap 均在此范围。盲带构建、独立解包、发布、事后交叉复算与报告属于后处理，只纳入最终全目录校验。主采样使用 Python 3.12.16，独立解包另以 Python 3.9.6 核验。纯标准库、开启断言，无历史目录运行依赖。

|物理约束|实现及观察边界|
|---|---|
|零绝对坐标|相对方向、缺邻、端口类型决定规则，编号只用于布线和实验轨迹|
|零全局时钟、奇偶控制及广播|一次一个地址，有放回串行原子操作。窗仅为扰动与工作量单位，门不知道当前窗|
|无尺寸上限|A 使用有限邻域，B 只有四个有向开边层和固定半径接触。尺寸不参与决策|
|无外部免费燃料|无环面、补包、复位、清扫或边缘钳位。反馈由反相门与接收门自身形成。触发是给定服务条件，不作能量守恒实验证明|

每窗先对所有在场位独立异或，含历史、五份数据、源角及全部边。每条位流用 floor(log1p(−U)/log1p(−p)) 枚举相邻翻位之间的零串，窗首重新起算。随后 int(U×地址数) 有放回抽取。观察器只在批后位置 0 和各动作后检查，不反向驱动物理许可、取样或写值。提前首停仅缩短观察长度。受限寿命 min(T,H) 含首败窗，末窗命中算失败，所有删失比例均列出，超过 5% 的格不外推无截止均值。故障动作本身不计 K。

两族分开控制家族错误率。按环境重抽，均为 50000 次、无插值的双侧百分位区间。各族只初始化一次 Random；每次依尺寸升序分别抽 getrandbits(2048)，转为 256 字节小端，每字节即重复号，两个指标共用索引。B 同尺寸在左右两个差中也共用索引。上取整取升序一基秩，区间均用未舍入值判定。Bonferroni 校正的是各自家族，bootstrap 覆盖率仍是近似。表内数值四舍五入，原始值和各格标准误在 JSON 中。

## 3　A 族　安全回归

每格两个口，每窗 2L² 次。初始真 k=3，中心六亮口为 54，其余 0。初态和方向见 SPEC.md。P/J/J5 分别为 24/48/72 位每口。联合中心从低到高为 C[r]、C[r−1]、U[r−2]，C=(0,260344,247751)，U=(0,15,51)，下标模三。联合唯一最近距离 ≤14 才可用，低字半径 5。低判与联合相冲则邻居看见隔离，本口下次触发只重编码。普通滞后拒绝同样规范相位。依赖口可见且相对差 0 或 1 才能提交。完整绕读、12 票、梯度修正和真实三元组由物理字运算。期待的亮口奇数 k 为 (45,0,54)，偶数为 (54,0,45)，暗口为零；真实差与真值只供审计。

每含噪格 256 个环境，另外每尺寸 2 个干净环境，H=512。重复号从 0 起，种子 4400000000000+10⁹L+1000ppm+10rep，加 0 至 4 依次生成动作、低相位、首份数据、附加历史、额外四份数据。三方案共享对应位与动作流。

### 3.1　主比较

种子 440091，p=0.024。输入同环境先作 J5−J，分别重抽 life、K_depth 的配对差。双侧 99.5%，一基第 125、49875 项，零基 124、49874。每一项下限均须严格大于零。
""")
ci(a)
put("""### 3.2　全表

K 为正确提交总数的环境均值，亮 K 只计六个亮口，深度为每环境六亮口正确提交数的最小值再取均值。效率为总 K / 总尝试。隔拒、自修、慢拒分别为隔离关联拒绝、专门相位维修、纯滞后拒绝的环境均数。末列按无解封锁、联合或低字错译、真实因果错、三元组错顺序列首败数。删失为未发生上述任何首败的比例。无噪 30 条全部零失败，10 个三方案环境 K、亮 K、全域进度范围与最小亮口深度逐项相同。""")
title('L ppm 方案 n 寿命 K 亮K 深度 效率% 隔拒 自修 慢拒 删失% 锁/译/因/字')
for c in a['cells']:
    row(c['L'],c['ppm'],c['mode'],c['n'],*(f(c[u]) for u in ('life','K_pre','core_pre','K_depth')),pct(c['efficiency']),*(f(c[u]) for u in ('isolation','repairs','slow')),pct(c['censored']),counts(c,'fence alias causal triple'))
put("""
### 3.3　确定性门槛及代价

联合相位距离两两为 28，≤13 伤可唯一恢复。14 伤时从一个中心出发有 2×C(28,14)−1=80233199 个歧义字，两组中点交集只有一字。六个有序方向 84 次删一伤恢复。相位错判至少 15 伤。X=108 已到 k=4，其他口仍 k=3，联合字 3504695148544 可误放行，实际 (45,0,54)，应为 (54,0,45)。每真中心另测 258096 个低字替换，512 个混合切面比对两套数据门，五副本解码另做 20000 次比对。

下表均为 L=10。低字冲突先隔离，复原本身不推进；需追平时只在追平后再次合法提交。旧快照 260345，在低字已变 247751 后重放 260344，完整字快照比较拒绝。若仅旧低字被强灌，剩余历史还可复原。没有假设可免疫任意久的陈旧整字写入。
""")
title('现场 低字 联合距离 恢复余数 恢复即就绪 下一合法三元组')
for x in proof['port']['witnesses']:
    row(x['name'],x['low'],x['joint_dist'],x['restored'],'是' if x['immediately_ready'] else '否',x['after_catchup'])
put("""
单个解码数据位至多影响目标每层一票，五位错时第一层、梯度、第二层依次正确。五副本需至少三伤损伤一位，故相位正常时 17 伤内三元组安全。全域 k=4，地址 108 和 89 分别施掩码 27、3，五副本版同时作用于副本 0、1、2。两种数据门分别在 6 和 18 伤由 (54,0,45) 变为 (45,1,0)，逐一删伤全恢复。计入相位封锁后 P、J、J5 的最小联合失效重量为 6、6、14。固定宽度并未消除面积效应。平切面 J5 首窗相位歧义首项为 2L²×80233199 p¹⁴，不等同跨窗寿命常数。

隔离 X 时一跳邻居停下，按相邻进度差归纳，距离 d 最多再提交 max(0,d−1) 次。以下逐口达到上限。软案本口重编码后合法追平，硬中点无法仅靠重试解除。强行跳过 X 后真实进度 3 与 6 同余，回归给出 (54,0,45)，应为 (45,0,54)。
""")
title('L 逐壳口数 隔离后提交 拒绝 解除后提交 终进度')
for x in proof['isolation']:
    row(x['L'],','.join(str(b) for d,b in x['shells']),x['progress'],x['refusals'],len(x['return_trace']),x['final_k'])
put("""
**事后追查，不参与主检验。** 主档 L=14、J5、rep=209、seed=4414024002090。标量独立解码重放第 217 口。第 272 窗最后一次服务后，第 273…279 窗距真中心依次为 5、6、8、11、13、13、15。第 279 窗位置 0，真 k=55，联合字 3310948186833，距离 (33,15,13)，判 2 而真余数 1，低字冲突。严格记 alias，即便此时对外仍隔离。此前 20918 次正确提交、1291 次隔拒、38 次自修。说明单切面保护半径不能替代跨窗积伤账。

## 4　B 族　固定接触

四个开边层按去程数据、请求、回程数据、确认排列，初态 (b,0,b,0)。后两层本地轴反向。本层非源至少两个正交邻居相反才翻；南西写边还以 1/2 概率改为复制朝源前驱。每层源、写边也全额受噪。端口选本层源，触点为对方末角或加两个直接负轴邻居。去程两源均与对应全部读点一致才写对向两值之反，接收端两源均与对向读点相异才复制。双字段原子提交。不把接线后的边界当作纯存储规则。

每含噪格 256 环境，干净格 4 环境，H=8192，每窗 4B² 次。种子 440000000000+10⁷B+100ppm+rep，噪声、动作和边分支分别加 0、10⁶、2×10⁶。k=1、3 和双输入同环境。8192 对含噪、32 对干净均逐对核验 life、fail、position、attempts、contacts、launch、receive、complete、strict_life、trace_complete、first_untraced、first_source 等完全相同。输出频数互换、数据层终态逐位互补、相位层完全相同。64 条无噪全部无故障、无缺证且有完整往返。

事务口径检查静止线严格多数、死锁、次序、源、取样、交付多数与真实写值。只有正在传播的一对线可暂免多数，交付时必须恢复。接收正确计 R，下一次合法去程授权确认上轮才计 K。另跟踪离线路径证据，初态全有标签，新发射仅源有标签，翻位删标，被动翻到目标且有带证贡献者才继承。授权读点缺证即让 T证 截止，K证 不计该动作及之后，事务口径继续。未改变物理值的动作不补证，是保守的因果审计。无论后续伤能否碰巧开锁，首次不能再靠无噪动作授权即首败。

### 4.1　主比较

种子 440092，250 ppm、三触点。按尺寸独立重抽，输入 0 代表每对。较大尺寸减较小尺寸，双侧 1−0.05/6，一基第 209、49792 项，零基 208、49791。六项下限同时为正才过统计门槛。
""")
ci(b)
put("""### 4.2　全表

n 为独立环境数。T、K 是事务口径，T证、K证 为共同主指标，括号为环境均值标准误。缺证、零往返、实际写值不符列为环境数。拒绝率为两端未授权触发占端口触发的比例。删失分开报告，严格删失仅指截止时既无事务失败也无缺证。""")
raw=read('B.json')
title('B ppm k n T K R T证(SE) K证(SE) 缺证 零往返 错写 拒绝% 删失% 严格删失%')
for c in b['cells']:
    sub=[r for r in raw if (r['B'],r['ppm'],r['k'],r['input'])==(c['B'],c['ppm'],c['k'],0)]
    strict=sum(not x['fail'] and not x['first_untraced'] for x in sub)
    row(c['B'],c['ppm'],c['k'],c['n'],*(f(c[u]) for u in ('life','complete','receive')),
        *(f(c[u])+'('+f(c[u+'_se'])+')' for u in ('strict_life','trace_complete')),
        c['untraced'],c['zero_returns'],c['launch_mismatch'],pct(c['reject_fraction']),pct(c['censored']),pct(strict/c['n']))
put("""
各含噪格互斥首因如下。首因排序遵循冻结程序，实际写不符可与源错等重叠。静止线失多数包含平票。无噪仅删失。""")
title('B ppm k 失多数 锁 方向 源 取样 早读 写错 删失')
for c in b['cells']:
    if c['ppm']:
        row(c['B'],c['ppm'],c['k'],*(c['failures'].get(k,0) for k in 'rest_loss lock order source sample early_majority wrong_write censored'.split()))
put("""
### 4.3　障碍证明与确定性核验

**无噪下界。** 新值区域从源单点开始，对两个坐标向源封闭。未翻点无新后继，内部翻新需要两个前驱，写边复制只需唯一前驱。已翻点若仍有新后继，不可能有足够旧邻使它擦回。因此末角变新时整层已经填满。两条线都送达后才会合法换向。给定各源，先沿写边再按偏序填内点有正概率实现，有限尺寸无噪时几乎必然反复往返。不给对抗性无限缺席作保证。

**闭包判据。** 下一次授权前源固定。要求源同值时可填满。要求反值时保留所有反值，反复添加至少两个反值邻居的非源点，或前驱已在集合的写边点。添加次序可实现，任何允许删除的轨迹也不能首先走出闭包，故覆盖全部读点充要。层间被动动作相互独立。去回程两个源差相等时有一个方向必可达，差异时两方向各有一条反值线要核验。以下用全部单层状态和反向可达图校核。""")
title('B k 状态数 反值可达数 差异')
for v in proof['tile']['passive_graph']:row(*v,0)
put("""
**精确单伤。** 初始去程数据源或请求源只翻一位，两方向各有一条均匀层无法供反值，任何被动次序都不能恢复授权。每尺寸、读头、输入分别穷举 4B² 个地址。另从合法发射只传播请求，数据仍只改源，翻数据末端全部触点即允许接收但多数仍旧。初态同时翻去程数据源和回程数据全部触点，会把 b 写出而正确值为 1−b。即时早读和即时错写重量仅针对这两个指定前缀。""")
title('B 四层位数 每尺寸枚举总数 两输入两读头的锁地址 早读伤重(1/3) 错写伤重(1/3) 联合最小')
for s in sizes:
    cuts=[v for v in proof['tile']['attacks'] if v['B']==s]
    assert len(cuts)==4 and all(v['one_hit_locks']==[0,s*s] for v in cuts)
    for v in cuts:
        assert v['early_output']==[1-v['input'],1] and v['wrong_launch']==[v['input'],1]
    row(s,4*s*s,16*s*s,[0,s*s],'1/3','2/4',1)
put("""
**固定 B 的寿命阶。** 首物理伤前不能失败，故无截止均寿命至少 1/[1−(1−p)^(4B²)]。从任意未败切面有仅依赖 B 的正概率，用一窗无噪被动动作按源填满四层，剩余动作在被动点填充。若未提前失败，四层均匀且两个源差相同。两差为 0 时下一窗单翻请求源，两差为 1 时单翻确认源，均立即锁死。每两窗条件失败概率至少 c_B p，故两种口径 E[T]=Θ_B(p⁻¹)。这不是从有限档斜率外推，常数也不对 B 一致。每窗最多 4B² 次操作，且首物理伤之前有限块有统一正概率完成往返，所以固定 B 的无截止正确往返期望也为 Θ_B(p⁻¹)。观察到某一 T 增大不足以改变上述上界。

## 5　匿名回放、归档与复现

私有映射按 64 条切面、32 条隔离与回归、32 条双向交互与镜像、32 条扰动及多窗输入构建，共 160 条，统一打乱。压缩包仅含 BLIND_SPEC.md、index.json、actions.bin、flips.bin，显式动作分支和批翻位，无结果文件。匿名回放校验物理寄存器、操作返回与指定可达性标志，统计重抽及长轨道路径计分另在主仓核验。匿名带不遇错早停。""")
with zipfile.ZipFile(arc) as archive:
    assert len(archive.namelist())==4
    nact=len(archive.read('actions.bin'))//3;nf=len(archive.read('flips.bin'))//4
    streams=len(json.loads(archive.read('index.json')))
nlines=len((ROOT/'frames.sha256').read_bytes().splitlines())
put(f"""
独立解包器 replay44.py 仅从 ZIP 读取输入，逐地址构图、标量票路、逐点闭包，与主生成器不同。共 {nact} 次动作，{nf} 次翻位，{nlines-streams} 个检查点和 {streams} 条逐例流摘要。完成后才读私有 frames.sha256，{(ROOT/'frames.sha256').stat().st_size} 字节完全相同。四文件白名单、字段、无额外归档注释、禁词及参考哈希扫描通过。publish44.py 再复核后只交付 ZIP，隔离位置为 {other}，与主仓逐字节一致。

重现顺序为 python3.12 -B run44.py all，python3 -B pack44.py，python3 -B replay44.py。只读追加复核用 python3 -B audit44.py，每次以 64 个 32 位小端词重构抽样索引，B 用镜像输入 1。两端点逐项与正式统计完全相同。发布脚本不覆盖已存在的不同归档。A.json 和 B.json 各存一个完整的原始记录数组，rep 表示环境，位置 0 为当窗翻位后。summary.json 为分格统计与预注册区间，witnesses.json 含逐伤及回归轨迹，mapping.json 和 frames.sha256 仅留在主仓。

### 关键文件 SHA-256

~~~text""")
for name in ['FREEZE.sha256','A.json','B.json','summary.json','witnesses.json','frames.sha256','AGY-blind.zip']:
    put(h(ROOT/name)+'  '+name)
put(h(other)+'  隔离副本 AGY-blind.zip')
put('~~~')
put("""
报告自身及所有后处理文件见 SHA256SUMS.txt，清单不自引。可用 shasum -a 256 -c FREEZE.sha256 及 shasum -a 256 -c SHA256SUMS.txt 复验。

## 6　下一步

R45 专项可探索分布式边界接收。优先找出任意一个固定大小致命接触集，单独审查确认波与源复位。只有先证明无噪进度安全、排除固定权重截断，并用真实交付与路径证据两个指标共同检验，才有依据讨论计算尺度增长。""")
(ROOT/'ROUND44_REPORT.md').write_text('\n'.join(doc)+'\n',encoding='utf8')
verify()
