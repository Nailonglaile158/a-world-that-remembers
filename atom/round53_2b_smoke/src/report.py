from records import *
from statistics import mean,median
import csv
def read(name):
    with (P/(name+'.csv')).open() as f:return list(csv.DictReader(f))
def group(t,**kw):return [r for r in t if all(r[k]==str(v) for k,v in kw.items())]
def col(t,k):return [float(x[k]) for x in t]
def summ(t,k):return sum(col(t,k))
def avg(t,k):return mean(col(t,k))
def f(x,k=4):return str(round(float(x),k)).rstrip('0').rstrip('.') if float(x) else '0'
def ratio(x,y):return '—' if not y else f(100*x/y,3)
def render(t,cols):
    return '\n'.join('| '+' | '.join(map(str,x))+' |' for x in [cols.split(),['---']*len(cols.split()),*t])
def denom(label,t):return sum(int(r['K'])>0 for r in t if r['port'].endswith(label))
def envmax(t):
    return [int(max(col(group(t,seed=k),'K'))) for k in sorted(set(r['seed'] for r in t))]
def results():
    main=read('main_summary');score=read('main_endpoints')
    full=[];diagnosis=[];timing=[]
    for key in ['S','X','E','IE','W2','H2','W3','H3','NegB','NegN']:
        for b in ([6,10,14,18] if key.startswith('Neg') else [18]):
            tag='%s/%d'%(key,b)
            r,s=[group(main,cond=key,b=b,arm=k)[0] for k in ('R','B3')]
            pair=lambda row,t:'/'.join(row['P%d%s'%(i,t)] for i in (2,3))
            a=['P2d','P3d']
            counts=lambda row:sum(int(row[k+'pos']) for k in ('P2m','P3m','P2d','P3d'))
            full.append([tag,pair(r,'m'),pair(s,'m'),pair(r,'d'),pair(s,'d'),'/'.join(f(float(s[x])-float(r[x])) for x in a),str(counts(r))+'/'+str(counts(s))])
            for z in (r,s):
                t=group(score,cond=key,b=b,arm=z['arm'])
                assert len(t)==96
                med=[]
                for port in a:
                    ts=group(t,port=port)
                    if not key.startswith('Neg') and z==s:assert all(row['why']=='KCAP' and int(row['K'])==25 for row in ts)
                    med.append('/'.join((f(z[port+k],2) if z[port+k] else '—')+'('+z[port+k+'n']+')' for k in ('first','second','third')))
                timing.append([tag,z['arm'],*med])
            diagnosis.append([tag,*[' / '.join(f(z[k],3) for z in (r,s)) for k in ('REJECT','common_reject','exact','ball')]])
    pilot=read('pilot_endpoints')
    ptab=[]
    for mod in ['V1','B1','B2','B3']:
        d=[r for r in pilot if r['arm']==mod and r['port'].endswith('d')]
        ptab.append([mod,*(f(avg(group(d,cond=c),'K')) for c in ['S','X','W3','H3']),sum(x['why']=='KCAP' for x in d),f(avg(d,'A')/4536,2)])
    abl=read('ablation');assert len(abl)==320
    atab=[];prop=[]
    for mod in ('V1','openMix','B3plusMix','B3'):
        for time in (1,4,16,64,256):
            d=group(abl,model=mod,T=time)
            assert len(d)==16
            def rt(k):return ratio(summ(d,k),summ(d,'AOK'))
            atab.append([mod,time,rt('hold'),rt('mix'),rt('ref'),f(avg(d,'exact')*100/4536,2),f(avg(d,'ball')*100/4536,2),f(avg(d,'reach'),1)])
        prop.append([mod,*['%d/%d'%(summ(d,'set'+k),summ(d,'w'+k)) for k in ('43','52')]])
    nt=[]
    for g in ('widths','control','validation'):
        nn=read(g+'_endpoints')
        for b in (6,10,14,18):
            for arm in (['V1','B3'] if g=='widths' else ['R','B3r'] if g=='control' else ['R','B3']):
                data=[r for r in group(nn,b=b,arm=arm,cond='NegB') if not r['port'].endswith('s')]
                if not data:continue
                mx=envmax(data)
                nt.append([g,b,arm,len(mx),denom('m',data),denom('d',data),str(sum(x>0 for x in mx))+'/'+str(len(mx)),sum(x>=2 for x in mx),sum(x>=3 for x in mx),max(mx)])
    body="""# 《一个会记得的世界》｜Round 53 路线 2 物理冒烟

## 结论

**原判线 No-Go。建议保留 B3 作为正例推进候选，不能授予正式晋级。** 主冒烟八个宽 18 正例中，B3 的 P2d 与 P3d 合计 256/256 个端点达到 25 圈上限。宽 6 NegB 在同批 m、d 上已有 13/64 个端点 K>0，涉及 3/4 个环境。R 的全部主冒烟负控为 0/512。独立追加的 128 个宽 6 负控环境中，B3 有 92 个环境至少一次出圈，甚至有一次 K=3。提高到三圈也不能宣称负控干净。

本轮是探索性摸底。每个主工况 4 个环境 × 4 输入，每个读口 16 端点。四输入和同板读口相关，不能视作独立环境。每个环境中 R 与 B3 使用同一外生带，E/IE、W2/H2、W3/H3、NegB/NegN 各对共享基础种子。主冒烟共 64 个工况环境块，36 个不同基础种子，128 作业，512 块板，3072 个六口端点。正例的基础种子为 20 个。所有实跑种子均以 5320 开头。初筛、主测、机制消融及留出标定分开。不是 Round 52 终审，K=25 是截断值。

## 1　零噪声门控

三个新候选均用生产 C99 函数与逐距离参考版执行。详见 [gate1](data/gate1.json)、[gate2](data/gate2.json)、[gate3](data/gate3.json) 与 [额外审计](data/audit.json)。编号是候选号。

| 门 | 实际检查 | 结果 |
|---|---|---|
| A | 16 个延后点、四输入、两扫描方向、两补法。256 局，含八组前缀票数及镜像 | 通过。四扫每对六正确沿 |
| B | 四宽全地址父窗入射、九代健康扫描、2816 单异议、单双卡字、半宽擦除与去一伤、缺源掩码和列伤数闭包 | 通过。d_erase=3/5/7/9，槽与格 d_stuck=2 |
| B 的 IE | 1016 个锁字，357632 局部组合、五字双向六扫。0CB 升序 d/m 首沿 y=12/13 | 通过，每列至少 14 张真票 |
| C | 14、18、18 三组固定周期及镜像与双向，12 局 | 每对 28 沿，扫 2/8/14 的板与读态相同 |
| D | 18 例原向、反射及幂等，4096 项球表、单父负控、错球和读口边界 | 通过 |

单卡按地址入射和局部等价验证，另有两端双卡及去一伤整板测试。未逐地址对每个卡值做全板重跑。无 E/M 的卡字域中 U/H 不改变结果，每个物理格在同一父窗至多一针。B3 另查 32768 个反射局部输入及旧 B 的对拍。全硬窗并未无条件放行，4∶3 的 35 种排列过 10 种，5∶2 的 21 种过 15 种。七针各一位受损时，35/35 和 21/21 均按新多数写。历史已知的更强异步反例仍是风险，未执行完整 G3/G4、正式回归或终审。

## 2　独立初筛与选择

每工况 2 个环境，共四题。下表按两个 d 口合并，最后一列为平均停止服务数除以 4536。旧 B 记为 V1，B1/B2/B3 是本轮的三个变体。三者 d 全部封顶后，探索性地选平均完成时间最短的 B3，未把这些作业计入后续主测。

"""+render(ptab,"候选 S X W3 H3 封顶数/64 平均停止A/D")+"""

## 3　主冒烟完整对照

K 为按输入、环境等权平均。m 为精确口，d 为各体系原纠错口。每个双值先 P2 后 P3。差为同带 B3.d 减 R.d。最后一列为每臂四主口共 64 个端点中 K>0 的数目，顺序 R/B3。s 按原投影保留在 [六口明细](data/main_summary.csv)，没有用作判优。H2/H3 指 H 形慢带二倍、三倍。W 指西侧整列。

"""+render(full,"题/宽 R.m B3.m R.d B3.d 差d 阳性R/B3")+"""

**读法。** W3、H3 上 B3 的 m 分别只有 0.75/1 和 2/1.75 圈，d 则均为 25/25。西侧波前能传递与外部读口能看见该波前是不同问题。R 与 B3 同位宽、同物理事件预算，但 R 有父写、旧码及每中心 37 串的 d 口，B3 使用纯单槽、联合码及每中心 79 串。不能把整套差值当作 P 投票的单因素收益。S、X 在本批均封顶，额外宽 6 S 也封顶，因此未满足历史要求的严格跨宽上升，且没有完成四宽 S、X 主试验。

## 4　拒写和终板

所有百分数列均为 R / B3。全程从开始到各板最晚六口停止，共同窗到同输入两臂较早的六口全停。拒写分母为未锁服务次数，合并计数后相除，主动同值 SET 不算 HOLD。R 的无净写用冻结分支的只读拒写判据另算。精确和球内比例为各自 P2d 停止时全板重数的均值，含锁槽。球内包括全部八个中心，不能当成逻辑正确率。R 的 NegB/NegN 中 OR 36 属主动标记，故拒写低也可几乎没有合法票。

"""+render(diagnosis,"题/宽 全程拒写% 共同窗拒写% 精确% 球内%")+"""

## 5　波前时序

表中每格为前三个连续正确沿的 A/D 中位数，每项括号是达到该沿的端点数，分母均为 16。缺失代表无到达，不把超时填为零。第一沿是侧 0，第二沿是侧 1，第三沿回到侧 0 才计 K=1。停止时刻与首错见 [逐端点](data/main_endpoints.csv)，每次发射的 A/F、距离分票及小端行片见 [逐沿](data/main_edges.csv)。

"""+render(timing,"题/宽 臂 P2d第一/二/三沿 P3d第一/二/三沿")+"""

## 6　病因复查

另用 4 个新 S 环境、四输入、宽 18，在相同 256D 次服务内做四臂消融。V1 为旧规则。openMix 只解除非全硬窗的硬票冲突一票否决，保留旧两锚、2/3、异议限制及逐候选硬票要求。B3plusMix 在 B3 的非全硬窗重新加回两种精确字共存的拒写。其余同 B3。下表 HOLD、MIX、REFUSE 都以累计有效服务为分母，后两项只是其中两个分支。精确与球内是当时全板占比。最远列为该时刻首个目标反相字在 d 口具有严格多数的最大展开列号加一，找不到记 0，再对 16 板求均值。它不是累计到达前沿。晚时同字还可能重现，须结合实际沿序列解释。

"""+render(atab,"变体 A/D HOLD% MIX% REFUSE% 精确% 球内% 最远列")+"""

七父均在半径二内、译为恰好两种异相完整字时，累计接受数与遇见数如下。包含二位票，接受只表示产生 SET，不保证 SET 为新一代。各臂的板在首次分歧后不同，不把表中条件比率当随机对照效应。

"""+render(prop,"变体 4∶3 5∶2")+"""

**病因需要修正。** V1 在 16D 前已有少量传递，随后合法证据枯竭。只打开 MIX 仍在 64D 附近崩溃，恢复 B3 的支持规则而保留 MIX 则保持高球内比例，但推进较慢。既有证据支持“缺票时无法刷新”的反馈。不能把全部失效归给一次硬票冲突，也未分离旧两锚、2/3 与异议上限各自的独立作用。详见 [四臂固定窗](data/ablation.csv) 和 [主测时间片](data/main_frames.csv)。

## 7　阴性和标定

环境级最大 K 取四输入 × 四主口的最大值。m+、d+ 分别计同尺两口 K>0 的端点数，分母为 8n。widths 是同码旧 B 与 B3 的宽度加测。control 的宽 6 与 widths 用同一批带，B3 的全部轨迹复核一致，不重复合并。B3r 只把单父直通复制收窄到一位，外部 d 仍为二位。validation 是另取 128 个新环境的宽 6 留出检查。

"""+render(nt,"批次 宽 臂 n m+ d+ 环境K>0 环境K≥2 环境K≥3 最大K")+"""

同样的单父直通，V1 与 B3 唯一的架构差是 NAND 接头。宽 6 在 32 个同带环境中由 24/512 增至 125/512 个主口阳性。B3 的 m 自身有 57 个阳性，因此不能只怪外部二位球。宽度扩展后阳性快速减少，宽 10 与 14 仍非严格零。B3r 降至 1/512 并未归零，它是辅助干预，不替换正式 NegB。

按 32 个环境中观察到的最大 K=2，追加前固定检查 K≥3。新 128 个环境中最大 K 的 0、1、2、3 分布为 36、82、9、1。种子 5320400060980，输入 11，P3d 在 A=62997、109363、173935 得圈，第八沿 A=197520 判 order。独立重放复现终板及全部八沿。三圈阈值仍有 1/128 环境误报。额外同带宽 6 S 八环境，B3 的 128 个 m、d 端点全封顶，R 只出现短圈。建议以后预注册比较环境级最大 K 的零分布和正例持续性，同时保留原硬否决。本批不得看完最大值后再抬阈值宣称通过。

## 8　工程核验与复算

- [C99 主驱动](src/worker.c) 每个匹配块逐事件断言环境流、时钟、动作和实际地址相同，停止后只比较共同前缀。每个工况单独留块，跨工况用相同种子复用映射前的流，不要求 Walker 后地址相同。
- [独立统计](src/review.py) 重数每个已发沿，核 K、首错、截止、锁字、完整末板及 M 守恒。另以 [逐距离 C 参考](src/oracle.c) 和 [独立 S/慢带回放](src/replay.c) 检查 S、W3、H3 各一正例和两条宽 6 阴性，合计 122230580 个环境事件，行片、A/F、总沿、终板字节全同。详见 [回放清单](data/replay.json)。独立全前缀回放没有覆盖所有板、X 或 E/IE。
- [设计与复现说明](DESIGN_2B_V2_SMOKE.md) 给出命令、分支和概率。每个原片包按 seed、宽、工况、臂保留，含六口原始沿与终板。每个数据目录的 manifest.json 给出文件摘要。所有表均为探索数据，不给正式置信结论。
"""
    (ROOT/'SMOKE_REPORT.md').write_text(body)
if __name__=='__main__':results()
