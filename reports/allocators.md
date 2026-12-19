# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/f7b0c33) · [Procedure and heap tradeoffs](../perf/README.md)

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
| 64KiB | read | 2.569× | 2.588× | 2.496× | 2.253× |
| 64KiB | write | 2.459× | 2.820× | 2.541× | 2.813× |
| 8MiB | read | 1.798× | 1.655× | 1.975× | 1.733× |
| 8MiB | write | 2.340× | 11.226× | 2.502× | 2.910× |
| 8MiB-small-pages | read | 3.809× | 4.473× | 3.929× | 2.915× |
| 8MiB-small-pages | write | 4.271× | 3.988× | 6.647× | 3.395× |
| 64MiB-single | read | 1.090× | 1.315× | 1.266× | 0.376× |
| 64MiB-single | write | 1.586× | 3.724× | 1.594× | 0.425× |
| 64MiB | read | 2.195× | 1.248× | 1.449× | 0.610× |
| 64MiB | write | 1.342× | 2.822× | 1.983× | 0.411× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| reuse | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| both-tuned | 10/10 | 10/10 | 10/10 | 9/10 | 9/10 |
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
| 64KiB | read | 2.593× | 2.307× | 2.294× |
| 64KiB | write | 2.774× | 2.724× | 3.143× |
| 8MiB | read | 7.943× | 1.572× | 1.786× |
| 8MiB | write | 8.691× | 2.150× | 2.739× |
| 8MiB-small-pages | read | 9.235× | 2.390× | 2.475× |
| 8MiB-small-pages | write | 3.980× | 2.981× | 3.842× |
| 64MiB-single | read | 3.563× | 1.377× | 1.393× |
| 64MiB-single | write | 3.764× | 1.539× | 1.519× |
| 64MiB | read | 3.682× | 1.294× | 1.474× |
| 64MiB | write | 3.731× | 1.748× | 1.577× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| both-tuned | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| glibc-only | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |

**Strict check passed**
