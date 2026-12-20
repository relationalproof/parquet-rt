# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/938781084b291a746f9d190782e0a81a8d6276c4) · [Raw nanoseconds](../results/list-scan.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.370× | 1.379× | 1.362× | 1.291× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.279× | 1.156× | 1.198× | 1.034× |
| list-sorted plain none | half | 32 | 147,456 | 2.682× | 1.153× | 1.713× | 1.335× |
| list-sorted plain snappy | absent | 0 | 0 | 1.335× | 1.355× | 1.353× | 1.349× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.336× | 1.262× | 1.297× | 1.243× |
| list-sorted plain snappy | half | 32 | 147,456 | 4.262× | 1.881× | 1.526× | 1.552× |
| list-sorted delta none | absent | 0 | 0 | 1.381× | 1.341× | 1.396× | 1.321× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.210× | 1.097× | 1.145× | 1.058× |
| list-sorted delta none | half | 32 | 147,456 | 2.868× | 1.203× | 1.362× | 1.222× |
| list-sorted delta snappy | absent | 0 | 0 | 1.435× | 1.620× | 1.589× | 1.391× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 1.055× | 0.964× | 1.171× | 1.068× |
| list-sorted delta snappy | half | 32 | 147,456 | 2.536× | 1.191× | 1.347× | 1.300× |
| list-permuted plain none | absent | 0 | 0 | 1.332× | 1.384× | 1.384× | 1.346× |
| list-permuted plain none | narrow | 64 | 2,304 | 0.937× | 0.973× | 0.973× | 0.930× |
| list-permuted plain none | half | 64 | 147,456 | 1.649× | 0.953× | 1.185× | 1.079× |
| list-permuted plain snappy | absent | 0 | 0 | 1.411× | 1.616× | 1.418× | 1.392× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 1.050× | 1.099× | 1.124× | 1.110× |
| list-permuted plain snappy | half | 64 | 147,456 | 1.511× | 1.141× | 1.222× | 1.177× |
| list-permuted delta none | absent | 0 | 0 | 1.358× | 1.364× | 1.373× | 1.387× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.046× | 1.055× | 1.038× | 0.963× |
| list-permuted delta none | half | 64 | 147,456 | 1.641× | 1.148× | 1.231× | 1.160× |
| list-permuted delta snappy | absent | 0 | 0 | 1.380× | 1.402× | 1.446× | 1.371× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.030× | 1.019× | 1.079× | 0.999× |
| list-permuted delta snappy | half | 64 | 147,456 | 1.663× | 1.075× | 1.200× | 1.150× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 23/24 | 1.375× | 0.937× |
| reuse | 21/24 | 1.174× | 0.953× |
| both-tuned | 23/24 | 1.322× | 0.973× |
| glibc-only | 21/24 | 1.232× | 0.930× |
| all | 88/96 | 1.299× | 0.930× |

parquet-rt led in every round and overall for 78/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | half | reuse | 1.153× | 1.104× | 1.238× | 0.974× |
| list-sorted delta snappy | narrow | default | 1.055× | 1.151× | 1.037× | 0.989× |
| list-sorted delta snappy | narrow | reuse | 0.964× | 0.971× | 1.042× | 0.921× |
| list-sorted delta snappy | narrow | glibc-only | 1.068× | 0.952× | 1.100× | 1.137× |
| list-permuted plain none | narrow | default | 0.937× | 1.056× | 0.935× | 0.924× |
| list-permuted plain none | narrow | reuse | 0.973× | 0.999× | 0.788× | 0.976× |
| list-permuted plain none | narrow | both-tuned | 0.973× | 1.112× | 0.951× | 0.950× |
| list-permuted plain none | narrow | glibc-only | 0.930× | 0.933× | 0.878× | 1.069× |
| list-permuted plain none | half | reuse | 0.953× | 0.764× | 1.038× | 0.921× |
| list-permuted plain none | half | glibc-only | 1.079× | 1.104× | 0.679× | 1.016× |
| list-permuted plain snappy | narrow | default | 1.050× | 1.415× | 0.970× | 1.065× |
| list-permuted plain snappy | narrow | both-tuned | 1.124× | 0.975× | 1.181× | 1.118× |
| list-permuted plain snappy | narrow | glibc-only | 1.110× | 1.214× | 0.682× | 1.101× |
| list-permuted delta none | narrow | glibc-only | 0.963× | 0.959× | 0.960× | 1.051× |
| list-permuted delta none | half | reuse | 1.148× | 1.112× | 0.794× | 1.566× |
| list-permuted delta none | half | both-tuned | 1.231× | 0.970× | 1.242× | 1.240× |
| list-permuted delta snappy | narrow | reuse | 1.019× | 1.019× | 1.023× | 0.993× |
| list-permuted delta snappy | narrow | glibc-only | 0.999× | 0.951× | 0.998× | 1.055× |
