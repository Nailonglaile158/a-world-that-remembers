# Round 31 独立黑盒盲审总结报告 (`BLIND_REPORT.md`)

## 1. 输入包与环境

- 唯一输入文件：`/Users/wang/Documents/agy_blind_sandbox/round31/AGY-blind.zip`（全程未修改）
- `AGY-blind.zip` SHA-256：`8ffcc79e4fc0667d3a353ca0d122fa7ba81d577703bd8d6da65f17585fefa70c`
- 包内文件：`BLIND_SPEC.md`（4,216 B）、`index.json`（1,014,212 B）、`attempts.bin`（4,403,968 B）、`faults.bin`（13,162,432 B）
- 运行环境：隔离目录 `/Users/wang/Documents/agy_blind_sandbox/round31/`，纯 Python 3 标准库，无第三方包，无联网。

## 2. 回放规模与结果

- **总用例数**：`5,692`（10 条磁带 `T00`–`T09`，全部完整执行至带尾）
  - 非 `T05`（`T00`–`T04`、`T06`–`T09`）：`2,492` 例（[reproduce_r31.py](file:///Users/wang/Documents/agy_blind_sandbox/round31/reproduce_r31.py)，共享前缀缓存，耗时 `325.21s`）
  - `T05`：`3,200` 例，每例 `35,729,130` 次尝试 / `826,350` 点（[reproduce_t05.py](file:///Users/wang/Documents/agy_blind_sandbox/round31/reproduce_t05.py)，精确 `dirty` + `active` 边界 + 惰性环计数，耗时 `688.06s`，`max_dirty = 175,188`）
- **总检查点数**：`22,792`
- **`blind_frames.sha256` SHA-256**：`f6fb8dd5c1045c0a94864f778a2a0a4e8f0e7f8dfae3b51ff39ddebfc4fed3eb`

## 3. 加速实现与逐尝试朴素参考交叉比对

- 局部接线断言通过：`full` 的 `Γ` 为 `(34, 34)`、`zero` 的 `Γ+` 为 `(48, 44)`，全部 `q` 投票依赖边均位于对应 `Data`/`Data+` 内。
- **非 `T05` 抽样核对**：覆盖 `T01, T02, T03, T06, T07, T08, T04, T09` 共 **8 条磁带、68 个检查点**，与严格逐尝试朴素回放 `replay_case_naive` 交叉比对：**0 不一致**。
- **`T05` 抽样核对**：
  - `Z00001, Z00004, Z00007, Z00013, Z00014` 的 `j=0` 快照与 `replay_case_naive`：**5 / 5 一致**；
  - `Z00001` 第 0 轮（`813,802` 次尝试）朴素回放摘要 `8b4fbfc649946f44` 与惰性环模板摘要：**精确一致**；
  - `Z00001, Z00004, Z00007, Z00013, Z00014` 的 `active_frontier` 版本与无跳过 `dirty_all` 版本终态摘要：**5 / 5 一致**（修正了首版中将已眠邻点唤醒延迟至下一轮的缺陷）。

## 4. 20 例独立红队压测汇总

详见 [REDTEAM_REPORT.md](file:///Users/wang/Documents/agy_blind_sandbox/round31/REDTEAM_REPORT.md) 与 [redteam_r31_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round31/redteam_r31_results.json)（固定种子 `20261223`）：
- **20 / 20 PASS，0 FAIL，0 反例**。
- 完整覆盖：`full`/`zero` 握手半径差异（`Γ+ \ Γ` 14 点）、`bpc=5/8` 汉明球与 2/3 位误解码临界区、静默 `0-1-2` 死锁环、`bpc=8` 非法字局部停等、并发故障原子合并异或与零掩码/重复抵消、`j=0` vs `j=1` 故障时序、`mode=0` 旁路 vs `mode=1` 投票重打包、`w=3` `pack` 不变量、`Γ+` 邻对进度偏斜 `<= 1`、`<BIB>`/`<BIBB>` 二进制快照字节级校验以及与朴素回放的交叉核对。

## 5. 独立审计结论

1. `BLIND_SPEC.md` 规则完备无歧义，所有 5,692 条用例、22,792 个检查点均已按原始寄存器语义完整回放并冻结。
2. 独立红队压测与加速/朴素交叉校验均未发现规范违例、实现偏差或未解释的不变量破坏。
3. 交付清单与哈希已全部冻结在 [SHA256SUMS.txt](file:///Users/wang/Documents/agy_blind_sandbox/round31/SHA256SUMS.txt)。
