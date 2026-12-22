# 《一个会记得的世界》上帝原子 · 第十轮

四套候选共用 36 个基础态与 15 组八历史。下表直接按[预注册](DESIGN.md)的四项门槛生成。前两关分别检验单末梢起步、长程与止爆。后两关检验伤后身份和消融增量。

|候选|极简起步|长程与止爆|伤后真记忆|消融诚实|
|---|---|---|---|---|
|G2b|FAIL|PARTIAL|PASS|PASS|
|G4a|FAIL|FAIL|FAIL|FAIL|
|G4b|FAIL|PARTIAL|FAIL|FAIL|
|G4c|PARTIAL|FAIL|FAIL|FAIL|

**三套新规则都未通过伤后记忆关或消融关。** G4b 把 B 的自然越线从 5 条降到 1 条，但所有完成的历史都出现精确重复。伤后保留原串的 119 条里，多条原本就共用输出，严格认回只有裸读 47 条、联合 52 条。

## A　极简起步、自然演化与远端损伤

每档分母 36。未重复要求完成 2048 步且未见完整括号串重复，随机树分母 30，其中 m=12 分母 15。

|候选|步|爆炸|冻死|短周期|活折叠|未决|随机未重|m12未重|
|---|---|---|---|---|---|---|---|---|
|G2b|512|0|0|18|17|1|—|—|
|G2b|1024|0|0|18|17|1|—|—|
|G2b|2048|0|0|18|17|1|3|3|
|G4a|512|33|0|3|0|0|—|—|
|G4a|1024|33|0|3|0|0|—|—|
|G4a|2048|33|0|3|0|0|0|0|
|G4b|512|0|0|25|10|1|—|—|
|G4b|1024|0|0|25|10|1|—|—|
|G4b|2048|0|0|25|10|1|0|0|
|G4c|512|25|1|10|0|0|—|—|
|G4c|1024|25|1|10|0|0|—|—|
|G4c|2048|25|1|10|0|0|0|0|

G2b 的 r21、r22、r30 到 2048 仍未重复。G4b 的十条活折叠中八条为周期 21，r18 为 126、r28 为 33。两套的未决者均为 r29。512 判活者在 2048 仍判活，不能据此断言永不重复。G4a 在第 33–127 步越线 33 条，G4c 在第 82–139 步越线 25 条。

|候选|种子|终止步|峰值N|终值N|初始K|最小K|最大K|终值K|周期|
|---|---|---|---|---|---|---|---|---|---|
|G2b|s00|2048|4|3|1|1|1|1|2|
|G2b|s01|2048|4|4|1|1|1|1|2|
|G2b|s02|2048|4|4|1|1|1|1|2|
|G2b|s03|2048|9|9|2|2|2|2|8|
|G2b|s04|2048|4|3|1|1|1|1|2|
|G2b|s05|2048|4|3|1|1|1|1|2|
|G4a|s00|127|128|128|1|1|32|32|越线|
|G4a|s01|126|128|128|1|1|32|32|越线|
|G4a|s02|2048|4|4|1|1|1|1|2|
|G4a|s03|69|128|128|2|2|31|31|越线|
|G4a|s04|125|128|128|1|1|32|32|越线|
|G4a|s05|2048|4|3|1|1|1|1|2|
|G4b|s00|2048|6|4|1|1|2|1|2|
|G4b|s01|2048|6|3|1|1|2|1|2|
|G4b|s02|2048|4|4|1|1|1|1|2|
|G4b|s03|2048|14|12|2|2|4|2|16|
|G4b|s04|2048|6|4|1|1|2|1|2|
|G4b|s05|2048|4|3|1|1|1|1|2|
|G4c|s00|2048|4|3|1|1|2|1|3|
|G4c|s01|2048|4|3|1|1|2|2|3|
|G4c|s02|2048|4|4|1|1|1|1|1|
|G4c|s03|2048|4|3|2|1|2|1|3|
|G4c|s04|2048|9|8|1|1|3|2|9|
|G4c|s05|2048|4|4|1|1|2|1|3|

s03 有两个初始末梢，排除在极简关外。G2b、G4b 的单 K 种子全进周期 2。G4b 的 s00、s01、s04 曾到两个 K，最后只剩一个。G4a 的这三条在 32 个 K 时触线，s03 也越线。只有 s02、s05、r14 完成，均为周期 2。G4c 的 s04 达到峰值 3、终值 2，但周期 9，s02 完全冻死。

极简种子在 384 无判活者。各候选损伤表均含全部 15 个 m=12 基础态，缺测不补样。G2b 的 r31 扩散 75%。G4a 全部在施伤前越线。G4c 仅 r25 可施伤，受损后在 Δ112 越线，后续扩散率留空。

G4b 的 r18 在 Δ64 和 Δ128 均无端点外影响，到 Δ256 才按该时点命中严格局域，差异 2/23，端点外 2。Δ16 也有端点外影响。全窗峰值 14.29%，根签名从未偏离，受损和原树均为周期 126。此例不能证明持续向表面传递损伤。r26 则扩散至 92.31%。另有 4 条塌缩、9 条自愈，其中 8 条在第一步即重合。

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
|G4a|r18|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r19|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r20|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r21|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r22|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r23|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r24|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r25|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r26|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r27|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r28|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r29|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r30|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r31|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4a|r32|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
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
|G4c|r18|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r19|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r20|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r21|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r22|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r23|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r24|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r25|chaotic_blender|chaotic_blender|chaotic_blender|—|—|—|
|G4c|r26|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r27|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r28|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r29|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r30|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r31|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G4c|r32|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|

## 生灭动作核算

各轨迹从起点累计到终止帧，包括重复段。A、B 分开统计，运行时长不同。凋亡数按被删除的 K 计。G4a 双子同时凋亡时，父节点新成为 K。逐条见 diagnostics.json 的 edits。

|候选|队列|展开|吸收|发芽|凋亡|新父末梢|第一阶段ΔK|
|---|---|---|---|---|---|---|---|
|G2b|A|114903|114473|0|0|0|0|
|G2b|B|287609|285521|0|0|0|0|
|G4a|A|6571|3499|1015|93|4|0|
|G4a|B|13422|2607|3566|425|21|0|
|G4b|A|69209|69009|15362|15387|0|0|
|G4b|B|161285|160319|36889|37027|0|0|
|G4c|A|27262|17411|0|6828|0|7465|
|G4c|B|68012|41737|0|12702|0|15603|

G4a 的 s00 在 127 步内展开 96 次、发芽 31 次，吸收和凋亡均为零。G4c 虽关闭发芽，B 的第一阶段仍净增 15,603 个末梢，超过凋亡的 12,702 个。各轨迹终止时间不同，合计不能当成速率。

**G4b 的 r28/110 是末梢平衡而规模失控的反例。** 从 N=12、K=5 起步，发芽和凋亡各 221 次，末梢峰值为 8，终值回到 5。但展开 1,851 次，吸收仅 1,734 次，分叉净增 117。第 762 步以 N=129 触线。

## B　八历史读出与晚爆

N 是连续 32 步裸读，J 是两个探针各 16 步拼接。完整组与平均种数均按 N / J 排列，平均分母固定为 15。缺测组贡献零，C 阳性对数每组最多 28。

|候选|延迟|至1056自然爆炸|N完整|J完整|N种数|J种数|N平均log2|J平均log2|C阳性对|
|---|---|---|---|---|---|---|---|---|---|
|G2b|256|5|15|15|6.2|6.8|2.556|2.748|26.733|
|G2b|512|5|15|15|6.267|6.733|2.571|2.726|26.6|
|G2b|1024|5|12|12|4.933|5.467|2.022|2.199|21.4|
|G4a|256|119|0|0|0.0|0.0|0.0|0.0|0.0|
|G4a|512|119|0|0|0.0|0.0|0.0|0.0|0.0|
|G4a|1024|119|0|0|0.0|0.0|0.0|0.0|0.0|
|G4b|256|1|15|15|4.867|5.6|2.226|2.459|24.867|
|G4b|512|1|15|15|4.933|5.4|2.239|2.407|24.467|
|G4b|1024|1|14|14|4.4|5.0|2.039|2.242|22.933|
|G4c|256|115|0|0|0.0|0.0|0.0|0.0|0.0|
|G4c|512|115|0|0|0.0|0.0|0.0|0.0|0.0|
|G4c|1024|115|0|0|0.0|0.0|0.0|0.0|0.0|

15 组各自的 8 条初态均不同。G2b 的 r23/001、r23/011、r24/110 在 994 步到达 128，r32/110、r32/111 在 997 步达到 129。G4b 的唯一越线早于上述五条。G4a 在第 27–126 步越线 119 条，G4c 在第 70–146 步越线 115 条，均无完整组可测。三个新候选到 1056 都没有完成且未重复的历史，G2b 有 19 条。

## C　伤后身份与输出保真

每路 120 条，在 384 损伤，512 起读。原串不变按与本人未伤读数完全相同计，严格认回必须在八个候选中唯一最近。分摊为并列最近时均分。无有效读数者按固定分母得零，不能据此断言发生了失忆。

|候选|通道|有效|原串不变|伤前可认|严格认回|严格率|分摊率|伤后种数|达75%|
|---|---|---|---|---|---|---|---|---|---|
|G2b|N|120|118|77|75|62.50%|76.67%|6.267|否|
|G2b|J|120|118|83|82|68.33%|83.33%|6.733|否|
|G4a|N|1|1|0|0|0.00%|0.00%|0.0|否|
|G4a|J|1|1|0|0|0.00%|0.00%|0.0|否|
|G4b|N|120|119|48|47|39.17%|60.83%|4.933|否|
|G4b|J|120|119|52|52|43.33%|67.08%|5.467|否|
|G4c|N|1|1|0|0|0.00%|0.00%|0.0|否|
|G4c|J|1|1|0|0|0.00%|0.00%|0.0|否|

G4b 的 N 和 J 在伤前分别仅有 48、52 条可唯一识别。唯一变串者为 r28/100，裸读距原串 11 位，最近者为 111，联合距原串 9 位，最近者为 110。两路严格率均低于 45%，即使均值达到 4 种并保住九成也判失败。G2b 变串者为 r25/111、r31/000。两套均未发现全组失忆式自愈、混合单串组或新增坍缩。

有效列只要求本人的未伤和伤后串齐全。G4a 的 r30/111 与 G4c 的 r28/111 各自是唯一有可比串的历史，伤后都塌缩。没有完整参考组，严格分按零计，失忆式自愈无法检验。G4c 另有 r25/110 和 r25/111 无靶，r25/000、r31/010 的受损副本在绝对步 496、493 越线。前者与 A 的 r25 为同源输入。

以下按伤后类别列出严格命中条数。分层明细见 diagnostics.json 的 followup。

|候选|Δ128分类|条数|N严格|J严格|N原串不变|J原串不变|
|---|---|---|---|---|---|---|
|G2b|self_healed_128|108|75|76|108|108|
|G2b|collapsed_128|10|0|5|10|10|
|G2b|chaotic_blender_128|2|0|1|0|0|
|G4a|exploded_before_damage|119|0|0|0|0|
|G4a|collapsed_128|1|0|0|1|1|
|G4b|dead_island_128|1|0|0|1|1|
|G4b|self_healed_128|76|40|44|76|76|
|G4b|collapsed_128|33|6|7|33|33|
|G4b|chaotic_blender_128|10|1|1|9|9|
|G4c|exploded_before_damage|115|0|0|0|0|
|G4c|chaotic_blender_128|2|0|0|0|0|
|G4c|no_target|2|0|0|0|0|
|G4c|collapsed_128|1|0|0|1|1|

仅引用[第七轮冻结数据](../round7/summary.json)。Rule 110 长 64 的 N、J 严格命中为 43、38 条，长 128 为 50、55 条，分母均为 120。没有重跑元胞自动机或同场计分。

按上述冻结数据，G4b 两路均高于长 64 的参考数，均低于长 128。

## D　消融比较

各项按 main / freeze_inner / no_growth 次序列出，分母 15。局域项要求 512 判活且 Δ=64 严格局域。任一项比两个对照的较高值多至少 2 例才通过。

|候选|探针C阳性|活折叠|活且局域|最大领先|
|---|---|---|---|---|
|G2b|11 / 1 / 13|14 / 0 / 10|0 / 0 / 0|4|
|G4a|0 / 1 / 13|0 / 0 / 10|0 / 0 / 0|0|
|G4b|8 / 1 / 13|9 / 0 / 10|0 / 0 / 0|0|
|G4c|0 / 8 / 14|0 / 0 / 15|0 / 0 / 0|0|

G2b 仅靠活折叠数过关。G4b 主规则的 C 阳性与活折叠分别比 no_growth 少 5、1 条。G4a、G4c 主规则均无完整探针对，不能把缺测归为实测 C=0。各套都没有同时判活且严格局域的 Δ64 样本。

## 全部触线记录

A 和 B 独立列账，H000 与同源基础态可能重复计入两个队列。

|候选|队列|输入|历史|路径|绝对步|N|K|
|---|---|---|---|---|---|---|---|
|G2b|B|r23|001|natural|994|128|4|
|G2b|B|r23|011|natural|994|128|4|
|G2b|B|r24|110|natural|994|128|4|
|G2b|B|r32|110|natural|997|129|5|
|G2b|B|r32|111|natural|997|129|5|
|G4a|A|s00|base|natural|127|128|32|
|G4a|A|s01|base|natural|126|128|32|
|G4a|A|s03|base|natural|69|128|31|
|G4a|A|s04|base|natural|125|128|32|
|G4a|A|r03|base|natural|68|128|31|
|G4a|A|r04|base|natural|41|129|31|
|G4a|A|r05|base|natural|53|128|31|
|G4a|A|r06|base|natural|69|128|31|
|G4a|A|r07|base|natural|67|128|32|
|G4a|A|r08|base|natural|67|128|32|
|G4a|A|r09|base|natural|34|132|30|
|G4a|A|r10|base|natural|76|128|31|
|G4a|A|r11|base|natural|63|129|31|
|G4a|A|r12|base|natural|63|129|31|
|G4a|A|r13|base|natural|64|128|31|
|G4a|A|r15|base|natural|77|128|31|
|G4a|A|r16|base|natural|39|132|31|
|G4a|A|r17|base|natural|68|128|31|
|G4a|A|r18|base|natural|62|130|31|
|G4a|B|r18|000|natural|62|130|31|
|G4a|B|r18|001|natural|52|130|32|
|G4a|B|r18|010|natural|32|128|29|
|G4a|B|r18|011|natural|27|133|31|
|G4a|B|r18|100|natural|114|128|32|
|G4a|B|r18|101|natural|119|129|32|
|G4a|B|r18|110|natural|43|128|31|
|G4a|B|r18|111|natural|43|130|31|
|G4a|A|r19|base|natural|38|132|32|
|G4a|B|r19|000|natural|38|132|32|
|G4a|B|r19|001|natural|37|131|31|
|G4a|B|r19|010|natural|48|128|31|
|G4a|B|r19|011|natural|36|128|30|
|G4a|B|r19|100|natural|62|129|32|
|G4a|B|r19|101|natural|31|133|31|
|G4a|B|r19|110|natural|66|129|32|
|G4a|B|r19|111|natural|33|128|29|
|G4a|A|r20|base|natural|35|131|31|
|G4a|B|r20|000|natural|35|131|31|
|G4a|B|r20|001|natural|35|129|31|
|G4a|B|r20|010|natural|42|128|31|
|G4a|B|r20|011|natural|56|129|31|
|G4a|B|r20|100|natural|47|129|31|
|G4a|B|r20|101|natural|42|128|31|
|G4a|B|r20|110|natural|46|132|31|
|G4a|B|r20|111|natural|39|129|31|
|G4a|A|r21|base|natural|60|129|32|
|G4a|B|r21|000|natural|60|129|32|
|G4a|B|r21|001|natural|42|129|30|
|G4a|B|r21|010|natural|69|128|32|
|G4a|B|r21|011|natural|31|131|31|
|G4a|B|r21|100|natural|42|128|31|
|G4a|B|r21|101|natural|51|131|30|
|G4a|B|r21|110|natural|40|129|31|
|G4a|B|r21|111|natural|58|129|30|
|G4a|A|r22|base|natural|42|129|30|
|G4a|B|r22|000|natural|42|129|30|
|G4a|B|r22|001|natural|55|128|32|
|G4a|B|r22|010|natural|44|131|32|
|G4a|B|r22|011|natural|38|130|31|
|G4a|B|r22|100|natural|37|128|30|
|G4a|B|r22|101|natural|68|128|31|
|G4a|B|r22|110|natural|61|131|31|
|G4a|B|r22|111|natural|59|129|32|
|G4a|A|r23|base|natural|60|130|32|
|G4a|B|r23|000|natural|60|130|32|
|G4a|B|r23|001|natural|31|129|30|
|G4a|B|r23|010|natural|41|130|31|
|G4a|B|r23|011|natural|43|132|31|
|G4a|B|r23|100|natural|28|128|31|
|G4a|B|r23|101|natural|37|129|31|
|G4a|B|r23|110|natural|35|131|31|
|G4a|B|r23|111|natural|37|128|31|
|G4a|A|r24|base|natural|62|128|32|
|G4a|B|r24|000|natural|62|128|32|
|G4a|B|r24|001|natural|74|128|31|
|G4a|B|r24|010|natural|60|128|31|
|G4a|B|r24|011|natural|68|128|32|
|G4a|B|r24|100|natural|69|128|32|
|G4a|B|r24|101|natural|67|129|32|
|G4a|B|r24|110|natural|44|131|32|
|G4a|B|r24|111|natural|39|130|31|
|G4a|A|r25|base|natural|38|130|30|
|G4a|B|r25|000|natural|38|130|30|
|G4a|B|r25|001|natural|33|131|31|
|G4a|B|r25|010|natural|55|130|32|
|G4a|B|r25|011|natural|54|131|31|
|G4a|B|r25|100|natural|58|130|32|
|G4a|B|r25|101|natural|33|129|30|
|G4a|B|r25|110|natural|52|128|30|
|G4a|B|r25|111|natural|69|128|32|
|G4a|A|r26|base|natural|61|130|31|
|G4a|B|r26|000|natural|61|130|31|
|G4a|B|r26|001|natural|61|130|31|
|G4a|B|r26|010|natural|73|128|32|
|G4a|B|r26|011|natural|73|128|32|
|G4a|B|r26|100|natural|31|132|30|
|G4a|B|r26|101|natural|33|129|29|
|G4a|B|r26|110|natural|49|131|32|
|G4a|B|r26|111|natural|38|132|32|
|G4a|A|r27|base|natural|36|131|30|
|G4a|B|r27|000|natural|36|131|30|
|G4a|B|r27|001|natural|35|131|32|
|G4a|B|r27|010|natural|33|128|29|
|G4a|B|r27|011|natural|41|131|32|
|G4a|B|r27|100|natural|62|129|32|
|G4a|B|r27|101|natural|62|129|32|
|G4a|B|r27|110|natural|70|128|31|
|G4a|B|r27|111|natural|61|128|31|
|G4a|A|r28|base|natural|40|129|32|
|G4a|B|r28|000|natural|40|129|32|
|G4a|B|r28|001|natural|47|128|30|
|G4a|B|r28|010|natural|40|129|32|
|G4a|B|r28|011|natural|47|128|30|
|G4a|B|r28|100|natural|31|132|30|
|G4a|B|r28|101|natural|37|131|31|
|G4a|B|r28|110|natural|44|130|31|
|G4a|B|r28|111|natural|33|129|31|
|G4a|A|r29|base|natural|59|129|33|
|G4a|B|r29|000|natural|59|129|33|
|G4a|B|r29|001|natural|61|128|32|
|G4a|B|r29|010|natural|117|128|31|
|G4a|B|r29|011|natural|119|128|32|
|G4a|B|r29|100|natural|59|129|33|
|G4a|B|r29|101|natural|61|128|32|
|G4a|B|r29|110|natural|117|128|31|
|G4a|B|r29|111|natural|119|128|32|
|G4a|A|r30|base|natural|66|128|32|
|G4a|B|r30|000|natural|66|128|32|
|G4a|B|r30|001|natural|78|128|31|
|G4a|B|r30|010|natural|31|130|29|
|G4a|B|r30|011|natural|38|130|30|
|G4a|B|r30|100|natural|118|128|32|
|G4a|B|r30|101|natural|126|128|32|
|G4a|B|r30|110|natural|117|128|32|
|G4a|A|r31|base|natural|58|130|32|
|G4a|B|r31|000|natural|58|130|32|
|G4a|B|r31|001|natural|39|132|31|
|G4a|B|r31|010|natural|69|128|31|
|G4a|B|r31|011|natural|61|128|31|
|G4a|B|r31|100|natural|48|128|32|
|G4a|B|r31|101|natural|35|129|29|
|G4a|B|r31|110|natural|35|130|29|
|G4a|B|r31|111|natural|48|131|32|
|G4a|A|r32|base|natural|33|132|32|
|G4a|B|r32|000|natural|33|132|32|
|G4a|B|r32|001|natural|34|129|31|
|G4a|B|r32|010|natural|29|128|31|
|G4a|B|r32|011|natural|29|128|31|
|G4a|B|r32|100|natural|50|128|31|
|G4a|B|r32|101|natural|52|128|30|
|G4a|B|r32|110|natural|61|130|31|
|G4a|B|r32|111|natural|61|130|31|
|G4b|B|r28|110|natural|762|129|5|
|G4c|A|r04|base|natural|112|133|33|
|G4c|A|r05|base|natural|114|128|27|
|G4c|A|r06|base|natural|102|133|30|
|G4c|A|r07|base|natural|103|128|27|
|G4c|A|r08|base|natural|103|128|27|
|G4c|A|r09|base|natural|116|128|27|
|G4c|A|r11|base|natural|126|133|33|
|G4c|A|r12|base|natural|126|133|33|
|G4c|A|r13|base|natural|108|128|27|
|G4c|A|r14|base|natural|116|128|27|
|G4c|A|r17|base|natural|114|128|27|
|G4c|A|r18|base|natural|97|134|29|
|G4c|B|r18|000|natural|97|134|29|
|G4c|B|r18|001|natural|94|128|27|
|G4c|B|r18|010|natural|100|129|30|
|G4c|B|r18|011|natural|79|142|34|
|G4c|B|r18|100|natural|98|128|27|
|G4c|B|r18|101|natural|101|128|27|
|G4c|B|r18|110|natural|120|130|30|
|G4c|B|r18|111|natural|120|130|30|
|G4c|A|r19|base|natural|124|133|33|
|G4c|B|r19|000|natural|124|133|33|
|G4c|B|r19|001|natural|146|133|33|
|G4c|B|r19|010|natural|124|133|33|
|G4c|B|r19|011|natural|146|133|33|
|G4c|B|r19|100|natural|110|128|27|
|G4c|B|r19|101|natural|104|128|27|
|G4c|B|r19|110|natural|110|128|27|
|G4c|B|r19|111|natural|104|128|27|
|G4c|A|r20|base|natural|95|131|29|
|G4c|B|r20|000|natural|95|131|29|
|G4c|B|r20|001|natural|75|134|31|
|G4c|B|r20|010|natural|95|131|29|
|G4c|B|r20|011|natural|75|134|31|
|G4c|B|r20|100|natural|91|128|27|
|G4c|B|r20|101|natural|144|128|33|
|G4c|B|r20|110|natural|91|128|27|
|G4c|B|r20|111|natural|124|128|27|
|G4c|A|r21|base|natural|113|128|27|
|G4c|B|r21|000|natural|113|128|27|
|G4c|B|r21|001|natural|140|133|33|
|G4c|B|r21|010|natural|113|128|27|
|G4c|B|r21|011|natural|115|128|27|
|G4c|B|r21|100|natural|88|134|31|
|G4c|B|r21|101|natural|138|129|27|
|G4c|B|r21|110|natural|88|134|31|
|G4c|B|r21|111|natural|138|129|27|
|G4c|A|r22|base|natural|128|133|33|
|G4c|B|r22|000|natural|128|133|33|
|G4c|B|r22|001|natural|101|128|27|
|G4c|B|r22|010|natural|128|133|33|
|G4c|B|r22|011|natural|101|128|27|
|G4c|B|r22|100|natural|128|133|33|
|G4c|B|r22|101|natural|121|128|33|
|G4c|B|r22|110|natural|128|133|33|
|G4c|B|r22|111|natural|124|134|31|
|G4c|A|r23|base|natural|100|133|30|
|G4c|B|r23|000|natural|100|133|30|
|G4c|B|r23|001|natural|140|128|33|
|G4c|B|r23|010|natural|100|133|30|
|G4c|B|r23|011|natural|114|135|33|
|G4c|B|r23|100|natural|91|128|27|
|G4c|B|r23|101|natural|107|131|29|
|G4c|B|r23|110|natural|91|128|27|
|G4c|B|r23|111|natural|107|131|29|
|G4c|A|r24|base|natural|101|133|30|
|G4c|B|r24|000|natural|101|133|30|
|G4c|B|r24|001|natural|103|133|30|
|G4c|B|r24|010|natural|101|133|30|
|G4c|B|r24|011|natural|103|133|30|
|G4c|B|r24|100|natural|95|128|27|
|G4c|B|r24|101|natural|102|131|29|
|G4c|B|r24|110|natural|108|135|33|
|G4c|B|r24|111|natural|135|133|33|
|G4c|A|r25|base|damage|496|133|33|
|G4c|C|r25|000|damage|496|133|33|
|G4c|B|r25|001|natural|111|128|27|
|G4c|B|r25|010|natural|110|128|27|
|G4c|B|r25|011|natural|110|128|27|
|G4c|B|r25|100|natural|95|132|32|
|G4c|B|r25|101|natural|95|132|32|
|G4c|A|r26|base|natural|109|128|27|
|G4c|B|r26|000|natural|109|128|27|
|G4c|B|r26|001|natural|109|128|27|
|G4c|B|r26|010|natural|109|128|27|
|G4c|B|r26|011|natural|109|128|27|
|G4c|B|r26|100|natural|96|128|27|
|G4c|B|r26|101|natural|96|128|27|
|G4c|B|r26|110|natural|97|132|32|
|G4c|B|r26|111|natural|138|133|33|
|G4c|A|r27|base|natural|95|130|31|
|G4c|B|r27|000|natural|95|130|31|
|G4c|B|r27|001|natural|95|130|31|
|G4c|B|r27|010|natural|83|133|30|
|G4c|B|r27|011|natural|118|135|33|
|G4c|B|r27|100|natural|113|128|27|
|G4c|B|r27|101|natural|113|128|27|
|G4c|B|r27|110|natural|135|128|33|
|G4c|B|r27|111|natural|135|128|33|
|G4c|A|r28|base|natural|89|130|31|
|G4c|B|r28|000|natural|89|130|31|
|G4c|B|r28|001|natural|83|129|32|
|G4c|B|r28|010|natural|132|133|33|
|G4c|B|r28|011|natural|86|129|30|
|G4c|B|r28|100|natural|74|129|30|
|G4c|B|r28|101|natural|111|128|33|
|G4c|B|r28|110|natural|97|129|31|
|G4c|A|r29|base|natural|82|129|28|
|G4c|B|r29|000|natural|82|129|28|
|G4c|B|r29|001|natural|82|129|28|
|G4c|B|r29|010|natural|108|129|27|
|G4c|B|r29|011|natural|133|128|33|
|G4c|B|r29|100|natural|112|128|27|
|G4c|B|r29|101|natural|112|128|27|
|G4c|B|r29|110|natural|122|128|33|
|G4c|B|r29|111|natural|84|130|31|
|G4c|A|r30|base|natural|139|128|33|
|G4c|B|r30|000|natural|139|128|33|
|G4c|B|r30|001|natural|122|128|33|
|G4c|B|r30|010|natural|131|141|31|
|G4c|B|r30|011|natural|91|130|32|
|G4c|B|r30|100|natural|140|128|33|
|G4c|B|r30|101|natural|91|129|28|
|G4c|B|r30|110|natural|133|128|33|
|G4c|B|r30|111|natural|120|133|33|
|G4c|A|r31|base|natural|122|128|27|
|G4c|B|r31|000|natural|122|128|27|
|G4c|B|r31|001|natural|111|128|27|
|G4c|C|r31|010|damage|493|128|27|
|G4c|B|r31|011|natural|110|128|27|
|G4c|B|r31|100|natural|124|128|33|
|G4c|B|r31|101|natural|102|130|30|
|G4c|B|r31|110|natural|124|128|33|
|G4c|B|r31|111|natural|124|128|33|
|G4c|A|r32|base|natural|129|129|27|
|G4c|B|r32|000|natural|129|129|27|
|G4c|B|r32|001|natural|70|138|30|
|G4c|B|r32|010|natural|99|131|29|
|G4c|B|r32|011|natural|112|128|27|
|G4c|B|r32|100|natural|71|133|26|
|G4c|B|r32|101|natural|87|131|31|
|G4c|B|r32|110|natural|119|128|33|
|G4c|B|r32|111|natural|102|128|27|

## 复算与数据索引

在本目录按顺序运行 `python3 -B experiment.py` 和 `python3 -B verify.py`，启用断言。前者写回本轮实验输出与本页。后者不导入前者，用括号串、路径集合和独立测量核对，并对照第九轮 G2b。参见[核验记录](verification.json)与[日志](run.log)。本地核验不能代替独立盲审，交审只发送[四文件盲包](AGY-blind.zip)。

[输入](inputs.json)与[用例](cases.csv)共享固定编号。[原始读数](readings.csv)保留前导零和缺测状态。[精简轨迹](trajectories_summary.json)中的 N_series、K_series 先 Base64 解码，再用 zlib 解压，每个字节一帧，从 t=0 开始。prefix_sha256 对每帧括号串加换行后串接，至首个重复帧或终止帧。[诊断](diagnostics.json)中的 curve 按 Δ 索引，每项依次为差异数、分母、端点外数、根签名偏离标志。D 的损伤曲线在精简轨迹中。判决和外部参照见[汇总](summary.json)。
