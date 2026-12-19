# V2 LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/bfb0bbfa61b827a0e171c53e5517e7bdd31125e7) · [Raw nanoseconds](../results/list-v2.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. Four row groups per file and one uncompressed V2 data page per group on CPU 6.
Both readers use the same arrow-rs file. Both APIs use compact i64 values
and i16 repetition and definition levels. Writers omit statistics, indexes and CRCs.
Each range describes nonempty lists. The inputs also include null and empty lists
and 20% null probability per element. Row counts are 131,072, 32,768 and 4,096.
The wire check requires V2 data pages without CRCs from both writers.
PLAIN, split and random delta use identical signed INT64 values. Increasing delta
uses steps of 1 to 16. Dictionary inputs have 64 keys. All share the same levels.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 1–3 items / V2 PLAIN | read | 1.726× | 2.353× | 1.830× | 1.584× |
| 1–3 items / V2 PLAIN | write | 3.476× | 4.300× | 4.463× | 3.233× |
| 1–3 items / V2 dict | read | 2.034× | 1.892× | 1.429× | 1.919× |
| 1–3 items / V2 dict | write | 2.991× | 2.638× | 3.069× | 2.694× |
| 1–3 items / V2 split | read | 1.906× | 2.313× | 2.942× | 2.738× |
| 1–3 items / V2 split | write | 2.822× | 3.950× | 3.292× | 3.281× |
| 1–3 items / V2 delta random | read | 1.506× | 1.776× | 1.510× | 1.280× |
| 1–3 items / V2 delta random | write | 3.928× | 5.062× | 3.521× | 3.147× |
| 1–3 items / V2 delta increasing | read | 1.641× | 1.498× | 1.732× | 1.832× |
| 1–3 items / V2 delta increasing | write | 3.512× | 3.922× | 4.015× | 3.706× |
| 1–15 items / V2 PLAIN | read | 1.794× | 1.807× | 1.744× | 1.664× |
| 1–15 items / V2 PLAIN | write | 4.651× | 5.974× | 5.399× | 5.001× |
| 1–15 items / V2 dict | read | 2.049× | 1.989× | 1.915× | 2.116× |
| 1–15 items / V2 dict | write | 3.368× | 3.337× | 3.368× | 3.354× |
| 1–15 items / V2 split | read | 2.518× | 1.896× | 1.722× | 2.571× |
| 1–15 items / V2 split | write | 3.465× | 3.481× | 3.252× | 3.454× |
| 1–15 items / V2 delta random | read | 1.708× | 1.691× | 1.708× | 1.649× |
| 1–15 items / V2 delta random | write | 5.233× | 8.200× | 5.225× | 5.994× |
| 1–15 items / V2 delta increasing | read | 1.843× | 1.878× | 1.728× | 1.882× |
| 1–15 items / V2 delta increasing | write | 4.862× | 5.429× | 5.062× | 5.237× |
| 1–127 items / V2 PLAIN | read | 2.401× | 2.226× | 3.410× | 2.214× |
| 1–127 items / V2 PLAIN | write | 5.945× | 6.168× | 4.377× | 4.696× |
| 1–127 items / V2 dict | read | 1.948× | 2.148× | 2.115× | 2.055× |
| 1–127 items / V2 dict | write | 2.133× | 2.513× | 2.876× | 3.120× |
| 1–127 items / V2 split | read | 3.954× | 1.899× | 2.697× | 2.704× |
| 1–127 items / V2 split | write | 2.714× | 3.347× | 3.062× | 2.799× |
| 1–127 items / V2 delta random | read | 1.716× | 1.883× | 2.122× | 1.709× |
| 1–127 items / V2 delta random | write | 5.960× | 6.294× | 4.668× | 5.034× |
| 1–127 items / V2 delta increasing | read | 2.283× | 2.050× | 2.090× | 2.087× |
| 1–127 items / V2 delta increasing | write | 4.102× | 5.394× | 5.453× | 6.164× |

parquet-rt led in **120/120** pooled cells and in all rounds for **120/120** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / V2 PLAIN | read | 240.5 | 415.1 |
| 1–3 items / V2 PLAIN | write | 1189.1 | 4133.4 |
| 1–3 items / V2 dict | read | 395.8 | 805.0 |
| 1–3 items / V2 dict | write | 1413.2 | 4226.8 |
| 1–3 items / V2 split | read | 320.3 | 610.5 |
| 1–3 items / V2 split | write | 1399.5 | 3950.1 |
| 1–3 items / V2 delta random | read | 427.2 | 643.5 |
| 1–3 items / V2 delta random | write | 1060.8 | 4166.9 |
| 1–3 items / V2 delta increasing | read | 345.0 | 566.2 |
| 1–3 items / V2 delta increasing | write | 904.4 | 3176.5 |
| 1–15 items / V2 PLAIN | read | 343.6 | 616.5 |
| 1–15 items / V2 PLAIN | write | 461.5 | 2146.2 |
| 1–15 items / V2 dict | read | 461.6 | 945.8 |
| 1–15 items / V2 dict | write | 916.7 | 3087.2 |
| 1–15 items / V2 split | read | 418.5 | 1054.0 |
| 1–15 items / V2 split | write | 760.5 | 2635.5 |
| 1–15 items / V2 delta random | read | 336.8 | 575.1 |
| 1–15 items / V2 delta random | write | 583.9 | 3055.9 |
| 1–15 items / V2 delta increasing | read | 408.0 | 752.0 |
| 1–15 items / V2 delta increasing | write | 600.9 | 2921.6 |
| 1–127 items / V2 PLAIN | read | 213.4 | 512.5 |
| 1–127 items / V2 PLAIN | write | 256.5 | 1524.8 |
| 1–127 items / V2 dict | read | 334.7 | 652.1 |
| 1–127 items / V2 dict | write | 820.5 | 1750.4 |
| 1–127 items / V2 split | read | 207.2 | 819.5 |
| 1–127 items / V2 split | write | 741.2 | 2012.0 |
| 1–127 items / V2 delta random | read | 268.2 | 460.2 |
| 1–127 items / V2 delta random | write | 297.0 | 1770.0 |
| 1–127 items / V2 delta increasing | read | 271.0 | 618.5 |
| 1–127 items / V2 delta increasing | write | 444.8 | 1824.7 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / V2 PLAIN | 1,549,790 | 1,551,225 |
| 1–3 items / V2 dict | 230,978 | 232,799 |
| 1–3 items / V2 split | 1,549,790 | 1,551,225 |
| 1–3 items / V2 delta random | 1,560,894 | 1,562,329 |
| 1–3 items / V2 delta increasing | 186,935 | 188,369 |
| 1–15 items / V2 PLAIN | 1,548,314 | 1,558,946 |
| 1–15 items / V2 dict | 226,604 | 237,624 |
| 1–15 items / V2 split | 1,548,314 | 1,558,946 |
| 1–15 items / V2 delta random | 1,559,338 | 1,569,970 |
| 1–15 items / V2 delta increasing | 182,475 | 193,106 |
| 1–127 items / V2 PLAIN | 1,522,767 | 1,523,437 |
| 1–127 items / V2 dict | 209,235 | 210,290 |
| 1–127 items / V2 split | 1,522,767 | 1,523,437 |
| 1–127 items / V2 delta random | 1,533,031 | 1,533,701 |
| 1–127 items / V2 delta increasing | 165,324 | 165,993 |
