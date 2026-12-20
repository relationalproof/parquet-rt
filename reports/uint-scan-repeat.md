# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/b3cfa2a32d64652a5b0e809572b204859e334ebb) · [Raw nanoseconds](../results/uint-scan-repeat.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.368× | 1.210× | 1.202× | 1.345× |
| sorted plain none | narrow | 2 | 2,048 | 1.217× | 1.294× | 1.238× | 1.193× |
| sorted plain none | half | 32 | 131,072 | 2.988× | 1.161× | 1.344× | 1.194× |
| sorted plain snappy | absent | 0 | 0 | 1.451× | 1.288× | 1.276× | 1.485× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.383× | 1.354× | 1.429× | 1.341× |
| sorted plain snappy | half | 32 | 131,072 | 1.929× | 1.331× | 1.507× | 1.508× |
| sorted delta none | absent | 0 | 0 | 1.440× | 1.513× | 1.370× | 1.424× |
| sorted delta none | narrow | 2 | 2,048 | 2.749× | 2.804× | 2.484× | 2.862× |
| sorted delta none | half | 32 | 131,072 | 9.036× | 4.236× | 3.928× | 4.221× |
| sorted delta snappy | absent | 0 | 0 | 1.519× | 1.354× | 1.436× | 1.439× |
| sorted delta snappy | narrow | 2 | 2,048 | 2.919× | 3.112× | 2.692× | 2.777× |
| sorted delta snappy | half | 32 | 131,072 | 10.413× | 3.985× | 3.911× | 3.823× |
| permuted plain none | absent | 0 | 0 | 1.214× | 1.312× | 1.337× | 1.202× |
| permuted plain none | narrow | 64 | 2,048 | 0.867× | 0.854× | 0.860× | 0.890× |
| permuted plain none | half | 64 | 131,072 | 3.419× | 0.925× | 1.064× | 0.973× |
| permuted plain snappy | absent | 0 | 0 | 1.621× | 1.354× | 1.276× | 1.332× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.368× | 1.517× | 1.360× | 1.415× |
| permuted plain snappy | half | 64 | 131,072 | 2.210× | 1.410× | 1.635× | 1.377× |
| permuted delta none | absent | 0 | 0 | 1.211× | 1.399× | 1.287× | 1.376× |
| permuted delta none | narrow | 64 | 2,048 | 1.598× | 1.584× | 1.518× | 1.634× |
| permuted delta none | half | 64 | 131,072 | 2.837× | 1.535× | 1.625× | 1.628× |
| permuted delta snappy | absent | 0 | 0 | 1.398× | 1.561× | 1.372× | 1.543× |
| permuted delta snappy | narrow | 64 | 2,048 | 1.351× | 1.402× | 1.320× | 1.377× |
| permuted delta snappy | half | 64 | 131,072 | 2.984× | 1.327× | 1.386× | 1.335× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 23/24 | 1.559× | 0.867× |
| reuse | 22/24 | 1.377× | 0.854× |
| both-tuned | 23/24 | 1.371× | 0.860× |
| glibc-only | 22/24 | 1.396× | 0.890× |
| all | 90/96 | 1.401× | 0.854× |

parquet-rt led in every round and overall for 89/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| permuted plain none | narrow | default | 0.867× | 0.894× | 0.830× | 0.963× |
| permuted plain none | narrow | reuse | 0.854× | 0.880× | 0.827× | 0.908× |
| permuted plain none | narrow | both-tuned | 0.860× | 0.895× | 0.910× | 0.816× |
| permuted plain none | narrow | glibc-only | 0.890× | 0.996× | 0.875× | 0.855× |
| permuted plain none | half | reuse | 0.925× | 0.993× | 0.955× | 0.832× |
| permuted plain none | half | both-tuned | 1.064× | 1.314× | 1.059× | 0.914× |
| permuted plain none | half | glibc-only | 0.973× | 1.026× | 0.904× | 0.949× |
