# Multi-column INT64 versus typed arrow-rs

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/a377592356816c848098c425f466b6bad2b73c76) · [Procedure](../perf/README.md)

Shared Ryzen AI MAX+ 395, CPU 6. Each table contains 1,048,576 required INT64
values in 1,024 uncompressed V1 PLAIN pages. Row groups contain 8,192 rows.
As column count increases, row group count falls from 64 to 1. Each file
still contains 128 column chunks. Both readers use the same arrow-rs file.

Ratios are arrow-rs median time divided by parquet-rt median time. Above 1
favors parquet-rt. Each round uses 6 warmups and 12 measured calls. The strict
check requires a lead in every pooled cell. The last column of the second
table counts comparisons that also led in each individual round.

Both readers append complete columns into one owned vector. Reuse retains that vector. Writes use the same drivers as the [separate column comparison](widths.md) and are timed again.

## One column-major read buffer

Rattle leads in 32 of 32 comparisons. [Raw samples](../results/matrix.csv)

| Case | Op | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 2 columns | read | 3.765× | 4.254× | 3.967× | 3.613× |
| 2 columns | write | 5.752× | 5.495× | 6.105× | 6.200× |
| 8 columns | read | 3.673× | 4.598× | 4.264× | 3.835× |
| 8 columns | write | 5.509× | 3.826× | 4.606× | 4.766× |
| 32 columns | read | 6.568× | 3.577× | 5.360× | 4.792× |
| 32 columns | write | 6.072× | 7.113× | 2.952× | 6.057× |
| 128 columns | read | 4.109× | 4.194× | 4.611× | 4.283× |
| 128 columns | write | 5.119× | 6.770× | 4.919× | 3.866× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |
| reuse | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |
| both-tuned | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |
| glibc-only | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |

**Strict check passed**
