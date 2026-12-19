# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/19b2e0d51e0c49e271ad4e5a864079b5184fd253) · [Raw nanoseconds](../results/uint-scan-repeat.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.305× | 1.322× | 1.333× | 1.365× |
| sorted plain none | narrow | 2 | 2,048 | 1.212× | 1.243× | 1.254× | 1.224× |
| sorted plain none | half | 32 | 131,072 | 3.342× | 1.220× | 1.391× | 1.600× |
| sorted plain snappy | absent | 0 | 0 | 1.394× | 1.368× | 1.382× | 1.338× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.424× | 1.423× | 1.428× | 1.409× |
| sorted plain snappy | half | 32 | 131,072 | 2.027× | 1.313× | 1.426× | 1.410× |
| sorted delta none | absent | 0 | 0 | 1.388× | 1.436× | 1.400× | 1.402× |
| sorted delta none | narrow | 2 | 2,048 | 2.741× | 2.868× | 2.805× | 2.754× |
| sorted delta none | half | 32 | 131,072 | 8.894× | 4.069× | 3.761× | 4.108× |
| sorted delta snappy | absent | 0 | 0 | 1.650× | 1.369× | 1.428× | 1.412× |
| sorted delta snappy | narrow | 2 | 2,048 | 2.688× | 2.439× | 2.807× | 3.028× |
| sorted delta snappy | half | 32 | 131,072 | 8.170× | 3.946× | 4.191× | 3.939× |
| permuted plain none | absent | 0 | 0 | 1.227× | 1.322× | 1.348× | 1.384× |
| permuted plain none | narrow | 64 | 2,048 | 1.264× | 1.229× | 1.295× | 1.265× |
| permuted plain none | half | 64 | 131,072 | 3.209× | 1.479× | 1.369× | 1.580× |
| permuted plain snappy | absent | 0 | 0 | 1.315× | 1.456× | 1.348× | 1.233× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.686× | 1.833× | 1.480× | 1.595× |
| permuted plain snappy | half | 64 | 131,072 | 2.418× | 1.611× | 1.412× | 1.328× |
| permuted delta none | absent | 0 | 0 | 1.319× | 1.403× | 1.384× | 1.527× |
| permuted delta none | narrow | 64 | 2,048 | 1.153× | 1.161× | 1.050× | 1.139× |
| permuted delta none | half | 64 | 131,072 | 2.006× | 0.978× | 1.187× | 1.185× |
| permuted delta snappy | absent | 0 | 0 | 1.405× | 1.388× | 1.452× | 1.317× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.124× | 1.067× | 1.222× | 1.154× |
| permuted delta snappy | half | 64 | 131,072 | 1.837× | 0.983× | 1.057× | 1.019× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.537× | 1.124× |
| reuse | 22/24 | 1.379× | 0.978× |
| both-tuned | 24/24 | 1.388× | 1.050× |
| glibc-only | 24/24 | 1.393× | 1.019× |
| all | 94/96 | 1.397× | 0.978× |

parquet-rt led in every round and overall for 90/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| permuted plain snappy | absent | glibc-only | 1.233× | 1.482× | 1.182× | 0.946× |
| permuted delta none | narrow | both-tuned | 1.050× | 1.134× | 0.839× | 1.206× |
| permuted delta none | half | reuse | 0.978× | 0.970× | 0.963× | 0.985× |
| permuted delta snappy | narrow | reuse | 1.067× | 1.019× | 1.193× | 0.942× |
| permuted delta snappy | half | reuse | 0.983× | 1.003× | 0.922× | 0.961× |
| permuted delta snappy | half | glibc-only | 1.019× | 0.925× | 1.371× | 0.980× |
