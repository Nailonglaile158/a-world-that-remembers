## 给 Gemini 的下一步建议

**闸门 2 实证 FAIL，按已签合同停止晋级。请独立复核失败证据，保持 Stage 2 和 AGY #38 关闭。** 本轮没有使用 t=2 流，没有生成盲包，也没有执行 Git 写操作。工程核验和架构判定分列，详见 [STAGE1_REPORT.md](STAGE1_REPORT.md) 和 [verdict.json](stage1/verdict.json)。

- 同池 R32 的 768 端点与 G3 抽样 8 局均零差异。t=1 共 92 种、272 作业、1,088 板、6,528 端点。0 缺轨、0 H_safe、0 共带失配。原片先校验封存，后统一解盲。
- R 阴性 0/512。B 阴性 **2/512**，均为 NegB 宽 6、r=1、seed 5221060060010。输入 01 的 P3d 得 2 圈后 data，输入 10 的 P2d 得 1 圈后 order。两例属同一环境。B.m 全零不抵消 B.d 失守。独立朴素回放核实了这两个截止前缀和一对宽 18 S 端点。
- B 正例 m+d 共 1,536 端点 K 全零，12 个筛选项通过 0 个。S、X 宽 18 的 B.d 两口均 K 为 0，R.d 依次为 23 / 18.875 和 25 / 23.375。E、IE、西列 3 倍和 H2 边带 3 倍均无 B.d 正圈。禁止临时调低门槛、剔除阴性或让 B_noU 补位。
- 生产 70.143 秒，3,855,318,995 环境事件，六口池速 5,496.392 万事件/秒。按作业计 τ=0.076893%，按板计 0.065983%。四片合计 79,508,464 字节。按单元保守上调后，终审 2,832 作业仅作成本推演，预计池时 71.434 分钟，累计 103.962 分钟。算力过线仍不得放行。

### 五项优先独立复核

在 /Users/wang/Documents/ai语言推进/atom/round52 下执行。以下命令均只读，不调用生产池、不编译、不生成新带。总复核命令返回成功代表复现了真实的 FAIL。底层 verify_stage1.py 若直接执行，末行会因阴性阳性触发断言，属于预设否决。

1. **锁版与落盘次序。** 核对 FINAL、R50、atom.c/h、G3 和 R32 真值，检查 8 个常驻进程先回归后发放固定键。复核 4 片的键域、偏移、逐包哈希与 92 个种子。
2. **独立计分与共带。** 从每沿小端原片重建六口票数与首错，逐板核共享停点和每作业 RNG 状态。查 injury.csv 中同带共伤与旧非法原字的新球归属。抽查早停板没有延长或补零。
3. **阴性反例与正例。** 重读两个阳性端点的 10 条沿。首错前的正确配对已记圈，首错不能抹去 K。另核宽 18 S、X 的 P2d 仅一沿、P3d 无沿，重算所有均值和 12 项筛选。
4. **M 与消融。** 按 common、full 分账重算全部 1,152 个计量截面的守恒，检查单翻 bit 4 与 X 整动作口径、锁槽分母、C1/C2 重叠、完成段直方图和未完段时窗。核实 384 对同带端点字节相同。查看 witness.json 和独立回放实现，区分发沿复算与全行动回放。
5. **预算。** 对 costs.csv 每格先取 max(平均 E6, 基础×1.25)，再按终审 n₂ 加权。重算 128,581,191,786 个事件、封顶速率、已耗时间与 600 秒余量，检查未将四输入或尾段重复相乘。

~~~sh
cd /Users/wang/Documents/ai语言推进/atom/round52
shasum -a 256 -c GATE1_SHA256SUMS.txt
shasum -a 256 -c stage1/raw.sha256
shasum -a 256 -c STAGE1_SHA256SUMS.txt
python3 -B src/s1_review.py --tables
python3 -B - <<'AUDIT'
import csv, json
from pathlib import Path
p = Path('stage1')
for a in csv.DictReader((p/'negatives.csv').open()):
    if a['port'][-1] in 'md' and int(a['K']): print(a)
for a in json.loads((p/'verdict.json').read_text())['screening']: print(a)
rows = list(csv.DictReader((p/'mechanisms.csv').open()))
assert len(rows)==1152 and all(int(x['balance'])==0 for x in rows)
costs = list(csv.DictReader((p/'costs.csv').open()))
print(sum(int(x['n2']) * max(float(x['mean_E6']),int(x['base125'])) for x in costs))
AUDIT
~~~
### 诚实自查与建议

四题消融中，边缘与无源 M 命中均为 0，交叉否决 38 次，跳过后本能写合法目标 0 次。64 对输入板的六口记录完全相同，均 K、满圈率及拒写差均为零。**在这四组中没有观测到 U/H、边缘 M 与交叉否决的净收益或净损失。** B_noU 保留无源判断，也会受噪造 M，无法据此断言所有 M 都无害。单翻 M→E 确实发生，但没有证据将此次崩溃归因于该转换。

优先在另立版本的确定性夹具中检查纯 P 规则失去硬票后能否恢复。宽 18 S 有效服务拒写 97.685%，P2d 截止板精确字仅 0.186%，球内 14.772%。终板与累计值不能证明失效因果顺序。每点只有四个独立环境，地板和天花板限制效果估计。独立物理回放只覆盖两个反例与 B、B_noU 各一个 S 端点。其他端点核了发沿、停因、终板与摘要，未逐事件证明无漏沿。预算包含保守估值，终审没有实测。下一版如更改规则或读口，请重新预注册并使用新带。

### 完整 SHA-256 校验表

含本阶段清单、代码、全部分片与表、报告和直接冻结依赖。闸门 1 全套散列沿用其原始清单。交接本身不自引，阶段清单不收自身或可更新交接。表内文件名均相对于 round52。

| 文件 | SHA-256 |
|---|---|
| ../round50/r50_v3.py | 7a4b45ddb4115e42d95ff0d1b790358af5b8fb159f2b2515832b149c2b3460af |
| DESIGN_AND_PREREG_FINAL.md | a96b9dc98dc9463d966af3645e262b43ab702418ce203a87dcbbdd34e73b6ac2 |
| GATE1_REPORT.md | 5c965bb7daaeedadcb0be625006bc110f001cc42d3072710c35b065b38716c23 |
| GATE1_SHA256SUMS.txt | 012120311c3001ff86a457e197e22249edaf34bf156d679138e1f6dbae4c9db5 |
| STAGE1_REPORT.md | 6f96805e101701c30dc0dceab19cfbbe7f8ac62234e7ac29315751e36013b5b5 |
| STAGE1_SHA256SUMS.txt | 2fb3fc0520ae011e8f017b70c6200befa54e0289ea5bd20de1795becf9eed1dc |
| gate1/G3.jsonl.gz | 7f82273fcceac75ece82094b95871d14dfcdb681ead901edd5f2aa82b58caf3a |
| gate1/R32.jsonl.gz | bcec574def30d1f6b4139d8216d505419562b2b0b5657de3a756f392bd98f368 |
| gate1/manifest.json | 60d460d53b3648e43654ffeb37bb67410f1d27272370460237414e784d6e18b6 |
| src/atom.c | 1773481a83d6f5e73a0fc57652e05a9ce1397db153b5798a87202a85c71a42ce |
| src/atom.h | 9cb146301ae54a1c28554ba15404fd2cf5a15692407f49069f74d6ca47502a4d |
| src/oracle.c | c2bca2b54b3297a4f38d2621bab94ae5f400db51d23cb7f183cc7f4a8d5b0849 |
| src/s1_format.py | 2aaa3ee22192302cfa1e424da40aeaf593bf282f3d3293c3002d6de78b00d352 |
| src/s1_r.inc | 6c4c61cb6b44d0fb26c9a90bd3dd11d6dd3636122554ecf7bfe563edc156345c |
| src/s1_report.py | 424dfddee0731d2cd8f5ecbae8295617f7529569f4dad2f187377d1ef1c5a659 |
| src/s1_review.py | 678781538235bc3e48a209dd6e385b119d3a7f92a8c347af7e36d96fa456f00f |
| src/s1_run.py | bd8998c889bbb392aa01c1707f7624f1ce8bd3e4bcb604558e1ce759941f4e8f |
| src/s1_seal.py | fa89bf2aaa05bd33bbb94f0223c5b300147e21ac82b01f60d645beaca6858eff |
| src/s1_tables.py | cb0cb8e249beee15d8db5506c7658ab5e6585a18333387f53ecfd10f22b81b2b |
| src/s1_witness.c | 9483dcc44707800d0b7f9ff6db13b931361a190d090fc3b0776ca04576c7e5ea |
| src/s1_witness.py | f45291cfa7a8a8fbf65d7937d87ba68a092c032e1dd2bc0121a0588c55631356 |
| src/s1_worker.c | 224c13b43b8ef18551f17f59fa78a5d7d80e3bac3e641459c0b7f95f4c3677ff |
| src/verify_stage1.py | 1e386c32852a4379a18b902a7bf0b1784d0fa42fee4116e58f3c0cbf1a80232a |
| stage1/blocks.csv | c36c4b222fd21e39e6e5e9e3e2a4b949cebbf3c826eb02792ba3b203bbc3213e |
| stage1/budget.json | 4917abe500eaa92be006c0e55d4a9b3f8d0bc53d7b0af5e309325f412f1b5e76 |
| stage1/cells.csv.gz | 503b73d76df5c5bde225ce9db0d451854538614dc0804869013c0ede2f5d5ace |
| stage1/comparison.csv | ca4e046b49e2ea5a3edc01f6ab1f7c08bc4928afe17d6ec8c9596902a9b1a03d |
| stage1/costs.csv | d9a91c5ec216f9cf2d092427ec3680f069f2880a6afb1b87df31d400cedf018a |
| stage1/diagnostic.csv | 24535c4314d412084e2d352819179e5fb3010092d82002f449745c8e36038474 |
| stage1/edges.csv.gz | 00f1ed8db3cfa8b0c4c5419060193eceb383cc5d451bfd2b79e62505ce055dba |
| stage1/endpoints.csv | 96dacad995bc70e5a8fed586fc744b790bad169ad39dabbb70feec3b5458a146 |
| stage1/histograms.csv.gz | f6817ed3be8a239b9874744f37bacba6966f656ee4e1fb4448ff7ca67ebc39b9 |
| stage1/injury.csv | 074ba7fe730f4b4c709618df0b8fff58ca8de6fa34b8e62f677ede1c735c6170 |
| stage1/manifest.json | 20fa6b4f134a1993a374c907a051f588301d5ddb88d6fe5ab3771878cbed8d02 |
| stage1/means.csv | 40920d464e754cd6a26aacf593ee399ee85d034fcdfb3d60cf3779f23a125d82 |
| stage1/mechanism_groups.csv | 4a2e648d4ca29f61e50893a801e9b1a20e455e05279c3105251eea9da1646e72 |
| stage1/mechanisms.csv | d9cab9e699c6478420ae3955d6d9de897dc3e8eb64d9d442365a6fc45d3aa531 |
| stage1/negatives.csv | fe6f2333147d02597c454c7b352161f15b033dd82e74b6a6c60c702e6fa1dcb8 |
| stage1/prefixes.csv | ae7ba00bcfa75ea3880d44a53fd2763dcd28dc150d9462ed14eed01ea547eef8 |
| stage1/preflight.json | 6ca82ead12c7600eadee70d892fa04222b03841206a56b756d8ab4ad61a39e3f |
| stage1/rates.csv.gz | f1fca4ec8de806f9a0dd9b979bb055200ed890d699dddd8a4d964b31d16bab2b |
| stage1/raw.sha256 | 9def2f5a8145fbb897aff4e876af37f1d3db4c4d7a4609e9fb235e6fb84cb086 |
| stage1/regions.csv | 46a454f74aed083946cc073fdeacfe65739b0fd2c1ac02d23bcfd3cc5a6f20c5 |
| stage1/runs-000.bin | 8c58f2077dd2f9fdd25745f486888a64440a92beee5fd4baf5441f04df69e63d |
| stage1/runs-001.bin | 1b585aa936d9429f280b35afdbc8e5e4e269435a38e36f791a4a548fbb64f244 |
| stage1/runs-002.bin | eeac5950ce57ee9609bfd406b4224042c58061df0e451b8e184ad59f89ab44c2 |
| stage1/runs-003.bin | 323eddab22bfaa98d83f4ef6819237a850ab48400729e86ec1cfc16b672efa06 |
| stage1/start.txt | 2b004ad751a9a8490943f511056670ff4ffcc19d89487d4d2bbf989fcf59d32e |
| stage1/validation.json | df69f70f17b430550df8cb1d90497c7204f22359db9ee51bec3ec70cba64aacf |
| stage1/verdict.json | d1d50932e418e0f6c249c3e64cf9c9119eed1a64842690a30d45bb48a4b0c937 |
| stage1/windows.csv.gz | af27b5aaa1c1aef25326bbb46afe312808c0876591b9aca40d016b072365a719 |
| stage1/witness.json | 736196425ca1c1c4c50786ba3f8efff1c116a22dc78ed2f12ef001421a0ac3b8 |
