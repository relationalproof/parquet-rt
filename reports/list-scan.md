# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/d7dc2422e3b21c00798705e162f6c30f8bbe17fa) · [Raw nanoseconds](../results/list-scan.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.391× | 1.376× | 1.364× | 1.309× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.218× | 1.183× | 1.124× | 1.054× |
| list-sorted plain none | half | 32 | 147,456 | 2.418× | 1.242× | 1.351× | 1.258× |
| list-sorted plain snappy | absent | 0 | 0 | 1.234× | 1.388× | 1.364× | 1.344× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 0.873× | 0.824× | 0.826× | 0.800× |
| list-sorted plain snappy | half | 32 | 147,456 | 1.428× | 0.858× | 0.864× | 0.904× |
| list-sorted delta none | absent | 0 | 0 | 1.516× | 1.307× | 1.360× | 1.296× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.189× | 1.122× | 1.116× | 1.114× |
| list-sorted delta none | half | 32 | 147,456 | 2.298× | 1.250× | 1.265× | 1.347× |
| list-sorted delta snappy | absent | 0 | 0 | 1.425× | 1.356× | 1.382× | 1.393× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 1.101× | 1.157× | 1.166× | 1.099× |
| list-sorted delta snappy | half | 32 | 147,456 | 2.659× | 1.237× | 1.318× | 1.322× |
| list-permuted plain none | absent | 0 | 0 | 1.237× | 1.285× | 1.236× | 1.319× |
| list-permuted plain none | narrow | 64 | 2,304 | 1.031× | 1.017× | 0.986× | 1.023× |
| list-permuted plain none | half | 64 | 147,456 | 1.774× | 1.172× | 1.140× | 1.153× |
| list-permuted plain snappy | absent | 0 | 0 | 2.123× | 1.584× | 1.603× | 1.626× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 1.171× | 1.305× | 0.789× | 0.838× |
| list-permuted plain snappy | half | 64 | 147,456 | 1.182× | 0.897× | 0.903× | 0.964× |
| list-permuted delta none | absent | 0 | 0 | 1.306× | 1.400× | 2.249× | 1.296× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.085× | 1.385× | 1.094× | 1.123× |
| list-permuted delta none | half | 64 | 147,456 | 1.768× | 1.153× | 1.228× | 1.223× |
| list-permuted delta snappy | absent | 0 | 0 | 1.379× | 2.018× | 1.851× | 1.568× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.119× | 1.107× | 1.150× | 1.015× |
| list-permuted delta snappy | half | 64 | 147,456 | 2.260× | 1.029× | 1.214× | 1.072× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 23/24 | 1.343× | 0.873× |
| reuse | 21/24 | 1.240× | 0.824× |
| both-tuned | 19/24 | 1.221× | 0.789× |
| glibc-only | 20/24 | 1.188× | 0.800× |
| all | 83/96 | 1.237× | 0.789× |

parquet-rt led in every round and overall for 67/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | narrow | glibc-only | 1.054× | 1.048× | 1.191× | 0.961× |
| list-sorted plain snappy | narrow | default | 0.873× | 0.879× | 0.902× | 0.869× |
| list-sorted plain snappy | narrow | reuse | 0.824× | 0.816× | 0.821× | 0.824× |
| list-sorted plain snappy | narrow | both-tuned | 0.826× | 0.834× | 0.791× | 0.850× |
| list-sorted plain snappy | narrow | glibc-only | 0.800× | 0.826× | 0.800× | 0.783× |
| list-sorted plain snappy | half | reuse | 0.858× | 0.892× | 0.866× | 0.851× |
| list-sorted plain snappy | half | both-tuned | 0.864× | 0.927× | 0.844× | 0.822× |
| list-sorted plain snappy | half | glibc-only | 0.904× | 0.891× | 0.976× | 0.911× |
| list-sorted delta none | half | both-tuned | 1.265× | 1.302× | 0.893× | 1.255× |
| list-sorted delta snappy | half | both-tuned | 1.318× | 1.406× | 1.331× | 0.865× |
| list-permuted plain none | narrow | reuse | 1.017× | 0.951× | 1.075× | 1.028× |
| list-permuted plain none | narrow | both-tuned | 0.986× | 0.943× | 1.013× | 1.039× |
| list-permuted plain none | narrow | glibc-only | 1.023× | 1.048× | 0.963× | 1.046× |
| list-permuted plain none | half | both-tuned | 1.140× | 0.711× | 0.942× | 1.221× |
| list-permuted plain snappy | absent | reuse | 1.584× | 0.903× | 1.589× | 1.643× |
| list-permuted plain snappy | narrow | both-tuned | 0.789× | 0.656× | 0.786× | 0.802× |
| list-permuted plain snappy | narrow | glibc-only | 0.838× | 0.856× | 0.857× | 0.806× |
| list-permuted plain snappy | half | reuse | 0.897× | 0.694× | 1.033× | 0.917× |
| list-permuted plain snappy | half | both-tuned | 0.903× | 0.888× | 0.901× | 0.907× |
| list-permuted plain snappy | half | glibc-only | 0.964× | 0.940× | 0.935× | 0.982× |
| list-permuted delta none | absent | default | 1.306× | 1.428× | 0.953× | 1.304× |
| list-permuted delta none | absent | reuse | 1.400× | 1.483× | 0.989× | 1.439× |
| list-permuted delta none | narrow | glibc-only | 1.123× | 0.729× | 1.123× | 1.146× |
| list-permuted delta none | half | reuse | 1.153× | 1.159× | 1.178× | 0.704× |
| list-permuted delta snappy | absent | default | 1.379× | 1.444× | 1.401× | 0.970× |
| list-permuted delta snappy | narrow | both-tuned | 1.150× | 0.722× | 1.342× | 1.107× |
| list-permuted delta snappy | narrow | glibc-only | 1.015× | 1.065× | 1.031× | 0.842× |
| list-permuted delta snappy | half | reuse | 1.029× | 1.098× | 0.924× | 1.013× |
| list-permuted delta snappy | half | glibc-only | 1.072× | 0.856× | 1.153× | 1.014× |
