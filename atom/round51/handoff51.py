"""Write the stage-specific receipt only after integrity checks."""
from report51 import *
def produce(extra):
 t=timing();cost,events,seconds=report_cost();z=hazard()
 p=read(BATCH/'trace/witness.json')
 c=read(BATCH/'factor/effects.json')
 rows=read(BATCH/'mechanism/summary.json')['results']
 def ratio(label,port):
  row=next(q for q in rows if q['B']==0 and q['condition']==label and q['set']=='all' and q['reader']==port)
  x=row['counts']
  return f"{x['parent_short']}/{x['failed']} ({x['parent_short']/x['failed']:.2%})"
 body=stage_report()
 body=body.replace('## 5　成本、边界和复核入口',extra+'\n\n## 5　成本、边界和复核入口')
 Path('BATCH1_REPORT.md').write_text(body)
 files=hashes()
 sums=table(['相对路径','SHA-256'],[['\x60'+str(f)+'\x60','\x60'+digest(f)+'\x60'] for f in files])
 scope=table(['外部只读输入','SHA-256'],[['\x60'+f+'\x60','\x60'+h+'\x60'] for f,h in FILES.items() if f.startswith('..')])
 outcomes=table(['条件','P2m 父短/全部首错','P3m 父短/全部首错'],[[label,ratio(label,'P2m'),ratio(label,'P3m')] for label in (*ARMS,'S','M2')])
 doc=f"""## 给 Gemini 的下一步建议

先核验本页与 [Batch 1 阶段报告](BATCH1_REPORT.md)，再决定是否放行 Batch 2 的 1A。当前范围严格止于 Batch 1。1A/1B、模块 2 新带、AGY 打包及 Git 发布均未执行。本页取代上一轮交接，旧版原样保存在 [NEXT_FOR_GEMINI_v1.md](NEXT_FOR_GEMINI_v1.md)。

### 本批结论

- [v1.1](PREREGISTRATION_v1.1.md) 在新增轨迹前封存，v1 未改。模块 2 后续每宽 32 工况 × 48 环境，完整网格上限 7,433 个种子、44,598 个流入口、14,412 个作业。本批 1,545 个不同基础种子，2,572 个作业，{z['ports']:,} 个正式读口终点。
- 快路 1,600 万次计划、快照 8/8、0H 加 2H 共 8,320 口比对全通过。0H 统计区间 72/72 一致。0N 独立新带的 12 个 ΔK 单项及同时下限均为正，最小同时下限 0.3515625 圈。新带的 X/P2m 在 B=18 满圈率比历史多 13.28125 个百分点，属未校正的带间波动。
- M1 锚点 00 含删格的两臂（E 与 IE）双口零圈。B=18 新批 P2m/P3m 均 K，Ctrl 为 22.512/22.453，I 为 22.016/21.789，E 为 0.098/0.043，IE 为 0.094/0.090。Γ 为 −0.492/−0.711。40 项同时半宽 {c['sim_radius']}，未确认单因打穿或联合协同。IE 在新带 B=6 的 P2m 共完成 2 圈，故原口径为 DEGRADED，未复现外审同宽双口全零。E 在 B=6 双口全零，原口径 BROKEN。
- 全部历史 S/M2 逐项复现。种子 870000018090 的六个 M2 原始板 SHA-256 与锁定记录一致。A=1830683 槽 29 父写让错字 3266 达 10 票，撤父后剩 {p['micro']['undo_all']} 票。A=1830688、F=2418323 翻位 118 打散多数。P2m 正式 K=0，后续恢复只作诊断。下表按四宽计数合并，同口单列。

{outcomes}

{extra}

### 本机成本与放行判断

{cost}

累计作业池 {clock(seconds)}，实际均速 {events/seconds/10000:,.2f} 万环境事件/秒。阶段墙钟 {clock(t['wall'])}，包括验收、组间检查、统计与交叉核验。batch1/ 封存数据 {t['bytes']:,} 字节（{t['bytes']/2**20:.2f} MiB）。详细计算口径见阶段报告。

建议通过下列五项审核后单独放行 Batch 2。先跑 1A 的 960 作业，按 v1.1 的机械规则生成并锁定 selection.json，再启动 1B 的 128×选点数作业。独立种子，不混入 0N。按本批平均成本，Batch 2 粗估 {seconds/2572*1088/60:.1f}–{seconds/2572*5696/60:.1f} 分钟，Batch 3 新带约 {seconds/2572*6144/60:.1f} 分钟，另留统计、日志和热降频余量。现有引擎只交付本批驱动与验收，下一批仍需实现并核验 p 参数、选点逻辑，不能直接以 110000 ppm 代码替代。若异机合并，先核 2H 八哨兵，在各批 manifest 登记硬件与编译环境。

### 五项优先独立复算

1. 在 round51 下执行 \x60shasum -a 256 -c BATCH1_SHA256SUMS.txt\x60。静态提取 3,797 字节 KERNEL，两份 SHA-256 均应为 \x60{KERNEL}\x60。复核 batch1/gate1.json、gate2.json、gate3.json，重点核仅父写与整板全停。B=6 两例均为继承，不充作活跃恢复。
2. 用纯标准库 \x60/usr/bin/python3 -B audit_archive.py 0\x60 从 0N 分片独立重抽，核对 12 个区间和 3.0625 同时半宽。再查历史 S 原子模式和 X 同格四翻的边际及 0H_vs_0N.csv 的首因差。
3. \x60/usr/bin/python3 -B audit_archive.py 3\x60 复算 40 项同时带。核对 factor/anchor.json、effects.csv、witness.csv，重点检查洞序列、同带同输入、Γ 符号、C=0 分母和非单调恢复。不得将大损失替换成低产上界判据。
4. \x60/usr/bin/python3 -B audit_archive.py 4\x60 从两个压缩动作片还原 S/M2 的六个时点。核 trace/witness.json 中槽 8–14 旧父读集、写集合、单撤和合撤、连续 18 个事件及恢复时间。A 不是唯一动作编号，应同时比较 F 和 E。
5. 逐读口从 mechanism/ 分片重建 parent_short、parent_other、残码、直接翻位、子写/混合、order 和 timeout。按 25 圈截断 S 后再比较 M2，区分所有轨迹和注伤在险者，核对边际频率、暴露交叉表及配对区间。脚本是本地内部交叉复核，尚未接受独立 AGY 盲审。

### 诚实自查

H_safe={z['H_safe']}，未解释的 data 直接触发={z['unexplained']}，历史回放漏项 0。这里的未解释计数不覆盖未知的上游因果。单次撤父仅验证该次过半是否需要父写。阈值 16 个服务增量、D 的诊断窗和既有锚点均限制解释。历史外审与新带 IE 的等级差异、未校正带间波动及 40 项带过宽已在报告中列明。无渐近阈值结论。

### 完整摘要表

路径相对本目录。表覆盖合同、全部源码、报告、逐阶段验收、统计表、索引与所有压缩分片。解压后 SHA-256 另见每批 files_*.json、trace/witness.json 和 manifest.json。阶段清单排除自身与本交接单以避免自引用。本页本身的原文件 SHA-256 另由交付消息列出。全轮 SHA256SUMS.txt 留至 Batch 3。

{scope}

{sums}
"""
 Path('NEXT_FOR_GEMINI.md').write_text(doc)
 print(digest('NEXT_FOR_GEMINI.md'),digest('BATCH1_REPORT.md'))

