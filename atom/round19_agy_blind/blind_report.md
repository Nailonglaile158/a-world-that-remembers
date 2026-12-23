# R19 独立盲审报告（Stage A 独立实现 + Stage B 输出归档）

## 1. 隔离与输入校验

- **唯一读取输入源**：`/Users/wang/Documents/ai语言推进/atom/round19/AGY-blind.zip`，解压至 `atom/round19_agy_blind/input/`。
- **未访问声明**：未读取、列举或搜索 `atom/round19/` 下除 `AGY-blind.zip` 以外的任何文件，也未参考仓库内其他目录或历史轮次代码。
- **输入四文件 SHA-256**：
  - `DESIGN.md`: `722e073ddd218a1e1f03e8472e37cce7215d7c82f2a84b907b6ecde572c144d3`
  - `REVIEW.md`: `061cf46d0cf22edbff9ef52181fcd8fb114f1e03224a6bdca0508b822e6e795d`
  - `cases.csv`: `5bdc2b1c0fe596cbccb84491578a314bc53fdcbb424a00036f984983d65fdc90`
  - `inputs.json`: `43da231d225414c5993f182321bf7a2a077af20e567b589cb1c1a1cedc3bcfe3`
- **规模**：`cases.csv` 共 588 行独立运行，合计 **31,428 帧**（含帧 0 与终帧）。运行耗时约 18.6s（Python 3 标准库）。

## 2. 独立实现思路

脚本 [`blind_sim19.py`](blind_sim19.py) 仅使用 Python 3 标准库（`csv`, `hashlib`, `json`, `math`, `collections`, `pathlib`, `time`），严格按 `DESIGN.md` 从零实现：

1. **几何与码表**：`n=2d`、`h=ceil(d/2)`、`f=floor(d/2)`、`theta=d+2`、`K=[0, v_0, ..., v_{n-1}]`；预生成 `C(M)` 码表与精确逆映射 `decode_exact`，以及反向通道置换表 `rev_table`。
2. **稀疏场转移**：每步对非零方向位所在格 `y` 向 `x = y - k`（等价于 `y + k`）累加通道票数，取 `m_c(x) >= theta` 得 `Q(x)`。主试验按三层优先规则（精确码字 `G=C(M)` → `Q & M`；否则 `popcount(G ^ C(Q)) < d` → `Q`；否则 `0`）求 `A(x)`；消融口径 `bare-` 直接取 `A=Q`。`popcount(A) >= 2` 时做反向置换 `c -> c^1` 得 `F`，按 `M'_c(p) = F_c(p - v_c)` 产生下一帧中心并重编码。
3. **边界**：除 `open` / `bare-open` 使用有符号整数格外，其余全部为 `S=11` 周期环面。
4. **哈希与索引**：逐帧对非零格按坐标字典序生成紧凑 JSON 数组 `[[x0,...,x(d-1),val],...]` 并做 UTF-8 SHA-256；`blind_frames.sha256` 严格按 `<sha256>  <dimension>/<case>/<frame:03d>`（两个 ASCII 空格）输出，一行一帧。轨迹摘要为各帧哈希 ASCII 直接拼接后的 SHA-256。

## 3. 歧义/风险记录

在阅读 `DESIGN.md` 期间识别以下 3 处表述细节（均未静默跳过，已按最严格字面含义实现并记录）：

1. **碎屑率分母未显式指定**：`DESIGN.md` 规定“碎屑率为与该帧发射中心重编码不一致的格占比”，未指明分母为网格总格数 `S^d` 还是非零格并集数。本实现采用非零格并集数 `union_nonzero` 作为分母（并集为空时为 0）。在全部自然样本与 `dense-base` 上不一致格数均为 0，故不影响 G1 判定。
2. **`G4` “注入后最大距离”的起始帧**：`DESIGN.md` 写“其余按注入后最大距离不超过 `4×物理位数×K大小` 记 `bounded_50`”。本实现取 `u = 1..50` 的最大值作为 `max_after_inject`（与取 `u = 0..50` 相比，本轮 `u=0` 仅翻转 1–4 位，远小于阈值，分类完全一致）。
3. **预算判定中 `bits_budget_ok` 口径**：`DESIGN.md` 裁决节写“预算采用原 2d 位目标及分摊共享边少于 56 的保守线”。主试验因引入校验位导致总位/格为 `9, 19, 26, 42`，均大于 `2d`（`4, 6, 8, 10`），故按字面标准记 `bits_budget_ok = False`。

## 4. `DESIGN.md` 逐项核对结果

### 4.1 几何与成本表核对

| 维度 | 方向位 | 校验位 | 主总位/格 | \|K\| | θ | 稀疏抗错 | r=2 端口 | r=3 端口 | 分摊无向边/格 | 格数 | 无向边总数 | 硬半径 ≤3 | 边 <56 | 主位 ≤2d |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|:---:|:---:|:---:|
| D2 | 4 | 5 | 9 | 5 | 4 | 1 | 12 | 24 | 12 | 121 | 1,452 | PASS | PASS | FAIL |
| D3 | 6 | 13 | 19 | 7 | 5 | 2 | 24 | 62 | 31 | 1,331 | 41,261 | PASS | PASS | FAIL |
| D4 | 8 | 18 | 26 | 9 | 6 | 3 | 40 | 128 | 64 | 14,641 | 937,024 | PASS | FAIL | FAIL |
| D5 | 10 | 32 | 42 | 11 | 7 | 4 | 60 | 230 | 115 | 161,051 | 18,520,865 | PASS | FAIL | FAIL |

与 `DESIGN.md` 表格 100% 吻合。

### 4.2 G1（守恒与碎屑）

- **主试验（D2–D5）**：全部 14 个自然样本 + `dense-base` 均严格守恒、无增殖、无碎屑（`G1 = PASS`）。
- **消融口径（bare-）**：
  - `D2 bare`：自然样本中 5 个种子增殖失败（`seed3049`: 8→484、`seed8123`: 8→484、`seed17011`: 8→246、`seed27077`: 8→382、`seed65537`: 8→16，且均 `debris=0`），`dense-base`: 4→5（`G1 = FAIL`）。
  - `D3/D4/D5 bare`：自然样本全过，但 `dense-base` 均发生 `2d → 2d+1` 假粒子增殖（`G1 = FAIL`）。

### 4.3 G2（多体非平凡性与开放格）

- 8 个种子组达标数（非空、非静止、非漂移、扣平移周期 `>22` 或 `null`、后 100 步有效散射 `>0`）：
  - `D2 main`: 7/8、`D2 bare`: 3/8
  - `D3 main`: 1/8、`D3 bare`: 1/8
  - `D4/D5 main & bare`: 0/8
- `open` 开放格：所有维度与两种口径均为 `effective_scatter = 160 > 16`（水平 4 × 竖直 4），但 `exact_period = 5 <= 2L = 12`（`L = 6`），故全部 `G2_open = FAIL`，导致全部 8 组 `G2 = FAIL`。

### 4.4 G3（可观测双粒子门与旁观者检验）

- 全部维度与两种口径（D2–D5 × main/bare，共 8 × 8 = 64 行）均通过：
  - `I_xor = [2, 2, 2, 2, 1, 1, 1, 1]`（全部非零）
  - `AB` 有效散射全为 `1`，`star` 有效散射全为 `0`
  - 旁观者均符合自由飞行，且 `AB` 相对向量多重集与 `A ∪ B` 不同。

### 4.5 G4（伤口容错与密集边界压力）

- **稀疏分项（`k <= d - 1`）**：D2–D5 主试验与消融口径均全部 `healed`（`G4_sparse = PASS`）。
- **密集边界 `dense-hit`**：
  - 主试验（D2–D5）：翻原点第 `n` 位后，`d_H(0)=1`，`d_H(1..50)` 恒等于 `d`（D2: 2, D3: 3, D4: 4, D5: 5），均分类为 `bounded_50`（未一步清零），故主试验 `G4 = FAIL`。
  - 消融口径（D2–D5）：`dense-hit` 翻原点第 `0` 位后 `d_H(1..50)=0`（`healed`），故消融口径 `G4 = PASS`。
- **完整非 `healed` 列表**：
  - `D2 main`: `g4-moving-2`, `g4-moving-3`, `g4-moving-4`, `g4-guard-2`, `g4-guard-3`, `g4-guard-4`, `dense-hit`（均为 `bounded_50`）
  - `D2 bare`: `g4-vacuum-4`, `g4-moving-2`, `g4-moving-3`, `g4-moving-4`, `g4-near-2`, `g4-near-3`, `g4-near-4`（均为 `bounded_50`）
  - `D3 main`: `g4-moving-3`, `g4-moving-4`, `g4-guard-3`, `g4-guard-4`, `dense-hit`（均为 `bounded_50`）
  - `D3 bare`: `g4-moving-3`, `g4-moving-4`, `g4-near-3`, `g4-near-4`（均为 `bounded_50`）
  - `D4 main`: `g4-moving-4`, `g4-guard-4`, `dense-hit`（均为 `bounded_50`）
  - `D4 bare`: `g4-moving-4`, `g4-near-4`（均为 `bounded_50`）
  - `D5 main`: `dense-hit`（`bounded_50`）
  - `D5 bare`: 无（全部 `healed`）

## 5. `REVIEW.md` 专项检查的三个问题

1. **校验字精确命中时的优先顺序**：
   - 在 `dense-base` 的原点 `O`，`Q(O) = 1` 且 `G(O) = 0 = C(0)`。因规则规定精确码字优先，得 `A(O) = Q(O) & 0 = 0`，成功拦截假票（每步 1 张，50 步共 50 张）。
   - 在 `dense-hit` 的原点 `O`，翻转第 `n` 位后 `G(O) = 1` 不再是码字，它距 `C(0)` 为 `1`、距 `C(1)` 为 `d - 1 < d`。按规定进入第二分支得 `A(O) = Q(O) = 1`，多发射 1 粒假粒子并维持 `d_H = d`。若错误地改为“最近码字”，在 D3–D5 上会误将其吸回 `C(0)`，破坏规范定义。
2. **方向置换对正面对撞的可观测性**：
   - 在 `head`（通道 0, 1）和 `all`（全通道）中，入射集合 `A` 在反向置换 `c -> c^1` 下不变，出射 `F == A`，无标号场与直接穿越不可区分：相遇 19 次，但有效散射均为 **0**（精确/扣平移周期均为 11）。
   - 在 `orth`（0, 2）和 `triple`（0, 1, 2）中，`F != A`，相遇 19 次，有效散射均为 **19**（周期均为 22）。
3. **同层近距时票数与实际中心数的区别**：
   - `dense-base` 存在同通道近距（`close_same_channel_frames = 51`）：主试验通过校验位拦截假票（`fake_votes_total = 50`），实际中心数严格守恒为 `2d`；消融口径无校验位（`fake_votes_total = 0`），假票直接转化为新中心，导致粒子数增殖为 `2d + 1`。
   - `D2 bare` 的 5 个自然种子失败样本中，`debris_frames` 均为 `0` 但粒子数暴增（如 `seed3049`: 8 → 484），证明碎屑率无法替代增殖检查，必须独立统计票数与发射中心数。

## 6. 各维度与口径总体裁决总表

| 维度 | 口径 | G1 | G2（种子/open） | G3 | G4（稀疏/dense-hit） | 硬半径 | 位 ≤2d | 边 <56 | 总体裁决 |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| D2 | main | PASS | FAIL (7/8, open FAIL) | PASS | FAIL (PASS / bounded_50) | PASS | FAIL (9>4) | PASS (12) | **FAIL** |
| D2 | bare | FAIL | FAIL (3/8, open FAIL) | PASS | PASS (PASS / healed) | PASS | PASS (4) | PASS (12) | **FAIL** |
| D3 | main | PASS | FAIL (1/8, open FAIL) | PASS | FAIL (PASS / bounded_50) | PASS | FAIL (19>6) | PASS (31) | **FAIL** |
| D3 | bare | FAIL | FAIL (1/8, open FAIL) | PASS | PASS (PASS / healed) | PASS | PASS (6) | PASS (31) | **FAIL** |
| D4 | main | PASS | FAIL (0/8, open FAIL) | PASS | FAIL (PASS / bounded_50) | PASS | FAIL (26>8) | FAIL (64) | **FAIL** |
| D4 | bare | FAIL | FAIL (0/8, open FAIL) | PASS | PASS (PASS / healed) | PASS | PASS (8) | FAIL (64) | **FAIL** |
| D5 | main | PASS | FAIL (0/8, open FAIL) | PASS | FAIL (PASS / bounded_50) | PASS | FAIL (42>10) | FAIL (115) | **FAIL** |
| D5 | bare | FAIL | FAIL (0/8, open FAIL) | PASS | PASS (PASS / healed) | PASS | PASS (10) | FAIL (115) | **FAIL** |

## 7. 返修说明（周期坐标归一化修复）

- **缺陷与修复位置**：[`blind_sim19.py`](blind_sim19.py) 的 `build_g4_field` 中原先直接使用了含 `-1` 的未取模向量列表 `K`，导致：
  1. `vacuum` / `moving` 的 `flip_sites` 向周期字典写入了负坐标键；
  2. `near` 中 `ordered = [k for k in K if k not in excluded]` 用未取模的 `k` 与已取模的 `excluded` 做成员比较，并写入未取模坐标键。
  现已新增 `norm_coord()` 统一对 `K`、`ordered`、`flip_sites` 及 `dense-base`/`dense-hit` 全部坐标执行 `% 11` 归一化，并在 `frame_hash(field, periodic=periodic)` 内加入周期硬断言（所有周期用例每帧字典键每分量必须满足 `0 <= coord[i] < 11`）。
- **复算与校验结果**：
  - 全量 588 用例 / **31,428 帧**硬断言 **全部通过**（耗时约 19.0s）。
  - 新 `blind_frames.sha256` 自身 SHA-256：`93426fee6b944b036bdc486560d65c06b05f741a34b8ce314e6bf4cf038002db`。
  - **影响**：`g4-moving-k`（`k >= d`：`D2/D3 moving-3`、`D3/D4 moving-4`）的分类由 `healed` 修正为 `bounded_50`（见第 4.5 节），各维度/口径的 G1/G2/G3/G4 单项与总体裁决**均未变化**。
