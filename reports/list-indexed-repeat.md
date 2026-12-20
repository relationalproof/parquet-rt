# Indexed V2 LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/834ff086cc5a79e516849206e03c6527ecc2fcb7) · [Raw nanoseconds](../results/list-indexed-repeat.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. Four row groups of eight V2 data pages per file on CPU 6.
Both readers use the same arrow-rs file. Both APIs use compact i64 values
and i16 repetition and definition levels. Both writers emit column and offset indexes,
chunk statistics and level histograms. Neither writes page CRCs or inline page statistics.
Full-column reads decode all values and levels without requesting the page indexes.
The wire check independently verifies bounds, counts, offsets, page sizes and level streams.
Short inputs have 131,072 rows and long inputs have 4,096. Both include null and empty
lists with 20% null probability per element. PLAIN and split share signed random values.
Dictionary uses 64 keys and delta uses steps of 1 to 16. The codec pairs share inputs.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 1–3 items / indexed PLAIN none | read | 1.666× | 1.574× | 1.736× | 1.902× |
| 1–3 items / indexed PLAIN none | write | 1.960× | 1.726× | 2.165× | 1.576× |
| 1–3 items / indexed PLAIN snappy | read | 2.248× | 2.722× | 2.393× | 2.738× |
| 1–3 items / indexed PLAIN snappy | write | 1.239× | 1.557× | 1.138× | 1.590× |
| 1–3 items / indexed dict none | read | 1.435× | 1.727× | 1.768× | 1.839× |
| 1–3 items / indexed dict none | write | 1.854× | 1.959× | 2.635× | 1.971× |
| 1–3 items / indexed dict snappy | read | 1.626× | 1.637× | 2.191× | 1.862× |
| 1–3 items / indexed dict snappy | write | 1.680× | 1.688× | 2.057× | 2.062× |
| 1–3 items / indexed delta increasing none | read | 2.464× | 1.584× | 1.641× | 2.027× |
| 1–3 items / indexed delta increasing none | write | 2.090× | 1.797× | 1.845× | 2.425× |
| 1–3 items / indexed delta increasing snappy | read | 1.527× | 1.862× | 1.993× | 2.000× |
| 1–3 items / indexed delta increasing snappy | write | 1.665× | 1.874× | 1.888× | 1.751× |
| 1–3 items / indexed split none | read | 1.720× | 1.690× | 1.834× | 1.582× |
| 1–3 items / indexed split none | write | 1.537× | 1.605× | 1.531× | 1.529× |
| 1–3 items / indexed split snappy | read | 1.415× | 1.804× | 1.866× | 1.612× |
| 1–3 items / indexed split snappy | write | 1.448× | 1.356× | 1.318× | 1.299× |
| 1–127 items / indexed PLAIN none | read | 2.263× | 2.840× | 2.474× | 2.623× |
| 1–127 items / indexed PLAIN none | write | 2.087× | 2.076× | 2.031× | 1.984× |
| 1–127 items / indexed PLAIN snappy | read | 2.562× | 2.497× | 2.715× | 2.486× |
| 1–127 items / indexed PLAIN snappy | write | 1.282× | 1.329× | 1.296× | 1.291× |
| 1–127 items / indexed dict none | read | 2.086× | 2.258× | 2.194× | 2.146× |
| 1–127 items / indexed dict none | write | 2.020× | 2.055× | 2.016× | 2.166× |
| 1–127 items / indexed dict snappy | read | 2.176× | 2.373× | 2.099× | 2.446× |
| 1–127 items / indexed dict snappy | write | 2.076× | 2.012× | 2.029× | 1.938× |
| 1–127 items / indexed delta increasing none | read | 2.384× | 2.219× | 2.221× | 2.094× |
| 1–127 items / indexed delta increasing none | write | 2.473× | 2.475× | 2.684× | 2.487× |
| 1–127 items / indexed delta increasing snappy | read | 2.275× | 2.361× | 2.372× | 2.208× |
| 1–127 items / indexed delta increasing snappy | write | 2.221× | 2.160× | 2.900× | 2.094× |
| 1–127 items / indexed split none | read | 2.095× | 2.280× | 2.167× | 2.033× |
| 1–127 items / indexed split none | write | 1.739× | 1.901× | 1.711× | 1.880× |
| 1–127 items / indexed split snappy | read | 2.027× | 2.220× | 2.340× | 2.354× |
| 1–127 items / indexed split snappy | write | 1.284× | 1.387× | 1.265× | 1.324× |

parquet-rt led in **128/128** pooled cells and in all rounds for **127/128** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / indexed PLAIN none | read | 250.8 | 417.9 |
| 1–3 items / indexed PLAIN none | write | 1997.9 | 3915.2 |
| 1–3 items / indexed PLAIN snappy | read | 240.8 | 541.3 |
| 1–3 items / indexed PLAIN snappy | write | 3296.1 | 4082.3 |
| 1–3 items / indexed dict none | read | 348.6 | 500.3 |
| 1–3 items / indexed dict none | write | 2298.6 | 4262.7 |
| 1–3 items / indexed dict snappy | read | 379.8 | 617.5 |
| 1–3 items / indexed dict snappy | write | 2246.5 | 3774.7 |
| 1–3 items / indexed delta increasing none | read | 240.6 | 592.8 |
| 1–3 items / indexed delta increasing none | write | 1882.0 | 3933.0 |
| 1–3 items / indexed delta increasing snappy | read | 248.8 | 379.8 |
| 1–3 items / indexed delta increasing snappy | write | 1839.6 | 3062.2 |
| 1–3 items / indexed split none | read | 312.4 | 537.3 |
| 1–3 items / indexed split none | write | 2173.6 | 3340.7 |
| 1–3 items / indexed split snappy | read | 486.3 | 688.3 |
| 1–3 items / indexed split snappy | write | 2789.1 | 4038.3 |
| 1–127 items / indexed PLAIN none | read | 243.2 | 550.5 |
| 1–127 items / indexed PLAIN none | write | 879.3 | 1835.4 |
| 1–127 items / indexed PLAIN snappy | read | 224.5 | 575.1 |
| 1–127 items / indexed PLAIN snappy | write | 1389.9 | 1782.4 |
| 1–127 items / indexed dict none | read | 378.8 | 790.0 |
| 1–127 items / indexed dict none | write | 1417.0 | 2862.1 |
| 1–127 items / indexed dict snappy | read | 369.9 | 804.9 |
| 1–127 items / indexed dict snappy | write | 1433.4 | 2975.9 |
| 1–127 items / indexed delta increasing none | read | 297.6 | 709.6 |
| 1–127 items / indexed delta increasing none | write | 932.1 | 2305.0 |
| 1–127 items / indexed delta increasing snappy | read | 313.7 | 713.6 |
| 1–127 items / indexed delta increasing snappy | write | 1057.6 | 2348.7 |
| 1–127 items / indexed split none | read | 302.3 | 633.5 |
| 1–127 items / indexed split none | write | 1262.8 | 2196.0 |
| 1–127 items / indexed split snappy | read | 337.4 | 683.7 |
| 1–127 items / indexed split snappy | write | 1768.6 | 2270.9 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / indexed PLAIN none | 1,552,646 | 1,554,036 |
| 1–3 items / indexed PLAIN snappy | 1,552,646 | 1,554,228 |
| 1–3 items / indexed dict none | 233,910 | 235,623 |
| 1–3 items / indexed dict snappy | 232,921 | 234,810 |
| 1–3 items / indexed delta increasing none | 190,417 | 191,806 |
| 1–3 items / indexed delta increasing snappy | 190,047 | 192,095 |
| 1–3 items / indexed split none | 1,552,646 | 1,554,036 |
| 1–3 items / indexed split snappy | 1,552,646 | 1,554,228 |
| 1–127 items / indexed PLAIN none | 1,525,477 | 1,526,144 |
| 1–127 items / indexed PLAIN snappy | 1,525,477 | 1,526,336 |
| 1–127 items / indexed dict none | 212,010 | 212,992 |
| 1–127 items / indexed dict snappy | 211,019 | 212,177 |
| 1–127 items / indexed delta increasing none | 168,704 | 169,370 |
| 1–127 items / indexed delta increasing snappy | 168,338 | 169,699 |
| 1–127 items / indexed split none | 1,525,477 | 1,526,144 |
| 1–127 items / indexed split snappy | 1,525,477 | 1,526,336 |

## Speed by input family

The median and minimum summarize pooled ratios within each row.

| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |
|---|---|---:|---:|---:|---:|
| none | read | 32/32 | 32/32 | 2.059× | 1.435× |
| none | write | 32/32 | 32/32 | 1.978× | 1.529× |
| snappy | read | 32/32 | 32/32 | 2.214× | 1.415× |
| snappy | write | 32/32 | 31/32 | 1.627× | 1.138× |

## Snappy-compressed data pages out of 32

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / indexed PLAIN none | 0 | 0 |
| 1–3 items / indexed PLAIN snappy | 0 | 32 |
| 1–3 items / indexed dict none | 0 | 0 |
| 1–3 items / indexed dict snappy | 0 | 32 |
| 1–3 items / indexed delta increasing none | 0 | 0 |
| 1–3 items / indexed delta increasing snappy | 19 | 32 |
| 1–3 items / indexed split none | 0 | 0 |
| 1–3 items / indexed split snappy | 0 | 32 |
| 1–127 items / indexed PLAIN none | 0 | 0 |
| 1–127 items / indexed PLAIN snappy | 0 | 32 |
| 1–127 items / indexed dict none | 0 | 0 |
| 1–127 items / indexed dict snappy | 0 | 32 |
| 1–127 items / indexed delta increasing none | 0 | 0 |
| 1–127 items / indexed delta increasing snappy | 23 | 32 |
| 1–127 items / indexed split none | 0 | 0 |
| 1–127 items / indexed split snappy | 0 | 32 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| 1–3 items / indexed PLAIN snappy | write | both-tuned | 1.389× | 1.075× | 0.990× |
