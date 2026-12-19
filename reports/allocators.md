# Native allocator comparison

[Driver revision](https://github.com/relationalproof/parquet-rt/tree/0a476bc) · [Procedure and heap tradeoffs](../perf/README.md) · [Raw samples](../results/allocator-matrix.csv)

Ratios are Rattle throughput divided by arrow-rs typed throughput. Above
1 is faster. One shared Ryzen AI MAX+ 395, CPU 6, 36 samples after warmup,
uncompressed required INT64. This run includes the nested reader and the physical rewrite API in the binary.
The timed paths are the dense integer APIs.
Default and reuse use the stock Rattle heap. Both tuned uses an isolated
heap overlay and tuned glibc. The final column tunes only glibc.
Rattle leads in 36 of 40 cells. The strict comparison fails in four cells. The two large payloads lose
in both directions when only glibc retains large mappings.

| Case | Op | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 64KiB | read | 2.415× | 3.032× | 2.609× | 2.633× |
| 64KiB | write | 2.565× | 2.444× | 2.526× | 2.689× |
| 8MiB | read | 1.409× | 1.663× | 1.642× | 1.636× |
| 8MiB | write | 1.694× | 6.854× | 1.895× | 1.761× |
| 8MiB-small-pages | read | 2.793× | 2.570× | 3.066× | 3.061× |
| 8MiB-small-pages | write | 2.294× | 2.688× | 2.384× | 2.055× |
| 64MiB-single | read | 1.196× | 1.336× | 1.291× | 0.413× |
| 64MiB-single | write | 1.776× | 3.104× | 1.339× | 0.420× |
| 64MiB | read | 1.681× | 1.337× | 1.477× | 0.588× |
| 64MiB | write | 1.465× | 2.176× | 1.186× | 0.442× |
