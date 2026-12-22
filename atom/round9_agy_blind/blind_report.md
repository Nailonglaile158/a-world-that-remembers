# 第九轮（G2b/G3a/G3b/G3c）独立隔离盲审报告

## 1. 隔离与封存核验
- 第一阶段仅解压并读取 `atom/round9/AGY-blind.zip` 内的四个纯规格文件至 [spec/](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round9_agy_blind/spec)，未读取 `atom/round9/` 任何参考文件，未参考第 1–8 轮任何代码或结果。
- 纯 Python 3 标准库从零实现 [blind_sim9.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round9_agy_blind/blind_sim9.py)：
  - `DESIGN.md` 中 `G3a`、`G3b`、`G3c` 从 `K=(..)` 起步的前 5 步手推表（共 15 步，含 `T_mid` 与 `T_next`）一遍全部通过（0 错误）。
  - `inputs.json` 中 6 个极简种子、30 个随机树及 15×8 三比特旋转全部验证通过（0 错误）。
- 解盲前生成并锁定 [SHA256SUMS.txt](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round9_agy_blind/SHA256SUMS.txt)（全部 9 个盲态及规格文件复核 `OK`）：

```text
d9d253b2290388abb67870733791bcd1ed5a81186070c7c92ba8ae229c64f0e7  blind_sim9.py
42291fb2fc1b744c3da750ece2bc320752b857c2d3932d46a215a0ffd1eac87d  readings.csv
3aaad1005172aed657fbd6fdd06317adaf858009dc7799a9a0d9d82f32808139  blind_summary.json
4ee5bbeebefebf05d0f74017f540eb715b6d9c94fe81d2f04931f7453fe7edc9  blind_trajectories.json
da36ac2b12b5db0445c581b16841bb481b369c229a2dea0c85b7cb6360e0a3c4  blind_diagnostics.json
1083e5cfd504021b2230cc32c95969fea297fc3ce4a6fbeb13aa232906c9bd59  spec/DESIGN.md
50fecb051efeb05b1a5ab3b5e2041ee2068bd940b3c5d7f1288fed400eb9cab3  spec/REVIEW.md
9f8357f6d627157228b7aefa334b476bd38890370c0f77e42e9ec1a140203265  spec/cases.csv
625017988b0abbc2df737415c4cd782f067b73a9d34deb54fa8cb2a59df98704  spec/inputs.json
```

---

## 2. 解盲逐项对账结果（[compare_round9.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round9_agy_blind/compare_round9.py)）

| 比对项目 | 样本规模 | 实质差异数 | 格式/编码差异说明 |
| :--- | :--- | :---: | :--- |
| `readings.csv` | 2,280 行 × 12 列（`B=1,440, C=480, D=360`） | **0** | 无 |
| 越线事件 `events` | 273 条（规则/队列/输入/历史/路由/绝对时刻/N/K） | **0** | 无（精确完全一致） |
| 轨迹 `trajectories` | 864 条（`A=144, B=480, D=240`）含 576 个 A 截止点与见证 | **0** | 仅 JSON 键层级不同（`checkpoints[h]['halves'][i]['witness']` vs `cutoffs[h]['witness'][i]`） |
| 损伤曲线（A + C） | 全部适用 A 基础损伤与 C 伤后损伤 | **0** | 仅 `endpoints` 0-based vs 1-based（严格差 1）及 `target` 第 4 位 `0` 占位符 |
| 身份认回（C 队列） | 60 组 × 4 路（`N, P0, P1, J`） | **0** | 无 |
| 冻结判决 | 4 候选 × 4 关 = 16 项 | **0** | 无 |

---

## 3. 16 项冻结判决与反例核对

| 候选 | 极简 (`minimal/seed`) | 长程与止爆 (`long_safety/stability`) | 伤后真记忆 (`memory`) | 消融 (`ablation`) | A 自然爆 | B 自然爆 | 30 随机未重复 | C 严格认回 (N / J) | D 三项差值 (`C_hit / living_512 / loc_64`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `G2b` | **FAIL** | **PARTIAL** | **PASS** | **PASS** | 0/36 | 5/120 | 3/30 | 75/120 / 82/120 | `-2 / +4 / 0` |
| `G3a` | **PARTIAL** | **FAIL** | **FAIL** | **FAIL** | 15/36 | 102/120 | 0/30 | 0/120 / 0/120 | `-13 / -15 / 0` |
| `G3b` | **FAIL** | **PARTIAL** | **FAIL** | **FAIL** | 0/36 | 0/120 | 0/30 | 29/120 / 43/120 | `0 / -3 / 0` |
| `G3c` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | 33/36 | 118/120 | 0/30 | 0/120 / 0/120 | `-13 / -10 / 0` |

### 反例呈现核对（[atom/round9/README.md](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round9/README.md)）
- 原 `README.md` 明确写明“**没有候选四关全通**”，完整列出 `G2b`/`G3a`/`G3b`/`G3c` 全部爆炸、周期、未决、伤后认回率与损伤失败项，未见隐瞒或美化反例。
- 全部 864 条轨迹、2,280 条读数、273 条越线事件、全部损伤曲线、身份认回及 16 项判决与原实验**零实质差异**。
