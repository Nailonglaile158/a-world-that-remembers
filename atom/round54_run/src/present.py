"""Read-only summaries of signed, opened statistics, followed by Markdown rendering."""
from protocol import *
import csv
from fractions import Fraction as F
def table(header,lines):
    return '\n'.join(['|'+'|'.join(header.split())+'|','|'+'---|'*len(header.split())]+['|'+'|'.join(map(str,row))+'|' for row in lines])
def build():
    d=jread('budget.json');manifest=jread('manifest.json')
    js=list(packets());checks=jread('checks.json')
    assert select(js)==checks
    results=defaultdict(list);cohort=defaultdict(list)
    for j in js:
        cohort[j.cond,j.b,j.arm].append(j)
        for q in j.boards:
            for p,s in enumerate(q.scores):results[j.cond,j.b,j.arm,p].append(s)
    def mu(c,b,a,p):return sum(x.K for x in results[c,b,a,p])/16
    def Q(c,b,a,p):return sum(x.why=='KCAP' for x in results[c,b,a,p])
    def pct(c,b,a,p):return sum(x.K>0 for x in results[c,b,a,p])
    def simple(c,b,a,p):return f'{mu(c,b,a,p):g} ({Q(c,b,a,p)}/16)'
    def cell(c,b,a,p):
        w=results[c,b,a,p];st=Counter(x.why for x in w)
        return simple(c,b,a,p)+' '+'/'.join(str(st[k]) for k in ('order','tie','data','timeout'))
    def comp(c,b):
        return [c,b]+[simple(c,b,k,p) for k in ARM for p in (4,5)]+[f'{mu(c,b,"C",p)-mu(c,b,"R",p):+g}' for p in (4,5)]
    core='S X E IE W2 H2 W3 H3'.split()
    main=table('题 宽 R.P2d R.P3d C.P2d C.P3d Δ2 Δ3',[comp(c,18) for c in core])
    slow=table('题 宽 R.P2d R.P3d C.P2d C.P3d Δ2 Δ3',[comp(c,18) for c in ['W5','H5']])
    extras=table('题 臂 口 K≥1 μ>1 首停分布',[[c,a,PORT[p],str(pct(c,18,a,p))+'/16',mu(c,18,a,p)>1,dict(Counter(x.why for x in results[c,18,a,p]))] for c in ('W5','H5') for a in ARM for p in (4,5)])
    widths=[6,10,14,18]
    high=table('宽 R.P2d R.P3d C.P2d C.P3d PNB.P2d PNB.P3d 相邻Δ2 相邻Δ3',
           [[b]+[simple('P',b,a,p) for a in ARM for p in (4,5)]+[simple('PNB',b,'C',p) for p in (4,5)]+[mu('P',b,'C',p)-mu('P',b-4,'C',p) if b!=6 else '—' for p in (4,5)] for b in widths])
    mar=[]
    for c in ('LS','LE','LW3','LH3'):
        arr=cohort[c,18,'C']
        full=sum(min(s.K for q in j.boards for s in q.scores[4:])==100 for j in arr)
        mar.append([c,*[simple(c,18,'C',p) for p in (4,5)],str(full)+'/4',*['/'.join(str(sum(q.scores[p].K>=h for j in arr for q in j.boards)) for h in (25,50,75,100)) for p in (4,5)],sum(j.sig[0] for j in arr)])
    long=table('题 P2d P3d 全八端点百圈环境 P2分段 P3分段 E6',mar)
    def ordered(key):
        c,b,k=key
        return COND.index(c),b,ARM.index(k)
    neg=[];hits=nc=cap=0
    for c,b,k in sorted(cohort,key=ordered):
        if c not in ('NB','NN','PNB','NB0'):continue
        x=[s.K for p in range(2,6) for s in results[c,b,k,p]]
        z=sorted((j.seed%10000//10,max(s.K for q in j.boards for s in q.scores[2:])) for j in cohort[c,b,k])
        strict=c=='NN' or c=='NB' and (k=='R' or b==18)
        h=sum(t>0 for t in x);n=sum(t>=(1 if strict else 25) for t in x)
        neg.append([c,b,k,'K=0' if strict else 'K<25',','.join(str(t) for i,t in z),max(x),
             n,'FAIL' if n else 'PASS',h,'FAIL' if h else 'PASS'])
        hits+=h;nc+=n;cap+=x.count(25)
    ctr=table('题 宽 臂 现行线 Z(r0…3) 最高K 现行违规 现行判决 旧线阳性 旧R52判决',neg)
    full=table('题 宽 臂 P2m P3m P2d P3d',[[c,b,k]+[cell(c,b,k,p) for p in range(2,6)] for c,b,k in sorted(cohort,key=ordered)])
    stat=jread('structure.json');w=jread('witness.json');h=jread('id_audit.json')
    raw=sum(s['bytes'] for s in manifest['shards'])
    totaledges=sum(s.n for v in results.values() for s in v)
    passes=sum(checks.values());ok=all(checks.values()) and d['under120']
    result='通过' if ok else '阻断'
    advice=('建议提交项目方与 Gemini 独立复核' if d['under100'] else '须由项目方确认超过 100 分钟的预算偏差') if ok else '不得放行后续阶段'
    fail='、'.join(x for x,y in checks.items() if not y) or '无'
    receipt=read('custody/s1.commit')
    gantt=table('文件 作业 端点 字节 SHA-256',[[x['file'],x['jobs'],x['endpoints'],x['bytes'],x['sha256']] for x in manifest['shards']])
    mb=defaultdict(Counter)
    for j in js:
        if j.k:
            for q in j.boards:
                for cut,r in [('全程',q.full),('共同前缀',q.common)]:mb[cut].update(r.v)
    window=table('切面 比例 条件 遇见 保持 写多票中心 写少票中心 写M',[[cut,k,t]+[v[k+'_'+t+'_'+i] for i in ('seen','hold','large','small','M')] for cut,v in mb.items() for k in ('43','52') for t in ('hard','ball')])
    mech=table('项目 全程 共同前缀',[[k]+[v[k] for v in mb.values()] for k in MKEY[:-20] if k not in ['MAXREJ','MAXSAME','MAXM','PEAK','MSPAN']])
    price=[]
    for g in range(9):
        t=[x for x in d['cells'] if x[0]==g]
        price.append([g,sum(x[3] for x in t),sum(x[4] for x in t),sum(x[5] for x in t),f'{float(sum(F(x[-1]) for x in t))/1e6:.6f}'])
    costs=table('j n₂作业 E₄ E₆ 预测未加成百万事件',price)
    body=f"""**闸门 1 PASS，Stage 1 {result}。** §5 检查 {passes}/{len(checks)}。{advice}。仅完成闸门 2，未生成 Stage 2 密钥或承诺、未运行 5442、未制备或外发 AGY #39。未作终审或晋级判断。

## 影响下一阶段判断的三个观察

1. C 在宽 18 核心八题的 256 个 d 端点和两题五倍的 64 个 d 端点全部达 25，长程 128 个 d 端点全部达 100。读口差异很大。W5/H5 的 C 两个精确 m 口全部 K=0，64 个端点都因错序首停。400k 宽 18 的 C.m 也全零。成绩只能说明冻结体系按 d 口计分时的表现。
2. 高压四宽样本均值均逐段上升。P3d 的 10−6 环境差依次为 −0.25、0.5、2.5、0.5 圈，18−14 的 r=2 也出现 −4.75 圈。跨宽带独立，四个环境无法确认尺度律，尤其不能预判 256 环境的首段。
3. 旧线下 32 个短阳性全部来自宽 6 的 C。NegB 有 24 个，其中 2 个 P3d 为 K=2，其余为 1。NegB0 有 8 个，全部为 1。现行硬门通过仍须披露这些短圈。

## 生产验收与盲态程序

本轮二进制实跑 G0–G4，原调度 8258 局、285599793 次活服务。G4 402 针型、380 衍生组、8856 个六扫闭环，R32 零差异。五条已知边界按 6/809/1337/2221/2227 步复现。双卡吸收和 P2 延后抢发仍是物理局限。详见 GATE1_REPORT.md。

Stage 1 在闸门封条与队列锁定后独立建钥，承诺 `{receipt['sha256']}`。同机分程序隔离，系统账户仍有访问两侧的能力，成绩分布也可能泄露身份。没有独立第三方托管。先封原片、轨迹签名和终板散列，再封结构复算、外生重放和异常表，最后封双向盲表并核承诺，一次原子开钥。只读核验使用已开收据。

- 预检用 24 条二项夹具覆盖重复零、满、同值异 ID、异向和 96/256 混长。逐任务新建，不缓存尾表。合成索引为 uint16 小端。F3 严格按 r 前缀和 unit，未来三段 n 分别 256、96、96。本阶段每题仅 4 个环境。
- {h['single']} 组口及 {h['dual']} 条双向对比共 {h['unique']} 个唯一 ID。数量、顺序、方向、n、尾额、输入摘要、按环境整数及总和、停因、符号和判决字段全部双射，独立重算差异 {h['diff']}。本阶段盲表只作描述，尾额与推断判决置空。§5 由预封程序对规定方向逐项裁决，未做 §6 的 47 项终审或 F5 衰减推断。

## 5441 实测

84 基础键、504 流入口、272 作业、1088 板、6528 端点。四输入共用环境，不能当作 16 个独立重复。原片 {raw:,} 字节，{len(manifest['shards'])} 片。重数 {totaledges:,} 条沿，缺轨、截断、H_safe、共带分叉、非法写、静态冲突和 M 守恒失配均为 0。外生复验 {len(w['rows'])} 作业，直距物理复验固定的 C 宽 18 各题 r=0 输入 00 共 19 板、114 口。逐沿重数不能排除其它板的未发沿错误。

表内为均 K（达到上限的端点数/16）。Δ 为同口 C 减 R。普通上限 25，长程 100。主判两 d 口分开核。

### 110k 核心八题

{main}

S/X 每口 C 均值需 ≥12 且 Δ≥−6，其余六题每口 C 均值需 ≥12。

### 400k 高压

{high}

本阶段只要求 C 两口宽 18 分别超过宽 6、达到 6 圈且高于同带 PNB。相邻样本差不构成尺度律证据。

### 百圈长程

{long}

分段按达到 25/50/75/100 的输入数列示。每题须至少一个环境四输入双 d 全满。上限处右截尾，未观察到上限以后的存活。

### 五倍失速

{slow}

{extras}

五倍在本阶段只报告。未以点值作优效断言。

### 阴性两条判线

每行 4 个环境 × 4 输入 × 4 主口共 64 端点。Z 为每环境 16 端点最大 K。现行共 {nc}/1536 违规、{cap} 端点到 25。旧 R52 的 K>0 判线共 {hits}/1536 阳性，旧判 **{'FAIL' if hits else 'PASS'}**。逐端点明细见 stage1/negative.csv。

{ctr}

### §7.2 预算

池时 {manifest['seconds']:.6f} 秒，E₄={d['E4']:,}，E₆={d['E6']:,}，v₁={d['v1']:.6f} 百万事件/秒，计费速率 {d['v']:.6f}。结构复算 {stat['seconds']:.3f} 秒，外生与物理见证 {w['seconds']:.3f} 秒，盲表阶段 {jread('blind_time.json')['seconds']:.3f} 秒。

按 R54 plan.py 的 68 个单元逐一取 max(m_h,e_h)，乘各自 n₂ 后相加 {d['cost']} 事件。3520 作业预测池时含 1.25 倍余量为 {d['pool2']:.4f} 分钟。以本轮构建开始至统计结算连续墙钟 {d['spent']/60:.4f} 分钟保守计入，含中间开发间隔，并发不叠加。再留 {d['nonpool']} 分钟用于余下归档、核验及后续非池开销。**合计 {d['total']:.4f} 分钟**，≤100 为 {d['under100']}，≤120 为 {d['under120']}。后续须按实际重新累加，115 分钟停派，120 分钟硬停。预测不构成执行授权。

{costs}
"""
    with (P/'negative.csv').open() as f:
        pos=table('题 宽 臂 seed 输入 口 K 停因 停事件',[[r[k] for k in 'condition B arm seed input port K why stopEvent'.split()] for r in csv.DictReader(f) if int(r['K'])>0])
    tail=f"""
## 68 单元完整 m/d 表

每格为均 K、满程数与总数、错序/平票/错数据/超时数。六口含 s，按四输入分别与合计列入 six_ports.csv。均值、至少一圈和右截尾按端点描述，独立环境仍只有四个。每口首停不回溯。

{full}

## 所有旧线阳性端点

{pos}

## M 与投票窗

C 全程与同题同输入共同最短前缀各自逐板核算。FIN−INIT = EDGE_NEW+EMPTY_NEW+NEG_IN+FLIP_IN+X_IN−MCLEAR−FLIP_OUT−X_OUT。下表按事件求和，不累加峰值。逐板峰值、锁、最长拒写、同值连段和翻位率见 mechanisms.csv、cells.csv。窗口 hard 为全硬，ball 含全硬，二者不相加。写多票或少票中心不推断波前世代。

{window}

{mech}

## 全部筛选与端点硬门分组

检查键后缀 2/3/4/5 依次是 P2m、P3m、P2d、P3d。zero 检查全部 K=0，noCap 检查均未达 25。旧判另列，不进入此表。

{table('项目 判决',[[k,'PASS' if v else 'FAIL'] for k,v in checks.items()])}

## 原片及复核

{gantt}

- stage1/manifest.json 给出每作业键与偏移，host_signatures.json 保留流、地址和终板摘要，witness.json 是独立回放收据。exceptions.json 保留非满程端点到原片的定位键。
- ports.csv、slices.csv、divergence.csv、landmarks.csv 保留逐口首停、截面、m/d 分叉、前三正确沿及未观测数。laps.csv 逐圈以 A/D 计，首圈自开始计。effect.csv 为体系差、读口差及差中差，gap.csv 为同 r 四输入差。
- Z.csv 与 control_hist.csv 给出环境最大值及全尾分布。work.csv 与 cells_budget.csv 为账目。盲表中的总和与差以 16 为分母，用原始整数判定。
- 在本目录执行 `/bin/sh verify.sh`。复核读取已封证据和已开收据，不启动生产、物理重放、建钥或开钥。
"""
    Path('STAGE1_REPORT.md').write_text('# Round 54 · Stage 1 实测与验收\n\n'+body+tail)
    keys=['GATE1_REPORT.md','STAGE1_REPORT.md','gate1/seal.sha256','gate1/tasks.json','gate1/fixtures.json','build/pool','build/check.dylib','src/decision.py','src/analysis54.py','src/blind.py','src/protocol.py','src/verify_r54_s1.py','custody/s1.commit','stage1/manifest.json','stage1/raw.sha256','stage1/structure.json','stage1/witness.json','stage1/exceptions.sha256','stage1/anonymous.json','stage1/blind.json','stage1/id_audit.json','stage1/blind.sha256','stage1/opened.json','stage1/checks.json','stage1/budget.json','stage1/negative.csv','stage1/six_ports.csv','verify.sh']
    hashes=table('文件 SHA-256',[[x,digest(x)] for x in keys])
    Path('NEXT_FOR_GEMINI.md').write_text('## 给 Gemini 的下一步建议\n\n'+body+f"""
## 核验工具说明

离线核验试跑时，合成索引收据的 n 在 Python 是整数键，经过 JSON 存储后是字符串键。键类型与排序使直接对象或编码比较失败。复核器已将重算件也按 JSON 往返后逐字段对照，96/256 两档字节长度及散列均一致。只修改收据复核工具，未触碰预锁程序、统计行、承诺或开钥记录。包含此项的完整复核命令如下。

## 优先复核

1. 先在下列目录运行只读命令。核 gate1/seal.sha256 与 G3/G4、红队首错和 R32 的新收据。
2. 从 manifest 索引交叉核对 84 键、地址签名、19 板慢参考和两套 M 守恒。见 STAGE1_REPORT.md 全表。
3. 比对 gate1/tasks.json、anonymous.json、blind.json 的固定次序、输入摘要与逐行 ID 双射。核原片、异常、盲表、开钥的先后。
4. 复算 126 条检查与旧 R52 判线。特别核对高压四宽相邻差、百圈全八端点及所有短阳性。禁止把四环境当终审。
5. 按 cells_budget.csv 核 68 个单元的 max 与 3520 作业成本。下一阶段须另签放行、独立建钥和预封任务，重点审查 10−6 全 256 及 14−10 前 96 配对。当前没有放行后续运行。

```sh
cd "{ROOT}"
/bin/sh verify.sh
```

## 主收据 SHA-256

{hashes}

{gantt}

完整逐文件校验见 SHA256SUMS.txt。清单自身不进入自引用。只读工具会检查目录覆盖及内容，密钥文件只核散列，不再次解盲。
""")
if __name__=='__main__':build()
