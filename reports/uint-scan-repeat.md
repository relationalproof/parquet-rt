# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/469d5339db1b40c4b6c64844bcae2b30b4db3d29) · [Raw nanoseconds](../results/uint-scan-repeat.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.289× | 1.300× | 1.286× | 1.321× |
| sorted plain none | narrow | 2 | 2,048 | 1.295× | 1.213× | 1.242× | 1.231× |
| sorted plain none | half | 32 | 131,072 | 3.139× | 1.255× | 1.029× | 1.247× |
| sorted plain snappy | absent | 0 | 0 | 1.317× | 1.357× | 1.281× | 1.255× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.279× | 1.480× | 1.549× | 1.380× |
| sorted plain snappy | half | 32 | 131,072 | 2.033× | 1.398× | 1.520× | 1.432× |
| sorted delta none | absent | 0 | 0 | 1.362× | 1.302× | 1.336× | 1.460× |
| sorted delta none | narrow | 2 | 2,048 | 2.698× | 2.869× | 2.773× | 2.565× |
| sorted delta none | half | 32 | 131,072 | 8.252× | 3.984× | 3.909× | 3.981× |
| sorted delta snappy | absent | 0 | 0 | 1.420× | 1.408× | 1.350× | 1.368× |
| sorted delta snappy | narrow | 2 | 2,048 | 2.826× | 2.901× | 2.663× | 2.697× |
| sorted delta snappy | half | 32 | 131,072 | 7.879× | 3.734× | 3.919× | 6.093× |
| permuted plain none | absent | 0 | 0 | 1.187× | 1.252× | 1.175× | 1.273× |
| permuted plain none | narrow | 64 | 2,048 | 1.441× | 1.405× | 1.292× | 1.250× |
| permuted plain none | half | 64 | 131,072 | 4.686× | 1.307× | 1.522× | 1.631× |
| permuted plain snappy | absent | 0 | 0 | 1.271× | 1.318× | 1.340× | 1.370× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.469× | 1.430× | 1.549× | 1.523× |
| permuted plain snappy | half | 64 | 131,072 | 1.928× | 1.432× | 1.493× | 1.572× |
| permuted delta none | absent | 0 | 0 | 2.124× | 1.587× | 1.569× | 1.468× |
| permuted delta none | narrow | 64 | 2,048 | 1.565× | 1.991× | 1.612× | 1.660× |
| permuted delta none | half | 64 | 131,072 | 2.708× | 2.186× | 1.597× | 1.559× |
| permuted delta snappy | absent | 0 | 0 | 0.952× | 1.360× | 1.496× | 1.405× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.496× | 1.469× | 1.366× | 1.563× |
| permuted delta snappy | half | 64 | 131,072 | 2.458× | 1.461× | 1.496× | 1.421× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 23/24 | 1.531× | 0.952× |
| reuse | 24/24 | 1.419× | 1.213× |
| both-tuned | 24/24 | 1.496× | 1.029× |
| glibc-only | 24/24 | 1.446× | 1.231× |
| all | 95/96 | 1.465× | 0.952× |

parquet-rt led in every round and overall for 93/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted plain none | narrow | glibc-only | 1.231× | 0.912× | 1.259× | 1.300× |
| sorted plain none | half | both-tuned | 1.029× | 1.075× | 0.871× | 1.318× |
| permuted delta snappy | absent | default | 0.952× | 1.011× | 0.924× | 1.320× |
