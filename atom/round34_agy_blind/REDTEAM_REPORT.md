# Round 34 独立红队压测报告 (`REDTEAM_REPORT.md`)

- 固定随机种子：`20261234`
- 测试脚本：[redteam_r34.py](file:///Users/wang/Documents/agy_blind_sandbox/round34/redteam_r34.py)
- 结构化结果：[redteam_r34_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round34/redteam_r34_results.json)
- 总体结果：**20 / 20 PASS，0 FAIL，0 反例**（未发现规则歧义、不变量破坏或反常行为）。

## 逐例明细

| ID | 名称 | 状态 | 构造目的 | 关键输入与观测结果 |
| --- | --- | --- | --- | --- |
| RT01 | Interior `Γ`/`Γ+` degrees & boundary truncation | PASS | 验证无限格内部度数与有限补丁截断 | 内部 `wire=1`: `[34,34]`、`wire=0`: `[48,44]`；角点截断为 `[12,16]`。 |
| RT02 | 8-bit phase decode sphere (`u=0,1`, r=2) | PASS | 穷举核对 256 个 8 位字解码球 | `{-1:145, 0:37, 1:37, 2:37}`。 |
| RT03 | 18-bit codebook distances & radius-5 boundary | PASS | 攻击 `u=2` 码距 12 处的 5/6/7 位翻位边界 | 两两码距 `[12,12,12]`；权重 5/6/7 分别解码为 `[0, -1, 1]`（7 位静默误解码）。 |
| RT04 | `u=0` `op=1` strict no-op | PASS | 验证 `u=0` 下 `op=1` 对可解噪字也不写 | `changed=False`, `phase_after=1`, `k_after=0`。 |
| RT05 | `u=2` `op=1` canonicalization | PASS | 验证 `u=2` `op=1` 归一化距 5 字、跳过非法字、不推进 `k` | `repaired_ok=True`, `center_match=True`, `invalid_skipped=True`。 |
| RT06 | `u=1` `op=1` positive witness | PASS | 构造 2 条顶点不交有向路径且无三色三角形的正例 | `tri_at_center=False`, `repaired=True`, `new_phase=248`, `k=0`。 |
| RT07 | `u=1` `op=1` rejects standard codeword | PASS | 本点为标准字 `0`（虽不同于 `s=1`）仍须拒绝 | `repaired=False`。 |
| RT08 | `u=1` `op=1` rejects noisy word decoding to `s` | PASS | 本点非标准但解码值等于 `s=1` 仍须拒绝 | `repaired=False`。 |
| RT09 | `u=1` `op=1` rejects undecodable neighbor | PASS | `N(i)` 含任一非法点时须拒绝 | `repaired=False`。 |
| RT10 | `u=1` `op=1` 3-color triangle guard | PASS | 试填 `s=1` 与邻点 `(0,2)` 形成三色三角形时须拒绝 | `guard_pair=[128,130]`, `repaired=False`。 |
| RT11 | `u=1` `op=0` closed-neighborhood triangle block | PASS | 闭邻域某点连向域外两点形成三色三角形时，仅 `u=1` 阻塞 | `external_tri=[107,78,79]`, `u1_committed=False`, `u0_committed=True`。 |
| RT12 | Fault mask bit-field alignment | PASS | 核查 `curr`、`prev` 与 18 位 `phase` 的低端对齐 | `wire=1`: `[5, 3, 0x3f8f8]`；`wire=0`: `[5, 0x3c7c7]`。 |
| RT13 | Fault atomic XOR merge & zero mask | PASS | 检验 `<IHI` 同 `j` 重复抵消与零掩码忽略 | `merged={2:{3:5}}`, `zero_count=2`。 |
| RT14 | Fault timing `j=0` vs `j=1` | PASS | 验证 `j=0` 在首试前、`j=1` 在首试后 | `j0_ok=False (k=0)`, `j1_ok=True (k=1)`。 |
| RT15 | Snapshot binary encoding (1B/3B phase) | PASS | 逐字节验证无头无补齐小端编码 | 四种 `(u, wire)` 字节长 `[14, 12, 18, 16]` 精确匹配。 |
| RT16 | Out-of-patch zero-fill equivalence | PASS | 验证角点补丁外数据按零且不领先处理 | `curr_full=0`, `curr_zero=0`。 |
| RT17 | `Γ+ \ Γ` neighbor blocks `wire=0` only | PASS | 检验 `wire=0` 与 `wire=1` 握手邻域分离 | `wire1_ok=True`, `wire0_ok=False`。 |
| RT18 | Random async `u=2` bounded neighbor skew | PASS | 1500 步随机乱序 `op=0` 检查 `|k[u]-k[v]|<=1` | `max_skew_full=1`, `max_skew_zero=1`, `max_k=4`。 |
| RT19 | `op=0` `pack` parity invariant | PASS | 400 步干净乱序 `op=0` 检查 `a^b^c==0` | `bad_sites=0`。 |
| RT20 | Blind-case initial snapshot roundtrip | PASS | 对全部 104 例盲包初态解析再编码逐字节比对 | `cases_checked=104`, `mismatches=0`。 |
