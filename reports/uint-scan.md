# Indexed UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/c9e7e53a5986763e78221e5c4f0af145ff2767c3) · [Raw nanoseconds](../results/uint-scan.csv) · [Method](../perf/README.md#indexed-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one required UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| sorted plain none | absent | 0 | 0 | 1.593× | 1.687× | 1.676× | 0.981× |
| sorted plain none | narrow | 2 | 2,048 | 0.988× | 0.980× | 0.989× | 1.012× |
| sorted plain none | half | 32 | 131,072 | 2.360× | 0.933× | 1.056× | 0.823× |
| sorted plain snappy | absent | 0 | 0 | 0.944× | 1.488× | 1.610× | 1.812× |
| sorted plain snappy | narrow | 2 | 2,048 | 1.803× | 1.836× | 1.815× | 1.868× |
| sorted plain snappy | half | 32 | 131,072 | 2.292× | 1.446× | 1.590× | 1.789× |
| sorted delta none | absent | 0 | 0 | 1.834× | 1.667× | 2.241× | 1.022× |
| sorted delta none | narrow | 2 | 2,048 | 1.079× | 1.130× | 1.106× | 0.999× |
| sorted delta none | half | 32 | 131,072 | 2.178× | 0.786× | 1.089× | 0.836× |
| sorted delta snappy | absent | 0 | 0 | 1.703× | 1.677× | 1.411× | 1.649× |
| sorted delta snappy | narrow | 2 | 2,048 | 1.601× | 0.791× | 1.075× | 0.836× |
| sorted delta snappy | half | 32 | 131,072 | 2.134× | 0.955× | 0.875× | 1.009× |
| permuted plain none | absent | 0 | 0 | 1.218× | 1.692× | 2.238× | 1.665× |
| permuted plain none | narrow | 64 | 2,048 | 0.705× | 0.716× | 0.737× | 1.033× |
| permuted plain none | half | 64 | 131,072 | 2.200× | 0.691× | 0.886× | 0.947× |
| permuted plain snappy | absent | 0 | 0 | 1.514× | 1.996× | 1.021× | 1.667× |
| permuted plain snappy | narrow | 64 | 2,048 | 1.280× | 1.018× | 0.927× | 0.754× |
| permuted plain snappy | half | 64 | 131,072 | 1.236× | 0.838× | 0.841× | 0.998× |
| permuted delta none | absent | 0 | 0 | 1.058× | 2.198× | 1.013× | 1.630× |
| permuted delta none | narrow | 64 | 2,048 | 0.271× | 0.304× | 0.279× | 0.293× |
| permuted delta none | half | 64 | 131,072 | 0.889× | 0.318× | 0.359× | 0.520× |
| permuted delta snappy | absent | 0 | 0 | 1.356× | 1.325× | 1.433× | 1.415× |
| permuted delta snappy | narrow | 64 | 2,048 | 0.327× | 0.364× | 0.348× | 0.261× |
| permuted delta snappy | half | 64 | 131,072 | 0.584× | 0.373× | 0.326× | 0.405× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 17/24 | 1.318× | 0.271× |
| reuse | 12/24 | 0.999× | 0.304× |
| both-tuned | 14/24 | 1.039× | 0.279× |
| glibc-only | 12/24 | 1.004× | 0.261× |
| all | 55/96 | 1.044× | 0.261× |

parquet-rt led in every round and overall for 47/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| sorted plain none | absent | glibc-only | 0.981× | 1.621× | 0.961× | 1.232× |
| sorted plain none | narrow | default | 0.988× | 1.013× | 0.975× | 0.979× |
| sorted plain none | narrow | reuse | 0.980× | 0.953× | 1.025× | 0.970× |
| sorted plain none | narrow | both-tuned | 0.989× | 0.969× | 1.025× | 0.988× |
| sorted plain none | narrow | glibc-only | 1.012× | 0.977× | 0.903× | 1.098× |
| sorted plain none | half | reuse | 0.933× | 1.666× | 0.862× | 0.870× |
| sorted plain none | half | glibc-only | 0.823× | 1.028× | 0.785× | 0.765× |
| sorted plain snappy | absent | default | 0.944× | 0.964× | 0.992× | 0.877× |
| sorted delta none | absent | glibc-only | 1.022× | 1.803× | 0.995× | 1.019× |
| sorted delta none | narrow | default | 1.079× | 1.086× | 1.060× | 0.969× |
| sorted delta none | narrow | both-tuned | 1.106× | 0.992× | 1.121× | 1.124× |
| sorted delta none | narrow | glibc-only | 0.999× | 1.010× | 1.261× | 0.969× |
| sorted delta none | half | reuse | 0.786× | 0.818× | 0.790× | 0.775× |
| sorted delta none | half | both-tuned | 1.089× | 0.928× | 0.789× | 1.243× |
| sorted delta none | half | glibc-only | 0.836× | 0.691× | 0.946× | 0.833× |
| sorted delta snappy | narrow | reuse | 0.791× | 1.094× | 0.746× | 0.830× |
| sorted delta snappy | narrow | glibc-only | 0.836× | 1.097× | 1.118× | 0.770× |
| sorted delta snappy | half | reuse | 0.955× | 1.036× | 0.898× | 0.994× |
| sorted delta snappy | half | both-tuned | 0.875× | 0.869× | 0.867× | 1.119× |
| sorted delta snappy | half | glibc-only | 1.009× | 1.022× | 1.123× | 0.746× |
| permuted plain none | narrow | default | 0.705× | 0.571× | 0.622× | 0.878× |
| permuted plain none | narrow | reuse | 0.716× | 0.719× | 0.737× | 1.001× |
| permuted plain none | narrow | both-tuned | 0.737× | 1.060× | 0.806× | 0.608× |
| permuted plain none | narrow | glibc-only | 1.033× | 0.991× | 1.197× | 1.062× |
| permuted plain none | half | reuse | 0.691× | 0.612× | 0.887× | 0.690× |
| permuted plain none | half | both-tuned | 0.886× | 0.666× | 0.926× | 1.055× |
| permuted plain none | half | glibc-only | 0.947× | 0.497× | 0.936× | 1.584× |
| permuted plain snappy | absent | both-tuned | 1.021× | 1.583× | 0.966× | 1.031× |
| permuted plain snappy | narrow | both-tuned | 0.927× | 1.257× | 0.798× | 0.751× |
| permuted plain snappy | narrow | glibc-only | 0.754× | 1.215× | 0.729× | 0.722× |
| permuted plain snappy | half | reuse | 0.838× | 0.788× | 1.041× | 0.883× |
| permuted plain snappy | half | both-tuned | 0.841× | 0.614× | 0.833× | 0.881× |
| permuted plain snappy | half | glibc-only | 0.998× | 0.796× | 1.173× | 1.041× |
| permuted delta none | narrow | default | 0.271× | 0.224× | 0.231× | 0.323× |
| permuted delta none | narrow | reuse | 0.304× | 0.304× | 0.418× | 0.248× |
| permuted delta none | narrow | both-tuned | 0.279× | 0.227× | 0.332× | 0.432× |
| permuted delta none | narrow | glibc-only | 0.293× | 0.266× | 0.285× | 0.313× |
| permuted delta none | half | default | 0.889× | 0.874× | 0.899× | 1.164× |
| permuted delta none | half | reuse | 0.318× | 0.261× | 0.357× | 0.339× |
| permuted delta none | half | both-tuned | 0.359× | 0.360× | 0.434× | 0.142× |
| permuted delta none | half | glibc-only | 0.520× | 0.456× | 0.514× | 0.448× |
| permuted delta snappy | narrow | default | 0.327× | 0.232× | 0.327× | 0.393× |
| permuted delta snappy | narrow | reuse | 0.364× | 0.359× | 0.379× | 0.264× |
| permuted delta snappy | narrow | both-tuned | 0.348× | 0.401× | 0.292× | 0.343× |
| permuted delta snappy | narrow | glibc-only | 0.261× | 0.352× | 0.286× | 0.179× |
| permuted delta snappy | half | default | 0.584× | 0.447× | 0.684× | 0.717× |
| permuted delta snappy | half | reuse | 0.373× | 0.295× | 0.429× | 0.390× |
| permuted delta snappy | half | both-tuned | 0.326× | 0.355× | 0.382× | 0.226× |
| permuted delta snappy | half | glibc-only | 0.405× | 0.295× | 0.401× | 0.404× |
