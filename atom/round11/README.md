# 《一个会记得的世界》上帝原子 · 第十一轮

四套候选共用 36 个基础态与 15 组八历史。下表直接按[预注册](DESIGN.md)的四项门槛生成。前两关分别检验单末梢起步、长程与止爆。后两关检验伤后身份和消融增量。

|候选|极简起步|长程与止爆|伤后真记忆|消融诚实|
|---|---|---|---|---|
|G2b|FAIL|PARTIAL|PASS|PASS|
|G4b|FAIL|PARTIAL|FAIL|FAIL|
|S1a|FAIL|FAIL|FAIL|FAIL|
|S1b|FAIL|PARTIAL|PARTIAL|PASS|

**S1b 在 36 条基础态和 120 条历史上均未越线，只有消融关通过。** 伤前可唯一辨认的历史较 G4b 增加 18 条（裸读）和 26 条（联合），伤后两路严格认回仍低于 G2b。S1a 在第一次读出前就失去了所有完整八元组。

S1a、S1b 共同改变选侧、重括号位更新、剪枝折回和签名，相较无标签规则增加了内部存储。两套双态之间只改变发芽条件。相同初始拓扑与每步两位输出可支持直接比较，不能把与 G4b 的全部差异归因于单独的折回操作。

## A　极简起步、自然演化与远端损伤

每档分母 36。未重复要求完成 2048 步且未见完整括号串重复，随机树分母 30，其中 m=12 分母 15。

|候选|步|爆炸|冻死|短周期|活折叠|未决|随机未重|m12未重|
|---|---|---|---|---|---|---|---|---|
|G2b|512|0|0|18|17|1|—|—|
|G2b|1024|0|0|18|17|1|—|—|
|G2b|2048|0|0|18|17|1|3|3|
|G4b|512|0|0|25|10|1|—|—|
|G4b|1024|0|0|25|10|1|—|—|
|G4b|2048|0|0|25|10|1|0|0|
|S1a|512|28|0|8|0|0|—|—|
|S1a|1024|28|0|8|0|0|—|—|
|S1a|2048|28|0|8|0|0|0|0|
|S1b|512|0|0|22|14|0|—|—|
|S1b|1024|0|0|22|14|0|—|—|
|S1b|2048|0|0|22|14|0|1|1|

G2b 未重复的是 r21、r22、r30。G4b 的十条活折叠全重复，其中八条周期 21。两套未决者均为 r29。S1a 的 28 条基础态在第 59–203 步越线，剩下八条全进周期 4。S1b 判活的 14 条中，4 条周期 69，9 条周期 169，仅 r27 完成 2048 步且未重复，低于基线 3 条，长程关只能 PARTIAL。所有在 512 判活的样本到 2048 仍判活。

|候选|种子|终止步|峰值N|终值N|初始K|最小K|最大K|终值K|周期|
|---|---|---|---|---|---|---|---|---|---|
|G2b|s00|2048|4|3|1|1|1|1|2|
|G2b|s01|2048|4|4|1|1|1|1|2|
|G2b|s02|2048|4|4|1|1|1|1|2|
|G2b|s03|2048|9|9|2|2|2|2|8|
|G2b|s04|2048|4|3|1|1|1|1|2|
|G2b|s05|2048|4|3|1|1|1|1|2|
|G4b|s00|2048|6|4|1|1|2|1|2|
|G4b|s01|2048|6|3|1|1|2|1|2|
|G4b|s02|2048|4|4|1|1|1|1|2|
|G4b|s03|2048|14|12|2|2|4|2|16|
|G4b|s04|2048|6|4|1|1|2|1|2|
|G4b|s05|2048|4|3|1|1|1|1|2|
|S1a|s00|2048|6|4|1|1|2|1|4|
|S1a|s01|2048|6|3|1|1|2|1|4|
|S1a|s02|2048|4|4|1|1|1|1|4|
|S1a|s03|81|129|129|2|2|6|6|越线|
|S1a|s04|2048|6|4|1|1|2|1|4|
|S1a|s05|2048|4|3|1|1|1|1|4|
|S1b|s00|2048|4|3|1|1|1|1|4|
|S1b|s01|2048|4|4|1|1|1|1|4|
|S1b|s02|2048|4|4|1|1|1|1|4|
|S1b|s03|2048|10|8|2|2|2|2|9|
|S1b|s04|2048|4|3|1|1|1|1|4|
|S1b|s05|2048|4|3|1|1|1|1|4|

五个单 K 种子在 G2b、G4b 中均进入周期 2，在 S1a、S1b 中均进入周期 4。S1a 的 s00、s01、s04 曾达两个末梢，最终只剩一个。S1b 的五条始终只有一个末梢。初态双末梢 s03 不参与极简关，它在 S1a 第 81 步达到 N=129，在 S1b 进入周期 9。

没有极简树在 384 判活。A 损伤表按 15 个 m=12 基础态列出。G2b 的 r31 扩散至 75%。G4b 的 r18 在 Δ256 局域但前两档无端点外差异，r26 扩散至 92.31%。S1a 的 15 条在施伤前均已越线。

**S1b 的 r27 同时满足未重复、活折叠和两档严格局域。** Δ64 差异 2/32，端点外 2。Δ128 差异 2/26，端点外 0，判死孤岛。Δ256 差异 4/45，端点外 4。全窗峰值 12.90%，根签名从未偏离。这只证明指定时点局域，未显示持续的端点外传播。r25 在 Δ256 扩散至 93.75%，r23 无合法损伤靶，r21、r26、r29 塌缩。9 条自愈中 6 条第一步就重合。

|候选|输入|Δ64|Δ128|Δ256|终点扩散|端点外|首重合Δ|
|---|---|---|---|---|---|---|---|
|G2b|r18|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r19|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r20|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r21|self_healed|self_healed|self_healed|0.00%|0|2|
|G2b|r22|self_healed|self_healed|self_healed|0.00%|0|2|
|G2b|r23|self_healed|self_healed|self_healed|0.00%|0|2|
|G2b|r24|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r25|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r26|self_healed|self_healed|self_healed|0.00%|0|4|
|G2b|r27|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r28|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r29|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r30|self_healed|self_healed|self_healed|0.00%|0|1|
|G2b|r31|chaotic_blender|chaotic_blender|chaotic_blender|75.00%|16|—|
|G2b|r32|self_healed|self_healed|self_healed|0.00%|0|2|
|G4b|r18|dead_island|dead_island|true_localized|8.70%|2|—|
|G4b|r19|collapsed|collapsed|collapsed|0.00%|0|1|
|G4b|r20|self_healed|self_healed|self_healed|0.00%|0|1|
|G4b|r21|collapsed|collapsed|collapsed|0.00%|0|1|
|G4b|r22|collapsed|collapsed|collapsed|0.00%|0|1|
|G4b|r23|collapsed|collapsed|collapsed|0.00%|0|1|
|G4b|r24|self_healed|self_healed|self_healed|0.00%|0|1|
|G4b|r25|self_healed|self_healed|self_healed|0.00%|0|1|
|G4b|r26|chaotic_blender|chaotic_blender|chaotic_blender|92.31%|11|—|
|G4b|r27|self_healed|self_healed|self_healed|0.00%|0|1|
|G4b|r28|self_healed|self_healed|self_healed|0.00%|0|1|
|G4b|r29|self_healed|self_healed|self_healed|0.00%|0|1|
|G4b|r30|self_healed|self_healed|self_healed|0.00%|0|1|
|G4b|r31|self_healed|self_healed|self_healed|0.00%|0|1|
|G4b|r32|self_healed|self_healed|self_healed|0.00%|0|10|
|S1a|r18|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r19|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r20|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r21|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r22|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r23|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r24|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r25|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r26|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r27|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r28|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r29|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r30|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r31|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|S1a|r32|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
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

## 生灭动作核算

各轨迹从起点累计到终止帧，包括重复段。A、B 分开统计，运行时长不同。凋亡数按被删除的 K 计。本轮各套均无双子同亡。逐条见 diagnostics.json 的 edits。

|候选|队列|展开|吸收|发芽|凋亡|新父末梢|第一阶段ΔK|
|---|---|---|---|---|---|---|---|
|G2b|A|114903|114473|0|0|0|0|
|G2b|B|287609|285521|0|0|0|0|
|G4b|A|69209|69009|15362|15387|0|0|
|G4b|B|161285|160319|36889|37027|0|0|
|S1a|A|12086|8771|1723|1695|0|0|
|S1a|B|23546|10259|7184|7055|0|0|
|S1b|A|79821|79692|1950|1980|0|0|
|S1b|B|202123|201122|5432|5521|0|0|

**G4b 的 r28/110 是末梢平衡而规模失控的反例。** 从 N=12、K=5 起步，发芽和凋亡各 221 次，末梢峰值为 8，终值回到 5。但展开 1,851 次，吸收仅 1,734 次，分叉净增 117。第 762 步以 N=129 触线。

S1a 的 r09 同样出现末梢数平衡而分叉数失控。发芽、凋亡各 65 次，展开 130 次，吸收 8 次，从 N=6 在第 203 步达到 128。S1b 的 r27 从 N=12、K=5 长到 N=69、K=10，分叉峰值 73。B 分叉峰值为 76。有限窗口未触线不能证明长期有界。

## B　八历史读出与晚爆

N 是连续 32 步裸读，J 是两个探针各 16 步拼接。完整组与平均种数均按 N / J 排列，平均分母固定为 15。缺测组贡献零，C 阳性对数每组最多 28。

|候选|延迟|至1056自然爆炸|N完整|J完整|N种数|J种数|N平均log2|J平均log2|C阳性对|
|---|---|---|---|---|---|---|---|---|---|
|G2b|256|5|15|15|6.2|6.8|2.556|2.748|26.733|
|G2b|512|5|15|15|6.267|6.733|2.571|2.726|26.6|
|G2b|1024|5|12|12|4.933|5.467|2.022|2.199|21.4|
|G4b|256|1|15|15|4.867|5.6|2.226|2.459|24.867|
|G4b|512|1|15|15|4.933|5.4|2.239|2.407|24.467|
|G4b|1024|1|14|14|4.4|5.0|2.039|2.242|22.933|
|S1a|256|115|0|0|0.0|0.0|0.0|0.0|0.0|
|S1a|512|115|0|0|0.0|0.0|0.0|0.0|0.0|
|S1a|1024|115|0|0|0.0|0.0|0.0|0.0|0.0|
|S1b|256|0|15|15|5.8|6.4|2.465|2.644|26.133|
|S1b|512|0|15|15|5.8|6.533|2.465|2.683|26.333|
|S1b|1024|0|15|15|5.733|6.4|2.45|2.644|26.067|

15 组内各自八个输入均不同。G2b 的 r23/001、r23/011、r24/110 在 994 步达到 128，r32/110、r32/111 在 997 步达到 129。S1a 在第 40–190 步越线 115 条，仅 r18/100、r18/101、r31/100、r31/110、r31/111 完成。G2b、S1b 各有 19 条历史至 1056 未重复，G4b 和 S1a 均为零。

## C　伤后身份与输出保真

每路 120 条，在 384 损伤，512 起读。原串不变按与本人未伤读数完全相同计，严格认回必须在八个候选中唯一最近。分摊为并列最近时均分。无有效读数者按固定分母得零，不能据此断言发生了失忆。

|候选|通道|有效|原串不变|伤前可认|严格认回|严格率|分摊率|伤后种数|达75%|
|---|---|---|---|---|---|---|---|---|---|
|G2b|N|120|118|77|75|62.50%|76.67%|6.267|否|
|G2b|J|120|118|83|82|68.33%|83.33%|6.733|否|
|G4b|N|120|119|48|47|39.17%|60.83%|4.933|否|
|G4b|J|120|119|52|52|43.33%|67.08%|5.467|否|
|S1a|N|5|5|0|0|0.00%|0.00%|0.0|否|
|S1a|J|5|5|0|0|0.00%|0.00%|0.0|否|
|S1b|N|118|105|66|60|50.00%|65.83%|5.333|否|
|S1b|J|118|109|78|73|60.83%|75.83%|6.067|否|

S1b 两路的 512 伤前种数均值为 5.80、6.53，伤后为 5.33、6.07，分别保住 80/87 和 91/98。严格认回 N 为 60 条，离 72 条门槛差 12 条，J 为 73 条。两路都低于理想线 90 条。G4b 两路各有 119 条原串不变，S1b 下降至 105、109 条。两路严格命中都有改善，但不能据此称输出更抗损。

S1b 的 r23/000、r23/010 无合法靶，伤后仅 14 组完整。r29 的单探针 P1 在伤前和伤后均只有一种输出，没有自愈成员。三套具备完整组的规则均未检测到全组失忆式自愈或新增单串坍缩。S1a 只有五条可比原串，均未改变，但同组八条未伤参考不齐，严格命中按预注册计零，失忆式自愈无法检验。

S1b 在 C 中有 11 条扩散过半，分别是 r18/011、r19/110、r20/101、r20/111、r23/101、r24/000、r24/011、r24/110、r25/000、r32/010、r32/011。r23/111 是唯一严格局域的伤后历史。A 与 C 的损伤对象和同深平局规则不同。

以下按伤后类别列出严格命中条数。分层明细见 diagnostics.json 的 followup。

|候选|Δ128分类|条数|N严格|J严格|N原串不变|J原串不变|
|---|---|---|---|---|---|---|
|G2b|self_healed_128|108|75|76|108|108|
|G2b|collapsed_128|10|0|5|10|10|
|G2b|chaotic_blender_128|2|0|1|0|0|
|G4b|dead_island_128|1|0|0|1|1|
|G4b|self_healed_128|76|40|44|76|76|
|G4b|collapsed_128|33|6|7|33|33|
|G4b|chaotic_blender_128|10|1|1|9|9|
|S1a|exploded_before_damage|115|0|0|0|0|
|S1a|self_healed_128|1|0|0|1|1|
|S1a|chaotic_blender_128|1|0|0|1|1|
|S1a|collapsed_128|3|0|0|3|3|
|S1b|self_healed_128|69|45|49|69|69|
|S1b|chaotic_blender_128|11|3|4|0|3|
|S1b|collapsed_128|35|9|17|34|35|
|S1b|intermediate_128|1|1|1|0|0|
|S1b|no_target|2|0|0|0|0|
|S1b|true_localized_128|1|1|1|1|1|
|S1b|dead_island_128|1|1|1|1|1|

仅引用[第七轮冻结数据](../round7/summary.json)。Rule 110 长 64 的 N、J 严格命中为 43、38 条，长 128 为 50、55 条，分母均为 120。没有重跑元胞自动机或同场计分。

按上述冻结数据，G4b 两路均高于长 64 的参考数，均低于长 128。

S1b 的严格认回高于两档冻结参照，仍低于本轮 G2b 的 75、82 条。

## D　消融比较

各项按 main / freeze_inner / no_growth 次序列出，分母 15。局域项要求 512 判活且 Δ=64 严格局域。任一项比两个对照的较高值多至少 2 例才通过。

|候选|探针C阳性|活折叠|活且局域|最大领先|
|---|---|---|---|---|
|G2b|11 / 1 / 13|14 / 0 / 10|0 / 0 / 0|4|
|G4b|8 / 1 / 13|9 / 0 / 10|0 / 0 / 0|0|
|S1a|0 / 1 / 11|0 / 0 / 0|0 / 0 / 0|0|
|S1b|11 / 1 / 11|11 / 0 / 0|1 / 0 / 0|11|

G2b 和 S1b 的通过依据都是活折叠数。S1b 探针 C 命中与 no_growth 打平，活且局域仅多 1 条，均不足以独立过关。G4b 在探针与活折叠两项均输给 no_growth。S1a 主规则没有完整探针对，缺测不能解释成实测 C=0。

## 全部触线记录

A 和 B 独立列账，H000 与同源基础态可能重复计入两个队列。

|候选|队列|输入|历史|路径|绝对步|N|K|
|---|---|---|---|---|---|---|---|
|G2b|B|r23|001|natural|994|128|4|
|G2b|B|r23|011|natural|994|128|4|
|G2b|B|r24|110|natural|994|128|4|
|G2b|B|r32|110|natural|997|129|5|
|G2b|B|r32|111|natural|997|129|5|
|G4b|B|r28|110|natural|762|129|5|
|S1a|A|s03|base|natural|81|129|6|
|S1a|A|r03|base|natural|62|128|4|
|S1a|A|r04|base|natural|59|128|7|
|S1a|A|r06|base|natural|184|128|2|
|S1a|A|r07|base|natural|92|129|5|
|S1a|A|r08|base|natural|92|129|5|
|S1a|A|r09|base|natural|203|128|2|
|S1a|A|r10|base|natural|71|128|7|
|S1a|A|r11|base|natural|106|128|4|
|S1a|A|r12|base|natural|106|128|4|
|S1a|A|r13|base|natural|99|128|3|
|S1a|A|r16|base|natural|74|129|5|
|S1a|A|r17|base|natural|200|128|2|
|S1a|A|r18|base|natural|117|128|4|
|S1a|B|r18|000|natural|117|128|4|
|S1a|B|r18|001|natural|71|130|6|
|S1a|B|r18|010|natural|68|128|11|
|S1a|B|r18|011|natural|61|130|10|
|S1a|B|r18|110|natural|87|131|8|
|S1a|B|r18|111|natural|96|128|5|
|S1a|A|r19|base|natural|66|129|5|
|S1a|B|r19|000|natural|66|129|5|
|S1a|B|r19|001|natural|93|129|6|
|S1a|B|r19|010|natural|81|129|6|
|S1a|B|r19|011|natural|106|129|5|
|S1a|B|r19|100|natural|104|130|7|
|S1a|B|r19|101|natural|98|128|5|
|S1a|B|r19|110|natural|138|128|4|
|S1a|B|r19|111|natural|76|129|7|
|S1a|A|r20|base|natural|69|128|5|
|S1a|B|r20|000|natural|69|128|5|
|S1a|B|r20|001|natural|130|129|5|
|S1a|B|r20|010|natural|76|128|6|
|S1a|B|r20|011|natural|119|130|6|
|S1a|B|r20|100|natural|81|129|6|
|S1a|B|r20|101|natural|74|128|6|
|S1a|B|r20|110|natural|64|128|8|
|S1a|B|r20|111|natural|61|128|6|
|S1a|A|r21|base|natural|178|129|4|
|S1a|B|r21|000|natural|178|129|4|
|S1a|B|r21|001|natural|58|128|5|
|S1a|B|r21|010|natural|93|129|4|
|S1a|B|r21|011|natural|58|129|5|
|S1a|B|r21|100|natural|67|129|9|
|S1a|B|r21|101|natural|58|128|6|
|S1a|B|r21|110|natural|65|128|7|
|S1a|B|r21|111|natural|57|129|8|
|S1a|A|r22|base|natural|88|128|4|
|S1a|B|r22|000|natural|88|128|4|
|S1a|B|r22|001|natural|88|128|4|
|S1a|B|r22|010|natural|103|128|4|
|S1a|B|r22|011|natural|103|128|4|
|S1a|B|r22|100|natural|64|128|6|
|S1a|B|r22|101|natural|60|129|6|
|S1a|B|r22|110|natural|105|129|6|
|S1a|B|r22|111|natural|97|128|7|
|S1a|A|r23|base|natural|121|128|3|
|S1a|B|r23|000|natural|121|128|3|
|S1a|B|r23|001|natural|73|129|5|
|S1a|B|r23|010|natural|128|129|4|
|S1a|B|r23|011|natural|72|128|6|
|S1a|B|r23|100|natural|42|132|13|
|S1a|B|r23|101|natural|43|128|8|
|S1a|B|r23|110|natural|55|131|11|
|S1a|B|r23|111|natural|40|129|10|
|S1a|A|r24|base|natural|66|130|8|
|S1a|B|r24|000|natural|66|130|8|
|S1a|B|r24|001|natural|66|128|5|
|S1a|B|r24|010|natural|94|128|4|
|S1a|B|r24|011|natural|99|128|4|
|S1a|B|r24|100|natural|93|128|4|
|S1a|B|r24|101|natural|82|130|6|
|S1a|B|r24|110|natural|70|128|7|
|S1a|B|r24|111|natural|116|128|4|
|S1a|A|r25|base|natural|70|128|6|
|S1a|B|r25|000|natural|70|128|6|
|S1a|B|r25|001|natural|55|130|7|
|S1a|B|r25|010|natural|125|128|4|
|S1a|B|r25|011|natural|96|128|3|
|S1a|B|r25|100|natural|93|128|6|
|S1a|B|r25|101|natural|79|129|7|
|S1a|B|r25|110|natural|73|128|11|
|S1a|B|r25|111|natural|62|128|7|
|S1a|A|r26|base|natural|72|130|6|
|S1a|B|r26|000|natural|72|130|6|
|S1a|B|r26|001|natural|72|130|6|
|S1a|B|r26|010|natural|99|129|4|
|S1a|B|r26|011|natural|99|129|4|
|S1a|B|r26|100|natural|91|128|3|
|S1a|B|r26|101|natural|98|128|4|
|S1a|B|r26|110|natural|93|128|4|
|S1a|B|r26|111|natural|100|128|3|
|S1a|A|r27|base|natural|59|129|6|
|S1a|B|r27|000|natural|59|129|6|
|S1a|B|r27|001|natural|94|129|6|
|S1a|B|r27|010|natural|46|131|9|
|S1a|B|r27|011|natural|51|128|8|
|S1a|B|r27|100|natural|87|128|5|
|S1a|B|r27|101|natural|94|128|5|
|S1a|B|r27|110|natural|172|129|5|
|S1a|B|r27|111|natural|171|128|5|
|S1a|A|r28|base|natural|64|128|6|
|S1a|B|r28|000|natural|64|128|6|
|S1a|B|r28|001|natural|63|129|7|
|S1a|B|r28|010|natural|102|129|4|
|S1a|B|r28|011|natural|93|129|6|
|S1a|B|r28|100|natural|74|129|5|
|S1a|B|r28|101|natural|74|129|5|
|S1a|B|r28|110|natural|76|129|5|
|S1a|B|r28|111|natural|94|128|4|
|S1a|A|r29|base|natural|91|129|4|
|S1a|B|r29|000|natural|91|129|4|
|S1a|B|r29|001|natural|178|129|3|
|S1a|B|r29|010|natural|175|129|4|
|S1a|B|r29|011|natural|175|129|4|
|S1a|B|r29|100|natural|91|129|4|
|S1a|B|r29|101|natural|178|129|3|
|S1a|B|r29|110|natural|175|129|4|
|S1a|B|r29|111|natural|175|129|4|
|S1a|A|r30|base|natural|89|128|5|
|S1a|B|r30|000|natural|89|128|5|
|S1a|B|r30|001|natural|44|129|10|
|S1a|B|r30|010|natural|96|128|8|
|S1a|B|r30|011|natural|79|128|9|
|S1a|B|r30|100|natural|97|129|6|
|S1a|B|r30|101|natural|96|129|5|
|S1a|B|r30|110|natural|97|129|5|
|S1a|B|r30|111|natural|96|129|4|
|S1a|A|r31|base|natural|110|129|4|
|S1a|B|r31|000|natural|110|129|4|
|S1a|B|r31|001|natural|127|128|3|
|S1a|B|r31|010|natural|115|129|4|
|S1a|B|r31|011|natural|74|129|5|
|S1a|B|r31|101|natural|190|128|3|
|S1a|A|r32|base|natural|79|130|6|
|S1a|B|r32|000|natural|79|130|6|
|S1a|B|r32|001|natural|71|130|6|
|S1a|B|r32|010|natural|59|128|9|
|S1a|B|r32|011|natural|59|128|9|
|S1a|B|r32|100|natural|60|130|9|
|S1a|B|r32|101|natural|75|128|8|
|S1a|B|r32|110|natural|110|128|5|
|S1a|B|r32|111|natural|110|128|5|

## 复算与数据索引

在本目录按顺序运行 `python3 -B experiment.py` 和 `python3 -B verify.py`，启用断言。前者写回本轮实验输出与本页。后者不导入前者，用括号串、路径集合和独立测量核对，并对照第十轮 G2b、G4b。参见[核验记录](verification.json)与[日志](run.log)。本地核验不能代替独立盲审，交审只发送[四文件盲包](AGY-blind.zip)。

[输入](inputs.json)与[用例](cases.csv)共享固定编号。[原始读数](readings.csv)保留前导零和缺测状态。[精简轨迹](trajectories_summary.json)中的 N_series、K_series 先 Base64 解码，再用 zlib 解压，每个字节一帧，从 t=0 开始。prefix_sha256 对每帧括号串加换行后串接，至首个重复帧或终止帧。[诊断](diagnostics.json)中的 curve 按 Δ 索引，每项依次为差异数、分母、端点外数、根签名偏离标志。D 的损伤曲线在精简轨迹中。判决和外部参照见[汇总](summary.json)。
