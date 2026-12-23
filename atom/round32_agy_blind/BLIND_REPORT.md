# Round 32 独立黑盒盲审总结报告 (`BLIND_REPORT.md`)

## 1. 输入包与隔离环境

- 唯一输入文件：`/Users/wang/Documents/agy_blind_sandbox/round32/AGY-blind.zip`（全程未修改）
- `AGY-blind.zip` SHA-256：`7d618fc9413aa2eea4c24398c4667b139041c00515204dd8e0124cf9729f7a81`
- 包内文件：`BLIND_SPEC.md`（4,216 B）、`index.json`（35,942 B）、`attempts.bin`（699,664 B）、`faults.bin`（106,176 B）
- 运行环境：隔离目录 `/Users/wang/Documents/agy_blind_sandbox/round32/`，纯 Python 3 标准库，未读取任何历史轮次或外部目录，无联网。

## 2. 回放结果与统计

- **总用例数**：`184`（35 条磁带 `T000`–`T034`，全部完整执行至带尾）
- **总检查点数**：`864`
- **实现策略**：**100% 严格逐尝试朴素回放（零近似、零跳步、零剪枝）**，8 进程并行总耗时 `7.37s`（[reproduce_r32.py](file:///Users/wang/Documents/agy_blind_sandbox/round32/reproduce_r32.py)）。
- **`blind_frames.sha256` SHA-256**：`5f69d0fe00a1551fcbff137c30b1b7105332289b5e674c0fdaf315a4b2cb462d`
- **全集运行统计**：
  - `blocks_invalid_self = 166`
  - `blocks_invalid_nbr = 2,130`
  - `blocks_delta2 = 20,526`
  - `zero_fault_records = 4,341`

## 3. 加速一致性说明

由于本轮规模紧凑，主回放直接采用 100% 逐尝试朴素实现 `replay_naive`，不存在任何稀疏/前缀近似误差；所有全矩形原始寄存器快照（含未尝试点与全零点）均直接按 `<BIB>`/`<BIBB>` 规则逐字节编码并取 SHA-256。局部接线启动断言验证：`full` 为 `(34, 34)`、`zero` 为 `(48, 44)`，全部 `q` 投票依赖边均位于对应 `Data`/`Data+` 内。

## 4. 20 例独立红队压测汇总

详见 [REDTEAM_REPORT.md](file:///Users/wang/Documents/agy_blind_sandbox/round32/REDTEAM_REPORT.md) 与 [redteam_r32_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round32/redteam_r32_results.json)（固定种子 `20261232`）：
- **20 / 20 PASS，0 FAIL，0 反例**。
- 覆盖正向/反向/洗牌拓扑顺序不变性、多边故障顺序敏感探测与 2 轮空间扩散、`mode=0` vs `mode=1` 残伤奇偶差异、`bpc=5/8` 汉明解码球与 2/3 位误解码临界区、静默 `0-1-2` 死锁环、`Γ+ \ Γ` 握手边界分离、并发故障合并异或与零掩码/重复抵消、`<BIB>`/`<BIBB>` 字节对齐以及全零稳定性。

## 5. 独立审计结论

1. `BLIND_SPEC.md` 规则清晰无歧义；全部 184 条用例、864 个检查点均以 100% 朴素逐尝试回放完成并冻结。
2. 红队 20 例测试未发现规范违例、不变量破坏或实现反常。
3. 所有交付文件与原始盲包哈希已记录在 [SHA256SUMS.txt](file:///Users/wang/Documents/agy_blind_sandbox/round32/SHA256SUMS.txt)。
