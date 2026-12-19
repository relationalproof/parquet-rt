# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/7769415) · [Procedure and heap tradeoffs](../perf/README.md)

Ratios are Rattle throughput divided by low-level arrow-rs throughput.
Above 1 is faster. One shared Ryzen AI MAX+ 395, CPU 6, 36 samples
after warmup per cell and engine. All inputs are uncompressed required
INT64. These measurements do not cover compressed or nested data.
Default and reuse use the stock Rattle heap. Both tuned uses an isolated
heap overlay and tuned glibc. The last column tunes only glibc.

## Contiguous buffers

Rattle leads in 35 of 40 comparisons. [Raw samples](../results/allocator-matrix.csv)

| Case | Op | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 64KiB | read | 2.596× | 2.806× | 2.754× | 2.421× |
| 64KiB | write | 3.023× | 3.055× | 3.228× | 2.715× |
| 8MiB | read | 2.298× | 2.506× | 2.239× | 2.411× |
| 8MiB | write | 1.834× | 5.517× | 1.953× | 1.720× |
| 8MiB-small-pages | read | 4.212× | 3.443× | 3.176× | 2.607× |
| 8MiB-small-pages | write | 4.661× | 3.348× | 5.120× | 4.308× |
| 64MiB-single | read | 0.939× | 1.621× | 1.299× | 0.312× |
| 64MiB-single | write | 1.846× | 3.038× | 1.295× | 0.532× |
| 64MiB | read | 1.590× | 1.518× | 1.699× | 0.610× |
| 64MiB | write | 1.708× | 2.729× | 1.410× | 0.503× |

## Owned segments

Rattle leads in 26 of 30 comparisons. [Raw samples](../results/segments.csv)

Both drivers retain the entire result as owned segments. Joining is outside
the timer in both drivers. This measures a different API from the contiguous
one above. There is no reuse mode for segments.

| Case | Op | Default | Both tuned | glibc only |
|---|---|---:|---:|---:|
| 64KiB | read | 2.764× | 2.532× | 2.382× |
| 64KiB | write | 2.718× | 2.335× | 2.718× |
| 8MiB | read | 6.466× | 1.779× | 2.330× |
| 8MiB | write | 6.308× | 2.150× | 1.880× |
| 8MiB-small-pages | read | 9.155× | 4.922× | 5.777× |
| 8MiB-small-pages | write | 4.605× | 4.337× | 4.767× |
| 64MiB-single | read | 3.203× | 0.757× | 1.179× |
| 64MiB-single | write | 2.614× | 0.979× | 1.472× |
| 64MiB | read | 3.624× | 0.674× | 1.622× |
| 64MiB | write | 3.048× | 0.881× | 1.367× |
