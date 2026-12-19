# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/52664a0) · [Procedure and heap tradeoffs](../perf/README.md)

Ratios are Rattle throughput divided by low-level arrow-rs throughput.
Above 1 is faster. Shared Ryzen AI MAX+ 395, CPU 6, uncompressed required
INT64 only. Default and reuse use the stock heap. Both tuned uses an isolated
Rattle heap overlay and tuned glibc. The last column tunes only glibc.

The strict check compares pooled medians using 36 measured iterations
per cell and engine. A tie or loss in any pooled cell fails that matrix.
The second table counts wins per round of 12 samples and cases that won
in every round. These counts show variability and do not change acceptance.

## Contiguous buffers

Rattle leads in 36 of 40 comparisons. [Raw samples](../results/allocator-matrix.csv)

| Case | Op | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 64KiB | read | 2.441× | 2.318× | 2.767× | 2.663× |
| 64KiB | write | 2.596× | 2.088× | 2.666× | 2.769× |
| 8MiB | read | 2.400× | 1.826× | 2.453× | 2.248× |
| 8MiB | write | 2.981× | 9.082× | 2.667× | 3.449× |
| 8MiB-small-pages | read | 3.908× | 5.193× | 3.371× | 1.914× |
| 8MiB-small-pages | write | 6.187× | 4.634× | 7.118× | 2.940× |
| 64MiB-single | read | 1.102× | 1.582× | 1.463× | 0.410× |
| 64MiB-single | write | 1.507× | 3.443× | 1.522× | 0.428× |
| 64MiB | read | 1.677× | 1.398× | 1.499× | 0.670× |
| 64MiB | write | 1.721× | 2.898× | 1.426× | 0.429× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| reuse | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| both-tuned | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| glibc-only | 6/10 | 6/10 | 6/10 | 6/10 | 6/10 |

**Strict check failed**

- 64MiB-single read (glibc-only)
- 64MiB-single write (glibc-only)
- 64MiB read (glibc-only)
- 64MiB write (glibc-only)

## Owned segments

Rattle leads in 30 of 30 comparisons. [Raw samples](../results/segments.csv)

Both drivers retain all owned segments. Joining is outside the timer. The segmented API has no reuse mode and has a separate acceptance check.

| Case | Op | Default | Both tuned | glibc only |
|---|---|---:|---:|---:|
| 64KiB | read | 2.451× | 2.927× | 2.942× |
| 64KiB | write | 2.883× | 3.096× | 2.777× |
| 8MiB | read | 8.885× | 2.248× | 2.668× |
| 8MiB | write | 8.913× | 3.284× | 3.774× |
| 8MiB-small-pages | read | 8.840× | 3.729× | 4.371× |
| 8MiB-small-pages | write | 7.672× | 4.415× | 4.150× |
| 64MiB-single | read | 4.461× | 1.474× | 1.707× |
| 64MiB-single | write | 3.119× | 1.577× | 1.664× |
| 64MiB | read | 3.726× | 1.552× | 1.081× |
| 64MiB | write | 3.376× | 1.541× | 1.591× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| both-tuned | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| glibc-only | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |

**Strict check passed**
