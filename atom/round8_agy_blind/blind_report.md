# 第八轮（G2b/G2c/G2d/G2e）独立隔离盲审报告

## 1. 隔离与封存核验
- 第一阶段仅解压并读取 `atom/round8/AGY-blind.zip` 内的四个纯规格文件至 [spec/](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round8_agy_blind/spec)，未读取 `atom/round8/` 任何参考文件，未参考第 1–7 轮任何代码或结果。
- 纯 Python 3 标准库从零实现 [blind_sim8.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round8_agy_blind/blind_sim8.py)：
  - `DESIGN.md` 中 5 条手推核验表全部一遍通过（0 错误）。
  - `inputs.json` 中 6 个极简种子、30 个随机树及 15×8 三比特旋转全部验证通过（0 错误）。
- 在解盲前生成并锁定 [SHA256SUMS.txt](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round8_agy_blind/SHA256SUMS.txt)（全部 9 个盲态及规格文件复核 `OK`）：

```text
00049816acca8319028a4d0ef154e513e206510f0f3c953cfc5b21aa22c81250  blind_sim8.py
9e6b033e95545d0d841342237b36e0258428c0caad07052275b6e52db1478ec2  readings.csv
4e348453fabe784897ff65503949ef9e94733f17a1fc28c0e0d088e44831bc8c  blind_summary.json
eb817790dbb4c434b1e0a440c908ec1a24341c2de8cffe6aff106724ab65efca  blind_trajectories.json
2e1128904077cf1f1f6d218701b84400a664d16ca10aa22ace2dd36ca1f311db  blind_diagnostics.json
78483cef4ecf769534c1457a9846b18fd2db608c2c283cdc644d59ba1013f6e3  spec/DESIGN.md
276f3319bb3393df6cda43ce9d6aae0d8d6f97d5a87238caefe3b26ba321839c  spec/REVIEW.md
5a39e66c07ccb704a0121e78c10b65873b05bf3bf3769c457d45e79541e528b7  spec/cases.csv
625017988b0abbc2df737415c4cd782f067b73a9d34deb54fa8cb2a59df98704  spec/inputs.json
```

---

## 2. 解盲逐项对账结果（[compare_round8.py](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round8_agy_blind/compare_round8.py)）

| 比对项目 | 样本规模 | 实质差异数 | 格式/编码差异说明 |
| :--- | :--- | :---: | :--- |
| `readings.csv` | 2,280 行 × 12 列（`B=1,440, C=480, D=360`） | **0** | 无 |
| 越线事件 `events` | 319 条（规则/队列/输入/历史/绝对时刻/N/K） | **0** | 仅 2 条探针路由标签字符串后缀不同：原 `P0@1024`/`P1@1024` vs 盲审 `P0`/`P1`（`G2c/B/r28/main/100` 时刻 1039/1029、N=128、K=6） |
| 轨迹 `trajectories` | 864 条（`A=144, B=480, D=240`）含 576 个 A 截止点与见证 | **0** | 键层级差异：原 `checkpoints[h]['halves'][i]['witness']` vs 盲审 `cutoffs[h]['witness'][i]`，逐一比对 **0 差异** |
| 损伤曲线（A + C） | 全部适用 A 基础损伤与 C 伤后损伤 | **0** | 原 `endpoints` 为 0-based 叶隙号（如 `[13, 14]`），盲审为 1-based（`[14, 15]`），严格差 1；原 `target` 第 4 位附加 `0` 距离占位 |
| 身份认回（C 队列） | 60 组 × 4 路（`N, P0, P1, J`） | **0** | 无（`strict_hits`、`shared_hits`、`nearest` 集合全部精确一致） |
| 冻结判决 | 4 候选 × 4 关 = 16 项 | **0** | 无 |

---

## 3. 16 项冻结判决与关键反例核对

| 候选 | 极简 (`minimal/seed`) | 长程与止爆 (`long_safety/stability`) | 伤后真记忆 (`memory`) | 消融 (`ablation`) | A 自然爆 | B 自然爆 | 30 随机未重复 | C 严格认回 (N / J) | D 三项差值 (`C_hit / living_512 / loc_64`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `G2b` | **FAIL** | **PARTIAL** | **PASS** | **PASS** | 0/36 | 5/120 | 3/30 | 75/120 / 82/120 | `-2 / +4 / 0` |
| `G2c` | **FAIL** | **FAIL** | **PASS** | **PASS** | 1/36 | 2/120 | 2/30 | 76/120 / 80/120 | `0 / +4 / 0` |
| `G2d` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | 33/36 | 120/120 | 0/30 | 0/120 / 0/120 | `-13 / -10 / 0` |
| `G2e` | **FAIL** | **FAIL** | **FAIL** | **FAIL** | 36/36 | 120/120 | 0/30 | 0/120 / 0/120 | `-14 / -15 / 0` |

### 反例呈现核对（[atom/round8/README.md](file:///Users/wang/Documents/ai%E8%AF%AD%E8%A8%80%E6%8E%A8%E8%BF%9B/atom/round8/README.md)）
- 原 `README.md` 已明确包含四个候选的 `FAIL` / `PARTIAL` / `PASS` 状态、`G2b` 在 `r23`/`r24`/`r32` 的 `5/120` 晚爆、`G2d`/`G2e` 的 `120/120` 全爆与 128 触线记录，未见隐藏反例。
- 全部 864 条轨迹、2,280 条读数、319 条越线事件、全部损伤曲线、身份认回及 16 项判决的独立盲审结果与原实验**零实质差异**。
