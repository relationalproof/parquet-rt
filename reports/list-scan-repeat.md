# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/387eb04481fb2d537a5d6e2fbf1bc58d7266079b) · [Raw nanoseconds](../results/list-scan-repeat.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.399× | 1.095× | 1.397× | 1.241× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.858× | 2.129× | 1.518× | 2.000× |
| list-sorted plain none | half | 32 | 147,456 | 2.700× | 1.954× | 1.783× | 3.141× |
| list-sorted plain snappy | absent | 0 | 0 | 1.664× | 1.646× | 1.648× | 1.653× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.447× | 2.255× | 1.539× | 1.726× |
| list-sorted plain snappy | half | 32 | 147,456 | 2.652× | 1.635× | 1.965× | 1.769× |
| list-sorted delta none | absent | 0 | 0 | 1.715× | 1.398× | 1.440× | 1.499× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.730× | 1.505× | 1.439× | 1.476× |
| list-sorted delta none | half | 32 | 147,456 | 3.279× | 1.735× | 1.816× | 1.825× |
| list-sorted delta snappy | absent | 0 | 0 | 1.512× | 1.567× | 1.686× | 1.028× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 1.600× | 1.504× | 1.531× | 1.597× |
| list-sorted delta snappy | half | 32 | 147,456 | 3.586× | 1.677× | 1.986× | 1.872× |
| list-permuted plain none | absent | 0 | 0 | 1.022× | 1.374× | 1.470× | 1.394× |
| list-permuted plain none | narrow | 64 | 2,304 | 1.925× | 1.799× | 1.708× | 2.014× |
| list-permuted plain none | half | 64 | 147,456 | 2.614× | 1.612× | 1.579× | 1.595× |
| list-permuted plain snappy | absent | 0 | 0 | 1.412× | 1.448× | 1.328× | 1.540× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 1.514× | 1.369× | 1.443× | 1.475× |
| list-permuted plain snappy | half | 64 | 147,456 | 1.918× | 1.456× | 1.533× | 1.413× |
| list-permuted delta none | absent | 0 | 0 | 1.480× | 1.371× | 1.490× | 1.460× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.664× | 1.649× | 1.601× | 1.614× |
| list-permuted delta none | half | 64 | 147,456 | 2.504× | 1.626× | 1.637× | 1.753× |
| list-permuted delta snappy | absent | 0 | 0 | 1.457× | 1.461× | 1.495× | 1.519× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.566× | 1.532× | 1.449× | 1.554× |
| list-permuted delta snappy | half | 64 | 147,456 | 2.505× | 1.577× | 1.634× | 1.646× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.690× | 1.022× |
| reuse | 24/24 | 1.572× | 1.095× |
| both-tuned | 24/24 | 1.536× | 1.328× |
| glibc-only | 24/24 | 1.596× | 1.028× |
| all | 96/96 | 1.596× | 1.022× |

parquet-rt led in every round and overall for 92/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | narrow | both-tuned | 1.518× | 0.977× | 1.546× | 2.591× |
| list-sorted delta snappy | absent | glibc-only | 1.028× | 1.170× | 0.944× | 1.432× |
| list-permuted plain none | absent | default | 1.022× | 0.997× | 1.017× | 1.411× |
| list-permuted delta snappy | narrow | glibc-only | 1.554× | 0.974× | 1.543× | 1.564× |
