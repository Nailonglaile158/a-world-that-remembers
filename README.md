# 一个会记得的世界

**从两个字的默契，到可逆世界里的局部记忆**

如果一个世界能倒放，身在其中的人就一定读得到过去吗？

[**阅读全文**](PAPER.md)　·　[**接手实验**](EXPERIMENT.md)　·　[**不做实验也能讨论的问题**](QUESTIONS.md)　·　[**GitHub Issues**](https://github.com/Nailonglaile158/a-world-that-remembers/issues)

> 思想论文 v0.1　｜　开放征集反例与独立实现　｜　尚未运行实验　｜　[CC BY 4.0](LICENSE.md)

最早的问题很小。昨天 AI 已经读过的文件，今天能不能少读一点？我们从熟人之间的省略、一次误会和一篇背不出的课文出发，最后走到一个没有预装记忆、语言和智慧的数字世界。

论文里有一个用十二个格子就能检查的反例。整圈都看得见的人能恢复过去。只看三格的人在某个时刻连两个选项都分不清。这个差别使我们重新考虑“保存了多少”和“取出来要花多少代价”。

## 邀请接手

| 如果你有兴趣… | 可以从这里开始 |
|---|---|
| 用纸笔推翻一个猜想 | [第六节的反例](PAPER.md#s6)与[问题 Q1](QUESTIONS.md#q1) |
| 写几十行更新规则，或独立复现实验 | [H1 局部记忆协议](EXPERIMENT.md)，无需大模型和训练数据 |
| 降低 AI 重读文件的成本 | [H2 保真与开销](PAPER.md#s8)，欢迎贡献不含隐私的测试题 |
| 研究语言、心理或社会协作 | [默契能否被继承](PAPER.md#s4)，欢迎指出类比在哪一步失效 |

欢迎在 Issues 留下认领意向、独立仓库链接、负结果或反例。不同实现可以并行，直接指出设计缺陷也很有帮助。回复时请注明版本和章节，方便后来者找回你当时读到的主张。

## A World That Remembers

*Thought paper and open research proposal. No experimental results yet.*

Why does an AI need to read the same file again? Starting from the cost of shared context, we distinguish global reversibility, local access to a trace, and the influence of that trace on a later interaction. A twelve-cell counterexample separates the first two. The proposed experiment uses a reversible block cellular automaton to ask whether a local interaction can leave a record that a later probe can use. A separate test asks when a compressed document actually saves work after verification and handover costs.

[Read the paper in Chinese](PAPER.md) · [Replication proposal](EXPERIMENT.md) · [Contribute in English or Chinese](https://github.com/Nailonglaile158/a-world-that-remembers/issues)

## 引用与版本

Nailonglaile158（2026）。《一个会记得的世界：从两个字的默契，到可逆世界里的局部记忆》。思想论文与研究提案，v0.1。[固定版本](https://github.com/Nailonglaile158/a-world-that-remembers/blob/v0.1/PAPER.md)。

讨论由作者发起，AI 协助推演、文献查找与写作。本文及配套文字以 [Creative Commons 署名 4.0 国际许可协议](LICENSE.md) 发布。
