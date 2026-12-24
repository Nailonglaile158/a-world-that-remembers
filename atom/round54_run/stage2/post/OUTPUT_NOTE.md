# 开钥后输出接口故障记录

在 stage2/opened.json 唯一开钥收据落盘后，第一次运行 stage2/src/adjudicate.py，在 decide 第 92 行构造第一条输出时停止。没有生成 verdict.json。错误为 `TypeError: dict() got multiple values for keyword argument 'n'`。任务元数据与输出构造器均提供了 n。没有发生 ID 重复、错位、缺失或数值不符。

stage2/post/adapter.py 保留原始 match 的盲表检查和原始 decide，检查全部 90 个匹配键的 n、spec[2]、行 n 相等，只给原输出组装器传去掉冗余 n 标签的内存副本。最终每行保留原构造器提供的 n。没有改写任何预封程序、统计量、取样、排序、方向、任务或判线，没有使用位置补行。verify.sh 按同一路径复算，并逐项核对最终样本量和原始盲表。请复核方独立审阅该接口适配。
