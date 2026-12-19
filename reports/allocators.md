# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/071fddf) · [Procedure and heap tradeoffs](../perf/README.md)

Ratios are Rattle throughput divided by low-level arrow-rs throughput.
Above 1 is faster. One shared Ryzen AI MAX+ 395, CPU 6, 36 samples
after warmup per cell and engine. All inputs are uncompressed required
INT64. These measurements do not cover compressed or nested data.
Default and reuse use the stock Rattle heap. Both tuned uses an isolated
heap overlay and tuned glibc. The last column tunes only glibc.

## Contiguous buffers

Rattle leads in 36 of 40 comparisons. [Raw samples](../results/allocator-matrix.csv)

| Case | Op | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 64KiB | read | 2.358× | 2.539× | 2.638× | 2.550× |
| 64KiB | write | 2.851× | 2.614× | 2.821× | 2.579× |
| 8MiB | read | 2.223× | 2.002× | 1.658× | 1.898× |
| 8MiB | write | 2.368× | 7.699× | 1.869× | 1.840× |
| 8MiB-small-pages | read | 5.330× | 3.563× | 3.132× | 4.494× |
| 8MiB-small-pages | write | 4.808× | 4.501× | 4.030× | 3.162× |
| 64MiB-single | read | 1.071× | 1.579× | 1.365× | 0.411× |
| 64MiB-single | write | 1.990× | 3.070× | 1.491× | 0.510× |
| 64MiB | read | 1.606× | 1.370× | 1.535× | 0.548× |
| 64MiB | write | 1.318× | 2.639× | 1.118× | 0.560× |

## Owned segments

Rattle leads in 30 of 30 comparisons. [Raw samples](../results/segments.csv)

Both drivers retain the entire result as owned segments. Joining is outside
the timer in both drivers. This measures a different API from the contiguous
one above. There is no reuse mode for segments.

| Case | Op | Default | Both tuned | glibc only |
|---|---|---:|---:|---:|
| 64KiB | read | 2.549× | 2.348× | 2.749× |
| 64KiB | write | 2.557× | 2.590× | 2.589× |
| 8MiB | read | 7.016× | 1.404× | 1.388× |
| 8MiB | write | 6.091× | 1.803× | 1.856× |
| 8MiB-small-pages | read | 8.989× | 3.185× | 2.418× |
| 8MiB-small-pages | write | 5.285× | 3.019× | 4.547× |
| 64MiB-single | read | 4.332× | 1.439× | 1.247× |
| 64MiB-single | write | 3.215× | 1.409× | 1.450× |
| 64MiB | read | 3.622× | 1.357× | 1.577× |
| 64MiB | write | 2.785× | 1.516× | 1.265× |

The contiguous gate still fails on both 64 MiB shapes in the glibc-only
control. The segmented gate passes on this run. The [first run](https://github.com/relationalproof/parquet-rt/blob/58f3ebb/reports/allocators.md)
used ten cached 4–8 MiB mappings in the tuned heap and had four losses
on segmented output. The new heap restores sixteen slots in that class.
The first run also lost the default contiguous 64 MiB single-column read.
Repeat the experiment on the intended hardware before drawing conclusions.
