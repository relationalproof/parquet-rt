# Compact V2 INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/b3cfa2a32d64652a5b0e809572b204859e334ebb) · [Raw nanoseconds](../results/flat-v2.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. One V2 leaf, 262,144 rows, 65,536 rows per group and 8,192 per page on CPU 6.
Both readers use the same arrow-rs file. Values are compact and optional columns
carry one i16 definition level per row. Both writers omit value statistics, indexes and CRCs.
The wire check verifies page boundaries, optional levels, null counts, encodings and page counts.
Nullable inputs have 20% null probability. PLAIN, split and delta share random signed INT64s.
Dictionary keys use 64 values. Increasing delta uses steps of 1–16. Periodic inputs cycle
through 0–255 (0–63 for dictionary) and advance only on present values.
Both writers compress all periodic Snappy data pages. Other pages may store raw values.
Compressed page counts exclude dictionaries. Definition levels always remain uncompressed.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| required PLAIN random none | read | 1.494× | 1.514× | 1.471× | 1.589× |
| required PLAIN random none | write | 1.336× | 1.352× | 1.419× | 1.325× |
| required PLAIN random snappy | read | 1.603× | 1.528× | 1.636× | 1.562× |
| required PLAIN random snappy | write | 2.031× | 2.115× | 2.084× | 2.117× |
| required PLAIN periodic none | read | 1.527× | 1.563× | 1.540× | 1.543× |
| required PLAIN periodic none | write | 1.398× | 1.365× | 1.377× | 1.370× |
| required PLAIN periodic snappy | read | 1.859× | 1.864× | 1.914× | 1.888× |
| required PLAIN periodic snappy | write | 2.324× | 2.257× | 2.352× | 2.333× |
| required dict random none | read | 1.705× | 1.717× | 1.852× | 1.629× |
| required dict random none | write | 1.516× | 1.548× | 1.863× | 1.988× |
| required dict random snappy | read | 1.550× | 1.627× | 1.662× | 1.636× |
| required dict random snappy | write | 1.502× | 1.526× | 1.716× | 1.487× |
| required dict periodic none | read | 3.428× | 3.226× | 3.622× | 3.441× |
| required dict periodic none | write | 1.491× | 1.537× | 1.903× | 1.680× |
| required dict periodic snappy | read | 3.031× | 3.146× | 3.208× | 3.345× |
| required dict periodic snappy | write | 1.585× | 1.628× | 1.779× | 1.630× |
| required delta random none | read | 1.318× | 1.461× | 1.352× | 1.349× |
| required delta random none | write | 5.502× | 5.049× | 5.439× | 5.348× |
| required delta random snappy | read | 1.345× | 1.307× | 1.177× | 1.376× |
| required delta random snappy | write | 6.090× | 5.886× | 6.336× | 4.501× |
| required delta increasing none | read | 1.703× | 1.713× | 1.768× | 1.405× |
| required delta increasing none | write | 4.128× | 4.445× | 4.448× | 4.594× |
| required delta increasing snappy | read | 1.708× | 1.696× | 1.841× | 1.841× |
| required delta increasing snappy | write | 4.497× | 4.503× | 4.782× | 4.575× |
| required split random none | read | 1.462× | 1.644× | 1.540× | 1.473× |
| required split random none | write | 1.131× | 1.214× | 1.164× | 1.290× |
| required split random snappy | read | 1.990× | 1.410× | 1.446× | 1.437× |
| required split random snappy | write | 1.156× | 1.254× | 1.418× | 1.306× |
| required split periodic none | read | 1.415× | 1.537× | 1.588× | 1.575× |
| required split periodic none | write | 1.293× | 1.165× | 1.168× | 1.210× |
| required split periodic snappy | read | 4.762× | 4.717× | 4.868× | 4.856× |
| required split periodic snappy | write | 1.230× | 1.248× | 1.285× | 1.383× |
| nullable PLAIN random none | read | 1.869× | 2.030× | 2.037× | 2.282× |
| nullable PLAIN random none | write | 6.942× | 7.796× | 7.190× | 8.620× |
| nullable PLAIN random snappy | read | 1.835× | 1.966× | 1.841× | 2.207× |
| nullable PLAIN random snappy | write | 7.463× | 8.060× | 8.149× | 7.629× |
| nullable PLAIN periodic none | read | 1.947× | 2.056× | 1.957× | 1.880× |
| nullable PLAIN periodic none | write | 7.216× | 7.937× | 7.910× | 7.899× |
| nullable PLAIN periodic snappy | read | 1.788× | 1.956× | 2.186× | 1.855× |
| nullable PLAIN periodic snappy | write | 6.126× | 7.006× | 6.376× | 6.050× |
| nullable dict random none | read | 1.887× | 1.863× | 1.941× | 1.831× |
| nullable dict random none | write | 2.798× | 3.010× | 4.428× | 2.769× |
| nullable dict random snappy | read | 1.891× | 1.992× | 2.010× | 1.896× |
| nullable dict random snappy | write | 2.570× | 2.785× | 3.092× | 2.671× |
| nullable dict periodic none | read | 2.441× | 2.567× | 2.648× | 2.491× |
| nullable dict periodic none | write | 2.758× | 3.074× | 3.273× | 2.683× |
| nullable dict periodic snappy | read | 2.510× | 2.362× | 2.657× | 2.543× |
| nullable dict periodic snappy | write | 2.678× | 2.908× | 3.900× | 2.864× |
| nullable delta random none | read | 1.708× | 1.621× | 1.840× | 1.839× |
| nullable delta random none | write | 7.331× | 8.146× | 7.807× | 7.280× |
| nullable delta random snappy | read | 1.666× | 1.579× | 1.563× | 1.499× |
| nullable delta random snappy | write | 7.065× | 7.568× | 7.380× | 7.002× |
| nullable delta increasing none | read | 1.924× | 1.860× | 2.027× | 1.976× |
| nullable delta increasing none | write | 6.779× | 6.923× | 6.784× | 6.580× |
| nullable delta increasing snappy | read | 1.884× | 1.871× | 1.946× | 1.974× |
| nullable delta increasing snappy | write | 6.846× | 6.911× | 6.935× | 6.864× |
| nullable split random none | read | 1.669× | 1.703× | 1.740× | 1.762× |
| nullable split random none | write | 2.912× | 3.020× | 2.937× | 2.964× |
| nullable split random snappy | read | 1.844× | 1.831× | 1.898× | 1.936× |
| nullable split random snappy | write | 2.997× | 3.082× | 3.042× | 2.986× |
| nullable split periodic none | read | 1.692× | 1.652× | 2.097× | 1.829× |
| nullable split periodic none | write | 2.897× | 3.093× | 3.040× | 2.860× |
| nullable split periodic snappy | read | 4.153× | 3.392× | 3.520× | 3.525× |
| nullable split periodic snappy | write | 2.856× | 2.845× | 2.788× | 2.866× |

parquet-rt led in **256/256** pooled cells and in all rounds for **255/256** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| required PLAIN random none | read | 46.5 | 69.5 |
| required PLAIN random none | write | 73.9 | 98.7 |
| required PLAIN random snappy | read | 46.3 | 74.2 |
| required PLAIN random snappy | write | 79.6 | 161.7 |
| required PLAIN periodic none | read | 46.0 | 70.3 |
| required PLAIN periodic none | write | 75.3 | 105.3 |
| required PLAIN periodic snappy | read | 119.9 | 222.8 |
| required PLAIN periodic snappy | write | 128.1 | 297.7 |
| required dict random none | read | 230.0 | 392.2 |
| required dict random none | write | 840.3 | 1273.8 |
| required dict random snappy | read | 258.0 | 399.8 |
| required dict random snappy | write | 927.3 | 1392.7 |
| required dict periodic none | read | 67.2 | 230.5 |
| required dict periodic none | write | 844.1 | 1258.8 |
| required dict periodic snappy | read | 82.0 | 248.5 |
| required dict periodic snappy | write | 869.8 | 1378.5 |
| required delta random none | read | 190.7 | 251.4 |
| required delta random none | write | 199.9 | 1099.6 |
| required delta random snappy | read | 192.6 | 259.0 |
| required delta random snappy | write | 198.1 | 1206.2 |
| required delta increasing none | read | 153.4 | 261.2 |
| required delta increasing none | write | 209.4 | 864.6 |
| required delta increasing snappy | read | 153.9 | 262.9 |
| required delta increasing snappy | write | 209.5 | 942.2 |
| required split random none | read | 139.2 | 203.6 |
| required split random none | write | 634.3 | 717.4 |
| required split random snappy | read | 109.9 | 218.6 |
| required split random snappy | write | 639.4 | 739.2 |
| required split periodic none | read | 134.7 | 190.5 |
| required split periodic none | write | 571.7 | 739.5 |
| required split periodic snappy | read | 183.2 | 872.1 |
| required split periodic snappy | write | 675.0 | 830.4 |
| nullable PLAIN random none | read | 175.4 | 327.7 |
| nullable PLAIN random none | write | 188.1 | 1305.8 |
| nullable PLAIN random snappy | read | 190.8 | 350.3 |
| nullable PLAIN random snappy | write | 171.8 | 1282.0 |
| nullable PLAIN periodic none | read | 164.6 | 320.5 |
| nullable PLAIN periodic none | write | 181.3 | 1308.0 |
| nullable PLAIN periodic snappy | read | 255.4 | 456.7 |
| nullable PLAIN periodic snappy | write | 242.1 | 1482.9 |
| nullable dict random none | read | 324.1 | 611.5 |
| nullable dict random none | write | 797.0 | 2229.9 |
| nullable dict random snappy | read | 349.5 | 660.8 |
| nullable dict random snappy | write | 888.7 | 2284.0 |
| nullable dict periodic none | read | 209.1 | 510.4 |
| nullable dict periodic none | write | 799.1 | 2203.5 |
| nullable dict periodic snappy | read | 202.8 | 509.0 |
| nullable dict periodic snappy | write | 867.2 | 2322.7 |
| nullable delta random none | read | 291.6 | 498.0 |
| nullable delta random none | write | 277.4 | 2033.7 |
| nullable delta random snappy | read | 327.9 | 546.2 |
| nullable delta random snappy | write | 319.8 | 2259.7 |
| nullable delta increasing none | read | 257.0 | 494.6 |
| nullable delta increasing none | write | 284.9 | 1931.1 |
| nullable delta increasing snappy | read | 265.1 | 499.5 |
| nullable delta increasing snappy | write | 284.2 | 1946.0 |
| nullable split random none | read | 263.3 | 439.5 |
| nullable split random none | write | 602.3 | 1754.0 |
| nullable split random snappy | read | 284.5 | 524.6 |
| nullable split random snappy | write | 641.6 | 1922.9 |
| nullable split periodic none | read | 262.6 | 444.3 |
| nullable split periodic none | write | 626.3 | 1814.1 |
| nullable split periodic snappy | read | 197.4 | 819.9 |
| nullable split periodic snappy | write | 488.0 | 1393.8 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| required PLAIN random none | 2,098,371 | 2,098,439 |
| required PLAIN random snappy | 2,098,371 | 2,098,439 |
| required PLAIN periodic none | 2,098,371 | 2,098,439 |
| required PLAIN periodic snappy | 129,409 | 129,411 |
| required dict random none | 200,016 | 200,566 |
| required dict random snappy | 199,024 | 199,590 |
| required dict periodic none | 200,016 | 200,566 |
| required dict periodic snappy | 13,232 | 14,708 |
| required delta random none | 2,113,171 | 2,113,239 |
| required delta random snappy | 2,113,171 | 2,113,239 |
| required delta increasing none | 137,615 | 137,681 |
| required delta increasing snappy | 137,615 | 137,681 |
| required split random none | 2,098,371 | 2,098,439 |
| required split random snappy | 2,098,371 | 2,098,439 |
| required split periodic none | 2,098,371 | 2,098,439 |
| required split periodic snappy | 107,617 | 107,747 |
| nullable PLAIN random none | 1,711,746 | 1,718,464 |
| nullable PLAIN random snappy | 1,711,746 | 1,718,656 |
| nullable PLAIN periodic none | 1,711,746 | 1,718,464 |
| nullable PLAIN periodic snappy | 156,149 | 149,276 |
| nullable dict random none | 193,660 | 200,747 |
| nullable dict random snappy | 192,667 | 199,930 |
| nullable dict periodic none | 193,660 | 200,747 |
| nullable dict periodic snappy | 44,378 | 52,503 |
| nullable delta random none | 1,731,202 | 1,737,920 |
| nullable delta random snappy | 1,731,202 | 1,738,115 |
| nullable delta increasing none | 143,748 | 150,465 |
| nullable delta increasing snappy | 143,748 | 150,837 |
| nullable split random none | 1,711,746 | 1,718,464 |
| nullable split random snappy | 1,711,746 | 1,718,656 |
| nullable split periodic none | 1,711,746 | 1,718,464 |
| nullable split periodic snappy | 120,926 | 127,756 |

## Speed by input family

The median and minimum summarize pooled ratios within each row.

| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |
|---|---|---:|---:|---:|---:|
| required | read | 64/64 | 64/64 | 1.628× | 1.177× |
| required | write | 64/64 | 63/64 | 1.606× | 1.131× |
| nullable | read | 64/64 | 64/64 | 1.911× | 1.499× |
| nullable | write | 64/64 | 64/64 | 5.239× | 2.570× |

## Snappy-compressed data pages out of 32

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| required PLAIN random none | 0 | 0 |
| required PLAIN random snappy | 0 | 0 |
| required PLAIN periodic none | 0 | 0 |
| required PLAIN periodic snappy | 32 | 32 |
| required dict random none | 0 | 0 |
| required dict random snappy | 0 | 0 |
| required dict periodic none | 0 | 0 |
| required dict periodic snappy | 32 | 32 |
| required delta random none | 0 | 0 |
| required delta random snappy | 0 | 0 |
| required delta increasing none | 0 | 0 |
| required delta increasing snappy | 0 | 0 |
| required split random none | 0 | 0 |
| required split random snappy | 0 | 0 |
| required split periodic none | 0 | 0 |
| required split periodic snappy | 32 | 32 |
| nullable PLAIN random none | 0 | 0 |
| nullable PLAIN random snappy | 0 | 32 |
| nullable PLAIN periodic none | 0 | 0 |
| nullable PLAIN periodic snappy | 32 | 32 |
| nullable dict random none | 0 | 0 |
| nullable dict random snappy | 0 | 32 |
| nullable dict periodic none | 0 | 0 |
| nullable dict periodic snappy | 32 | 32 |
| nullable delta random none | 0 | 0 |
| nullable delta random snappy | 0 | 32 |
| nullable delta increasing none | 0 | 0 |
| nullable delta increasing snappy | 0 | 32 |
| nullable split random none | 0 | 0 |
| nullable split random snappy | 0 | 32 |
| nullable split periodic none | 0 | 0 |
| nullable split periodic snappy | 32 | 32 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| required split random none | write | reuse | 0.912× | 1.238× | 1.192× |
