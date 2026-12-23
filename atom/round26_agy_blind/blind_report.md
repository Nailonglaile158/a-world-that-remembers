# Stage 5C · Round 26 独立隔离盲审与异步红队压力测试报告

## 结论摘要

- **未发现规则歧义，未发现五位加固相位协议（`phase5_full`、`phase5_zero_prev`、`phase5_perm`）的任何反例或漏洞。**
- **任务一（46 例盲包独立复现）**：全部 46 例、287 个检查点、44,563 条动作（43,988 次成功提交、482 次阻塞、93 次显式翻位）严格按相对端口和局部寄存器独立回放完成。12 对 `phase5_full` ↔ `phase5_zero_prev` 配对用例逐动作许可、原始 `curr` 字、解码相位与进度 `k` **0 差异**。
- **跨帧错读核查**：任务一全部 114 次跨帧错读均发生在非加固基线协议注入故障后（`edge_flag`: `R001`/`R003` 各 1 次；`bare_phase`: `R006`/`R007` 各 56 次）。**所有五位加固协议用例（`R008–R046`）跨帧错读均为 0**。
- **任务二（20 例独立异步红队测试，种子 `20261226`）**：**20 / 20 全部通过，0 反例**。在大量真实阻塞重试（最高 3,998 次/例）的野生随机点名调度下，所有加固协议性质（无死锁/活锁、逻辑 0 差、单错容忍、省槽等价、边界机制行为）均按预期成立。

---

## 1. 隔离环境与输入校验

- 工作目录：`/Users/wang/Documents/agy_blind_sandbox/round26/`
- 运行环境：macOS (zsh)，`Python 3.9.6`，仅使用 Python 3 标准库，未联网、未安装第三方包、未访问隔离目录外任何文件。
- 输入 SHA-256：
  - `AGY-blind.zip`：`532eaa9d526d35d78e88f902eeddadd87d44f270fbff40d395beb1a1b7d78d7f`
  - `input/DESIGN.md`：`6963ce36136c4b939e4b32cd70e36f6c0d195a58beedc16d5b812d2b787d5739`
  - `input/cases.csv`：`aed21a8e04c9a8c254fcca490e766d2a266802c33d3d2ee6ce55a50c5f7b7512`
  - `input/inputs.json`：`0decc2bce84b7639cd727b147b8aec8941b5d8d0bd555fa63b31f08755578008`

---

## 2. 任务一：盲包独立复现汇总

全部 46 例结果已写入 [blind_frames.sha256](file:///Users/wang/Documents/agy_blind_sandbox/round26/blind_frames.sha256) 与 [blind_summary.json](file:///Users/wang/Documents/agy_blind_sandbox/round26/blind_summary.json)。

### 全局统计
| 指标 | 数值 |
|---|---:|
| 总用例数 / 检查点数 | 46 / 287 |
| 总动作数 | 44,563 |
| 成功提交 / 阻塞 / 翻位 | 43,988 / 482 / 93 |
| `curr` 槽读 / `prev` 槽读 / `zero_prev` 省槽读 | 693,280 / 350,545 / 187,583 |
| 跨帧错读总数（`edge_flag` + `bare_phase` / `phase5_*`） | 114（114 / **0**） |
| 满前份与省槽配对逐动作差异（12 对） | **0** |

### 阻塞、错读与非零逻辑差明细
| 用例 | 模型 / 协议 / 分组 | 阻塞数（原因） | 跨帧错读 | 最大四类差 `(curr, prev, phase/flag, total)` |
|---|---|---:|---:|---|
| `R001` | `v9 / edge_flag / T1-G01` | 0 | 1 | `(0, 0, 1, 1)` |
| `R002` | `v9 / edge_flag / T1-G02` | 10（`flag_illegal_11`: 10, `self_leads`: 165） | 0 | 无错读 |
| `R003` | `v9c / edge_flag / T1-G01` | 0 | 1 | `(0, 0, 1, 1)` |
| `R004` | `v9c / edge_flag / T1-G02` | 10（`flag_illegal_11`: 10, `self_leads`: 165） | 0 | 无错读 |
| `R005` | `v9c / bare_phase / T2-G03` | 231（`delta_eq_2`: 1936） | 0 | 死锁/等待 |
| `R006` | `v9 / bare_phase / T2-G04` | 0 | 56 | `(1, 0, 2, 3)` |
| `R007` | `v9c / bare_phase / T2-G04` | 0 | 56 | `(2, 0, 2, 4)` |
| `R033` | `v9c / phase5_full / T3-G17` | 231（`delta_eq_2`: 1936） | 0 | 2 位翻位诱导环等待 |
| `R021–R024, R027–R032` | `phase5_full`（`flip_curr` 1 位） | 0 | **0** | 均 `(1, 1, 0, 2)`，不扩散 |
| `R041–R042, R044–R045` | `phase5_zero_prev`（`flip_curr` 1 位） | 0 | **0** | 均 `(1, 0, 0, 1)`，不扩散 |

### 12 对 `phase5_full` ↔ `phase5_zero_prev` 配对核验
`R008↔R034`、`R009↔R035`、`R011↔R036`、`R012↔R037`、`R018↔R038`、`R017↔R039`、`R019↔R040`、`R021↔R041`、`R023↔R042`、`R025↔R043`、`R027↔R044`、`R030↔R045`：逐动作许可、原始 `curr` 字、解码相位与进度 `k` **全部 0 差异**。

---

## 3. 任务二：独立异步红队压力测试（RT01–RT20，种子 `20261226`）

完整代码在 [blind_sim.py](file:///Users/wang/Documents/agy_blind_sandbox/round26/blind_sim.py)，逐例明细见 [redteam_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round26/redteam_results.json)。

野生随机调度在有限因果锥（`domain` 扩展至覆盖深度 6/5 所需的完整 `Γ` 锥，目标深度外环缓冲节点固定 `k=0`）上不预筛选许可，完全随机点名尝试提交，允许大量真实阻塞重试。

| 组别 | 用例 | 通过 / 总数 | 关键实测指标 |
|---|---|---:|---|
| 野生随机调度（无错，`v9/v9c × full/zero_prev × 2构型`） | `RT01–RT08` | **8 / 8** | 每例 `ok=1754`、`blk=2916–3998`，错读 0，最终四类差均 0 |
| 野生调度中途单比特相位翻位 | `RT09–RT10` | **2 / 2** | 错读 0，目标点下次提交相位即恢复标准码，最终四类差均 0 |
| 野生调度中途单比特 `prev` 翻位 | `RT11–RT12` | **2 / 2** | 错读 0，逻辑与 `prev` 最终差均 0 |
| 野生调度中途单比特 `curr` 翻位配对 | `RT13–RT14` | **2 / 2** | `full` vs `zero_prev` 逐动作 0 差异，`curr` 位/点差全程 `≤ 1` |
| 机制边界独立构造验证 | `RT15–RT18` | **4 / 4** | 详见下表 |
| 高密度随机初态异步等价压测 | `RT19–RT20` | **2 / 2** | `ok=1000`、`blk=1622/1757`，两版 0 差异，与同步对照 0 差异 |

### `RT15–RT18` 机制边界明细
- **`RT15`（`edge_flag`）**：共享标志翻出 `11` 后，两端点反复尝试提交 `0 ok / 20 blocked`（永久阻塞）。
- **`RT16`（`bare_phase`）**：单比特翻位构造三点 `(0,1,2)` 闭环等待，环内 `0 ok / 30 blocked`，远端环外因果锥顺利推进至 `k=3`（`157 ok`）。
- **`RT17`（`phase5_full`）**：2 位翻位构造 `00000→11000`（解作 1）与 `00000→10010`（解作 2），形成三点闭环死锁（`0 ok / 30 blocked`）。
- **`RT18`（`phase5_perm`）**：单比特相位翻位（掩码 `00100`）在野生异步因果锥中连续推进目标点 6 次提交（全锥 `1556 ok / 2816 blocked`），0 错读、逻辑 0 差，且 `raw ^ E(k mod 3)` 掩码全程保持 `00100`。

---

## 4. 交付物与校验状态

- [blind_sim.py](file:///Users/wang/Documents/agy_blind_sandbox/round26/blind_sim.py)
- [blind_frames.sha256](file:///Users/wang/Documents/agy_blind_sandbox/round26/blind_frames.sha256)
- [blind_summary.json](file:///Users/wang/Documents/agy_blind_sandbox/round26/blind_summary.json)
- [redteam_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round26/redteam_results.json)
- [blind_report.md](file:///Users/wang/Documents/agy_blind_sandbox/round26/blind_report.md)
- [blind_SHA256SUMS.txt](file:///Users/wang/Documents/agy_blind_sandbox/round26/blind_SHA256SUMS.txt)
