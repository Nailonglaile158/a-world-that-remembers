# 《一个会记得的世界》上帝原子 · 第九轮

四套候选共用 36 个基础态与 15 组八历史。下表直接按[预注册](DESIGN.md)的四项门槛生成。前两关分别检验单末梢起步、长程与止爆。后两关检验伤后身份和消融增量。

|候选|极简起步|长程与止爆|伤后真记忆|消融诚实|
|---|---|---|---|---|
|G2b|FAIL|PARTIAL|PASS|PASS|
|G3a|PARTIAL|FAIL|FAIL|FAIL|
|G3b|FAIL|PARTIAL|FAIL|FAIL|
|G3c|FAIL|FAIL|FAIL|FAIL|

**没有候选四关全通。** G3b 是唯一在两个自然队列都零爆炸的候选。它的 7 条活折叠全部重复，伤后两路严格认回率都低于 45%。G3a 和 G3c 的大量历史在首次读出前越线，固定分母零分不能解释为测得零比特。

## A　极简起步、自然演化与远端损伤

每档分母 36。未重复要求完成 2048 步且未见完整括号串重复，随机树分母 30，其中 m=12 分母 15。

|候选|步|爆炸|冻死|短周期|活折叠|未决|随机未重|m12未重|
|---|---|---|---|---|---|---|---|---|
|G2b|512|0|0|18|17|1|—|—|
|G2b|1024|0|0|18|17|1|—|—|
|G2b|2048|0|0|18|17|1|3|3|
|G3a|512|15|0|21|0|0|—|—|
|G3a|1024|15|0|21|0|0|—|—|
|G3a|2048|15|0|21|0|0|0|0|
|G3b|512|0|1|27|7|1|—|—|
|G3b|1024|0|1|27|7|1|—|—|
|G3b|2048|0|1|27|7|1|0|0|
|G3c|512|33|0|3|0|0|—|—|
|G3c|1024|33|0|3|0|0|—|—|
|G3c|2048|33|0|3|0|0|0|0|

|候选|种子|终止步|峰值N|终值N|初始K|最小K|最大K|终值K|周期|
|---|---|---|---|---|---|---|---|---|---|
|G2b|s00|2048|4|3|1|1|1|1|2|
|G2b|s01|2048|4|4|1|1|1|1|2|
|G2b|s02|2048|4|4|1|1|1|1|2|
|G2b|s03|2048|9|9|2|2|2|2|8|
|G2b|s04|2048|4|3|1|1|1|1|2|
|G2b|s05|2048|4|3|1|1|1|1|2|
|G3a|s00|2048|4|3|1|1|2|1|3|
|G3a|s01|2048|4|3|1|1|2|2|3|
|G3a|s02|2048|5|3|1|1|2|1|3|
|G3a|s03|2048|4|3|2|1|2|1|3|
|G3a|s04|2048|9|8|1|1|3|2|9|
|G3a|s05|2048|4|4|1|1|2|1|3|
|G3b|s00|2048|3|3|1|1|1|1|2|
|G3b|s01|2048|3|2|1|1|1|1|2|
|G3b|s02|2048|3|3|1|1|1|1|2|
|G3b|s03|2048|3|3|2|2|2|2|1|
|G3b|s04|2048|3|3|1|1|1|1|2|
|G3b|s05|2048|3|2|1|1|1|1|2|
|G3c|s00|127|128|128|1|1|32|32|越线|
|G3c|s01|126|128|128|1|1|32|32|越线|
|G3c|s02|2048|4|4|1|1|1|1|2|
|G3c|s03|41|128|128|2|2|31|31|越线|
|G3c|s04|125|128|128|1|1|32|32|越线|
|G3c|s05|2048|4|3|1|1|1|1|2|

s03 初始已有两个 K。G2b、G3b 守恒 K，单 K 种子全进周期 2。G3a 只有 s04 达到末梢门槛，峰值 3、终值 2，但周期 9。G3c 的 s00、s01、s04 均在 K=32 时越线，s03 也越线，只有 s02、s05、r14 活到终点，均为周期 2。

G2b 未重复的只有 r21、r22、r30。G3b 有六条活折叠进入周期 179，另有 r30 周期 28。两套未决者均为 r29。512 判活者到 2048 无新增塌缩或越线。G3a 的 15 条基础态在第 50–181 步爆炸，G3c 的 33 条在第 25–127 步爆炸。

没有极简种子在 384 判活。15 个 m=12 基础态中，四套在三档均无严格局域。G2b 的 r31 最终扩散 75%。G3a 可施伤的 r28、r31 均扩散 100%。G3b 的 r30 恰为 50%，属于中间档。G3c 全部在施伤前越线。首重合含第一步直接消除的损伤。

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
|G3a|r18|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r19|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r20|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r21|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r22|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r23|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r24|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r25|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r26|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r27|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r28|chaotic_blender|chaotic_blender|chaotic_blender|100.00%|8|—|
|G3a|r29|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3a|r30|no_target|no_target|no_target|—|—|—|
|G3a|r31|chaotic_blender|chaotic_blender|chaotic_blender|100.00%|8|—|
|G3a|r32|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3b|r18|collapsed|collapsed|collapsed|0.00%|0|10|
|G3b|r19|self_healed|self_healed|self_healed|0.00%|0|1|
|G3b|r20|chaotic_blender|chaotic_blender|chaotic_blender|85.71%|10|—|
|G3b|r21|chaotic_blender|chaotic_blender|chaotic_blender|78.57%|9|—|
|G3b|r22|chaotic_blender|chaotic_blender|chaotic_blender|78.57%|9|—|
|G3b|r23|chaotic_blender|chaotic_blender|chaotic_blender|75.00%|8|—|
|G3b|r24|self_healed|self_healed|self_healed|0.00%|0|12|
|G3b|r25|chaotic_blender|collapsed|collapsed|0.00%|0|75|
|G3b|r26|no_target|no_target|no_target|—|—|—|
|G3b|r27|self_healed|self_healed|self_healed|0.00%|0|1|
|G3b|r28|self_healed|self_healed|self_healed|0.00%|0|6|
|G3b|r29|self_healed|self_healed|self_healed|0.00%|0|1|
|G3b|r30|chaotic_blender|chaotic_blender|intermediate|50.00%|5|—|
|G3b|r31|chaotic_blender|chaotic_blender|chaotic_blender|85.71%|10|—|
|G3b|r32|collapsed|collapsed|collapsed|0.00%|0|1|
|G3c|r18|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r19|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r20|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r21|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r22|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r23|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r24|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r25|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r26|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r27|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r28|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r29|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r30|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r31|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|
|G3c|r32|exploded_before_damage|exploded_before_damage|exploded_before_damage|—|—|—|

## B　八历史读出与晚爆

N 是连续 32 步裸读，J 是两个探针各 16 步拼接。完整组与平均种数均按 N / J 排列，平均分母固定为 15。缺测组贡献零，C 阳性对数每组最多 28。

|候选|延迟|至1056自然爆炸|N完整|J完整|N种数|J种数|N平均log2|J平均log2|C阳性对|
|---|---|---|---|---|---|---|---|---|---|
|G2b|256|5|15|15|6.2|6.8|2.556|2.748|26.733|
|G2b|512|5|15|15|6.267|6.733|2.571|2.726|26.6|
|G2b|1024|5|12|12|4.933|5.467|2.022|2.199|21.4|
|G3a|256|102|0|0|0.0|0.0|0.0|0.0|0.0|
|G3a|512|102|0|0|0.0|0.0|0.0|0.0|0.0|
|G3a|1024|102|0|0|0.0|0.0|0.0|0.0|0.0|
|G3b|256|0|15|15|5.333|6.533|2.339|2.68|26.4|
|G3b|512|0|15|15|5.333|6.4|2.339|2.648|26.267|
|G3b|1024|0|15|15|5.333|6.533|2.339|2.68|26.133|
|G3c|256|118|0|0|0.0|0.0|0.0|0.0|0.0|
|G3c|512|118|0|0|0.0|0.0|0.0|0.0|0.0|
|G3c|1024|118|0|0|0.0|0.0|0.0|0.0|0.0|

各组输入历史无重复。G2b 在 994 步有 r23/001、r23/011、r24/110 到达 128，在 997 步有 r32/110、r32/111 到达 129。G3a 在第 28–232 步越线 102 条，G3c 在第 25–114 步越线 118 条。两者剩余历史到 1056 全部重复，均无完整八元组。G3b 的 120 条也全部重复。所有越线按队列列在文末。

## C　伤后身份与输出保真

每路 120 条，在 384 损伤，512 起读。原串不变按与本人未伤读数完全相同计，严格认回必须在八个候选中唯一最近。分摊为并列最近时均分。无有效读数者按固定分母得零，不能据此断言发生了失忆。

|候选|通道|有效|原串不变|伤前可认|严格认回|严格率|分摊率|伤后种数|达75%|
|---|---|---|---|---|---|---|---|---|---|
|G2b|N|120|118|77|75|62.50%|76.67%|6.267|否|
|G2b|J|120|118|83|82|68.33%|83.33%|6.733|否|
|G3a|N|14|5|0|0|0.00%|0.00%|0.0|否|
|G3a|J|14|5|0|0|0.00%|0.00%|0.0|否|
|G3b|N|117|83|56|29|24.17%|40.83%|4.067|否|
|G3b|J|117|76|74|43|35.83%|52.01%|5.333|否|
|G3c|N|2|2|0|0|0.00%|0.00%|0.0|否|
|G3c|J|2|2|0|0|0.00%|0.00%|0.0|否|

有效列只要求本人的两串齐全。严格匹配还要求同组八条未伤参考齐全。G3a、G3c 可比较的原串分别有 14、2 条，整组匹配均缺测。G3b 有 3 条无损伤靶（r26/000、r26/001、r28/110），13 组伤后读出完整。按全部 15 组计，N、J 仅保住原均值的 76.25% 和 83.33%。

G2b 和 G3b 的完整组没有发现全组失忆式自愈、混合单串组或新增坍缩。其余两套没有完整组可检验。G2b 受伤后扩散过半的是 r25/111 与 r31/000。G3c 仅存的 r30/101、r30/111 都塌缩，原串相同不足以证明身份可认。

以下按伤后类别列出严格命中条数。分层明细见 diagnostics.json 的 followup。

|候选|Δ128分类|条数|N严格|J严格|N原串不变|J原串不变|
|---|---|---|---|---|---|---|
|G2b|self_healed_128|108|75|76|108|108|
|G2b|collapsed_128|10|0|5|10|10|
|G2b|chaotic_blender_128|2|0|1|0|0|
|G3a|exploded_before_damage|102|0|0|0|0|
|G3a|chaotic_blender_128|9|0|0|0|0|
|G3a|no_target|4|0|0|0|0|
|G3a|collapsed_128|5|0|0|5|5|
|G3b|collapsed_128|43|5|17|43|43|
|G3b|chaotic_blender_128|44|0|1|10|3|
|G3b|self_healed_128|30|24|25|30|30|
|G3b|no_target|3|0|0|0|0|
|G3c|exploded_before_damage|118|0|0|0|0|
|G3c|collapsed_128|2|0|0|2|2|

仅引用[第七轮冻结数据](../round7/summary.json)。Rule 110 长 64 的 N、J 严格命中为 43、38 条，长 128 为 50、55 条，分母均为 120。G3b 裸读低于两档，联合读高于长 64、低于长 128。没有重跑元胞自动机或同场计分。

## D　消融比较

各项按 main / freeze_inner / no_growth 次序列出，分母 15。局域项要求 512 判活且 Δ=64 严格局域。任一项比两个对照的较高值多至少 2 例才通过。

|候选|探针C阳性|活折叠|活且局域|最大领先|
|---|---|---|---|---|
|G2b|11 / 1 / 13|14 / 0 / 10|0 / 0 / 0|4|
|G3a|1 / 8 / 14|0 / 0 / 15|0 / 0 / 0|0|
|G3b|13 / 1 / 13|7 / 0 / 10|0 / 0 / 0|0|
|G3c|0 / 1 / 13|0 / 0 / 10|0 / 0 / 0|0|

只有 G2b 凭活折叠数过关，它的 C 命中输给 no_growth。G3b 与 no_growth 在 C 打平，活折叠少 3 条。G3a 只有 r30 两历史探针齐全，G3c 没有一对齐全。两者的低命中都受越线缺测影响。

## 全部触线记录

A 和 B 独立列账，H000 与同源基础态可能重复计入两个队列。探针、损伤、跳步和消融未新增越线。

|候选|队列|输入|历史|路径|绝对步|N|K|
|---|---|---|---|---|---|---|---|
|G2b|B|r23|001|natural|994|128|4|
|G2b|B|r23|011|natural|994|128|4|
|G2b|B|r24|110|natural|994|128|4|
|G2b|B|r32|110|natural|997|129|5|
|G2b|B|r32|111|natural|997|129|5|
|G3a|A|r10|base|natural|111|132|32|
|G3a|A|r11|base|natural|181|131|28|
|G3a|A|r12|base|natural|181|131|28|
|G3a|A|r18|base|natural|90|131|33|
|G3a|B|r18|000|natural|90|131|33|
|G3a|B|r18|001|natural|80|128|31|
|G3a|B|r18|010|natural|103|131|32|
|G3a|B|r18|011|natural|91|128|28|
|G3a|B|r18|100|natural|90|129|29|
|G3a|B|r18|101|natural|107|128|29|
|G3a|B|r18|110|natural|68|135|30|
|G3a|A|r19|base|natural|124|132|32|
|G3a|B|r19|000|natural|124|132|32|
|G3a|B|r19|001|natural|101|130|32|
|G3a|B|r19|010|natural|124|132|32|
|G3a|B|r19|011|natural|101|130|32|
|G3a|B|r19|100|natural|101|128|29|
|G3a|B|r19|101|natural|127|136|34|
|G3a|B|r19|110|natural|101|128|29|
|G3a|B|r19|111|natural|127|136|34|
|G3a|A|r20|base|natural|50|129|30|
|G3a|B|r20|000|natural|50|129|30|
|G3a|B|r20|010|natural|50|129|30|
|G3a|B|r20|100|natural|132|132|32|
|G3a|A|r21|base|natural|88|128|30|
|G3a|B|r21|000|natural|88|128|30|
|G3a|B|r21|001|natural|74|137|31|
|G3a|B|r21|010|natural|169|128|28|
|G3a|B|r21|011|natural|61|131|32|
|G3a|B|r21|100|natural|93|130|32|
|G3a|B|r21|101|natural|76|128|29|
|G3a|B|r21|110|natural|81|129|30|
|G3a|B|r21|111|natural|117|129|31|
|G3a|A|r22|base|natural|123|132|32|
|G3a|B|r22|000|natural|123|132|32|
|G3a|B|r22|001|natural|77|128|31|
|G3a|B|r22|010|natural|123|132|32|
|G3a|B|r22|011|natural|28|132|33|
|G3a|B|r22|100|natural|77|134|32|
|G3a|B|r22|101|natural|75|134|33|
|G3a|B|r22|110|natural|112|138|33|
|G3a|B|r22|111|natural|143|130|30|
|G3a|A|r23|base|natural|100|129|27|
|G3a|B|r23|000|natural|100|129|27|
|G3a|B|r23|001|natural|73|132|32|
|G3a|B|r23|010|natural|102|134|33|
|G3a|B|r23|011|natural|123|129|29|
|G3a|B|r23|100|natural|63|131|29|
|G3a|B|r23|101|natural|138|128|30|
|G3a|B|r23|110|natural|63|130|33|
|G3a|B|r23|111|natural|93|129|33|
|G3a|A|r24|base|natural|80|128|31|
|G3a|B|r24|000|natural|80|128|31|
|G3a|B|r24|001|natural|85|139|30|
|G3a|B|r24|010|natural|80|128|31|
|G3a|B|r24|011|natural|85|139|30|
|G3a|B|r24|100|natural|83|134|31|
|G3a|B|r24|101|natural|118|134|33|
|G3a|B|r24|110|natural|134|137|30|
|G3a|B|r24|111|natural|118|134|33|
|G3a|A|r25|base|natural|98|128|31|
|G3a|B|r25|000|natural|98|128|31|
|G3a|B|r25|001|natural|122|133|30|
|G3a|B|r25|010|natural|133|132|32|
|G3a|B|r25|011|natural|101|130|33|
|G3a|B|r25|100|natural|102|134|33|
|G3a|A|r26|base|natural|117|135|31|
|G3a|B|r26|000|natural|117|135|31|
|G3a|B|r26|001|natural|117|135|31|
|G3a|B|r26|010|natural|87|134|32|
|G3a|B|r26|100|natural|120|130|29|
|G3a|B|r26|101|natural|120|130|29|
|G3a|B|r26|110|natural|108|129|34|
|G3a|A|r27|base|natural|106|133|32|
|G3a|B|r27|000|natural|106|133|32|
|G3a|B|r27|001|natural|106|133|32|
|G3a|B|r27|010|natural|127|131|30|
|G3a|B|r27|011|natural|97|130|35|
|G3a|B|r27|100|natural|130|128|30|
|G3a|B|r27|101|natural|130|128|30|
|G3a|B|r27|110|natural|68|133|33|
|G3a|B|r27|111|natural|109|134|33|
|G3a|B|r28|001|natural|173|129|32|
|G3a|B|r28|010|natural|119|128|31|
|G3a|B|r28|011|natural|145|131|32|
|G3a|B|r28|100|natural|170|130|33|
|G3a|B|r28|101|natural|101|130|35|
|G3a|B|r28|110|natural|232|135|31|
|G3a|B|r28|111|natural|145|132|32|
|G3a|A|r29|base|natural|117|132|28|
|G3a|B|r29|000|natural|117|132|28|
|G3a|B|r29|001|natural|67|135|33|
|G3a|B|r29|010|natural|111|128|30|
|G3a|B|r29|011|natural|96|128|31|
|G3a|B|r29|100|natural|97|129|32|
|G3a|B|r29|101|natural|106|128|29|
|G3a|B|r29|110|natural|100|128|28|
|G3a|B|r30|010|natural|61|131|31|
|G3a|B|r30|011|natural|121|134|32|
|G3a|B|r30|100|natural|114|134|33|
|G3a|B|r30|101|natural|93|130|35|
|G3a|B|r30|110|natural|117|132|32|
|G3a|B|r31|001|natural|85|134|33|
|G3a|B|r31|010|natural|94|131|37|
|G3a|B|r31|011|natural|119|132|32|
|G3a|B|r31|100|natural|92|130|35|
|G3a|B|r31|101|natural|105|128|26|
|G3a|B|r31|110|natural|121|130|34|
|G3a|B|r31|111|natural|101|134|33|
|G3a|A|r32|base|natural|133|128|28|
|G3a|B|r32|000|natural|133|128|28|
|G3a|B|r32|001|natural|189|131|28|
|G3a|B|r32|010|natural|79|128|33|
|G3a|B|r32|100|natural|92|133|33|
|G3a|B|r32|101|natural|85|134|33|
|G3a|B|r32|110|natural|105|134|31|
|G3a|B|r32|111|natural|86|133|33|
|G3c|A|s00|base|natural|127|128|32|
|G3c|A|s01|base|natural|126|128|32|
|G3c|A|s03|base|natural|41|128|31|
|G3c|A|s04|base|natural|125|128|32|
|G3c|A|r03|base|natural|40|128|31|
|G3c|A|r04|base|natural|40|130|31|
|G3c|A|r05|base|natural|43|132|33|
|G3c|A|r06|base|natural|41|128|31|
|G3c|A|r07|base|natural|45|130|31|
|G3c|A|r08|base|natural|45|130|31|
|G3c|A|r09|base|natural|36|132|31|
|G3c|A|r10|base|natural|39|131|31|
|G3c|A|r11|base|natural|39|132|34|
|G3c|A|r12|base|natural|39|132|34|
|G3c|A|r13|base|natural|64|128|31|
|G3c|A|r15|base|natural|40|131|31|
|G3c|A|r16|base|natural|37|128|29|
|G3c|A|r17|base|natural|40|128|31|
|G3c|A|r18|base|natural|52|129|29|
|G3c|B|r18|000|natural|52|129|29|
|G3c|B|r18|001|natural|29|128|29|
|G3c|B|r18|010|natural|36|131|32|
|G3c|B|r18|011|natural|32|129|32|
|G3c|B|r18|100|natural|114|128|32|
|G3c|B|r18|101|natural|31|130|31|
|G3c|B|r18|110|natural|32|133|32|
|G3c|B|r18|111|natural|31|132|32|
|G3c|A|r19|base|natural|35|130|33|
|G3c|B|r19|000|natural|35|130|33|
|G3c|B|r19|001|natural|35|129|32|
|G3c|B|r19|010|natural|34|129|33|
|G3c|B|r19|011|natural|32|129|31|
|G3c|B|r19|100|natural|38|131|30|
|G3c|B|r19|101|natural|33|129|31|
|G3c|B|r19|110|natural|32|130|31|
|G3c|B|r19|111|natural|33|132|31|
|G3c|A|r20|base|natural|34|128|31|
|G3c|B|r20|000|natural|34|128|31|
|G3c|B|r20|001|natural|31|132|33|
|G3c|B|r20|010|natural|35|130|31|
|G3c|B|r20|011|natural|51|128|31|
|G3c|B|r20|100|natural|27|133|33|
|G3c|B|r20|101|natural|40|128|30|
|G3c|B|r20|110|natural|35|133|33|
|G3c|B|r20|111|natural|41|128|31|
|G3c|A|r21|base|natural|31|130|30|
|G3c|B|r21|000|natural|31|130|30|
|G3c|B|r21|001|natural|34|131|32|
|G3c|B|r21|010|natural|28|129|32|
|G3c|B|r21|011|natural|29|129|31|
|G3c|B|r21|100|natural|43|128|30|
|G3c|B|r21|101|natural|34|133|32|
|G3c|B|r21|110|natural|43|132|31|
|G3c|B|r21|111|natural|33|131|33|
|G3c|A|r22|base|natural|37|128|30|
|G3c|B|r22|000|natural|37|128|30|
|G3c|B|r22|001|natural|40|128|31|
|G3c|B|r22|010|natural|37|128|30|
|G3c|B|r22|011|natural|33|131|31|
|G3c|B|r22|100|natural|29|129|30|
|G3c|B|r22|101|natural|32|130|31|
|G3c|B|r22|110|natural|29|129|30|
|G3c|B|r22|111|natural|32|130|31|
|G3c|A|r23|base|natural|28|132|33|
|G3c|B|r23|000|natural|28|132|33|
|G3c|B|r23|001|natural|25|128|30|
|G3c|B|r23|010|natural|29|128|30|
|G3c|B|r23|011|natural|29|135|31|
|G3c|B|r23|100|natural|46|130|30|
|G3c|B|r23|101|natural|36|130|32|
|G3c|B|r23|110|natural|47|132|33|
|G3c|B|r23|111|natural|34|130|31|
|G3c|A|r24|base|natural|44|128|29|
|G3c|B|r24|000|natural|44|128|29|
|G3c|B|r24|001|natural|36|128|30|
|G3c|B|r24|010|natural|38|129|30|
|G3c|B|r24|011|natural|31|132|32|
|G3c|B|r24|100|natural|44|129|30|
|G3c|B|r24|101|natural|29|128|30|
|G3c|B|r24|110|natural|29|133|30|
|G3c|B|r24|111|natural|28|132|31|
|G3c|A|r25|base|natural|48|133|33|
|G3c|B|r25|000|natural|48|133|33|
|G3c|B|r25|001|natural|48|133|33|
|G3c|B|r25|010|natural|40|128|30|
|G3c|B|r25|011|natural|40|128|30|
|G3c|B|r25|100|natural|45|131|31|
|G3c|B|r25|101|natural|40|129|30|
|G3c|B|r25|110|natural|42|130|32|
|G3c|B|r25|111|natural|42|130|32|
|G3c|A|r26|base|natural|31|130|32|
|G3c|B|r26|000|natural|31|130|32|
|G3c|B|r26|001|natural|31|130|32|
|G3c|B|r26|010|natural|25|130|29|
|G3c|B|r26|011|natural|25|130|29|
|G3c|B|r26|100|natural|45|130|32|
|G3c|B|r26|101|natural|44|131|31|
|G3c|B|r26|110|natural|32|128|30|
|G3c|B|r26|111|natural|35|130|33|
|G3c|A|r27|base|natural|25|132|31|
|G3c|B|r27|000|natural|25|132|31|
|G3c|B|r27|001|natural|30|135|31|
|G3c|B|r27|010|natural|28|130|33|
|G3c|B|r27|011|natural|28|130|32|
|G3c|B|r27|100|natural|29|129|29|
|G3c|B|r27|101|natural|41|131|30|
|G3c|B|r27|110|natural|30|129|32|
|G3c|B|r27|111|natural|26|128|30|
|G3c|A|r28|base|natural|30|135|31|
|G3c|B|r28|000|natural|30|135|31|
|G3c|B|r28|001|natural|40|129|32|
|G3c|B|r28|010|natural|29|133|31|
|G3c|B|r28|011|natural|28|130|32|
|G3c|B|r28|100|natural|38|131|31|
|G3c|B|r28|101|natural|31|131|29|
|G3c|B|r28|110|natural|34|132|31|
|G3c|B|r28|111|natural|30|129|31|
|G3c|A|r29|base|natural|35|130|31|
|G3c|B|r29|000|natural|35|130|31|
|G3c|B|r29|001|natural|31|131|32|
|G3c|B|r29|010|natural|30|128|31|
|G3c|B|r29|011|natural|30|128|31|
|G3c|B|r29|100|natural|35|130|31|
|G3c|B|r29|101|natural|31|131|32|
|G3c|B|r29|110|natural|30|128|31|
|G3c|B|r29|111|natural|30|128|31|
|G3c|A|r30|base|natural|36|128|32|
|G3c|B|r30|000|natural|36|128|32|
|G3c|B|r30|001|natural|44|128|30|
|G3c|B|r30|010|natural|49|128|30|
|G3c|B|r30|011|natural|34|129|31|
|G3c|B|r30|100|natural|43|129|30|
|G3c|B|r30|110|natural|43|129|29|
|G3c|A|r31|base|natural|28|128|30|
|G3c|B|r31|000|natural|28|128|30|
|G3c|B|r31|001|natural|46|128|31|
|G3c|B|r31|010|natural|33|133|33|
|G3c|B|r31|011|natural|28|132|32|
|G3c|B|r31|100|natural|29|130|32|
|G3c|B|r31|101|natural|41|131|33|
|G3c|B|r31|110|natural|42|132|32|
|G3c|B|r31|111|natural|44|131|31|
|G3c|A|r32|base|natural|34|130|31|
|G3c|B|r32|000|natural|34|130|31|
|G3c|B|r32|001|natural|34|128|31|
|G3c|B|r32|010|natural|29|129|32|
|G3c|B|r32|011|natural|29|129|32|
|G3c|B|r32|100|natural|27|131|32|
|G3c|B|r32|101|natural|30|133|32|
|G3c|B|r32|110|natural|31|131|31|
|G3c|B|r32|111|natural|31|131|31|

## 复算与数据索引

在本目录按顺序运行 `python3 -B experiment.py` 和 `python3 -B verify.py`，启用断言。前者写回本轮实验输出与本页。后者不导入前者，用括号串、路径集合和独立测量核对，并对照第八轮 G2b。参见[核验记录](verification.json)与[日志](run.log)。本地核验不能代替独立盲审，交审只发送[四文件盲包](AGY-blind.zip)。

[输入](inputs.json)与[用例](cases.csv)共享固定编号。[原始读数](readings.csv)保留前导零和缺测状态。[精简轨迹](trajectories_summary.json)中的 N_series、K_series 先 Base64 解码，再用 zlib 解压，每个字节一帧，从 t=0 开始。prefix_sha256 对每帧括号串加换行后串接，至首个重复帧或终止帧。[诊断](diagnostics.json)中的 curve 按 Δ 索引，每项依次为差异数、分母、端点外数、根签名偏离标志。D 的损伤曲线在精简轨迹中。判决和外部参照见[汇总](summary.json)。
