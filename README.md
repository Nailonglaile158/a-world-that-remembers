# 一个会记得的世界

**从两个字的默契，到可逆世界里的局部记忆**

如果一个世界能倒放，身在其中的人就一定读得到过去吗？

[**阅读全文**](PAPER.md)　·　[**H1 第一阶段总览**](h1/STAGE1-SUMMARY.md)　·　[**H1 第二阶段总览**](h1/STAGE2-SUMMARY.md)　·　[**原始实验协议**](EXPERIMENT.md)　·　[**不做实验也能讨论的问题**](QUESTIONS.md)　·　[**GitHub Issues**](https://github.com/Nailonglaile158/a-world-that-remembers/issues)

> 思想论文 v0.1（固定版）　｜　H1 第一阶段15轮、第二阶段4轮已封存　｜　第二阶段第5轮暂停，H2尚未运行　｜　[CC BY 4.0](LICENSE.md)

最早的问题很小。昨天 AI 已经读过的文件，今天能不能少读一点？我们从熟人之间的省略、一次误会和一篇背不出的课文出发，最后走到一个没有预装记忆、语言和智慧的数字世界。

论文里有一个用十二个格子就能检查的反例。整圈都看得见的人能恢复过去。只看三格的人在某个时刻连两个选项都分不清。这个差别使我们重新考虑“保存了多少”和“取出来要花多少代价”。

## 实验进展

第一轮只问一件事。把一小块区域搬到空白世界，先前的接触还会影响后来的探测吗？100 个背景里有 2 个在三个延迟时点都通过了原景和移植检查。换到 1,000 个新背景，只看单次探测图案的简单分类器辨认历史的平衡准确率只有 50.08%。

我们把四点循环用作部件，逐步摆出了能读写、接力和按过去经历选位读取的结构。到第十五轮，一台接收器在收到 0、收到 1 和约定时间内没收到信号时，分别让两个点合向左、右、上运动。向上那一路还能折回来，改变下一次探测的结果。把改道点挪两格，写回就失败了。

这些结果说明特定布置能做到什么。第一阶段的布局和时机经过人工选择，尚未展示自发形成或容错。[第一阶段总览](h1/STAGE1-SUMMARY.md)列出各轮证据、失败对照、复现命令和独立复核范围。

[H1第二阶段总览](h1/STAGE2-SUMMARY.md)记录了“容错与抗干扰”的四步推进：有限时限的空间冗余、承受偶数错时的只读方块、规则内物理多数投票，以及78点的端到端纠错联调。**四轮均已通过独立盲审，呈现了容错存在性与空间／单点故障代价天花板。** 最终原型占用约4457万格初态包围盒，读头慢4步仍会静默反相；尚无持续自修复、任意位置抗噪或自发形成的证明。第二阶段封存为 `h1-stage2`，第5轮暂停。关于文件压缩能否节省总开销的H2仍待检验。

[上帝原子第一阶段总览](atom/README.md#atom-stage1)（`atom-stage1`）收录第 1–4 轮探索与 AGY 独立盲审。四轮的探针读数、周期与核心判定均为零差异，计数与记录口径的例外见总览。第 4 轮两套局部规则通过预定筛查，长期抗伤和自发生长仍待验证。

[第二阶段](atom/README.md#atom-stage2)（第 5–7 轮）验证了括号树受损后仍能区分多种历史。[上帝原子第三阶段](atom/README.md#atom-stage3)（`atom-stage3`）收录第 8–14 轮及[第 13 轮后机制分析](atom/round13_analysis/ANALYSIS.md)，双态树 S1g 的伤后联合读严格认回达到 84/120，但最早在第 577 步越过规模上限。

[上帝原子第四阶段 A](atom/README.md#atom-stage4a)（`atom-stage4a`）收录第 15–18 轮与[阶段四纯理论备忘录](atom/stage4_design/)。**连续 18 轮 AGY 独立盲审均为零实质差异。** 这一阶段跳出有根树，实测证死了 1D 环、三端口图与异步双环的边界：异步信箱双环 `E2` 做到 0/304 零爆炸、75% 伤后认回与首次纯跨环救援，但缺乏非线性交互（`G3 = 0/8`）；加入单个局部可逆 Toffoli 门的 `E3` 打开全部 16/16 不重复轨迹并点亮非线性交互，却立刻引发一维环雪崩（认回跌至 5/24、跨环救援归零）；随后的 `FG_THEORY.md` 又在纸面证明单向无反馈纠错管道会把周期锁死在至多 $2n$ 步。一维简单拓扑至此正式收口封盘。

[上帝原子第四阶段 B](atom/README.md#atom-stage4b)（`atom-stage4b`）收录[八份纯理论文档](atom/stage4b_design/)与第 19–20 轮实验。R19 并行测试 D2–D5，各维度均未通过全部门槛。[AGY Pass 2](atom/round19_agy_blind/blind_report.md) 按帧标识核对，31,428/31,428 帧摘要一致。R20 的 [v8 四入射边非线性星算子](atom/round20/REVIEW.md)取得 `R20_PASS`，共 71 条轨道。[AGY 独立盲审](atom/round20_agy_blind/blind_report.md)复现了 1,265/1,265 帧，逐帧摘要文件与原归档逐字节一致。**截至本阶段，AGY 已连续独立盲审 20/20 轮，零实质分歧。**

R20 中，合法背景上的一次单边翻位不改变后续散射。原伤留在同一条边上，在两层间交换，双层总距离 `d_H ≡ 1`，没有物理擦除。T4 同层两条特定竖边同时翻位时，距离按 `8u+2` 发散。演化场占 4 位/格，加上无全局时钟的双向握手与前份缓存共 48 位/格，未计仲裁。R20 尚未测试有噪握手器与长期存储。

### [上帝原子第五阶段](atom/README.md#atom-stage5) · 有界记忆与异步读写

在二维边场里，六条边就能围出一个记忆盒。探针遇到空盒穿过，遇到存了 1 的盒子折返。出射后逐边检查，盒子与同龄、未经读取的盒子完全相同。

| 子阶段 | 主要结果 | AGY 独立核对 |
|---|---|---|
| 5A · R21–R22 | 证明 v8 无有限非空合法周期振子，构造镜像无损读出与两级 AND。原 4 位编码存在双错不可辨识下界，52 位/格的 v8c 可让双错透明。 | [1,277/1,277 帧](atom/round22_agy_blind/blind_report.md)，零差异 |
| 5B · R23–R24 | 四入射边二分定理给出限制。v9/v9c 改读八条复核边，实现六边盒 M₁、自由单星、无损反射读出、碰撞写入与逆向擦回，分别容忍单错、双错。 | [1,501/1,501 帧](atom/round24_agy_blind/blind_report.md)，零差异。红队 20/20，零反例 |
| 5C · R25–R26 | 每点五位加固模三相位替代每格 68 位标志。v9/v9c 从 76/80 位降至满前份 18/22 位、省槽 14/16 位。所测单错下无跨帧错读或死锁，同一相位寄存器双错可触发三点死锁。 | [287/287 检查点](atom/round26_agy_blind/blind_report.md)，零差异。随机异步及边界红队 20/20，零反例 |

第五阶段三组摘要文件均逐字节一致。透明性允许伤位留在原处。[第五阶段留下的三个问题](QUESTIONS.md#atom-stage5)涉及多盒互联、持续噪声下的寿命和局部执行成本。

### [上帝原子第六阶段](atom/README.md#atom-stage6) · 多盒互联、通用逻辑与异步联调

第一个盒子让探针通过时，探针与预先放好的另一束信号相遇，写入第二个盒子。第一个盒子让探针折返时，第二个盒子保持空白。把这个过程拆成各条边自行申请的局部更新，结果仍能对上。

| 子阶段 | 主要结果 | AGY 独立核对 |
|---|---|---|
| 6A · R27 | [推导多盒间距与传播边界](atom/stage6_design/STAGE6A_INTERCONNECT_AND_LOGIC.md)。纯 v9/v9c 可在有限带内换行，无法向空白区域持续南北传播。 | 理论轮，含本地验算 |
| 6B · R28 | 条件写入、双路扇出接负载与两级逻辑均复现。锚点转写使 v9、v9c 冻结判据各为 197/198。v10/v10c 直角转向另计。 | [8,036/8,036 帧](atom/round28_agy_blind/blind_report.md)，零差异。红队 20/20，零反例 |
| 6C · R29 | 五位相位异步联调共 58 条轨道。27 对满前份与省槽版共享寄存器逐动作一致，同寄存器双错可触发局部三点死锁。 | [366/366 个全域检查点](atom/round29_agy_blind/blind_report.md)，零差异。红队 20/20，零反例 |

第六阶段两对摘要文件均逐字节一致，累计 25/25 轮独立盲审零实质分歧。两级 NAND 已能接通，仍会留下额外波包和局部振子。[当时留下的三个问题](QUESTIONS.md#atom-stage6)中，持续噪声下的记忆寿命已有了有条件的答案。

### [上帝原子第七阶段](atom/README.md#atom-stage7) · 从保留伤位到局部清伤

一次翻位后读数仍对，伤位却可能留到下一次故障。在两条共面盒边持续受噪时，透明版的平均读错时间为 Θ(p⁻¹)。改为在本点成功提交时用复核值重写数据，v9c 亮盒配八位相位码 P8 可达到三阶。局部覆写会擦除信息，全状态空间不再可逆。

| 子阶段 | 主要结果 | AGY 独立核对 |
|---|---|---|
| 7A · R30 | [双地址寿命推导](atom/stage7_design/STAGE7A_NOISE_LIFETIME_AND_HEALING.md)。主动清伤后 v9、v9c 亮盒数据分别达二、三阶，五位相位仍限于二阶。 | 理论与本地摸底 |
| 7B · R31 | P8 可纠正单点两位相位错。满前份 Γ 为 34/34 邻，省槽 Γ⁺ 为 48/44 邻。六个盒口全对时，桥边仍可能误亮。 | [22,792 个检查点](atom/round31_agy_blind/BLIND_REPORT.md)，累计 26/26 |
| 7C · R32 | 在六边 V_K 与十五边 V_K+ 的随机提交顺序下分别证明三阶。北侧两条边和外围仍无噪。 | [864 个检查点](atom/round32_agy_blind/BLIND_REPORT.md)，累计 27/27 |

### [上帝原子第八阶段 A–D](atom/README.md#atom-stage8d) · 全区受噪下的六阶记忆

| 子阶段 | 主要结果 | AGY 独立核对 |
|---|---|---|
| 8A · R33 | P8 单点三错可使两段历史无法区分，W8 也可能主动误修。P18 码距 12/12/12，在纠五错且六错全报非法的单寄存器三值码中位宽最小。 | [理论与本地摸底](atom/stage8_design/STAGE8A_DEADLOCK_RECOVERY_AND_ALL_PLANE_NOISE.md) |
| 8B · R34 | 相位闭锁寿命达六阶。固定或独立几何联合服务间隔 G 的每窗风险放大系数为 E[G⁶]/E[G]。间隔逐次倍增即使弱公平也可退回一阶。 | [632 个检查点](atom/round34_agy_blind/BLIND_REPORT.md)，累计 28/28 |
| 8C · R35 | 三条空间路径、单边二元线性码和每通道 m 组不交估计给出 3m ≤ 2w。v9m3、v9m4 分别用 5、6 位数据槽达到五、六阶。 | [理论与本地摸底](atom/stage8c_design/STAGE8C_DATA_LAYER_BREAKTHROUGH.md) |
| 8D · R36 | 48 位/格 v9m4 zero + P18。两条共面边同时擦零仍可击穿。同一批轨道按探针看读错居多，按实际成功提交看闭锁居多。 | [960 个检查点](atom/round36_agy_blind/BLIND_REPORT.md)，累计 29/29 |

**已证明的范围。** 在四条硬公理下，固定有限开边补丁上所有在场数据位与相位位每窗独立以概率 p 翻转。按 [R36 的四种服务安排](atom/round36/REPORT.md)，亮盒首次闭锁或实际成功读口首错的较早者，其未截尾期望在 p→0 时为 **Θ(p⁻⁶)**。D1、D3 的联合服务间隔有界。X25 每窗有提交请求，R25 随机给出联合服务，后两者的维修等待有几何尾，可能任意长。

**累计连续 29/29 轮 AGY 独立盲审，核心动力学与读数零实质分歧。** 本次四对确定性回放摘要文件逐字节一致。寿命证明与随机统计由主仓另列。**尚待解决**的是 [8E 有噪级联计算、局部抗饥饿、寿命随尺寸增长与物理熵导出](QUESTIONS.md#atom-stage8d)。

## 邀请接手

| 如果你有兴趣… | 可以从这里开始 |
|---|---|
| 用纸笔推翻一个猜想 | [第六节的反例](PAPER.md#s6)与[问题 Q1](QUESTIONS.md#q1) |
| 写几十行更新规则，或独立复现实验 | [H1 原始协议](EXPERIMENT.md)或[第十五轮盲审用例说明](h1/fifteenth/REVIEW.md)，无需大模型和训练数据 |
| 降低 AI 重读文件的成本 | [H2 保真与开销](PAPER.md#s8)，欢迎贡献不含隐私的测试题 |
| 研究语言、心理或社会协作 | [默契能否被继承](PAPER.md#s4)，欢迎指出类比在哪一步失效 |

欢迎在 Issues 留下认领意向、独立仓库链接、负结果或反例。不同实现可以并行，直接指出设计缺陷也很有帮助。回复时请注明版本和章节，方便后来者找回你当时读到的主张。

## A World That Remembers

*The v0.1 paper is preserved. [H1 Stage 1](h1/STAGE1-SUMMARY.md) covers 15 rounds; [H1 Stage 2 overview](h1/STAGE2-SUMMARY.md) covers four independently blind-reviewed rounds on fault tolerance. Both stages are archived. Stage 2 Round 5 is paused; H2 has yet to run.*

Why does an AI need to read the same file again? Starting from the cost of shared context, we distinguish global reversibility, local access to a trace, and the influence of that trace on a later interaction. A twelve-cell counterexample separates the first two. In a reversible block cellular automaton, a carefully arranged receiver produced three distinct responses to 0, 1, and no signal within a fixed window. One response changed how the receiver reacted to a later probe. These experiments rely on precise placement and timing. H2 asks whether a compressed document saves work once verification and handover costs are included.

Stage 2 progressed from spatial redundancy and a read-only timing-tolerant block to a physical majority voter and a 78-particle end-to-end correction circuit. **All four rounds passed independent blind review with zero discrepancies. They demonstrate fault-tolerance existence results and expose a ceiling set by these prototypes’ space costs and unprotected single points of failure.** The final layout spans about 44.57 million cells in its initial bounding box; a four-step delay of the readout clock can silently invert the result. The archive, tagged `h1-stage2`, includes these counterexamples. It does not establish continuous self-repair or protection against arbitrary noise locations.

[Read the paper in Chinese](PAPER.md) · [H1 Stage 2 overview](h1/STAGE2-SUMMARY.md) · [Replication proposal](EXPERIMENT.md) · [Contribute in English or Chinese](https://github.com/Nailonglaile158/a-world-that-remembers/issues)

## 引用与版本

Nailonglaile158（2026）。《一个会记得的世界：从两个字的默契，到可逆世界里的局部记忆》。思想论文与研究提案，v0.1。[固定版本](https://github.com/Nailonglaile158/a-world-that-remembers/blob/v0.1/PAPER.md)。

讨论由作者发起，AI 协助推演、文献查找与写作。本文及配套文字以 [Creative Commons 署名 4.0 国际许可协议](LICENSE.md) 发布。
