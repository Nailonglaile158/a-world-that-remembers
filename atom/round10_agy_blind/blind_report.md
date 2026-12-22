# 第十轮（G2b/G4a/G4b/G4c）独立隔离盲审报告

## 1. 隔离与封存核验
- 第一阶段仅解压并读取 `atom/round10/AGY-blind.zip` 内的四个纯规格文件至 [spec/](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round10_agy_blind/spec)，未读取 `atom/round10/` 任何参考文件，未参考第 1–9 轮任何代码或结果。
- 纯 Python 3 标准库从零实现 [blind_sim10.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round10_agy_blind/blind_sim10.py)：
  - `DESIGN.md` 中 `G4a`、`G4b`、`G4c` 从 `K=(..)` 起步的前 5 步手推表（15 步）及孤立 `(D K)` 凋亡测试（3 项）一遍全部通过（0 错误）。
  - 每步断言 `N >= 1`、`K >= 1`、第二阶段写区互斥、`ΔN` 与 `ΔK` 账本恒等式，全程 0 失败。
  - `inputs.json` 中 6 个极简种子、30 个随机树及 15×8 三比特旋转全部验证通过（0 错误）。
- 解盲前生成并锁定 [SHA256SUMS.txt](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round10_agy_blind/SHA256SUMS.txt)（全部 9 个盲态及规格文件复核 `OK`）：

```text
2e01550f9d4a8f90e334d5539ca4614e0cb0d2c9b5aec4d8b192f86037a7c052  blind_sim10.py
18ce91e4817bdd485a15be07665c22a0bf5e8b9862e33c1990c0f4b515c387f0  readings.csv
3437555a863dec111958022fae8c47d93d70de21c0aeb1997c5238156fa16897  blind_summary.json
6d9cd75c8497efa14412b1949eaad2d41495c579c6121440dd478bb44ff3ec2a  blind_trajectories.json
38b00eb66f60a2688b16c1649adf875e9a6868ae0a7e2f57d89b548a159a0bbf  blind_diagnostics.json
a96ee334da05b6b373cbb35a0412f7a2e707dbbcec6c360c7131c493378956b2  spec/DESIGN.md
85f4e02da5939e0e4e3ebf7455c7da7eed9b9891ba5e45856634017fc63fde29  spec/REVIEW.md
44b98150cc72faef4b2e57ab32e19c924ef43318d7dc979caa3358806bbddd53  spec/cases.csv
625017988b0abbc2df737415c4cd782f067b73a9d34deb54fa8cb2a59df98704  spec/inputs.json
```

---

## 2. 解盲逐项对账结果（[compare_round10.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round10_agy_blind/compare_round10.py)）

| 比对项目 | 样本规模 | 实质差异数 | 格式/编码差异说明 |
| :--- | :--- | :---: | :--- |
| `readings.csv` | 2,280 行 × 12 列（`B=1,440, C=480, D=360`） | **0** | 无 |
| 越线事件 `events` | 301 条（规则/队列/输入/历史/路由/绝对时刻/N/K） | **0** | 无（精确完全一致） |
| 生灭动作账本 `edits` | 624 份 × 6 字段 = 3,744 个数值（`expand, absorb, bud/sprout, death/apoptosis, new_parent_K, fold_delta_K/phase1_dK`） | **0** | 仅字段同义命名 |
| 轨迹 `trajectories` | 864 条（`A=144, B=480, D=240`）含 576 个 A 截止点与见证 | **0** | 仅 JSON 键层级不同 |
| 损伤曲线（A + C） | 全部适用 A 基础损伤与 C 伤后损伤 | **0** | 仅 `endpoints` 0-based vs 1-based、`target` 第 4 位 `0` 占位符，以及 3 条受损演化中越线记录的 `status` 标签（原 `'runaway_explosion'` vs 盲审 `'ok'`；`explosion_delta` 与 `target` 完全一致：`G4c/A/r25` `112`、`G4c/C/r25/000` `112`、`G4c/C/r31/010` `109`） |
| 身份认回（C 队列） | 60 组 × 4 路（`N, P0, P1, J`） | **0** | 无 |
| 冻结判决 | 4 候选 × 4 关 = 16 项 | **0** | 无 |

---

## 3. 16 项冻结判决与反例核对

| 候选 | 极简 (`minimal/seed`) | 长程与止爆 (`long_safety/stability`) | 伤后真记忆 (`memory`) | 消融 (`ablation`) | A 自然爆 | B 自然爆 | 30 随机未重复 | C 严格认回 (N / J) | D 三项差值 (`C_hit / living_512 / loc_64`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `G2b` | **FAIL** | **PARTIAL** | **PASS** | **PASS** | 0/36 | 5/120 | 3/30 | 75/120 / 82/120 | `-2 / +4 / 0` |
| `G4a` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | 33/36 | 119/120 | 0/30 | 0/120 / 0/120 | `-13 / -10 / 0` |
| `G4b` | **FAIL** | **PARTIAL** | **FAIL** | **FAIL** | 0/36 | 1/120 | 0/30 | 47/120 / 52/120 | `-5 / -1 / 0` |
| `G4c` | **PARTIAL** | **FAIL** | **FAIL** | **FAIL** | 25/36 | 115/120 | 0/30 | 0/120 / 0/120 | `-14 / -15 / 0` |

### 反例呈现核对（[atom/round10/README.md](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round10/README.md)）
- 原 `README.md` 明确写明“**三套新规则都未通过伤后记忆关或消融关**”，诚实记录了 `G4b` 虽将 B 自然越线从 5 条降至 1 条但全部完成历史均重复、严格认回仅 `47/120`（N）与 `52/120`（J），以及 `G4a`/`G4c` 大量越线失败，未见隐瞒反例。
- 全部 864 条轨迹、624 份生灭动作账本、2,280 条读数、301 条越线事件、全部损伤曲线、身份认回及 16 项判决与原实验**零实质差异**。
