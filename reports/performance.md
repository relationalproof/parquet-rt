# Native benchmark snapshot

[Source revision](https://github.com/relationalproof/parquet-rt/tree/40d14e11304c915f05041656f9d2d147c010557a)
· [Raw samples](../results/current.csv) · [Method](../bench.py)

AMD Ryzen AI MAX+ 395, Linux x86-64, logical CPU 6, shared machine. Median
milliseconds over 36 measurements after warmup. All cases use required INT64,
PLAIN, uncompressed, in memory, with fresh output buffers. The final column
compares throughput with the typed arrow-rs API. The last case has four
columns, the other cases have one. The small-page case uses 1,024 rows per
page instead of 16,384.

These measurements include allocation. See the [earlier allocator experiment](../results/README.md)
for an example where changing glibc settings reversed the ranking.
Hosted CI checks the recorded samples and recomputes this table. To measure
the current checkout, run `./run.sh --cpu 6 --csv samples.csv`.

| Payload | Operation | Rattle | arrow-rs typed | RecordBatch | Rattle / typed |
|---|---|---:|---:|---:|---:|
| 64KiB | read | 0.0007 | 0.0020 | 0.0027 | 2.72× |
| 64KiB | write | 0.0011 | 0.0032 | 0.0155 | 2.97× |
| 8MiB | read | 0.1465 | 0.1958 | 0.9250 | 1.34× |
| 8MiB | write | 0.1984 | 0.3391 | 0.8014 | 1.71× |
| 8MiB-small-pages | read | 0.1610 | 0.3933 | 1.2698 | 2.44× |
| 8MiB-small-pages | write | 0.1659 | 0.4114 | 1.0199 | 2.48× |
| 64MiB-single | read | 8.9805 | 10.7745 | 10.8359 | 1.20× |
| 64MiB-single | write | 11.3070 | 19.4306 | 15.6760 | 1.72× |
| 64MiB | read | 7.3069 | 10.9591 | 10.8515 | 1.50× |
| 64MiB | write | 11.7508 | 19.1613 | 17.3120 | 1.63× |
