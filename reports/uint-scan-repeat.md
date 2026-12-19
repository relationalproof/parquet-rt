# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/8d3ccec31b55dbf364f2bfba1e053aca27b0ad62) · [Raw nanoseconds](../results/uint-scan-repeat.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.376× | 1.452× | 1.409× | 1.280× |
| sorted plain none | narrow | 2 | 2,048 | 0.959× | 1.165× | 1.252× | 1.298× |
| sorted plain none | half | 32 | 131,072 | 2.975× | 1.264× | 1.354× | 1.335× |
| sorted plain snappy | absent | 0 | 0 | 1.335× | 1.382× | 1.372× | 1.397× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.321× | 1.302× | 1.329× | 1.325× |
| sorted plain snappy | half | 32 | 131,072 | 2.001× | 1.320× | 1.367× | 1.488× |
| sorted delta none | absent | 0 | 0 | 1.396× | 1.421× | 1.390× | 1.433× |
| sorted delta none | narrow | 2 | 2,048 | 1.106× | 1.044× | 0.999× | 1.065× |
| sorted delta none | half | 32 | 131,072 | 2.543× | 1.039× | 1.110× | 1.162× |
| sorted delta snappy | absent | 0 | 0 | 1.447× | 1.341× | 1.385× | 1.371× |
| sorted delta snappy | narrow | 2 | 2,048 | 1.060× | 1.007× | 1.067× | 1.083× |
| sorted delta snappy | half | 32 | 131,072 | 2.443× | 1.062× | 1.117× | 1.159× |
| permuted plain none | absent | 0 | 0 | 1.248× | 1.332× | 1.295× | 1.294× |
| permuted plain none | narrow | 64 | 2,048 | 1.202× | 1.177× | 1.256× | 1.237× |
| permuted plain none | half | 64 | 131,072 | 2.949× | 1.146× | 1.240× | 1.362× |
| permuted plain snappy | absent | 0 | 0 | 1.254× | 1.428× | 1.373× | 1.315× |
| permuted plain snappy | narrow | 64 | 2,048 | 0.877× | 0.916× | 0.907× | 0.906× |
| permuted plain snappy | half | 64 | 131,072 | 1.216× | 0.919× | 0.897× | 0.959× |
| permuted delta none | absent | 0 | 0 | 1.374× | 1.354× | 1.408× | 1.366× |
| permuted delta none | narrow | 64 | 2,048 | 1.098× | 1.044× | 1.023× | 1.022× |
| permuted delta none | half | 64 | 131,072 | 1.992× | 1.120× | 1.135× | 1.178× |
| permuted delta snappy | absent | 0 | 0 | 1.446× | 1.582× | 1.303× | 1.374× |
| permuted delta snappy | narrow | 64 | 2,048 | 0.974× | 1.003× | 0.943× | 0.958× |
| permuted delta snappy | half | 64 | 131,072 | 1.661× | 1.015× | 1.067× | 1.022× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 21/24 | 1.354× | 0.877× |
| reuse | 22/24 | 1.171× | 0.916× |
| both-tuned | 20/24 | 1.254× | 0.897× |
| glibc-only | 21/24 | 1.287× | 0.906× |
| all | 84/96 | 1.272× | 0.877× |

parquet-rt led in every round and overall for 74/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted plain none | absent | glibc-only | 1.280× | 1.281× | 1.435× | 0.919× |
| sorted plain none | narrow | default | 0.959× | 0.851× | 1.307× | 0.957× |
| sorted plain none | narrow | reuse | 1.165× | 1.159× | 0.930× | 1.132× |
| sorted delta none | narrow | default | 1.106× | 0.955× | 1.146× | 1.021× |
| sorted delta none | narrow | both-tuned | 0.999× | 1.062× | 1.020× | 1.017× |
| sorted delta none | half | reuse | 1.039× | 1.044× | 1.127× | 0.961× |
| sorted delta snappy | narrow | reuse | 1.007× | 1.018× | 1.033× | 0.998× |
| permuted plain none | absent | reuse | 1.332× | 2.167× | 1.321× | 0.936× |
| permuted plain snappy | narrow | default | 0.877× | 0.872× | 0.909× | 0.796× |
| permuted plain snappy | narrow | reuse | 0.916× | 0.908× | 0.792× | 0.901× |
| permuted plain snappy | narrow | both-tuned | 0.907× | 0.798× | 0.935× | 1.045× |
| permuted plain snappy | narrow | glibc-only | 0.906× | 0.861× | 0.924× | 0.886× |
| permuted plain snappy | half | reuse | 0.919× | 0.892× | 0.918× | 0.931× |
| permuted plain snappy | half | both-tuned | 0.897× | 0.910× | 0.838× | 0.956× |
| permuted plain snappy | half | glibc-only | 0.959× | 1.092× | 0.921× | 1.020× |
| permuted delta snappy | narrow | default | 0.974× | 0.914× | 1.005× | 0.964× |
| permuted delta snappy | narrow | reuse | 1.003× | 1.055× | 0.942× | 1.066× |
| permuted delta snappy | narrow | both-tuned | 0.943× | 0.952× | 0.935× | 0.891× |
| permuted delta snappy | narrow | glibc-only | 0.958× | 0.966× | 0.934× | 0.964× |
| permuted delta snappy | half | reuse | 1.015× | 1.030× | 1.003× | 0.994× |
| permuted delta snappy | half | both-tuned | 1.067× | 1.078× | 1.104× | 0.982× |
| permuted delta snappy | half | glibc-only | 1.022× | 1.105× | 1.020× | 0.965× |
