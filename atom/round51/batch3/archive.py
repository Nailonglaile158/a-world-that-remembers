"""Internal numerical seal, reports and C3 collection. External package is independently assembled."""
from summarize import *
import shutil,xml.etree.ElementTree as XML
def seconds(a,b):return (datetime.datetime.fromisoformat(b)-datetime.datetime.fromisoformat(a)).total_seconds()
def duration(d):return str(datetime.timedelta(seconds=round(d)))
def inventory(folder):return sorted((v for v in folder.rglob('*') if v.is_file()),key=lambda p:str(p).encode())
def audit_c3(lst):
 keys={}
 for line in lst.read_text().splitlines():
  h,k=line.split('  ',1)
  assert len(h)==64 and k not in keys and not Path(k).is_absolute() and '..' not in Path(k).parts
  assert h==digest(ROOT/k),k
  keys[k]=h
 assert not any(v.is_symlink() for v in ROOT.rglob('*'))
 assert list(keys)==[v.relative_to(ROOT).as_posix() for v in inventory(ROOT) if v!=lst]
 print('C3 file set and digest',len(keys),digest(lst),'bytes',sum(v.stat().st_size for v in inventory(ROOT)),flush=True)
def sums(path,files):
 assert not path.exists()
 files=sorted(files,key=lambda v:v.relative_to(ROOT).as_posix().encode())
 with path.open('x') as stream:
  for p in files:stream.write(f'{digest(p)}  {p.relative_to(ROOT).as_posix()}\n')
 for row in path.read_text().splitlines():
  h,file=row.split('  ',1);assert digest(file)==h
 print(path.name,len(files),digest(path),flush=True)
def stage():
 verify_old()
 assert not (P/'manifest.json').exists()
 g=read(P/'gate_b3.json');a=read(P/'audit.json');ex=read(P/'execution.json');st=read(P/'stats.json')
 assert a['script']==digest(P/'audit_readonly.py') and a['checks']['jobs']==len(ex['jobs'])==6144
 assert a['checks']['half_widths']==[v['half_width'] for v in st['families']]
 assert a['checks']['missing']==a['checks']['H_safe']==0
 svg(st);XML.parse(P/'matrix.svg')
 describe()
 x={k:v for k,v in ex.items() if k!='jobs'}
 x.update(inherited=sum(row[5] for row in ex['jobs']),n=6144,jobs='execution.json',executed_rate=ex['executed']/ex['seconds'])
 m=dict(version='Round 51 v1.1',batch=3,build=g['build'],gate='gate_b3.json',execution=x,shards=read(P/'shards.json'),
   missing=[],restarts=[],H_safe=0,audit=a,stats='stats.json',statistics_seconds=st['seconds'],start=g['start'],end=a['end'],
   wall_seconds=seconds(g['start'],a['end']),scope='from gate through numerical checks, includes concurrent export and audit, excludes compilation and report seal',
   counters='A=service attempts, F=single flips, E=A+F. Unlocked S. Caller credited for service, parent counts by changed destination.',
   order='condition, B, r, input 00/01/10/11, P2s P3s P2m P3m; filenames II-BB. condition refers to zero-based design array in contract.json. Each row has block_id=str(seed).',
   rates='dt in runs is duration per period. totals[region][period]=[f,a,child,parent,n_zero_service,max_gap,f/(168*m*dt),a/(14*m*dt),1e6*f/(12*a)]. Actual flips=f. ! means complement; m=region size.',
   cells='runs.cell_ref and board_ref=[file,offset,length] after gzip expansion; slow file = four periods in order all,pre,window,post; each slot of record is one physical cell in ascending c, struct <8I3d = f,a,child,parent,first_A,last_A,max_nonservice_run,flags,per_bit,per_slot,ppm. Flags bit0 max touches head, bit1 max touches tail, bit2 zero services. first/last zero if absent; -1.0 denotes NA for floating rates only. Integer gap excludes actual service attempts at either end.',
   edges='[E,A,F,z,q,l,r,x,y,out,raw_hex]; hash = SHA-256 of canonical compact ASCII event arrays with LF. kind 0 service target slot, 1 flip target global bit. changed maps only altered slice cells. votes for s indexed by channel then bit. frames: input key reader n_edges A F K why board_sha edges_sha.',
   prefix='earliest scored endpoint E of all 32 conditions x four inputs x four readers; reconstruct [E,A,F,kind,targets] JSON lines with LF, pre-Walker U_act high 53 bits in service target array, global bit in flip target array; same seed. alias_hash = SHA-256 of all cuts (little f64) then aliases (little i32).',
   nulls='inactive lock or uniform alias, no first error, empty group, zero time, zero service ratio denominator, undefined statistic or <19000 valid draws. See flags, exposure and reason columns.',
   sha256={v.relative_to(P).as_posix():digest(v) for v in inventory(P) if C not in v.parents})
 assert len(m['shards'])==640
 for s in m['shards']:assert m['sha256'][s['path']]==s['sha256']
 text=batch_report(m)
 lock('manifest.json',m)
 report=ROOT/'BATCH3_REPORT.md'
 with report.open('x') as stream:stream.write(text)
 sums(ROOT/'BATCH3_SHA256SUMS.txt',[report,ROOT/'PREREGISTRATION_v1.1.md',ROOT/'NEXT_FOR_GEMINI_b2.md']+[z for z in inventory(P) if C not in z.parents])
def clocks():
 b1=read(ROOT/'batch1/manifest.json');b2=read(ROOT/'batch2/manifest.json');b3=read(P/'manifest.json')
 t1=seconds('2026-12-24T15:44:53.986293+08:00',b1['clock_end'])
 costs=[[1,2572,t1,sum(v['events'] for v in b1['stages'].values()),sum(v['seconds'] for v in b1['stages'].values())],
 [2,b2['n_jobs'],b2['wall_seconds'],b2['events'],b2['pool_seconds']],
 [3,b3['execution']['n'],b3['wall_seconds'],b3['execution']['executed'],b3['execution']['seconds']]]
 assert sum(v[1] for v in costs)==13132
 total=sum(v[2] for v in costs)
 tab=table(['批','作业','正式环境事件','池秒','万事件/秒','门控至复核'],[[k,n,f'{e:,}',f'{s:.2f}',f'{e/s/10000:.2f}',duration(w)] for k,n,w,e,s in costs])
 return total,tab
def before_blind():
 verify_old()
 m=read(P/'manifest.json')
 for p,h in m['sha256'].items():assert digest(P/p)==h
 for l in (ROOT/'BATCH3_SHA256SUMS.txt').read_text().splitlines():
  h,p=l.split('  ',1);assert digest(p)==h
 # Only this launcher's cache can be removed. Check whitelist before unlinking.
 if C.exists():
  import re
  allowed=re.compile(r'(?:(?:6|10|14|18)_\d+(?:_\d+\.gz|\.json)|export(?:6|10|14|18)\.json|\d\d-\d\d\.frames)')
  assert not C.is_symlink() and C.parent==P
  assert len(list(C.glob('*_*_*.gz')))==6144
  for p in C.iterdir():assert allowed.fullmatch(p.name) or p.name=='clang',p
  assert not any(p.is_symlink() for p in C.rglob('*'))
  shutil.rmtree(C)
 assert not (P/'blind_receipt.json').exists()
 assert digest(ROOT/'NEXT_FOR_GEMINI.md')==digest(ROOT/'NEXT_FOR_GEMINI_b2.md')
 with (ROOT/'REPORT.md').open('x') as stream:stream.write(total_report(m))
 # Check a complete C3 candidate before external delivery. Refresh after receipt and handover.
 path=ROOT/'SHA256SUMS.txt'
 sums(path,inventory(ROOT));audit_c3(path)
 return m
def total_report(m):
 st,overview,verdict=brief();total,tab=clocks()
 h1=table(['B','H1 最大/最小权跨度范围','P2m 均 K','P3m 均 K'],[[row[0],row[1]+'–'+row[3],*row[4:]] for row in describe_cached_h1()])
 exposures={(int(r['id']),r['reader'],r['region'],r['period']):r for r in items('exposure') if r['B']=='18'}
 pairs={(int(r['id']),r['reader']):r for r in items('levels') if r['B']=='18'}
 slow=[]
 for f in st['families']:
  i=f['rows'][-1]['id'];phase='window' if f['window']=='window' else 'all'
  slow.append([label(f),*[cv(pairs[i,h]['K']) for h in READ[2:]],*[' / '.join(cv(exposures[i,h,l,phase]['ppm'],0) for l in [f['shape'],'board']) for h in READ[2:]]])
 sample=table(['5 倍工况','P2m 均 K','P3m 均 K','P2m 的 G / 全板 ppm','P3m 的 G / 全板 ppm'],slow)
 return f"""# 《一个会记得的世界》｜Round 51 全轮诊断报告

**上帝原子 1.0 冻结基线**　[合同 v1.1](PREREGISTRATION_v1.1.md) 下共 13,132 作业、210,112 个读口端点。合并同带设计后使用 6,153 个基础种子、36,918 个预留流入口。历史对照、指定单例、门控复跑均不额外增加独立样本。保留零绝对坐标、零全局时钟、零规则内尺寸上限、零外部免费燃料，未改 3797 字节 KERNEL。首错停机，后续恢复不改判。

## 一　基线能复现吗

能。0H 的 512 个历史作业、8192 个口、178078 条发沿和全部终板与冻结版逐项吻合。独立 0N 在 110000 ppm、25 圈封顶下，S 与 X 每宽各 64 环境。双主口相邻三段 ΔK 共 12 个单项和同时下限都为正。同时半宽 3.0625 圈，最小下限 0.3515625 圈，落在 S、P3m 的 6→10。B=18 新带满圈率跨口与噪声类型为 71.09%–89.84%。尺度收益能复现，有限样本离完全可靠仍有差距。旧 75% 口仅作对照。

[Batch 1 报告](BATCH1_REPORT.md) · [0H 与 0N 原表](batch1/0H_vs_0N.csv)

## 二　增宽收益在多大均匀噪声下反号

1A 两端均覆盖。按 [机械封存清单](batch2/selection.json) 独立执行 1B 的 27 点、每宽 32 新环境。30–70、110、130–210 千 ppm 三个连续区段分开判定。全族 162 项同时半宽 4.171875 圈，26 项为正，136 项含零，没有同时上限小于零的项。**六条有限尺寸交叉曲线都未封闭。** 180000 ppm 的双口四宽都出现样本全零，地板效应使差值归零，不能把低产当成反号。

![均匀噪声相图](batch2/phase.svg)

预定点 1B 的 110000 ppm 以首次失败为第 K+1 次尝试，满 25 圈右截尾。合并失效率 λ=Σδ/Σ(K+δ)，每个 B 等权拟合 ln λ=α−βB。P2m 的 β 为 0.364428 [0.324799, 0.413353]，有效 20000 次，R²=0.9921，最大绝对残差 0.2281。P3m 为 0.458289 [0.401864, 0.547589]，有效 19922 次，R²=0.9889，最大绝对残差 0.3011。两口在 97.5% β 区间及其余门槛下均与四宽指数下降相容。去首圈后 P2m 仅 17500 次有效，P3m 在 B=6 失效率为 1，两者都不能判定。仅四尺度且有截尾，不能主张渐近指数律或临界 p_c。

[Batch 2 报告](BATCH2_REPORT.md) · [逐圈风险](batch2/survival.csv) · [拟合与敏感性](batch2/fits.csv)

## 三　全板服务守恒时，局部失速从何处失效

{verdict}

{overview}

永久内部单格到 2.5 倍仍保住反转，有限窗方块到 1.5 倍仍保住反转。永久西列和永久 H2 在 3 倍时两口均 K 均大于 1，在 5 倍均进入样本低产，不能据此称临界倍率就是 5 或已确认落在 [3,5]。六族半宽均大于 1。有限窗 H2 族的半宽甚至超过了均匀对照的一项增益，未确认该族 s=1 反转也不推翻模块 0。

每行分别构造 48 项同时带。单边观察只能限定已见的档位。确认需双主口同段上限皆负，或 B=18 两口均 K 同时上限均不高于 1，左端还需六项同时下限全正且双口 B=18 下限都大于 1。样本低产只描述点值。全零和半宽大于 1 可以同时出现。

![失速倍率实测](batch3/matrix.svg)

{sample}

分子按翻位尝试、分母按自身服务尝试累计，观测比为 10⁶Σf/(12Σa)。上表永久工况用全程，有限窗用 300D 后到 600D 的暴露。父回写没有增加父格自身服务数。5 倍指原始权 0.2，经全板归一后理论格比为 110000/w。停止依赖轨迹，短时比值有选择效应。内部单格和内部方块的近区对主口完全不可见，富集 NA。外侧读口触发不等价于最早扰动位置。

{h1}

H1 四宽的双口均值都不超过 0.011 圈。H1 是整板随机权的极值跨度，不放入固定图样的倍率曲线。详见 [Batch 3 报告](BATCH3_REPORT.md)、[逐格 H1](batch3/H1.csv)、[富集检验](batch3/enrichment.csv) 与 [配对差](batch3/paired.csv)。

## 四　开局损伤与瞬态错字分别说明什么

**M1 配对拆因。** 锚点 874000018000、输入 00 的非法格 91、字 1691 及洞 135/111/247 与历史相符。64 环境四臂新带在 B=18 的均 K 如下。

| 口 | Ctrl | 仅非法 | 仅删格 | 叠加 | L_I | L_E | Γ |
|---|---|---|---|---|---|---|---|
| P2m | 22.512 | 22.016 | 0.098 | 0.094 | 0.496 | 22.414 | −0.492 |
| P3m | 22.453 | 21.789 | 0.043 | 0.090 | 0.664 | 22.410 | −0.711 |

删格相关两臂点值极低，均值损失主要集中在删格一侧。40 项同时半宽 2.46484375，无法确认任一伤臂均值上限≤1，未达到“单因足以打穿”或“双因协同打穿”条件。Γ=I+E−Ctrl−IE 的点值不支持超加性，地板效应可能遮蔽交互。删格数量随宽度变化，不能单独归因于宽度。

**运行中冻结。** 同带 870000018090、B=18、输入 00，M2 在 A=1360800 后锁格 238。A=1830683 时服务槽 29，子同值，父槽 10 由 3138 变成合法错字 3266，西口错票升至 10/18。离线撤父回到 9/18，本动作是此次过半的必要条件。A=1830688 的翻位命中位 118，槽 9 变为 2242，打散多数。其间 5 次服务、13 次翻位。A=1864446 才恢复正确多数，P2s 在 1864476 发正确沿。P2m 首错 data、零圈保持。

完整历史重放另按 25 圈对齐，M2 的短暂父写致错占全部首错 P2m 29/808、P3m 26/786，同带 S 为 23/720、19/723。两口占比差的单项配对区间均含零。B=18 的 M2−S 均 K 分别为 −2.129、−1.473 圈，配对单项区间均低于零。这条路径可以解释该单例，尚不能独立解释总体损失。

[四臂证据](batch1/factor/effects.json) · [逐动作见证](batch1/trace/witness.json) · [全样本分类](batch1/mechanism/summary.json)

## Round 52 建议与封存范围

1. 固定 1.0 为对照。若立项 2.0，优先分开考察慢区自身服务不足和删格后的恢复瓶颈。按本轮有观测对比的工况同带复验，对窗口未入险者保留全队列口径。新样本量、时间窗和阈值须另行预注册。
2. 把父刷新对合法错字的贡献列为独立机制问题，保留首错和撤父计票两套记录。评估候选局部规则时同步检查原有 NAND、扇出和双主口反转，禁止用恢复后读数替代首错。任何 2.0 改动均未在本轮验证。
3. 把低产、样本全零、反转证据不足与确认倒退分开。对未封闭边界，后续可单独预注册加厚环境与更有分辨力的低产检验，本轮不追加样本。

{tab}

按各批门控开始到内部复核结束相加为 **{duration(total)}**，不计批间等待、前置开发、报告归档和外部盲审。事件按环境计一次，第三批扣除快照已复用事件。各批 H_safe 与缺轨均为 0。Batch 2 首次离线检查脚本的变量重名已在该批修正，未更改数据。Batch 3 首轮离线复核因浮点末位比较中断，复核脚本修正后全部界限与整数判号一致。详见阶段报告。全轮按环境块重抽，每环境含四输入及同轨多口。历史复现与内部只读复核不代替 AGY #37。盲审范围为 60 个固定单输入、240 口，回传前没有外部核验结论。
"""
def describe_cached_h1():
 for b in SS:
  z=[float(x['span']) for x in items('H1') if x['B']==str(b) and x['cell']=='0']
  u=[cv(x['K']) for x in items('levels') if x['B']==str(b) and x['id']=='31' and x['reader'] in READ[2:]]
  yield [b,cv(min(z)),cv(sum(z)/len(z)),cv(max(z)),*u]

def final():
 path=ROOT/'SHA256SUMS.txt'
 prev=ROOT/'NEXT_FOR_GEMINI.md'
 assert digest(prev)==digest(ROOT/'NEXT_FOR_GEMINI_b2.md')
 snap=read(P/'blind_receipt.json');external=Path('/Users/wang/Documents/agy_blind_sandbox/round51/AGY-blind.zip')
 assert digest(external)==snap['zip_sha256'] and external.stat().st_size==snap['bytes']
 verify_old()
 # Confirm the provisional pre-dispatch snapshot before replacing it with the final C3 inventory.
 for l in path.read_text().splitlines():
  h,k=l.split('  ',1);assert digest(k)==h
 pre=digest(path)
 m=read(P/'manifest.json');st,overview,verdict=brief()
 total,tab=clocks()
 missing=[];undec=[]
 for f in st['families']:
  if not f['reversal']['confirmed']:missing.append(label(f)+' 倒退')
  if not f['confirmed_low']['confirmed']:missing.append(label(f)+' 低产')
  s=rng(v['s'] for v in f['rows'] if not (v['keep'] or v['reverse'] or v['confirmed_low']))
  undec.append(label(f)+' '+s)
 limits=next(l for l in (ROOT/'BATCH3_REPORT.md').read_text().splitlines() if l.startswith('未获反转'))
 urls=['REPORT.md','BATCH3_REPORT.md','BATCH3_SHA256SUMS.txt','batch3/manifest.json','batch3/gate_b3.json','batch3/stats.json','batch3/audit_readonly.py','batch3/audit.json','batch3/blind_receipt.json','NEXT_FOR_GEMINI_b2.md','PREREGISTRATION_v1.1.md','BATCH1_SHA256SUMS.txt','BATCH2_SHA256SUMS.txt']
 hashes=table(['对象','SHA-256'],[[f'`{p}`',f'`{digest(p)}`'] for p in urls]+[
  ['外部 AGY-blind.zip','`'+snap['zip_sha256']+'`'],['包内 cases.json','`'+snap['cases_sha256']+'`'],
  ['包内 BLIND_MANIFEST.sha256','`'+snap['blind_manifest_sha256']+'`'],
  ['SHA256SUMS.txt（投放前自验快照，非最终值）','`'+pre+'`'],
  ['SHA256SUMS.txt（最终版）','`shasum -a 256 SHA256SUMS.txt`，最终值随交付回执提供']])
 others=[v for v in inventory(ROOT) if v not in (path,prev)]
 base=sum(v.stat().st_size for v in others)
 length=sum(67+len(str(v.relative_to(ROOT)).encode()) for v in others+[prev])
 size=base
 for _ in range(5):
  text=f"""## 给 Gemini 的下一步建议

Round 51 三批已完成，优先独立复核 [全轮报告](REPORT.md) 与 [Batch 3 报告](BATCH3_REPORT.md)，随后按隔离协议启动 AGY #37。唯一外部盲包已在独立 sandbox 的 round51 目录就绪，文件名 AGY-blind.zip，{snap['bytes']:,} 字节。只给审计方该包，勿给本交接、报告、主仓源码或内部摘要。60 例、240 口、6 份完整事件摘要及 2 份附加追踪摘要待回传。准备就绪不代表通过。收到回传后才可逐项比对并披露差异。

### 关键证据

{verdict}

{overview}

“仅左端”或“仅右端”都未形成闭括区。单档未显著不代表临界。H1 的极值跨度另见 [逐格记录](batch3/H1.csv)。内部格发生的影响能传播，固定读口不能直接观察这些格。六族同时半宽均大于 1 圈，即使样本全零也无法确认低产。全轮 0N 复现双主口反转，均匀噪声下未定位六条有限交叉，110000 ppm 两口与四宽指数下降相容，去首圈后均不具备判定资格。M1 的删格相关均值低，但 40 项同时带未确认单因打穿或双因协同。870000018090 证明一次父刷新足以促成合法错字过半，未证明该机理主导所有失效。

{tab}

13,132 个作业，210,112 个终点。三批门控到内部复核耗时之和 **{duration(total)}**（{total:.2f} 秒），批间停顿与外部审核不计。第三批实算 {m['execution']['executed_rate']/1e4:,.2f} 万环境事件/秒。全轮目录 {len(others)+2} 个常规文件，逻辑占用 **{size:,} 字节**（{size/2**30:.3f} GiB），含本交接和最终清单，不含外部 ZIP。临时缓存已清理。

### 五项优先复算

1. 用 `shasum -a 256 -c SHA256SUMS.txt` 检查全轮，独立核对文件集合。复核合同和编译前缀、2H 八哨兵 128 口、16 次快照全状态及 1600 万次快路比较，查 B=6 早停继承与实际 RNG 消耗。
2. 在 round51 下执行 `/usr/bin/python3 -B batch3/audit_readonly.py`。复查 192 个种子在 32 工况的配对，6144 作业、98304 端点、640 分片及解压摘要，逐沿判首错并核对板、H_safe 和缺轨。只读脚本不生成新轨迹。
3. 从各口冻结时刻抽查 300D/600D 切分及同 A 翻位，重算每格 f、a、被动父回写和最大无服务间隔，核对 H1 权重、Walker 映射、G 与非 G、空风险集和同图样均匀对照。复算触发截面物理格的等分票、覆盖率和环境块富集区间。
4. 重新生成每宽 20000×48 环境索引，重建六个 48 项族、逐档守住/倒退/样本低产/确认低产、重入和括区，禁止事后替换同时带。复查抽样区间退化和零命中的单侧界。
5. 在隔离侧只读列 ZIP 根目录五个条目，核验 CRC、BLIND_MANIFEST 和案例清单。按合同检查 16+12+8+12+8+4 及 240 口、微观追踪范围，审查有无路径、内核源文、实测停点、答案或真值散列。verify_blind.py 仅做结构核验。待独立回传前不交换内部对照。

### 自查与范围

{limits}

共 {len(missing)} 个边界问题未封闭。首次离线复核因浮点求值顺序中断。按两种顺序复算后所有判号均一致，有限窗 H2 的 1.5 倍档有一项精确下限为零，保持未决。B=6 门控环境在快照前全停，门控未直接给出该宽活跃恢复的双轨证据。区间按环境近似自举，族间没有统一校正。独立脚本为本轮内部实现，不能代替外部重写。建议 Round 52 将慢区调度、静态擦除和父写错字分成独立机制假设，继续以 1.0 为对照。未进行 Git 发布。

### SHA-256 核验表

{hashes}

C3 只排除全轮清单本身，最终清单包含本交接的字节摘要，故交接正文无法再嵌入最终清单自身摘要。投放前快照在本交接更新及收据写入前验证，最终核验只认当前文件与外部回执。BATCH3_SHA256SUMS.txt 覆盖阶段封存时的数值证据、源码与阶段报告，后写的唯一盲包收据归入全轮清单。
"""
  n=base+len(text.encode())+length
  if n==size:break
  size=n
 else:raise RuntimeError('unstable size')
 prev.write_text(text)
 # Replace only the self-checked staging inventory, keeping its digest in the handoff.
 assert digest(path)==pre
 tmp=ROOT/'SHA256SUMS.pending'
 sums(tmp,others+[prev])
 tmp.replace(path)
 audit_c3(path)
 assert path.stat().st_size==length and sum(f.stat().st_size for f in inventory(ROOT))==size
 print('Final inventory',digest(path),'NEXT',digest(prev),'ZIP',digest(external))
if __name__=='__main__':
 assert Path.cwd()==ROOT and __debug__
 {'stage':stage,'report':before_blind,'final':final,'check':lambda:audit_c3(ROOT/'SHA256SUMS.txt')}[sys.argv[1]]()

