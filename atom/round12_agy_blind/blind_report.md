# 第十二轮（S1b/S1c/S1d/S1e）独立隔离盲审报告

## 1. 隔离与封存自检
- 第一阶段仅解压并读取 `atom/round12/AGY-blind.zip` 内的四个纯规格文件至 [blind_input/](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round12_agy_blind/blind_input)（`DESIGN.md`、`REVIEW.md`、`cases.csv`、`inputs.json`），未读取 `atom/round12/` 任何其他文件，未参考 round1–round11 或 `atom/round13/` 任何文件，未执行任何 git 命令。
- 独立实现 [agy_sim.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round12_agy_blind/agy_sim.py)（纯 Python 3 标准库）通过全部内置自检：
  - `S1` 第一阶段全形状 × `(bp, bc)` 穷举 `N`/`K_count` 守恒断言：**0 错误**。
  - `DESIGN.md` 中 4 套规则 × 9 步共 36 项单原子手推断言及 `S1c` 两条孤立第二阶段断言：**0 错误**。
  - `inputs.json` 中 36 个基础态与 15×8 历史的 `stateful` 初态全 0 及去位一致性校验：**0 失败**。
- 解盲前已写入 [interpretations.md](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round12_agy_blind/interpretations.md) 并锁定 [SHA256SUMS.txt](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round12_agy_blind/SHA256SUMS.txt)。
- `shasum -a 256 -c SHA256SUMS.txt` 退出码 `0`，**10/10 项全量 `OK`**，解盲后未修改任何已封存文件。

---

## 2. 逐项全量比对清单与差异定位（[compare_round12.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round12_agy_blind/compare_round12.py)）

| 比对项目 | 样本规模 | 差异计数 | 精确说明 |
| :--- | :--- | :---: | :--- |
| `readings.csv` 位串列 | 2,280 行（`state, N, P0, P1`） | **0** | 全部位串逐字精确一致 |
| `readings.csv` `status` 列 | 2,280 行 | **2**（口径差异） | `('S1d','D','r30','main','000','512')` 与 `('S1e','D','r32','main','000','512')`：原 `'ok'` vs 盲审 `'exploded_during_read'`。这两例在 `B@512` 中 **`P0`/`P1` 均成功、仅裸读 `N`（`513..544`）越线**；`D` 队列不测 `N`，原代码重设 `status='ok'`，盲审直接沿用了 `B@512` 的 `status`。 |
| 轨迹核心指标与分类 | 864 条（`A=144, B=480, D=240`）含 576 个 A 见证 | **0** | 全部终止步、越线、首次重复、`N/K` 极值与终值、分类、跳步见证精确一致 |
| A/B 自然编辑账本 | 624 条 × 6 字段 = 3,744 个整数 | **0** | `expand, absorb, bud/sprout, death/apoptosis, new_parent_K, fold_delta_K/phase1_dK` 精确一致 |
| 全体越线事件 | 原 286 条 vs 盲审 310 条 | **24**（重复记账口径） | `natural`（215）、`damage`（30）、`P0`（20）、`P1`（14）、`C/natural_read`（7）**全部精确相等（286/286，0 差异）**。多出的 24 条均为盲审在队列 `B` 重演裸读 `N` 时再次记录的已在 `natural` 中登过记的越线（如首个 `('S1c','B','r19','main','001','N',1031,129,19)`）。 |
| 损伤试验（A + C） | 全部适用 A/C 损伤曲线 | **2 字段**（越线当帧边界）+ 30 个 `status` 命名 | 仅 `('S1d','C','r22','101')` 在自然与受损双路恰好于 `Δ=128`（`t=512`）同帧越线时：原保留当帧对比值 `spread_128=0.015625, outside_affected_128=2`，盲审填 `None, None`；两边 `explosion_delta=128` 与 `class_128='chaotic_blender_128'` 完全一致。其余 30 条均为 `runaway_explosion` vs `ok` 的 `status` 命名差异。 |
| 多比特身份认回（C 队列） | 60 组 × 4 路（`N, P0, P1, J`） | **0** | `strict_hits`、`shared_hits`、`nearest` 集合全部精确一致 |
| 门禁判决 | 4 候选 × 4 关 = 16 项 | **0** | 全部判决精确一致 |

**动力学、读串、轨迹、编辑账本、身份认回及 16 项门禁判决的实质分歧数为 `0`。** 仅存在上述 3 处记录/边界口径差异（`D` 复用 `B` 时的 `status`、`B` 裸读 `N` 是否重复入 `events`、以及 `Δ=128` 同帧越线是否保留当帧对比值）。

---

## 3. 四候选核心复现结论

| 候选 | `seed` | `stability` | `memory` | `ablation` | A/B 自然爆 | 30 随机未重复 | 完赛数 / 末 128 帧 K 均值 | 伤后严格认回 (N / J) | D 差值 (`C / liv / loc`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `S1b` | **FAIL** | **PARTIAL** | **PARTIAL** | **PASS** | 0/36, 0/120 | 1/30 | 30 / 2.5539 | 60/120 / 73/120 | `0 / +11 / +1` |
| `S1c` | **FAIL** | **FAIL** | **PARTIAL** | **PASS** | 16/36, 40/120 | 1/30 | 14 / 2.7857 | 69/120 / 83/120 | `0 / +12 / +3` |
| `S1d` | **FAIL** | **FAIL** | **FAIL** | **PASS** | 15/36, 73/120 | 0/30 | 15 / 2.1083 | 10/120 / 15/120 | `-5 / +10 / 0` |
| `S1e` | **FAIL** | **FAIL** | **FAIL** | **PASS** | 14/36, 57/120 | 0/30 | 17 / 2.1075 | 12/120 / 19/120 | `-1 / +10 / 0` |
