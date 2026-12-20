# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/51ae97c0764fc080450ff6e31b5c492b545a9414) · [Raw nanoseconds](../results/uint-scan-repeat.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.552× | 1.540× | 1.570× | 1.453× |
| sorted plain none | narrow | 2 | 2,048 | 1.401× | 1.289× | 1.335× | 1.305× |
| sorted plain none | half | 32 | 131,072 | 3.103× | 1.192× | 1.346× | 1.317× |
| sorted plain snappy | absent | 0 | 0 | 1.535× | 1.616× | 1.517× | 1.571× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.480× | 1.600× | 1.318× | 1.334× |
| sorted plain snappy | half | 32 | 131,072 | 2.040× | 1.439× | 1.372× | 1.561× |
| sorted delta none | absent | 0 | 0 | 1.598× | 1.784× | 1.547× | 1.560× |
| sorted delta none | narrow | 2 | 2,048 | 2.714× | 2.994× | 3.010× | 3.156× |
| sorted delta none | half | 32 | 131,072 | 8.275× | 4.079× | 4.060× | 3.860× |
| sorted delta snappy | absent | 0 | 0 | 1.475× | 1.518× | 1.502× | 1.625× |
| sorted delta snappy | narrow | 2 | 2,048 | 2.964× | 3.003× | 2.753× | 2.878× |
| sorted delta snappy | half | 32 | 131,072 | 8.226× | 3.906× | 3.930× | 4.062× |
| permuted plain none | absent | 0 | 0 | 1.570× | 1.525× | 1.648× | 1.426× |
| permuted plain none | narrow | 64 | 2,048 | 1.831× | 1.509× | 1.597× | 1.607× |
| permuted plain none | half | 64 | 131,072 | 3.210× | 1.291× | 1.418× | 1.459× |
| permuted plain snappy | absent | 0 | 0 | 1.644× | 1.470× | 1.517× | 1.513× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.598× | 1.495× | 1.570× | 1.529× |
| permuted plain snappy | half | 64 | 131,072 | 1.895× | 1.434× | 1.501× | 1.414× |
| permuted delta none | absent | 0 | 0 | 1.427× | 1.471× | 1.458× | 1.620× |
| permuted delta none | narrow | 64 | 2,048 | 1.610× | 1.682× | 1.660× | 1.585× |
| permuted delta none | half | 64 | 131,072 | 2.672× | 1.587× | 1.561× | 1.582× |
| permuted delta snappy | absent | 0 | 0 | 1.547× | 1.478× | 1.794× | 1.536× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.531× | 1.503× | 1.583× | 1.395× |
| permuted delta snappy | half | 64 | 131,072 | 2.186× | 1.426× | 1.381× | 1.441× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.627× | 1.401× |
| reuse | 24/24 | 1.514× | 1.192× |
| both-tuned | 24/24 | 1.554× | 1.318× |
| glibc-only | 24/24 | 1.548× | 1.305× |
| all | 96/96 | 1.561× | 1.192× |

parquet-rt led in every round and overall for 95/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted plain none | half | glibc-only | 1.317× | 1.422× | 1.373× | 0.953× |
