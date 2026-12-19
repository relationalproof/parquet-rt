# Snappy V2 LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/5dad5dbbca78dec7e462e56e935fbae886454025) · [Raw nanoseconds](../results/list-v2-snappy.csv) · [Reproduction](../perf/README.md)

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
| 1–3 items / V2 PLAIN | read | 1.760× | 1.744× | 1.742× | 1.669× |
| 1–3 items / V2 PLAIN | write | 1.975× | 2.419× | 1.987× | 1.921× |
| 1–3 items / V2 dict | read | 1.682× | 1.773× | 1.756× | 1.741× |
| 1–3 items / V2 dict | write | 2.773× | 2.749× | 2.863× | 2.730× |
| 1–3 items / V2 split | read | 2.439× | 2.460× | 2.659× | 2.513× |
| 1–3 items / V2 split | write | 1.916× | 2.197× | 1.964× | 1.902× |
| 1–3 items / V2 delta random | read | 1.482× | 1.224× | 1.735× | 1.463× |
| 1–3 items / V2 delta random | write | 1.915× | 2.439× | 1.947× | 2.038× |
| 1–3 items / V2 delta increasing | read | 1.805× | 1.685× | 1.670× | 1.822× |
| 1–3 items / V2 delta increasing | write | 2.884× | 2.936× | 2.985× | 2.805× |
| 1–15 items / V2 PLAIN | read | 2.019× | 1.863× | 1.806× | 1.823× |
| 1–15 items / V2 PLAIN | write | 2.005× | 2.822× | 2.253× | 2.287× |
| 1–15 items / V2 dict | read | 1.856× | 1.754× | 1.849× | 1.913× |
| 1–15 items / V2 dict | write | 3.063× | 3.172× | 3.142× | 3.134× |
| 1–15 items / V2 split | read | 2.358× | 2.382× | 2.316× | 2.550× |
| 1–15 items / V2 split | write | 2.020× | 2.417× | 2.156× | 1.998× |
| 1–15 items / V2 delta random | read | 1.611× | 1.734× | 1.694× | 1.583× |
| 1–15 items / V2 delta random | write | 2.270× | 2.716× | 2.068× | 2.060× |
| 1–15 items / V2 delta increasing | read | 2.411× | 2.015× | 1.945× | 1.917× |
| 1–15 items / V2 delta increasing | write | 3.879× | 3.726× | 3.100× | 3.492× |
| 1–127 items / V2 PLAIN | read | 2.150× | 2.086× | 2.172× | 2.470× |
| 1–127 items / V2 PLAIN | write | 2.132× | 2.366× | 1.677× | 1.823× |
| 1–127 items / V2 dict | read | 2.144× | 2.248× | 2.246× | 3.063× |
| 1–127 items / V2 dict | write | 2.714× | 2.647× | 2.378× | 2.585× |
| 1–127 items / V2 split | read | 2.997× | 3.102× | 2.782× | 3.077× |
| 1–127 items / V2 split | write | 1.596× | 1.934× | 1.482× | 1.676× |
| 1–127 items / V2 delta random | read | 1.736× | 1.945× | 1.831× | 1.784× |
| 1–127 items / V2 delta random | write | 1.850× | 3.042× | 1.710× | 1.821× |
| 1–127 items / V2 delta increasing | read | 2.134× | 2.212× | 1.966× | 2.167× |
| 1–127 items / V2 delta increasing | write | 3.425× | 3.178× | 2.863× | 2.831× |
| 1–3 items / V2 PLAIN periodic | read | 1.912× | 1.617× | 1.624× | 1.635× |
| 1–3 items / V2 PLAIN periodic | write | 3.454× | 5.042× | 3.714× | 3.953× |
| 1–3 items / V2 dict periodic | read | 1.318× | 2.234× | 1.369× | 1.483× |
| 1–3 items / V2 dict periodic | write | 2.835× | 2.876× | 2.961× | 2.876× |
| 1–3 items / V2 split periodic | read | 3.579× | 3.687× | 3.779× | 3.692× |
| 1–3 items / V2 split periodic | write | 2.778× | 3.484× | 2.912× | 2.822× |
| 1–3 items / V2 delta periodic | read | 0.702× | 0.701× | 0.693× | 0.704× |
| 1–3 items / V2 delta periodic | write | 2.400× | 2.774× | 2.555× | 2.457× |
| 1–15 items / V2 PLAIN periodic | read | 1.727× | 1.818× | 1.614× | 1.865× |
| 1–15 items / V2 PLAIN periodic | write | 4.731× | 7.123× | 5.250× | 4.863× |
| 1–15 items / V2 dict periodic | read | 1.650× | 1.629× | 1.592× | 1.683× |
| 1–15 items / V2 dict periodic | write | 3.274× | 3.297× | 3.425× | 3.271× |
| 1–15 items / V2 split periodic | read | 3.475× | 3.372× | 3.303× | 3.403× |
| 1–15 items / V2 split periodic | write | 3.221× | 3.775× | 3.346× | 3.301× |
| 1–15 items / V2 delta periodic | read | 0.827× | 0.854× | 0.836× | 0.894× |
| 1–15 items / V2 delta periodic | write | 2.696× | 3.040× | 2.994× | 2.916× |
| 1–127 items / V2 PLAIN periodic | read | 2.092× | 2.215× | 2.069× | 2.116× |
| 1–127 items / V2 PLAIN periodic | write | 4.639× | 5.714× | 4.494× | 4.348× |
| 1–127 items / V2 dict periodic | read | 1.781× | 1.865× | 1.804× | 1.921× |
| 1–127 items / V2 dict periodic | write | 2.962× | 2.922× | 2.891× | 2.996× |
| 1–127 items / V2 split periodic | read | 4.389× | 4.378× | 4.474× | 4.383× |
| 1–127 items / V2 split periodic | write | 2.807× | 3.272× | 2.864× | 2.836× |
| 1–127 items / V2 delta periodic | read | 0.784× | 0.803× | 0.808× | 0.783× |
| 1–127 items / V2 delta periodic | write | 2.463× | 2.605× | 2.459× | 2.505× |

parquet-rt led in **204/216** pooled cells and in all rounds for **204/216** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / V2 PLAIN | read | 268.4 | 472.5 |
| 1–3 items / V2 PLAIN | write | 1434.9 | 2834.2 |
| 1–3 items / V2 dict | read | 356.3 | 599.4 |
| 1–3 items / V2 dict | write | 1265.9 | 3510.4 |
| 1–3 items / V2 split | read | 340.4 | 830.1 |
| 1–3 items / V2 split | write | 1677.1 | 3213.9 |
| 1–3 items / V2 delta random | read | 373.5 | 553.5 |
| 1–3 items / V2 delta random | write | 1599.0 | 3061.6 |
| 1–3 items / V2 delta increasing | read | 322.1 | 581.6 |
| 1–3 items / V2 delta increasing | write | 1150.5 | 3318.0 |
| 1–15 items / V2 PLAIN | read | 310.2 | 626.2 |
| 1–15 items / V2 PLAIN | write | 1025.8 | 2056.5 |
| 1–15 items / V2 dict | read | 472.2 | 876.4 |
| 1–15 items / V2 dict | write | 958.4 | 2936.0 |
| 1–15 items / V2 split | read | 441.7 | 1041.3 |
| 1–15 items / V2 split | write | 1368.2 | 2763.0 |
| 1–15 items / V2 delta random | read | 512.7 | 825.9 |
| 1–15 items / V2 delta random | write | 1300.9 | 2952.7 |
| 1–15 items / V2 delta increasing | read | 302.2 | 728.7 |
| 1–15 items / V2 delta increasing | write | 706.0 | 2738.2 |
| 1–127 items / V2 PLAIN | read | 225.1 | 483.8 |
| 1–127 items / V2 PLAIN | write | 914.5 | 1949.8 |
| 1–127 items / V2 dict | read | 335.5 | 719.1 |
| 1–127 items / V2 dict | write | 878.0 | 2383.1 |
| 1–127 items / V2 split | read | 313.3 | 939.0 |
| 1–127 items / V2 split | write | 1266.2 | 2020.6 |
| 1–127 items / V2 delta random | read | 371.8 | 645.4 |
| 1–127 items / V2 delta random | write | 1224.8 | 2265.4 |
| 1–127 items / V2 delta increasing | read | 302.7 | 646.0 |
| 1–127 items / V2 delta increasing | write | 721.7 | 2472.2 |
| 1–3 items / V2 PLAIN periodic | read | 208.6 | 398.9 |
| 1–3 items / V2 PLAIN periodic | write | 854.9 | 2953.1 |
| 1–3 items / V2 dict periodic | read | 406.5 | 535.9 |
| 1–3 items / V2 dict periodic | write | 1341.1 | 3801.9 |
| 1–3 items / V2 split periodic | read | 355.6 | 1272.6 |
| 1–3 items / V2 split periodic | write | 1123.7 | 3121.2 |
| 1–3 items / V2 delta periodic | read | 786.4 | 552.0 |
| 1–3 items / V2 delta periodic | write | 1387.2 | 3329.0 |
| 1–15 items / V2 PLAIN periodic | read | 442.3 | 764.1 |
| 1–15 items / V2 PLAIN periodic | write | 495.5 | 2344.2 |
| 1–15 items / V2 dict periodic | read | 455.3 | 751.5 |
| 1–15 items / V2 dict periodic | write | 968.3 | 3170.0 |
| 1–15 items / V2 split periodic | read | 461.1 | 1602.5 |
| 1–15 items / V2 split periodic | write | 860.3 | 2771.1 |
| 1–15 items / V2 delta periodic | read | 951.7 | 786.7 |
| 1–15 items / V2 delta periodic | write | 1015.1 | 2736.8 |
| 1–127 items / V2 PLAIN periodic | read | 282.3 | 590.6 |
| 1–127 items / V2 PLAIN periodic | write | 343.6 | 1593.9 |
| 1–127 items / V2 dict periodic | read | 309.0 | 550.3 |
| 1–127 items / V2 dict periodic | write | 781.5 | 2314.9 |
| 1–127 items / V2 split periodic | read | 288.2 | 1265.0 |
| 1–127 items / V2 split periodic | write | 687.9 | 1930.7 |
| 1–127 items / V2 delta periodic | read | 782.5 | 613.6 |
| 1–127 items / V2 delta periodic | write | 859.7 | 2117.4 |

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
| Original | read | 60/60 | 60/60 | 1.915× | 1.224× |
| Original | write | 60/60 | 60/60 | 2.372× | 1.482× |
| Periodic | read | 36/48 | 36/48 | 1.754× | 0.693× |
| Periodic | write | 48/48 | 48/48 | 2.995× | 2.400× |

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

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| 1–3 items / V2 delta periodic | read | default | 0.724× | 0.703× | 0.697× |
| 1–3 items / V2 delta periodic | read | reuse | 0.693× | 0.694× | 0.700× |
| 1–3 items / V2 delta periodic | read | both-tuned | 0.448× | 0.655× | 0.728× |
| 1–3 items / V2 delta periodic | read | glibc-only | 0.694× | 0.721× | 0.713× |
| 1–15 items / V2 delta periodic | read | default | 0.833× | 0.839× | 0.809× |
| 1–15 items / V2 delta periodic | read | reuse | 0.888× | 0.864× | 0.826× |
| 1–15 items / V2 delta periodic | read | both-tuned | 0.831× | 0.866× | 0.774× |
| 1–15 items / V2 delta periodic | read | glibc-only | 0.900× | 0.886× | 0.876× |
| 1–127 items / V2 delta periodic | read | default | 0.793× | 0.800× | 0.763× |
| 1–127 items / V2 delta periodic | read | reuse | 0.822× | 0.794× | 0.799× |
| 1–127 items / V2 delta periodic | read | both-tuned | 0.801× | 0.829× | 0.802× |
| 1–127 items / V2 delta periodic | read | glibc-only | 0.770× | 0.811× | 0.749× |
