# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/77d832e) · [Procedure and heap tradeoffs](../perf/README.md)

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
| 64KiB | read | 2.490× | 2.934× | 2.865× | 3.050× |
| 64KiB | write | 3.186× | 3.121× | 3.054× | 2.968× |
| 8MiB | read | 2.087× | 2.692× | 1.987× | 2.738× |
| 8MiB | write | 3.686× | 7.748× | 4.119× | 2.514× |
| 8MiB-small-pages | read | 3.505× | 3.803× | 4.278× | 3.368× |
| 8MiB-small-pages | write | 5.075× | 6.184× | 2.689× | 5.383× |
| 64MiB-single | read | 1.153× | 1.162× | 1.712× | 0.620× |
| 64MiB-single | write | 1.804× | 3.817× | 1.473× | 0.373× |
| 64MiB | read | 1.476× | 1.607× | 1.530× | 0.625× |
| 64MiB | write | 1.484× | 2.676× | 1.404× | 0.469× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| reuse | 10/10 | 9/10 | 10/10 | 10/10 | 9/10 |
| both-tuned | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| glibc-only | 6/10 | 6/10 | 6/10 | 6/10 | 6/10 |

**Strict check failed**

- 64MiB-single read (glibc-only)
- 64MiB-single write (glibc-only)
- 64MiB read (glibc-only)
- 64MiB write (glibc-only)

**64 MiB latency with only glibc tuned**

Median and nearest-rank p95 exclude warmup. Worst includes warmup. All times in ms.

| Case | Op | Engine | Median | p95 | Worst |
|---|---|---|---:|---:|---:|
| 64MiB-single | read | rattle | 11.895 | 16.365 | 17.593 |
| 64MiB-single | read | typed | 7.370 | 7.863 | 18.489 |
| 64MiB-single | write | rattle | 15.285 | 20.391 | 24.226 |
| 64MiB-single | write | typed | 5.706 | 6.197 | 27.200 |
| 64MiB | read | rattle | 10.778 | 11.719 | 17.394 |
| 64MiB | read | typed | 6.736 | 8.339 | 17.599 |
| 64MiB | write | rattle | 17.974 | 19.387 | 19.693 |
| 64MiB | write | typed | 8.438 | 9.714 | 19.689 |

## Contiguous buffers with staged growth

Rattle leads in 40 of 40 comparisons. [Raw samples](../results/growth-matrix.csv)

Fresh Rattle calls use the opt-in growth policy. Reuse still uses caller-owned buffers. This matrix is independent of the direct reservation gate. See [faults and latency](growth.md) for a separate 64 MiB run.

| Case | Op | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 64KiB | read | 2.668× | 2.539× | 2.333× | 2.508× |
| 64KiB | write | 2.715× | 3.040× | 2.586× | 2.738× |
| 8MiB | read | 1.665× | 1.644× | 1.432× | 1.835× |
| 8MiB | write | 4.224× | 10.726× | 3.496× | 3.052× |
| 8MiB-small-pages | read | 3.242× | 3.574× | 3.870× | 3.390× |
| 8MiB-small-pages | write | 7.054× | 7.490× | 6.641× | 4.763× |
| 64MiB-single | read | 3.066× | 1.350× | 1.235× | 1.484× |
| 64MiB-single | write | 5.249× | 3.404× | 1.473× | 1.492× |
| 64MiB | read | 3.220× | 1.270× | 1.110× | 1.194× |
| 64MiB | write | 5.021× | 3.011× | 1.424× | 1.514× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| reuse | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| both-tuned | 10/10 | 10/10 | 9/10 | 10/10 | 9/10 |
| glibc-only | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |

**Strict check passed**

**64 MiB latency with only glibc tuned**

Median and nearest-rank p95 exclude warmup. Worst includes warmup. All times in ms.

| Case | Op | Engine | Median | p95 | Worst |
|---|---|---|---:|---:|---:|
| 64MiB-single | read | rattle | 3.449 | 3.769 | 4.137 |
| 64MiB-single | read | typed | 5.118 | 6.432 | 14.283 |
| 64MiB-single | write | rattle | 3.756 | 4.608 | 4.726 |
| 64MiB-single | write | typed | 5.604 | 5.984 | 14.221 |
| 64MiB | read | rattle | 4.298 | 4.804 | 5.213 |
| 64MiB | read | typed | 5.130 | 6.774 | 14.856 |
| 64MiB | write | rattle | 3.823 | 4.954 | 5.778 |
| 64MiB | write | typed | 5.787 | 6.550 | 14.284 |

## Owned segments

Rattle leads in 30 of 30 comparisons. [Raw samples](../results/segments.csv)

Both drivers retain all owned segments. Joining is outside the timer. The segmented API has no reuse mode and has a separate acceptance check.

| Case | Op | Default | Both tuned | glibc only |
|---|---|---:|---:|---:|
| 64KiB | read | 3.027× | 3.213× | 3.070× |
| 64KiB | write | 3.019× | 3.178× | 2.774× |
| 8MiB | read | 13.660× | 2.511× | 2.374× |
| 8MiB | write | 21.116× | 3.378× | 3.829× |
| 8MiB-small-pages | read | 10.461× | 4.021× | 5.558× |
| 8MiB-small-pages | write | 7.472× | 6.838× | 5.364× |
| 64MiB-single | read | 3.842× | 1.479× | 1.515× |
| 64MiB-single | write | 3.116× | 1.641× | 1.471× |
| 64MiB | read | 3.735× | 1.496× | 1.411× |
| 64MiB | write | 2.715× | 1.484× | 1.689× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| both-tuned | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| glibc-only | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |

**Strict check passed**
