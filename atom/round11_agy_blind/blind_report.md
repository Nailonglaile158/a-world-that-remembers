# 第十一轮（G2b/G4b/S1a/S1b）独立隔离盲审报告

## 1. 隔离与封存自检
- 第一阶段仅解压并读取 `atom/round11/AGY-blind.zip` 内的四个纯规格文件至 [blind_input/](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round11_agy_blind/blind_input)（`DESIGN.md`、`REVIEW.md`、`cases.csv`、`inputs.json`），未读取 `atom/round11/` 任何其他文件，未参考 round1–round10 任何代码或结果，未执行任何 git 命令。
- 独立实现 [agy_sim.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round11_agy_blind/agy_sim.py)（纯 Python 3 标准库）通过全部内置自检：
  - `S1` 第一阶段全形状 × `(bp, bc)` 穷举 `N`/`K_count` 守恒断言：**0 错误**。
  - `DESIGN.md` 双态单原子手推表（`S1a`/`S1b` 前 5 步）及孤立第二阶段凋亡父位折回断言：**0 错误**。
  - `inputs.json` 中 36 个基础态与 15×8 历史的 `stateful` 初态全 0 及去位一致性校验：**0 失败**。
  - 全程逐步断言 `N >= 1`、`K >= 1`、第二阶段写区互斥、`ΔN` 与 `ΔK` 账本恒等式：**0 失败**。
- 解盲前已写入实现约定说明 [interpretations.md](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round11_agy_blind/interpretations.md) 并锁定 [SHA256SUMS.txt](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round11_agy_blind/SHA256SUMS.txt)。
- `shasum -a 256 -c SHA256SUMS.txt` 退出码 `0`，**10/10 项全量 `OK`**，解盲后未修改任何已封存文件。

---

## 2. 逐项全量比对清单与差异计数（[compare_round11.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round11_agy_blind/compare_round11.py)）

| 比对项目 | 样本规模 | 实质差异数 | 说明 |
| :--- | :--- | :---: | :--- |
| `readings.csv` | 2,280 行 × 12 列（`B=1,440, C=480, D=360`） | **0** | 全部字段逐字精确一致（含前导零与双态 `state` 串） |
| 轨迹核心指标与分类 | 864 条（`A=144, B=480, D=240`）含 576 个 A 截止点见证 | **0** | 终止步、越线、首次重复、`N/K` 极值与终值、分类、跳步见证全部一致 |
| A/B 自然编辑账本 | 624 条 × 6 字段 = 3,744 个整数 | **0** | `expand, absorb, bud/sprout, death/apoptosis, new_parent_K, fold_delta_K/phase1_dK` 精确一致 |
| 全体越线事件 | 149 条（规则/队列/输入/历史/路由/绝对时刻/N/K） | **0** | 精确完全一致 |
| 损伤试验（A + C） | 全部适用 A 基础损伤与 C 伤后损伤 | **0** | 靶点、扣键端点（0-based vs 1-based 归一化后）、`repeat`、`explosion_delta`、`first_equal`、`peak_16`、`spread`、`outside_affected` 与分类全部一致 |
| 多比特身份认回（C 队列） | 60 组 × 4 路（`N, P0, P1, J`） | **0** | `strict_hits`、`shared_hits`、`nearest` 集合全部精确一致 |
| D 消融指标 | 4 候选 × 3 变体 × 3 项 | **0** | 全部计数与差值精确一致 |
| 门禁最终判决 | 4 候选 × 4 关 = 16 项 | **0** | 全部判决精确一致 |

**总实质差异数：0。**

---

## 3. 四候选核心复现结论

| 候选 | 极简 (`seed`) | 长程与止爆 (`stability`) | 伤后真记忆 (`memory`) | 消融 (`ablation`) | A 自然爆 | B 自然爆 | 30 随机未重复 | C 严格认回 (N / J) | D 三项差值 (`C_hit / living_512 / loc_64`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `G2b` | **FAIL** | **PARTIAL** | **PASS** | **PASS** | 0/36 | 5/120 | 3/30 | 75/120 / 82/120 | `-2 / +4 / 0` |
| `G4b` | **FAIL** | **PARTIAL** | **FAIL** | **FAIL** | 0/36 | 1/120 | 0/30 | 47/120 / 52/120 | `-5 / -1 / 0` |
| `S1a` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | 28/36 | 115/120 | 0/30 | 0/120 / 0/120 | `-11 / 0 / 0` |
| `S1b` | **FAIL** | **PARTIAL** | **PARTIAL** | **PASS** | 0/36 | 0/120 | 1/30 | 60/120 / 73/120 | `0 / +11 / +1` |

- `S1a`（方向驱动发芽 `RRL`/`011`）在双态底盘下大量越线（A 自然爆 `28/36`、B 自然爆 `115/120`），四关全 `FAIL`。
- `S1b`（纯态驱动发芽 `(bk, bp, gp.b) == (1, 1, 1)`）实现 **A/B 自然零爆炸（0/36, 0/120）**，1 条随机树到 2048 步未重复，伤后严格认回 `N=60/120, J=73/120`（`memory=PARTIAL`），D 消融增量 `living_512=+11`、`loc_64=+1`（`ablation=PASS`）。
