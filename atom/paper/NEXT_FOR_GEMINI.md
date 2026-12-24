# 给 Gemini 的论文初稿交接

目录为 /Users/wang/Documents/ai语言推进/atom/paper。入口为 main.tex 与 SUMMARY_ZH.md。正文六节，附录分轮列出每个必要检验。NEXT_FOR_GEMINI.md 是本交接文件，不写自身散列。

| 轮次 | 裁决 | 核心满程 | 百圈满程 | 审计号 | 案例 | 口 | 复核事件 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 53 | 46/47 | 3840/3840 | 511/512 | 38 | 68 | 408 | 1,846,521,121 |
| 54 | 47/47 | 3836/3840 | 512/512 | 39 | 68 | 408 | 1,880,494,139 |

## 数字和工程状态

- number_audit.json 记录 823,419 次检查，数值差异 0。从 Stage 1/2 逐口表核矩阵和硬门，Stage 2 重建六口、环境簇、配对、全部有理统计量与相邻十亿分之一网格界。核对原片封条、逐板 M 收支、R54 分段、两份独立回传。未重跑历史模拟器。比较轨迹摘要与终板字节，不等同于逐事件重演全部样本。
- 图表生成状态为 Unavailable: Error importing numpy: you should not try to import numpy from
        its source directory; please exit the numpy source tree, and relaunch
        your python interpreter from there.。编译状态为 Unavailable: need Tectonic or pdflatex + bibtex。本次 Python 为 3.13.18，pdflatex 可用性为 False。本地 .build/ 存放依赖、字体缓存、编译副产物与日志，不属于稿件。干净环境建议安装 matplotlib 3.9.4 和 Tectonic 或 pdfLaTeX 与 BibTeX。首次获取 TeX 宏包可能需要网络。
- R53 P3d 首段 V 为 91.619641，未越 160。R54 相应 V 为 218054.984129。不合并两轮。R54 C.NB 为 60/33/1/0，分母各 96。旧 R52 线仍失败。
- 复核重点包括宽 10 前缀、同一 H2 环境的相关失败、五倍仅防退、精确口分离和五条调度反例。两轮同机托管的限制、R53 缓存标签与 R54 重复参数适配见英文第四节。项目累计 39/39 是项目记录。
- 投稿前确认作者署名、公开存档、软件与独立外审材料的授权。Lean 只核来源和已有构建记录。脚本锁定本稿正文和书目摘要，编辑后需复审常量并更新 check_text 中的摘要。

## 一键复核

~~~sh
cd "/Users/wang/Documents/ai语言推进/atom/paper" && /usr/bin/python3 -B scripts/verify_and_plot.py
~~~

仅读取研究资产。外审输入另需 /Users/wang/Documents/agy_blind_sandbox 下两轮的 blind、return 目录。缺少这些证据时脚本会显式报错。无绘图库或编译器时数值核对仍执行，产出状态按本次实际生成内容列出。PDF 元数据可能导致重编散列变化。脚本不执行历史工程。

## 本次交付清单

| 文件 | SHA-256 |
| --- | --- |
| SUMMARY_ZH.md | 0e3d3ddebf6c2113b30dc062182cf5cbda47c43e4701ee51bef1fcb786d586b6 |
| generated_tables.tex | 420d143d39e6fb36326da97f3c8f6cc04464a829abd7cfb09ee6ab5cf37f200f |
| main.tex | d4dc0ed893d02f769417ad1c2090713818c66d8884ff829e7169f2ce1952c6d0 |
| number_audit.json | 5defef018bfe41c3d65160a4bb70cc5eaea6255e220907506192a5080ba3e791 |
| refs.bib | f6c3b65bdc8bd992dfcc1de9454e95dd2fa79d0ea1e23c01aba7003ff677e2fa |
| scripts/verify_and_plot.py | cfb72cb23e0760afcd8ba08bc1e00ffc94ddd563f9f2901fd994c7ffdeecfaa8 |
