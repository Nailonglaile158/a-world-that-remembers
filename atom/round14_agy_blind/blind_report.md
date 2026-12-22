# Round 14 独立盲审报告（S1b / P-M2 / P-M3 / B-2B）

## 1. 隔离与封存校验

- 盲审工作目录：`/Users/wang/Documents/ai语言推进/atom/round14_agy_blind/`（未修改任何外部目录，未执行任何 `git` 命令）。
- 第一阶段唯一输入：`/Users/wang/Documents/ai语言推进/atom/round14/AGY-blind.zip` 解压出的 4 个规格文件（`DESIGN.md`、`REVIEW.md`、`cases.csv`、`inputs.json`）。
- 前置自检（`agy_sim.py`）：`O`/`M2`/`M3` 各 216 种局部枢轴 N/K 守恒穷举断言（共 648 次）、4 规则×6 步单原子手推表断言（24 步）、24 项 `B-2B` 孤立第二阶段边界断言（`ggp.b=0/1`、`main/freeze_inner/skip/no_growth`、并行右 K 凋亡与写区互斥）、36 项 `stateful` 初态全零与去位拓扑校验全部通过（0 错误）。
  - **额外发现 `DESIGN.md` 两处手推表排版笔误**（已于封存前记入 `interpretations.md`）：第 72 行 `P-M2` 第 2 步 `T_next` 印作 `(0(0.(0..)).)`（按展开规则及第 3 步输入应为 `(0(0.(1..)).)`）；第 80 行 `P-M3` 第 4 步 `T_next` 印作 `(0(1.(0..)).)`（按吸收规则及第 5 步输入应为 `(0(1.(1..)).)`）。
- 解盲前封存校验：`SHA256SUMS.txt` 共 **10 项文件，执行 `shasum -a 256 -c SHA256SUMS.txt` 全部 10/10 `OK`**。封存后未再修改任何已封存文件。

### 已封存文件 SHA-256

| 文件 | SHA-256 |
| --- | --- |
| `agy_sim.py` | `9e9e2fce541bf409e1bda8da27706fb00acc615faa57a2134aa31f75a380107b` |
| `interpretations.md` | `587f042b2de40bdf8e2e5c1189ec8256e4e87f8c0803cd1ac42bedc1aff5c8ff` |
| `readings.csv` | `663b0249d1bbcf2b530aa6f1f331f03ec10510240d6bde3a758d6833e6d69db7` |
| `summary.json` | `4de9a4e7bb2bb5af4a9c6b35895863039c49f1638f020a1d4d3c0ffaefedce05` |
| `trajectories_summary.json` | `e4ab75855073e6fb996753dd861954ebd4f8b25c95de7132d3ec3eac9f8a5e83` |
| `diagnostics.json` | `d858b80e5bc5f4d8b56aad1652f4c072aa37e884b0e002746b6680c6a6c90647` |
| `blind_input/DESIGN.md` | `1aa1eb0804fb8af81bd7f23d35a3dc20f899c141719fd56fa40776ab627fa81e` |
| `blind_input/REVIEW.md` | `3684cc1d5f06220c720b86553c690f128dbaf1dcc9a8477e6bf0723549bdedc5` |
| `blind_input/cases.csv` | `f22c2709151844850913910f4ba68502d1bc44c44cc827f6208ad450026c7ac4` |
| `blind_input/inputs.json` | `8ed275d2b5b979b04b18dfd00945604a94d861c3a566f41af09fc4087c811abd` |

## 2. 第二阶段逐项比对结果

对照参考目录：`/Users/wang/Documents/ai语言推进/atom/round14/`（`readings.csv`、`summary.json`、`trajectories_summary.json`、`diagnostics.json`、`verification.json`）。比对脚本：`compare_round14.py`。

| 比对项 | 规模 | 实质差异 | 纯序列化/命名差异说明 |
| --- | --- | ---: | --- |
| `readings.csv` | 2,280 行 × 12 列 | **0** | `state/N/P0/P1` 全部 2,280 行零差异；293 项仅 `status` 字符串粒度不同（盲态 `runaway_explosion`/`exploded_before_damage` vs 参考 `exploded_before_delay`/`exploded_during_read`：233 + 53 + 7） |
| 轨迹核心指标（A/B/D） | 744 条（A=144, B=480, D:000=120） | **0** | `stop/repeat/N/K` 极值与末值、`K_threshold`、`prefix_sha256` 全同；`exploded` 仅 `None` vs `False` 类型差异，`N_series`/`K_series` 参考为 RLE 压缩存储 |
| A 队列截止点分类与见证 | 576 项（36×4×4） | **0** | 分类与半段见证全部一致 |
| A/B 自然编辑账本 | 624 条（3,744 个整数） | **0** | 6 项字段全同（逐步账本恒等式全通过） |
| 越线事件 | 146 条 | **0** | 仅 3 条 C 读出越线路由标签写法不同（盲态 `N@512` vs 参考 `natural_read`），其余全部字段全同 |
| A/C 远端损伤逐帧曲线 | 540 试验 / 64,660 帧 | **0** | 逐帧 `[diff, denom, outside, sig_dev]` 零差异；叠加 D 队列 7,800 帧总计 **72,460 帧**，与 `verification.json` 完全一致 |
| A/C 损伤标量与状态 | 540 试验 | **0** | 17 项 `status` 标签差异（`ok` vs `runaway_explosion`），`A_damage` 参考 `target` 多 1 个占位元素 `0`，`r23` 无靶点 `collapse`/`surface_steps` 为 `False/0` vs `None/None` |
| 多比特伤后身份认回 | 60 组 × 4 通道 | **0** | `strict` 与 `fractional` 全部 240 通道零差异；不完整参考组中盲态 `same=0`，参考仍计入存活者自匹配 `same` |
| 2048 活折叠不同环数 | 4 规则 | **0** | 环数、周期、成员、`open`（未重复活树）集合全同；`sha256` 差异仅源自末尾换行符（盲态 `"\n".join(rot)` vs 参考 `"\n".join(rot)+"\n"`） |
| B@512 合流 vs 观察碰撞 | 4 规则 × `(N, J)` | **0** | `missing_state`、`missing_read`、`merged`、`collision`、`unique` 五项计数全同 |
| D 消融差值 | 4 规则 × 3 指标 | **0** | 三项 `counts` 与 `margin` 全同 |
| 门禁判决 | 4 规则 × 4 关 = 16 项 | **0** | 全部一致 |

**总实质差异数：0**（无任何分歧候选、输入、队列、历史、时刻、帧或比特位）。

## 3. 四候选核心复现结论

| 规则 | 判决 (`seed/stability/memory/ablation`) | A/B 越线 | 未重复(30/12) | 伤后认回 `N` (strict/shared) | 伤后认回 `J` (strict/shared) | 2048 环数/活数 (`open`) | B@512 `N` `(uniq/coll/merg/m_st/m_rd)` | B@512 `J` `(uniq/coll/merg/m_st/m_rd)` | D 差值 `(C_hit, living, loc_64)` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `S1b` | FAIL / PARTIAL / PARTIAL / PASS | 0 / 0 | 1 / 1 | 60 / 79.0 | 73 / 91.0 | 2 / 14 (`r27`) | 66 / 22 / 32 / 0 / 0 | 78 / 10 / 32 / 0 / 0 | (0, 11, 1) |
| `P-M2` | FAIL / FAIL / FAIL / FAIL | 13 / 66 | 0 / 0 | 0 / 2.0 | 2 / 5.0 | 1 / 1 (`[]`) | 12 / 25 / 25 / 58 / 0 | 22 / 15 / 25 / 58 / 0 | (-14, -12, 0) |
| `P-M3` | FAIL / FAIL / FAIL / FAIL | 5 / 32 | 2 / 2 | 26 / 43.0 | 34 / 49.0 | 1 / 14 (`r28, r31`) | 50 / 34 / 26 / 8 / 2 | 67 / 16 / 26 / 8 / 3 | (-2, -4, 0) |
| `B-2B` | FAIL / PARTIAL / FAIL / PARTIAL | 0 / 3 | 0 / 0 | 36 / 57.3 | 66 / 80.0 | 0 / 0 (`[]`) | 45 / 52 / 22 / 1 / 0 | 82 / 15 / 22 / 1 / 0 | (0, 1, 0) |

### 原 S1b `N` 碰撞集合（22 条）与固定 24 条子集去向（盲态统计）

- `S1b`：原 22 条全部 `collision: 22`；固定 24 条为 `collision: 22, merged: 2`。
- `P-M2`：原 22 条为 `collision: 19, merged: 2, missing_state: 1`；固定 24 条为 `collision: 19, merged: 4, missing_state: 1`。
- `P-M3`：原 22 条全部 `collision: 22`；固定 24 条全部 `collision: 24`。
- `B-2B`：原 22 条全部 `collision: 22`；固定 24 条全部 `collision: 24`。
