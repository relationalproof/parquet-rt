# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/938781084b291a746f9d190782e0a81a8d6276c4) · [Raw nanoseconds](../results/list-scan-repeat.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.345× | 1.372× | 1.373× | 1.362× |
| list-sorted plain none | narrow | 2 | 2,304 | 1.178× | 1.086× | 1.155× | 1.083× |
| list-sorted plain none | half | 32 | 147,456 | 2.393× | 1.223× | 1.348× | 1.288× |
| list-sorted plain snappy | absent | 0 | 0 | 1.356× | 1.397× | 1.414× | 1.309× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 1.348× | 1.252× | 1.281× | 1.260× |
| list-sorted plain snappy | half | 32 | 147,456 | 3.192× | 1.625× | 1.599× | 1.799× |
| list-sorted delta none | absent | 0 | 0 | 1.679× | 1.386× | 1.374× | 1.042× |
| list-sorted delta none | narrow | 2 | 2,304 | 1.986× | 1.148× | 1.107× | 1.073× |
| list-sorted delta none | half | 32 | 147,456 | 2.411× | 0.744× | 1.808× | 1.361× |
| list-sorted delta snappy | absent | 0 | 0 | 1.639× | 1.672× | 1.637× | 1.616× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 0.996× | 1.079× | 0.728× | 0.730× |
| list-sorted delta snappy | half | 32 | 147,456 | 3.072× | 1.831× | 1.424× | 1.402× |
| list-permuted plain none | absent | 0 | 0 | 1.604× | 1.639× | 1.641× | 1.592× |
| list-permuted plain none | narrow | 64 | 2,304 | 0.889× | 0.997× | 1.125× | 1.041× |
| list-permuted plain none | half | 64 | 147,456 | 1.945× | 1.557× | 1.193× | 1.307× |
| list-permuted plain snappy | absent | 0 | 0 | 1.680× | 1.651× | 1.685× | 1.650× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 2.001× | 1.601× | 1.046× | 1.443× |
| list-permuted plain snappy | half | 64 | 147,456 | 1.803× | 0.949× | 1.003× | 1.304× |
| list-permuted delta none | absent | 0 | 0 | 1.347× | 1.401× | 1.350× | 1.439× |
| list-permuted delta none | narrow | 64 | 2,304 | 1.011× | 1.094× | 1.115× | 1.076× |
| list-permuted delta none | half | 64 | 147,456 | 1.929× | 1.113× | 1.205× | 1.189× |
| list-permuted delta snappy | absent | 0 | 0 | 1.411× | 1.414× | 1.292× | 1.354× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 1.029× | 1.006× | 1.038× | 1.612× |
| list-permuted delta snappy | half | 64 | 147,456 | 1.670× | 1.122× | 1.266× | 1.363× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 22/24 | 1.655× | 0.889× |
| reuse | 21/24 | 1.312× | 0.744× |
| both-tuned | 23/24 | 1.287× | 0.728× |
| glibc-only | 23/24 | 1.332× | 0.730× |
| all | 89/96 | 1.355× | 0.728× |

parquet-rt led in every round and overall for 76/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | narrow | reuse | 1.086× | 1.085× | 0.928× | 1.097× |
| list-sorted delta none | absent | glibc-only | 1.042× | 0.997× | 1.010× | 1.656× |
| list-sorted delta none | narrow | reuse | 1.148× | 1.831× | 0.791× | 1.138× |
| list-sorted delta none | half | reuse | 0.744× | 1.185× | 1.175× | 0.740× |
| list-sorted delta snappy | narrow | default | 0.996× | 1.145× | 0.977× | 1.161× |
| list-sorted delta snappy | narrow | reuse | 1.079× | 1.077× | 1.103× | 0.699× |
| list-sorted delta snappy | narrow | both-tuned | 0.728× | 1.162× | 0.709× | 0.695× |
| list-sorted delta snappy | narrow | glibc-only | 0.730× | 0.717× | 1.227× | 0.699× |
| list-permuted plain none | narrow | default | 0.889× | 0.526× | 0.951× | 1.071× |
| list-permuted plain none | narrow | reuse | 0.997× | 1.721× | 0.985× | 0.964× |
| list-permuted plain none | narrow | glibc-only | 1.041× | 1.755× | 1.040× | 0.949× |
| list-permuted plain none | half | both-tuned | 1.193× | 0.957× | 1.242× | 1.169× |
| list-permuted plain snappy | half | reuse | 0.949× | 2.494× | 0.744× | 0.639× |
| list-permuted plain snappy | half | both-tuned | 1.003× | 1.056× | 1.554× | 0.842× |
| list-permuted plain snappy | half | glibc-only | 1.304× | 1.183× | 1.731× | 0.991× |
| list-permuted delta none | narrow | default | 1.011× | 1.104× | 1.032× | 0.837× |
| list-permuted delta none | narrow | reuse | 1.094× | 0.714× | 1.134× | 1.107× |
| list-permuted delta none | narrow | glibc-only | 1.076× | 1.082× | 1.039× | 0.783× |
| list-permuted delta snappy | narrow | reuse | 1.006× | 1.014× | 1.164× | 0.964× |
| list-permuted delta snappy | narrow | both-tuned | 1.038× | 0.941× | 1.021× | 1.126× |
