# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/ed7cb3150a138c0b475c88efe46466f6f64d5a64) · [Raw nanoseconds](../results/list-scan-repeat.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 2.037× | 2.255× | 1.457× | 1.099× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.692× | 1.588× | 1.570× | 1.582× |
| list-sorted plain none | half | 32 | 147,456 | 3.126× | 1.786× | 2.180× | 2.179× |
| list-sorted plain snappy | absent | 0 | 0 | 1.715× | 1.361× | 1.295× | 2.307× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.826× | 2.051× | 1.584× | 1.288× |
| list-sorted plain snappy | half | 32 | 147,456 | 3.614× | 1.292× | 1.483× | 1.922× |
| list-sorted delta none | absent | 0 | 0 | 2.255× | 1.384× | 1.663× | 1.699× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.621× | 1.522× | 0.957× | 1.502× |
| list-sorted delta none | half | 32 | 147,456 | 3.598× | 1.650× | 1.783× | 1.847× |
| list-sorted delta snappy | absent | 0 | 0 | 1.908× | 1.681× | 1.628× | 1.651× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 0.962× | 1.567× | 1.576× | 1.547× |
| list-sorted delta snappy | half | 32 | 147,456 | 3.844× | 1.722× | 2.079× | 1.879× |
| list-permuted plain none | absent | 0 | 0 | 1.371× | 1.290× | 0.970× | 1.648× |
| list-permuted plain none | narrow | 64 | 2,304 | 1.619× | 2.404× | 1.559× | 1.578× |
| list-permuted plain none | half | 64 | 147,456 | 2.174× | 1.516× | 1.691× | 1.781× |
| list-permuted plain snappy | absent | 0 | 0 | 1.318× | 1.669× | 1.644× | 1.666× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 1.615× | 1.153× | 1.293× | 1.852× |
| list-permuted plain snappy | half | 64 | 147,456 | 2.136× | 1.441× | 1.892× | 1.486× |
| list-permuted delta none | absent | 0 | 0 | 1.679× | 1.339× | 2.208× | 1.689× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.485× | 1.507× | 2.165× | 1.465× |
| list-permuted delta none | half | 64 | 147,456 | 3.137× | 1.439× | 2.464× | 1.592× |
| list-permuted delta snappy | absent | 0 | 0 | 1.652× | 1.641× | 1.029× | 2.145× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.314× | 1.509× | 1.869× | 1.239× |
| list-permuted delta snappy | half | 64 | 147,456 | 3.486× | 2.249× | 1.952× | 1.649× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 23/24 | 1.770× | 0.962× |
| reuse | 24/24 | 1.545× | 1.153× |
| both-tuned | 22/24 | 1.636× | 0.957× |
| glibc-only | 24/24 | 1.650× | 1.099× |
| all | 93/96 | 1.649× | 0.957× |

parquet-rt led in every round and overall for 84/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | absent | glibc-only | 1.099× | 1.097× | 0.913× | 1.621× |
| list-sorted plain none | narrow | reuse | 1.588× | 0.972× | 1.603× | 1.604× |
| list-sorted plain snappy | absent | default | 1.715× | 0.926× | 2.170× | 1.720× |
| list-sorted delta none | narrow | both-tuned | 0.957× | 0.951× | 0.946× | 1.567× |
| list-sorted delta snappy | narrow | default | 0.962× | 1.422× | 0.936× | 1.453× |
| list-permuted plain none | absent | both-tuned | 0.970× | 1.662× | 0.932× | 0.919× |
| list-permuted plain none | narrow | both-tuned | 1.559× | 1.606× | 0.935× | 2.795× |
| list-permuted plain none | narrow | glibc-only | 1.578× | 0.994× | 1.698× | 1.345× |
| list-permuted plain snappy | absent | default | 1.318× | 1.405× | 1.393× | 0.911× |
| list-permuted delta none | narrow | glibc-only | 1.465× | 1.420× | 0.960× | 2.371× |
| list-permuted delta snappy | narrow | default | 1.314× | 1.502× | 1.554× | 0.973× |
| list-permuted delta snappy | narrow | glibc-only | 1.239× | 0.946× | 1.164× | 1.935× |
