# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/2177b6c) · [Procedure and heap tradeoffs](../perf/README.md)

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
| 64KiB | read | 2.745× | 2.860× | 3.082× | 3.114× |
| 64KiB | write | 3.208× | 3.223× | 3.048× | 3.181× |
| 8MiB | read | 2.912× | 3.192× | 2.284× | 1.649× |
| 8MiB | write | 2.262× | 4.070× | 1.533× | 2.263× |
| 8MiB-small-pages | read | 2.414× | 4.231× | 3.405× | 3.164× |
| 8MiB-small-pages | write | 3.910× | 6.017× | 4.866× | 4.009× |
| 64MiB-single | read | 0.945× | 1.486× | 1.383× | 0.359× |
| 64MiB-single | write | 1.784× | 2.609× | 1.312× | 0.508× |
| 64MiB | read | 1.680× | 1.487× | 1.430× | 0.670× |
| 64MiB | write | 1.781× | 2.661× | 1.423× | 0.483× |

## Owned segments

Rattle leads in 29 of 30 comparisons. [Raw samples](../results/segments.csv)

Both drivers retain the entire result as owned segments. Joining is outside
the timer in both drivers. This measures a different API from the contiguous
one above. There is no reuse mode for segments.

| Case | Op | Default | Both tuned | glibc only |
|---|---|---:|---:|---:|
| 64KiB | read | 2.155× | 2.466× | 2.305× |
| 64KiB | write | 2.747× | 2.628× | 2.570× |
| 8MiB | read | 6.702× | 1.892× | 2.111× |
| 8MiB | write | 5.641× | 2.018× | 2.099× |
| 8MiB-small-pages | read | 9.251× | 2.929× | 3.503× |
| 8MiB-small-pages | write | 4.043× | 2.336× | 5.540× |
| 64MiB-single | read | 3.264× | 1.366× | 1.545× |
| 64MiB-single | write | 3.458× | 1.316× | 1.393× |
| 64MiB | read | 4.453× | 1.588× | 1.424× |
| 64MiB | write | 3.089× | 0.982× | 1.381× |

## Strict acceptance

Both gates fail on this run. With contiguous output, the default single-column
64 MiB read and all four 64 MiB cases in the glibc-only control fell below 1.
Contiguous reuse and simultaneous tuning won all ten comparisons each.
For segmented output, the tuned 64 MiB four-column write fell below 1.

The [previous measurement](https://github.com/relationalproof/parquet-rt/blob/2f7d5a1/reports/allocators.md)
won 36 of 40 and 30 of 30 under the same profiles. The four asymmetric
losses persisted across both measurements. The [first measurement](https://github.com/relationalproof/parquet-rt/blob/58f3ebb/reports/allocators.md)
used a different heap overlay. Results close to 1 have changed direction
between runs on this shared host.
