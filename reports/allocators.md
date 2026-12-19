# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/0a55fa8) · [Procedure and heap tradeoffs](../perf/README.md)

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
| 64KiB | read | 2.787× | 2.782× | 2.896× | 2.769× |
| 64KiB | write | 2.696× | 2.850× | 2.638× | 2.470× |
| 8MiB | read | 2.653× | 2.408× | 2.472× | 1.810× |
| 8MiB | write | 2.561× | 9.341× | 3.204× | 3.974× |
| 8MiB-small-pages | read | 3.919× | 1.920× | 3.166× | 4.632× |
| 8MiB-small-pages | write | 3.200× | 6.331× | 4.492× | 5.374× |
| 64MiB-single | read | 1.022× | 1.461× | 1.528× | 0.421× |
| 64MiB-single | write | 1.524× | 3.312× | 1.372× | 0.451× |
| 64MiB | read | 1.672× | 1.559× | 1.282× | 0.661× |
| 64MiB | write | 1.287× | 3.451× | 1.196× | 0.485× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 9/10 | 9/10 |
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
| 64KiB | read | 2.715× | 2.411× | 2.449× |
| 64KiB | write | 2.898× | 2.631× | 2.950× |
| 8MiB | read | 8.676× | 2.558× | 2.446× |
| 8MiB | write | 7.681× | 3.768× | 3.523× |
| 8MiB-small-pages | read | 7.173× | 3.929× | 3.483× |
| 8MiB-small-pages | write | 7.011× | 7.314× | 6.987× |
| 64MiB-single | read | 3.519× | 1.466× | 1.697× |
| 64MiB-single | write | 3.653× | 1.260× | 1.257× |
| 64MiB | read | 3.833× | 1.491× | 1.482× |
| 64MiB | write | 3.105× | 1.482× | 1.119× |

| Profile | Pooled | Round 1 | Round 2 | Round 3 | Every round |
|---|---:|---:|---:|---:|---:|
| default | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| both-tuned | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| glibc-only | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |

**Strict check passed**
