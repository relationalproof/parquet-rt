# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/ed7cb3150a138c0b475c88efe46466f6f64d5a64) · [Raw nanoseconds](../results/list-scan.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.617× | 1.631× | 1.632× | 0.962× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.763× | 1.558× | 1.566× | 1.574× |
| list-sorted plain none | half | 32 | 147,456 | 4.350× | 1.696× | 1.908× | 1.938× |
| list-sorted plain snappy | absent | 0 | 0 | 1.620× | 1.611× | 2.305× | 2.079× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.982× | 1.880× | 1.861× | 1.800× |
| list-sorted plain snappy | half | 32 | 147,456 | 3.987× | 1.959× | 2.123× | 2.190× |
| list-sorted delta none | absent | 0 | 0 | 1.643× | 1.638× | 1.590× | 1.684× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.569× | 1.506× | 1.470× | 1.470× |
| list-sorted delta none | half | 32 | 147,456 | 3.095× | 1.606× | 1.734× | 1.721× |
| list-sorted delta snappy | absent | 0 | 0 | 1.625× | 1.686× | 1.672× | 1.662× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 1.399× | 1.474× | 1.420× | 1.410× |
| list-sorted delta snappy | half | 32 | 147,456 | 3.240× | 1.588× | 1.828× | 1.915× |
| list-permuted plain none | absent | 0 | 0 | 1.682× | 1.645× | 2.159× | 1.629× |
| list-permuted plain none | narrow | 64 | 2,304 | 1.641× | 1.625× | 1.557× | 1.500× |
| list-permuted plain none | half | 64 | 147,456 | 3.019× | 1.955× | 2.480× | 1.645× |
| list-permuted plain snappy | absent | 0 | 0 | 1.352× | 1.423× | 2.312× | 1.623× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 1.444× | 1.423× | 1.792× | 1.352× |
| list-permuted plain snappy | half | 64 | 147,456 | 2.018× | 1.793× | 1.513× | 1.760× |
| list-permuted delta none | absent | 0 | 0 | 1.003× | 1.678× | 1.929× | 1.631× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.542× | 1.438× | 1.823× | 1.537× |
| list-permuted delta none | half | 64 | 147,456 | 2.162× | 1.452× | 1.665× | 1.808× |
| list-permuted delta snappy | absent | 0 | 0 | 1.700× | 1.668× | 1.160× | 1.621× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.461× | 1.053× | 1.629× | 1.478× |
| list-permuted delta snappy | half | 64 | 147,456 | 2.615× | 1.544× | 1.797× | 1.589× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.662× | 1.003× |
| reuse | 24/24 | 1.618× | 1.053× |
| both-tuned | 24/24 | 1.763× | 1.160× |
| glibc-only | 23/24 | 1.630× | 0.962× |
| all | 95/96 | 1.642× | 0.962× |

parquet-rt led in every round and overall for 92/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | absent | default | 1.617× | 0.929× | 1.664× | 1.616× |
| list-sorted plain none | absent | glibc-only | 0.962× | 1.660× | 0.960× | 0.939× |
| list-permuted delta none | absent | default | 1.003× | 1.665× | 1.391× | 0.982× |
| list-permuted delta snappy | half | reuse | 1.544× | 1.505× | 2.452× | 0.945× |
