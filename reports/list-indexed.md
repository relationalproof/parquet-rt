# Indexed V2 LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/834ff086cc5a79e516849206e03c6527ecc2fcb7) · [Raw nanoseconds](../results/list-indexed.csv) · [Reproduction](../perf/README.md)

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
| 1–3 items / indexed PLAIN none | read | 1.693× | 2.173× | 1.563× | 1.770× |
| 1–3 items / indexed PLAIN none | write | 1.892× | 1.580× | 1.559× | 1.564× |
| 1–3 items / indexed PLAIN snappy | read | 1.849× | 2.308× | 2.129× | 2.064× |
| 1–3 items / indexed PLAIN snappy | write | 1.235× | 1.368× | 1.248× | 1.310× |
| 1–3 items / indexed dict none | read | 1.635× | 1.662× | 1.734× | 1.819× |
| 1–3 items / indexed dict none | write | 1.810× | 1.948× | 1.768× | 2.539× |
| 1–3 items / indexed dict snappy | read | 1.909× | 1.768× | 1.778× | 1.844× |
| 1–3 items / indexed dict snappy | write | 1.826× | 1.703× | 2.383× | 1.706× |
| 1–3 items / indexed delta increasing none | read | 1.801× | 1.556× | 1.979× | 1.777× |
| 1–3 items / indexed delta increasing none | write | 1.818× | 2.309× | 1.871× | 2.176× |
| 1–3 items / indexed delta increasing snappy | read | 1.778× | 1.710× | 1.354× | 1.881× |
| 1–3 items / indexed delta increasing snappy | write | 1.976× | 1.760× | 1.842× | 1.795× |
| 1–3 items / indexed split none | read | 1.843× | 1.793× | 1.996× | 1.801× |
| 1–3 items / indexed split none | write | 1.588× | 1.451× | 1.964× | 1.433× |
| 1–3 items / indexed split snappy | read | 1.715× | 1.877× | 1.953× | 1.786× |
| 1–3 items / indexed split snappy | write | 1.310× | 1.368× | 1.221× | 1.643× |
| 1–127 items / indexed PLAIN none | read | 2.291× | 2.534× | 2.688× | 2.436× |
| 1–127 items / indexed PLAIN none | write | 2.067× | 2.010× | 1.834× | 2.059× |
| 1–127 items / indexed PLAIN snappy | read | 2.693× | 3.297× | 2.574× | 3.126× |
| 1–127 items / indexed PLAIN snappy | write | 1.292× | 1.363× | 1.186× | 1.253× |
| 1–127 items / indexed dict none | read | 2.566× | 2.268× | 2.165× | 2.123× |
| 1–127 items / indexed dict none | write | 2.628× | 2.117× | 2.076× | 2.391× |
| 1–127 items / indexed dict snappy | read | 2.228× | 2.316× | 2.265× | 2.239× |
| 1–127 items / indexed dict snappy | write | 1.856× | 1.896× | 2.447× | 2.505× |
| 1–127 items / indexed delta increasing none | read | 2.079× | 2.436× | 2.292× | 2.397× |
| 1–127 items / indexed delta increasing none | write | 2.560× | 2.623× | 2.617× | 2.952× |
| 1–127 items / indexed delta increasing snappy | read | 2.110× | 2.472× | 2.117× | 2.110× |
| 1–127 items / indexed delta increasing snappy | write | 2.194× | 2.255× | 2.293× | 2.595× |
| 1–127 items / indexed split none | read | 2.432× | 2.541× | 3.490× | 2.241× |
| 1–127 items / indexed split none | write | 1.816× | 2.177× | 2.057× | 2.171× |
| 1–127 items / indexed split snappy | read | 2.067× | 2.323× | 2.169× | 2.089× |
| 1–127 items / indexed split snappy | write | 1.382× | 1.328× | 1.227× | 1.805× |

parquet-rt led in **128/128** pooled cells and in all rounds for **125/128** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / indexed PLAIN none | read | 257.7 | 436.3 |
| 1–3 items / indexed PLAIN none | write | 1899.3 | 3594.4 |
| 1–3 items / indexed PLAIN snappy | read | 242.1 | 447.6 |
| 1–3 items / indexed PLAIN snappy | write | 2352.1 | 2905.2 |
| 1–3 items / indexed dict none | read | 350.7 | 573.5 |
| 1–3 items / indexed dict none | write | 2799.6 | 5068.6 |
| 1–3 items / indexed dict snappy | read | 370.5 | 707.4 |
| 1–3 items / indexed dict snappy | write | 2378.6 | 4342.4 |
| 1–3 items / indexed delta increasing none | read | 330.7 | 595.5 |
| 1–3 items / indexed delta increasing none | write | 1920.5 | 3490.9 |
| 1–3 items / indexed delta increasing snappy | read | 353.6 | 628.8 |
| 1–3 items / indexed delta increasing snappy | write | 2058.2 | 4066.7 |
| 1–3 items / indexed split none | read | 331.3 | 610.7 |
| 1–3 items / indexed split none | write | 2856.4 | 4534.8 |
| 1–3 items / indexed split snappy | read | 348.9 | 598.4 |
| 1–3 items / indexed split snappy | write | 2668.0 | 3496.3 |
| 1–127 items / indexed PLAIN none | read | 221.7 | 507.9 |
| 1–127 items / indexed PLAIN none | write | 855.4 | 1768.0 |
| 1–127 items / indexed PLAIN snappy | read | 218.7 | 588.9 |
| 1–127 items / indexed PLAIN snappy | write | 1449.8 | 1873.1 |
| 1–127 items / indexed dict none | read | 347.3 | 891.3 |
| 1–127 items / indexed dict none | write | 1414.4 | 3716.5 |
| 1–127 items / indexed dict snappy | read | 364.4 | 812.0 |
| 1–127 items / indexed dict snappy | write | 1445.8 | 2683.5 |
| 1–127 items / indexed delta increasing none | read | 292.8 | 608.8 |
| 1–127 items / indexed delta increasing none | write | 858.2 | 2196.7 |
| 1–127 items / indexed delta increasing snappy | read | 221.1 | 466.5 |
| 1–127 items / indexed delta increasing snappy | write | 1084.0 | 2377.7 |
| 1–127 items / indexed split none | read | 282.0 | 685.9 |
| 1–127 items / indexed split none | write | 1207.8 | 2193.9 |
| 1–127 items / indexed split snappy | read | 400.1 | 827.0 |
| 1–127 items / indexed split snappy | write | 1883.5 | 2602.3 |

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
| none | read | 32/32 | 32/32 | 2.101× | 1.556× |
| none | write | 32/32 | 31/32 | 2.034× | 1.433× |
| snappy | read | 32/32 | 32/32 | 2.100× | 1.354× |
| snappy | write | 32/32 | 30/32 | 1.704× | 1.186× |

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
| 1–3 items / indexed dict snappy | write | glibc-only | 1.678× | 0.999× | 2.393× |
| 1–3 items / indexed split none | write | default | 1.375× | 2.601× | 0.926× |
| 1–3 items / indexed split snappy | write | both-tuned | 1.441× | 0.990× | 1.547× |
