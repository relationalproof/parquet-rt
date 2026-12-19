# Nullable LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/42257b63289547fb78ada2eb17941d52e240c1c6) · [Raw nanoseconds](../results/lists.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. Four row groups per file and one uncompressed PLAIN V1 page per group on CPU 6.
Both readers use the same arrow-rs file. Both APIs use compact i64 values
and i16 repetition and definition levels. Writers omit statistics, indexes and CRCs.
Each range describes nonempty lists. The inputs also include null and empty lists
and 20% null probability per element. Row counts are 131,072, 32,768 and 4,096.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 1–3 items | read | 1.023× | 1.642× | 1.159× | 1.572× |
| 1–3 items | write | 3.661× | 4.173× | 3.832× | 3.737× |
| 1–15 items | read | 1.872× | 1.694× | 1.699× | 1.651× |
| 1–15 items | write | 4.978× | 5.521× | 5.013× | 4.586× |
| 1–127 items | read | 2.263× | 2.215× | 2.348× | 2.241× |
| 1–127 items | write | 5.195× | 6.858× | 5.220× | 5.352× |

parquet-rt led in **24/24** pooled cells and in all rounds for **23/24** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items | read | 256.5 | 262.3 |
| 1–3 items | write | 787.7 | 2883.9 |
| 1–15 items | read | 389.9 | 729.8 |
| 1–15 items | write | 498.0 | 2479.0 |
| 1–127 items | read | 145.7 | 329.7 |
| 1–127 items | write | 323.6 | 1680.8 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items | 1,549,774 | 1,551,209 |
| 1–15 items | 1,548,298 | 1,558,926 |
| 1–127 items | 1,537,358 | 1,523,425 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| 1–3 items | read | default | 1.026× | 0.967× | 1.615× |
