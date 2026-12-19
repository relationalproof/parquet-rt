# Snappy V2 LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/ff445cdc93e4fe359476d6055a7e9d21c80fb5ac) · [Raw nanoseconds](../results/list-v2-snappy.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. Four row groups per file with the Snappy codec and one V2 data page per group on CPU 6.
Both readers use the same arrow-rs file. Both APIs use compact i64 values
and i16 repetition and definition levels. Writers omit statistics, indexes and CRCs.
Each range describes nonempty lists. The inputs also include null and empty lists
and 20% null probability per element. Row counts are 131,072, 32,768 and 4,096.
The wire check requires V2 data pages without CRCs from both writers.
PLAIN, split and random delta use identical signed INT64 values. Increasing delta
uses steps of 1 to 16. Dictionary inputs have 64 keys. All share the same levels.
Periodic inputs cycle through 0–255 (0–63 for dictionary) at non-null positions.
Both writers compress every periodic data page. For other inputs a writer can store
the original value bytes if compression would expand them. Levels remain uncompressed.
Page counts below exclude dictionary pages. They come from the V2 compression flag
and independent Snappy decoding of the value bytes before timing.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 1–3 items / V2 PLAIN | read | 2.455× | 1.742× | 1.833× | 1.825× |
| 1–3 items / V2 PLAIN | write | 2.149× | 2.457× | 2.061× | 2.066× |
| 1–3 items / V2 dict | read | 1.733× | 1.930× | 1.920× | 1.831× |
| 1–3 items / V2 dict | write | 2.921× | 2.817× | 2.922× | 2.854× |
| 1–3 items / V2 split | read | 2.496× | 2.398× | 2.548× | 2.566× |
| 1–3 items / V2 split | write | 1.983× | 2.193× | 1.864× | 1.974× |
| 1–3 items / V2 delta random | read | 1.467× | 1.592× | 1.660× | 1.561× |
| 1–3 items / V2 delta random | write | 2.042× | 2.554× | 2.039× | 2.063× |
| 1–3 items / V2 delta increasing | read | 1.687× | 1.696× | 1.631× | 1.630× |
| 1–3 items / V2 delta increasing | write | 2.873× | 2.979× | 2.897× | 2.954× |
| 1–15 items / V2 PLAIN | read | 2.034× | 2.044× | 1.869× | 1.978× |
| 1–15 items / V2 PLAIN | write | 2.165× | 2.666× | 2.153× | 2.274× |
| 1–15 items / V2 dict | read | 1.819× | 1.806× | 1.833× | 1.873× |
| 1–15 items / V2 dict | write | 3.271× | 3.184× | 3.387× | 3.168× |
| 1–15 items / V2 split | read | 2.528× | 2.623× | 2.809× | 2.298× |
| 1–15 items / V2 split | write | 2.017× | 2.398× | 1.984× | 1.853× |
| 1–15 items / V2 delta random | read | 1.697× | 1.928× | 1.709× | 1.709× |
| 1–15 items / V2 delta random | write | 2.176× | 2.729× | 2.117× | 2.198× |
| 1–15 items / V2 delta increasing | read | 1.841× | 1.817× | 1.877× | 1.799× |
| 1–15 items / V2 delta increasing | write | 3.582× | 3.507× | 3.204× | 3.475× |
| 1–127 items / V2 PLAIN | read | 2.454× | 2.882× | 2.881× | 2.765× |
| 1–127 items / V2 PLAIN | write | 1.746× | 2.232× | 1.650× | 1.598× |
| 1–127 items / V2 dict | read | 2.047× | 2.107× | 2.030× | 2.034× |
| 1–127 items / V2 dict | write | 2.790× | 2.678× | 2.819× | 2.653× |
| 1–127 items / V2 split | read | 2.903× | 3.294× | 2.762× | 3.985× |
| 1–127 items / V2 split | write | 1.591× | 1.969× | 1.558× | 1.560× |
| 1–127 items / V2 delta random | read | 1.773× | 1.870× | 1.885× | 1.769× |
| 1–127 items / V2 delta random | write | 1.853× | 2.242× | 1.723× | 1.856× |
| 1–127 items / V2 delta increasing | read | 2.274× | 2.158× | 2.137× | 2.107× |
| 1–127 items / V2 delta increasing | write | 2.983× | 3.208× | 2.923× | 3.022× |
| 1–3 items / V2 PLAIN periodic | read | 1.566× | 1.648× | 1.629× | 1.702× |
| 1–3 items / V2 PLAIN periodic | write | 3.795× | 4.292× | 3.700× | 3.716× |
| 1–3 items / V2 dict periodic | read | 1.518× | 1.448× | 1.483× | 1.390× |
| 1–3 items / V2 dict periodic | write | 2.969× | 2.934× | 3.086× | 2.927× |
| 1–3 items / V2 split periodic | read | 3.664× | 3.882× | 3.901× | 3.692× |
| 1–3 items / V2 split periodic | write | 3.279× | 3.877× | 2.863× | 2.838× |
| 1–3 items / V2 delta periodic | read | 1.552× | 1.523× | 1.519× | 1.556× |
| 1–3 items / V2 delta periodic | write | 3.226× | 3.720× | 3.245× | 3.388× |
| 1–15 items / V2 PLAIN periodic | read | 1.733× | 1.661× | 1.658× | 1.676× |
| 1–15 items / V2 PLAIN periodic | write | 5.169× | 5.860× | 4.932× | 4.979× |
| 1–15 items / V2 dict periodic | read | 1.577× | 1.563× | 1.613× | 1.538× |
| 1–15 items / V2 dict periodic | write | 3.259× | 3.267× | 3.455× | 3.325× |
| 1–15 items / V2 split periodic | read | 3.154× | 3.374× | 3.160× | 3.336× |
| 1–15 items / V2 split periodic | write | 3.507× | 3.911× | 3.274× | 3.362× |
| 1–15 items / V2 delta periodic | read | 1.626× | 1.643× | 1.610× | 1.701× |
| 1–15 items / V2 delta periodic | write | 4.500× | 4.538× | 4.303× | 4.393× |
| 1–127 items / V2 PLAIN periodic | read | 1.945× | 1.992× | 2.024× | 2.104× |
| 1–127 items / V2 PLAIN periodic | write | 4.445× | 5.527× | 4.363× | 4.465× |
| 1–127 items / V2 dict periodic | read | 1.845× | 1.743× | 1.798× | 1.765× |
| 1–127 items / V2 dict periodic | write | 2.807× | 2.797× | 3.020× | 2.836× |
| 1–127 items / V2 split periodic | read | 4.377× | 4.299× | 4.470× | 4.255× |
| 1–127 items / V2 split periodic | write | 2.818× | 3.524× | 2.853× | 2.995× |
| 1–127 items / V2 delta periodic | read | 1.804× | 1.784× | 2.033× | 1.944× |
| 1–127 items / V2 delta periodic | write | 3.856× | 4.123× | 4.667× | 3.904× |

parquet-rt led in **216/216** pooled cells and in all rounds for **216/216** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / V2 PLAIN | read | 254.6 | 625.1 |
| 1–3 items / V2 PLAIN | write | 1878.4 | 4035.9 |
| 1–3 items / V2 dict | read | 416.1 | 721.0 |
| 1–3 items / V2 dict | write | 1432.7 | 4184.4 |
| 1–3 items / V2 split | read | 325.6 | 812.6 |
| 1–3 items / V2 split | write | 1632.8 | 3237.8 |
| 1–3 items / V2 delta random | read | 403.6 | 592.1 |
| 1–3 items / V2 delta random | write | 1719.7 | 3511.1 |
| 1–3 items / V2 delta increasing | read | 336.3 | 567.3 |
| 1–3 items / V2 delta increasing | write | 1180.1 | 3390.8 |
| 1–15 items / V2 PLAIN | read | 344.8 | 701.2 |
| 1–15 items / V2 PLAIN | write | 1046.4 | 2265.8 |
| 1–15 items / V2 dict | read | 476.1 | 866.0 |
| 1–15 items / V2 dict | write | 932.6 | 3050.8 |
| 1–15 items / V2 split | read | 459.2 | 1160.8 |
| 1–15 items / V2 split | write | 1331.5 | 2685.1 |
| 1–15 items / V2 delta random | read | 483.4 | 820.3 |
| 1–15 items / V2 delta random | write | 1362.3 | 2964.6 |
| 1–15 items / V2 delta increasing | read | 410.0 | 754.7 |
| 1–15 items / V2 delta increasing | write | 785.7 | 2814.8 |
| 1–127 items / V2 PLAIN | read | 222.5 | 545.9 |
| 1–127 items / V2 PLAIN | write | 953.7 | 1665.4 |
| 1–127 items / V2 dict | read | 340.1 | 696.2 |
| 1–127 items / V2 dict | write | 847.7 | 2365.3 |
| 1–127 items / V2 split | read | 307.8 | 893.6 |
| 1–127 items / V2 split | write | 1249.4 | 1987.4 |
| 1–127 items / V2 delta random | read | 354.7 | 629.1 |
| 1–127 items / V2 delta random | write | 1233.9 | 2286.7 |
| 1–127 items / V2 delta increasing | read | 273.5 | 622.0 |
| 1–127 items / V2 delta increasing | write | 702.1 | 2094.2 |
| 1–3 items / V2 PLAIN periodic | read | 337.2 | 528.1 |
| 1–3 items / V2 PLAIN periodic | write | 770.7 | 2924.7 |
| 1–3 items / V2 dict periodic | read | 353.1 | 536.1 |
| 1–3 items / V2 dict periodic | write | 1199.4 | 3560.9 |
| 1–3 items / V2 split periodic | read | 342.1 | 1253.6 |
| 1–3 items / V2 split periodic | write | 1068.0 | 3502.0 |
| 1–3 items / V2 delta periodic | read | 347.1 | 538.8 |
| 1–3 items / V2 delta periodic | write | 950.2 | 3065.3 |
| 1–15 items / V2 PLAIN periodic | read | 433.9 | 752.2 |
| 1–15 items / V2 PLAIN periodic | write | 480.7 | 2484.6 |
| 1–15 items / V2 dict periodic | read | 486.3 | 767.1 |
| 1–15 items / V2 dict periodic | write | 953.8 | 3107.8 |
| 1–15 items / V2 split periodic | read | 474.8 | 1497.8 |
| 1–15 items / V2 split periodic | write | 764.5 | 2681.6 |
| 1–15 items / V2 delta periodic | read | 474.4 | 771.4 |
| 1–15 items / V2 delta periodic | write | 590.1 | 2655.8 |
| 1–127 items / V2 PLAIN periodic | read | 310.1 | 603.2 |
| 1–127 items / V2 PLAIN periodic | write | 372.1 | 1654.2 |
| 1–127 items / V2 dict periodic | read | 314.7 | 580.4 |
| 1–127 items / V2 dict periodic | write | 805.7 | 2261.3 |
| 1–127 items / V2 split periodic | read | 308.8 | 1351.8 |
| 1–127 items / V2 split periodic | write | 694.4 | 1956.9 |
| 1–127 items / V2 delta periodic | read | 340.1 | 613.4 |
| 1–127 items / V2 delta periodic | write | 519.3 | 2002.4 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / V2 PLAIN | 1,549,790 | 1,551,309 |
| 1–3 items / V2 dict | 229,989 | 231,850 |
| 1–3 items / V2 split | 1,549,790 | 1,551,309 |
| 1–3 items / V2 delta random | 1,560,081 | 1,562,412 |
| 1–3 items / V2 delta increasing | 186,326 | 188,550 |
| 1–15 items / V2 PLAIN | 1,548,314 | 1,559,030 |
| 1–15 items / V2 dict | 225,611 | 236,671 |
| 1–15 items / V2 split | 1,548,314 | 1,559,030 |
| 1–15 items / V2 delta random | 1,558,584 | 1,570,057 |
| 1–15 items / V2 delta increasing | 181,835 | 193,245 |
| 1–127 items / V2 PLAIN | 1,522,767 | 1,523,521 |
| 1–127 items / V2 dict | 208,244 | 209,339 |
| 1–127 items / V2 split | 1,522,767 | 1,523,521 |
| 1–127 items / V2 delta random | 1,532,894 | 1,533,782 |
| 1–127 items / V2 delta increasing | 164,738 | 166,163 |
| 1–3 items / V2 PLAIN periodic | 164,230 | 184,234 |
| 1–3 items / V2 dict periodic | 99,946 | 101,617 |
| 1–3 items / V2 split periodic | 161,529 | 163,019 |
| 1–3 items / V2 delta periodic | 102,121 | 103,552 |
| 1–15 items / V2 PLAIN periodic | 159,709 | 188,910 |
| 1–15 items / V2 dict periodic | 95,283 | 106,158 |
| 1–15 items / V2 split periodic | 157,008 | 167,694 |
| 1–15 items / V2 delta periodic | 97,478 | 108,107 |
| 1–127 items / V2 PLAIN periodic | 142,763 | 162,002 |
| 1–127 items / V2 dict periodic | 78,721 | 79,628 |
| 1–127 items / V2 split periodic | 140,056 | 140,785 |
| 1–127 items / V2 delta periodic | 80,891 | 81,555 |

## Speed by input family

Periodic inputs require all four data pages compressed by both writers.
Original inputs repeat the uncompressed V2 fixtures with Snappy enabled.
The median and minimum summarize pooled ratios within each row.

| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |
|---|---|---:|---:|---:|---:|
| Original | read | 60/60 | 60/60 | 1.924× | 1.467× |
| Original | write | 60/60 | 60/60 | 2.258× | 1.558× |
| Periodic | read | 48/48 | 48/48 | 1.738× | 1.390× |
| Periodic | write | 48/48 | 48/48 | 3.516× | 2.797× |

## Snappy-compressed data pages out of four

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / V2 PLAIN | 0 | 4 |
| 1–3 items / V2 dict | 0 | 4 |
| 1–3 items / V2 split | 0 | 4 |
| 1–3 items / V2 delta random | 4 | 4 |
| 1–3 items / V2 delta increasing | 4 | 4 |
| 1–15 items / V2 PLAIN | 0 | 4 |
| 1–15 items / V2 dict | 0 | 4 |
| 1–15 items / V2 split | 0 | 4 |
| 1–15 items / V2 delta random | 3 | 4 |
| 1–15 items / V2 delta increasing | 4 | 4 |
| 1–127 items / V2 PLAIN | 0 | 4 |
| 1–127 items / V2 dict | 0 | 4 |
| 1–127 items / V2 split | 0 | 4 |
| 1–127 items / V2 delta random | 3 | 4 |
| 1–127 items / V2 delta increasing | 4 | 4 |
| 1–3 items / V2 PLAIN periodic | 4 | 4 |
| 1–3 items / V2 dict periodic | 4 | 4 |
| 1–3 items / V2 split periodic | 4 | 4 |
| 1–3 items / V2 delta periodic | 4 | 4 |
| 1–15 items / V2 PLAIN periodic | 4 | 4 |
| 1–15 items / V2 dict periodic | 4 | 4 |
| 1–15 items / V2 split periodic | 4 | 4 |
| 1–15 items / V2 delta periodic | 4 | 4 |
| 1–127 items / V2 PLAIN periodic | 4 | 4 |
| 1–127 items / V2 dict periodic | 4 | 4 |
| 1–127 items / V2 split periodic | 4 | 4 |
| 1–127 items / V2 delta periodic | 4 | 4 |
