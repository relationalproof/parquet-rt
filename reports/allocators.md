# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/781626d) · [Procedure and heap tradeoffs](../perf/README.md) · [Raw samples](../results/allocator-matrix.csv)

Ratios are Rattle throughput divided by arrow-rs typed throughput. Above
1 is faster. One shared Ryzen AI MAX+ 395, CPU 6, 36 samples after warmup,
uncompressed required INT64. This run predates the additional codecs.
Default and reuse use the stock Rattle heap. Both tuned uses an isolated
heap overlay and tuned glibc. The final column tunes only glibc.
The strict comparison fails in four cells. The two large payloads lose
in both directions when only glibc retains large mappings.

| Case | Op | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 64KiB | read | 2.882× | 2.667× | 2.361× | 2.806× |
| 64KiB | write | 2.706× | 3.162× | 2.399× | 2.349× |
| 8MiB | read | 3.027× | 2.040× | 1.480× | 1.752× |
| 8MiB | write | 2.165× | 7.748× | 1.874× | 1.670× |
| 8MiB-small-pages | read | 2.821× | 2.879× | 3.038× | 3.165× |
| 8MiB-small-pages | write | 2.693× | 2.373× | 3.363× | 3.120× |
| 64MiB-single | read | 1.089× | 1.357× | 1.471× | 0.423× |
| 64MiB-single | write | 1.746× | 2.999× | 1.421× | 0.453× |
| 64MiB | read | 1.559× | 1.277× | 1.354× | 0.713× |
| 64MiB | write | 1.913× | 2.705× | 1.349× | 0.636× |
