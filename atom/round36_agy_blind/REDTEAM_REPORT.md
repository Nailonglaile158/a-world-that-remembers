# Round 36 独立红队压测报告 (`REDTEAM_REPORT.md`)

- 固定随机种子：`20261236`
- 测试脚本：[redteam_r36.py](file:///Users/wang/Documents/agy_blind_sandbox/round36/redteam_r36.py)
- 结构化结果：[redteam_r36_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round36/redteam_r36_results.json)
- 总体结果：**20 / 20 PASS，0 FAIL，0 反例**（无规则歧义、不变量破坏或反常行为）。

## 逐例明细

| ID | 名称 | 状态 | 构造目的 | 关键输入与观测结果 |
| --- | --- | --- | --- | --- |
| RT01 | `pack_word(A, B, w)` exact bit patterns | PASS | 验证 `w=3, 5, 6` 低至高 `pack` 位型 | `p3=[0,6,5,3]`, `p5=[0,22,13,27]`, `p6=[0,54,45,27]`。 |
| RT02 | `extract_ST` clean-pack constancy | PASS | 验证干净打包字在三种位宽下均还原为 `(A^m, B^m)` | `all_clean_constant=True`。 |
| RT03 | `extract_ST` zero-extension of high bits | PASS | 验证未安装高位（`w=3` 的 `d,e,f`、`w=5` 的 `f`）视作零 | `S5,T5=[(1,0,1),(1,0,1)]`, `S3,T3=[(1,0),(1,0)]`。 |
| RT04 | `3m`-vote strict majority threshold | PASS | 验证偶票平票落零（`3/6->0, 6/12->0`）与奇票对称（`4/9->0, 5/9->1`） | 全部门槛判定通过。 |
| RT05 | `w=6` operational 6-6 tie witness | PASS | 构造实测 6/12 票数确认严格落零 | `A_i_out=0`, `prev_ci=0b0`。 |
| RT06 | `w=5` single-bit error correction | PASS | 逐位翻转 `w=5` 全 5 位验证均恢复 `A_i=1, B_i=0` | `all_5_bits_corrected=True`。 |
| RT07 | `wire=0` `δ=1` vs `wire=1` (`w=6`) | PASS | 非零梯度下验证“先算 A、再算 g、最后算 B”的因果闭合 | `curr_full=45`, `curr_zero=45`。 |
| RT08 | `wire=0` `δ=1` vs `wire=1` (`w=3, 5`) | PASS | 验证其余位宽下领先邻点梯度重建与 `prev` 槽完全一致 | `exact_match_w3_w5=True`。 |
| RT09 | 18-bit codebook 5/6/7-bit boundary | PASS | 攻击两两码距 12 的 5/6/7 位翻转临界区 | `pairwise_d=[12,12,12]`, `dec_w5_w6_w7=[0, -1, 1]`。 |
| RT10 | `op=1` ignores invalid neighbor | PASS | 验证 `op=1` 不查邻居、不改数据、不改 `k` | `repaired=True`, `k=0`, `curr=5`, `prev=3`。 |
| RT11 | `op=1` leaves `⊥` untouched | PASS | 验证非法相位字在 `op=1` 下无写入 | `repaired=False`, `phase_after=0x8f8`。 |
| RT12 | Invalid 18-bit phase stalls self & `N(i)` | PASS | 验证局部阻塞隔离而不冻结远端 | `self_ok=False`, `nb_ok=False`, `far_ok=True`。 |
| RT13 | `Γ+ \ Γ` neighbor blocks `wire=0` only | PASS | 验证 `wire=0 (48)` 与 `wire=1 (34)` 握手邻域分离 | `wire1_ok=True`, `wire0_ok=False`。 |
| RT14 | Fault mask bit-field alignment | PASS | 检验 `w=3,5,6` × `wire=0,1` 的低端对齐 | `all_widths_ok=True`。 |
| RT15 | Atomic XOR merge & zero mask | PASS | 检验 `<IHI` 同 `j` 重复翻位抵消与零掩码消费 | `merged={3:{2:10}}`, `zero_count=2`。 |
| RT16 | Out-of-patch zero-fill equivalence | PASS | 角点 `(0,0,h)` 验证补丁外按零且不领先 | `curr_full=0`, `curr_zero=0`。 |
| RT17 | 3-byte LE phase snapshot byte layout | PASS | 逐字节核查无头无补齐小端 `8B`/`9B` 格式 | `full=f8f803040302012d15`, `zero=f8f803040302012d`。 |
| RT18 | Random async skew bound (`w=3,5,6`) | PASS | 三种位宽下 1000 步随机 `op=0` 检验 `|k[u]-k[v]|<=1` | `max_skews={'3':1,'5':1,'6':1}`。 |
| RT19 | Clean async `pack` invariant (`w=3,5,6`) | PASS | 500 步干净乱序 `op=0` 检查 `curr/prev` 均在合法码字内 | `bad_sites=0`。 |
| RT20 | Blind-case initial snapshot roundtrip | PASS | 全部 198 例盲包初态解析再编码逐字节比对 | `cases_checked=198`, `mismatches=0`。 |
