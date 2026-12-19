# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/8d900811df7263d5e8d1848bd302c82591c294cf) · [Raw nanoseconds](../results/uint-scan-repeat.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.434× | 1.318× | 1.338× | 1.379× |
| sorted plain none | narrow | 2 | 2,048 | 1.207× | 1.300× | 1.245× | 1.323× |
| sorted plain none | half | 32 | 131,072 | 3.162× | 1.265× | 1.284× | 1.245× |
| sorted plain snappy | absent | 0 | 0 | 2.159× | 1.114× | 1.304× | 1.408× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.323× | 1.325× | 1.435× | 1.336× |
| sorted plain snappy | half | 32 | 131,072 | 1.925× | 1.516× | 1.451× | 1.325× |
| sorted delta none | absent | 0 | 0 | 1.398× | 1.077× | 2.118× | 1.506× |
| sorted delta none | narrow | 2 | 2,048 | 1.529× | 1.071× | 1.012× | 1.141× |
| sorted delta none | half | 32 | 131,072 | 2.336× | 0.950× | 1.179× | 1.138× |
| sorted delta snappy | absent | 0 | 0 | 1.389× | 1.397× | 1.380× | 1.405× |
| sorted delta snappy | narrow | 2 | 2,048 | 1.075× | 1.033× | 1.118× | 1.066× |
| sorted delta snappy | half | 32 | 131,072 | 2.181× | 1.038× | 1.057× | 1.130× |
| permuted plain none | absent | 0 | 0 | 1.330× | 1.383× | 1.320× | 1.268× |
| permuted plain none | narrow | 64 | 2,048 | 1.201× | 1.172× | 1.210× | 1.212× |
| permuted plain none | half | 64 | 131,072 | 2.354× | 1.155× | 1.227× | 1.230× |
| permuted plain snappy | absent | 0 | 0 | 1.571× | 1.594× | 1.556× | 1.650× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.512× | 1.332× | 1.444× | 1.540× |
| permuted plain snappy | half | 64 | 131,072 | 2.361× | 1.986× | 1.377× | 1.423× |
| permuted delta none | absent | 0 | 0 | 1.442× | 1.484× | 1.369× | 1.376× |
| permuted delta none | narrow | 64 | 2,048 | 1.129× | 1.149× | 1.156× | 1.119× |
| permuted delta none | half | 64 | 131,072 | 1.850× | 1.138× | 1.176× | 1.286× |
| permuted delta snappy | absent | 0 | 0 | 1.347× | 1.362× | 1.386× | 1.373× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.080× | 0.834× | 1.749× | 1.079× |
| permuted delta snappy | half | 64 | 131,072 | 1.818× | 1.097× | 1.155× | 1.235× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.477× | 1.075× |
| reuse | 22/24 | 1.219× | 0.834× |
| both-tuned | 24/24 | 1.312× | 1.012× |
| glibc-only | 24/24 | 1.305× | 1.066× |
| all | 94/96 | 1.325× | 0.834× |

parquet-rt led in every round and overall for 91/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted delta none | narrow | default | 1.529× | 0.849× | 1.569× | 1.634× |
| sorted delta none | narrow | both-tuned | 1.012× | 0.982× | 0.999× | 1.028× |
| sorted delta none | half | reuse | 0.950× | 0.958× | 0.949× | 1.030× |
| sorted delta snappy | half | reuse | 1.038× | 0.957× | 1.077× | 1.082× |
| permuted delta snappy | narrow | reuse | 0.834× | 0.833× | 0.830× | 0.928× |
