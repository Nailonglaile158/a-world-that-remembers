"""Render the gate report from measured receipts. Run only after the verification steps."""
from build import *
from verify import lines,read
import time,datetime,platform,collections,json
G=root/'gate1'
def system(*args):
    return subprocess.check_output(list(args),text=True).strip()
def fmt(t):
    return datetime.datetime.fromtimestamp(t).astimezone().isoformat(timespec='seconds')
def h(f):return sha(Path(f).read_bytes())
def stat(name):return read(name)['seconds']
def main():
    r=read('R32');p=read('R32_parallel')
    assert r['zero_diff'] and len(r['regression'])==32
    assert read('G3')['verdict']=='PASS'
    subprocess.run([sys.executable,'-B','src/verify.py','--preseal','--sample'],check=True,stdout=subprocess.PIPE)
    stamp=time.time()
    start=int((G/'start.txt').read_text())
    env=dict(start=fmt(start),seal=fmt(stamp),elapsed=round(stamp-start,2),cpu=system('sysctl','-n','machdep.cpu.brand_string'),
        cores=int(system('sysctl','-n','hw.ncpu')),ram=int(system('sysctl','-n','hw.memsize')),arch=platform.machine(),
        os=system('sw_vers'),python=sys.version,cc=system('cc','--version'),flags=flags,
        kernel=sha(kernel),final=h('DESIGN_AND_PREREG_FINAL.md'),reference=h(root.parent/'round52_1a/RULE_C12_SYMMETRIC.md'),
        archive=h(history/'r50_v3_results.json'),r50=sha(r_source),R32_emitted_source=r['source_sha256'])
    (G/'manifest.json').write_text(json.dumps(env,ensure_ascii=False,indent=2)+'\n')
    g3=read('G3');g4=read('G4_pairs');closed=read('G4_release');a=read('G0')['data']
    per={}
    for row in lines('G3'):
        spec=row['spec'];k='手工' if spec['r']==-1 else str(spec['B'])
        d=per.setdefault(k,[0,0,99999,0,0,999,999]);s=row['status']
        d[0]+=1;d[1]+=s[2];d[2]=min(d[2],s[8]);d[3]+=s[26];d[4]+=s[27]
        for j in range(2):d[5+j]=min(d[5+j],sum(e[4]==0 and e[3]//2==j and e[1]>=8 for e in row['edges']))
    g3table='\n'.join('| '+k+' | '+' | '.join(map(str,vals))+' |' for k,vals in per.items())
    serial=r['stats']
    for n in ('4','6'):
        q=serial[n];trials=[t for t in p['trials'] if t['ports']==int(n)]
        sec=sum(t['sec'] for t in trials)/len(trials)
        q['poolsec']=sec
        q['poolrate']=q['events']/sec/1e4
        q['poolcpu']=sum(t['cores']*t['sec'] for t in trials)/sum(t['sec'] for t in trials)
    a4=serial['4'];a6=serial['6']
    slowdown=100*(a6['wall']/a4['wall']-1)
    pslow=100*(a6['poolsec']/a4['poolsec']-1)
    total6=sum(x['events'] for x in r['regression'])
    tot4=int(a4['events']);overrun=total6-tot4
    pstats=read('pages')
    npage=sum(sum(i[0] for i in x) for x in pstats['counts'].values())
    hist=collections.Counter(s['why'] for record in lines('R32') for u in record['rows'] for s in u['runs'][4:])
    assert sum(hist.values())==256
    ee=sum(len(s['events']) for record in lines('R32') for u in record['rows'] for s in u['runs'][:4])
    table='\n'.join(f"| {n} | {v['wall']:.3f} | {v['rate10k']:.2f} | {v['cpu_pct']:.2f}% | {v['observer_cpu_pct_instrumented']:.2f}% | {v['poolsec']:.3f} | {v['poolrate']:.2f} | {v['poolcpu']:.2f} |" for n,v in serial.items())
    report=f"""# 《一个会记得的世界》｜Round 52 闸门 1 验收报告

**PASS · 仅限闸门 1。** C12-D6 正式 B 臂通过本合同限定的确定性门，冻结 R 的 32 项回归零差异。两条已知光锥错序按合同单列。未开启 Stage 1 或 Stage 2，未模拟任何 522 前缀事件带，未执行外审或 Git 操作。没有新带下的性能或晋级结论。

## 1　锁版与隔离

- FINAL 为 `{env['final']}`。只读 AST 取 R50 的 V2_C 字面量至首个计分结构之前，保留换行，3797 字节，`{env['kernel']}`。每次编译前断言。R 在独立翻译单元，保留冻结源的物理、原子提交、原观察器与事件生成逻辑。历史 S 选常规物理模式，禁用不参赛的 U/V 微顺序支路。d 仅在提交后追加观察。
- {env['cpu']}，{env['arch']}，{env['cores']} 个逻辑 CPU，{env['ram']//2**30} GiB，macOS {platform.mac_ver()[0]}，Python {platform.python_version()}，{env['cc'].splitlines()[0]}。C99 固定 `{' '.join(flags)}`。完整版本、路径无关的源摘要和时间见 [环境收据](gate1/manifest.json)。编译产物在闸门目录的临时子目录生成后自动回收。
- {env['start']} 至 {env['seal']}，墙钟 {env['elapsed']:.2f} 秒，含实现、排错、复核和计时。下表为各成功运行各自计时，部分并行，不能直接相加。未用 Python 的进程池，八并发测速由线程驱动八个独立 R 子进程。

| 验收 | 实测秒 | 结果与凭据 |
|---|---:|---|
| G0 | {stat('G0'):.3f} | 四宽全部槽及镜像投影、快慢逐服务一致 |
| G1 | {stat('G1'):.3f} | 译码、阴性、纯 P 与 18 向量一致 |
| 补充只读页与截面 | {stat('pages'):.3f} | {npage:,} 次受保护提交检查，{pstats['checks']:,} 次全字输入读口比对 |
| G2 | {stat('G2'):.3f} | A/B/C 通过 |
| 固定观察档 | {stat('cones'):.3f} | 两条预期 order 错序，均已保存 |
| G3 主跑 | {stat('G3'):.3f} | {g3['cases']:,} 局，{g3['services']:,} 次服务 |
| G3 调度交叉核对 | {stat('G3_cross'):.3f} | 冻结 C 调度与 Python 原序逐局一致 |
| G4 活动对 | {stat('G4_pairs'):.3f} | 有限库收敛 |
| G4 闭环 | {stat('G4_release'):.3f} | 含 G3 重放，另续扫 {closed['additional_steps']:,} 次服务 |
| R 回归与串行计时 | {r['seconds']:.3f} | 含完整六口复核、三轮交替及独立插桩 |
| R 八并发计时 | {p['seconds']:.3f} | 两轮交叉顺序及输出复查 |

## 2　G0、G1 与单槽隔离

[物理函数](src/atom.c)只接收 Word 和按值的 View，独立翻译单元只含只读码表和局部变量。输出单个 Word，分支编号由外部取证单独调用。外部布局器持有宽度、地址、锁和计数。P、U 取前一、前两列实存 ±3，H 仅本列 ±2。未跨板绕边，无时钟输入，无额外可变位或免费刷新。B_noU 以缺针哨兵屏蔽 U/H，保留无源 M。G0 不以声明代替物理检查。

| 宽 | 槽数 | 含自身最大读数 | 最大半径 | 与目标同物理格的读针数 |
|---:|---:|---:|---:|---:|
"""
    report+='\n'.join(f"| {b} | {z['slots']} | {z['fan']} | {z['radius']} | {z['same_cell']} |" for b,z in sorted(a.items(),key=lambda t:int(t[0])))
    report+=f"""

[驱动](src/gate.c)对拍按值朴素转移、稳态快路与[独立码距实现](src/oracle.c)，另构造邻域，逐动作核地址、返回字、判定分支、受影响行六口输出，扫末逐字节比板。物理多数另验。受服务槽为 i 时，写意图及净变化都只能为空或 {{i}}。G3 其中 {g3['branch_commit'][18]:,} 次同值或保持，{g3['branch_commit'][19]:,} 次单槽净写。补充 [mprotect 夹具](gate1/pages.json)将完整旧板设为操作系统只读，独立 {pstats['page_bytes']} 字节页提交，每次比对目标以外全部字节，覆盖锁子和同值。全量主跑用 const 旧视图与独立提交记录，未每步切换内存页权限。

[G1](gate1/G1.json) 的 B 精确/一位/二位/球外为 8/96/528/3464，R.d 收 296、弃 3800，两表重叠均为零。000 的四位偏移 3C0 误纠至 3D2。两架构 NegB/NegN 分别枚举 4096 父值和两个旧值，逐字核 B_noU 的删支语义。18 个向量原向、反射、冻结幂等均过。另查严格半数、s 平票、同一四翻提交后 m/d 分歧及盲译码不读取期待值。此处是接口校验，新带阴性 K=0 尚未受试。

## 3　G2 与已知光锥边界

- [A](gate1/G2.json) 的 16 个延后位置 × 四输入 × 双序 × 两补法共 256 局。首扫不抢发，核前八列新票数与镜像，四扫每对 6 个正确沿。
- B 双向 d_erase=3/5/7/9，低于半宽缺源掩码 22/386/6476/106762 个，列伤向量 28/1001/38760/1562275 个，两次往返闭合。正反半宽切断及少一孔恢复均吻合。单异议 2816 项，任一物理格在一 P 窗至多一票。合法单卡下没有 E/M，U/H 不能触发，逐列 n−1 同票给出全地址证书。最低与最高两行双卡均吸收，逐一去伤后五扫恢复，两种 d_stuck 均为 2。
- IE 的 1016 个旧非法字新距一/二/外为 24/130/862。357632 项组合通过，001、003、00B、3D3、0CB 各双向六扫，逐列至少 14 个精确健康字，m/d 各对 12 沿。0CB 升序首个 P2 侧 0，d 在 y=12、m 在 y=13。全程分别正确。
- C 的三组周期各四种变体，12 局每对各 28 个正确沿。扫 2、8、14 的原板、上次物理多数、m/d 读相及逻辑状态一致，逐沿复核。
- [观察档](gate1/cones.json) 完整保存动作前缀、首错板、截面与后续两扫。宽 14 西边孔 0,1,2,3,4,6 延后 13，在第 1379 个调度动作 P2 侧 1 的 y=7 先达 8 票，侧 0 仅 7。宽 18 西边孔 0…7 延后 17，第 2277 动作 y=9 先达 10 票，侧 0 仅 9。这里含锁槽空操作。两例此前 P3 已有正确首沿。P2 均为 order，后续恢复不改判。它们是 FINAL 明列的观察档，不计入 G3，不豁免 G3 的任何局。

## 4　G3 全部历史调度与 G4 反馈

| 组 | 局数 | 活槽服务 | 最小末态可动数 | P2 物理沿 | P3 物理沿 | 释放期最少 P2 沿 | 最少 P3 沿 |
|---|---:|---:|---:|---:|---:|---:|---:|
{g3table}

**0 吸收、0 物理多数错误、m/d 两对逐沿 0 错漏、末态同相异数据残留 0。** 物理沿共 315368 条，P2/P3 各 157684 条。八扫释放期每一对均有新正确沿。主跑直接提取冻结 hands、case、scheduled，未重写调度。独立 C RED 循环生成同一地址表，含扫界的 int32 小端 SHA-256 逐局相符。每次主跑都使用独立直接计票参考，另按对称规则 §3.3 的 Python 函数抽核四宽各 0、11、19、29，16 局逐物理沿与终板完全一致。封存前只读检查还复验 7 局末板和闭环。两批抽查可重合，不宣称全量三实现复算。

[G3 逐局档](gate1/G3.jsonl.gz) 给出 spec、prefix_sha、services、end_sha、edges 与 status。edges 依序为服务号、零基扫号、地址、截面、观察类型（物理/m/d/s）、字索引、两票、两组一票、原片。status 的 8/9 是可动数与残留，26…33 是四类观察的两口计数，42…57 为分支桶，58…61 为锁子、同值、净变和尝试。没有必考失败前缀。

[G4 活动对](gate1/G4_pairs.json) 覆盖 P/U/H 各 {g4['raw_pairs']['P']}/{g4['raw_pairs']['U']}/{g4['raw_pairs']['H']} 个实际有向关系，按门型、共享地址与背景分界合并为 {g4['topologies']} 模板。基础 {g4['counts'][0]:,} 个起态与起手组合、D 向量衍生 {g4['D'][0]} 个，分别 {g4['counts'][1]:,}、{g4['D'][1]} 次服务。全部至多 5 步得到交替双方均不变的重复状态，0 回看定相、0 非法新写、0 有净写的局部循环。[释放闭环](gate1/G4_cycles.jsonl.gz) 逐行记录局名、首次状态扫数、重现扫数、两对沿增量及状态摘要。8258 局全部 16→22，G2 另 598 局，合计 8856 个周期均长六扫。未发现域内无进展闭环。全 M 吸收和两条光锥反例仍限制全局活性主张。

## 5　R 历史回归与计时

[32 项回归](gate1/R32.jsonl.gz) 由 S/X/NegB/NegN × 四宽 × r=0,1 构成。128 输入、512 个历史端点、{ee} 条原四口沿。种子、A/F、突发、K、停因、沿整数列与原始切片、终板小端字节、原时钟九位小数均零差异。新增 R.d 的 256 个端点停因 {dict(hist)}。在 {r['full_d_checks']:,} 次有效 d 观察中，查表与独立四中心全行重数一致。完整六口环境事件 {total6:,}，原四口共同截止合计 {tot4:,}，附加尾段 {overrun:,}（{100*overrun/tot4:.3f}%）。尾段不计入下表同前缀分母。

| 口数 | 串行平均池秒 | 串行万事件/秒 | 单核 CPU | 插桩观察 CPU 占比 | 八并发平均秒 | 八并发万事件/秒 | 等效忙核 |
|---:|---:|---:|---:|---:|---:|---:|---:|
{table}

[串行原始计时](gate1/R32.json) 在同一历史动作前缀上交替顺序各跑三轮，分子按环境事件计一次。单核 CPU 为进程 CPU 秒/循环墙秒。独立插桩轮以 clock() 包围整组通知，含计时开销，只用于观察占比。六口循环时间变化 {slowdown:+.2f}%。[并发计时](gate1/R32_parallel.json) 用 4、6、6、4 交叉顺序各两轮，32 个子作业最长优先，最多同时 8 个，含启动、结果传输与核对，忙核按各进程循环 CPU 秒之和除端到端墙秒。六口时间变化 {pslow:+.2f}%。异构核、尾部空闲和重复波动均会影响比较。该测量只覆盖冻结 R，不能当作 B、慢带或常驻池的实际速度，不能据此承诺两小时完赛。

## 6　种子与工程自查

[静态种子收据](gate1/seeds.json) 枚举 R50、R51 最大网格、D0、D1 的基础种子分别 512、7433、760、1056 个，分别展开六流。FINAL 的 1100 个基础种子共 6600 个不同入口，与每组交集均为 0。使用 10⁹ 阶段步长，只计算整数与摘要，不初始化未来随机流。这里没有把不同历史版本之间的共享计成 FINAL 冲突。

自检中修正过以下测试工具问题，未修改物理门槛。G0 最小宽初始夹具没有同值动作，改为立即重复服务以确实覆盖。光锥取证按 P2 定位，保留此前正确 P3 沿。独立调度 C 复核器首次把物理孔号直接当槽号，首局不符，补齐 14 层映射后全量重核且生产记录不变。G4 统计数组转 JSON 时改为普通列表后重跑。R 构建器的插桩文本锚点在首次编译前未匹配，按源文修正后完成正式回归。上述工程校正无失败局豁免。未实施 Stage 1 的生产工作池、机制采集全流程或新带负控。下一步须单独放行。
"""
    Path('GATE1_REPORT.md').write_text(report)

    listed=[Path(x) for x in ('DESIGN_AND_PREREG_DRAFT.md','DESIGN_AND_PREREG_D1.md','DESIGN_AND_PREREG_FINAL.md','GATE1_REPORT.md')]
    for folder in ('src','gate1'):
        listed.extend(f for f in Path(folder).rglob('*') if f.is_file())
    listed.sort(key=lambda f:f.as_posix())
    checksum=Path('GATE1_SHA256SUMS.txt')
    checksum.write_text(''.join(f'{h(f)}  {f.as_posix()}\n' for f in listed))
    refs=[(f.as_posix(),h(f)) for f in listed+[checksum]]
    refs.extend([('../round50/r50_v3.py',env['r50']),('V2_C KERNEL · 3797 bytes',env['kernel']),
       ('../round50/r50_v3_results.json',env['archive']),('../round52_1a/RULE_C12_SYMMETRIC.md',env['reference']),
       ('../round52_1a/DESIGN_12BIT_D6.md',h(root.parent/'round52_1a/DESIGN_12BIT_D6.md')),
       ('../round51/PREREGISTRATION_v1.1.md',h(root.parent/'round51/PREREGISTRATION_v1.1.md'))])
    hashes='\n'.join(f'| `{k}` | `{v}` |' for k,v in refs)
    hand=f"""## 给 Gemini 的下一步建议

**Round 52 闸门 1 PASS，建议独立复核后再决定是否放行闸门 2。** [验收报告](GATE1_REPORT.md) 与 [逐文件清单](GATE1_SHA256SUMS.txt) 已生成。仅使用确定性门控和冻结历史 R。未运行任何 522 前缀随机带、Stage 1、Stage 2、盲包或 Git 操作。请先核下表的锁版 FINAL 与清单摘要。

### 核心收据

- 独立单元的 C12-D6 对称纯单槽 B 和纯 P 消融 B_noU 经旧板只读、独立提交、全板差分和快慢对拍。G1 的 4096 译码表、阴性表与 18 个向量均过。G2 的 256 局延后、双向距离、IE、12 局周期均过。IE 的 0CB 升序出现 d 先于 m 一槽，符合预注册。
- G3 的 66 手工与 8192 偏斜局覆盖 285599793 次活槽服务和 315368 条物理沿。零吸收、零物理多数错、m/d 零错漏，最少 4 个末态可动动作，释放八扫 P2/P3 至少 13/14 沿。两条光锥固定观察档均复现 P2 侧 1 抢发，不在 G3 内。
- G4 活动对 402 种模板，最长 5 次服务收敛。8258 个 G3 末板均在扫 16 与 22 复位，加 598 个 G2 末板，8856 个活周期全部为六扫。
- R 四模式 × 四宽 × 两历史环境共 32 项。512 个旧端点全字段零差异，256 个 d 端点独立检查，{r['full_d_checks']:,} 次全截面比票无分歧。未来 6600 个流入口静态查重零冲突，未用其初始化任何事件流。

### 同前缀计时

| 口数 | 串行秒 | 串行万事件/秒 | CPU | 插桩观察占比 | 八并发秒 | 八并发万事件/秒 | 等效忙核 |
|---:|---:|---:|---:|---:|---:|---:|---:|
{table}

共同前缀 {tot4:,} 环境事件。六口相对四口串行时间变化 {slowdown:+.2f}%，并发 {pslow:+.2f}%。完整六口另有 {overrun:,} 个尾段事件。串行三轮交替，八并发两轮交叉。闸门执行墙钟 {env['elapsed']:.2f} 秒含开发排错，基准数据见报告。不用此数代替新带耗时。

### 五项优先独立复核清单

1. **锁版和隔离。** 从原始 Python 的 AST 读取 3797 字节，用独立方式散列。审查 src/atom.c、atom.h 的参数和只读表，核对 src/gate.c 与 pages.c 的旧板、提交页、锁子与同值。B_noU 不得把无源 M 也删掉。
2. **译码、延后和距离。** 独立枚举 R.d 的 296 串与 B.d 的 632 串及两种阴性。逐项核 2816 个单异议输入、357632 个 IE 组合、掩码和四宽向量闭合。复查 0CB 双尺异步、三周期复位和两条已知 order 反例。
3. **G3 原序和首错。** 核对每局调度 SHA-256、全物理沿及 m/d 原片，不只看计数。重点检查末态最少 4 个可动动作和释放期最少 13 条 P2 沿。独立调度复核器初版仅锁了物理号对应的单槽，修正为全 14 层后重查全部，未改生产主跑。
4. **G4 反馈。** 检查有向对模板合并保留门型、缺针与共享地址，H 的 E 指示不可由主动服务从假变真。按二槽状态与下一服务方判环。逐局查 16→22 的全板、物理多数记忆、两尺相位与逻辑源，确认两对有正确输出。
5. **R 回归、成本和种子。** 从冻结真值解压所有 512 个旧端点，比较四/六口的共同截止与九位小数时钟。重译 d 截面，区分共同前缀吞吐与附加尾段。核 10⁹ 阶段步长、R51 最大网格和 FINAL 流入口。绝不运行新带。

### 只读复核命令

以下命令以 Python 3.9.6 运行，不编译、不写缓存、不导入历史程序的入口。第一组检查清单、逐局物理沿与六口证据、R 真值以及 7 个确定性参考回放。第二组可追加全部调度指纹核验。第三组是更慢的纯 Python 全量确定性参考回放，逐局比末板及周期，不读新带。参考函数仅在确定性选项中取自架构员 2 号文档 §3.3。

```sh
cd '/Users/wang/Documents/ai语言推进/atom/round52'
shasum -a 256 -c GATE1_SHA256SUMS.txt
python3 -B src/verify.py --sample
python3 -B src/verify.py --schedules
python3 -B src/verify.py --all
```

主验收的全量交叉审查使用 C 独立参考和两种历史调度来源。上面的 --all 是零信任附加复算，本轮没有另跑全量 Python 物理重演。除 verify.py 外，其他入口用于工程重建，会生成文件，不作为只读命令。

### 完整 SHA-256 表

相对 round52/，外部依据另以 ../ 标明。清单覆盖三版合同、报告、全部 src 和 gate1 文件。为避免循环散列，清单不列自身及引用其散列的本交接单，清单摘要在此列出。

| 路径或字节范围 | SHA-256 |
|---|---|
{hashes}

### 诚实自查

本次没有 G3 或 G4 必考失败。固定两条光锥抢发、全 M 域外吸收、IE 软锁提前发沿仍存在。有限门控不能证明任意公平调度安全。G4 首次写 JSON 时统计数组类型不兼容，改成列表后完整重跑。首轮 R 构建模板锚点不符，在运行前修正。明细见报告。

R 性能数据包含异构核与并发尾部空闲影响，插桩时钟自身有开销。八并发由独立历史回放子进程组成，不等价于未来常驻池。B 臂在真实噪声下的 M 误标、交叉拒写、负控假阳性、吞吐以及 120 分钟预算均未获实证。若放行闸门 2，仍须先实现新带驱动、六口正式评分与 M 守恒输出，核验后只跑规定的 272 个 Stage 1 作业。
"""
    Path('NEXT_FOR_GEMINI.md').write_text(hand)
    for line in checksum.read_text().splitlines():
        digest,file=line.split('  ',1)
        assert h(file)==digest
    assert all(hsh in hand for name,hsh in refs)
    print('Gate 1: verified',len(listed),'files')
if __name__=='__main__':
    r_source=r
    main()

