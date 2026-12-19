# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/8d900811df7263d5e8d1848bd302c82591c294cf) · [Raw nanoseconds](../results/uint-scan.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.288× | 1.353× | 1.256× | 1.387× |
| sorted plain none | narrow | 2 | 2,048 | 1.197× | 1.181× | 1.271× | 1.255× |
| sorted plain none | half | 32 | 131,072 | 3.302× | 1.256× | 1.380× | 1.389× |
| sorted plain snappy | absent | 0 | 0 | 1.346× | 1.362× | 1.342× | 1.373× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.363× | 1.329× | 1.413× | 1.405× |
| sorted plain snappy | half | 32 | 131,072 | 2.157× | 1.363× | 1.666× | 1.470× |
| sorted delta none | absent | 0 | 0 | 1.398× | 1.464× | 1.513× | 1.470× |
| sorted delta none | narrow | 2 | 2,048 | 1.116× | 1.040× | 1.098× | 1.050× |
| sorted delta none | half | 32 | 131,072 | 2.586× | 0.991× | 1.077× | 1.101× |
| sorted delta snappy | absent | 0 | 0 | 1.503× | 1.428× | 1.411× | 1.418× |
| sorted delta snappy | narrow | 2 | 2,048 | 1.067× | 1.119× | 1.037× | 1.103× |
| sorted delta snappy | half | 32 | 131,072 | 2.224× | 0.983× | 1.086× | 1.112× |
| permuted plain none | absent | 0 | 0 | 1.283× | 1.343× | 1.354× | 1.389× |
| permuted plain none | narrow | 64 | 2,048 | 1.273× | 1.242× | 1.259× | 1.234× |
| permuted plain none | half | 64 | 131,072 | 2.862× | 1.267× | 1.413× | 1.235× |
| permuted plain snappy | absent | 0 | 0 | 1.376× | 1.388× | 1.365× | 1.390× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.537× | 1.484× | 1.501× | 1.501× |
| permuted plain snappy | half | 64 | 131,072 | 3.420× | 1.394× | 1.510× | 1.434× |
| permuted delta none | absent | 0 | 0 | 1.505× | 1.579× | 1.599× | 1.696× |
| permuted delta none | narrow | 64 | 2,048 | 1.169× | 0.887× | 0.934× | 1.066× |
| permuted delta none | half | 64 | 131,072 | 1.962× | 0.994× | 1.279× | 1.079× |
| permuted delta snappy | absent | 0 | 0 | 1.737× | 1.252× | 1.524× | 1.672× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.062× | 1.059× | 1.460× | 1.091× |
| permuted delta snappy | half | 64 | 131,072 | 1.436× | 1.635× | 1.229× | 1.176× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.417× | 1.062× |
| reuse | 20/24 | 1.298× | 0.887× |
| both-tuned | 23/24 | 1.360× | 0.934× |
| glibc-only | 24/24 | 1.380× | 1.050× |
| all | 91/96 | 1.362× | 0.887× |

parquet-rt led in every round and overall for 82/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted plain none | absent | glibc-only | 1.387× | 0.937× | 1.373× | 2.255× |
| sorted delta none | narrow | glibc-only | 1.050× | 1.054× | 1.093× | 0.919× |
| sorted delta none | half | reuse | 0.991× | 0.959× | 1.039× | 1.016× |
| sorted delta snappy | narrow | reuse | 1.119× | 1.208× | 0.990× | 1.123× |
| sorted delta snappy | narrow | both-tuned | 1.037× | 1.029× | 0.936× | 1.065× |
| sorted delta snappy | half | reuse | 0.983× | 1.010× | 0.962× | 0.972× |
| sorted delta snappy | half | both-tuned | 1.086× | 1.113× | 1.143× | 0.988× |
| permuted delta none | narrow | reuse | 0.887× | 1.152× | 0.859× | 1.131× |
| permuted delta none | narrow | both-tuned | 0.934× | 0.855× | 0.988× | 1.245× |
| permuted delta none | narrow | glibc-only | 1.066× | 1.290× | 0.988× | 1.138× |
| permuted delta none | half | reuse | 0.994× | 0.842× | 1.328× | 1.190× |
| permuted delta none | half | glibc-only | 1.079× | 1.328× | 0.922× | 0.993× |
| permuted delta snappy | narrow | default | 1.062× | 0.909× | 0.915× | 1.118× |
| permuted delta snappy | half | both-tuned | 1.229× | 1.410× | 1.285× | 0.829× |
