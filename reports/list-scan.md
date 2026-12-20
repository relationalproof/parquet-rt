# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/959b2fd75b3c1bb361b6d6b47edf577aae2a55b1) · [Raw nanoseconds](../results/list-scan.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.425× | 1.485× | 1.483× | 1.505× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.975× | 1.708× | 1.650× | 1.649× |
| list-sorted plain none | half | 32 | 147,456 | 4.092× | 1.801× | 1.935× | 1.924× |
| list-sorted plain snappy | absent | 0 | 0 | 1.462× | 1.721× | 1.480× | 1.460× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.691× | 1.617× | 1.623× | 1.589× |
| list-sorted plain snappy | half | 32 | 147,456 | 2.841× | 1.775× | 1.750× | 1.768× |
| list-sorted delta none | absent | 0 | 0 | 1.563× | 1.579× | 1.552× | 1.542× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.779× | 1.648× | 1.607× | 1.696× |
| list-sorted delta none | half | 32 | 147,456 | 3.070× | 1.748× | 1.609× | 1.747× |
| list-sorted delta snappy | absent | 0 | 0 | 1.597× | 1.592× | 1.620× | 1.634× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 1.530× | 1.554× | 1.554× | 1.572× |
| list-sorted delta snappy | half | 32 | 147,456 | 3.422× | 1.573× | 1.913× | 1.825× |
| list-permuted plain none | absent | 0 | 0 | 1.534× | 1.446× | 1.448× | 1.527× |
| list-permuted plain none | narrow | 64 | 2,304 | 1.844× | 1.897× | 1.793× | 1.620× |
| list-permuted plain none | half | 64 | 147,456 | 2.795× | 1.654× | 1.694× | 1.730× |
| list-permuted plain snappy | absent | 0 | 0 | 1.590× | 1.650× | 1.512× | 1.608× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 1.404× | 1.465× | 1.385× | 1.613× |
| list-permuted plain snappy | half | 64 | 147,456 | 1.921× | 1.456× | 1.050× | 2.066× |
| list-permuted delta none | absent | 0 | 0 | 1.494× | 1.625× | 1.511× | 1.559× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.751× | 1.630× | 1.717× | 1.675× |
| list-permuted delta none | half | 64 | 147,456 | 2.531× | 1.577× | 1.689× | 1.735× |
| list-permuted delta snappy | absent | 0 | 0 | 1.578× | 1.480× | 1.533× | 1.518× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.604× | 1.575× | 1.603× | 1.573× |
| list-permuted delta snappy | half | 64 | 147,456 | 2.410× | 1.536× | 1.529× | 1.628× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.721× | 1.404× |
| reuse | 24/24 | 1.604× | 1.446× |
| both-tuned | 24/24 | 1.605× | 1.050× |
| glibc-only | 24/24 | 1.624× | 1.460× |
| all | 96/96 | 1.615× | 1.050× |

parquet-rt led in every round and overall for 95/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-permuted plain snappy | half | both-tuned | 1.050× | 1.547× | 0.922× | 1.069× |
