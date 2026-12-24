from results import *
from clock2 import alarm
fmt=lambda x:('%0.6f'%float(x)).rstrip('0').rstrip('.')
def tab(head,rows):
    def line(items):return '| '+' | '.join(str(v) for v in items)+' |'
    return '\n'.join([line(head.split()),line(['---']*len(head.split())),*map(line,rows)])+'\n'
def num(x):return f'{x:,}'
def mark(t):return '过' if t else '未过'
def write_reports():
    v=jread('verdict.json');cost=jread('settled.json');pre=jread('structure.json')['counts']
    verdict='内部通过，待 AGY #39 外审' if v['passed'] and cost['total']<=7200 else '内部未通过，保留 1.0'
    f,neg,z=audit_data()
    t=jread('manifest.json');replay=jread('replay.json')
    T={};U={}
    for x in csvload(P/'six_ports.csv'):
        c,b,a,u,p=x['condition'],int(x['B']),x['arm'],x['input'],x['port']
        if u=='all':T[c,b,a,p]=x
        U[c,b,a,u,p]=x
    def pair(c,b=18,k='C',s='d',key='mean'):
        return ' / '.join(fmt(T[c,b,k,'P'+str(i)+s][key]) for i in (2,3))
    def q(c,b=18,k='C',s='d'):
        return ' / '.join(str(T[c,b,k,'P'+str(i)+s]['KCAP']) for i in (2,3))
    def delta(c,b=18,k='C',s='d',alt='R'):
        return ' / '.join(fmt(float(T[c,b,k,'P'+str(i)+s]['mean'])-float(T[c,b,alt,'P'+str(i)+s]['mean'])) for i in (2,3))
    def end(x):
        return ' '.join(h+str(x[k]) for h,k in zip('FOIDTS',WHY[4:5]+WHY[1:4]+WHY[5:7]) if int(x[k]))
    def stats(h):
        if h['family'].startswith(('F4','F5')):
            return (str(h['x'])+'/'+str(h['y'])) if 'y' in h else str(h['x'])+'/'+str(h['n'])
        return fmt(F(h['mean']))
    def group(h):return h['family'].split('.')[0]
    g=defaultdict(list)
    for h in v['items']:g[group(h)].append(h)
    families=tab('族 通过/总数 未通过项',([fam,f"{sum(x['ok'] for x in items)}/{len(items)}",'、'.join(x['name']+' '+x['port']+' '+x['family'] for x in items if not x['ok']) or '无'] for fam,items in g.items()))
    points=tab('题 n R.d均K C.d均K 同带差 C.d封顶数 C.m均K',([c,len(f[c,18,'C']),pair(c,18,'R'),pair(c),delta(c),q(c),pair(c,s='m')] for c in ('S','X','E','IE','W2','H2','W3','H3','W5','H5')))
    pressure=tab('B C.P.d均K C.P.m均K C.P.d封顶数 PNB.d均K R.P.d均K',([b,pair('P',b),pair('P',b,s='m'),q('P',b),pair('PNB',b),pair('P',b,'R')] for b in B))
    prefix=[r for r in csvload(P/'pressure_prefix.csv') if r['input']=='all' and r['port'].endswith('d')]
    pref=tab('宽 r范围 口 均圈 满程率 至少一圈率',([r['B'],'0…'+str(int(r['n'])-1),r['port'],fmt(F(r['mean'])),fmt(F(r['Q'])),fmt(F(r['atLeastOne']))] for r in prefix))
    longparts=tab('题 口 ≥25 ≥50 ≥75 ≥100 总端点',([c,PORT[i],*[sum(u[i][0]>=h for e in f[c,18,'C'] for u in e) for h in (25,50,75,100)],64] for c in ['LS','LE','LW3','LH3'] for i in (4,5)))
    longs=tab('题 双d全满环境 C.d均K C.d封顶数 C.m均K CP单侧下限',([x['name'],stats(x),pair(x['name']),q(x['name']),pair(x['name'],s='m'),f"{x['bound']/1e9:.9f}"] for x in g['F4']))
    short=tab('B C.NB阳性环境/96 任一满程环境/96 S全满环境 S下限 NB满程上限',
       ([b,str(v['positive'][i])+'/96',stats(g['F5'][2*i+1]),stats(g['F5'][2*i]),f"{g['F5'][2*i]['bound']/1e9:.9f}",f"{g['F5'][2*i+1]['bound']/1e9:.9f}"] for i,b in enumerate(B)))
    negtable=list(csvload(P/'negative_summary.csv'))
    def negative_summary(stage):
        rows=[r for r in negtable if int(r['stage'])==stage]
        def count(field,scope):
            return sum(int(r[field]) for r in rows if r['condition'] in scope)
        src={'NN','NB'};allneg=src|{'NB0','PNB'}
        return [stage,count('endpoints',allneg),count('newViolations',allneg),count('reachedCap',allneg),count('oldViolations',src),count('oldViolations',allneg),max(int(r['maximum']) for r in rows)]
    compactneg=tab('阶段 m+d端点 R54违规 K=25 原NB/NN旧违规 扩至四题旧违规 最高K',[negative_summary(1),negative_summary(2)])
    five=[]
    for c in ('W5','H5'):
        for p in PORT:
            for a in 'RC':
                x=T[c,18,a,p]
                diff=F(sum(u[PORT.index(p)][0] for r in f[c,18,'C'] for u in r)-sum(u[PORT.index(p)][0] for r in f[c,18,'R'] for u in r),48)
                five.append([c,a,p,fmt(x['mean']),fmt(x['Q']),fmt(x['atLeastOne']),end(x),'是' if float(x['mean'])>1 else '否',fmt(diff) if a=='C' else '—',mark(diff>=0) if a=='C' and p.endswith('d') else '—'])
    cash=f"""前两闸结算 {cost['previous']:.3f} 秒，本阶段开池前 {cost['preflight']:.3f} 秒，池墙时 {t['seconds']:.3f} 秒。实测 {pre['E6']/t['seconds']/1e6:.5f} 百万事件/秒。本阶段从起池至决算的连续墙时 {cost['wall']:.3f} 秒，已含池时、等待间隔、回放、统计、制包和核查，不重复计并发开销。另计末次封存和只读验收预留 {cost['reserve']} 秒。保守合计 **{cost['total']/60:.4f} 分钟**。池结束累计 {cost['lastPool']/60:.4f} 分钟，未触及 115 分钟停派或 120 分钟硬停。外部独立审查另计。结构重数 {jread("structure.json")["seconds"]:.3f} 秒，外生与物理回放 {replay["seconds"]:.3f} 秒，异常、匿名统计与双射核算 {jread("preopen.json")["seconds"]:.3f} 秒。前两闸按构建至首份清单 576 秒另加 24 秒封存核验计，未扣除其间开发间隔。"""
    status=f"""**{verdict}。** 新样本仅取 5442 的 1556 键、9336 流入口、3520 作业、14080 板、84480 端点。没有合并探索与摸底。本机独立程序按 §8.1 做分盐、分映射和分阶段承诺，封表后只开 Stage 2 一次。同账户可访问两侧资料，分布也可能暴露身份，隔离弱于独立第三方托管。未执行外审或发送任何文件。"""
    core=f"""## 签收前须核对

- 高压 10−6 首段在两口的下界均大于零。宽 10 的 P3d 全 256 环境均值为 1.328125，前 96 环境为 1.247396。第二段仅使用后者。
- 宽 18 核心八题的 C.d 共 3836/3840 个端点满 25。H2 的同一环境 r=47（5442030180470）四输入 P3d 均以 K=5 错序首停，不能把这四条视为四个独立环境。四道长程的 512 个 d 端点均完成 100 圈，均受右截尾。
- 五倍两题 d 口满 25，m 口分别只有 0 和 0.083333 圈。只认防退点值，不推断五倍优效或任意调度安全。宽 18 高压 m 两口也都不足 0.1 圈。
- 现行负控两阶段零违规。旧 R52 逐端点规则两阶段均为 FAIL，扩展至四题的短阳性数依次 32、370。第二阶段 C.NB 在 6、10、14、18 四宽有 60、33、1、0 个阳性环境，分母各 96。F5 仅比较宽 6 与各较宽组。
- **开钥后发生一次输出组装错误。** 首条输出的 n 同时来自任务和构造器，触发 Python TypeError，未产生判决文件。原件保留。核对全部 90 行 n 等于锁定样本量后，stage2/post/adapter.py 仅向预封函数传递去掉重复 n 标签的副本，原判决函数仍以锁定 n 输出。未重开、重盲、补行或改判。详见 stage2/post/OUTPUT_NOTE.md，建议独立复核该适配。

## 主要结果

{families}
47 项中 {sum(x['ok'] for x in v['items'])} 项通过。新阴性硬门{mark(v['hard'])}，五倍 d 防退四项{mark(all(x['ok'] for x in v['weak'].values()))}。每对数字按 P2 / P3 顺序，n 是环境数。每环境四输入等权，满程计数分母每口为 4n。

### 110k 宽 18

{points}
### 400k 宽度标度

{pressure}
{pref}
C.P 四宽依次 256、256、96、96 环境。10−6 使用全 256，14−10 只用双侧前 96，18−14 和 P−PNB 使用 96。宽 10 前缀与全体单列，三段不相加。逐 r 精确差见 F3_pairs.csv，四输入与六口两种分母见 pressure_prefix.csv。前三宽 PNB、R 各 16，宽 18 各 96。完整 C 均值与小宽辅助臂不能直接相减，小宽配对专取同 r 的前 16 环境。

### 百圈长程

{longs}
{longparts}
### 负控分层

{short}
{compactneg}
旧 R52 对原 NB/NN 任一主端点 K>0 即否决，扩展旧列另把 NB0 与 PNB 也算入。R54 对两臂 NN、R.NB 和 C.NB 宽 18 要求全零，其余阴性要求无满程。C.NB 的宏观检验只比较 6 与其余各宽。逐端点阳性与环境阳性不是同一分母。
"""
    tests=[]
    for r in v['items']:
        tests.append([r['family'],r['name'],r['port'],r['n'],stats(r),f"{float(F(r['test'])):.8g}",f"{r['bound']/1e9:.9f}",
              ' '.join(k+'='+fmt(F(x)) for k,x in r['point'].items()) or '—',mark(r['ok'])])
    chart=tab('族 题 口 n 均值或计数 V或尾概率 单侧界 附加点值 判定',tests)
    ann=f"""## 逐项判定

F1、F2、F3 用精确 V 严格大于 20×族项数。表中 V 仅用于展示。F2.abs 为自身均值，pair 为 C−R。F3.gap 为宽减窄，pnb 为同带压力差。F1a 附 dQ，F3.pnb 附 C 均值与对 R 的点差。F4 和 F5 的计数为成功数/环境数，F5.fisher 显示两宽阳性数，均以精确单侧尾严格小于族内尾额判定。界列除 cap 为保守向上取整上界外均为下界，Fisher 为条件优势比下限。精确数和逐环境值见 test_values.csv、verdict.json。

{chart}
20000 次自举只作敏感性核查。索引按 ASCII R54B3|boot|2|j|B|n 的 SHA-256 大端整数播种，Python 3.9.6 顺序抽取 uint16 小端。共带同 n 共享，跨宽独立后同副本合并。sensitivity.csv 列零基 499、19499 分位和两种零方差指示。Fisher 对应宽 6 减比较宽的阳性率差。环境统计量常数 {sum(h['zero'] for h in v['items'])} 项，自举常数 {sum(h['bootZero'] for h in v['items'])} 项，不改判。族内 Bonferroni 与整轨交并检验不构成全局同时置信带。

## 五倍逐口

48 端点/口。Q 为满程比例，Any 为至少一圈比例。F 封顶、O 错序、I 平票、D 数据、T 超时、S 安全停，零项省略。防退只用 d 同带点差≥0，不能据此宣称五倍优效。

{tab('题 臂 口 均K Q Any 首停 均值>1 同带差 防退',five)}
## 逐阶段阴性判决

{tab('阶段 题 B 臂 端点 旧违规 新违规 封顶 最大K',[list(x.values()) for x in negtable])}
全量 m+d 端点见 all_negative.csv，所有 K>0 另列 positive_only.csv。Z_distribution.csv 逐阶段、题、宽、臂给四输入四主口最大 K 的 0…25 直方图及 Pr(Z≥k)。Z.csv 给本阶段每环境明细。旧判与现行判决分别保留，禁止把少量短圈描述成全域零假阳性。
"""
    mm=jread('mechanism_totals.json')
    a={}
    for cut in ('full','common'):
        d=Counter()
        for c,b,label,m in mm:
            if cut!=label:continue
            for k,x in m.items():
                if k in ('MAXREJ','MAXM','MAXSAME','PEAK','MSPAN'):d[k]=max(d[k],x)
                else:d[k]+=x
        inc=sum(d[h] for h in ('EDGE_NEW','EMPTY_NEW','FLIP_IN','X_IN','NEG_IN'))
        dec=sum(d[h] for h in ('FLIP_OUT','X_OUT','MCLEAR'))
        assert inc-dec==d['FIN']-d['INIT']
        d['added']=inc;d['exited']=dec;a[cut]=d
    note=f"""## 原始数据、盲态统计与独立重放

{len(t['shards'])} 个分片，原片共 {num(sum(x['bytes'] for x in t['shards']))} 字节，最大片 {max(x['bytes'] for x in t['shards'])/2**20:.3f} MiB。E4={num(pre['E4'])}，E6={num(pre['E6'])}，含错沿 {num(pre['edges'])} 条。缺轨、尾截断、H_safe、静态冲突、共带分叉、越权写与未定位差异均为零。

外生重放覆盖全部 3520 作业，按实际地址与顺序摘要、逐格计数、停口时钟和流状态核对，共 {sum(r['checkpoints'] for r in replay['rows'])} 个检查点。C 宽 18 全 19 题 r=0 输入 00 直距见证共 {num(sum(r['oracle'] for r in replay['rows']))} 事件、{num(sum(r.get('edges',0) for r in replay['rows']))} 沿、114 终板，零差异。其余板按原片重数，未对每张板独立重演物理。R.NB 辅助列按实有 64 环境，正式 C.NB 为 96。主判未调样本、阈值或口径。

原片封条 raw.sha256 和独立主机封条先行。统计进程只收匿名环境、配对、端点 K/停因和匿名索引，68 组、90 项方向或对照统计。47 项正式方向、27 个反向、16 个辅助列均逐行新建，二项无缓存。开带前全零、全满、同值异 ID、异向及混长测试通过。输入与结果 ID 均 90 个，重复与缺失均 0，固定次序、n、方向、尾额、向量摘要、精确值、界和判决无缓存重算零差异。独立算术复核没有按位置回填。预封异常表 exceptions.csv 记录非满程停口。blind.sha256 完成后才验承诺并一次开钥，按预封判定程序取指定方向，以签署的 confirm、binary_gates 和精确整数尾复核。主机同步流式算 68 条完整轨迹与 408 份停口记录，未向外部提供任何内部摘要。一键核验只重数原片和封存收据，不重新跑工作池或推演完整轨迹。

### C 机制

全程与同题同输入最短前缀分列，单臂取自身。暴露量含负控和长题，极值按板取最大。两套账逐板核 M 期末减期初等于新增减退出。EDGE 为边缘、EMPTY 为无源、C1/C2 仅单命中、C12 双命中、BYPASS 仅只读跳过否决。M2E 是 bit 4 单翻。SPECIAL、ALLOW、ADJ、NOMAJ、BROKEN、TIED、WEAK、ANCHOR、SET 分别为硬票特例、全硬放行、邻接否决、无多数、孔冲突、平局或无票、支持不足、缺锚和软支选定。异相窗口按票数分大小侧，球内含全硬。不能从票数推断波前先后。

{tab('项 全程 共同',([k,a['full'][k],a['common'][k]] for k in ['added','exited',*MKEY]))}
### 证据索引

stage2/laps.csv 给长程每圈服务增量与 A，quarters.csv 分段核对。landmarks.csv 列正确沿与首错观测数、未观测数和观测条件下平均 A/D。缺测不以零时长代替。

stage2/six_ports.csv 逐题、宽、臂、输入和六口给均 K、满程率、至少一圈、截尾数、停时 A/D 均值和全部首停。ports.csv 逐端点列时钟和终板摘要。differences.csv 给 d−m、C−R、二重差及 P 与 PNB 同带差，均按共同样本。cells.csv、mechanisms.csv、slices.csv 记录逐格噪刷比、最长空档、M 来源、拒写、首三正确沿、首错及截止分距。divergence.csv 记录 m/d 首次发沿分离时刻与双方截面，事件零表示未见分离。五倍、封顶或 d 成绩不可替代 m 口或任意调度证明。已知双卡吸收和延迟错序边界仍在。
"""
    pack=jread('purity.json')
    note+=f'''
## #39 物理隔离

外审目录 `{pack['folder']}`。输入索引 {pack['index']}。仅五件，清单、明文、隐藏项、链接、格式校验器和主机真值散列交集核验通过。无内部摘要、生产代码或预期停点。操作系统管理属性见 stage2/purity.json。未启动外审，也未对外发送。内部主机材料只留在 agy39_host/。'''
    (ROOT/'STAGE2_REPORT.md').write_text('# Round 54 阶段二内部验收\n\n'+status+'\n\n'+core+ann+note+'\n## 机时\n\n'+cash+'\n')
    return status,core,ann,cash

