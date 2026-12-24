# 《一个会记得的世界》｜C12-D6 的反射对称单槽规则

架构员 2 号 · 2026-12-24 · 仅确定性审查

## 1　裁决和必须写进合同的改动

**在原 P、H、Dn 接线上，门控 A 与门控 B 的完整单卡推进要求互斥。** §2 给出不可区分证明，连非对称函数也不能同时通过两种扫描方向。只把旧版的负向条件复制到正向，无法解决这个问题。

**保留物理半径 3、最多读 17 槽，可以通过本轮 A–D。** 主方案新增一个直接读前两列的窗 U，去掉 Dn，H 只留 ±2。U 是前驱的前驱那一列，和 P 不是同一列。芯片或实现若只提供原 B1 针脚，不能直接接入。若能重接，建议作为轨道 II 的对称候选进入确定性审查。**不建议直接宣布晋级。** 另有两个已复现的题外错序，详见 §7。四公理没有变化，变化的是接线合同。

| 门控 | 主方案实查 | 判定范围 |
|---|---|---|
| A | 16 延后位置 × 4 输入 × 2 扫描方向 × 2 种补服务时机，共 256 局 | 四扫每对各 6 个正确沿，首扫不抢发 |
| B | 双向 d_erase=3/5/7/9，合法单槽或整格 d_stuck=2，B=18 IE 每列至少 14 个健康真字 | 统一初态、完整前向扫描、三类故障分别注入 |
| C | 三周期各跑原布局及反射，分别升降序，共 12 局 | 每局两对各 28 沿，扫 2/8/14 末全板、读相与上次多数相同 |
| D | §6 的手算向量和逐例断言 | 单次局部动作。没有噪声轨迹或吞吐推断 |

依据为 [R50 源码](../round50/r50_v3.py) 的物理投影与测试、[D0](../round52/DESIGN_AND_PREREG_DRAFT.md) §3.2–3.3、[D1](../round52/DESIGN_AND_PREREG_D1.md) §2–3、[1A §7.4](FEASIBILITY_1A.md) 和 [甲原设计 §4、§6](DESIGN_12BIT_D6.md)。未导入或执行项目程序。文内给出独立参考函数与复核代码。没有运行随机带或 Git。

## 2　为什么原接线不够

取 B=14、统一 000、y 升序，记旧字 O=000，新字 N=0EF。比较三块无噪板，所有服务均按展开列向前，列内从低 y 到高 y。

- X 为西边高六孔 y=8…13，首扫延后第 0 列 y=0 至层 7 首列以后。
- Y 只有同样的六孔，不延后。按 B 的擦除扫描要求，层 7 首列处理完必须有新字严格多数。
- Z 只有第 0 列 y=0 **单槽**锁为 O，其他位置不锁。按 B 的合法单卡要求，每一个未锁位置在当扫服务后都须成为 N。

允许函数看到自身、前一列 P、本列 H、下一列 Dn，甚至允许三窗全有 ±3。它们看到的都是当前物理字，不能辨认锁或是哪一次服务。

1. 第 0 列 y=0…3，在 X 中延后的 0 与 Z 的锁字同值。y=1…3 的全部针最多到 y=6，看不见孔。H 已处理部分按行归纳与 Z 相同，故这三行必写 N。Y 的前四行同理与干净扫描相同。第 0 列 y≥4 不再能看见 y=0，按行归纳 X 与 Y 从此输出相同。关键是 Y 恰好只有八个未锁槽。按纯擦除扫描的精确口门槛，八槽当扫全部必须写成 N，没有容量在 y=4…7 偷留一个 M 或近邻字。于是 X、Y 第 0 列只剩第 0 行有别。
2. 第 1 列 y=0…3，X 的 P、H、Dn 与 Z 相同。这里用到 H 的正向邻槽还没服务，且本列没有西边硬孔。因此这四行也必写 N。Y 的对应行与干净板相同。y≥4 看不到前列第 0 行，之前写成的 H 又相同，X 与 Y 整列合流。
3. 此后直到层 7 首列，任何原针都读不到第 0 列。X 和 Y 每个对应动作结果相同。X 的层 0 首列至多七张 N，Y 在层 7 必有至少八张 N，X 同时也有。于是 X 的 P2 侧 1 必先发，违反 A。若此前已经误发其他错误，安全性同样失败。

这里没有用到计票阈值的具体实现，改三联否决、让左右 H 都投票或换同宽码表均不改变读集。镜像后得到低侧孔、降序的同一矛盾。前提是 R50/D0 的**所有未锁槽当扫推进**，若把单卡验收降格为最终某时刻有多数，该证明不直接适用，本稿没有降低门槛。

## 3　接线与单槽函数

### 3.1 固定接口

- 物理字锁定为 C12-D6。按 q=0、1 各自数据 00、01、10、11 排列，分别为 `000 3D2 C33 FE1`、`CDC F0E 0EF 33D`。E=AAA 是硬孔原字，M=ABA 是可写、可恢复的擦除标记。以上均为十六进制。
- 对展开列 i 的槽，P 取 i−1 的 −3…3，U 取 i−2 的 −3…3，H 取 i 的 ±2，越界缺针不补。展开回路按原 14B 列闭合，y 不闭合。布线器可以用索引，核只拿相对偏移到旧字的映射，g 只分 NAND/直通。U 直接取实际原字，不求前驱的前驱函数，不缓存中间结果。
- 连自身共 1+7+7+2=17 个槽。相隔两展开列在同层物理横距至多 2，过折返至多跨一次已相邻的层，纵距至多 3，故切比雪夫半径仍为 3。末层到首层沿原西边接头，不跨物理东西边。U 与 P 可同属一个物理格的不同层，不能当独立噪声证人。U 只给出否决或擦除信息，不参与多数票。
- 每槽仍为 12 个同边际受噪位，未增加干净位、活动缓存、外部服务或跨槽写。服务总率 14B²，S 的总噪声率 1.32×14B²。核不读宽度、行号、层号、锁表、时钟、事件位置或读口。只返回本槽 Word。物理层对锁子执行空操作。
- 外部 m 只认精确字，d 在全部 12 位上纠至多两位。逐原始字复核为 8 精确、96 单位邻居、528 二位邻居、3464 球外，E/M 均在球外。逐侧只认相对上次发相反相的同一完整译出字严格过全宽一半。P2 为层 0/7，P3 为层 3/10。原子动作提交后观察，初始 prev=0。

### 3.2 核心机制

**对称标记。** 七针完整窗中，若一端最外两针在 P 与 U 均为 E，其余五根 P 均为精确合法字，同侧 H[±2] 又不是 E，就写 M。两个方向完全同判。H 的作用仅是阻止相同物理列折返时重复标记，既不要求它已经更新，也不把它的相位当来源。要求两根 E 是为了给擦除计数留下可验证的上界。

**交叉否决。** 若 P 含 M 而 U 有两种不同的精确字，或 U 含 M 而 P 有两种不同的精确字，则保持。比较仅在单个窗内进行，不能把 NAND 前后的正常代差误判为冲突。新读窗使延迟的一票在第二列仍可见，此时从另一端过来的 M 已靠近三行。第一列未能识别的延迟因此可以在第二列阻止继续传播。

**投票。** 普通数据和相位全部来自 P。先处理全精确窗的至多一张异议，再处理擦除、单个非精确异常与混合软票。两张 r≤1 票可用恰好 r=2 的票助证。单独的二位票不得起相。不同精确字在含缺源的窗中不互相覆盖。规则以以下函数的分支次序为准。

### 3.3 可执行参考函数

以下 Python 块只依赖标准库。`step` 是物理规则。其余部分是常量表或外部验证。文中 Python 块按顺序连接即可复算。

```python
from collections import Counter
from itertools import combinations_with_replacement as cwr
from functools import lru_cache
L = (0x000,0x3D2,0xC33,0xFE1,0xCDC,0xF0E,0x0EF,0x33D)
E,M = 0xAAA,0xABA
NAND = {x:L[4*(1-i//4)+(2,2,3,1)[i%4]] for i,x in enumerate(L)}
R = []
for x in range(4096):
    hits = [(bin(x^z).count("1"),z) for z in L if bin(x^z).count("1")<=2]
    assert len(hits)<=1
    R.append(hits[0] if hits else (3,None))
assert Counter(d for d,z in R)=={0:8,1:96,2:528,3:3464}
assert R[E]==R[M]==(3,None)

def step(old,P,U,H,g):
    # P、U、H 均为实存偏移到旧字的映射。g 仅区分 NAND 与直通。
    n=len(P)
    if n==7 and any(P[2*s]==P[3*s]==U[2*s]==U[3*s]==E
                    and H[2*s]!=E
                    and all(P[k*s] in L for k in range(-3,2))
                    for s in (-1,1)):
        return M
    def mixed(A):
        return len(set(A.values()).intersection(L))>=2
    if (M in P.values() and mixed(U)) or (M in U.values() and mixed(P)):
        return old
    A=[x for x in P.values() if x not in (E,M)]
    hard=Counter(x for x in A if x in L)
    emit=lambda z:NAND[z] if g else z
    if not hard and len(A)<=1:
        return M
    if sum(hard.values())==n:
        return next((emit(z) for z in L if hard[z]>=n-1),old)
    if len(hard)>1:
        return old
    if hard and sum(hard.values())>=len(A)-1:
        return emit(next(iter(hard)))
    S=Counter(R[x][1] for x in A if R[x][0]<=1)
    W=Counter(R[x][1] for x in A if R[x][0]==2)
    for z in L:
        if (not hard or hard[z]) and S[z]>=2 and 3*(S[z]+W[z])>=2*len(A) and sum(S.values())-S[z]<=1:
            return emit(z)
    return old
```

**严格反射证明。** 镜像把 s 的标记谓词逐个换成 −s，二者作逻辑或且返回同一 M。交叉否决和后续判断只用集合、票数、是否缺源，不依赖枚举顺序。n≥4 时 n−1 票至多一个胜者。最后的 2/3 票连同至少两锚使两个不同中心无法同时过线，每针只计一次。因此对于任意 12 位输入，包括不合法和混相输入，`step(old,P,U,H,g)=step(old,反射P,反射U,反射H,g)`。反射不交换 P 和 U，不改数据和门型。

**冻结幂等及前向性。** 固定其他针，判定不读 old。函数为常量映射或恒等映射，连续服务两次等于一次。U、H 均不生成带相位字。任意新合法字都由 P 中的证据经预接 T 得到，T 直通或 (q,a,c)→(1−q,1−a·c,a)。可以拒写或标 M，不能靠侧证反演 NAND。执行无任何父写。

## 4　门控 A 和 C 的执行记录

### 4.1 A 的 16 个位置

西边六格物理锁覆盖 14 层。展开列 i=0，输入 O=000，第一目标 N=0EF。每行的两种延后都是**各自独立的一局**。显示首扫 i=0…7 每列的 N 个数。不是累计票数，也不是全局观察次数。

| 低孔 0…5 延后行 | 高孔 8…13 延后行 | N 个数序列 | 首个 N 归零列 |
|---:|---:|---|---:|
| 6 | 7 | 7,5,3,1,0,0,0,0 | 4 |
| 7 | 6 | 7,6,4,1,0,0,0,0 | 4 |
| 8 | 5 | 7,7,5,1,0,0,0,0 | 4 |
| 9 | 4 | 7,8,6,1,0,0,0,0 | 4 |
| 10 | 3 | 7,9,8,3,0,0,0,0 | 4 |
| 11 | 2 | 7,9,8,3,0,0,0,0 | 4 |
| 12 | 1 | 7,10,12,7,4,2,0,0 | 6 |
| 13 | 0 | 7,10,13,10,6,3,1,0 | 7 |

**高侧孔、延后 0 的手算。** 第 0 列为 O N×7 E×6。第 1 列为 N×6 M N×4 M×3。y=6 看到 P 与 U 的 +2、+3 全是 E，且 H[2] 不是 E，写出第一个 M。在第 2 列 y=3，P 的 +3 是 M，U 内有 O 与 N，保持 O。该列其余 13 槽全 N。第 3 列 y=3…6 既看到 P 的分歧又看到 U 中的 M，四槽保持 O。后续至少两枚相邻旧字使 n−1 新票不足，旧区扩大。第 7 列 N 已消失。相反一侧的计算逐行反射。此处关键是**中间列即使一度有 13 张新票也没有越过两级检查**。

实测补服务取两种时机，一种在首扫层 7 首列即 i=98 整列服务完后立即补一次，另一种直到下一次完整扫描该槽才得到服务。首扫 i≥12 的所有列只剩 O 或 E/M，故 P2 侧 1 与 P3 两侧均未提前发沿。立即补时第 0 列在补服务处取得第八票，下一扫完成对应侧 1。如等下扫，第二扫两侧依序发沿。每个位置均运行四输入、升降两序、两种补法。四扫后 256 局每对均为 6 沿，逐沿核对位置、侧序、相位和 NAND 数据，未把只看总数当成通过。第 2 扫恢复完整传递，之后按 §5 的无延后结论继续。没有穷举任意插入时间。

### 4.2 C 的周期复位

孔号用物理格 uB+y，奇数扫只跳层 0 与层 10 首列开头 h 槽，偶数扫全放。输入 00。除了指定的升序原局，每组还实查原布局降序、连同跳过侧一起反射的布局升序与降序。每隔六扫包含完整放行，覆盖所有活槽。

| B | 原孔闭区间 | h | 四种组合的 P2、P3 结果 | 2/8/14 扫末 |
|---:|---|---:|---|---|
| 14 | 14…19 | 4 | 各 28，逐沿正确 | 相同 |
| 18 | 18…24 | 5 | 各 28，逐沿正确 | 相同 |
| 18 | 18…25 | 6 | 各 28，逐沿正确 | 相同 |

比较对象包括全板各原始字、物理多数的上次字、m 与 d 各侧上次发相。实际比对三条记录的 (扫号,展开列,行,侧,字) 序列，非仅板哈希。调度奇偶也相同，故六扫周期可续接。旧规则简单双向要求左右 H 同时更新时的 14 沿退化没有在这些局重现。

## 5　门控 B 的证明与核对

### 5.1 单卡字和无噪逻辑

共同父字与门的八个映射直接由表核对。首列 NAND 使 (00,01,10,11) 分别到 (10,10,11,01) 并翻相，其余列直通。统一初态从第一代起在三数据周期中运行，连同相位是六代周期。

单个合法锁槽或一个物理格的 14 层合法锁字不会产生 E/M。于是新标记与两个交叉否决分支均不可达，H、U 对实际结果的影响严格消失。每个 P 内物理 y 各异，任何单格至多占一针。至少 n−1 根为共同真字，唯一胜者驱动该槽。由列归纳，所有未锁槽每扫按代推进，列内任意次序均成立。不要求锁点及时自愈。每个端口至少 B−1 票。逐 n、门、八背景、八替代、各偏移的 2816 个单异议输入均通过。

反向上界用首列 y=0,1 锁为统一初字。两个旧字所在前缀进入下一列后，至少前四行看到两个旧字，无法写成新字。长度 k≥2 的旧前缀每列向内扩至少两行直至全旧，末列继续向接头给出原输入。锁整格同理，附加锁点也只会保留旧字。故 d_stuck 在单槽和整格两种口径均为 2。锁 y 最高两行给出反射见证。

### 5.2 纯擦除与 IE 的共用计数

定义缺源为物理 E、物理锁定旧非法字 I，或健康槽主动产生的 M。旧非法集按冻结 decode=63 确定，共 1016 个，均非本码八字、E 或 M。实查 24 个落在恰一位球，130 个落在恰二位球，862 个在球外。**不假定 I 一定弃权。**

初态每个窗的精确字至多一种。在无噪逐列扫描中，P 和 U 分别来自已完整处理的列或尚未处理的上代末列。两窗可属不同代，各自内部仍只有一种真硬票。交叉否决不启动。若 P 尚有真硬票，除 E/M 外最多混入一枚 I，规则直接取硬票或产生边缘 M。若 P 全缺源，则至多一枚 I，必写 M。故已处理列只含本代正确硬字和缺源。H 只看是否精确等于 E，健康槽从不主动产生 E，因此 H 的该谓词完全不依赖列内先后顺序。

记 a_j 为展开列 j 的物理伤数，含 IE 的一格 I，m_j 为该列健康 M 数的上界，k=a_j+m_j，h 为全板受伤物理格数。求后一列的健康 M 上界。R 是父窗全缺源的位置，J 是双侧边缘标记位置。以下推导在 k≤h<B/2 下使用。

1. 长度 l 的连续缺源段，贴板边对 R 贡献 max(0,l−3)，内部贡献 max(0,l−6)。有 R 时 |R|≤k−3。若 P 或 U 原伤少于两格，J 为空。
2. 任一 J 都要求连续两个 E 和紧贴的五个精确活字，且在 U 同位有两个 E。一个连续段至多在两端各启动一次，贴边段至多向内一次。按启动端的最外缺源位置分别向 P、U 的对应锁格作单射，两端若属于同一段也用到不同锁格。因此 |J|≤min(a_j,a_{j−1})。同方向两个七针模式不能重叠，因为前一个的 E 会落入后一个的活字区，或相反。故 |J|≤2⌊B/7⌋≤4（只用于四宽外部证明）。
3. 若 R 非空，一个贡献 R 的贴边段至少损失 3、最多补 1，一个内部段至少损失 6、最多补 2。无 R 贡献的段，启动数也不超过该段长度。故 |R∪J|≤k−2。这些上界还以全部缺源行掩码独立枚举核对，按最宽松的 U、H 许可计算。
4. 同一物理列折返时，P[2s]=E 必有 H[2s]=E，J 为零，且原锁位置仍锁。健康 M 只能来自原来已为 M 的中心，故 m_{j+1}≤max(0,min(m_j,k−3))。这个判断只用针值，不向规则提供折返标签。

先取末列 m=0。首次由末列进入第 0 列是同物理列折返，仍有 m₀=0。物理伤数向量与其逆序拼成一个 2B 长度的周期，连续检查两个周期，若末界相同可归纳重复到任意圈。每个伤数向量覆盖该列所有可能的行放置。以下是实跑的有限证书，无需知道 B 以外的测试参数。

```python
for b in (6,10,14,18):
    count=0
    for h in range(b//2):
        for sites in cwr(range(b),h):
            count+=1
            line=[0]*b
            for u in sites:line[u]+=1
            a=line+line[::-1]
            m=0
            for j,p in enumerate(a+a):
                k=m+p
                assert k<=h
                q=a[(j-1)%(2*b)]
                if j%b==b-1:m=max(0,min(m,k-3))
                elif min(p,q)<2:m=max(0,k-3)
                else:m=max(min(p,q,4),k-2)
                if j==2*b-1:first=m
            assert m==first
    print(b,count)
```

| B | 已核对的列伤数向量总数 | 无论升降序均保证的 h | d_erase |
|---:|---:|---:|---:|
| 6 | 28 | 0…2 | 3 |
| 10 | 1001 | 0…4 | 5 |
| 14 | 38760 | 0…6 | 7 |
| 18 | 1562275 | 0…8 | 9 |

本版没有需要另放行的例外。每列至少 B−h 张真字。两代之间的部分扫描只有旧真字、新真字、E/M 和至多一枚锁 I，其他数据不可能过半。只需注意同一相位重现时上一代合法字已被整扫替换，锁 I 也不足以单独发沿。东侧层 7 首列物理锁半宽 E，分母不减，严格多数永远不可达。实查四宽、四输入、双向各取无孔、东侧少于半宽一孔和正好半宽，四扫验证少一孔恢复与正好半宽切断。故表中距离取等。

**IE 实例。** B=18，三孔加一个 I 按 h=4 计，每列至少 14 个精确真字，足以压过单张可能的错误软票。除上述证明外，对每个旧 I 枚举门型、背景、n 和非擦除真父数量。位置不影响一般票分支，I 在窗内时七针边缘模式不可能全由 E 和硬票组成。共 1016×2×8×22=357632 项。再以西侧 y=0…2 锁 E、y=3 锁 001、003、00B、3D3 分别跑双向六扫，m、d 每对各 12 正确沿。

锁成 0CB 时，该字在旧协议为非法，在新协议距 0EF 两位。输入 00 升序时首个 P2 侧 0 的 d 沿在 y=12 出现，m 到 y=13 才出现，实测两者均正确。清洁域中必须逐动作 m=d。有软锁字时应分别核对正确侧序与数据，禁止强求同一服务步。


## 6　门控 D 和副作用

下表均为直通，O=000，N=0EF。四针输入偏移 0…3，七针为 −3…3。未列 U 默认为全 O，H 默认为 O。所有行均实查原向、反射和冻结自服务两次，附录的 cases 与本表同序。

| # | P | 额外条件 | 旧值→返回 | 依据 |
|---:|---|---|---|---|
| 1 | E 001 002 003 | — | N→O | 两枚一位锚点加一张二位助票 |
| 2 | E 001 002 00B | — | N→O | 00B 弃权，2/3 恰过 |
| 3 | E 0EE 0ED 0EC | — | O→N | 反相目标的两锚加助票，定相来自 P |
| 4 | E 001 002 0CB | — | N→O | 0CB 给 N 二位错票，O 仍达 2/3 |
| 5 | E 003 005 006 | — | N→N | 无锚点，三枚二位票也不能起相 |
| 6 | E O O 007 | — | N→O | 两硬字带一个未知 |
| 7 | E E O 3D3 | — | N→O | 3D3 近 3D2，单异常让位于唯一硬字 |
| 8 | E E E 0CB | — | N→M | 剩下软锁字不能作为唯一来源 |
| 9 | E E E N | — | M→N | 真硬父恢复，消去 M |
| 10 | O O N N | — | O→O | 两相平分，拒写 |
| 11 | N N N O | — | O→N | 无 M 的单异议，允许推进 |
| 12 | E E N N N N N | U=E E O O O O O | O→M | 双列同端两孔，标记 |
| 13 | 同 12 | 同 U，H[−2]=E | O→N | 同格折返禁止重复标记 |
| 14 | M N N N | U=O N N N | O→O | P 标记、U 混相，拒写 |
| 15 | N N N O | U=M N N N | O→O | U 标记、P 混相，否决原单异议放行 |
| 16 | M N N N | U=O O O O | O→N | 两列可属不同代，窗内一致即可 |
| 17 | E E N N N N N | U=E O O O O O O | O→N | 仅一处共同孔，不标记 |
| 18 | E O O 001 002 003 007 | — | N→O | 有硬票、单翻、双翻及未知，五票足够 |

**(a) 自锁。** 单卡测试中 H 的全部值都无关，见 §5.1。没有等邻居先更新的条件。**(b) 周期。** 三组原局与各自变体都保持 28 沿和指定复位。**(c) M 和噪声。** 单个 M 不能作为 E 再触发边缘标记。没有 E、I、未知且其他字全为同一硬字时，一段纯 M 经前向服务按两端各缩三行，贴边则只缩内侧，全 M 整列除外。该结论假定 U 无混合，不适用于持续噪声。

具体风险有三种。第一，E 和 M 只差一个物理位 0x010，健康标记可被翻成 E。第二，例 14、15 表明单一标记叠加一个不同硬字足以把本可通过的单异议服务转成保持，冻结输入可使该槽一直停住。第三，四针 M M M 007 会继续写 M，若整板全 M，无噪时这是吸收态。另一方面从合法清洁初态无 E 时，单个位翻转或同一字两位翻转均不足以新造 E/M，且 r≤2 球不重叠。没有据此估计 110k 下 M 的寿命、错球反馈率或全板停滞概率。实施时要分开记录边缘标记、无源标记、两种交叉否决、M 清除、M→E 噪声和发沿前的连续拒写次数，计数只能在外部。

## 7　额外反证与接入合同

### 7.1 两条不在 16 例内的否决前缀

两例均为统一 000、升序、只跳第 0 列一槽至首扫结束。首错已在首扫出现，随后即使公平整扫也不能撤销。

1. **只移动一个孔。** B=14，西边锁 {0,1,2,3,4,6}，延后 y=13。第 0 列为 E×5 N E N×6 O。第 1 列为 M×2 N×12，分离出的孤孔不能形成朝高行的成对标记。第 2 列全 N。层 7 首列 y=7 时 P2 侧 1 先发，侧 0 仅七票。此例不要求扩大宽度或增加延迟数。
2. **B=18 连续八孔。** 西边锁 y=0…7，延后 y=17。第 0 列九张新票不足十张。第 1 列 M×5 N×4 M N×8。第 2 列 M×2 N×16，第 3 列全 N。到层 7 首列 y=9 即抢发。第二列的交叉否决已经看不到同时出现的 M 与远端异议。

第二例还有接线层面的限制。反射后取 y=10…17 为孔、延后 0、升序。按 §2 的 X/Y/Z 比较，Y 的首列十个健康槽必须全 N。X 的首列除 0 外与 Y 相同。第 1 列 y=0…6 最远看到 y=9，在 Z 的对应扫描中输入完全相同，未处理的 H 也相同，故都写 N。第 1 列剩余行不再读到延后点，与 Y 一致。第 2 列 y=0…3 的 P 最远只读第 1 列 y=6，U 最远只读第 0 列 y=6，仍与 Z 相同，必须写 N。其他行再看不到差异。到第 3 列，连 U 都追不到第 0 列。故对本接线类，若还要把 B=18 八孔远端单延后设为必过门，保留单卡全槽推进会再次遇到不可区分性。调整常数票阈值无法补足这段读距。

### 7.2 给架构员 1 号的接口清单

| 接口 | 合同 |
|---|---|
| 布线 | 14 层物理折返不变。把 B1 的 7P+6H+3Dn 改为 7P+7U+2H，U 直读两列前。截短保留偏移。编译前重新审查跨层实线和 17 槽上限 |
| 物理核 | `Word next(Word self, P, U, H, Gate g)`。只读旧值、仅返回本槽，禁板指针、父写、外部历史和运行时缓存。E=AAA、M=ABA 都登记为擦除，不投票 |
| 注伤 | E 锁整格 14 层。IE 使用冻结拒绝采样得到的同一旧非法原字，禁止改用新球外采样。锁翻与锁写的空操作由物理层处理 |
| 读口 | m 精确，d 单槽全字半径 2，再对同字严格过半。额外同时记录物理多数。只在正常清洁域要求逐动作 m=d。旧 s 的位组没有同等逻辑含义，若保留只作原始投影诊断 |
| 阴性 | NAND 仍接完整本核。直通只保留正对单父，去掉 U/H。父 E/M 则写 M，NegB 仅复制二位球唯一译出字，NegN 仅复制精确字，其余保持。按 D1 任一主口 K>0 即否决，不承诺假阳性概率为零 |
| 比较 R | R 的码表、原核、父写、观察表与外生事件带均冻结。甲的 d 每字 79 串，R 的旧数据球只覆盖控制位严格干净且 8 数据位距≤2 的 37 串。比较对象是编码、物理核及观察器的整套系统。必须同报 m，不能把差异全归于门控。两臂相同 12 位物理通量不代表相同观测容错 |
| 赛前阻断 | A–D 通过仅适用于本稿口径。§7.1 两条反例应进入确定性红队，先裁定可接受的异步域和布线合同。尚未复核全部 D1 G0–G4、66 手工集、8192 偏斜局、历史回归和随机阴性。不得用本稿替代这些验收 |

若要求只用前一列且允许增加物理半径，可作独立对照。把 ±4 仅作为否决针，九针截短窗内有 E/M 且有两个不同硬字则保持，其余使用 §3.3 从 A 开始的七针分支，不接 U/H。初查 B=14 原 16 例和三组原周期通过。此对照超出 D1 的半径 3，未计入主方案通过证书，也未作为原接线可行的证据。

## 附录　最小确定性复算

§3.3 和 §5.2 的 Python 块之后依次执行下列两块。缓存仅为离线验证的相同局部输入去重，绝不属于板上状态。物理多数、m、d 均在每次改变受观察截面时按全行重数，记录中含扫号、列和行。反例只核对首错所在的首扫。此处不进行任何随机带生成。

```python
for b in (6,10,14,18):
    top=(1<<b)-1
    def sh(x,k):return (x>>k if k>0 else x<<(-k))&top
    for k in range(1<<b):
        z=bin(k).count('1')
        if z>=b//2:continue
        # 置 1 为缺源。假定 U 的 E 足够，H 不阻止，求可能的标记并集
        r=k
        for j in (-3,-2,-1,1,2,3):r&=top^sh(top^k,j)
        edge=0
        for s in (-1,1):
            t=sh(top,3)&sh(top,-3)&sh(k,2*s)&sh(k,3*s)
            for j in range(-3,2):t&=sh(top^k,j*s)
            edge|=t
        assert bin(edge).count('1')<=min(4,z)
        assert bin(r).count('1')<=max(0,z-3)
        if r:assert bin(r|edge).count('1')<=z-2
print('mask pass')
```

```python
# 下列缓存只去重离线验证的相同输入，不属于物理规则。
@lru_cache(None)
def checked(old,lo,p,u,h,g):
    P=dict(enumerate(p,lo)); U=dict(enumerate(u,lo))
    H=dict(zip([j for j in P if abs(j)==2],h))
    r=lambda A:{-j:v for j,v in A.items()}
    v=step(old,P,U,H,g)
    assert v==step(old,r(P),r(U),r(H),g)==step(v,P,U,H,g)
    assert v==old or v in L or v==M
    return v

def trial(b,holes,skip,rounds,inp=0,rev=False,fill=None,lock=None):
    def xy(i,y):
        return (b-1-i%b if i//b%2 else i%b)*b+y
    frozen={(i,y):E for i in range(14*b) for y in range(b) if xy(i,y) in holes}
    if lock is not None:
        c,v=lock
        frozen.update({(i,y):v for i in range(14*b) for y in range(b) if xy(i,y)==c})
    w=[[frozen.get((i,y),inp) for y in range(b)] for i in range(14*b)]
    starts=[0,7*b,3*b,10*b]
    ev=[[[],[]] for _ in range(3)]
    prev=[[0]*4 for _ in range(3)]
    prev[0]=[inp]*4
    snap=[]; first=[]
    def service(i,y):
        if (i,y) in frozen:return
        a=max(0,y-3);z=min(b,y+4)
        h=tuple(w[i][k] for k in (y-2,y+2) if 0<=k<b)
        v=checked(w[i][y],a-y,tuple(w[i-1][a:z]),tuple(w[i-2][a:z]),h,i==0)
        if v==w[i][y]:return
        w[i][y]=v
        if i not in starts:return
        t=starts.index(i)
        for m in range(3):
            row=w[i] if m<2 else [R[x][1] for x in w[i]]
            win=next((x for x in L if 2*row.count(x)>b),None)
            if win is None:continue
            key=win if m==0 else L.index(win)//4
            if key!=prev[m][t]:
                prev[m][t]=key
                ev[m][t//2].append((r,i,y,t%2,win))
    for r in range(rounds):
        for i in range(14*b):
            for y in (reversed(range(b)) if rev else range(b)):
                if not skip(r,i,y):service(i,y)
            if r==0 and i<11:first.append(tuple(w[i]))
            if fill and (r,i)==fill[:2]:service(0,fill[2])
        snap.append((tuple(map(tuple,w)),tuple(map(tuple,prev))))
    def ok(row):
        x=inp
        for j,(_,_,_,side,v) in enumerate(row):
            if j%2==0:x=NAND[x]
            if j%2!=side or x!=v:return False
        return True
    assert ev[0]==ev[1]
    if lock is None:assert ev[1]==ev[2]
    else:assert all(ok(row) and len(row)==2*rounds for row in ev[2])
    return [(len(row),ok(row)) for row in ev[0]],snap,first
for high in (0,8):
    holes=set(range(high,high+6))
    for t in sorted(set(range(14))-holes):
        for rev in (False,True):
            for x in L[:4]:
                for fill in ((0,98,t),None):
                    e,s,f=trial(14,holes,lambda r,i,y:r==i==0 and y==t,4,x,rev,fill)
                    assert e==[(6,True)]*2,(t,x,rev,e)
                    assert all(sum(v==x for v in row)+sum(v in (E,M) for v in row)==14 for row in s[0][0][12:])
                    if not rev and x==0 and fill:
                        assert all(not row.count(0xEF) for row in f[7:])
for b,a,h in ((14,6,4),(18,7,5),(18,8,6)):
    for rev,mirror in ((False,False),(True,True),(True,False),(False,True)):
        holes=set(range(2*b-a,2*b) if mirror else range(b,b+a))
        e,s,_=trial(b,holes,lambda r,i,y:r%2==0 and i in (0,10*b) and (b-1-y if mirror else y)<h,14,rev=rev)
        assert e==[(28,True)]*2 and s[1]==s[7]==s[13]

legacy=set(x for x in range(4096) if not (x&36))-{0,9,3856,3865,3266,3275,978,987}
assert len(legacy)==1016 and not legacy.intersection((*L,E,M))
print(Counter(d for d in [R[x][0] for x in legacy]))
for n in range(4,8):
 for g in (False,True):
  for x in L:
   v=NAND[x] if g else x
   for t in range(n):
    for z in L:
     p=[x]*n;p[t]=z
     a=range(-3,n-3)
     assert step(x,dict(zip(a,p)),dict(zip(a,p)),{j:x for j in a if abs(j)==2},g)==v
   for u in legacy:
    for m in range(n):
     p=[x]*m+[E]*(n-1-m)+[u]
     a=range(-3,n-3)
     assert step(x,dict(zip(a,p)),dict(zip(a,p)),{j:x for j in a if abs(j)==2},g)==(v if m else M)
print("local B pass")
for b in (6,10,14,18):
 for rev in (False,True):
  for inp in L[:4]:
   for h in (0,b//2-1,b//2):
    e,s,f=trial(b,set(range(b*b-b,b*b-b+h)),lambda *args:False,4,inp,rev)
    if h==b//2:
     assert not e[0][1] and e[0][0]==4
    else:assert e==[(8,True)]*2
print("erase pass")
for z in [1,3,11,0x3d3,0x0cb]:
 assert z in legacy
 for rev in (False,True):
  e,s,f=trial(18,{0,1,2},lambda *args:False,6,0,rev,lock=(3,z))
  assert e==[(12,True)]*2
print('IE pass')
O,N=0,0x0EF
cases=[
    ([E,1,2,3],[],{},N,O),
    ([E,1,2,0x00B],[],{},N,O),
    ([E,N^1,N^2,N^3],[],{},O,N),
    ([E,1,2,0x0CB],[],{},N,O),
    ([E,3,5,6],[],{},N,N),
    ([E,O,O,0x007],[],{},N,O),
    ([E,E,O,0x3D3],[],{},N,O),
    ([E,E,E,0x0CB],[],{},N,M),
    ([E,E,E,N],[],{},M,N),
    ([O,O,N,N],[],{},O,O),
    ([N,N,N,O],[],{},O,N),
    ([E,E,N,N,N,N,N],[E,E,O,O,O,O,O],{},O,M),
    ([E,E,N,N,N,N,N],[E,E,O,O,O,O,O],{-2:E},O,N),
    ([M,N,N,N],[O,N,N,N],{},O,O),
    ([N,N,N,O],[M,N,N,N],{},O,O),
    ([M,N,N,N],[O,O,O,O],{},O,N),
    ([E,E,N,N,N,N,N],[E,O,O,O,O,O,O],{},O,N),
    ([E,O,O,1,2,3,0x007],[],{},N,O)]
for i,(p,u,h,old,target) in enumerate(cases,1):
    lo=-3 if len(p)==7 else 0
    P=dict(enumerate(p,lo));U=dict(enumerate(u or [O]*len(p),lo))
    H={j:h.get(j,O) for j in P if abs(j)==2}
    flip=lambda a:{-j:x for j,x in a.items()}
    assert step(old,P,U,H,False)==step(old,flip(P),flip(U),flip(H),False)==target,i
    assert step(target,P,U,H,False)==target,i
for x in L:
    assert step(0,dict(enumerate([x]*4)),dict(enumerate([x]*4)),{2:0},True)==NAND[x]
for b,holes,t in [(14,{0,1,2,3,4,6},13),(18,set(range(8)),17)]:
    e,s,f=trial(b,holes,lambda r,i,y:r==i==0 and y==t,1)
    assert not e[0][1] and f[2 if b==14 else 3].count(N)==b
print("A-D and two counterexamples checked")
```

