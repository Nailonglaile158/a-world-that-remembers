# Round 53 · AGY #38 最终对账收据

**0-diff**。68 例、408 口、7,227 条沿，合计 1,846,521,121 个事件。全部案例的事件数、轨迹 SHA-256、各口沿整数与原截面、A/F、K、首停、终板小端字节、沿和终板散列均一致。全轨迹按规范行的串接散列比对。未移动隔离区回传。

| 证据 | SHA-256 |
|---|---|
| 独立回传 return.json | `72e1a0d46912337916bf9196076e7703b6e727fc7868c0cd3159c0071d6d44e3` |
| [输入索引](agy38_host/index.csv) | `f9297d7ba3ce9c46cf5f68faada8a4ce922819cbfeb0f2b902ad86fae76f8fc6` |
| [主机收据](agy38_host/receipt.sha256) | `19a6f723a895c589e9ccc73763ffafd76e69fa0be1959c8e8f3426712b51bc45` |
| 结案前的 SHA256SUMS.txt | `757a1b76961bfcf74edc7cc47009681ba80d53e712c2ba42e76a7c80b438e797` |

**项目方终判**　46/47，保留 1.0。外审确认独立复现，不能补足未通过的 P10−6 P3d。 [第二阶段报告](STAGE2_REPORT.md) 保留外审前的原始判断与执行偏差。连续 38/38 次独立盲审零差异按项目方签收口径记录。

[只读复核程序](../verify_release.py) 默认仅核主机收据。具备两份独立回传的复核方可在仓库根目录执行 `python3 -B atom/verify_release.py --sandbox <隔离区根目录>`，逐字段重比。
