# Fresh contiguous buffer diagnostics

[Driver](https://github.com/relationalproof/parquet-rt/tree/c87a486) · [Samples](../results/growth.csv) · [Method](../perf/README.md#fresh-output-diagnostics)

CPU 6, uncompressed required INT64. Medians pool 36 timings after 6 warmups per process. Worst includes warmup. Throughput is relative to typed arrow-rs with tuned glibc. Both Rattle modes use the stock heap.

Faults and system CPU are medians of **whole process** totals including input, warmup, allocation, output and teardown. They cannot be attributed to individual timed calls.

| Case | Op | Mode | Median ms | Worst ms | Speed | Minor faults | System ms |
|---|---|---|---:|---:|---:|---:|---:|
| 64MiB-single | read | direct | 15.258 | 19.845 | 0.512× | 327,754 | 251.91 |
| 64MiB-single | read | grow | 5.739 | 7.634 | 1.362× | 35,704 | 90.27 |
| 64MiB-single | read | typed-glibc | 7.819 | 17.792 | 1.000× | 49,368 | 65.38 |
| 64MiB-single | write | direct | 18.897 | 30.312 | 0.514× | 327,808 | 261.90 |
| 64MiB-single | write | grow | 8.455 | 13.179 | 1.149× | 38,007 | 97.22 |
| 64MiB-single | write | typed-glibc | 9.719 | 18.776 | 1.000× | 49,467 | 67.02 |
| 64MiB | read | direct | 11.244 | 17.628 | 0.738× | 188,509 | 177.28 |
| 64MiB | read | grow | 6.238 | 7.778 | 1.330× | 37,990 | 84.81 |
| 64MiB | read | typed-glibc | 8.298 | 18.138 | 1.000× | 49,366 | 73.74 |
| 64MiB | write | direct | 20.394 | 23.753 | 0.493× | 327,810 | 315.76 |
| 64MiB | write | grow | 7.645 | 10.470 | 1.316× | 38,010 | 93.03 |
| 64MiB | write | typed-glibc | 10.058 | 19.527 | 1.000× | 49,465 | 75.26 |
