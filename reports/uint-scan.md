# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/469d5339db1b40c4b6c64844bcae2b30b4db3d29) · [Raw nanoseconds](../results/uint-scan.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.311× | 1.325× | 1.328× | 1.352× |
| sorted plain none | narrow | 2 | 2,048 | 1.293× | 1.236× | 1.328× | 1.270× |
| sorted plain none | half | 32 | 131,072 | 3.075× | 1.231× | 1.342× | 1.350× |
| sorted plain snappy | absent | 0 | 0 | 1.365× | 1.425× | 1.290× | 1.353× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.366× | 1.454× | 1.393× | 1.328× |
| sorted plain snappy | half | 32 | 131,072 | 1.998× | 1.285× | 1.532× | 1.484× |
| sorted delta none | absent | 0 | 0 | 1.379× | 1.397× | 1.317× | 1.403× |
| sorted delta none | narrow | 2 | 2,048 | 2.749× | 2.830× | 2.644× | 2.524× |
| sorted delta none | half | 32 | 131,072 | 8.649× | 4.098× | 3.908× | 3.868× |
| sorted delta snappy | absent | 0 | 0 | 1.305× | 1.519× | 1.253× | 1.391× |
| sorted delta snappy | narrow | 2 | 2,048 | 2.726× | 2.824× | 2.466× | 2.769× |
| sorted delta snappy | half | 32 | 131,072 | 8.061× | 3.664× | 4.089× | 3.983× |
| permuted plain none | absent | 0 | 0 | 1.304× | 1.321× | 1.308× | 1.260× |
| permuted plain none | narrow | 64 | 2,048 | 1.323× | 1.242× | 1.293× | 1.263× |
| permuted plain none | half | 64 | 131,072 | 2.662× | 1.209× | 1.280× | 1.239× |
| permuted plain snappy | absent | 0 | 0 | 1.349× | 1.349× | 1.391× | 1.369× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.468× | 1.452× | 1.420× | 1.493× |
| permuted plain snappy | half | 64 | 131,072 | 1.858× | 1.426× | 1.526× | 1.508× |
| permuted delta none | absent | 0 | 0 | 1.301× | 1.355× | 1.350× | 1.310× |
| permuted delta none | narrow | 64 | 2,048 | 1.556× | 1.607× | 1.399× | 1.661× |
| permuted delta none | half | 64 | 131,072 | 2.808× | 1.484× | 1.626× | 1.542× |
| permuted delta snappy | absent | 0 | 0 | 1.601× | 1.342× | 1.379× | 1.362× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.392× | 1.350× | 1.395× | 1.428× |
| permuted delta snappy | half | 64 | 131,072 | 2.262× | 1.406× | 1.412× | 1.363× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.512× | 1.293× |
| reuse | 24/24 | 1.401× | 1.209× |
| both-tuned | 24/24 | 1.392× | 1.253× |
| glibc-only | 24/24 | 1.380× | 1.239× |
| all | 96/96 | 1.394× | 1.209× |

parquet-rt led in every round and overall for 94/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted plain none | narrow | default | 1.293× | 0.942× | 1.353× | 1.355× |
| permuted plain none | narrow | reuse | 1.242× | 1.267× | 1.263× | 0.955× |
