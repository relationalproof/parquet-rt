# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/8f1d93a997da95e3ab8f36a81531f6cfade39482) · [Raw nanoseconds](../results/list-scan.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.346× | 1.253× | 1.337× | 1.289× |
| list-sorted plain none | narrow | 2 | 2,304 | 0.668× | 0.600× | 0.582× | 0.608× |
| list-sorted plain none | half | 32 | 147,456 | 1.295× | 0.685× | 0.774× | 0.733× |
| list-sorted plain snappy | absent | 0 | 0 | 1.269× | 1.387× | 1.243× | 1.433× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 0.630× | 0.604× | 0.682× | 0.649× |
| list-sorted plain snappy | half | 32 | 147,456 | 1.167× | 0.674× | 0.714× | 0.707× |
| list-sorted delta none | absent | 0 | 0 | 1.429× | 1.438× | 1.423× | 1.276× |
| list-sorted delta none | narrow | 2 | 2,304 | 0.705× | 0.482× | 0.490× | 0.490× |
| list-sorted delta none | half | 32 | 147,456 | 1.337× | 0.564× | 0.616× | 0.678× |
| list-sorted delta snappy | absent | 0 | 0 | 1.119× | 1.387× | 1.628× | 1.643× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 0.497× | 0.484× | 0.855× | 0.487× |
| list-sorted delta snappy | half | 32 | 147,456 | 1.278× | 0.557× | 0.554× | 0.592× |
| list-permuted plain none | absent | 0 | 0 | 1.423× | 1.337× | 0.971× | 1.286× |
| list-permuted plain none | narrow | 64 | 2,304 | 0.489× | 0.438× | 0.473× | 0.493× |
| list-permuted plain none | half | 64 | 147,456 | 0.939× | 0.590× | 0.632× | 0.626× |
| list-permuted plain snappy | absent | 0 | 0 | 1.449× | 1.354× | 1.413× | 1.381× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 0.605× | 0.602× | 0.604× | 0.602× |
| list-permuted plain snappy | half | 64 | 147,456 | 0.913× | 0.611× | 0.626× | 0.629× |
| list-permuted delta none | absent | 0 | 0 | 1.363× | 1.285× | 1.367× | 1.436× |
| list-permuted delta none | narrow | 64 | 2,304 | 0.458× | 0.440× | 0.422× | 0.440× |
| list-permuted delta none | half | 64 | 147,456 | 0.772× | 0.498× | 0.472× | 0.375× |
| list-permuted delta snappy | absent | 0 | 0 | 1.430× | 1.434× | 1.342× | 1.452× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 0.372× | 0.344× | 0.331× | 0.459× |
| list-permuted delta snappy | half | 64 | 147,456 | 0.851× | 0.476× | 0.352× | 0.521× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 12/24 | 1.029× | 0.372× |
| reuse | 8/24 | 0.603× | 0.344× |
| both-tuned | 7/24 | 0.657× | 0.331× |
| glibc-only | 8/24 | 0.639× | 0.375× |
| all | 35/96 | 0.680× | 0.331× |

parquet-rt led in every round and overall for 33/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | narrow | default | 0.668× | 0.638× | 0.753× | 0.635× |
| list-sorted plain none | narrow | reuse | 0.600× | 0.516× | 0.638× | 0.605× |
| list-sorted plain none | narrow | both-tuned | 0.582× | 0.637× | 0.586× | 0.564× |
| list-sorted plain none | narrow | glibc-only | 0.608× | 0.605× | 0.634× | 0.589× |
| list-sorted plain none | half | reuse | 0.685× | 0.692× | 0.664× | 0.697× |
| list-sorted plain none | half | both-tuned | 0.774× | 0.713× | 0.756× | 0.835× |
| list-sorted plain none | half | glibc-only | 0.733× | 0.723× | 0.738× | 0.768× |
| list-sorted plain snappy | absent | both-tuned | 1.243× | 1.232× | 1.486× | 0.925× |
| list-sorted plain snappy | narrow | default | 0.630× | 0.487× | 0.669× | 0.600× |
| list-sorted plain snappy | narrow | reuse | 0.604× | 0.613× | 0.621× | 0.538× |
| list-sorted plain snappy | narrow | both-tuned | 0.682× | 0.612× | 1.042× | 0.593× |
| list-sorted plain snappy | narrow | glibc-only | 0.649× | 0.578× | 0.658× | 0.666× |
| list-sorted plain snappy | half | reuse | 0.674× | 0.665× | 0.588× | 0.811× |
| list-sorted plain snappy | half | both-tuned | 0.714× | 0.692× | 0.717× | 0.740× |
| list-sorted plain snappy | half | glibc-only | 0.707× | 0.705× | 0.708× | 0.709× |
| list-sorted delta none | narrow | default | 0.705× | 0.869× | 0.700× | 0.541× |
| list-sorted delta none | narrow | reuse | 0.482× | 0.423× | 0.495× | 0.355× |
| list-sorted delta none | narrow | both-tuned | 0.490× | 0.489× | 0.506× | 0.515× |
| list-sorted delta none | narrow | glibc-only | 0.490× | 0.493× | 0.496× | 0.542× |
| list-sorted delta none | half | default | 1.337× | 1.002× | 0.971× | 1.602× |
| list-sorted delta none | half | reuse | 0.564× | 0.591× | 0.426× | 0.475× |
| list-sorted delta none | half | both-tuned | 0.616× | 0.637× | 0.406× | 0.612× |
| list-sorted delta none | half | glibc-only | 0.678× | 0.894× | 0.566× | 0.733× |
| list-sorted delta snappy | narrow | default | 0.497× | 0.428× | 0.539× | 0.505× |
| list-sorted delta snappy | narrow | reuse | 0.484× | 0.538× | 0.479× | 0.509× |
| list-sorted delta snappy | narrow | both-tuned | 0.855× | 0.843× | 0.837× | 0.817× |
| list-sorted delta snappy | narrow | glibc-only | 0.487× | 0.499× | 0.472× | 0.521× |
| list-sorted delta snappy | half | reuse | 0.557× | 0.599× | 0.535× | 0.447× |
| list-sorted delta snappy | half | both-tuned | 0.554× | 0.497× | 0.526× | 0.599× |
| list-sorted delta snappy | half | glibc-only | 0.592× | 0.640× | 0.546× | 0.936× |
| list-permuted plain none | absent | both-tuned | 0.971× | 0.888× | 0.982× | 1.374× |
| list-permuted plain none | narrow | default | 0.489× | 0.886× | 0.563× | 0.344× |
| list-permuted plain none | narrow | reuse | 0.438× | 0.322× | 0.486× | 0.471× |
| list-permuted plain none | narrow | both-tuned | 0.473× | 0.427× | 0.481× | 0.509× |
| list-permuted plain none | narrow | glibc-only | 0.493× | 0.511× | 0.489× | 0.460× |
| list-permuted plain none | half | default | 0.939× | 0.948× | 0.916× | 0.970× |
| list-permuted plain none | half | reuse | 0.590× | 0.591× | 0.588× | 0.591× |
| list-permuted plain none | half | both-tuned | 0.632× | 0.637× | 0.631× | 0.631× |
| list-permuted plain none | half | glibc-only | 0.626× | 0.635× | 0.631× | 0.620× |
| list-permuted plain snappy | narrow | default | 0.605× | 0.608× | 0.594× | 0.608× |
| list-permuted plain snappy | narrow | reuse | 0.602× | 0.608× | 0.624× | 0.587× |
| list-permuted plain snappy | narrow | both-tuned | 0.604× | 0.599× | 0.604× | 0.586× |
| list-permuted plain snappy | narrow | glibc-only | 0.602× | 0.613× | 0.586× | 0.589× |
| list-permuted plain snappy | half | default | 0.913× | 0.959× | 0.571× | 0.980× |
| list-permuted plain snappy | half | reuse | 0.611× | 0.652× | 0.591× | 0.785× |
| list-permuted plain snappy | half | both-tuned | 0.626× | 0.826× | 0.681× | 0.427× |
| list-permuted plain snappy | half | glibc-only | 0.629× | 0.987× | 0.663× | 0.553× |
| list-permuted delta none | narrow | default | 0.458× | 0.438× | 0.453× | 0.462× |
| list-permuted delta none | narrow | reuse | 0.440× | 0.391× | 0.458× | 0.436× |
| list-permuted delta none | narrow | both-tuned | 0.422× | 0.407× | 0.444× | 0.429× |
| list-permuted delta none | narrow | glibc-only | 0.440× | 0.439× | 0.434× | 0.446× |
| list-permuted delta none | half | default | 0.772× | 0.713× | 0.774× | 0.783× |
| list-permuted delta none | half | reuse | 0.498× | 0.507× | 0.474× | 0.492× |
| list-permuted delta none | half | both-tuned | 0.472× | 0.534× | 0.422× | 0.383× |
| list-permuted delta none | half | glibc-only | 0.375× | 0.340× | 0.408× | 0.363× |
| list-permuted delta snappy | narrow | default | 0.372× | 0.376× | 0.352× | 0.383× |
| list-permuted delta snappy | narrow | reuse | 0.344× | 0.375× | 0.324× | 0.380× |
| list-permuted delta snappy | narrow | both-tuned | 0.331× | 0.341× | 0.227× | 0.386× |
| list-permuted delta snappy | narrow | glibc-only | 0.459× | 0.406× | 0.479× | 0.453× |
| list-permuted delta snappy | half | default | 0.851× | 0.839× | 0.984× | 0.783× |
| list-permuted delta snappy | half | reuse | 0.476× | 0.494× | 0.298× | 0.503× |
| list-permuted delta snappy | half | both-tuned | 0.352× | 0.333× | 0.406× | 0.309× |
| list-permuted delta snappy | half | glibc-only | 0.521× | 0.576× | 0.490× | 0.517× |
