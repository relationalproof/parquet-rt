# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/19b2e0d51e0c49e271ad4e5a864079b5184fd253) · [Raw nanoseconds](../results/uint-scan.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.314× | 1.221× | 1.387× | 1.303× |
| sorted plain none | narrow | 2 | 2,048 | 1.273× | 1.282× | 1.286× | 1.224× |
| sorted plain none | half | 32 | 131,072 | 3.354× | 1.157× | 1.314× | 1.304× |
| sorted plain snappy | absent | 0 | 0 | 1.327× | 1.335× | 1.358× | 1.355× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.437× | 1.450× | 1.406× | 1.636× |
| sorted plain snappy | half | 32 | 131,072 | 2.452× | 1.439× | 1.425× | 1.599× |
| sorted delta none | absent | 0 | 0 | 1.431× | 1.299× | 1.380× | 1.350× |
| sorted delta none | narrow | 2 | 2,048 | 2.777× | 2.810× | 2.880× | 2.812× |
| sorted delta none | half | 32 | 131,072 | 12.653× | 3.908× | 3.904× | 4.059× |
| sorted delta snappy | absent | 0 | 0 | 1.447× | 1.401× | 1.524× | 1.315× |
| sorted delta snappy | narrow | 2 | 2,048 | 2.933× | 2.695× | 2.869× | 2.915× |
| sorted delta snappy | half | 32 | 131,072 | 8.116× | 3.775× | 3.844× | 3.990× |
| permuted plain none | absent | 0 | 0 | 1.351× | 1.257× | 1.228× | 1.388× |
| permuted plain none | narrow | 64 | 2,048 | 1.158× | 1.139× | 1.170× | 1.188× |
| permuted plain none | half | 64 | 131,072 | 2.745× | 1.256× | 1.287× | 1.432× |
| permuted plain snappy | absent | 0 | 0 | 1.498× | 1.383× | 1.345× | 1.361× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.422× | 1.528× | 1.401× | 1.726× |
| permuted plain snappy | half | 64 | 131,072 | 2.088× | 1.335× | 1.587× | 1.472× |
| permuted delta none | absent | 0 | 0 | 1.430× | 1.477× | 1.300× | 1.363× |
| permuted delta none | narrow | 64 | 2,048 | 1.190× | 1.144× | 1.139× | 1.215× |
| permuted delta none | half | 64 | 131,072 | 1.924× | 1.004× | 1.036× | 1.164× |
| permuted delta snappy | absent | 0 | 0 | 1.377× | 1.448× | 1.408× | 1.369× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.354× | 1.088× | 1.072× | 1.011× |
| permuted delta snappy | half | 64 | 131,072 | 2.314× | 1.076× | 0.848× | 1.083× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 24/24 | 1.442× | 1.158× |
| reuse | 24/24 | 1.335× | 1.004× |
| both-tuned | 23/24 | 1.369× | 0.848× |
| glibc-only | 24/24 | 1.362× | 1.011× |
| all | 95/96 | 1.381× | 0.848× |

parquet-rt led in every round and overall for 87/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| permuted plain none | absent | both-tuned | 1.228× | 0.476× | 1.273× | 1.339× |
| permuted plain none | narrow | reuse | 1.139× | 0.990× | 1.153× | 1.140× |
| permuted delta none | narrow | both-tuned | 1.139× | 1.166× | 1.157× | 0.825× |
| permuted delta none | half | reuse | 1.004× | 1.049× | 1.151× | 0.959× |
| permuted delta none | half | both-tuned | 1.036× | 1.052× | 1.056× | 0.999× |
| permuted delta snappy | narrow | both-tuned | 1.072× | 1.098× | 1.046× | 0.968× |
| permuted delta snappy | narrow | glibc-only | 1.011× | 0.905× | 1.011× | 1.028× |
| permuted delta snappy | half | reuse | 1.076× | 0.961× | 1.117× | 0.944× |
| permuted delta snappy | half | both-tuned | 0.848× | 1.091× | 0.968× | 0.523× |
