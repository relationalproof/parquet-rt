# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/c9e7e53a5986763e78221e5c4f0af145ff2767c3) · [Raw nanoseconds](../results/uint-scan-repeat.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.349× | 1.374× | 1.355× | 1.345× |
| sorted plain none | narrow | 2 | 2,048 | 1.066× | 1.001× | 1.025× | 0.985× |
| sorted plain none | half | 32 | 131,072 | 2.399× | 0.912× | 0.994× | 0.977× |
| sorted plain snappy | absent | 0 | 0 | 1.345× | 1.439× | 1.341× | 1.350× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.349× | 1.341× | 1.332× | 1.304× |
| sorted plain snappy | half | 32 | 131,072 | 1.919× | 1.264× | 1.321× | 1.209× |
| sorted delta none | absent | 0 | 0 | 1.167× | 1.297× | 1.405× | 1.377× |
| sorted delta none | narrow | 2 | 2,048 | 1.042× | 1.154× | 1.053× | 1.042× |
| sorted delta none | half | 32 | 131,072 | 2.204× | 0.919× | 1.055× | 1.108× |
| sorted delta snappy | absent | 0 | 0 | 1.394× | 1.423× | 1.420× | 1.300× |
| sorted delta snappy | narrow | 2 | 2,048 | 1.011× | 1.064× | 1.069× | 1.022× |
| sorted delta snappy | half | 32 | 131,072 | 1.809× | 0.685× | 1.008× | 1.028× |
| permuted plain none | absent | 0 | 0 | 1.324× | 1.379× | 1.384× | 1.306× |
| permuted plain none | narrow | 64 | 2,048 | 0.707× | 0.690× | 0.787× | 0.781× |
| permuted plain none | half | 64 | 131,072 | 1.946× | 0.824× | 0.822× | 0.870× |
| permuted plain snappy | absent | 0 | 0 | 1.349× | 1.388× | 1.419× | 1.382× |
| permuted plain snappy | narrow | 64 | 2,048 | 0.821× | 0.804× | 0.796× | 0.828× |
| permuted plain snappy | half | 64 | 131,072 | 1.043× | 0.900× | 0.825× | 0.784× |
| permuted delta none | absent | 0 | 0 | 1.337× | 1.387× | 1.323× | 1.650× |
| permuted delta none | narrow | 64 | 2,048 | 0.278× | 0.231× | 0.364× | 0.309× |
| permuted delta none | half | 64 | 131,072 | 0.555× | 0.311× | 0.363× | 0.266× |
| permuted delta snappy | absent | 0 | 0 | 1.670× | 1.727× | 1.668× | 1.633× |
| permuted delta snappy | narrow | 64 | 2,048 | 0.359× | 0.265× | 0.429× | 0.347× |
| permuted delta snappy | half | 64 | 131,072 | 0.656× | 0.488× | 0.376× | 0.393× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 18/24 | 1.331× | 0.278× |
| reuse | 13/24 | 1.032× | 0.231× |
| both-tuned | 15/24 | 1.054× | 0.363× |
| glibc-only | 14/24 | 1.035× | 0.266× |
| all | 60/96 | 1.065× | 0.231× |

parquet-rt led in every round and overall for 50/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted plain none | narrow | reuse | 1.001× | 0.970× | 1.032× | 1.011× |
| sorted plain none | narrow | both-tuned | 1.025× | 1.042× | 0.973× | 1.007× |
| sorted plain none | narrow | glibc-only | 0.985× | 0.866× | 1.045× | 1.005× |
| sorted plain none | half | reuse | 0.912× | 0.970× | 0.884× | 0.878× |
| sorted plain none | half | both-tuned | 0.994× | 1.037× | 1.051× | 0.950× |
| sorted plain none | half | glibc-only | 0.977× | 1.041× | 1.028× | 0.909× |
| sorted delta none | narrow | default | 1.042× | 1.073× | 1.018× | 0.970× |
| sorted delta none | half | reuse | 0.919× | 0.909× | 0.913× | 0.957× |
| sorted delta none | half | both-tuned | 1.055× | 1.116× | 0.998× | 1.040× |
| sorted delta none | half | glibc-only | 1.108× | 1.113× | 1.158× | 0.969× |
| sorted delta snappy | narrow | default | 1.011× | 1.000× | 0.975× | 1.034× |
| sorted delta snappy | narrow | both-tuned | 1.069× | 0.981× | 1.029× | 1.121× |
| sorted delta snappy | narrow | glibc-only | 1.022× | 1.021× | 0.998× | 1.053× |
| sorted delta snappy | half | reuse | 0.685× | 0.664× | 0.635× | 0.856× |
| sorted delta snappy | half | both-tuned | 1.008× | 0.887× | 1.032× | 0.995× |
| permuted plain none | narrow | default | 0.707× | 0.721× | 0.707× | 0.695× |
| permuted plain none | narrow | reuse | 0.690× | 0.741× | 0.597× | 0.691× |
| permuted plain none | narrow | both-tuned | 0.787× | 0.803× | 0.818× | 0.730× |
| permuted plain none | narrow | glibc-only | 0.781× | 0.855× | 0.783× | 0.704× |
| permuted plain none | half | reuse | 0.824× | 0.845× | 1.088× | 0.688× |
| permuted plain none | half | both-tuned | 0.822× | 0.835× | 0.819× | 0.806× |
| permuted plain none | half | glibc-only | 0.870× | 0.839× | 0.874× | 0.883× |
| permuted plain snappy | narrow | default | 0.821× | 0.787× | 0.974× | 0.797× |
| permuted plain snappy | narrow | reuse | 0.804× | 0.883× | 0.700× | 0.784× |
| permuted plain snappy | narrow | both-tuned | 0.796× | 0.803× | 0.715× | 0.811× |
| permuted plain snappy | narrow | glibc-only | 0.828× | 0.828× | 0.815× | 0.823× |
| permuted plain snappy | half | reuse | 0.900× | 0.874× | 1.009× | 0.890× |
| permuted plain snappy | half | both-tuned | 0.825× | 0.853× | 0.796× | 0.893× |
| permuted plain snappy | half | glibc-only | 0.784× | 1.114× | 0.756× | 0.861× |
| permuted delta none | absent | both-tuned | 1.323× | 1.378× | 1.363× | 0.931× |
| permuted delta none | narrow | default | 0.278× | 0.227× | 0.281× | 0.320× |
| permuted delta none | narrow | reuse | 0.231× | 0.379× | 0.217× | 0.209× |
| permuted delta none | narrow | both-tuned | 0.364× | 0.432× | 0.316× | 0.296× |
| permuted delta none | narrow | glibc-only | 0.309× | 0.293× | 0.322× | 0.301× |
| permuted delta none | half | default | 0.555× | 0.784× | 0.583× | 0.388× |
| permuted delta none | half | reuse | 0.311× | 0.415× | 0.280× | 0.282× |
| permuted delta none | half | both-tuned | 0.363× | 0.480× | 0.360× | 0.362× |
| permuted delta none | half | glibc-only | 0.266× | 0.264× | 0.260× | 0.374× |
| permuted delta snappy | narrow | default | 0.359× | 0.370× | 0.349× | 0.404× |
| permuted delta snappy | narrow | reuse | 0.265× | 0.361× | 0.261× | 0.336× |
| permuted delta snappy | narrow | both-tuned | 0.429× | 0.500× | 0.412× | 0.316× |
| permuted delta snappy | narrow | glibc-only | 0.347× | 0.361× | 0.334× | 0.341× |
| permuted delta snappy | half | default | 0.656× | 0.714× | 0.656× | 0.524× |
| permuted delta snappy | half | reuse | 0.488× | 0.448× | 0.508× | 0.528× |
| permuted delta snappy | half | both-tuned | 0.376× | 0.302× | 0.339× | 0.405× |
| permuted delta snappy | half | glibc-only | 0.393× | 0.397× | 0.382× | 0.405× |
