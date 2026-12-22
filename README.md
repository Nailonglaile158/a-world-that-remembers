# 一个会记得的世界

**从两个字的默契，到可逆世界里的局部记忆**

如果一个世界能倒放，身在其中的人就一定读得到过去吗？

[**阅读全文**](PAPER.md)　·　[**H1 第一阶段总览**](h1/STAGE1-SUMMARY.md)　·　[**原始实验协议**](EXPERIMENT.md)　·　[**不做实验也能讨论的问题**](QUESTIONS.md)　·　[**GitHub Issues**](https://github.com/Nailonglaile158/a-world-that-remembers/issues)

> 思想论文 v0.1（固定版）　｜　H1 第一阶段 15 轮已封存　｜　H2 尚未运行　｜　[CC BY 4.0](LICENSE.md)

最早的问题很小。昨天 AI 已经读过的文件，今天能不能少读一点？我们从熟人之间的省略、一次误会和一篇背不出的课文出发，最后走到一个没有预装记忆、语言和智慧的数字世界。

论文里有一个用十二个格子就能检查的反例。整圈都看得见的人能恢复过去。只看三格的人在某个时刻连两个选项都分不清。这个差别使我们重新考虑“保存了多少”和“取出来要花多少代价”。

## 实验进展

第一轮只问一件事。把一小块区域搬到空白世界，先前的接触还会影响后来的探测吗？100 个背景里有 2 个在三个延迟时点都通过了原景和移植检查。换到 1,000 个新背景，只看单次探测图案的简单分类器辨认历史的平衡准确率只有 50.08%。

我们把四点循环用作部件，逐步摆出了能读写、接力和按过去经历选位读取的结构。到第十五轮，一台接收器在收到 0、收到 1 和约定时间内没收到信号时，分别让两个点合向左、右、上运动。向上那一路还能折回来，改变下一次探测的结果。把改道点挪两格，写回就失败了。

这些结果说明特定布置能做到什么。布局和时机经过人工选择，尚未展示自发形成或容错。[阶段总览](h1/STAGE1-SUMMARY.md)列出各轮证据、失败对照、复现命令和独立复核范围。关于文件压缩能否节省总开销的 H2 仍待检验。

## 邀请接手

| 如果你有兴趣… | 可以从这里开始 |
|---|---|
| 用纸笔推翻一个猜想 | [第六节的反例](PAPER.md#s6)与[问题 Q1](QUESTIONS.md#q1) |
| 写几十行更新规则，或独立复现实验 | [H1 原始协议](EXPERIMENT.md)或[第十五轮盲审用例说明](h1/fifteenth/REVIEW.md)，无需大模型和训练数据 |
| 降低 AI 重读文件的成本 | [H2 保真与开销](PAPER.md#s8)，欢迎贡献不含隐私的测试题 |
| 研究语言、心理或社会协作 | [默契能否被继承](PAPER.md#s4)，欢迎指出类比在哪一步失效 |

欢迎在 Issues 留下认领意向、独立仓库链接、负结果或反例。不同实现可以并行，直接指出设计缺陷也很有帮助。回复时请注明版本和章节，方便后来者找回你当时读到的主张。

## A World That Remembers

*The v0.1 paper is preserved. [H1 Stage 1](h1/STAGE1-SUMMARY.md) covers 15 rounds of experiments. H2 has yet to run.*

Why does an AI need to read the same file again? Starting from the cost of shared context, we distinguish global reversibility, local access to a trace, and the influence of that trace on a later interaction. A twelve-cell counterexample separates the first two. In a reversible block cellular automaton, a carefully arranged receiver produced three distinct responses to 0, 1, and no signal within a fixed window. One response changed how the receiver reacted to a later probe. These experiments rely on precise placement and timing. H2 asks whether a compressed document saves work once verification and handover costs are included.

[Read the paper in Chinese](PAPER.md) · [Replication proposal](EXPERIMENT.md) · [Contribute in English or Chinese](https://github.com/Nailonglaile158/a-world-that-remembers/issues)

## 引用与版本

Nailonglaile158（2026）。《一个会记得的世界：从两个字的默契，到可逆世界里的局部记忆》。思想论文与研究提案，v0.1。[固定版本](https://github.com/Nailonglaile158/a-world-that-remembers/blob/v0.1/PAPER.md)。

讨论由作者发起，AI 协助推演、文献查找与写作。本文及配套文字以 [Creative Commons 署名 4.0 国际许可协议](LICENSE.md) 发布。
