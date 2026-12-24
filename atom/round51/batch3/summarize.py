"""Human-readable Batch 3 and Round 51 reports from the immutable numeric tables."""
from launch import *
import csv,math,html
zh={'center':'内部单格','square':'内部方块','west':'西列','border':'H2 边带','uniform':'均匀','H1':'H1'}
def label(f):return zh[f['shape']]+(' · 永久' if f['window']=='permanent' else ' · 有限窗')
def table(header,rows):
 def line(x):return '| '+' | '.join(map(str,x))+' |'
 return '\n'.join([line(header),line(['---']*len(header))]+[line(row) for row in rows])
def cv(x,n=3):return 'NA' if x is None or x=='NA' else f'{float(x):.{n}f}'
def rng(t):
 return '、'.join(str(x) for x in t) or '无'
def bounds(q):
 hits=['['+str(y['lo'])+', '+str(y['hi'])+']' if y['lo'] is not None else '仅右端 '+str(y['hi']) for y in q['hits']]
 if q['open_from'] is not None:hits.append('仅左端 '+str(q['open_from']))
 return '，'.join(hits) or '未定位'
def items(path):
 with (P/(path+'.csv')).open() as f:yield from csv.DictReader(f)
def svg(st):
 out=['<svg xmlns="http://www.w3.org/2000/svg" width="1210" height="670" viewBox="0 0 1210 670" role="img">',
 '<title>固定空间失速，双主口均 K 和 48 项同时带判定</title><rect width="1210" height="670" fill="#fafbfc"/>',
 '<g font-family="PingFang SC,Noto Sans CJK SC,sans-serif">']
 def text(x,y,s,size=15,weight=400,fill='#142e42',anchor='start'):
  out.append(f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(s))}</text>')
 def box(x,y,w,h,c):
  out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{c}"/>')
 text(38,48,'Round 51   /   固定空间失速',27,700)
 text(38,80,'每格为 B = 18 的受限均 K（P2m / P3m）。色条对应双主口的判定，空白间隙不作插值。',16)
 text(38,125,'格局 / 时窗',16,600)
 for i,s in enumerate([1]+levels):text(300+154*i,125,'s = '+str(s),16,600,anchor='middle')
 for j,f in enumerate(st['families']):
  y=141+j*72
  text(38,y+27,label(f),16,600);text(38,y+50,'半宽 '+cv(f['half_width'])+' 圈',13)
  for i,r in enumerate(f['rows']):
   color,title=('#a13a2b','确认倒退') if r['reverse'] else ('#a13a2b','确认低产') if r['confirmed_low'] else ('#00736b','保住反转') if r['keep'] else ('#926011','样本低产') if r['sample_low'] else ('#506372','未决')
   x=228+154*i
   box(x,y,144,64,'#eaf0f4');box(x,y,144,5,color)
   text(x+72,y+30,' / '.join(cv(t[0],2) for t in r['bands'][-2:]),16,600,anchor='middle')
   text(x+72,y+52,title,13,500,color,'middle')
 text(38,606,'每行单独校正 48 项。均匀对照共用同一批数据，半宽随行变化。多重标记详见报告。',15)
 text(38,637,'有限窗为 300D < A ≤ 600D。样本低产只要求两口均值不超过 1 圈，确认低产还要求同时上限不超过 1。',15)
 out.append('</g></svg>')
 (P/'matrix.svg').write_text('\n'.join(out)+'\n')
def brief():
 st=read(P/'stats.json')
 fam=st['families']
 rows=[];hits=[];first=[];sample=[];missing=[]
 for f in fam:
  q=f['rows'];name=label(f)
  switches='、'.join(f'{a}→{b}'+('进入' if v else '退出') for a,b,v in f['sample_switches']) or '无'
  rows.append([name,cv(f['half_width'],5),rng(v['s'] for v in q if v['keep']),bounds(f['reversal']),bounds(f['confirmed_low']),switches])
  if any(v['sample_low'] for v in q):sample.append(name+' '+rng(v['s'] for v in q if v['sample_low']))
  for k,title in [('reversal','确认倒退'),('confirmed_low','确认低产')]:
   if f[k]['confirmed']:hits.append(name+' '+title+' '+bounds(f[k]))
   else:missing.append(name+' '+title)
  first.extend([name+' '+str(r['s']) for r in q if not r['keep'] and not r['reverse'] and not r['confirmed_low']])
 overview=table(['格局','同时半宽','保住反转 s','确认倒退括区','确认低产括区','样本低产切换'],rows)
 verdict=f"六组格局与时窗分别校正同时带。确认倒退和确认低产合计 12 个边界问题，{len(hits)} 个得到闭括区，{len(missing)} 个未定位。"
 if hits:verdict+='已定位的结果为'+ '；'.join(hits)+'。'
 verdict+='满足样本低产的工况及倍率为'+('、'.join(sample) or '无')+'。'
 return st,overview,verdict
def describe():
 st,overview,verdict=brief()
 rows=[];actual=[];loc=[];h1=[];under=[];cuts=[];defs=[]
 exposures={(int(r['id']),int(r['B']),r['reader'],r['region'],r['period']):r for r in items('exposure')}
 levels0={(int(r['id']),int(r['B']),r['reader']):r for r in items('levels')}
 for f in st['families']:
  for v in f['rows']:
   i=v['id'];name=label(f);p=v['bands'];t=lambda x:'是' if x else '—'
   flags=[t(v[x]) for x in ['keep','reverse','sample_low','confirmed_low']]
   rows.append([name,v['s'],i,' / '.join(cv(x[0]) for x in p[:3]),' / '.join(cv(x[0]) for x in p[3:6]),
    ' / '.join(cv(x[0]) for x in p[-2:]),' / '.join(cv(x) for x in v['loss18']),*flags,st['grades'][i]['grade']])
   for j,metric in enumerate(st['order']):
    cuts.append([name,i,v['s'],metric,*p[j]])
   if not v['keep'] and not v['reverse'] and not v['confirmed_low']:under.append((name,v['s']))
   if v['s'] in (1,2,5):
    period='window' if f['window']=='window' else 'all'
    q=[]
    for h in READ[2:]:
     zz=[exposures[i,18,h,k,period] for k in (f['shape'],'!'+f['shape'],'board')]
     q.append(' / '.join(cv(x['ppm'],0) for x in zz))
    actual.append([name,v['s'],*q])
 for b in SS:
  span=[float(x['span']) for x in items('H1') if int(x['B'])==b and int(x['cell'])==0]
  assert len(span)==48
  h1.append([b,cv(min(span)),cv(sum(span)/48),cv(max(span)),*[cv(levels0[31,b,h]['K']) for h in READ[2:]]])
 for label0 in dict.fromkeys(n for n,_ in under):
  defs.append(label0+' '+rng(v for n,v in under if n==label0))
 def abbr(row,k):return cv(row[k])+' ['+cv(row[k+'_lo'])+', '+cv(row[k+'_hi'])+']'
 for r in items('enrichment'):
  if int(r['B'])==18 and (int(r['id']) in (0,15,20,30)) and r['shape'] in ('west','border'):
   loc.append([zh[r['shape']],r['id'],r['reader'],cv(r['coverage']),cv(r['failure_near']),cv(r['edges_near']),abbr(r,'delta'),r['verdict']])
 from statistics3 import save_csv
 save_csv('simultaneous',[dict(zip(('profile','id','s','metric','estimate','low','high'),x)) for x in cuts])
 near=collections.Counter(r['verdict'] for r in items('enrichment'))
 invalid=collections.Counter(r['reason'] for r in items('enrichment') if r['verdict']=='NA')
 kzero=sum(float(x['K'])==0 for x in levels0.values())
 kconst=sum(x['K_constant']=='True' for x in levels0.values())
 kfull=sum(float(x['K'])==25 for x in levels0.values())
 zeros=sum(int(x['zero_cells']) for x in exposures.values() if x['period']=='all' and x['region']=='board')
 n0=sum(x['ppm']=='NA' for x in exposures.values())
 caution=f"""未获反转、倒退或低产确认的各档（含仅样本低产）为{'，'.join(defs) or '无'}。内部单格和方块的近区与读口可见格没有交集，富集判定为 NA。四口共 512 个工况×宽度×读口格，均 K 自举全同 {kconst} 格，其中样本全零 {kzero} 格、全满 {kfull} 格。全零时“环境中任一输入至少完成一圈”的单侧 95% 上限为 {1-.05**(1/48):.4%}。全满时同一上限适用于任一输入失败。全程累计 {zeros} 个端点×格无自身服务，含空时段的组别汇总有 {n0} 行 ppm 无定义。H_safe=0，缺轨=0。"""
 return locals()
def batch_report(m):
 v=describe()
 st,overview,verdict=v['st'],v['overview'],v['verdict']
 gate=read(P/'gate_b3.json');z=m['execution'];g=m['audit'];n=g['checks']['counts']
 trace=table(['格局','s','ID','P2m 三段 ΔK','P3m 三段 ΔK','B18 均 K','B18 损失','守','退','样低','确低','单项'],v['rows'])
 exp=table(['格局','s','P2m（G / 其余 / 全板）','P3m（同序）'],v['actual'])
 h1=table(['B','最小跨度','平均跨度','最大跨度','P2m 均 K','P3m 均 K'],v['h1'])
 loc=table(['格局','ID','口','覆盖率','首错近区','沿近区','差 [95%]','判定'],v['loc'])
 win=table(['ID','口','过 300D','过 600D','窗前失败','窗内失败','窗后失败','过 300D 者窗内失败率'],
  [[a['id'],a['reader'],b['n'],c['n'],a['fail0'],a['fail1'],a['fail2'],cv(b['rate1'])] for a,b,c in zip(*[iter([r for r in items('window') if int(r['id']) in (0,25,30) and r['B']=='18' and r['reader'] in READ[2:]])]*3)])
 return f"""# Round 51 · Batch 3 ｜ 固定空间失速

{verdict}

{overview}

![双主口受限均 K 与同时带](batch3/matrix.svg)

## 门控与工作量

- [合同](PREREGISTRATION_v1.1.md) `{CONTRACT}`。实际编译输入前 3797 字节 `{KERNEL}`，与两份冻结字面量相同。{m['build']['cpu']}，{m['build']['system']}，Python 3.9.6，{m['build']['cc'].splitlines()[0]}，`{' '.join(FLAGS)}`。8 个常驻 C99 进程，逐作业清零，未改物理内核。
- [三道门控](batch3/gate_b3.json) 共 {gate['seconds']:.2f} 秒。先复核 2H 8 作业 128 口，最大权重差 {max(x['weight_error'] for x in gate['history'])}，255 沿、587776 终板字节、停点整数与原精度时钟逐项一致。再按两格局各四宽、每宽两个 0H 环境，5 倍有限窗从头跑与均匀 300D 快照恢复做 16 次完整 JobState 对拍，每次 {gate['snapshot'][0]['memcmp_bytes']} 字节。含板、发沿、终板、六流、时钟、计数、截止和各层首末服务位置。B=6 四例已全停直接继承，未检验该宽活跃恢复的独立双轨。最后永久 H2 5 倍 Walker 每宽百万次服务，四输入共 1600 万次 plan 与 change 写入零差异。
- 新带起点 {z['start']}，终点 {z['end']}。32 工况×4 宽×48 环境，共 6144 作业、98304 个终点、{n['edges']:,} 条发沿。逻辑环境事件 {z['logical']:,}，重用前缀 {z['logical']-z['executed']:,}，实际执行 {z['executed']:,}。池用时 {z['seconds']:.2f} 秒，实算 {z['executed']/z['seconds']/1e4:,.2f} 万事件/秒，含临时分片写入。{z['inherited']} 个有限窗作业直接继承早停。统计 {st['seconds']:.2f} 秒，只读独立复算 {g['seconds']:.2f} 秒。门控至复核共 {m['wall_seconds']:.2f} 秒。压缩片 640 个，最大 {max(x['bytes'] for x in m['shards'])/2**20:.3f} MiB，合计 {sum(x['bytes'] for x in m['shards']):,} 字节。

## 判定与逐档结果

各档按 6→10、10→14、14→18 列受限均 K 差，B18 两列顺序 P2m / P3m，损失取均匀对照减该档。s=1 在六族重复展示，同一宽只计算 48 个对照。每口每环境四输入等权，宽间独立，同宽所有条件和口用同一块索引。Python 3.9.6 以 R51|boot|2|0|B 的 UTF-8 SHA-256 大端整数为种，Random 连取 20000×48 次 int(48×random())，C99 汇总排序。每族 6 档各 6 项 ΔK 和 B18 两均值，取 20000 轮中全族最大绝对偏差的第 19000 小作半宽，各估计加减该宽。判定用未舍入值。族间不统一纠正。

- “守”要求六差同时下限全正。“退”要求同段双口同时上限全负。“样低”要求 B18 两口样本均值均不超过 1，“确低”要求两同时上限均不超过 1。单项判级独立沿用 R50 的 95% 口径，含同宽双口全零判 BROKEN。
- 各闭括区从最后一次守住且 B18 两口同时下限均大于 1 的 s 到首次随后达标的 s。保留中间所有档及可能重入，单侧记录不封口，不插值。样本低产切换不用于确认临界值。未确认不等于没有效应。

同一 s=1 的 P3m 6→10 增益为 3.83854 圈，有限窗 H2 族的半宽为 4.04167，因此该族连均匀对照都未获同时确认。这里的未决不能解释为均匀基线失效。各族半宽均大于 1，即使 B=18 两口样本全零，也无法按预注册同时上限确认低产。

首次离线检查以精确相等比较两种计算顺序的区间端点，因浮点末位差异中断。复核脚本现独立重建每宽先除再减的 binary64 顺序，要求全部区间逐值相同。还用整数圈数差独立排序，核对每个判号与 1 圈门槛。两种半宽的差均小于 10⁻¹⁴ 圈。有限窗 H2、s=1.5、P2m 6→10 的下限按整数为 0，浮点为 −8.88×10⁻¹⁶，均不能判正。未改主统计和轨迹。

{trace}

[288 个同时带项目](batch3/simultaneous.csv) · [完整判定与重入记录](batch3/stats.json) · [单项与零命中上限](batch3/levels.csv) · [相邻差](batch3/adjacent.csv) · [同带工况减对照](batch3/paired.csv) · [分输入停因](batch3/endpoints.csv)

## 局部翻位与自身服务

给定格权重为 1/s 或 1，按物理格升序归一，D=14B²，Σw=B²。服务用一次 U_act 经 Walker 映射。单翻率不随权重改变。永久从第 1 次服务生效。有限窗为 300D<A≤600D，同 A 翻位按最近已完成服务归入后续段。均匀段直接取 floor(D·U_act)。父回写不计自身服务。

逐口截至各自正式停点。翻位率 f/(168t)、自身服务率 a/(14t) 为单格口径，区域分母各乘格数，ppm 按 10⁶Σf/(12Σa) 计算。模块 2 无锁，实际翻位=f。缺时间或无服务的比值记 NA。下表为 B=18 的若干档，永久取全程、有限窗只取窗内，同一读口内合并暴露。短轨比值受停点选择影响，不能当作外生设定。

{exp}

[全档全宽曝光](batch3/exposure.csv) 同列区域计数、零服务格和最大无服务间距。G 的均匀对照均按相同格集合重算。窗口生存者存在条件选择，全队列为主。下表选 B=18 的均匀、5 倍方块和 5 倍边带有限窗，初始分母各 192。各口首错独立封存。完整 [时段与在险表](batch3/window.csv) 同时保留封顶、失败及两处分层。

{win}

最慢档中，P2m 的内部单格实测约 549706 ppm，高于永久西列的 525634 和 H2 的 479302 ppm。对应 B=18 均 K 却为 22.016、0、0.005 圈。单靠局部比值无法排列失效严重程度，格数、位置和时窗也在变化。H2 永久与有限窗的窗内/生效期比值接近，有限窗在 B=18 留下更多产出，仍有明显损失。

### H1 单列

每个环境格权从 0.25·exp(log(16)·U_env) 归一。理论跨度 16 只描述原始区间，实测跨度为各环境最大权除最小权，以下跨 48 环境汇总。无法直接换算成固定慢带 s。逐环境逐格的权重、理论 110000/w、各口实测、零服务、最大间隔和触发票数见 [H1](batch3/H1.csv)。

{h1}

## 触发位置和可见性

data/order 取触发截面上本事件改变的物理格，去重后等分 1 票。发起位置另存，timeout 与无变化不定位。基准为同工况、同宽、同主口全部可定位发沿（含致错沿），不是均匀面积。G 内加 G 外切比雪夫距离 1 为近区。读口仅覆盖两侧投影的 u=0 与 u=B−1 共 2B 格。覆盖为 0 或 1 不判定，无分母或有效重抽不足亦不确认。每轮重算两分子及两分母，取近区份额差的单项 95% 环境块区间，至少 19000 轮有效且下限大于 0 才报描述性富集。未校正多图样搜索，位置不识别更早的物理起因。

{loc}

上表 B=18。永久西列和永久 H2 的 5 倍档，P3m 首错近区份额差分别约 +5.21、+6.17 个百分点，P2m 同档均为负，不能笼统归因为“错误集中在慢格”。[全部富集对照](batch3/enrichment.csv) 按宽和主口分列。共 {sum(v['near'].values())} 项，描述性富集 {v['near']['descriptive']} 项，未确认 {v['near']['not_confirmed']} 项，NA {v['near']['NA']} 项，其中不可见 {v['invalid']['invisible']}、全覆盖 {v['invalid']['complete']}、分母空 {v['invalid']['no_denominator']}、重抽不足 {v['invalid']['too_few_draws']}。

## 局限与复算

{v['caution']}

[数据字典与清单](batch3/manifest.json) · [作业表](batch3/execution.json) · [离线复核](batch3/audit.json)。在 round51 目录运行 `/usr/bin/python3 -B batch3/audit_readonly.py`。脚本只读，独立实现权重、端点、逐格计数与暴露、按环境重抽、配对差、同时带、临界括区和富集复算。校验发沿和终板摘要，核对既有门控与前缀标识，不重放每一次物理服务。统计区间为近似区间。盲审回传前不能把这次内部复核称作外部独立验证。

独立复核累计检查 64,487,424 条端点×时段×格记录，覆盖 136 项有可见交集的近区对照。各口正式停因合计 KCAP 16403、data 52250、order 27608、tie 2043、timeout 0。主口不会因平票发沿。帧摘要按条件、B、r、输入、读口汇总于 [frames.sha256](batch3/frames.sha256)。统计表中的 NA 表示无定义或未达有效重抽门槛，二进制格记录的浮点缺省值为 −1。分片按 [索引](batch3/shards.json) 定位，字节偏移均以解压后为准。

复算当前档案只需只读脚本。若另获准重建，在保留前两批及父目录结构的独立空副本，仅复制 batch3 的 Python 文件和 driver.c、exposure.c、prefix.c、stats.c，再从 round51 依次用系统 Python 3.9.6 的 −B 选项执行 batch3/launch.py、batch3/export.py 和 batch3/statistics3.py。launch 在编译前检查历史清单和内核并复跑门控，export 在全部环境完备后可直接执行。禁止在本封存目录原地重建。
"""

