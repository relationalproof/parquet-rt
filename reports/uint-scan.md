# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/51ae97c0764fc080450ff6e31b5c492b545a9414) · [Raw nanoseconds](../results/uint-scan.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.389× | 1.412× | 1.515× | 1.433× |
| sorted plain none | narrow | 2 | 2,048 | 1.931× | 1.461× | 1.281× | 1.219× |
| sorted plain none | half | 32 | 131,072 | 3.085× | 1.297× | 1.450× | 1.374× |
| sorted plain snappy | absent | 0 | 0 | 1.533× | 1.619× | 1.498× | 1.526× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.424× | 1.376× | 1.345× | 1.383× |
| sorted plain snappy | half | 32 | 131,072 | 2.009× | 1.468× | 1.354× | 1.462× |
| sorted delta none | absent | 0 | 0 | 1.561× | 1.511× | 1.589× | 1.547× |
| sorted delta none | narrow | 2 | 2,048 | 2.796× | 3.150× | 3.001× | 2.846× |
| sorted delta none | half | 32 | 131,072 | 7.927× | 4.081× | 4.186× | 4.115× |
| sorted delta snappy | absent | 0 | 0 | 1.493× | 1.585× | 1.690× | 1.678× |
| sorted delta snappy | narrow | 2 | 2,048 | 2.947× | 2.788× | 4.370× | 2.859× |
| sorted delta snappy | half | 32 | 131,072 | 8.379× | 3.967× | 4.058× | 3.736× |
| permuted plain none | absent | 0 | 0 | 1.544× | 1.464× | 1.569× | 1.405× |
| permuted plain none | narrow | 64 | 2,048 | 1.629× | 1.598× | 1.621× | 1.659× |
| permuted plain none | half | 64 | 131,072 | 3.300× | 1.225× | 1.474× | 1.319× |
| permuted plain snappy | absent | 0 | 0 | 1.492× | 1.465× | 1.472× | 1.760× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.529× | 1.560× | 1.562× | 1.534× |
| permuted plain snappy | half | 64 | 131,072 | 1.712× | 1.542× | 1.491× | 1.571× |
| permuted delta none | absent | 0 | 0 | 1.558× | 1.518× | 1.605× | 1.437× |
| permuted delta none | narrow | 64 | 2,048 | 1.617× | 1.585× | 1.771× | 1.670× |
| permuted delta none | half | 64 | 131,072 | 2.578× | 1.493× | 1.528× | 1.729× |
| permuted delta snappy | absent | 0 | 0 | 1.534× | 1.540× | 1.518× | 1.597× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.536× | 1.374× | 1.485× | 1.334× |
| permuted delta snappy | half | 64 | 131,072 | 2.388× | 1.406× | 1.513× | 1.380× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.623× | 1.389× |
| reuse | 24/24 | 1.514× | 1.225× |
| both-tuned | 24/24 | 1.523× | 1.281× |
| glibc-only | 24/24 | 1.541× | 1.219× |
| all | 96/96 | 1.543× | 1.219× |

parquet-rt led in every round and overall for 95/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| permuted plain none | half | reuse | 1.225× | 1.246× | 0.984× | 1.822× |
