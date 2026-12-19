# Multi-column INT64 versus typed arrow-rs

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/aa6739e16dedc0879ea4f9c55cc3b106f1f1d14d) · [Procedure](../perf/README.md)

Shared Ryzen AI MAX+ 395, CPU 6. Each table contains 1,048,576 required INT64
values in 1,024 uncompressed V1 PLAIN pages. Row groups contain 8,192 rows.
As column count increases, row group count falls from 64 to 1. Each file
still contains 128 column chunks. Both readers use the same arrow-rs file.

Ratios are arrow-rs median time divided by parquet-rt median time. Above 1
favors parquet-rt. Each round uses 6 warmups and 12 measured calls. The strict
check requires a lead in every pooled cell. The last column of the second
table counts comparisons that also led in each individual round.

## Fixed payload and page count

Rattle leads in 28 of 32 comparisons. [Raw samples](../results/widths.csv)

| Case | Op | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 2 columns | read | 9.317× | 4.348× | 4.398× | 3.495× |
| 2 columns | write | 5.884× | 6.019× | 5.599× | 3.935× |
| 8 columns | read | 7.051× | 3.978× | 3.783× | 4.629× |
| 8 columns | write | 5.400× | 5.637× | 6.465× | 3.284× |
| 32 columns | read | 1.076× | 3.772× | 0.929× | 0.961× |
| 32 columns | write | 4.872× | 4.442× | 5.898× | 5.885× |
| 128 columns | read | 1.533× | 3.382× | 0.826× | 0.767× |
| 128 columns | write | 4.702× | 3.691× | 4.697× | 4.896× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 8/8 | 7/8 | 8/8 | 8/8 | 7/8 |
| reuse | 8/8 | 8/8 | 8/8 | 8/8 | 8/8 |
| both-tuned | 6/8 | 6/8 | 6/8 | 6/8 | 6/8 |
| glibc-only | 6/8 | 6/8 | 7/8 | 6/8 | 6/8 |

**Strict check failed**

- 32 columns read (both-tuned)
- 32 columns read (glibc-only)
- 128 columns read (both-tuned)
- 128 columns read (glibc-only)
