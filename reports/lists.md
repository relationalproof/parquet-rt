# Nullable LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/25e54cf4f0534fbfe78ef903e5b06cd1df37c67b) · [Raw nanoseconds](../results/lists.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. Four row groups per file and one uncompressed PLAIN V1 page per group on CPU 6.
Both readers use the same arrow-rs file. Both APIs use compact i64 values
and i16 repetition and definition levels. Writers omit statistics, indexes and CRCs.
Each range describes nonempty lists. The inputs also include null and empty lists
and 20% null probability per element. Row counts are 131,072, 32,768 and 4,096.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 1–3 items | read | 1.589× | 2.467× | 1.957× | 1.786× |
| 1–3 items | write | 3.457× | 6.107× | 5.774× | 5.563× |
| 1–15 items | read | 1.695× | 1.523× | 1.685× | 1.681× |
| 1–15 items | write | 4.459× | 5.741× | 4.773× | 4.636× |
| 1–127 items | read | 2.140× | 2.278× | 2.359× | 2.275× |
| 1–127 items | write | 5.306× | 6.796× | 5.404× | 5.336× |

parquet-rt led in **24/24** pooled cells and in all rounds for **24/24** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items | read | 192.4 | 305.8 |
| 1–3 items | write | 727.4 | 2514.9 |
| 1–15 items | read | 274.0 | 464.5 |
| 1–15 items | write | 376.6 | 1679.2 |
| 1–127 items | read | 166.5 | 356.4 |
| 1–127 items | write | 214.5 | 1138.2 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items | 1,549,774 | 1,551,209 |
| 1–15 items | 1,548,298 | 1,558,926 |
| 1–127 items | 1,537,358 | 1,523,425 |
