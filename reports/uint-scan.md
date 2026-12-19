# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/8d3ccec31b55dbf364f2bfba1e053aca27b0ad62) · [Raw nanoseconds](../results/uint-scan.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.270× | 1.398× | 1.296× | 1.331× |
| sorted plain none | narrow | 2 | 2,048 | 1.257× | 1.798× | 1.233× | 1.248× |
| sorted plain none | half | 32 | 131,072 | 3.432× | 0.975× | 1.583× | 1.380× |
| sorted plain snappy | absent | 0 | 0 | 1.378× | 1.605× | 1.356× | 1.462× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.459× | 1.418× | 1.520× | 1.471× |
| sorted plain snappy | half | 32 | 131,072 | 2.168× | 1.367× | 1.448× | 1.461× |
| sorted delta none | absent | 0 | 0 | 1.359× | 1.504× | 1.416× | 1.351× |
| sorted delta none | narrow | 2 | 2,048 | 1.099× | 1.031× | 1.083× | 1.051× |
| sorted delta none | half | 32 | 131,072 | 2.429× | 1.042× | 1.074× | 1.177× |
| sorted delta snappy | absent | 0 | 0 | 1.371× | 1.440× | 1.360× | 1.614× |
| sorted delta snappy | narrow | 2 | 2,048 | 1.130× | 1.110× | 1.142× | 1.573× |
| sorted delta snappy | half | 32 | 131,072 | 3.401× | 1.026× | 1.106× | 1.288× |
| permuted plain none | absent | 0 | 0 | 1.290× | 1.392× | 1.297× | 1.323× |
| permuted plain none | narrow | 64 | 2,048 | 1.195× | 1.224× | 1.118× | 1.150× |
| permuted plain none | half | 64 | 131,072 | 3.325× | 1.099× | 1.317× | 1.407× |
| permuted plain snappy | absent | 0 | 0 | 1.317× | 1.325× | 1.295× | 1.358× |
| permuted plain snappy | narrow | 64 | 2,048 | 0.888× | 0.925× | 0.908× | 0.875× |
| permuted plain snappy | half | 64 | 131,072 | 1.322× | 0.913× | 0.867× | 0.857× |
| permuted delta none | absent | 0 | 0 | 1.317× | 1.407× | 1.446× | 1.405× |
| permuted delta none | narrow | 64 | 2,048 | 1.019× | 0.998× | 1.021× | 1.036× |
| permuted delta none | half | 64 | 131,072 | 2.982× | 1.538× | 1.128× | 1.140× |
| permuted delta snappy | absent | 0 | 0 | 1.375× | 1.408× | 1.414× | 1.480× |
| permuted delta snappy | narrow | 64 | 2,048 | 0.966× | 0.943× | 0.958× | 0.966× |
| permuted delta snappy | half | 64 | 131,072 | 1.897× | 1.027× | 1.072× | 1.052× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 22/24 | 1.341× | 0.888× |
| reuse | 19/24 | 1.275× | 0.913× |
| both-tuned | 21/24 | 1.264× | 0.867× |
| glibc-only | 21/24 | 1.327× | 0.857× |
| all | 83/96 | 1.317× | 0.857× |

parquet-rt led in every round and overall for 74/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted plain none | half | reuse | 0.975× | 1.693× | 0.876× | 0.840× |
| sorted delta none | narrow | reuse | 1.031× | 1.151× | 0.996× | 1.022× |
| sorted delta none | narrow | glibc-only | 1.051× | 0.981× | 1.034× | 1.110× |
| sorted delta none | half | reuse | 1.042× | 0.855× | 1.021× | 1.463× |
| sorted delta snappy | narrow | reuse | 1.110× | 0.806× | 1.106× | 1.588× |
| sorted delta snappy | half | reuse | 1.026× | 0.944× | 1.011× | 0.991× |
| sorted delta snappy | half | both-tuned | 1.106× | 1.119× | 0.764× | 1.154× |
| permuted plain snappy | narrow | default | 0.888× | 0.859× | 0.983× | 0.896× |
| permuted plain snappy | narrow | reuse | 0.925× | 0.612× | 1.083× | 0.915× |
| permuted plain snappy | narrow | both-tuned | 0.908× | 0.923× | 0.888× | 0.906× |
| permuted plain snappy | narrow | glibc-only | 0.875× | 0.966× | 0.812× | 0.879× |
| permuted plain snappy | half | reuse | 0.913× | 0.899× | 1.127× | 0.642× |
| permuted plain snappy | half | both-tuned | 0.867× | 1.068× | 0.761× | 0.906× |
| permuted plain snappy | half | glibc-only | 0.857× | 0.792× | 1.122× | 0.969× |
| permuted delta none | narrow | default | 1.019× | 1.260× | 0.988× | 0.953× |
| permuted delta none | narrow | reuse | 0.998× | 1.038× | 0.963× | 0.962× |
| permuted delta none | narrow | both-tuned | 1.021× | 1.024× | 1.094× | 0.991× |
| permuted delta snappy | narrow | default | 0.966× | 0.973× | 0.923× | 0.979× |
| permuted delta snappy | narrow | reuse | 0.943× | 0.927× | 0.965× | 0.943× |
| permuted delta snappy | narrow | both-tuned | 0.958× | 0.986× | 0.966× | 0.984× |
| permuted delta snappy | narrow | glibc-only | 0.966× | 0.912× | 0.987× | 1.073× |
| permuted delta snappy | half | reuse | 1.027× | 1.096× | 0.988× | 1.032× |
