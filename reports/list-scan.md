# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/387eb04481fb2d537a5d6e2fbf1bc58d7266079b) · [Raw nanoseconds](../results/list-scan.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.396× | 1.418× | 0.947× | 1.273× |
| list-sorted plain none | narrow | 2 | 2,304 | 2.565× | 2.650× | 1.590× | 2.553× |
| list-sorted plain none | half | 32 | 147,456 | 4.681× | 2.628× | 1.852× | 1.907× |
| list-sorted plain snappy | absent | 0 | 0 | 1.473× | 1.479× | 1.396× | 1.506× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.744× | 1.745× | 1.629× | 1.980× |
| list-sorted plain snappy | half | 32 | 147,456 | 3.378× | 1.754× | 1.897× | 1.861× |
| list-sorted delta none | absent | 0 | 0 | 1.404× | 1.484× | 1.392× | 1.625× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.827× | 1.630× | 2.302× | 1.035× |
| list-sorted delta none | half | 32 | 147,456 | 3.312× | 1.490× | 1.884× | 2.050× |
| list-sorted delta snappy | absent | 0 | 0 | 1.411× | 1.471× | 2.043× | 1.385× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 1.595× | 1.494× | 1.421× | 1.523× |
| list-sorted delta snappy | half | 32 | 147,456 | 3.312× | 1.603× | 1.778× | 1.841× |
| list-permuted plain none | absent | 0 | 0 | 1.448× | 2.187× | 1.413× | 1.406× |
| list-permuted plain none | narrow | 64 | 2,304 | 2.022× | 1.908× | 1.711× | 1.861× |
| list-permuted plain none | half | 64 | 147,456 | 2.832× | 1.144× | 1.845× | 1.302× |
| list-permuted plain snappy | absent | 0 | 0 | 1.424× | 1.443× | 1.428× | 1.410× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 1.758× | 1.453× | 1.337× | 1.665× |
| list-permuted plain snappy | half | 64 | 147,456 | 2.316× | 1.465× | 1.681× | 1.815× |
| list-permuted delta none | absent | 0 | 0 | 1.474× | 1.447× | 1.429× | 1.497× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.662× | 1.601× | 1.526× | 1.613× |
| list-permuted delta none | half | 64 | 147,456 | 2.440× | 1.706× | 1.619× | 1.734× |
| list-permuted delta snappy | absent | 0 | 0 | 1.411× | 1.421× | 1.411× | 1.279× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.450× | 1.619× | 1.493× | 2.073× |
| list-permuted delta snappy | half | 64 | 147,456 | 3.529× | 1.479× | 1.550× | 1.817× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.751× | 1.396× |
| reuse | 24/24 | 1.492× | 1.144× |
| both-tuned | 23/24 | 1.570× | 0.947× |
| glibc-only | 24/24 | 1.645× | 1.035× |
| all | 95/96 | 1.608× | 0.947× |

parquet-rt led in every round and overall for 93/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | absent | both-tuned | 0.947× | 1.169× | 0.916× | 0.997× |
| list-sorted delta none | half | reuse | 1.490× | 1.615× | 2.116× | 0.997× |
| list-sorted delta snappy | absent | glibc-only | 1.385× | 1.468× | 1.799× | 0.620× |
