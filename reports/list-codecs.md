# PLAIN and dictionary LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/c64a53ab89ef6fb32bdf22848ffa56fb173d206d) · [Raw nanoseconds](../results/list-codecs.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. Four row groups per file and one V1 data page per group on CPU 6.
Both readers use the same arrow-rs file. Both APIs use compact i64 values
and i16 repetition and definition levels. Writers omit statistics, indexes and CRCs.
Each range describes nonempty lists. The inputs also include null and empty lists
and 20% null probability per element. Row counts are 131,072, 32,768 and 4,096.
PLAIN values span signed INT64. Dictionary cases map the same values to 64 keys.
List lengths, null positions and row group boundaries are identical across encodings.
Snappy covers both level streams and the value stream in each data page.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 1–3 items / PLAIN | read | 2.412× | 1.529× | 1.541× | 1.502× |
| 1–3 items / PLAIN | write | 4.423× | 4.063× | 3.842× | 3.623× |
| 1–3 items / PLAIN Snappy | read | 1.489× | 1.041× | 1.564× | 1.553× |
| 1–3 items / PLAIN Snappy | write | 2.817× | 3.893× | 2.695× | 2.435× |
| 1–3 items / dict | read | 1.747× | 2.276× | 1.756× | 1.696× |
| 1–3 items / dict | write | 3.361× | 4.370× | 3.376× | 3.186× |
| 1–3 items / dict Snappy | read | 1.830× | 1.892× | 1.744× | 1.696× |
| 1–3 items / dict Snappy | write | 1.923× | 2.273× | 2.418× | 2.209× |
| 1–15 items / PLAIN | read | 1.491× | 1.776× | 1.203× | 1.682× |
| 1–15 items / PLAIN | write | 5.402× | 5.608× | 5.132× | 3.618× |
| 1–15 items / PLAIN Snappy | read | 1.295× | 1.365× | 1.423× | 1.635× |
| 1–15 items / PLAIN Snappy | write | 2.874× | 5.472× | 2.685× | 2.349× |
| 1–15 items / dict | read | 1.456× | 1.799× | 2.555× | 1.799× |
| 1–15 items / dict | write | 2.593× | 4.324× | 4.079× | 5.236× |
| 1–15 items / dict Snappy | read | 1.468× | 1.530× | 2.183× | 1.507× |
| 1–15 items / dict Snappy | write | 2.925× | 2.087× | 2.348× | 2.985× |
| 1–127 items / PLAIN | read | 2.127× | 2.267× | 2.212× | 1.957× |
| 1–127 items / PLAIN | write | 5.529× | 7.077× | 6.060× | 6.439× |
| 1–127 items / PLAIN Snappy | read | 1.609× | 1.640× | 1.660× | 1.737× |
| 1–127 items / PLAIN Snappy | write | 2.672× | 3.981× | 3.194× | 3.598× |
| 1–127 items / dict | read | 2.301× | 3.052× | 2.298× | 2.323× |
| 1–127 items / dict | write | 4.002× | 3.507× | 4.943× | 3.985× |
| 1–127 items / dict Snappy | read | 1.806× | 2.052× | 2.049× | 1.751× |
| 1–127 items / dict Snappy | write | 2.244× | 3.240× | 2.124× | 2.560× |

parquet-rt led in **96/96** pooled cells and in all rounds for **95/96** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / PLAIN | read | 154.0 | 371.5 |
| 1–3 items / PLAIN | write | 605.3 | 2677.4 |
| 1–3 items / PLAIN Snappy | read | 184.8 | 275.1 |
| 1–3 items / PLAIN Snappy | write | 976.4 | 2750.5 |
| 1–3 items / dict | read | 223.9 | 391.1 |
| 1–3 items / dict | write | 793.9 | 2668.5 |
| 1–3 items / dict Snappy | read | 348.3 | 637.4 |
| 1–3 items / dict Snappy | write | 1385.7 | 2664.1 |
| 1–15 items / PLAIN | read | 301.1 | 448.9 |
| 1–15 items / PLAIN | write | 419.2 | 2264.4 |
| 1–15 items / PLAIN Snappy | read | 379.9 | 491.9 |
| 1–15 items / PLAIN Snappy | write | 655.1 | 1882.8 |
| 1–15 items / dict | read | 440.1 | 640.7 |
| 1–15 items / dict | write | 788.2 | 2043.7 |
| 1–15 items / dict Snappy | read | 445.1 | 653.3 |
| 1–15 items / dict Snappy | write | 905.8 | 2649.1 |
| 1–127 items / PLAIN | read | 207.3 | 440.8 |
| 1–127 items / PLAIN | write | 270.1 | 1493.4 |
| 1–127 items / PLAIN Snappy | read | 358.0 | 576.1 |
| 1–127 items / PLAIN Snappy | write | 674.4 | 1801.9 |
| 1–127 items / dict | read | 214.2 | 492.9 |
| 1–127 items / dict | write | 389.2 | 1557.7 |
| 1–127 items / dict Snappy | read | 323.0 | 583.3 |
| 1–127 items / dict Snappy | write | 968.9 | 2174.3 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / PLAIN | 1,549,774 | 1,551,209 |
| 1–3 items / PLAIN Snappy | 1,547,355 | 1,551,293 |
| 1–3 items / dict | 230,962 | 232,783 |
| 1–3 items / dict Snappy | 227,545 | 231,834 |
| 1–15 items / PLAIN | 1,548,298 | 1,558,926 |
| 1–15 items / PLAIN Snappy | 1,538,046 | 1,548,623 |
| 1–15 items / dict | 226,588 | 237,604 |
| 1–15 items / dict Snappy | 215,329 | 226,264 |
| 1–127 items / PLAIN | 1,537,358 | 1,523,425 |
| 1–127 items / PLAIN Snappy | 1,505,664 | 1,510,485 |
| 1–127 items / dict | 223,826 | 210,278 |
| 1–127 items / dict Snappy | 191,127 | 196,303 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| 1–3 items / PLAIN Snappy | read | reuse | 0.993× | 1.589× | 1.025× |
