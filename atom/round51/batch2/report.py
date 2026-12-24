"""Generate the stage report, digest list and current handover, after the numerical seal."""
from finish import *
def write_reports():
 m=read('manifest.json')
 check_b1()
 assert all(sha(D/k)==v for k,v in m['sha256'].items())
 s=read('1B/stats.json');a=read('1A/stats.json');sel=m['exact_selection'];p=s['points']['110000']
 fitrows=[];details=[];deltas=[];risk=[]
 for h in M:
  z=p['ports'][h]
  for b in B:
   l=z['levels'][str(b)]
   details.append([h,b,fmt(l['K'][0]),l['counts'].get('KCAP',0),l['env0']['failed'],f"{l['events']}/{l['exposure']}",cv(l['lambda'],6),fmt(z['fit']['coef']['res'+str(b)][0]),fmt(l['lambda_no1'][0],6)])
   risk.append([h,b]+[f'{f}/{y} ({fmt(f/y if y else None,5)})' for start,end,f,y in l['segments'][:4]])
  for d in z['edges']:
   deltas.append([h,'→'.join(map(str,d['edge'])),cv(d['K']),f"[{fmt(d['sim'][0])}, {fmt(d['sim'][1])}]"])
  for key in ('fit','sensitivity'):
   fit=z[key];c=fit['coef'];fail=', '.join(fit['reasons']+[k for k,v in fit['checks'].items() if not v])
   fitrows.append([h,'1–25' if key=='fit' else '2–25',cv(c['beta'],6),c['beta'][3],fmt(c['exp_m4beta'][0]),fmt(c['R2'][0]),fmt(c['max_abs'][0]),fit['decision'],fail or '通过'])
 fits=table(['口','圈','β [97.5%]','有效重抽','exp(−4β)','R²','最大绝对残差','结论','未达项'],fitrows)
 curves=s['cross']['curves'];rows=[]
 for c in curves:
  seg=s['cross']['parts'][c['part']]
  title=str(seg[0]) if len(seg)==1 else f'{seg[0]}–{seg[-1]}'
  sign=' '.join('+' if v>0 else '−' if v<0 else '?' for k,v in c['signs'])
  rows.append([c['reader'],'→'.join(map(str,c['edge'])),title,chr(96)+sign+chr(96),brackets(c)])
 cross=table(['口','宽度','连续段 ppm','从左至右每 5000 ppm','p_cross / ppm'],rows)
 ncr=sum(len(c['brackets']) for c in curves);nneg=sum(x<0 for c in curves for _,x in c['signs']);npos=sum(x>0 for c in curves for _,x in c['signs'])
 total=s['family_size'];un=total-npos-nneg
 assert m['audit']['checks']['brackets']==ncr
 result=f"全族 {total} 项，95% 同时带半宽 **{s['half_width']} 圈**。{npos} 项为正、{nneg} 项为负、{un} 项含零。"
 result+=f"共 {ncr} 个有限交叉括区。" if ncr else "六条宽度对×读口曲线均未定位有限交叉括区。"
 result+=('同向重叠候选见 1B/stats.json 的 cross.common。' if s['cross']['common'] else '两口无共同候选区间。')
 verdict='两主口均与四宽指数下降相容。' if p['both_compatible'] else '未满足两主口同时与四宽指数下降相容的判据。'
 verdict+=' '.join(h+' 为 '+p['ports'][h]['fit']['decision']+'。' for h in M)
 verdict+=' 去首圈后 P2m 只有 17500 次有效重抽，P3m 在 B=6 的 λ=1，两口均不具备判定资格，不能把主检验结论延伸到排除启动失败的情形。'
 assert nneg==0 and npos==26 and p['both_compatible'] and all(p['ports'][h]['sensitivity']['decision']=='INELIGIBLE' for h in M)
 result+=' 110000 ppm 时，两口的 6→10 同时区间均含零，10→14、14→18 均为正。180000 ppm 四宽双主口的受限均 K 全为零，宽度差也为零，无法提供负号一侧的证据。'
 selected="""1A 粗扫 10 点，960 作业。B=18 的 30000 ppm 两主口均为 96/96 满圈，210000 ppm 的 P2m、P3m 均 K 分别为 1/96、0/96，两端均覆盖。四口三段差共触发 26 次单端为零、4 次异号、3 次跨零平台，B=18 两主口另有 2 次跨均 K=1。并集加预定点后，1B 为 **30000–70000、110000、130000–210000 ppm**，两段均含端点且步长 5000。27 点、3456 个全新作业。75000–105000 及 115000–125000 未测 1B，110000 是孤立点。"""
 times=f"""正式作业 {m['n_jobs']:,} 个，合计 {m['events']:,} 个环境事件。8 进程池两段合计 {m['pool_seconds']:.2f} 秒（{duration(m['pool_seconds'])}），**{m['pool_events_per_second']/10000:,.2f} 万事件/秒**。门控开始至独立离线复核结束共 {m['wall_seconds']:.2f} 秒（{duration(m['wall_seconds'])}），含封存选点及等待，统计与仿真有重叠，不计最后报告写入和摘要核对。"""
 deg=[];status=[]
 for name,st in [('1A',a),('1B',s)]:
  for h in M:
   pts=[v['ports'][h] for v in st['points'].values()]
   fields=[l for pt in pts for l in pt['levels'].values()]
   zero=sum(l['K'][0]==0 for l in fields);full=sum(l['K'][0]==25 for l in fields)
   const=sum(l['K'][4] for l in fields)
   na=sum(t['Y']==0 for l in fields for t in l['km'])
   ss=collections.Counter(z['fit']['decision'] for z in pts)
   deg.append([name,h,len(fields),full,zero,const,na,ss['COMPATIBLE'],ss['NOT_COMPATIBLE'],ss['INELIGIBLE']])
  for q in sorted(map(int,st['points'])):
   v=st['points'][str(q)];line=[name,q]
   for h in M:line+=[' / '.join(fmt(v['ports'][h]['levels'][str(b)]['K'][0],3) for b in B)]
   line+=[v['grade'],','.join(map(str,v['all_zero'])) or '—']
   status.append(line)
 limits=table(['批','口','格数','全满','全零','K 自举常数','Y=0 圈格','相容点','不相容点','不具资格点'],deg)
 lines=[]
 for name,x in m['index'].items():
  lines.append([name,x['jobs'],f"{x['events']:,}",fmt(x['seconds'],2),fmt(x['events']/x['seconds']/10000,2),fmt(x['statistics_seconds'],2),m['audit']['checks'][name]['ports'],m['audit']['checks'][name]['edges']])
 jobs=table(['批','作业','环境事件','池秒','万事件/秒','统计秒','端点','发沿'],lines)
 gate=read('gate_b2.json')
 assert len(sel['selected'])==27 and sel['selected']==list(range(30000,70001,5000))+[110000]+list(range(130000,210001,5000))
 assert collections.Counter(e['kind'] for e in sel['reasons'])==dict(one_zero=26,opposite=4,zero_platform=3,mean_K_at_one=2)
 assert [sel['coverage'][h]['low_cap_count'] for h in M]==[96,96] and [sel['coverage'][h]['high_K_sum'] for h in M]==[1,0]
 assert sum(t['plans'] for t in gate['fast'])==32000000
 shards=m['shards'];size=sum(f.stat().st_size for f in inventory())
 budget=6144*39580000/m['pool_events_per_second']/60
 cost=f"""若后续 Batch 3 每作业按 Batch 1 的 3958 万事件作量级估计，按本批吞吐率，6144 作业的仿真约 {budget:.1f} 分钟。慢格计数、窗口快照、热降频、统计与归档都可能改变实际用时。"""
 caution=f"""首次离线复核在 1B 的 110000 ppm 处中断，复核脚本将读口索引与风险分段终点用了同一变量，导致负移位。分开变量后从头复核通过，未改仿真、统计、选点或原始分片。H_safe=0，缺轨、重复作业和补种均为 0。存在全满、全零及退化区间。零失败环境的单侧 95% 上限在 n=24、32 时分别为 {1-.05**(1/24):.2%}、{1-.05**(1/32):.2%}，不能据全满推断风险恒为零。表中格为 p×B，圈格另含 t，末三列按 p 计主拟合。有效次数不足、失败环境少于 5、λ 取边界或没有变化时均不作通过判定。"""
 instructions="""在 round51 下依次执行 `shasum -a 256 -c BATCH1_SHA256SUMS.txt`、`shasum -a 256 -c BATCH2_SHA256SUMS.txt`、`/usr/bin/python3 -B batch2/audit_readonly.py`。复核脚本只读，独立用 Python 标准库重判逐沿与首停、终板摘要、端点整数表和选点，重建自举索引，复算全部 ΔK 区间、同时带、括区、逐圈风险及生存点值、λ 与去首圈 λ 区间，各点 β 区间和 1B 的 110000 ppm 逐圈与分段区间。浮点交叉实现采用相对 2×10⁻¹¹、绝对 2×10⁻¹² 容差。门控的板和历史字段可重核，快路逐服务断言在原执行期间完成，离线只核门控证据。离线检查不重放全部物理事件，也未独立重算其他 p 的每一项置信限。"""

 report=f"""# 《一个会记得的世界》｜Round 51 · Batch 2 均匀噪声相图

{result}

**预定点 1B · 110000 ppm**　{verdict} 本报告只涉及 B=6、10、14、18 的 S 模式和 25 圈右截尾。有限宽括区、低产区和渐近临界阈值 p_c 分开处理。

![两主口的受限均 K 与同时带符号](batch2/phase.svg)

## 1　门控和选点

- [回归门控](batch2/gate_b2.json) 于 {gate['end']} 通过，用时 {gate['seconds']:.3f} 秒。0H 的 S、r=0,1 共 8 作业，128 口的种子、发沿摘要、停点、计时和终板解压字节与 Batch 1 零差异。随后两极端噪声四宽各 100 万次服务、合计 3200 万次 plan 与原生 change 比较，写集和结果零差异。测试流 m=9 只供双轨测试，不计正式样本。
- 内核前 3797 字节 `{m['build']['prefix']}`，合同 `{m['build']['contract']}`。仅在内核外扩展 p_ppm。110000 保留 1.32、2.32，其他值先算整数 12p_ppm 再除 1000000.0，按单翻系数与总系数的比值切分。8 个常驻 C99 进程，每作业先清空 JobState。{m['build']['cpu']}，{m['build']['os']}，Python 3.9.6，{m['build']['cc'].splitlines()[0]}，`{' '.join(m['build']['flags'])}`。
- {selected}
- 1A 落盘于 {m['index']['1A']['end']}，选点封存于 {sel['sealed_at']}，1B 开始于 {m['index']['1B']['start']}。[selection.json](batch2/selection.json) 文件 SHA-256 为 `{m['selection_sha256']}`，排序后整数数组紧凑 JSON 加 LF 的摘要为 `{sel['selected_sha256']}`。扫描按四口未舍入圈数和的整数差判符号，双零不直接触发，只有两主口使用低产条款。未合并 1A、0N 或历史百圈。

## 2　有限宽度交叉

{cross}

`+` 为同时下限大于 0，`−` 为同时上限小于 0，`?` 为未决。每个连续段按相邻已定号点取异号闭区间，并保留中间未决点。单侧、全未决与孤立点均未封闭。不能跨缺点连线，点估计变号也不足以确认。即使出现离散括区，连续过零仍需连续性假设。

**110000 ppm 的相邻尺度差**

{table(['口','宽度','ΔK [单项 95%]','同时 95%'],deltas)}

每环境先等权四输入。四口、四输入共享块，不当作独立重复。1A 每宽 24 个环境，1B 每宽 32 个。Python 3.9.6 以 `R51|boot|批次码|p千ppm|B` 的 UTF-8 SHA-256 大端整数初始化 random.Random，逐宽独立生成 20000×n 个 int(n×random())，按重复号对齐。C99 重建估计量。常规区间取双侧 95% 百分位，N 有效时取第 ceil(qN) 小，N 小于 19000 时缺省。1B 所有 27×2×3 项每轮取最大绝对偏差，再取第 19000 小作统一半宽，不裁边。族带为近似覆盖。

## 3　110000 ppm 的生存与指数检验

{table(['口','B','均 K','满圈/128','失败环境/32','δ/L','λ [95%]','对数残差','去首圈 λ'],details)}

{table(['口','B','t=1','t=2–5','t=6–15','t=16–25'],risk)}

分段格为失败次数/暴露次数（比率）。首错 order、tie、data 或 timeout 记 δ=1，尝试 t=K+1，启动前失败归第 1 次。KCAP 完成 25 圈，记 δ=0。L=K+δ，Y_t 为 L≥t 条数，h_t=d_t/Y_t。S_t 累乘 1−h_t，归零后保持零，风险集为空则 h_t 缺省。所有口均核对 ΣS_t=均 K。λ=Σδ/ΣL 只作合并摘要，不假设各圈风险恒定。逐点自举区间不提供整条曲线的同时覆盖。敏感性行去掉首圈的暴露和失败。

{fits}

等权 OLS 拟合 ln λ=α−βB，四宽全部纳入，不加伪计数。1B 的 110000 两主口 β 取双侧 97.5%，其余含旧口为探索性 95%。原样本各宽须有至少 5 个失败环境、暴露正、0<λ<1、总平方和正。重抽只看 λ 与总平方和。通过要求有效重抽至少 19000、β 下限大于 0、R²≥0.95、最大绝对对数残差≤ln(1.5)≈0.405465。去首圈行不替换主结果。仅四个尺度，残差自由度为 2，无法排除幂律或确认无限尺度的指数律。

## 4　完整扫描与限制

{limits}

{caution}

{table(['批','ppm','P2m 均 K（6 / 10 / 14 / 18）','P3m 均 K（同序）','单项判级','双口样本全零 B'],status)}

单项判级仅供与 R50 比较。双主口六段下限均为正记 SURVIVED，同段双口上限均为负或同宽双口样本全零记 BROKEN，其余记 DEGRADED。按未舍入数值判定。样本全零与区间含零的含义不同。

## 5　核算和证据

{jobs}

{times} 计时从 {m['start']} 至 {m['end']}。按每个环境 E=A+F 只计一次，池计时含通信、核验、压缩写盘。离线复核用时 {m['audit']['seconds']:.2f} 秒。{len(shards)} 个压缩分片，最大 {max(x['bytes'] for x in shards)/2**20:.3f} MiB，合计 {sum(x['bytes'] for x in shards):,} 字节。batch2/ 文件合计 {size:,} 字节，按文件长度统计。{cost}

- [清单](batch2/manifest.json) 含编译、配对与种子账本、每片行数及压缩前后摘要。作业顺序和耗时见 [1A](batch2/1A/stage.json) 与 [1B](batch2/1B/stage.json)。env 中 prefix_key 是带标识与截止事件的摘要，不能当成逐动作散列。无失速或注伤的字段留空。runs 中 edges_sha 对该停口逐沿 event 数组的规范 JSON 行求摘要，board_ref 为相对 batch2 的路径、解压后偏移、长度。板为槽序小端 uint16。edges.event 依次为 E、A、F、侧、相位、左右票、左右一票、输出、原始截面。逐沿另附期望值、动作、目标、实变集。两阶段各自的 frames.sha256 按批次、S、j、B、r、输入组成首列，随后为读口、发沿数、A、F、K、停因、板摘要与沿摘要。
- [端点及输入分表](batch2/endpoints.csv) 同时报所有端点与失败内原因比例，输入列按文本读入。[估计与分段](batch2/levels.csv)、[逐圈](batch2/survival.csv)、[相邻差](batch2/edges.csv)、[主拟合和去首圈](batch2/fits.csv)、[判级](batch2/grades.csv) 覆盖四口。详见 [1A 统计](batch2/1A/stats.json) 与 [1B 统计](batch2/1B/stats.json)，向量为点值、下限、上限、有效数、有效重抽是否全同。分母为零、拟合无定义或有效次数不足的相应字段为 NA/null，原因见风险集、有效数、reasons 与 checks。
- [独立复核记录](batch2/audit.json) 和 [只读脚本](batch2/audit_readonly.py)。{instructions}
- 禁止原地重跑写入脚本。若另获授权再现本批，在与原布局一致且输出为空的副本下，以 `/usr/bin/python3 -B` 依次执行 batch2/launch.py、batch2/analyse.py 1A 1B、batch2/finish.py、batch2/report.py。计时、编译产物和带时间戳的文件摘要随机器与执行变化。未运行模块 2 新带，未制作 AGY 包，未执行 Git 发布操作。
"""

 paths=[root/p for p in ('BATCH1_SHA256SUMS.txt','NEXT_FOR_GEMINI_b1.md','PREREGISTRATION_v1.1.md','BATCH2_REPORT.md')]+inventory()
 target=root/'BATCH2_REPORT.md';sums=root/'BATCH2_SHA256SUMS.txt';nextdoc=root/'NEXT_FOR_GEMINI.md'
 assert not target.exists() and not sums.exists() and sha(nextdoc)==m['previous_handover']
 target.write_text(report)
 entries=[(file.relative_to(root).as_posix(),sha(file)) for file in sorted(paths)]
 sums.write_text(''.join(f'{h}  {path}\n' for path,h in entries))
 for path,h in entries:assert sha(root/path)==h
 entries.append((sums.name,sha(sums)))
 nexttext=f"""## 给 Gemini 的下一步建议

请先在 Round 51 目录独立复核 [Batch 2 报告](BATCH2_REPORT.md) 与 [相图](batch2/phase.svg)。本次只完成模块 1。建议复核通过并获单独放行后，按 v1.1 原网格启动 Batch 3 的 6144 个模块 2 作业。优先检查 300D 快照包含每格计数和全部 RNG 状态，跨机须先复现 2H 八哨兵。未补扫空档、未启动 Batch 3、未建立盲包、未提交或推送 Git。

### 实测结论

{selected}

{result} “?” 表示同时带含零。孤点、同号或未决不能封闭边界。请勿将低产区或有限宽结果推作渐近 p_c。

{cross}

**1B · 110000 ppm**　{verdict}

{fits}

{times} {cost}

{jobs}

### 五项优先独立复核

1. **回归门控**　核对 v1.1、3797 字节内核和编译选项。以 batch1/runs 和 boards 的 0H 原片核对 8 作业 128 口；检查两档各四宽百万服务的逐写断言、32,000,000 次比较、快路命中与门控完成时间。
2. **机械选点**　从 1A 的 960 作业按整数 K 和重建四口三段差、零平台及两主口低产触发，比较 35 条理由、固定点、27 点清单和封存顺序。选点数组摘要 `{sel['selected_sha256']}`。
3. **同时带与交叉**　只从 1B 各宽 32 环境重建 20000 轮整块索引。核对 162 项最大绝对偏差的第 19000 小、所有符号及连续区段，不跨缺测点匹配。
4. **风险与拟合**　从首错重建 L、Y、d、S，逐格核对 ΣS=均 K、分段 λ 和去首圈 λ。对 110000 两主口重拟合四宽，检查失败环境数、β 双侧 97.5% 区间、有效次数、R² 及最大残差。去首圈结论单列。
5. **完整性**　检查 4416 个独立作业、70656 个端点、148 个压缩分片及解压散列。逐沿重判停因，核对终板定位、H_safe、缺失、重复、零分母和截尾，复验 Batch 1 的 110 项清单。

{instructions}

### 诚实自查

{caution} 指数关系只评估原四宽，无法据此排除其他函数形式。预定点结论与各探索点分开保留，详见 [全部拟合](batch2/fits.csv)。

{limits}

### SHA-256 核验表

以下路径均相对 round51/，已逐文件回读。阶段清单覆盖 batch2/ 全部文件、报告、合同、旧交接备份和 Batch 1 清单。清单自身摘要在下表列出，当前交接不自引。

{table(['文件','SHA-256'],[(chr(96)+path+chr(96),chr(96)+h+chr(96)) for path,h in entries])}
"""
 nextdoc.write_text(nexttext)
 assert nextdoc.read_text()==nexttext
 print('Checksums',len(entries)-1,'entries',sha(sums),'handover',sha(nextdoc))
if __name__=='__main__':write_reports()

