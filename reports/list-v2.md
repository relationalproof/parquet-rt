# V2 LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/51ae97c0764fc080450ff6e31b5c492b545a9414) · [Raw nanoseconds](../results/list-v2.csv) · [Reproduction](../perf/README.md)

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
| 1–3 items / V2 PLAIN | read | 1.756× | 1.617× | 1.660× | 1.679× |
| 1–3 items / V2 PLAIN | write | 3.739× | 4.410× | 3.705× | 3.617× |
| 1–3 items / V2 dict | read | 1.690× | 1.696× | 1.789× | 1.775× |
| 1–3 items / V2 dict | write | 2.945× | 3.004× | 2.717× | 2.962× |
| 1–3 items / V2 split | read | 1.634× | 1.670× | 1.616× | 1.629× |
| 1–3 items / V2 split | write | 2.841× | 3.220× | 2.810× | 2.881× |
| 1–3 items / V2 delta random | read | 1.699× | 1.506× | 1.388× | 1.343× |
| 1–3 items / V2 delta random | write | 4.182× | 4.806× | 3.933× | 4.271× |
| 1–3 items / V2 delta increasing | read | 2.503× | 1.802× | 1.760× | 1.861× |
| 1–3 items / V2 delta increasing | write | 4.056× | 3.882× | 3.789× | 3.832× |
| 1–15 items / V2 PLAIN | read | 1.899× | 1.888× | 1.973× | 1.843× |
| 1–15 items / V2 PLAIN | write | 5.125× | 6.308× | 5.240× | 5.133× |
| 1–15 items / V2 dict | read | 1.951× | 1.880× | 1.921× | 1.784× |
| 1–15 items / V2 dict | write | 3.499× | 3.045× | 2.400× | 3.430× |
| 1–15 items / V2 split | read | 1.750× | 1.877× | 1.891× | 1.811× |
| 1–15 items / V2 split | write | 3.505× | 3.845× | 3.360× | 3.471× |
| 1–15 items / V2 delta random | read | 1.705× | 1.668× | 1.688× | 1.604× |
| 1–15 items / V2 delta random | write | 5.506× | 6.939× | 5.412× | 5.071× |
| 1–15 items / V2 delta increasing | read | 1.772× | 1.930× | 1.928× | 1.950× |
| 1–15 items / V2 delta increasing | write | 5.215× | 5.071× | 4.852× | 5.184× |
| 1–127 items / V2 PLAIN | read | 2.073× | 2.321× | 2.339× | 2.208× |
| 1–127 items / V2 PLAIN | write | 4.493× | 5.760× | 4.567× | 4.870× |
| 1–127 items / V2 dict | read | 2.036× | 1.996× | 2.140× | 2.165× |
| 1–127 items / V2 dict | write | 3.106× | 2.869× | 2.583× | 2.848× |
| 1–127 items / V2 split | read | 2.117× | 2.031× | 2.013× | 2.114× |
| 1–127 items / V2 split | write | 2.681× | 3.484× | 2.624× | 2.695× |
| 1–127 items / V2 delta random | read | 1.871× | 2.086× | 1.755× | 1.789× |
| 1–127 items / V2 delta random | write | 5.035× | 6.784× | 5.468× | 4.955× |
| 1–127 items / V2 delta increasing | read | 2.082× | 2.253× | 2.304× | 2.235× |
| 1–127 items / V2 delta increasing | write | 4.766× | 4.884× | 5.224× | 4.789× |

parquet-rt led in **120/120** pooled cells and in all rounds for **120/120** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / V2 PLAIN | read | 243.1 | 426.9 |
| 1–3 items / V2 PLAIN | write | 761.3 | 2846.6 |
| 1–3 items / V2 dict | read | 386.8 | 653.8 |
| 1–3 items / V2 dict | write | 1230.0 | 3622.4 |
| 1–3 items / V2 split | read | 318.4 | 520.2 |
| 1–3 items / V2 split | write | 1130.7 | 3212.1 |
| 1–3 items / V2 delta random | read | 305.1 | 518.4 |
| 1–3 items / V2 delta random | write | 795.8 | 3328.3 |
| 1–3 items / V2 delta increasing | read | 213.7 | 535.1 |
| 1–3 items / V2 delta increasing | write | 679.8 | 2757.2 |
| 1–15 items / V2 PLAIN | read | 345.4 | 656.0 |
| 1–15 items / V2 PLAIN | write | 435.5 | 2232.0 |
| 1–15 items / V2 dict | read | 486.4 | 949.2 |
| 1–15 items / V2 dict | write | 925.5 | 3238.9 |
| 1–15 items / V2 split | read | 408.7 | 715.4 |
| 1–15 items / V2 split | write | 819.3 | 2871.6 |
| 1–15 items / V2 delta random | read | 472.4 | 805.6 |
| 1–15 items / V2 delta random | write | 527.0 | 2901.5 |
| 1–15 items / V2 delta increasing | read | 392.1 | 694.9 |
| 1–15 items / V2 delta increasing | write | 507.8 | 2648.0 |
| 1–127 items / V2 PLAIN | read | 237.1 | 491.5 |
| 1–127 items / V2 PLAIN | write | 352.6 | 1584.4 |
| 1–127 items / V2 dict | read | 342.5 | 697.2 |
| 1–127 items / V2 dict | write | 833.2 | 2587.6 |
| 1–127 items / V2 split | read | 272.5 | 577.0 |
| 1–127 items / V2 split | write | 717.2 | 1923.0 |
| 1–127 items / V2 delta random | read | 328.6 | 615.0 |
| 1–127 items / V2 delta random | write | 432.1 | 2175.4 |
| 1–127 items / V2 delta increasing | read | 286.4 | 596.4 |
| 1–127 items / V2 delta increasing | write | 439.4 | 2094.4 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / V2 PLAIN | 1,549,826 | 1,551,225 |
| 1–3 items / V2 dict | 231,042 | 232,799 |
| 1–3 items / V2 split | 1,549,826 | 1,551,225 |
| 1–3 items / V2 delta random | 1,560,930 | 1,562,329 |
| 1–3 items / V2 delta increasing | 186,971 | 188,369 |
| 1–15 items / V2 PLAIN | 1,548,350 | 1,558,946 |
| 1–15 items / V2 dict | 226,668 | 237,624 |
| 1–15 items / V2 split | 1,548,350 | 1,558,946 |
| 1–15 items / V2 delta random | 1,559,374 | 1,569,970 |
| 1–15 items / V2 delta increasing | 182,511 | 193,106 |
| 1–127 items / V2 PLAIN | 1,522,803 | 1,523,437 |
| 1–127 items / V2 dict | 209,299 | 210,290 |
| 1–127 items / V2 split | 1,522,803 | 1,523,437 |
| 1–127 items / V2 delta random | 1,533,067 | 1,533,701 |
| 1–127 items / V2 delta increasing | 165,360 | 165,993 |
