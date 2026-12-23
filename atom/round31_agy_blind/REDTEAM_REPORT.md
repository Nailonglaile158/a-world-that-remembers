# Round 31 独立红队压测报告 (`REDTEAM_REPORT.md`)

- 固定随机种子：`20261223`
- 测试脚本：[redteam_r31.py](file:///Users/wang/Documents/agy_blind_sandbox/round31/redteam_r31.py)
- 结构化结果：[redteam_r31_results.json](file:///Users/wang/Documents/agy_blind_sandbox/round31/redteam_r31_results.json)
- 总体结果：**20 / 20 PASS，0 FAIL，0 反例**（所有发现均符合 `BLIND_SPEC.md` 定义的物理规则与编码边界，无规则歧义或实现违例）。

## 逐例明细

| ID | 名称 | 状态 | 构造目的 | 关键输入与观测结果 |
| --- | --- | --- | --- | --- |
| RT01 | `Gamma` cardinality & symmetry | PASS | 核查 `full` 与 `zero` 两种接线的握手邻域大小与对称性 | `full` `(h,n)=(34,34)`、`zero` `(h,n)=(48,44)`，双向对称成立。 |
| RT02 | Phase codebook decode spheres | PASS | 穷举验证 `bpc=5`（半径 1）与 `bpc=8`（半径 2）的解码球互不重叠 | `bpc=5`: `{-1:14, 0:6, 1:6, 2:6}`；`bpc=8`: `{-1:145, 0:37, 1:37, 2:37}`。 |
| RT03 | `bpc=5` 2-bit mis-decode vs `bpc=8` 2-bit correction | PASS | 攻击汉明距 2 处的解码临界区 | `bpc=5` 下 `00000 ^ 10010 = 10010` 静默误解码为 `2`；`bpc=8` 下从 `0` 出发全部 `C(8,2)=28` 个 2 位翻转均精确解码回 `0`。 |
| RT04 | `bpc=8` 3-bit flip partition | PASS | 映射 `bpc=8` 码字在 3 位翻转下的非法/误解码分布 | 从 `0` 出发 `C(8,3)=56` 种 3 位翻转：`invalid=36`, `0=0`, `1=10`, `2=10`。 |
| RT05 | Extra `Γ+ \ Γ` neighbor blocks `zero` only | PASS | 验证 `zero` 接线更宽的握手半径（48 vs 34）被严格执行 | `Γ+(h) \ Γ(h)` 共 14 点；向其注入非法相位时 `full` 正常提交（`rc[0]=1`），`zero` 阻塞（`rc[2]=1`）。 |
| RT06 | Handshake `δ=2` block & release | PASS | 检查 `δ=2` 阻塞及邻点恢复为 `δ=0` 后的放行边界 | 首试被阻塞（`rc[3]=1`），邻点修复后次试提交（`rc[0]=1, k=1`）。 |
| RT07 | Concurrent faults, zero mask, duplicate cancellation | PASS | 验证同 `j` 多地址合并异或、零掩码消费与重复翻位抵消 | 两次 `curr.a` 翻位完全抵消（`curr_ch=0`），`cn` 的 `curr.b` 保持 `2`，距 1 相位翻位恢复为标准码 `28`。 |
| RT08 | Fault timing boundary `j=0` vs `j=1` | PASS | 核查“先尝试→施故障→采样”与 `j=0` 在首试之前的顺序 | `j=0` 非法故障阻塞首试（`k=0, rc[1]=1`）；`j=1` 故障不回溯首试（`k=1, rc[0]=1`）。 |
| RT09 | Random async `full` vs `zero` (`w=2, mode=0, bpc=5`) | PASS | 高阻塞乱序异步调度（5000 次尝试） | `full`: `210` 提交 / `4790` `δ=2` 阻塞；`zero`: `200` 提交 / `4800` `δ=2` 阻塞；无非法告警。 |
| RT10 | Random async `full` vs `zero` (`w=3, mode=1, bpc=8`) | PASS | 压测 `mode=1` 六票 `A/B` 通道、`g_j` 重建与 8 位相位（3000 次尝试） | `full`: `210` 提交 / `2790` 阻塞；`zero`: `200` 提交 / `2800` 阻塞；`max_k=2`。 |
| RT11 | Replay determinism | PASS | 重复回放确认无隐藏状态或非确定性 | 两次独立运行的快照摘要前缀均为 `43ffe7ce18ba8c1a`。 |
| RT12 | `mode=1, w=3` `pack` invariant | PASS | 核查 `pack(B_i+g_i, A_i)` 的 `a^b^c == 0` 守恒 | `full` 与 `zero` 在全部点上违例数均为 `0`。 |
| RT13 | `mode=0` bypass vs `mode=1` vote-repair | PASS | 对比 `curr.a` 单位翻位在两种发布模式下的表现 | `mode=0` 直接旁路保留错误（`a^b^c=1, curr=1`）；`mode=1` 经投票重打包消除单错（`a^b^c=0, curr=3`）。 |
| RT14 | Silent `0-1-2` phase deadlock ring | PASS | 构造仅使用合法/半径 1 码字的静默 `δ=2` 死锁环 | 三点连续 15 次尝试全部 `rc=3`（`δ=2`），`k=[0,0,0]`，零非法码字告警。 |
| RT15 | `bpc=8` invalid phase local stall | PASS | 验证非法 8 位码字仅局部停等而不冻结远端 | `0b00001110`（14，解码 `-1`）导致本点与邻点阻塞（`rc[1]=1, rc[2]=1`），远端正常提交一次（`k_far=1`）。 |
| RT16 | Fault mask bit-layout alignment | PASS | 核查 `curr`、`prev`、`phase` 位段在 `w=3, bpc=8` 下的低端对齐 | `full` 解析得 `[curr=5, prev=3, phase=248]`；`zero` 解析得 `[curr=5, phase=248]`。 |
| RT17 | Snapshot binary encoding `<BIB` / `<BIBB` | PASS | 逐字节核对小端 `u32 k`、原始 `u8 phase/curr/prev` 与无头无补齐 | `full` 长 28 字节（点 1: `1c040302010503`）；`zero` 长 24 字节（点 1: `1c0403020105`）。 |
| RT18 | Bounded `Γ+` neighbor skew (`zero`) | PASS | 验证乱序异步握手下任意 `Γ+` 邻对进度差不超过 1 | `max_skew = 1`（`<= 1`）。 |
| RT19 | Prefix-cache vs naive replay (`T01`) | PASS | 将前缀缓存结果与逐尝试朴素回放逐检查点交叉比对 | `T01` 前 2 例全部检查点 `mismatches = 0`。 |
| RT20 | All-zero state stability | PASS | 四种 `(wire, mode)` 组合下全零初态乱序推进 500 步 | 全部 `curr`、`prev` 保持全零，零非法告警。 |
