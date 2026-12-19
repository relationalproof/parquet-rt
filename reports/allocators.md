# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/d5f39e2) · [Procedure and heap tradeoffs](../perf/README.md)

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
| 64KiB | read | 3.067× | 2.827× | 3.088× | 2.802× |
| 64KiB | write | 2.980× | 2.468× | 2.588× | 2.312× |
| 8MiB | read | 1.846× | 1.731× | 1.698× | 1.520× |
| 8MiB | write | 1.613× | 4.679× | 1.970× | 1.882× |
| 8MiB-small-pages | read | 3.354× | 3.274× | 2.353× | 2.521× |
| 8MiB-small-pages | write | 3.765× | 2.184× | 2.479× | 2.441× |
| 64MiB-single | read | 1.236× | 1.577× | 1.602× | 0.429× |
| 64MiB-single | write | 1.898× | 3.148× | 1.360× | 0.462× |
| 64MiB | read | 1.560× | 1.339× | 1.282× | 0.650× |
| 64MiB | write | 1.682× | 2.767× | 1.268× | 0.387× |

## Owned segments

Rattle leads in 30 of 30 comparisons. [Raw samples](../results/segments.csv)

Both drivers retain the entire result as owned segments. Joining is outside
the timer in both drivers. This measures a different API from the contiguous
one above. There is no reuse mode for segments.

| Case | Op | Default | Both tuned | glibc only |
|---|---|---:|---:|---:|
| 64KiB | read | 2.691× | 2.265× | 2.754× |
| 64KiB | write | 2.480× | 2.646× | 2.746× |
| 8MiB | read | 8.945× | 2.043× | 2.235× |
| 8MiB | write | 5.258× | 1.691× | 1.639× |
| 8MiB-small-pages | read | 7.970× | 4.574× | 3.470× |
| 8MiB-small-pages | write | 3.365× | 2.990× | 4.953× |
| 64MiB-single | read | 4.111× | 1.410× | 1.592× |
| 64MiB-single | write | 2.993× | 1.379× | 1.469× |
| 64MiB | read | 3.633× | 1.386× | 1.473× |
| 64MiB | write | 4.079× | 1.496× | 1.482× |

The contiguous gate still fails on both 64 MiB shapes in the glibc-only
control. The segmented gate passes on this run. The [first run](https://github.com/relationalproof/parquet-rt/blob/58f3ebb/reports/allocators.md)
used ten cached 4–8 MiB mappings in the tuned heap and had four losses
on segmented output. The new heap restores sixteen slots in that class.
The first run also lost the default contiguous 64 MiB single-column read.
Repeat the experiment on the intended hardware before drawing conclusions.
