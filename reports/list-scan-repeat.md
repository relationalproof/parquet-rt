# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/d7dc2422e3b21c00798705e162f6c30f8bbe17fa) · [Raw nanoseconds](../results/list-scan-repeat.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.612× | 1.600× | 2.303× | 1.586× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.267× | 1.168× | 1.178× | 1.167× |
| list-sorted plain none | half | 32 | 147,456 | 2.242× | 1.293× | 1.268× | 1.333× |
| list-sorted plain snappy | absent | 0 | 0 | 1.350× | 1.604× | 1.683× | 1.478× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.123× | 1.067× | 1.217× | 0.858× |
| list-sorted plain snappy | half | 32 | 147,456 | 1.408× | 0.861× | 0.878× | 1.031× |
| list-sorted delta none | absent | 0 | 0 | 1.424× | 1.463× | 1.294× | 1.446× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.171× | 1.155× | 1.165× | 1.155× |
| list-sorted delta none | half | 32 | 147,456 | 1.553× | 1.269× | 1.302× | 1.356× |
| list-sorted delta snappy | absent | 0 | 0 | 1.663× | 1.671× | 1.666× | 1.589× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 1.405× | 1.113× | 1.155× | 0.802× |
| list-sorted delta snappy | half | 32 | 147,456 | 3.452× | 0.780× | 1.331× | 1.108× |
| list-permuted plain none | absent | 0 | 0 | 2.161× | 1.337× | 0.960× | 1.683× |
| list-permuted plain none | narrow | 64 | 2,304 | 0.951× | 1.056× | 1.678× | 1.288× |
| list-permuted plain none | half | 64 | 147,456 | 1.736× | 1.024× | 1.013× | 1.183× |
| list-permuted plain snappy | absent | 0 | 0 | 1.657× | 1.604× | 1.675× | 1.660× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 0.860× | 0.888× | 0.831× | 1.048× |
| list-permuted plain snappy | half | 64 | 147,456 | 1.245× | 0.902× | 0.902× | 0.954× |
| list-permuted delta none | absent | 0 | 0 | 1.311× | 1.365× | 1.635× | 1.438× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.066× | 1.052× | 1.075× | 1.063× |
| list-permuted delta none | half | 64 | 147,456 | 1.717× | 0.787× | 1.232× | 1.231× |
| list-permuted delta snappy | absent | 0 | 0 | 1.376× | 1.412× | 1.425× | 1.369× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.033× | 1.002× | 1.064× | 1.087× |
| list-permuted delta snappy | half | 64 | 147,456 | 1.760× | 1.117× | 1.181× | 1.187× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 22/24 | 1.406× | 0.860× |
| reuse | 19/24 | 1.136× | 0.780× |
| both-tuned | 20/24 | 1.225× | 0.831× |
| glibc-only | 21/24 | 1.209× | 0.802× |
| all | 82/96 | 1.268× | 0.780× |

parquet-rt led in every round and overall for 64/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | absent | default | 1.612× | 0.970× | 1.620× | 1.666× |
| list-sorted plain none | absent | both-tuned | 2.303× | 2.319× | 0.916× | 2.498× |
| list-sorted plain snappy | absent | reuse | 1.604× | 0.924× | 1.654× | 1.600× |
| list-sorted plain snappy | narrow | default | 1.123× | 0.618× | 1.130× | 1.124× |
| list-sorted plain snappy | narrow | glibc-only | 0.858× | 0.843× | 0.860× | 0.870× |
| list-sorted plain snappy | half | reuse | 0.861× | 0.652× | 0.850× | 0.894× |
| list-sorted plain snappy | half | both-tuned | 0.878× | 0.796× | 1.135× | 0.980× |
| list-sorted plain snappy | half | glibc-only | 1.031× | 1.021× | 0.920× | 1.296× |
| list-sorted delta none | narrow | default | 1.171× | 1.102× | 1.193× | 0.854× |
| list-sorted delta none | narrow | reuse | 1.155× | 1.153× | 2.005× | 0.747× |
| list-sorted delta snappy | narrow | default | 1.405× | 1.610× | 1.639× | 0.740× |
| list-sorted delta snappy | narrow | glibc-only | 0.802× | 1.157× | 1.059× | 0.803× |
| list-sorted delta snappy | half | reuse | 0.780× | 1.176× | 0.764× | 1.169× |
| list-permuted plain none | absent | both-tuned | 0.960× | 0.958× | 0.969× | 1.302× |
| list-permuted plain none | narrow | default | 0.951× | 0.684× | 1.041× | 1.495× |
| list-permuted plain none | narrow | reuse | 1.056× | 1.099× | 1.677× | 0.579× |
| list-permuted plain none | half | reuse | 1.024× | 0.960× | 1.063× | 1.002× |
| list-permuted plain none | half | both-tuned | 1.013× | 1.145× | 0.844× | 0.847× |
| list-permuted plain snappy | absent | both-tuned | 1.675× | 1.658× | 0.903× | 2.321× |
| list-permuted plain snappy | narrow | default | 0.860× | 1.394× | 0.824× | 0.727× |
| list-permuted plain snappy | narrow | reuse | 0.888× | 0.988× | 1.489× | 0.865× |
| list-permuted plain snappy | narrow | both-tuned | 0.831× | 0.854× | 0.823× | 0.812× |
| list-permuted plain snappy | narrow | glibc-only | 1.048× | 0.849× | 1.518× | 1.143× |
| list-permuted plain snappy | half | reuse | 0.902× | 0.897× | 0.912× | 0.899× |
| list-permuted plain snappy | half | both-tuned | 0.902× | 0.910× | 0.920× | 0.889× |
| list-permuted plain snappy | half | glibc-only | 0.954× | 0.991× | 0.940× | 0.952× |
| list-permuted delta none | narrow | default | 1.066× | 1.102× | 0.766× | 1.708× |
| list-permuted delta none | narrow | reuse | 1.052× | 1.073× | 0.776× | 1.064× |
| list-permuted delta none | narrow | both-tuned | 1.075× | 0.770× | 1.230× | 1.125× |
| list-permuted delta none | narrow | glibc-only | 1.063× | 0.867× | 1.652× | 1.105× |
| list-permuted delta none | half | reuse | 0.787× | 1.159× | 0.973× | 1.077× |
| list-permuted delta snappy | narrow | reuse | 1.002× | 1.067× | 1.004× | 0.617× |
