# V2 LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/19edd860e9eea94f41f2238e5eb73693e3268a00) · [Raw nanoseconds](../results/list-v2.csv) · [Reproduction](../perf/README.md)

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
| 1–3 items / V2 PLAIN | read | 1.581× | 1.575× | 1.583× | 1.576× |
| 1–3 items / V2 PLAIN | write | 3.127× | 3.524× | 3.464× | 3.148× |
| 1–3 items / V2 dict | read | 1.736× | 1.756× | 1.770× | 1.754× |
| 1–3 items / V2 dict | write | 2.998× | 3.003× | 3.238× | 2.996× |
| 1–3 items / V2 split | read | 2.145× | 2.138× | 2.192× | 2.134× |
| 1–3 items / V2 split | write | 2.524× | 2.833× | 2.717× | 2.535× |
| 1–3 items / V2 delta random | read | 1.474× | 1.482× | 1.493× | 1.481× |
| 1–3 items / V2 delta random | write | 3.533× | 4.114× | 3.843× | 3.534× |
| 1–3 items / V2 delta increasing | read | 1.612× | 1.630× | 1.617× | 1.616× |
| 1–3 items / V2 delta increasing | write | 3.461× | 3.521× | 3.784× | 3.446× |
| 1–15 items / V2 PLAIN | read | 1.645× | 1.657× | 1.672× | 1.637× |
| 1–15 items / V2 PLAIN | write | 4.458× | 5.155× | 4.769× | 4.465× |
| 1–15 items / V2 dict | read | 1.792× | 1.796× | 1.822× | 1.789× |
| 1–15 items / V2 dict | write | 3.735× | 3.760× | 3.943× | 3.756× |
| 1–15 items / V2 split | read | 2.061× | 2.025× | 2.063× | 2.044× |
| 1–15 items / V2 split | write | 2.961× | 3.349× | 3.066× | 2.946× |
| 1–15 items / V2 delta random | read | 1.571× | 1.579× | 1.618× | 1.574× |
| 1–15 items / V2 delta random | write | 4.902× | 6.024× | 5.235× | 4.876× |
| 1–15 items / V2 delta increasing | read | 1.690× | 1.671× | 1.707× | 1.608× |
| 1–15 items / V2 delta increasing | write | 4.904× | 4.922× | 5.182× | 5.005× |
| 1–127 items / V2 PLAIN | read | 2.223× | 2.151× | 2.278× | 2.354× |
| 1–127 items / V2 PLAIN | write | 5.494× | 6.883× | 5.717× | 5.432× |
| 1–127 items / V2 dict | read | 2.262× | 2.311× | 2.351× | 2.313× |
| 1–127 items / V2 dict | write | 3.985× | 4.122× | 4.056× | 4.050× |
| 1–127 items / V2 split | read | 2.758× | 2.734× | 2.757× | 2.727× |
| 1–127 items / V2 split | write | 2.936× | 3.443× | 2.888× | 3.053× |
| 1–127 items / V2 delta random | read | 1.939× | 1.916× | 2.000× | 1.930× |
| 1–127 items / V2 delta random | write | 6.110× | 7.853× | 6.090× | 6.093× |
| 1–127 items / V2 delta increasing | read | 2.188× | 1.881× | 2.184× | 2.110× |
| 1–127 items / V2 delta increasing | write | 5.852× | 5.811× | 5.821× | 5.989× |

parquet-rt led in **120/120** pooled cells and in all rounds for **120/120** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / V2 PLAIN | read | 145.8 | 230.4 |
| 1–3 items / V2 PLAIN | write | 621.3 | 1943.0 |
| 1–3 items / V2 dict | read | 222.6 | 386.6 |
| 1–3 items / V2 dict | write | 824.5 | 2471.7 |
| 1–3 items / V2 split | read | 196.4 | 421.3 |
| 1–3 items / V2 split | write | 890.0 | 2246.5 |
| 1–3 items / V2 delta random | read | 213.4 | 314.5 |
| 1–3 items / V2 delta random | write | 681.7 | 2408.8 |
| 1–3 items / V2 delta increasing | read | 198.6 | 320.1 |
| 1–3 items / V2 delta increasing | write | 674.1 | 2333.0 |
| 1–15 items / V2 PLAIN | read | 244.7 | 402.5 |
| 1–15 items / V2 PLAIN | write | 332.0 | 1480.0 |
| 1–15 items / V2 dict | read | 322.8 | 578.4 |
| 1–15 items / V2 dict | write | 534.0 | 1994.3 |
| 1–15 items / V2 split | read | 295.1 | 608.2 |
| 1–15 items / V2 split | write | 602.1 | 1782.8 |
| 1–15 items / V2 delta random | read | 311.9 | 490.2 |
| 1–15 items / V2 delta random | write | 394.9 | 1935.7 |
| 1–15 items / V2 delta increasing | read | 297.6 | 502.9 |
| 1–15 items / V2 delta increasing | write | 391.2 | 1918.5 |
| 1–127 items / V2 PLAIN | read | 217.0 | 482.4 |
| 1–127 items / V2 PLAIN | write | 284.8 | 1564.6 |
| 1–127 items / V2 dict | read | 216.2 | 489.1 |
| 1–127 items / V2 dict | write | 384.3 | 1531.3 |
| 1–127 items / V2 split | read | 188.9 | 520.9 |
| 1–127 items / V2 split | write | 459.0 | 1347.8 |
| 1–127 items / V2 delta random | read | 207.2 | 401.9 |
| 1–127 items / V2 delta random | write | 247.0 | 1509.3 |
| 1–127 items / V2 delta increasing | read | 185.0 | 404.7 |
| 1–127 items / V2 delta increasing | write | 244.5 | 1430.8 |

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
| 1–127 items / V2 PLAIN | 1,537,370 | 1,523,437 |
| 1–127 items / V2 dict | 223,838 | 210,290 |
| 1–127 items / V2 split | 1,537,370 | 1,523,437 |
| 1–127 items / V2 delta random | 1,547,634 | 1,533,701 |
| 1–127 items / V2 delta increasing | 179,927 | 165,993 |
