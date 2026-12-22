# Round 13 独立盲审报告（S1b / S1f / S1h / S1g）

## 1. 隔离与封存校验

- 盲审工作目录：`/Users/wang/Documents/ai语言推进/atom/round13_agy_blind/`（未修改任何外部目录，未执行任何 `git` 命令，未读取或触碰 `atom/round13_analysis/`）。
- 第一阶段唯一输入：`/Users/wang/Documents/ai语言推进/atom/round13/AGY-blind.zip` 解压出的 4 个规格文件（`DESIGN.md`、`REVIEW.md`、`cases.csv`、`inputs.json`）。
- 前置自检（`agy_sim.py`）：S1 第一阶段全形状×比特 N/K 守恒穷举断言、4 规则×5 步单原子手推表（20 步）、2 种 X 形态 × 4 规则 × 4 `(bk,bp)` 的 32 个孤立第二阶段断言、36 个 `stateful` 初态全零与去位拓扑一致性校验全部通过（0 错误）。
- 解盲前封存校验：`SHA256SUMS.txt` 共 **10 项文件，执行 `shasum -a 256 -c SHA256SUMS.txt` 全部 10/10 `OK`**。封存后未再修改任何已封存文件。

### 已封存文件 SHA-256

| 文件 | SHA-256 |
| --- | --- |
| `agy_sim.py` | `2155742d4dc40dfb712806a266d1e3feee976914dfe78912b2a0dac361859721` |
| `interpretations.md` | `75e99d7af156275bf9267a9b163cb780e6b865c7a92b1f7ebdb6047faf38e9cf` |
| `readings.csv` | `669d882797835255eca6d29e9ab2a4d9ab465cd10173d1e422bd0c5822d8a2ac` |
| `summary.json` | `aef038e079d171b27cc9cb74d39955ae25653da60af3960205fc75d9375aa84d` |
| `trajectories_summary.json` | `c40067be2691514604ea6698b4ac42c439e3bddad7701390e602ec90e4560b00` |
| `diagnostics.json` | `4c83cbbb8792b3cc6b94fe205c4d7e8f7c8db2e09f4251d0079b1cabb7fd6007` |
| `blind_input/DESIGN.md` | `164635faff5d4bb774ec456effb07a93e8a1eabf3a780c1337af81abb6910cd3` |
| `blind_input/REVIEW.md` | `6340d99a8a862388da9337ba9db1e3098426efc52ee7e67036f61a58deaf575b` |
| `blind_input/cases.csv` | `8cb85b29918e459bb4f033dbe0cede514f5a5f6e9b13201abb4904245faa3e54` |
| `blind_input/inputs.json` | `8ed275d2b5b979b04b18dfd00945604a94d861c3a566f41af09fc4087c811abd` |

## 2. 第二阶段逐项比对结果

对照参考目录：`/Users/wang/Documents/ai语言推进/atom/round13/`（`readings.csv`、`summary.json`、`trajectories_summary.json`、`diagnostics.json`、`verification.json`）。比对脚本：`compare_round13.py`。

| 比对项 | 规模 | 实质差异 | 格式/命名差异说明 |
| --- | --- | ---: | --- |
| `readings.csv` | 2,280 行 × 12 列 | **0** | 表头与全部字段逐字一致 |
| 轨迹核心指标（A/B/D） | 864 条轨迹 | **0** | `stop/exploded/repeat/N/K` 极值与末值完全一致 |
| A 队列截止点分类与跳步见证 | 576 项（36×4×4） | **0** | 全部一致 |
| A/B 自然编辑账本 | 624 条（3,744 个整数） | **0** | 6 项字段（`expand/absorb/bud/death/new_parent_K/fold_delta_K`）全同 |
| 凋亡机会 / 实际凋亡 / 免死账本 | 624 条 + 4×2 汇总率 | **0** | 逐条及分规则汇总率完全一致 |
| 随机完赛者末 128 帧 `K` 均值 | 4 规则（`tail_K`） | **0** | `count` 与 `mean` 完全一致 |
| 越线事件 | 126 条 | **0** | 24 条探针越线事件仅路由标签写法不同（盲态 `P0`/`P1` vs 参考 `P0@1024`/`P1@1024`），其余字段全同 |
| A/C 远端损伤逐帧曲线 | 540 试验 / 75,280 帧 | **0** | 逐帧 `[diff, denom, outside, sig_dev]` 零差异；叠加 D 队列盲态 7,800 帧总计 **83,080 帧**，与 `verification.json` 完全一致 |
| A/C 损伤标量与分类 | 540 试验 | **0** | 20 项为 `r23` 无靶点占位符命名差异（盲态 `'no_target'` vs 参考 `None`，覆盖 4 规则 × `(A@64/128/256, C:000@128, C:010@128)`）；`target`/`endpoints`（1-based vs 0-based 归一化后）、`repeat`、`first_equal`、`peak_16`、`spread`、`outside`、`class` 全同 |
| D 队列 `D_pairs` 与消融差值 | 180 条 + 4 规则 | **0** | `damage_class`、`spread_64` 与三项 margin 差值全同 |
| 多比特伤后身份认回（60 组） | 60 组 × 4 通道（`N/P0/P1/J`） | **0** | 严格命中、分摊命中及规则级 `N`/`J` 汇总全同 |
| 门禁判决 | 4 规则 × 4 关 = 16 项 | **0** | 仅枚举别名：`minimal`=`seed`、`long_safety`=`stability` |

**总实质差异数：0**（无任何分歧候选、输入、队列、历史、时刻、帧或比特位）。

## 3. 四候选核心复现结论

| 规则 | 种子 (`minimal`/`seed`) | 长程 (`long_safety`/`stability`) | 记忆 (`memory`) | 消融 (`ablation`) | A 越线 | B 越线 | 未重复(30/12) | 凋亡率 A | 凋亡率 B | 伤后认回 `N` (strict/shared) | 伤后认回 `J` (strict/shared) | 消融差 `(C_hit, living, loc_64)` |
| --- | --- | --- | --- | --- | ---: | ---: | --- | --- | --- | --- | --- | --- |
| `S1b` | FAIL | PARTIAL | PARTIAL | PASS | 0 | 0 | 1 / 1 | 1980/1980 (100.00%) | 5521/5521 (100.00%) | 60 / 79.0 | 73 / 91.0 | (0, 11, 1) |
| `S1f` | FAIL | PARTIAL | PARTIAL | PASS | 0 | 0 | 1 / 1 | 1980/1980 (100.00%) | 5518/5522 (99.93%) | 60 / 79.0 | 73 / 91.0 | (0, 11, 1) |
| `S1h` | FAIL | FAIL | PARTIAL | PASS | 16 | 35 | 1 / 1 | 1537/1808 (85.01%) | 6317/7179 (87.99%) | 69 / 83.0 | 69 / 83.0 | (0, 12, 3) |
| `S1g` | FAIL | FAIL | PARTIAL | PASS | 16 | 35 | 1 / 1 | 1370/1644 (83.33%) | 6309/7137 (88.40%) | 69 / 84.0 | 69 / 84.0 | (0, 12, 3) |
