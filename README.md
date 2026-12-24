# 一个会记得的世界

## God Atom 2.0-B3 · Round 54 正式晋级

**[R54 预注册](atom/round54/DESIGN_AND_PREREG_FINAL.md)的 47 项必要检验全部通过，[AGY #39](atom/round54_run/AGY39_CLOSEOUT.md) 独立复现零差异。** 2.0-B3 每次服务只改被抽中的一个槽。宽 18、110,000 ppm 下，八项核心测试的纠错读口有 **3,836 / 3,840** 个端点完成 25 圈。其余四个来自同一 H2 环境 r=47，四输入的 P3d 都在第 5 圈后因错序首停。四项百圈长跑共 512 / 512 个端点满程。满程只说明在观察上限前未失败。

[冻结局部核](atom/round53_2b_smoke/src/atom.c)（VERSION=3） · [R54 全部判据和数据](atom/round54_run/STAGE2_REPORT.md) · [Lean 4 局部证明](atom/formal/lean4/README.md) · [开源方法论 SKILL.md](atom/skills/preregistered-blind-research/SKILL.md)

### 四条硬公理

1. **零绝对坐标**　转移只读自身、局部针脚和门型，不读位置或阵列宽度。
2. **零全局时钟**　异步单槽提交，没有全局同步、奇偶切换或广播。
3. **规则内无尺寸上限**　每槽 12 位，7P + 7U + 2H，切比雪夫半径至多 3，规则与 B 无关。
4. **零外部免费燃料**　开边界不环绕，无外部复位或钳位，所有物理位承受相同边际噪声。

### 从 1.0 到 2.0-B3

| 版本与阶段 | 试验规模和主判口径 | 决定 |
|---|---|---|
| [R50 · 1.0](atom/round50/R50_V3_REPORT.md) | 每次最多联写子槽和两父槽。110k、宽 18、每题 64 环境，精确口 P2m / P3m 均 K 在 S 为 22.4766 / 22.6484，X 为 22.2188 / 21.6953 | 1.0 冻版 |
| [R51 · 诊断](atom/round51/REPORT.md) | 分离三格擦除、非法卡字与边带失速，定位父写诱发的瞬态多数 | 保持 1.0 |
| [R52 · 单槽初版](atom/round52/STAGE1_REPORT.md) | 摸底的 384 张非阴性候选板，m 和 d 四口共 1,536 个端点全部 K=0 | 止于摸底 |
| [R53 · B3](atom/round53_run/STAGE2_REPORT.md) | 3,200 作业，76,800 端点，400k 首段每宽 96 环境 | **46/47，保留 1.0** |
| [R54 · 同一 B3](atom/round54_run/STAGE2_REPORT.md) | 新带 3,520 作业，84,480 端点，400k 首段每宽 256 环境 | **47/47，晋级**。F1a、F1b、F2、F3、F4、F5 分别通过 4、4、16、8、4、11 项 |

**为何重做一轮？** R53 唯一未过项是 400k 下 6→10 的 P3d。均 K 差为 +4/3，但正式下界为 −0.150206，不能用自举替代。R54 用独立样本，未合并旧带。6→10 的 P2d / P3d 下界升至 0.866588 / 0.731443。B3 双口均 K 在宽 6、10、14、18 分别为 0.032227 / 0.014648、1.481445 / 1.328125、12.757812 / 11.888021、22.239583 / 21.888021。10→14 只配对宽 10 的前 96 个环境，14→18 也用 96 个。这里只检验有限宽度，不推断渐近临界点。

#### 宽 18 同带比较

R 是冻结 1.0，C 是单槽 B3。表中每格为 P2 / P3 的平均完成圈数 K，按环境等权，每环境四输入。m 只收精确字。d 逐槽无状态纠错，再取至少 B//2 + 1 票。R.d 每中心接受 37 串，C.d 用 C12-D6 全字半径 2 球，每中心接受 79 串。C 的物理投票按距离 0、1、2 赋权 4、3、2。比较同时改变编码、接线、转移和读口，不能把差异单独归因于取消父写。

| 工况 | R53 R.d | R53 C.d | R54 R.d | R54 C.d | R54 C.m |
|---|---:|---:|---:|---:|---:|
| S | 21.103125 / 21.328125 | 25 / 25 | 19.98125 / 20.390625 | 25 / 25 | 25 / 25 |
| X | 19.240625 / 19.440625 | 25 / 25 | 18.9625 / 19.7625 | 25 / 25 | 25 / 25 |
| E | 0.025 / 0.04375 | 25 / 25 | 0.11875 / 0.1125 | 25 / 25 | 25 / 25 |
| IE | 0.03125 / 0.00625 | 25 / 25 | 0.0875 / 0.11875 | 25 / 25 | 25 / 25 |
| W2 | 11.20625 / 12.265625 | 25 / 25 | 10.70625 / 11.246875 | 25 / 25 | 24.4875 / 24.75 |
| H2 | 15.35625 / 15.090625 | 25 / 25 | 15.08125 / 14.171875 | 25 / 24.75 | 25 / 24.7875 |
| W3 | 0.675 / 0.50625 | 25 / 25 | 0.8625 / 0.6625 | 25 / 25 | 1.1375 / 1.325 |
| H3 | 1.84375 / 1.68125 | 25 / 25 | 1.54375 / 1.19375 | 25 / 25 | 3.09375 / 3.68125 |
| W5 | 0 / 0 | 24.291667 / 24.854167 | 0 / 0 | 25 / 25 | 0 / 0.083333 |
| H5 | 0 / 0 | 25 / 25 | 0 / 0 | 25 / 25 | 0 / 0.083333 |
| P | 0 / 0 | 22.380208 / 22.708333 | 0 / 0 | 22.239583 / 21.888021 | 0.091146 / 0.054688 |
| LS | — | 99.609375 / 100 | — | 100 / 100 | 100 / 100 |
| LE | — | 100 / 100 | — | 100 / 100 | 100 / 100 |
| LW3 | — | 100 / 100 | — | 100 / 100 | 0.4375 / 1.5 |
| LH3 | — | 100 / 100 | — | 100 / 100 | 2.421875 / 1.796875 |

S 为均匀噪声，X 为四位突发，E 为三格擦除，IE 叠加非法卡字。W / H 后的数字为西列 / 边带减速倍率。P 为 400k，其余为 110k。L 开头仅测候选，上限 100 圈，其余上限 25 圈。破折号代表未测。原始汇总见 [R53 六口表](atom/round53_run/stage2/six_ports.csv) 和 [R54 六口表](atom/round54_run/stage2/six_ports.csv)。

- **五倍慢带**　R54 的 W5、H5 各 12 个环境，双 d 口合计 192/192 满程。两题的 m 口均值都只有 0 / 0.083333。预注册只检验五倍样本防退。
- **负控**　两轮正式阶段各 21,760 个主端点，按现行分层规则均零违规。若沿用 R52 的任何 K>0 即否决，原 NB/NN 分别有 405、336 个阳性端点，扩至四题分别有 435、370 个，两轮都会失败。[R54 分层明细](atom/round54_run/stage2/negative_summary.csv)
- **执行偏差**　阶段内采用同机分程序托管，隔离弱于独立第三方。R53 开钥后发现匿名标签复用，R54 改为开钥前审计 90 个唯一 ID。R54 开钥后另发生重复 n 参数错误，[输出适配记录](atom/round54_run/stage2/post/OUTPUT_NOTE.md) 与两轮报告均保留。

### 独立复现和可证边界

按项目方签收记录，AGY **连续 39/39 次独立盲审零差异**。下表列最近两次。全轨迹按规范串接散列核对，沿和终板逐字段、逐字节比对。阶段报告保留外审前状态，最终签收见收据。

| 外审 | 案例 / 口 | 事件 | 沿 | 复现 | 统计决定 |
|---|---:|---:|---:|---|---|
| [#38](atom/round53_run/AGY38_CLOSEOUT.md) | 68 / 408 | 1,846,521,121 | 7,227 | 0-diff | 保留 1.0 |
| [#39](atom/round54_run/AGY39_CLOSEOUT.md) | 68 / 408 | 1,880,494,139 | 7,128 | 0-diff | 2.0-B3 晋级 |

**五个可重现的零噪声反例**限制了结论。后四例均为 P2 侧 1 抢发，物理多数、m 与 d 同时错序。见 [闸门 1](atom/round54_run/GATE1_REPORT.md) 和 [回放证据](atom/round54_run/gate1/boundary.json)。

| B | 故障 | 调度 | 首次失效 |
|---:|---|---|---|
| 6 | 锁槽 0、1 | 依次服务 2、3、4、5、10、11 | 6 步后吸收 |
| 14 | 洞 y=0–4、6 | 延后 12 | 第 809 步，末槽 1379，8 票 |
| 14 | 洞 y=0–4、6 | 延后 13 | 第 1,337 步，末槽 1379，8 票 |
| 18 | 洞 y=0–7 | 延后 17 | 第 2,221 步，末槽 2277，10 票 |
| 18 | 洞 y=0–6 | 延后 15、17 | 第 2,227 步，末槽 2277，10 票 |

[Lean 4 工程](atom/formal/lean4/)证明局部值模型的接收球互斥、反射不变、固定邻域幂等、全域确定性和禁止新写 E。若自身原为 E，拒写可保留 E。证明不涉及无限时间存活，也未证明 C 编译器或完整驱动等价。

**公开复核**　在仓库根目录运行 `python3 -B atom/verify_release.py` 检查主机收据，在 `atom/formal/lean4/` 运行 `lake build` 和 `python3 -B verify_algebra.py`。Git 保留源码、报告、摘要、承诺和校验清单。大体积原片、超过 50 MiB 的文件、构建产物、密钥、开钥映射和隔离区回传不随仓库发布。历轮完整 `verify.sh` 依赖本地全量档案。

---

## 项目起点与历史档案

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

**截至第八阶段 D，连续 29/29 轮 AGY 独立盲审，核心动力学与读数零实质分歧。** 本次四对确定性回放摘要文件逐字节一致。寿命证明与随机统计由主仓另列。[当时留下的问题](QUESTIONS.md#atom-stage8d)包括有噪级联计算、局部抗饥饿、寿命随尺寸增长与物理熵导出。

### 上帝原子第八阶段 E 与第九阶段 · 尺寸增大，能多算几圈？

| 子阶段 | 主要结果 |
|---|---|
| 8E · [R38](atom/round38/REPORT.md) | 一次性双 NAND 级联在 p=0.025 时，D1、X25 两种调度的严格成功率分别比同宽对照高 38.77、37.89 个百分点。升至 0.035 时，两者都只成功 70/1,024 次。 |
| 9A–9B · R39–44 | [局部抗饥饿](atom/round40/ROUND40_REPORT.md)延长了受限寿命。[单个宏观位](atom/round42/ROUND42_REPORT.md)在五种尺寸上越大记得越久，但[固定三触点](atom/round44/ROUND44_REPORT.md)的正确往返圈数随宽度增大而下降。 |
| 9B · R45–49 | 从[分布式接收](atom/stage9b3_design/)和[空间绕洞](atom/stage9b5_design/)到[反馈反相](atom/round48/ROUND48_REPORT.md)，再接入 [NAND 与扇出](atom/round49/ROUND49_REPORT.md)。R49 在 10,500 ppm 下，宽度 B 从 6 增至 10、14，有证平均圈数从 0.0034 增至 0.1675、1.5112，受限寿命也逐段上升。两种逻辑操作具有函数完备性，实验只覆盖这台有限反馈机。 |

**敌对反循环大考。** 去掉内部审计，只让外部读口计圈，[初考](atom/audit_grand_exam/GRAND_EXAM_REPORT.md)和[固定时间补考](atom/audit_grand_exam_bb/BB_MAKEUP_REPORT.md)均未确认反转。[固定目标 25 圈终审 PASS](atom/audit_grand_exam_kcap/KCAP_EXAM_REPORT.md)。两档噪声、两个严格读口在 6→10→14 的平均正确圈数、终点时间和满圈率均逐段显著上升。14→18 的圈数差区间跨零，固定时间内的吞吐优势仍未得到支持。

### 上帝原子 1.0 · Round 50（R50-v3）基线正式冻版

[冻结报告](atom/round50/R50_V3_REPORT.md)与[预注册](atom/round50/PREREG.md)随 `v1.0-god-atom-r50` 归档。每槽 12 位，局部读取半径 3，父槽回写半径 2，一次动作按原子快照提交。两个外部主读口 P2m、P3m 只在同一完整合法字严格过半时发出结果。旧口 P2s、P3s 同轨对照，读口均不参与物理决策。

- **正确圈数 K，以 25 圈封顶。** 每位 110,000 ppm，连续时间随机服务。独立翻位 S、同格四位突发 X 各用双主口，B=6→10→14→18 共 12 个相邻尺度 ΔK 的单项 95% 区间下限全为正。B=18 满圈率为 76.6%–84.0%。阴性对照 B、N 合计 0/4,096 个主口终点完成一圈。只关父回写，B=18 两口平均少算 22.3、22.6 圈。
- **损伤与调度边界。** 从统一合法初态按升序服务，四档宽度的擦除读出距离为 3、5、7、9，卡死距离均为 2。三条使旧口错序的公平周期中，新口逐沿吻合。另搜寻 285,599,793 次活槽服务，未见吸收态、物理多数错或主口错漏。任意公平调度下的持续交付仍无证明。
- **AGY 独立盲审连续 36/36 轮核心结果零差异。** [第 36 次交接记录](atom/HANDOVER_R50_TO_R51.md)与[主仓回放摘要](atom/round50/frames.sha256)对应的 38/38 例终板和全轨迹 SHA-256 均一致，独立红队 24/24 通过。`micro_s_B10_00` 的事件计数按末步记 3、按全带累计记 6，两项哈希均相同。

### [五项地狱级极限外审](atom/audit_r50_v3_torture/TORTURE_REPORT.md) · 哪些条件会打穿基线？

[预注册](atom/audit_r50_v3_torture/PREREG.md)按每题最差工况裁决，**3 项 SURVIVED，2 项 BROKEN**。交接单的“3.5 项守住”另计了复合伤中通过的半项 M2。

| 压力 | 实测结果 |
|---|---|
| 固定空间失速 · BROKEN | H1 固定随机速率的理论极端比为 16 倍，H2 将西列与边缘行降至 0.2 倍后再归一化。两组平均 K 均接近零。 |
| 复合伤 · BROKEN | M1 开局将一格 14 槽锁成同一非法残码，叠加删格与噪声，尺度反转失效。M2 运行中冻结一格仍通过，B=18 双口平均均约 20.6 圈。独立对照 J 双邻槽卡死也通过。 |
| 跨格 12 位陨石坑 · SURVIVED | C1 的 2×2 区域与 C2 的连续三格突发下，双口三个相邻尺度的 ΔK 下限均为正，B=18 满 25 圈率约 70%–77%。 |
| 百圈马拉松 · SURVIVED | B=18 满 100 圈率为 36.7%–44.9%。主口前后各 50 圈的失效率差未显示显著老化，无法据此外推无限寿命。 |
| 超长饥饿 · SURVIVED | 零噪声下 4,096 场、503,289,325 次活槽服务，未检出吸收态、物理多数错或主口错漏。 |

[Round 51](atom/HANDOVER_R50_TO_R51.md) 先扫均匀噪声与宽度 (p, B)，再分档测局部失速。用同一随机带拆开 M1 的非法整格和删格效应，追踪 M2 种子 `870000018090` 中父回写后仅维持 5 个服务步的 10/18 错字多数。

**复现说明。** 本版按 50 MiB 上限保留本地原始结果，另含早期 audit_r50_v2 的超限 JSON。使用与原实验一致的运行环境时，大体积原始 JSON 均可通过对应目录的锁定源码与种子 100% 确定性重建，并用已入库的 SHA256SUMS.txt 核验一致。请在独立副本的 [round50](atom/round50/)、[stage10_r50_v3](atom/stage10_r50_v3/) 中分别执行 `python3 r50_v3.py run`，在 [audit_r50_v3_torture](atom/audit_r50_v3_torture/) 中执行 `python3 torture_r50_v3.py run`，再在各目录执行 `shasum -a 256 -c SHA256SUMS.txt`。保留冻结原件不动。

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
