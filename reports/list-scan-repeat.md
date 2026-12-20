# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/959b2fd75b3c1bb361b6d6b47edf577aae2a55b1) · [Raw nanoseconds](../results/list-scan-repeat.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.530× | 1.492× | 1.405× | 1.516× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.782× | 1.796× | 1.721× | 1.702× |
| list-sorted plain none | half | 32 | 147,456 | 3.722× | 1.699× | 1.933× | 1.859× |
| list-sorted plain snappy | absent | 0 | 0 | 1.608× | 1.579× | 1.486× | 1.487× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.783× | 1.651× | 1.653× | 1.654× |
| list-sorted plain snappy | half | 32 | 147,456 | 4.119× | 2.241× | 2.135× | 1.893× |
| list-sorted delta none | absent | 0 | 0 | 1.566× | 1.631× | 1.603× | 1.567× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.818× | 1.584× | 1.593× | 1.628× |
| list-sorted delta none | half | 32 | 147,456 | 4.689× | 1.707× | 1.864× | 1.806× |
| list-sorted delta snappy | absent | 0 | 0 | 1.723× | 1.575× | 1.612× | 1.608× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 1.572× | 1.620× | 1.573× | 1.580× |
| list-sorted delta snappy | half | 32 | 147,456 | 3.666× | 1.698× | 1.848× | 1.840× |
| list-permuted plain none | absent | 0 | 0 | 1.378× | 1.407× | 1.422× | 1.426× |
| list-permuted plain none | narrow | 64 | 2,304 | 1.658× | 2.068× | 1.656× | 1.706× |
| list-permuted plain none | half | 64 | 147,456 | 3.108× | 1.610× | 1.817× | 1.879× |
| list-permuted plain snappy | absent | 0 | 0 | 1.492× | 1.533× | 1.395× | 1.423× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 1.493× | 1.442× | 1.473× | 1.532× |
| list-permuted plain snappy | half | 64 | 147,456 | 2.318× | 1.407× | 1.375× | 1.510× |
| list-permuted delta none | absent | 0 | 0 | 1.532× | 1.537× | 1.538× | 1.512× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.621× | 1.686× | 1.724× | 1.574× |
| list-permuted delta none | half | 64 | 147,456 | 3.060× | 1.701× | 1.115× | 1.705× |
| list-permuted delta snappy | absent | 0 | 0 | 1.098× | 1.818× | 1.755× | 1.740× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.548× | 2.279× | 1.525× | 1.580× |
| list-permuted delta snappy | half | 64 | 147,456 | 2.612× | 1.488× | 1.538× | 1.667× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.690× | 1.098× |
| reuse | 24/24 | 1.625× | 1.407× |
| both-tuned | 24/24 | 1.598× | 1.115× |
| glibc-only | 24/24 | 1.618× | 1.423× |
| all | 96/96 | 1.620× | 1.098× |

parquet-rt led in every round and overall for 94/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-permuted plain snappy | narrow | glibc-only | 1.532× | 1.653× | 1.785× | 0.868× |
| list-permuted delta snappy | absent | default | 1.098× | 2.036× | 1.100× | 0.969× |
