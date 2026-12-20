# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/b3cfa2a32d64652a5b0e809572b204859e334ebb) · [Raw nanoseconds](../results/uint-scan.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.305× | 1.371× | 1.452× | 1.231× |
| sorted plain none | narrow | 2 | 2,048 | 1.200× | 1.222× | 1.197× | 1.227× |
| sorted plain none | half | 32 | 131,072 | 2.929× | 1.210× | 1.347× | 1.286× |
| sorted plain snappy | absent | 0 | 0 | 1.286× | 1.392× | 1.380× | 1.196× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.448× | 1.315× | 1.626× | 1.414× |
| sorted plain snappy | half | 32 | 131,072 | 2.263× | 1.288× | 1.390× | 1.450× |
| sorted delta none | absent | 0 | 0 | 1.318× | 1.419× | 1.524× | 1.349× |
| sorted delta none | narrow | 2 | 2,048 | 2.638× | 2.720× | 2.633× | 2.742× |
| sorted delta none | half | 32 | 131,072 | 8.506× | 3.971× | 4.062× | 4.256× |
| sorted delta snappy | absent | 0 | 0 | 1.385× | 1.365× | 1.382× | 1.350× |
| sorted delta snappy | narrow | 2 | 2,048 | 2.729× | 2.753× | 2.636× | 2.640× |
| sorted delta snappy | half | 32 | 131,072 | 8.596× | 3.978× | 4.061× | 4.131× |
| permuted plain none | absent | 0 | 0 | 1.272× | 1.250× | 1.397× | 1.249× |
| permuted plain none | narrow | 64 | 2,048 | 0.866× | 0.858× | 0.892× | 0.998× |
| permuted plain none | half | 64 | 131,072 | 2.523× | 1.108× | 1.113× | 0.921× |
| permuted plain snappy | absent | 0 | 0 | 1.332× | 1.286× | 1.296× | 1.269× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.396× | 1.680× | 1.357× | 1.407× |
| permuted plain snappy | half | 64 | 131,072 | 2.037× | 1.307× | 1.278× | 1.426× |
| permuted delta none | absent | 0 | 0 | 1.343× | 1.238× | 1.243× | 1.400× |
| permuted delta none | narrow | 64 | 2,048 | 1.577× | 1.607× | 1.596× | 1.596× |
| permuted delta none | half | 64 | 131,072 | 2.575× | 1.535× | 1.843× | 1.631× |
| permuted delta snappy | absent | 0 | 0 | 1.384× | 2.049× | 1.398× | 1.341× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.341× | 1.452× | 1.460× | 1.431× |
| permuted delta snappy | half | 64 | 131,072 | 2.355× | 1.371× | 1.401× | 1.405× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 23/24 | 1.422× | 0.866× |
| reuse | 23/24 | 1.371× | 0.858× |
| both-tuned | 23/24 | 1.398× | 0.892× |
| glibc-only | 22/24 | 1.402× | 0.921× |
| all | 91/96 | 1.397× | 0.858× |

parquet-rt led in every round and overall for 90/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| permuted plain none | narrow | default | 0.866× | 0.799× | 0.941× | 0.864× |
| permuted plain none | narrow | reuse | 0.858× | 0.960× | 0.833× | 0.806× |
| permuted plain none | narrow | both-tuned | 0.892× | 0.875× | 0.816× | 0.932× |
| permuted plain none | narrow | glibc-only | 0.998× | 0.905× | 1.110× | 1.185× |
| permuted plain none | half | both-tuned | 1.113× | 1.214× | 0.929× | 1.211× |
| permuted plain none | half | glibc-only | 0.921× | 0.921× | 0.919× | 0.950× |
