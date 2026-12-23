# Round 32 独立红队压测报告 (`REDTEAM_REPORT.md`)

- 固定随机种子：`20261232`
- 测试脚本：[redteam_r32.py](file:///Users/wang/Documents/agy_blind_sandbox/round32/redteam_r32.py)
- 结构化结果：[redteam_r32_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round32/redteam_r32_results.json)
- 总体结果：**20 / 20 PASS，0 FAIL，0 反例**（无规则歧义、不变量破坏或反常行为）。

## 逐例明细

| ID | 名称 | 状态 | 构造目的 | 关键输入与观测结果 |
| --- | --- | --- | --- | --- |
| RT01 | Topological order invariance (`full, w=3, mode=1`) | PASS | 比较正向、反向、随机洗牌三种提交顺序下的单轮一致性 | `pool_size=242`，三种顺序终态 `curr`/`k` 完全一致。 |
| RT02 | Topological order invariance (`zero, w=3, mode=1`) | PASS | 检验 `zero` 接线 `δ=1` 下 `g_j` 重建的顺序无关性 | `pool_size=242`，三种顺序终态完全一致。 |
| RT03 | Order sensitivity probe under 2-edge fault (`zero, mode=1`) | PASS | 探测双边同时受扰下提交顺序是否导致分叉 | `order_a_eq_b=True`，`curr=[6, 3]`。 |
| RT04 | Random async skew bound (`full`, 4000 attempts) | PASS | 验证 `full` 握手在随机乱序下限制相邻进度差 | `max_skew=1`，`rc=[210, 0, 0, 3790]`。 |
| RT05 | Random async skew bound (`zero`, 4000 attempts) | PASS | 验证 `zero` 握手在随机乱序下限制相邻进度差 | `max_skew=1`，`rc=[200, 0, 0, 3800]`。 |
| RT06 | 3-edge same-face simultaneous `curr.a` fault | PASS | 观察同面 3/4 边翻位时的跨边投票交互 | `clean_cn=3, pert_cn=3`（`diverged=False`）。 |
| RT07 | Residual parity damage (`mode=0` vs `mode=1`, `w=3`) | PASS | 对比 `mode=0` 旁路与 `mode=1` 重打包对单位 `curr.a` 错的残伤处理 | `mode=0`: `a^b^c=1`；`mode=1`: `a^b^c=0`。 |
| RT08 | Multi-edge fault outward diffusion (2 sweeps) | PASS | 测量 3 边突发故障经 2 轮扫描后的空间扩散范围 | `diff_sites=12`。 |
| RT09 | `bpc=5` decode spheres & 2-bit mis-decode | PASS | 验证 `bpc=5` 半径 1 解码球及最小 2 位误解码见证 | `{-1:14, 0:6, 1:6, 2:6}`；`10010` 静默误解码为 `2`。 |
| RT10 | `bpc=8` decode spheres & 2-bit correction | PASS | 验证 `bpc=8` 半径 2 解码球及全部 2 位翻转精确纠正 | `{-1:145, 0:37, 1:37, 2:37}`；全部 28 种 2 位翻位解码回 `0`。 |
| RT11 | `bpc=8` 3-bit silent mis-decode enumeration | PASS | 穷举 `bpc=8` 从 `0` 出发静默误解码的 3 位翻转 | 共 `20` 例（各 `10` 例至 `1`/`2`），样本 `[(0,1,2,2), (0,1,6,2), (0,1,7,2)]`。 |
| RT12 | Silent `0-1-2` deadlock ring (`bpc=5`) | PASS | 构造仅由合法/半径 1 码字组成的静默 `δ=2` 死锁环 | 连续 12 次尝试全部 `rc=3`，`k=[0,0,0]`，零非法告警。 |
| RT13 | Concurrent multi-address phase flips | PASS | 并发注入距 1、非法字与 `δ=2` 相位故障 | `rc=[0, 1, 2, 0]`，`k=[0,0,0]`。 |
| RT14 | Duplicate fault XOR cancellation & zero mask | PASS | 检验同 `(j, site)` 重复掩码抵消及零掩码计数 | `merged={}`，`zero_count=2`。 |
| RT15 | `Γ+ \ Γ` neighbor blocks `zero` only | PASS | 核查 `full (34)` 与 `zero (48)` 握手邻域差异 | `full`: `rc[0]=1`（提交）；`zero`: `rc[2]=1`（阻塞）。 |
| RT16 | Fault mask bit-field alignment (`w=3, bpc=8`) | PASS | 检验 `curr/prev/phase` 低端位对齐 | `full`: `[6, 3, 199]`；`zero`: `[6, 199]`。 |
| RT17 | `full` vs `zero` equivalence on clean shuffled round | PASS | 验证干净数据下两种接线逐点一致 | `equal=True`。 |
| RT18 | Snapshot binary `<BIB` / `<BIBB` byte alignment | PASS | 逐字节检验无头、无补齐、小端 `u32 k` 编码 | `full=28B`（点 2: `c7443322110705`），`zero=24B`。 |
| RT19 | Deterministic replay under concurrent fault | PASS | 重复回放同一受扰用例确认确定性 | 两次摘要前缀均为 `2cf26f21a47333d9`。 |
| RT20 | All-zero state stability across 4 `(wire, mode)` combos | PASS | 四种组合下全零初态乱序推进 500 步 | 全部保持全零，零非法告警。 |
