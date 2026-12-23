# Round 36 独立黑盒盲审总结报告 (`BLIND_REPORT.md`)

## 1. 输入包与隔离环境

- 唯一输入文件：`/Users/wang/Documents/agy_blind_sandbox/round36/AGY-blind.zip`（全程未修改）
- `AGY-blind.zip` SHA-256：`ba822002cd5637b1b2863feb8b993310ca7bdb8fef669a0d199758f200f4cfbc`
- 包内文件：`BLIND_SPEC.md`（4,239 B）、`index.json`（769,666 B）、`attempts.bin`（500,310 B）、`faults.bin`（621,200 B）
- 运行环境：隔离目录 `/Users/wang/Documents/agy_blind_sandbox/round36/`，纯 Python 3 标准库，未读取任何历史轮次或外部目录，无联网。

## 2. 回放结果与核验说明

- **总用例数**：`198`（`w ∈ {3, 5, 6}`、`wire ∈ {0, 1}`、`L ∈ {10, 12}`，全部完整消费至带尾）
- **总检查点数**：`960`
- **实现策略**：**100% 无近似逐尝试朴素参考实现**（[reproduce_r36.py](file:///Users/wang/Documents/agy_blind_sandbox/round36/reproduce_r36.py)），总耗时 `7.22s`。
- **`blind_frames.sha256` SHA-256**：`72e74a685a70854da175437be779c555c5cf69a6c31837bff1d16adb62a63515`
- **全集操作统计**：
  - `op0_ok = 68,229`, `op0_rej = 28,475`
  - `op1_ok = 27,189`, `op1_rej = 42,877`
  - `zero_fault_records = 108`
- **核验断言**：`wire=1` 内部邻点数 `(34, 34)`、`wire=0` 内部邻点数 `(48, 44)`；全部 198 例 `initial` 快照解析再编码逐字节零差异（RT20）。

## 3. 20 例独立红队压测汇总

详见 [REDTEAM_REPORT.md](file:///Users/wang/Documents/agy_blind_sandbox/round36/REDTEAM_REPORT.md) 与 [redteam_r36_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round36/redteam_r36_results.json)（固定种子 `20261236`）：
- **20 / 20 PASS，0 FAIL，0 反例**。
- 全面覆盖 `w=3/5/6`（`m=2/3/4`）的 `pack`/`S`/`T`/高位零扩展/`3m` 票严格过半门槛（含 `w=6` 实测 `6-6` 平票落零、`w=5` 全 5 位单错纠正）、`wire=0` 在 `δ=1` 非零梯度下“先 A、再 g、后 B”与 `wire=1` 的精确等价性、18 位码 5/6/7 位翻位边界、`op=1` 纯本点规范化、并发故障原子合并异或与零掩码/重复抵消、补丁外零填充及三字节相位无头无补齐小端编码。

## 4. 独立审计结论

1. `BLIND_SPEC.md` 规则完备无歧义；全部 198 条用例、960 个检查点均以 100% 朴素逐尝试参考实现完成并冻结。
2. 红队 20 例压测未发现规范违例、不变量破坏或实现反常。
3. 全部产出与原始盲包哈希已记录在 [SHA256SUMS.txt](file:///Users/wang/Documents/agy_blind_sandbox/round36/SHA256SUMS.txt)。
