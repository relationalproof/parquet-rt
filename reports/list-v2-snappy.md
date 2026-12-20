# Snappy V2 LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/51ae97c0764fc080450ff6e31b5c492b545a9414) · [Raw nanoseconds](../results/list-v2-snappy.csv) · [Reproduction](../perf/README.md)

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
| 1–3 items / V2 PLAIN | read | 2.038× | 1.958× | 1.872× | 1.840× |
| 1–3 items / V2 PLAIN | write | 2.164× | 2.393× | 1.992× | 2.064× |
| 1–3 items / V2 dict | read | 1.679× | 1.856× | 1.758× | 1.680× |
| 1–3 items / V2 dict | write | 2.778× | 2.843× | 2.560× | 2.936× |
| 1–3 items / V2 split | read | 1.583× | 1.588× | 1.611× | 1.568× |
| 1–3 items / V2 split | write | 1.895× | 2.286× | 1.907× | 1.889× |
| 1–3 items / V2 delta random | read | 1.625× | 1.553× | 1.438× | 1.405× |
| 1–3 items / V2 delta random | write | 1.972× | 2.479× | 2.041× | 2.011× |
| 1–3 items / V2 delta increasing | read | 1.709× | 1.621× | 1.752× | 1.712× |
| 1–3 items / V2 delta increasing | write | 2.961× | 3.002× | 2.964× | 2.921× |
| 1–15 items / V2 PLAIN | read | 2.083× | 2.154× | 2.210× | 2.095× |
| 1–15 items / V2 PLAIN | write | 2.310× | 2.829× | 2.149× | 2.241× |
| 1–15 items / V2 dict | read | 1.883× | 2.001× | 1.947× | 1.908× |
| 1–15 items / V2 dict | write | 3.237× | 3.385× | 2.851× | 3.399× |
| 1–15 items / V2 split | read | 1.772× | 1.869× | 1.795× | 1.981× |
| 1–15 items / V2 split | write | 1.998× | 2.354× | 1.962× | 2.030× |
| 1–15 items / V2 delta random | read | 1.709× | 2.043× | 1.674× | 1.589× |
| 1–15 items / V2 delta random | write | 2.140× | 2.668× | 2.130× | 2.131× |
| 1–15 items / V2 delta increasing | read | 1.849× | 1.959× | 1.853× | 1.908× |
| 1–15 items / V2 delta increasing | write | 3.590× | 3.607× | 3.371× | 3.446× |
| 1–127 items / V2 PLAIN | read | 2.564× | 2.512× | 2.474× | 2.288× |
| 1–127 items / V2 PLAIN | write | 1.664× | 2.172× | 1.634× | 1.654× |
| 1–127 items / V2 dict | read | 2.003× | 2.084× | 2.117× | 2.111× |
| 1–127 items / V2 dict | write | 2.761× | 2.761× | 2.355× | 2.705× |
| 1–127 items / V2 split | read | 2.086× | 2.019× | 2.191× | 1.965× |
| 1–127 items / V2 split | write | 1.536× | 1.934× | 1.507× | 1.538× |
| 1–127 items / V2 delta random | read | 1.827× | 1.888× | 2.197× | 2.247× |
| 1–127 items / V2 delta random | write | 1.794× | 2.400× | 1.693× | 1.760× |
| 1–127 items / V2 delta increasing | read | 2.252× | 2.126× | 2.210× | 2.174× |
| 1–127 items / V2 delta increasing | write | 2.892× | 3.048× | 2.980× | 2.892× |
| 1–3 items / V2 PLAIN periodic | read | 1.766× | 1.787× | 1.695× | 1.748× |
| 1–3 items / V2 PLAIN periodic | write | 3.753× | 4.430× | 3.613× | 3.808× |
| 1–3 items / V2 dict periodic | read | 2.030× | 2.072× | 1.983× | 2.035× |
| 1–3 items / V2 dict periodic | write | 2.918× | 2.909× | 2.733× | 2.962× |
| 1–3 items / V2 split periodic | read | 2.727× | 2.825× | 3.092× | 2.851× |
| 1–3 items / V2 split periodic | write | 2.916× | 3.300× | 2.914× | 2.925× |
| 1–3 items / V2 delta periodic | read | 1.566× | 1.501× | 1.410× | 1.449× |
| 1–3 items / V2 delta periodic | write | 3.449× | 3.683× | 3.534× | 3.656× |
| 1–15 items / V2 PLAIN periodic | read | 2.016× | 1.948× | 1.994× | 2.249× |
| 1–15 items / V2 PLAIN periodic | write | 5.752× | 6.028× | 6.592× | 5.242× |
| 1–15 items / V2 dict periodic | read | 2.043× | 2.296× | 1.977× | 2.006× |
| 1–15 items / V2 dict periodic | write | 2.680× | 2.729× | 3.741× | 3.526× |
| 1–15 items / V2 split periodic | read | 2.695× | 2.552× | 2.759× | 2.725× |
| 1–15 items / V2 split periodic | write | 3.776× | 4.044× | 3.318× | 3.464× |
| 1–15 items / V2 delta periodic | read | 1.686× | 1.738× | 1.624× | 1.763× |
| 1–15 items / V2 delta periodic | write | 4.592× | 4.880× | 4.539× | 4.612× |
| 1–127 items / V2 PLAIN periodic | read | 2.338× | 2.351× | 2.249× | 2.111× |
| 1–127 items / V2 PLAIN periodic | write | 4.506× | 6.835× | 4.966× | 4.468× |
| 1–127 items / V2 dict periodic | read | 2.618× | 2.692× | 2.536× | 2.573× |
| 1–127 items / V2 dict periodic | write | 2.924× | 2.747× | 2.485× | 2.734× |
| 1–127 items / V2 split periodic | read | 3.482× | 3.372× | 3.511× | 3.302× |
| 1–127 items / V2 split periodic | write | 2.777× | 3.485× | 2.922× | 2.859× |
| 1–127 items / V2 delta periodic | read | 1.697× | 1.712× | 1.908× | 1.820× |
| 1–127 items / V2 delta periodic | write | 3.829× | 4.049× | 3.639× | 3.782× |

parquet-rt led in **216/216** pooled cells and in all rounds for **216/216** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / V2 PLAIN | read | 237.3 | 483.8 |
| 1–3 items / V2 PLAIN | write | 1360.5 | 2944.7 |
| 1–3 items / V2 dict | read | 342.7 | 575.4 |
| 1–3 items / V2 dict | write | 1239.8 | 3444.5 |
| 1–3 items / V2 split | read | 347.1 | 549.7 |
| 1–3 items / V2 split | write | 1668.6 | 3162.8 |
| 1–3 items / V2 delta random | read | 367.8 | 597.6 |
| 1–3 items / V2 delta random | write | 1723.6 | 3399.1 |
| 1–3 items / V2 delta increasing | read | 306.9 | 524.6 |
| 1–3 items / V2 delta increasing | write | 1082.4 | 3205.4 |
| 1–15 items / V2 PLAIN | read | 333.2 | 694.1 |
| 1–15 items / V2 PLAIN | write | 1033.9 | 2388.5 |
| 1–15 items / V2 dict | read | 485.4 | 914.2 |
| 1–15 items / V2 dict | write | 966.0 | 3127.4 |
| 1–15 items / V2 split | read | 447.5 | 793.1 |
| 1–15 items / V2 split | write | 1328.7 | 2655.4 |
| 1–15 items / V2 delta random | read | 517.9 | 885.1 |
| 1–15 items / V2 delta random | write | 1375.0 | 2942.2 |
| 1–15 items / V2 delta increasing | read | 419.7 | 776.1 |
| 1–15 items / V2 delta increasing | write | 782.1 | 2807.8 |
| 1–127 items / V2 PLAIN | read | 211.2 | 541.6 |
| 1–127 items / V2 PLAIN | write | 972.0 | 1617.8 |
| 1–127 items / V2 dict | read | 387.3 | 775.7 |
| 1–127 items / V2 dict | write | 906.7 | 2503.3 |
| 1–127 items / V2 split | read | 295.8 | 617.1 |
| 1–127 items / V2 split | write | 1270.4 | 1951.9 |
| 1–127 items / V2 delta random | read | 367.6 | 671.6 |
| 1–127 items / V2 delta random | write | 1268.5 | 2276.3 |
| 1–127 items / V2 delta increasing | read | 284.1 | 639.9 |
| 1–127 items / V2 delta increasing | write | 711.3 | 2056.9 |
| 1–3 items / V2 PLAIN periodic | read | 303.2 | 535.3 |
| 1–3 items / V2 PLAIN periodic | write | 776.2 | 2912.6 |
| 1–3 items / V2 dict periodic | read | 267.3 | 542.7 |
| 1–3 items / V2 dict periodic | write | 1233.8 | 3600.4 |
| 1–3 items / V2 split periodic | read | 370.8 | 1011.0 |
| 1–3 items / V2 split periodic | write | 1138.2 | 3318.9 |
| 1–3 items / V2 delta periodic | read | 364.4 | 570.6 |
| 1–3 items / V2 delta periodic | write | 971.3 | 3349.4 |
| 1–15 items / V2 PLAIN periodic | read | 421.9 | 850.6 |
| 1–15 items / V2 PLAIN periodic | write | 451.3 | 2595.7 |
| 1–15 items / V2 dict periodic | read | 389.1 | 794.9 |
| 1–15 items / V2 dict periodic | write | 858.1 | 2299.3 |
| 1–15 items / V2 split periodic | read | 469.1 | 1264.2 |
| 1–15 items / V2 split periodic | write | 690.4 | 2606.7 |
| 1–15 items / V2 delta periodic | read | 479.4 | 808.2 |
| 1–15 items / V2 delta periodic | write | 617.3 | 2834.5 |
| 1–127 items / V2 PLAIN periodic | read | 278.6 | 651.6 |
| 1–127 items / V2 PLAIN periodic | write | 372.5 | 1678.4 |
| 1–127 items / V2 dict periodic | read | 242.7 | 635.4 |
| 1–127 items / V2 dict periodic | write | 815.4 | 2384.2 |
| 1–127 items / V2 split periodic | read | 312.3 | 1087.6 |
| 1–127 items / V2 split periodic | write | 724.7 | 2012.7 |
| 1–127 items / V2 delta periodic | read | 368.8 | 626.0 |
| 1–127 items / V2 delta periodic | write | 545.9 | 2090.2 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / V2 PLAIN | 1,549,826 | 1,551,309 |
| 1–3 items / V2 dict | 230,053 | 231,850 |
| 1–3 items / V2 split | 1,549,826 | 1,551,309 |
| 1–3 items / V2 delta random | 1,560,117 | 1,562,412 |
| 1–3 items / V2 delta increasing | 186,362 | 188,550 |
| 1–15 items / V2 PLAIN | 1,548,350 | 1,559,030 |
| 1–15 items / V2 dict | 225,675 | 236,671 |
| 1–15 items / V2 split | 1,548,350 | 1,559,030 |
| 1–15 items / V2 delta random | 1,558,620 | 1,570,057 |
| 1–15 items / V2 delta increasing | 181,871 | 193,245 |
| 1–127 items / V2 PLAIN | 1,522,803 | 1,523,521 |
| 1–127 items / V2 dict | 208,308 | 209,339 |
| 1–127 items / V2 split | 1,522,803 | 1,523,521 |
| 1–127 items / V2 delta random | 1,532,930 | 1,533,782 |
| 1–127 items / V2 delta increasing | 164,774 | 166,163 |
| 1–3 items / V2 PLAIN periodic | 166,348 | 184,234 |
| 1–3 items / V2 dict periodic | 99,993 | 101,617 |
| 1–3 items / V2 split periodic | 161,565 | 163,019 |
| 1–3 items / V2 delta periodic | 102,157 | 103,552 |
| 1–15 items / V2 PLAIN periodic | 161,009 | 188,910 |
| 1–15 items / V2 dict periodic | 95,335 | 106,158 |
| 1–15 items / V2 split periodic | 157,044 | 167,694 |
| 1–15 items / V2 delta periodic | 97,514 | 108,107 |
| 1–127 items / V2 PLAIN periodic | 144,135 | 162,002 |
| 1–127 items / V2 dict periodic | 78,768 | 79,628 |
| 1–127 items / V2 split periodic | 140,092 | 140,785 |
| 1–127 items / V2 delta periodic | 80,927 | 81,555 |

## Speed by input family

Periodic inputs require all four data pages compressed by both writers.
Original inputs repeat the uncompressed V2 fixtures with Snappy enabled.
The median and minimum summarize pooled ratios within each row.

| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |
|---|---|---:|---:|---:|---:|
| Original | read | 60/60 | 60/60 | 1.908× | 1.405× |
| Original | write | 60/60 | 60/60 | 2.332× | 1.507× |
| Periodic | read | 48/48 | 48/48 | 2.039× | 1.410× |
| Periodic | write | 48/48 | 48/48 | 3.626× | 2.485× |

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
