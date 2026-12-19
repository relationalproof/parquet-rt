# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/bab0e88) · [Procedure and heap tradeoffs](../perf/README.md)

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
| 64KiB | read | 3.016× | 2.477× | 2.344× | 2.585× |
| 64KiB | write | 2.671× | 2.491× | 2.431× | 2.574× |
| 8MiB | read | 1.918× | 1.676× | 1.662× | 2.628× |
| 8MiB | write | 2.397× | 5.388× | 2.007× | 1.776× |
| 8MiB-small-pages | read | 3.995× | 2.770× | 3.527× | 4.092× |
| 8MiB-small-pages | write | 2.733× | 3.948× | 2.772× | 4.638× |
| 64MiB-single | read | 1.188× | 1.289× | 1.374× | 0.409× |
| 64MiB-single | write | 1.593× | 3.839× | 1.645× | 0.451× |
| 64MiB | read | 1.541× | 1.470× | 1.480× | 0.626× |
| 64MiB | write | 1.642× | 1.984× | 1.408× | 0.591× |

## Owned segments

Rattle leads in 30 of 30 comparisons. [Raw samples](../results/segments.csv)

Both drivers retain the entire result as owned segments. Joining is outside
the timer in both drivers. This measures a different API from the contiguous
one above. There is no reuse mode for segments.

| Case | Op | Default | Both tuned | glibc only |
|---|---|---:|---:|---:|
| 64KiB | read | 2.628× | 2.636× | 2.691× |
| 64KiB | write | 2.549× | 2.617× | 2.518× |
| 8MiB | read | 7.804× | 1.575× | 1.982× |
| 8MiB | write | 6.211× | 1.707× | 1.917× |
| 8MiB-small-pages | read | 8.827× | 2.974× | 3.698× |
| 8MiB-small-pages | write | 6.142× | 4.930× | 2.545× |
| 64MiB-single | read | 3.728× | 1.594× | 1.522× |
| 64MiB-single | write | 3.369× | 1.468× | 1.393× |
| 64MiB | read | 3.776× | 1.593× | 1.336× |
| 64MiB | write | 3.312× | 1.490× | 1.360× |

The contiguous gate still fails on both 64 MiB shapes in the glibc-only
control. The segmented gate passes on this run. The [first run](https://github.com/relationalproof/parquet-rt/blob/58f3ebb/reports/allocators.md)
used ten cached 4–8 MiB mappings in the tuned heap and had four losses
on segmented output. The new heap restores sixteen slots in that class.
The first run also lost the default contiguous 64 MiB single-column read.
Repeat the experiment on the intended hardware before drawing conclusions.
