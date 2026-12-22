# 《一个会记得的世界》上帝原子 · 第十二轮

四套候选共用 36 个基础态与 15 组八历史。下表直接按[预注册](DESIGN.md)的四项门槛生成。前两关分别检验单末梢起步、长程与止爆。后两关检验伤后身份和消融增量。

|候选|极简起步|长程与止爆|伤后真记忆|消融诚实|
|---|---|---|---|---|
|S1b|FAIL|PARTIAL|PARTIAL|PASS|
|S1c|FAIL|FAIL|PARTIAL|PASS|
|S1d|FAIL|FAIL|FAIL|PASS|
|S1e|FAIL|FAIL|FAIL|PASS|

稳定性以[第十一轮 G2b 冻结汇总](../round11/summary.json)的 3/30 为严格比较线，伤后严格认回参照 N、J 分别为 75、82 条。只读引用，未运行 G2b。

**四套仅消融关全部通过。** S1c 的伤后认回最高，裸读距门槛仍差 3 条，而且 512 判活的 17 条中有 15 条后来爆炸。S1d、S1e 让单原子发芽，却都只达到两个末梢。稳定性、极简起步、伤后记忆均无 PASS。

**预注册手推勘误。** 最初误把第 6 步新内层位读成 1，首次启动在 S1d 第 6 步断言处停止，尚未加载队列输入。按原公式该位为 0，故局部模式为 010。第 8 步才首次出现 011，第 9 步双胞胎左侧展开。只修正手推与断言，保留原规则、位点和判决。初稿与失败日志见 run.log，原稿压缩内容由 verify.py 核对。

## A　极简起步、自然演化与远端损伤

每档分母 36。未重复要求完成 2048 步且未见完整括号串重复，随机树分母 30，其中 m=12 分母 15。

|候选|步|爆炸|冻死|短周期|活折叠|未决|随机未重|m12未重|
|---|---|---|---|---|---|---|---|---|
|S1b|512|0|0|22|14|0|—|—|
|S1b|1024|0|0|22|14|0|—|—|
|S1b|2048|0|0|22|14|0|1|1|
|S1c|512|0|0|18|17|1|—|—|
|S1c|1024|8|0|18|9|1|—|—|
|S1c|2048|16|0|18|2|0|1|1|
|S1d|512|7|0|13|16|0|—|—|
|S1d|1024|15|0|13|8|0|—|—|
|S1d|2048|15|0|13|8|0|0|0|
|S1e|512|1|0|6|17|12|—|—|
|S1e|1024|6|0|6|12|12|—|—|
|S1e|2048|14|0|6|4|12|0|0|

S1b 到 2048 仅 r27 未重复，13 条活树进入周期 69 或 169。S1c 的 r25 未重复，另一条活树 r31 周期 140。S1c 在 512 尚无基础态越线，至 2048 已有 16 条在第 638–1246 步越线，含 512 未决的 r29。S1d、S1e 的 512 判活者中分别有 8、13 条随后越线。两套到 2048 判活的树都已精确重复。

下表给出各队列自然越线和 512 判活后越线的全部编号。末尾另列所有越线事件。

|候选|A爆炸/36|B爆炸/120|512判活后越线的样本与时刻|
|---|---|---|---|
|S1b|0|0|无|
|S1c|16|40|r03@638、r05@1230、r11@945、r12@945、r17@1223、r18@1235、r19@752、r20@1045、r22@1227、r24@767、r26@1101、r27@860、r28@817、r30@959、r32@1246|
|S1d|15|73|r04@623、r16@563、r19@676、r21@564、r24@703、r25@772、r30@541、r32@765|
|S1e|14|57|s03@1296、r03@1038、r11@1095、r12@1095、r16@1227、r18@724、r19@654、r21@1228、r24@1163、r25@1221、r27@631、r28@660、r32@542|

s03 初始含两个 K，不参与 seed。五个单 K 种子在 S1b、S1c 的峰值为 1，均进入周期 4。S1d、S1e 的峰值均为 2，S1d 恰好周期 16，归短周期。S1e 周期 20，但无合格的内层跳过见证，归未决。S1d 的 s03 峰值 5、终值 3、周期 48，虽判活却不属于单 K 子集。S1e 的 s03 在第 1296 步爆炸。

|候选|种子|终止步|峰值N|终值N|初始K|最小K|最大K|终值K|分类|周期|
|---|---|---|---|---|---|---|---|---|---|---|
|S1b|s00|2048|4|3|1|1|1|1|short_cycle|4|
|S1b|s01|2048|4|4|1|1|1|1|short_cycle|4|
|S1b|s02|2048|4|4|1|1|1|1|short_cycle|4|
|S1b|s03|2048|10|8|2|2|2|2|short_cycle|9|
|S1b|s04|2048|4|3|1|1|1|1|short_cycle|4|
|S1b|s05|2048|4|3|1|1|1|1|short_cycle|4|
|S1c|s00|2048|4|3|1|1|1|1|short_cycle|4|
|S1c|s01|2048|4|4|1|1|1|1|short_cycle|4|
|S1c|s02|2048|4|4|1|1|1|1|short_cycle|4|
|S1c|s03|2048|10|8|2|2|2|2|short_cycle|9|
|S1c|s04|2048|4|3|1|1|1|1|short_cycle|4|
|S1c|s05|2048|4|3|1|1|1|1|short_cycle|4|
|S1d|s00|2048|6|5|1|1|2|1|short_cycle|16|
|S1d|s01|2048|6|4|1|1|2|1|short_cycle|16|
|S1d|s02|2048|6|5|1|1|2|2|short_cycle|16|
|S1d|s03|2048|23|14|2|2|5|3|living_folded|48|
|S1d|s04|2048|6|3|1|1|2|1|short_cycle|16|
|S1d|s05|2048|6|4|1|1|2|1|short_cycle|16|
|S1e|s00|2048|6|5|1|1|2|2|unresolved|20|
|S1e|s01|2048|6|5|1|1|2|1|unresolved|20|
|S1e|s02|2048|6|5|1|1|2|1|unresolved|20|
|S1e|s03|1296|128|128|2|2|8|5|runaway_explosion|越线|
|S1e|s04|2048|6|4|1|1|2|1|unresolved|20|
|S1e|s05|2048|6|6|1|1|2|1|unresolved|20|

A 损伤含所有 m=12 及 384 判活的极简树。S1b 的 r27 在 Δ128 为死孤岛，r25 到 Δ256 扩散 93.75%。S1c 的 r28 在 Δ64、128 都局域，Δ256 已扩散至 74.24%，随后自然轨迹也在 817 步越线。r24 虽在 Δ256 局域，仍于 767 步爆炸。S1d 的 r27 在 Δ64 局域，到 Δ128 已成搅拌机。S1e 的 r22 从死孤岛转为中间档，再扩散至 93.75%。越线后无扩散率，按预注册优先判搅拌机。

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
|S1c|r18|self_healed|self_healed|self_healed|0.00%|0|1|
|S1c|r19|self_healed|self_healed|self_healed|0.00%|0|1|
|S1c|r20|self_healed|self_healed|self_healed|0.00%|0|1|
|S1c|r21|collapsed|collapsed|collapsed|0.00%|0|1|
|S1c|r22|self_healed|self_healed|self_healed|0.00%|0|1|
|S1c|r23|no_target|no_target|no_target|—|—|—|
|S1c|r24|true_localized|true_localized|true_localized|0.93%|1|—|
|S1c|r25|self_healed|self_healed|self_healed|0.00%|0|1|
|S1c|r26|self_healed|self_healed|self_healed|0.00%|0|2|
|S1c|r27|self_healed|self_healed|self_healed|0.00%|0|1|
|S1c|r28|true_localized|true_localized|chaotic_blender|74.24%|47|—|
|S1c|r29|self_healed|self_healed|self_healed|0.00%|0|1|
|S1c|r30|chaotic_blender|chaotic_blender|chaotic_blender|69.51%|55|—|
|S1c|r31|true_localized|true_localized|true_localized|7.14%|2|—|
|S1c|r32|self_healed|self_healed|self_healed|0.00%|0|1|
|S1d|s03|self_healed|self_healed|self_healed|0.00%|0|1|
|S1d|r18|self_healed|self_healed|self_healed|0.00%|0|1|
|S1d|r19|chaotic_blender|chaotic_blender|chaotic_blender|96.77%|118|—|
|S1d|r20|chaotic_blender|chaotic_blender|chaotic_blender|—|—|—|
|S1d|r21|chaotic_blender|chaotic_blender|chaotic_blender|—|—|—|
|S1d|r22|chaotic_blender|chaotic_blender|chaotic_blender|—|—|1|
|S1d|r23|self_healed|self_healed|self_healed|0.00%|0|1|
|S1d|r24|chaotic_blender|chaotic_blender|chaotic_blender|100.00%|97|—|
|S1d|r25|chaotic_blender|chaotic_blender|chaotic_blender|84.07%|93|—|
|S1d|r26|self_healed|self_healed|self_healed|0.00%|0|1|
|S1d|r27|true_localized|chaotic_blender|chaotic_blender|—|—|—|
|S1d|r28|self_healed|chaotic_blender|chaotic_blender|—|—|1|
|S1d|r29|collapsed|collapsed|collapsed|0.00%|0|1|
|S1d|r30|chaotic_blender|intermediate|chaotic_blender|—|—|—|
|S1d|r31|chaotic_blender|chaotic_blender|chaotic_blender|100.00%|76|—|
|S1d|r32|self_healed|self_healed|self_healed|0.00%|0|1|
|S1e|s03|self_healed|self_healed|self_healed|0.00%|0|28|
|S1e|r18|self_healed|self_healed|self_healed|0.00%|0|1|
|S1e|r19|self_healed|self_healed|self_healed|0.00%|0|1|
|S1e|r20|chaotic_blender|chaotic_blender|chaotic_blender|—|—|—|
|S1e|r21|self_healed|self_healed|self_healed|0.00%|0|1|
|S1e|r22|dead_island|intermediate|chaotic_blender|93.75%|30|—|
|S1e|r23|collapsed|collapsed|collapsed|0.00%|0|3|
|S1e|r24|self_healed|self_healed|self_healed|0.00%|0|1|
|S1e|r25|self_healed|self_healed|self_healed|0.00%|0|1|
|S1e|r26|chaotic_blender|chaotic_blender|chaotic_blender|94.59%|34|—|
|S1e|r27|self_healed|self_healed|chaotic_blender|—|—|1|
|S1e|r28|chaotic_blender|intermediate|chaotic_blender|63.03%|73|—|
|S1e|r29|chaotic_blender|chaotic_blender|chaotic_blender|100.00%|10|—|
|S1e|r30|chaotic_blender|chaotic_blender|chaotic_blender|100.00%|15|—|
|S1e|r31|chaotic_blender|chaotic_blender|chaotic_blender|95.45%|20|—|
|S1e|r32|chaotic_blender|chaotic_blender|chaotic_blender|—|—|—|

末段末梢数仅对到达 2048 且未爆炸的随机树求最后 128 帧均值。不同规则完赛集合可能不同。

|候选|完赛/30|末段平均K|未重复样本|
|---|---|---|---|
|S1b|30|2.5539|r27|
|S1c|14|2.7857|r25|
|S1d|15|2.1083|无|
|S1e|17|2.1075|无|

## 生灭动作核算

各轨迹从起点累计到终止帧，包括重复段。A、B 分开统计，运行时长不同。凋亡数按被删除的 K 计。本轮各套均无双子同亡。逐条见 diagnostics.json 的 edits。

|候选|队列|展开|吸收|发芽|凋亡|新父末梢|第一阶段ΔK|
|---|---|---|---|---|---|---|---|
|S1b|A|79821|79692|1950|1980|0|0|
|S1b|B|202123|201122|5432|5521|0|0|
|S1c|A|114712|112935|1637|1402|0|0|
|S1c|B|407439|400177|7095|6209|0|0|
|S1d|A|64058|62425|12189|11989|0|0|
|S1d|B|204639|196433|41331|40636|0|0|
|S1e|A|82200|80633|10920|10770|0|0|
|S1e|B|244933|237136|35193|34554|0|0|

仅看 s00，S1b 与 S1c 都没有发芽。S1d 有 256 次发芽、256 次凋亡，S1e 有 205 次发芽、204 次凋亡。反复生灭仍可处于有限周期。S1c 完赛者末段 K 均值虽比 S1b 高，已有 16 条随机树越线，不能据此认定全队列稳定。

## B　八历史读出与晚爆

N 是连续 32 步裸读，J 是两个探针各 16 步拼接。完整组与平均种数均按 N / J 排列，平均分母固定为 15。缺测组贡献零，C 阳性对数每组最多 28。

|候选|延迟|至1056自然爆炸|N完整|J完整|N种数|J种数|N平均log2|J平均log2|C阳性对|
|---|---|---|---|---|---|---|---|---|---|
|S1b|256|0|15|15|5.8|6.4|2.465|2.644|26.133|
|S1b|512|0|15|15|5.8|6.533|2.465|2.683|26.333|
|S1b|1024|0|15|15|5.733|6.4|2.45|2.644|26.067|
|S1c|256|40|15|15|5.933|6.867|2.495|2.764|26.867|
|S1c|512|40|15|15|5.933|6.8|2.495|2.75|26.8|
|S1c|1024|40|3|3|0.733|1.267|0.355|0.529|5.267|
|S1d|256|73|13|14|5.267|6.4|2.172|2.56|24.8|
|S1d|512|73|5|6|1.467|2.4|0.675|1.013|10.133|
|S1d|1024|73|2|2|0.4|0.733|0.2|0.32|3.333|
|S1e|256|57|12|12|4.667|5.2|1.964|2.134|20.933|
|S1e|512|57|5|8|1.467|3.333|0.675|1.388|13.8|
|S1e|1024|57|1|1|0.133|0.467|0.067|0.187|1.8|

B 的 S1c、S1d、S1e 分别在第 577–1055、219–1045、261–1046 步出现自然越线。到 1024 两路均可完整读出的组数大幅减少。S1c 在 1024 另有 P0、P1 各 5 次越线，不计为自然爆炸。S1d、S1e 的探针、伤后和延长裸读越线均按路径另列。

## C　伤后身份与输出保真

每路 120 条，在 384 损伤，512 起读。原串不变按与本人未伤读数完全相同计，严格认回必须在八个候选中唯一最近。分摊为并列最近时均分。无有效读数者按固定分母得零，不能据此断言发生了失忆。

|候选|通道|有效|原串不变|伤前可认|严格认回|严格率|分摊率|伤后种数|达75%|
|---|---|---|---|---|---|---|---|---|---|
|S1b|N|118|105|66|60|50.00%|65.83%|5.333|否|
|S1b|J|118|109|78|73|60.83%|75.83%|6.067|否|
|S1c|N|118|114|70|69|57.50%|71.67%|5.467|否|
|S1c|J|118|112|84|83|69.17%|82.50%|6.467|否|
|S1d|N|98|91|12|10|8.33%|16.67%|1.0|否|
|S1d|J|98|89|27|22|18.33%|25.00%|1.867|否|
|S1e|N|102|92|12|12|10.00%|16.67%|1.467|否|
|S1e|J|104|92|38|36|30.00%|40.28%|3.267|否|

S1c 伤前 N、J 可唯一认回 70、84 条，伤后 69、83 条。N 比冻结 G2b 少 6 条，J 多 1 条。两路平均种数保留比例为 82/89、97/102，均高于九成，裸读严格率仍不足 60%。S1b 则差 12 条。两套在 r23/000、r23/010 均无损伤靶。

有效列仅要求本人的两串齐全。严格认回还要求同组八个未伤参考齐全，缺失按零分计，不能从零分推断完全失忆。S1d 伤前完整组 N/J 为 5/6，伤后仅 4/5，r24/110 无靶。S1e 伤前与伤后各为 5/8。S1d 和 S1e 受伤副本分别 11、10 条越线，另有 2、5 条在延长裸读时越线。

可测完整组未发现 N 或 J 全组失忆式自愈或新增坍缩。r29 在 S1b、S1d、S1e 的单探针 P1 伤后仅一种，伤前已如此。S1e 该组有 4 条自愈。单探针退化未并入联合通道判决。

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
|S1c|self_healed_128|78|51|57|78|78|
|S1c|collapsed_128|23|7|14|23|22|
|S1c|chaotic_blender_128|6|3|4|2|2|
|S1c|true_localized_128|11|8|8|11|10|
|S1c|no_target|2|0|0|0|0|
|S1d|self_healed_128|42|5|12|41|42|
|S1d|chaotic_blender_128|46|3|3|27|24|
|S1d|collapsed_128|14|0|4|14|14|
|S1d|true_localized_128|8|1|2|8|7|
|S1d|exploded_before_damage|7|0|0|0|0|
|S1d|no_target|1|0|0|0|0|
|S1d|intermediate_128|2|1|1|1|2|
|S1e|self_healed_128|53|7|20|51|52|
|S1e|collapsed_128|10|1|2|8|8|
|S1e|chaotic_blender_128|52|4|13|31|30|
|S1e|exploded_before_damage|3|0|0|0|0|
|S1e|intermediate_128|2|0|1|2|2|

仅引用[第七轮冻结数据](../round7/summary.json)。Rule 110 长 64 的 N、J 严格命中为 43、38 条，长 128 为 50、55 条，分母均为 120。没有重跑元胞自动机或同场计分。

## D　消融比较

各项按 main / freeze_inner / no_growth 次序列出，分母 15。局域项要求 512 判活且 Δ=64 严格局域。任一项比两个对照的较高值多至少 2 例才通过。

|候选|探针C阳性|活折叠|活且局域|最大领先|
|---|---|---|---|---|
|S1b|11 / 1 / 11|11 / 0 / 0|1 / 0 / 0|11|
|S1c|11 / 1 / 11|12 / 0 / 0|3 / 0 / 0|12|
|S1d|6 / 1 / 11|10 / 0 / 0|0 / 0 / 0|10|
|S1e|11 / 1 / 11|10 / 0 / 0|0 / 0 / 0|10|

|候选|C差值|活折叠差值|活且局域差值|
|---|---|---|---|
|S1b|0|11|1|
|S1c|0|12|3|
|S1d|-5|10|0|
|S1e|0|10|0|

所有规则凭 512 活折叠数通过消融，S1c 也凭活且局域数通过。没有主规则在探针 C 阳性上超过 no_growth。S1d、S1e 分别有 7 对和 2 对探针不完整，计作未命中。三项见证均为有限窗口指标。

## 全部触线记录

A 和 B 独立列账，H000 与同源基础态可能重复计入两个队列。

|候选|队列|输入|历史|路径|绝对步|N|K|
|---|---|---|---|---|---|---|---|
|S1c|A|r03|base|natural|638|130|20|
|S1c|A|r05|base|natural|1230|129|19|
|S1c|A|r11|base|natural|945|131|19|
|S1c|A|r12|base|natural|945|131|19|
|S1c|A|r17|base|natural|1223|129|19|
|S1c|A|r18|base|natural|1235|129|19|
|S1c|A|r19|base|natural|752|128|19|
|S1c|B|r19|000|natural|752|128|19|
|S1c|B|r19|001|natural|1031|129|19|
|S1c|B|r19|001|P0@1024|1028|129|20|
|S1c|B|r19|001|P1@1024|1029|130|21|
|S1c|B|r19|011|natural|1031|129|19|
|S1c|B|r19|011|P0@1024|1028|129|20|
|S1c|B|r19|011|P1@1024|1029|130|21|
|S1c|B|r19|110|natural|983|130|18|
|S1c|A|r20|base|natural|1045|128|17|
|S1c|B|r20|000|natural|1045|128|17|
|S1c|B|r20|001|natural|909|129|18|
|S1c|B|r20|011|natural|909|129|18|
|S1c|B|r20|100|natural|898|129|18|
|S1c|B|r21|001|natural|793|129|19|
|S1c|B|r21|011|natural|793|129|19|
|S1c|B|r21|101|natural|695|134|20|
|S1c|B|r21|110|natural|645|130|20|
|S1c|B|r21|111|natural|1055|129|18|
|S1c|A|r22|base|natural|1227|129|19|
|S1c|B|r22|100|natural|766|129|21|
|S1c|B|r22|111|natural|1027|128|19|
|S1c|B|r22|111|P0@1024|1027|129|19|
|S1c|B|r22|111|P1@1024|1027|130|20|
|S1c|B|r23|100|natural|711|128|20|
|S1c|B|r23|101|natural|1014|128|18|
|S1c|B|r23|111|natural|869|128|20|
|S1c|A|r24|base|natural|767|131|16|
|S1c|B|r24|000|natural|767|131|16|
|S1c|B|r24|001|natural|893|129|15|
|S1c|B|r24|011|natural|808|129|15|
|S1c|B|r24|100|natural|927|131|19|
|S1c|B|r25|100|natural|879|129|15|
|S1c|B|r25|111|natural|862|129|19|
|S1c|A|r26|base|natural|1101|129|19|
|S1c|B|r26|110|natural|781|129|15|
|S1c|B|r26|111|natural|861|129|19|
|S1c|A|r27|base|natural|860|130|19|
|S1c|B|r27|000|natural|860|130|19|
|S1c|B|r27|001|natural|860|130|19|
|S1c|B|r27|011|natural|936|130|19|
|S1c|A|r28|base|natural|817|128|19|
|S1c|B|r28|000|natural|817|128|19|
|S1c|B|r28|010|natural|907|129|15|
|S1c|B|r28|100|natural|907|129|18|
|S1c|B|r28|101|natural|1034|129|19|
|S1c|B|r28|101|P0@1024|1033|129|19|
|S1c|B|r28|101|P1@1024|1031|129|20|
|S1c|B|r28|111|natural|799|129|15|
|S1c|A|r29|base|natural|1217|128|20|
|S1c|A|r30|base|natural|959|131|19|
|S1c|B|r30|000|natural|959|131|19|
|S1c|B|r30|001|natural|577|129|19|
|S1c|B|r30|010|natural|805|128|19|
|S1c|B|r30|011|natural|1046|130|19|
|S1c|A|r32|base|natural|1246|129|19|
|S1c|B|r32|100|natural|1032|129|18|
|S1c|B|r32|100|P0@1024|1029|128|17|
|S1c|B|r32|100|P1@1024|1029|129|17|
|S1c|B|r32|101|natural|960|128|17|
|S1d|A|r03|base|natural|436|130|13|
|S1d|A|r04|base|natural|623|128|14|
|S1d|A|r11|base|natural|506|130|14|
|S1d|A|r12|base|natural|506|130|14|
|S1d|A|r16|base|natural|563|128|22|
|S1d|B|r18|010|natural|535|128|21|
|S1d|B|r18|010|P1@512|527|128|20|
|S1d|B|r18|011|natural|482|128|14|
|S1d|C|r18|011|damage|496|128|16|
|S1d|A|r19|base|natural|676|128|14|
|S1d|B|r19|000|natural|676|128|14|
|S1d|B|r19|001|natural|845|128|6|
|S1d|B|r19|011|natural|775|129|12|
|S1d|B|r19|100|natural|563|129|11|
|S1d|B|r19|101|natural|538|129|23|
|S1d|C|r19|101|natural_read|538|129|23|
|S1d|B|r19|111|natural|1045|131|8|
|S1d|B|r19|111|P0@1024|1029|130|9|
|S1d|B|r19|111|P1@1024|1029|128|7|
|S1d|A|r20|base|natural|465|128|18|
|S1d|A|r20|base|damage|479|132|19|
|S1d|B|r20|000|natural|465|128|18|
|S1d|C|r20|000|damage|479|132|19|
|S1d|B|r20|001|natural|836|128|5|
|S1d|B|r20|010|natural|288|128|22|
|S1d|B|r20|011|natural|836|128|5|
|S1d|B|r20|100|natural|845|128|6|
|S1d|B|r20|101|natural|649|128|20|
|S1d|B|r20|110|natural|463|129|18|
|S1d|C|r20|110|damage|465|128|19|
|S1d|B|r20|111|natural|570|132|22|
|S1d|A|r21|base|natural|564|128|22|
|S1d|A|r21|base|damage|564|130|23|
|S1d|B|r21|000|natural|564|128|22|
|S1d|B|r21|001|natural|481|128|22|
|S1d|C|r21|001|damage|481|128|23|
|S1d|B|r21|010|natural|557|133|16|
|S1d|B|r21|011|natural|481|128|22|
|S1d|C|r21|011|damage|481|128|23|
|S1d|B|r21|100|natural|339|128|14|
|S1d|B|r21|101|natural|578|128|14|
|S1d|B|r21|110|natural|656|129|21|
|S1d|B|r21|111|natural|903|129|6|
|S1d|A|r22|base|natural|407|128|17|
|S1d|A|r22|base|damage|407|128|17|
|S1d|B|r22|000|natural|407|128|17|
|S1d|C|r22|000|damage|407|128|17|
|S1d|B|r22|001|natural|583|133|16|
|S1d|B|r22|010|natural|586|133|16|
|S1d|B|r22|010|P0@512|522|128|16|
|S1d|C|r22|010|P0@512|520|128|18|
|S1d|B|r22|100|natural|846|128|8|
|S1d|B|r22|101|natural|512|128|19|
|S1d|C|r22|101|damage|512|128|19|
|S1d|B|r22|110|natural|806|128|6|
|S1d|B|r22|111|natural|435|128|17|
|S1d|C|r22|111|damage|435|131|17|
|S1d|B|r23|010|natural|573|128|21|
|S1d|B|r23|010|P0@512|516|128|20|
|S1d|C|r23|010|P0@512|516|129|20|
|S1d|B|r23|011|natural|726|129|20|
|S1d|B|r23|100|natural|656|129|21|
|S1d|B|r23|101|natural|860|128|6|
|S1d|B|r23|110|natural|339|128|14|
|S1d|B|r23|111|natural|369|128|22|
|S1d|A|r24|base|natural|703|128|21|
|S1d|B|r24|000|natural|703|128|21|
|S1d|B|r24|001|natural|830|128|6|
|S1d|B|r24|010|natural|576|133|16|
|S1d|B|r24|011|natural|563|133|16|
|S1d|B|r24|100|natural|592|130|16|
|S1d|B|r24|111|natural|587|128|21|
|S1d|A|r25|base|natural|772|129|12|
|S1d|B|r25|000|natural|772|129|12|
|S1d|B|r25|001|natural|372|130|23|
|S1d|B|r25|011|natural|589|133|16|
|S1d|B|r25|101|natural|862|129|6|
|S1d|B|r25|110|natural|790|134|24|
|S1d|B|r25|111|natural|790|134|24|
|S1d|A|r27|base|natural|475|129|26|
|S1d|A|r27|base|damage|472|128|21|
|S1d|B|r27|000|natural|475|129|26|
|S1d|C|r27|000|damage|472|128|21|
|S1d|B|r27|001|natural|555|131|11|
|S1d|B|r27|010|natural|750|128|13|
|S1d|B|r27|011|natural|440|131|21|
|S1d|C|r27|011|damage|440|131|21|
|S1d|A|r28|base|natural|476|128|22|
|S1d|A|r28|base|damage|476|128|22|
|S1d|B|r28|000|natural|476|128|22|
|S1d|C|r28|000|damage|476|128|22|
|S1d|B|r28|001|natural|881|128|7|
|S1d|B|r28|010|P0@1024|1026|128|8|
|S1d|B|r28|010|P1@1024|1031|129|8|
|S1d|B|r28|011|natural|731|130|22|
|S1d|B|r28|100|natural|829|128|5|
|S1d|B|r28|101|natural|751|129|16|
|S1d|B|r28|110|natural|871|128|6|
|S1d|B|r28|111|natural|340|131|24|
|S1d|A|r30|base|natural|541|128|20|
|S1d|A|r30|base|damage|541|131|20|
|S1d|B|r30|000|natural|541|128|20|
|S1d|C|r30|000|natural_read|541|131|20|
|S1d|B|r30|001|natural|219|132|21|
|S1d|B|r30|010|natural|869|129|6|
|S1d|B|r30|011|natural|819|129|6|
|S1d|B|r31|010|natural|576|128|22|
|S1d|A|r32|base|natural|765|129|21|
|S1d|B|r32|000|natural|765|129|21|
|S1d|B|r32|001|natural|807|128|13|
|S1d|B|r32|010|natural|977|128|9|
|S1d|B|r32|011|natural|977|128|9|
|S1d|B|r32|100|natural|903|129|6|
|S1d|B|r32|101|natural|866|128|6|
|S1d|B|r32|110|natural|977|128|5|
|S1d|B|r32|111|natural|977|128|5|
|S1e|A|s03|base|natural|1296|128|5|
|S1e|A|r03|base|natural|1038|132|22|
|S1e|A|r11|base|natural|1095|128|16|
|S1e|A|r12|base|natural|1095|128|16|
|S1e|A|r16|base|natural|1227|128|16|
|S1e|A|r18|base|natural|724|128|19|
|S1e|B|r18|000|natural|724|128|19|
|S1e|B|r18|010|natural|468|128|10|
|S1e|C|r18|010|damage|468|128|10|
|S1e|B|r18|011|natural|404|128|22|
|S1e|C|r18|011|damage|404|128|22|
|S1e|A|r19|base|natural|654|131|16|
|S1e|B|r19|000|natural|654|131|16|
|S1e|B|r19|010|natural|557|129|8|
|S1e|C|r19|010|P0@512|521|128|10|
|S1e|B|r19|100|natural|505|128|20|
|S1e|C|r19|100|damage|463|128|20|
|S1e|B|r19|101|natural|448|128|7|
|S1e|C|r19|101|damage|459|130|7|
|S1e|B|r19|111|natural|877|129|6|
|S1e|A|r20|base|natural|454|128|7|
|S1e|A|r20|base|damage|453|130|10|
|S1e|B|r20|000|natural|454|128|7|
|S1e|C|r20|000|damage|453|130|10|
|S1e|B|r20|001|natural|728|128|16|
|S1e|B|r20|010|natural|454|128|7|
|S1e|C|r20|010|damage|453|130|10|
|S1e|B|r20|110|natural|784|131|18|
|S1e|A|r21|base|natural|1228|128|16|
|S1e|B|r21|001|natural|743|129|19|
|S1e|B|r21|011|natural|743|129|19|
|S1e|B|r21|100|natural|520|129|18|
|S1e|B|r21|100|P0@512|520|131|19|
|S1e|B|r21|100|P1@512|520|130|18|
|S1e|C|r21|100|damage|466|128|22|
|S1e|B|r21|101|natural|590|131|11|
|S1e|B|r21|101|P0@512|522|128|14|
|S1e|C|r21|101|P0@512|522|128|14|
|S1e|B|r21|110|natural|261|128|19|
|S1e|B|r21|110|P0@256|261|130|20|
|S1e|B|r21|110|P1@256|261|129|19|
|S1e|B|r21|111|natural|516|128|9|
|S1e|C|r21|111|natural_read|520|128|9|
|S1e|C|r21|111|P1@512|522|128|9|
|S1e|B|r22|001|natural|725|128|19|
|S1e|B|r22|100|natural|543|129|16|
|S1e|C|r22|100|natural_read|541|128|17|
|S1e|B|r22|101|natural|962|128|8|
|S1e|B|r22|110|natural|802|129|5|
|S1e|B|r22|111|natural|793|132|21|
|S1e|B|r23|001|natural|855|128|6|
|S1e|B|r23|011|natural|863|128|6|
|S1e|B|r23|100|natural|261|128|19|
|S1e|B|r23|100|P0@256|261|130|20|
|S1e|B|r23|100|P1@256|261|129|19|
|S1e|B|r23|101|natural|669|128|17|
|S1e|B|r23|110|natural|520|129|18|
|S1e|B|r23|110|P0@512|520|131|19|
|S1e|B|r23|110|P1@512|520|130|18|
|S1e|C|r23|110|damage|466|128|22|
|S1e|B|r23|111|natural|449|128|7|
|S1e|C|r23|111|damage|442|128|8|
|S1e|A|r24|base|natural|1163|128|16|
|S1e|B|r24|001|natural|842|129|5|
|S1e|B|r24|100|natural|536|129|12|
|S1e|C|r24|100|natural_read|536|129|12|
|S1e|A|r25|base|natural|1221|128|16|
|S1e|B|r25|001|natural|889|130|6|
|S1e|B|r25|011|natural|728|128|19|
|S1e|B|r25|100|natural|914|130|5|
|S1e|B|r25|101|natural|651|129|20|
|S1e|B|r26|010|natural|713|128|10|
|S1e|B|r26|011|natural|713|128|10|
|S1e|A|r27|base|natural|631|129|16|
|S1e|A|r27|base|damage|631|129|16|
|S1e|B|r27|000|natural|631|129|16|
|S1e|B|r27|010|natural|610|130|8|
|S1e|B|r27|011|natural|679|128|12|
|S1e|A|r28|base|natural|660|131|16|
|S1e|B|r28|000|natural|660|131|16|
|S1e|B|r28|001|natural|774|129|11|
|S1e|B|r28|010|natural|910|130|5|
|S1e|B|r28|100|natural|763|130|15|
|S1e|B|r28|101|natural|398|129|23|
|S1e|C|r28|101|damage|398|130|24|
|S1e|B|r28|111|natural|650|129|18|
|S1e|B|r30|001|natural|279|128|21|
|S1e|B|r30|001|P0@256|270|131|19|
|S1e|B|r30|010|natural|992|129|24|
|S1e|B|r30|011|natural|1046|129|11|
|S1e|B|r30|011|P1@1024|1036|128|11|
|S1e|B|r31|001|P0@1024|1030|128|18|
|S1e|B|r31|010|natural|725|128|19|
|S1e|A|r32|base|natural|542|130|21|
|S1e|A|r32|base|damage|531|129|17|
|S1e|B|r32|000|natural|542|130|21|
|S1e|C|r32|000|natural_read|531|129|17|
|S1e|B|r32|010|natural|946|131|23|
|S1e|B|r32|011|natural|946|131|23|
|S1e|B|r32|100|natural|845|130|7|
|S1e|B|r32|101|natural|531|130|7|
|S1e|C|r32|101|natural_read|531|130|7|
|S1e|B|r32|110|natural|706|131|23|
|S1e|B|r32|111|natural|706|131|23|

## 复算与数据索引

在本目录按顺序运行 `python3 -B experiment.py` 和 `python3 -B verify.py`，启用断言。前者写回本轮实验输出与本页。后者不导入前者，用括号串、路径集合和独立测量核对，并对照第十一轮 S1b。参见[核验记录](verification.json)与[日志](run.log)。本地核验不能代替独立盲审，交审只发送[四文件盲包](AGY-blind.zip)。

[输入](inputs.json)与[用例](cases.csv)共享固定编号。[原始读数](readings.csv)保留前导零和缺测状态。[精简轨迹](trajectories_summary.json)中的 N_series、K_series 先 Base64 解码，再用 zlib 解压，每个字节一帧，从 t=0 开始。prefix_sha256 对每帧括号串加换行后串接，至首个重复帧或终止帧。[诊断](diagnostics.json)中的 curve 按 Δ 索引，每项依次为差异数、分母、端点外数、根签名偏离标志。D 的损伤曲线在精简轨迹中。判决和外部参照见[汇总](summary.json)。
