# Indexed LIST of UINT64 scans versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/8f1d93a997da95e3ab8f36a81531f6cfade39482) · [Raw nanoseconds](../results/list-scan-repeat.csv) · [Method](../perf/README.md#indexed-list-of-uint64-scans)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. Both engines read the same PyArrow file, one nullable LIST of nullable UINT64 column,
262,144 rows in 4 groups with 4,096 rows per V2 page.
Each timed call parses the metadata and page indexes, skips excluded pages and returns
row numbers and values. The reuse policy retains both output vectors in each engine.
Ratios divide arrow-rs time by parquet-rt time using pooled medians of 3 rounds
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Query | Decoded pages | Hits | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|---:|---:|
| list-sorted plain none | absent | 0 | 0 | 1.422× | 1.378× | 1.380× | 1.365× |
| list-sorted plain none | narrow | 2 | 2,304 | 0.649× | 0.532× | 0.560× | 0.557× |
| list-sorted plain none | half | 32 | 147,456 | 1.699× | 0.678× | 0.729× | 0.749× |
| list-sorted plain snappy | absent | 0 | 0 | 1.456× | 1.346× | 1.367× | 1.349× |
| list-sorted plain snappy | narrow | 2 | 2,304 | 0.637× | 0.568× | 0.591× | 0.603× |
| list-sorted plain snappy | half | 32 | 147,456 | 1.108× | 0.654× | 0.691× | 0.741× |
| list-sorted delta none | absent | 0 | 0 | 1.492× | 1.460× | 1.395× | 1.417× |
| list-sorted delta none | narrow | 2 | 2,304 | 0.601× | 0.497× | 0.533× | 0.494× |
| list-sorted delta none | half | 32 | 147,456 | 1.082× | 0.569× | 0.609× | 0.609× |
| list-sorted delta snappy | absent | 0 | 0 | 1.432× | 1.311× | 1.437× | 1.453× |
| list-sorted delta snappy | narrow | 2 | 2,304 | 0.447× | 0.476× | 0.521× | 0.569× |
| list-sorted delta snappy | half | 32 | 147,456 | 1.302× | 0.508× | 0.643× | 0.621× |
| list-permuted plain none | absent | 0 | 0 | 1.283× | 0.947× | 1.331× | 2.206× |
| list-permuted plain none | narrow | 64 | 2,304 | 0.452× | 0.466× | 0.469× | 0.493× |
| list-permuted plain none | half | 64 | 147,456 | 0.866× | 0.455× | 0.544× | 0.445× |
| list-permuted plain snappy | absent | 0 | 0 | 1.411× | 1.453× | 1.433× | 1.457× |
| list-permuted plain snappy | narrow | 64 | 2,304 | 0.586× | 0.614× | 0.575× | 0.601× |
| list-permuted plain snappy | half | 64 | 147,456 | 0.852× | 0.644× | 0.642× | 0.636× |
| list-permuted delta none | absent | 0 | 0 | 1.361× | 1.373× | 1.370× | 1.419× |
| list-permuted delta none | narrow | 64 | 2,304 | 0.319× | 0.309× | 0.263× | 0.451× |
| list-permuted delta none | half | 64 | 147,456 | 0.742× | 0.510× | 0.529× | 0.525× |
| list-permuted delta snappy | absent | 0 | 0 | 1.405× | 1.345× | 1.334× | 1.411× |
| list-permuted delta snappy | narrow | 64 | 2,304 | 0.432× | 0.266× | 0.305× | 0.267× |
| list-permuted delta snappy | half | 64 | 147,456 | 1.036× | 0.550× | 0.541× | 0.553× |

| Profile | Pooled leads | Median | Minimum |
|---|---:|---:|---:|
| default | 13/24 | 1.059× | 0.319× |
| reuse | 7/24 | 0.591× | 0.266× |
| both-tuned | 8/24 | 0.625× | 0.263× |
| glibc-only | 8/24 | 0.615× | 0.267× |
| all | 36/96 | 0.643× | 0.263× |

parquet-rt led in every round and overall for 33/96 comparisons.

## Ties or losses overall or in any round

| Input | Query | Profile | Pooled | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|---:|
| list-sorted plain none | narrow | default | 0.649× | 0.723× | 0.635× | 0.633× |
| list-sorted plain none | narrow | reuse | 0.532× | 0.380× | 0.557× | 0.575× |
| list-sorted plain none | narrow | both-tuned | 0.560× | 0.641× | 0.491× | 0.559× |
| list-sorted plain none | narrow | glibc-only | 0.557× | 0.557× | 0.602× | 0.611× |
| list-sorted plain none | half | reuse | 0.678× | 0.668× | 0.706× | 0.667× |
| list-sorted plain none | half | both-tuned | 0.729× | 0.761× | 0.697× | 0.752× |
| list-sorted plain none | half | glibc-only | 0.749× | 0.768× | 0.686× | 0.776× |
| list-sorted plain snappy | narrow | default | 0.637× | 0.617× | 0.635× | 0.646× |
| list-sorted plain snappy | narrow | reuse | 0.568× | 0.572× | 0.576× | 0.537× |
| list-sorted plain snappy | narrow | both-tuned | 0.591× | 0.531× | 0.590× | 0.601× |
| list-sorted plain snappy | narrow | glibc-only | 0.603× | 0.632× | 0.568× | 0.697× |
| list-sorted plain snappy | half | reuse | 0.654× | 0.650× | 0.646× | 0.660× |
| list-sorted plain snappy | half | both-tuned | 0.691× | 0.684× | 0.686× | 0.727× |
| list-sorted plain snappy | half | glibc-only | 0.741× | 0.714× | 0.741× | 0.741× |
| list-sorted delta none | narrow | default | 0.601× | 0.575× | 0.620× | 0.591× |
| list-sorted delta none | narrow | reuse | 0.497× | 0.485× | 0.522× | 0.481× |
| list-sorted delta none | narrow | both-tuned | 0.533× | 0.602× | 0.848× | 0.552× |
| list-sorted delta none | narrow | glibc-only | 0.494× | 0.510× | 0.474× | 0.491× |
| list-sorted delta none | half | reuse | 0.569× | 0.626× | 0.545× | 0.570× |
| list-sorted delta none | half | both-tuned | 0.609× | 0.421× | 0.502× | 0.526× |
| list-sorted delta none | half | glibc-only | 0.609× | 0.650× | 0.511× | 0.640× |
| list-sorted delta snappy | narrow | default | 0.447× | 0.475× | 0.445× | 0.442× |
| list-sorted delta snappy | narrow | reuse | 0.476× | 0.495× | 0.474× | 0.459× |
| list-sorted delta snappy | narrow | both-tuned | 0.521× | 0.482× | 0.547× | 0.505× |
| list-sorted delta snappy | narrow | glibc-only | 0.569× | 0.537× | 0.555× | 0.525× |
| list-sorted delta snappy | half | reuse | 0.508× | 0.368× | 0.470× | 0.569× |
| list-sorted delta snappy | half | both-tuned | 0.643× | 0.646× | 0.557× | 0.596× |
| list-sorted delta snappy | half | glibc-only | 0.621× | 0.612× | 0.609× | 0.636× |
| list-permuted plain none | absent | reuse | 0.947× | 0.946× | 0.965× | 1.304× |
| list-permuted plain none | absent | both-tuned | 1.331× | 1.491× | 1.336× | 0.919× |
| list-permuted plain none | narrow | default | 0.452× | 0.477× | 0.439× | 0.455× |
| list-permuted plain none | narrow | reuse | 0.466× | 0.485× | 0.480× | 0.438× |
| list-permuted plain none | narrow | both-tuned | 0.469× | 0.476× | 0.460× | 0.469× |
| list-permuted plain none | narrow | glibc-only | 0.493× | 0.462× | 0.494× | 0.507× |
| list-permuted plain none | half | default | 0.866× | 0.835× | 0.866× | 0.979× |
| list-permuted plain none | half | reuse | 0.455× | 0.545× | 0.238× | 0.476× |
| list-permuted plain none | half | both-tuned | 0.544× | 0.474× | 0.668× | 0.579× |
| list-permuted plain none | half | glibc-only | 0.445× | 0.406× | 0.631× | 0.539× |
| list-permuted plain snappy | narrow | default | 0.586× | 0.557× | 0.558× | 0.627× |
| list-permuted plain snappy | narrow | reuse | 0.614× | 0.479× | 0.618× | 0.593× |
| list-permuted plain snappy | narrow | both-tuned | 0.575× | 0.574× | 0.594× | 0.569× |
| list-permuted plain snappy | narrow | glibc-only | 0.601× | 0.609× | 0.633× | 0.587× |
| list-permuted plain snappy | half | default | 0.852× | 0.830× | 0.842× | 0.929× |
| list-permuted plain snappy | half | reuse | 0.644× | 0.699× | 0.613× | 0.591× |
| list-permuted plain snappy | half | both-tuned | 0.642× | 0.636× | 0.648× | 0.984× |
| list-permuted plain snappy | half | glibc-only | 0.636× | 0.615× | 0.589× | 0.656× |
| list-permuted delta none | absent | both-tuned | 1.370× | 0.982× | 1.628× | 1.357× |
| list-permuted delta none | narrow | default | 0.319× | 0.320× | 0.264× | 0.335× |
| list-permuted delta none | narrow | reuse | 0.309× | 0.339× | 0.331× | 0.333× |
| list-permuted delta none | narrow | both-tuned | 0.263× | 0.191× | 0.371× | 0.363× |
| list-permuted delta none | narrow | glibc-only | 0.451× | 0.293× | 0.423× | 0.469× |
| list-permuted delta none | half | default | 0.742× | 0.708× | 0.760× | 0.728× |
| list-permuted delta none | half | reuse | 0.510× | 0.507× | 0.503× | 0.510× |
| list-permuted delta none | half | both-tuned | 0.529× | 0.508× | 0.513× | 0.542× |
| list-permuted delta none | half | glibc-only | 0.525× | 0.484× | 0.536× | 0.537× |
| list-permuted delta snappy | narrow | default | 0.432× | 0.442× | 0.407× | 0.435× |
| list-permuted delta snappy | narrow | reuse | 0.266× | 0.347× | 0.267× | 0.310× |
| list-permuted delta snappy | narrow | both-tuned | 0.305× | 0.359× | 0.317× | 0.305× |
| list-permuted delta snappy | narrow | glibc-only | 0.267× | 0.355× | 0.279× | 0.230× |
| list-permuted delta snappy | half | default | 1.036× | 0.987× | 1.667× | 0.858× |
| list-permuted delta snappy | half | reuse | 0.550× | 0.552× | 0.539× | 0.585× |
| list-permuted delta snappy | half | both-tuned | 0.541× | 0.563× | 0.508× | 0.545× |
| list-permuted delta snappy | half | glibc-only | 0.553× | 0.541× | 0.575× | 0.547× |
