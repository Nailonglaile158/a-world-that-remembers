# 《一个会记得的世界》上帝原子 · 第十三轮

四套候选共用 36 个基础态与 15 组八历史。下表直接按[预注册](DESIGN.md)的四项门槛生成。前两关分别检验单末梢起步、长程与止爆。后两关检验伤后身份和消融增量。

|候选|极简起步|长程与止爆|伤后真记忆|消融诚实|
|---|---|---|---|---|
|S1b|FAIL|PARTIAL|PARTIAL|PASS|
|S1f|FAIL|PARTIAL|PARTIAL|PASS|
|S1h|FAIL|FAIL|PARTIAL|PASS|
|S1g|FAIL|FAIL|PARTIAL|PASS|

稳定性以[第十一轮 G2b 冻结汇总](../round11/summary.json)的 3/30 为严格比较线，伤后严格认回参照 N、J 分别为 75、82 条。只读引用，未运行 G2b。

**没有候选同时通过稳定、记忆与消融三关。** S1f 在两队列均零爆炸，但 36 条 A 轨迹与 S1b 全部相同。S1h 和 S1g 将裸读严格认回提高到 69/120，距 72 条仍差 3 条，且两者均晚爆。S1g 联合读最高，84/120。四套均未超过冻结的 3/30 未重复线。

## A　极简起步、自然演化与远端损伤

每档分母 36。未重复要求完成 2048 步且未见完整括号串重复，随机树分母 30，其中 m=12 分母 15。

|候选|步|爆炸|冻死|短周期|活折叠|未决|随机未重|m12未重|
|---|---|---|---|---|---|---|---|---|
|S1b|512|0|0|22|14|0|—|—|
|S1b|1024|0|0|22|14|0|—|—|
|S1b|2048|0|0|22|14|0|1|1|
|S1f|512|0|0|22|14|0|—|—|
|S1f|1024|0|0|22|14|0|—|—|
|S1f|2048|0|0|22|14|0|1|1|
|S1h|512|0|0|18|17|1|—|—|
|S1h|1024|4|0|18|13|1|—|—|
|S1h|2048|16|0|18|2|0|1|1|
|S1g|512|0|0|19|16|1|—|—|
|S1g|1024|7|0|19|9|1|—|—|
|S1g|2048|16|0|19|1|0|1|1|

S1b 和 S1f 的 14 条活折叠中 13 条进入周期 69 或 169，只有 r27 在 2048 步未重复。S1h 和 S1g 的唯一未重复者都是 r25。S1h 另有 r31 以周期 140 判活，S1g 的 r31 到 1127 步已越线。这两套 A 的 16 次越线均发生在第 638–1246 步，包含各 15 个 512 判活者及 1 个当时未决的 r29。两套最终越线总数相同，轨迹并不相同。

全部单 K 初态的 K 峰值和终值均为 1，周期均为 4。初态有两个 K 的 s03 周期为 9，不参与单 K 关。

下表给出各队列自然越线和 512 判活后越线的全部编号。末尾另列所有越线事件。

|候选|A爆炸/36|B爆炸/120|512判活后越线的样本与时刻|
|---|---|---|---|
|S1b|0|0|无|
|S1f|0|0|无|
|S1h|16|35|r03@638、r05@1230、r11@1117、r12@1117、r17@1223、r18@1235、r19@752、r20@1045、r22@1227、r24@767、r26@1101、r27@1245、r28@817、r30@1131、r32@1246|
|S1g|16|35|r03@638、r11@945、r12@945、r17@1223、r18@1235、r19@752、r20@1045、r22@1227、r24@767、r26@1101、r27@860、r28@817、r30@1114、r31@1127、r32@1246|

|候选|种子|终止步|峰值N|终值N|初始K|最小K|最大K|终值K|分类|周期|
|---|---|---|---|---|---|---|---|---|---|---|
|S1b|s00|2048|4|3|1|1|1|1|short_cycle|4|
|S1b|s01|2048|4|4|1|1|1|1|short_cycle|4|
|S1b|s02|2048|4|4|1|1|1|1|short_cycle|4|
|S1b|s03|2048|10|8|2|2|2|2|short_cycle|9|
|S1b|s04|2048|4|3|1|1|1|1|short_cycle|4|
|S1b|s05|2048|4|3|1|1|1|1|short_cycle|4|
|S1f|s00|2048|4|3|1|1|1|1|short_cycle|4|
|S1f|s01|2048|4|4|1|1|1|1|short_cycle|4|
|S1f|s02|2048|4|4|1|1|1|1|short_cycle|4|
|S1f|s03|2048|10|8|2|2|2|2|short_cycle|9|
|S1f|s04|2048|4|3|1|1|1|1|short_cycle|4|
|S1f|s05|2048|4|3|1|1|1|1|short_cycle|4|
|S1h|s00|2048|4|3|1|1|1|1|short_cycle|4|
|S1h|s01|2048|4|4|1|1|1|1|short_cycle|4|
|S1h|s02|2048|4|4|1|1|1|1|short_cycle|4|
|S1h|s03|2048|10|8|2|2|2|2|short_cycle|9|
|S1h|s04|2048|4|3|1|1|1|1|short_cycle|4|
|S1h|s05|2048|4|3|1|1|1|1|short_cycle|4|
|S1g|s00|2048|4|3|1|1|1|1|short_cycle|4|
|S1g|s01|2048|4|4|1|1|1|1|short_cycle|4|
|S1g|s02|2048|4|4|1|1|1|1|short_cycle|4|
|S1g|s03|2048|10|8|2|2|2|2|short_cycle|9|
|S1g|s04|2048|4|3|1|1|1|1|short_cycle|4|
|S1g|s05|2048|4|3|1|1|1|1|short_cycle|4|

A 的 15 条 m=12 基础态按第 384 步施伤。S1b、S1f 的 r27 在 Δ64 和 Δ256 局域，但 Δ128 为死孤岛，r25 终点扩散 93.75%。S1h、S1g 的 r28 在 Δ64 和 Δ128 局域，Δ256 扩散 74.24%。两套的 r24 虽在 Δ256 仍局域，原轨迹都在 767 步越线。S1g 的 r31 扩散从前两档局域升到 98.46%，S1h 的 r31 终点仍为 7.14%。

|候选|输入|Δ64|Δ128|Δ256|终点扩散|端点外|首重合Δ|
|---|---|---|---|---|---|---|---|
|S1b|r18|self_healed|self_healed|self_healed|0.00%|0|7|
|S1b|r19|self_healed|self_healed|self_healed|0.00%|0|1|
|S1b|r20|self_healed|self_healed|self_healed|0.00%|0|1|
|S1b|r21|collapsed|collapsed|collapsed|0.00%|0|1|
|S1b|r22|self_healed|self_healed|self_healed|0.00%|0|1|
|S1b|r23|no_target|no_target|no_target|—|—|—|
|S1b|r24|self_healed|self_healed|self_healed|0.00%|0|1|
|S1b|r25|chaotic_blender|chaotic_blender|chaotic_blender|93.75%|14|—|
|S1b|r26|collapsed|collapsed|collapsed|0.00%|0|1|
|S1b|r27|true_localized|dead_island|true_localized|8.89%|4|—|
|S1b|r28|self_healed|self_healed|self_healed|0.00%|0|1|
|S1b|r29|collapsed|collapsed|collapsed|0.00%|0|1|
|S1b|r30|self_healed|self_healed|self_healed|0.00%|0|1|
|S1b|r31|self_healed|self_healed|self_healed|0.00%|0|2|
|S1b|r32|self_healed|self_healed|self_healed|0.00%|0|8|
|S1f|r18|self_healed|self_healed|self_healed|0.00%|0|7|
|S1f|r19|self_healed|self_healed|self_healed|0.00%|0|1|
|S1f|r20|self_healed|self_healed|self_healed|0.00%|0|1|
|S1f|r21|collapsed|collapsed|collapsed|0.00%|0|1|
|S1f|r22|self_healed|self_healed|self_healed|0.00%|0|1|
|S1f|r23|no_target|no_target|no_target|—|—|—|
|S1f|r24|self_healed|self_healed|self_healed|0.00%|0|1|
|S1f|r25|chaotic_blender|chaotic_blender|chaotic_blender|93.75%|14|—|
|S1f|r26|collapsed|collapsed|collapsed|0.00%|0|1|
|S1f|r27|true_localized|dead_island|true_localized|8.89%|4|—|
|S1f|r28|self_healed|self_healed|self_healed|0.00%|0|1|
|S1f|r29|collapsed|collapsed|collapsed|0.00%|0|1|
|S1f|r30|self_healed|self_healed|self_healed|0.00%|0|1|
|S1f|r31|self_healed|self_healed|self_healed|0.00%|0|2|
|S1f|r32|self_healed|self_healed|self_healed|0.00%|0|8|
|S1h|r18|self_healed|self_healed|self_healed|0.00%|0|1|
|S1h|r19|self_healed|self_healed|self_healed|0.00%|0|1|
|S1h|r20|self_healed|self_healed|self_healed|0.00%|0|1|
|S1h|r21|collapsed|collapsed|collapsed|0.00%|0|1|
|S1h|r22|self_healed|self_healed|self_healed|0.00%|0|1|
|S1h|r23|no_target|no_target|no_target|—|—|—|
|S1h|r24|true_localized|true_localized|true_localized|0.93%|1|—|
|S1h|r25|self_healed|self_healed|self_healed|0.00%|0|1|
|S1h|r26|self_healed|self_healed|self_healed|0.00%|0|2|
|S1h|r27|self_healed|self_healed|self_healed|0.00%|0|1|
|S1h|r28|true_localized|true_localized|chaotic_blender|74.24%|47|—|
|S1h|r29|self_healed|self_healed|self_healed|0.00%|0|1|
|S1h|r30|chaotic_blender|chaotic_blender|chaotic_blender|55.84%|43|—|
|S1h|r31|true_localized|true_localized|true_localized|7.14%|2|—|
|S1h|r32|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r18|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r19|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r20|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r21|collapsed|collapsed|collapsed|0.00%|0|1|
|S1g|r22|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r23|no_target|no_target|no_target|—|—|—|
|S1g|r24|true_localized|true_localized|true_localized|0.93%|1|—|
|S1g|r25|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r26|self_healed|self_healed|self_healed|0.00%|0|2|
|S1g|r27|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r28|true_localized|true_localized|chaotic_blender|74.24%|47|—|
|S1g|r29|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r30|self_healed|self_healed|self_healed|0.00%|0|1|
|S1g|r31|true_localized|true_localized|chaotic_blender|98.46%|62|—|
|S1g|r32|self_healed|self_healed|self_healed|0.00%|0|1|

末段末梢数仅对到达 2048 且未爆炸的随机树求最后 128 帧均值。不同规则完赛集合可能不同。

|候选|完赛/30|末段平均K|未重复样本|
|---|---|---|---|
|S1b|30|2.5539|r27|
|S1f|30|2.5539|r27|
|S1h|14|2.7857|r25|
|S1g|14|2.5|r25|

## 生灭动作核算

各轨迹从起点累计到终止帧，包括重复段。A、B 分开统计，运行时长不同。凋亡数按被删除的 K 计。本轮各套均无双子同亡。逐条见 diagnostics.json 的 edits。

|候选|队列|展开|吸收|发芽|凋亡|新父末梢|第一阶段ΔK|
|---|---|---|---|---|---|---|---|
|S1b|A|79821|79692|1950|1980|0|0|
|S1b|B|202123|201122|5432|5521|0|0|
|S1f|A|79821|79692|1950|1980|0|0|
|S1f|B|201888|200908|5428|5518|0|0|
|S1h|A|119584|117820|1780|1537|0|0|
|S1h|B|412380|405300|7209|6317|0|0|
|S1g|A|110868|109115|1597|1370|0|0|
|S1g|B|413983|406774|7197|6309|0|0|

以下分母仅含中间树 p=(bp X K) 且左 X 是非末梢分叉的机会。按动作汇总，长轨迹和重复段权重更大。

|候选|队列|符合拓扑|凋亡|免死|实际凋亡率|
|---|---|---|---|---|---|
|S1b|A|1980|1980|0|100.00%|
|S1b|B|5521|5521|0|100.00%|
|S1f|A|1980|1980|0|100.00%|
|S1f|B|5522|5518|4|99.93%|
|S1h|A|1808|1537|271|85.01%|
|S1h|B|7179|6317|862|87.99%|
|S1g|A|1644|1370|274|83.33%|
|S1g|B|7137|6309|828|88.40%|

S1f 的 11 免死模式在 A 中一次也未出现。B 中的 4 次免死全部来自 r22/100 和 r22/101，各两次。只有这两条 B 轨迹与 S1b 不同。S1h 的 10 免死模式在 B 中有 862 次，S1g 的单支免死有 828 次。局部位组合的频率取决于演化，不能按均匀分布预估。

S1h 与 S1g 的 B 队列实际凋亡率接近 88%，仍分别越线 35 条，时间范围均为第 577–1055 步。1024 的两路镜像探针各另有 6 次越线，未计入自然爆炸。

## B　八历史读出与晚爆

N 是连续 32 步裸读，J 是两个探针各 16 步拼接。完整组与平均种数均按 N / J 排列，平均分母固定为 15。缺测组贡献零，C 阳性对数每组最多 28。

|候选|延迟|至1056自然爆炸|N完整|J完整|N种数|J种数|N平均log2|J平均log2|C阳性对|
|---|---|---|---|---|---|---|---|---|---|
|S1b|256|0|15|15|5.8|6.4|2.465|2.644|26.133|
|S1b|512|0|15|15|5.8|6.533|2.465|2.683|26.333|
|S1b|1024|0|15|15|5.733|6.4|2.45|2.644|26.067|
|S1f|256|0|15|15|5.8|6.4|2.465|2.644|26.133|
|S1f|512|0|15|15|5.8|6.533|2.465|2.683|26.333|
|S1f|1024|0|15|15|5.733|6.4|2.45|2.644|26.067|
|S1h|256|35|15|15|5.933|6.867|2.495|2.764|26.867|
|S1h|512|35|15|15|5.933|6.8|2.495|2.75|26.8|
|S1h|1024|35|3|3|0.733|1.267|0.355|0.529|5.267|
|S1g|256|35|15|15|5.933|6.8|2.495|2.747|26.8|
|S1g|512|35|15|15|5.933|6.867|2.495|2.764|26.867|
|S1g|1024|35|3|3|0.8|1.333|0.376|0.547|5.333|

## C　伤后身份与输出保真

每路 120 条，在 384 损伤，512 起读。原串不变按与本人未伤读数完全相同计，严格认回必须在八个候选中唯一最近。分摊为并列最近时均分。无有效读数者按固定分母得零，不能据此断言发生了失忆。

|候选|通道|有效|原串不变|伤前可认|严格认回|严格率|分摊率|伤后种数|达75%|
|---|---|---|---|---|---|---|---|---|---|
|S1b|N|118|105|66|60|50.00%|65.83%|5.333|否|
|S1b|J|118|109|78|73|60.83%|75.83%|6.067|否|
|S1f|N|118|106|66|60|50.00%|65.83%|5.333|否|
|S1f|J|118|110|78|73|60.83%|75.83%|6.067|否|
|S1h|N|118|114|70|69|57.50%|71.67%|5.467|否|
|S1h|J|118|112|84|83|69.17%|82.50%|6.467|否|
|S1g|N|118|113|70|69|57.50%|71.67%|5.467|否|
|S1g|J|118|112|86|84|70.00%|83.06%|6.467|否|

C 的 true_localized_128 依次为 1、1、10、11 条，分母均为 120。四套都有 r23/000、r23/010 无靶，对应组缺失，伤后种数按固定 15 组计。未见 N、J 全组失忆式自愈或新增单串坍缩。S1b、S1f 的 r29 单探针 P1 伤前即只有一种输出。

S1f 的 r22/100 从中间档变成自愈，原串不变数在两通道各多 1 条，严格认回均未增加。S1h、S1g 裸读伤前可唯一认回各 70 条，伤后各 69 条。两套联合读比冻结 G2b 分别多 1、2 条，裸读少 6 条。四套均满足伤后两路平均种数至少 4 且各保留九成，仍均因裸读严格率未达六成而判 PARTIAL。

对照[第十二轮 S1c 冻结汇总](../round12/summary.json)，S1c 的 A/B 自然爆炸 16/36、40/120，未重复 1/30，N/J 严格认回 69/83，C 真局域 11 条。S1h 与 S1g 的 B 自然爆炸各少 5 条，A 未减少。未重跑 S1c。

以下按伤后类别列出严格命中条数。分层明细见 diagnostics.json 的 followup。

|候选|Δ128分类|条数|N严格|J严格|N原串不变|J原串不变|
|---|---|---|---|---|---|---|
|S1b|self_healed_128|69|45|49|69|69|
|S1b|chaotic_blender_128|11|3|4|0|3|
|S1b|collapsed_128|35|9|17|34|35|
|S1b|intermediate_128|1|1|1|0|0|
|S1b|no_target|2|0|0|0|0|
|S1b|true_localized_128|1|1|1|1|1|
|S1b|dead_island_128|1|1|1|1|1|
|S1f|self_healed_128|70|46|50|70|70|
|S1f|chaotic_blender_128|11|3|4|0|3|
|S1f|collapsed_128|35|9|17|34|35|
|S1f|no_target|2|0|0|0|0|
|S1f|true_localized_128|1|1|1|1|1|
|S1f|dead_island_128|1|1|1|1|1|
|S1h|self_healed_128|79|52|58|79|79|
|S1h|collapsed_128|23|7|14|23|22|
|S1h|chaotic_blender_128|6|3|4|2|2|
|S1h|true_localized_128|10|7|7|10|9|
|S1h|no_target|2|0|0|0|0|
|S1g|self_healed_128|80|53|61|80|80|
|S1g|collapsed_128|22|6|13|22|21|
|S1g|chaotic_blender_128|5|2|2|1|2|
|S1g|true_localized_128|11|8|8|10|9|
|S1g|no_target|2|0|0|0|0|

仅引用[第七轮冻结数据](../round7/summary.json)。Rule 110 长 64 的 N、J 严格命中为 43、38 条，长 128 为 50、55 条，分母均为 120。没有重跑元胞自动机或同场计分。

## D　消融比较

各项按 main / freeze_inner / no_growth 次序列出，分母 15。局域项要求 512 判活且 Δ=64 严格局域。任一项比两个对照的较高值多至少 2 例才通过。

|候选|探针C阳性|活折叠|活且局域|最大领先|
|---|---|---|---|---|
|S1b|11 / 1 / 11|11 / 0 / 0|1 / 0 / 0|11|
|S1f|11 / 1 / 11|11 / 0 / 0|1 / 0 / 0|11|
|S1h|11 / 1 / 11|12 / 0 / 0|3 / 0 / 0|12|
|S1g|11 / 1 / 11|12 / 0 / 0|3 / 0 / 0|12|

|候选|C差值|活折叠差值|活且局域差值|
|---|---|---|---|
|S1b|0|11|1|
|S1f|0|11|1|
|S1h|0|12|3|
|S1g|0|12|3|

四套主规则均在 512 活折叠数领先，S1h、S1g 还在活且局域项超过两个对照各 3 条。所有主规则的 C 阳性与 no_growth 打平。有限窗口的消融领先不能抵销后续越线。

## 全部触线记录

A 和 B 独立列账，H000 与同源基础态可能重复计入两个队列。

|候选|队列|输入|历史|路径|绝对步|N|K|
|---|---|---|---|---|---|---|---|
|S1h|A|r03|base|natural|638|130|20|
|S1h|A|r05|base|natural|1230|129|19|
|S1h|A|r11|base|natural|1117|130|22|
|S1h|A|r12|base|natural|1117|130|22|
|S1h|A|r17|base|natural|1223|129|19|
|S1h|A|r18|base|natural|1235|129|19|
|S1h|A|r19|base|natural|752|128|19|
|S1h|B|r19|000|natural|752|128|19|
|S1h|B|r19|001|natural|1031|129|19|
|S1h|B|r19|001|P0@1024|1028|129|20|
|S1h|B|r19|001|P1@1024|1029|130|21|
|S1h|B|r19|011|natural|1031|129|19|
|S1h|B|r19|011|P0@1024|1028|129|20|
|S1h|B|r19|011|P1@1024|1029|130|21|
|S1h|B|r19|110|natural|983|130|18|
|S1h|A|r20|base|natural|1045|128|17|
|S1h|B|r20|000|natural|1045|128|17|
|S1h|B|r20|001|natural|909|129|18|
|S1h|B|r20|011|natural|909|129|18|
|S1h|B|r20|100|natural|898|129|18|
|S1h|B|r21|001|natural|793|129|19|
|S1h|B|r21|011|natural|793|129|19|
|S1h|B|r21|101|natural|695|134|20|
|S1h|B|r21|110|natural|645|130|20|
|S1h|B|r21|111|natural|1055|129|18|
|S1h|A|r22|base|natural|1227|129|19|
|S1h|B|r22|100|natural|901|128|19|
|S1h|B|r22|111|natural|1027|128|19|
|S1h|B|r22|111|P0@1024|1027|129|19|
|S1h|B|r22|111|P1@1024|1027|130|20|
|S1h|B|r23|100|natural|711|128|20|
|S1h|B|r23|101|natural|1014|128|18|
|S1h|B|r23|111|natural|601|130|19|
|S1h|A|r24|base|natural|767|131|16|
|S1h|B|r24|000|natural|767|131|16|
|S1h|B|r24|001|natural|1047|130|19|
|S1h|B|r24|011|natural|962|130|19|
|S1h|B|r25|100|natural|1033|130|19|
|S1h|B|r25|100|P0@1024|1035|129|19|
|S1h|B|r25|100|P1@1024|1030|129|19|
|S1h|B|r25|111|natural|862|129|19|
|S1h|A|r26|base|natural|1101|129|19|
|S1h|B|r26|110|natural|935|130|19|
|S1h|B|r26|111|natural|861|129|19|
|S1h|A|r27|base|natural|1245|128|18|
|S1h|B|r27|011|natural|936|130|19|
|S1h|A|r28|base|natural|817|128|19|
|S1h|B|r28|000|natural|817|128|19|
|S1h|B|r28|100|natural|907|129|18|
|S1h|B|r28|101|natural|1034|129|19|
|S1h|B|r28|101|P0@1024|1033|129|19|
|S1h|B|r28|101|P1@1024|1031|129|20|
|S1h|B|r28|111|natural|953|130|19|
|S1h|A|r29|base|natural|1217|128|20|
|S1h|A|r30|base|natural|1131|130|22|
|S1h|B|r30|001|natural|577|129|19|
|S1h|B|r30|010|natural|805|128|19|
|S1h|B|r30|011|natural|943|128|19|
|S1h|A|r32|base|natural|1246|129|19|
|S1h|B|r32|100|natural|1032|129|18|
|S1h|B|r32|100|P0@1024|1029|128|17|
|S1h|B|r32|100|P1@1024|1029|129|17|
|S1h|B|r32|101|natural|960|128|17|
|S1g|A|r03|base|natural|638|130|20|
|S1g|A|r11|base|natural|945|131|19|
|S1g|A|r12|base|natural|945|131|19|
|S1g|A|r17|base|natural|1223|129|19|
|S1g|A|r18|base|natural|1235|129|19|
|S1g|A|r19|base|natural|752|128|19|
|S1g|B|r19|000|natural|752|128|19|
|S1g|B|r19|001|natural|1031|129|19|
|S1g|B|r19|001|P0@1024|1028|129|20|
|S1g|B|r19|001|P1@1024|1031|128|19|
|S1g|B|r19|011|natural|1031|129|19|
|S1g|B|r19|011|P0@1024|1028|129|20|
|S1g|B|r19|011|P1@1024|1031|128|19|
|S1g|B|r19|110|natural|983|130|18|
|S1g|A|r20|base|natural|1045|128|17|
|S1g|B|r20|000|natural|1045|128|17|
|S1g|B|r20|001|natural|909|129|18|
|S1g|B|r20|011|natural|909|129|18|
|S1g|B|r20|100|natural|898|129|18|
|S1g|B|r21|001|natural|793|129|19|
|S1g|B|r21|011|natural|793|129|19|
|S1g|B|r21|101|natural|695|134|20|
|S1g|B|r21|110|natural|645|130|20|
|S1g|B|r21|111|natural|1055|129|18|
|S1g|A|r22|base|natural|1227|129|19|
|S1g|B|r22|111|natural|1027|128|19|
|S1g|B|r22|111|P0@1024|1027|129|19|
|S1g|B|r22|111|P1@1024|1027|130|20|
|S1g|B|r23|100|natural|711|128|20|
|S1g|B|r23|101|natural|1014|128|18|
|S1g|B|r23|111|natural|601|130|19|
|S1g|A|r24|base|natural|767|131|16|
|S1g|B|r24|000|natural|767|131|16|
|S1g|B|r24|011|natural|1030|129|15|
|S1g|B|r24|011|P0@1024|1026|128|15|
|S1g|B|r24|011|P1@1024|1030|130|15|
|S1g|B|r24|100|natural|927|131|19|
|S1g|B|r25|111|natural|845|135|23|
|S1g|A|r26|base|natural|1101|129|19|
|S1g|B|r26|110|natural|1003|129|15|
|S1g|B|r26|111|natural|844|135|23|
|S1g|A|r27|base|natural|860|130|19|
|S1g|B|r27|000|natural|860|130|19|
|S1g|B|r27|001|natural|860|130|19|
|S1g|B|r27|011|natural|936|130|19|
|S1g|A|r28|base|natural|817|128|19|
|S1g|B|r28|000|natural|817|128|19|
|S1g|B|r28|100|natural|907|129|18|
|S1g|B|r28|101|natural|1034|129|19|
|S1g|B|r28|101|P0@1024|1033|129|19|
|S1g|B|r28|101|P1@1024|1034|129|20|
|S1g|B|r28|111|natural|1021|129|15|
|S1g|A|r29|base|natural|1217|128|20|
|S1g|A|r30|base|natural|1114|129|15|
|S1g|B|r30|001|natural|577|129|19|
|S1g|B|r30|010|natural|805|128|19|
|S1g|B|r30|011|natural|1022|129|18|
|S1g|A|r31|base|natural|1127|129|19|
|S1g|A|r32|base|natural|1246|129|19|
|S1g|B|r32|100|natural|1032|129|18|
|S1g|B|r32|100|P0@1024|1029|128|17|
|S1g|B|r32|100|P1@1024|1031|128|18|
|S1g|B|r32|101|natural|960|128|17|

## 复算与数据索引

在本目录按顺序运行 `python3 -B experiment.py` 和 `python3 -B verify.py`，启用断言。前者写回本轮实验输出与本页。后者不导入前者，用括号串、路径集合和独立测量核对，并对照第十一轮 S1b。参见[核验记录](verification.json)与[日志](run.log)。本地核验不能代替独立盲审，交审只发送[四文件盲包](AGY-blind.zip)。

[输入](inputs.json)与[用例](cases.csv)共享固定编号。[原始读数](readings.csv)保留前导零和缺测状态。[精简轨迹](trajectories_summary.json)中的 N_series、K_series 先 Base64 解码，再用 zlib 解压，每个字节一帧，从 t=0 开始。prefix_sha256 对每帧括号串加换行后串接，至首个重复帧或终止帧。[诊断](diagnostics.json)中的 curve 按 Δ 索引，每项依次为差异数、分母、端点外数、根签名偏离标志。D 的损伤曲线在精简轨迹中。判决和外部参照见[汇总](summary.json)。
