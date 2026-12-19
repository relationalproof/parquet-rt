# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/191089e12be989b4d1b0184176599c2eabd4b107) · [Raw nanoseconds](../results/binary-mixed-repeat.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. One optional column of 65,536 rows, 8,192 per V2 page and 20% null probability.
Both writers omit CRCs, statistics, dictionaries and indexes. Seed decoding is outside the timer.
Both readers use the same arrow-rs file. Prefix inputs share eight initial bytes.
Skewed BYTE_ARRAY values mix short random strings and occasional 512 to 4,096 byte strings.
Skewed 16-byte fixed values draw 90% from a pool of 32 and 10% from fresh random bytes.
Readers return native results. parquet-rt owns dense bytes with length prefixes for variable values
and byte levels. arrow-rs returns typed byte arrays and i16 levels. Conversion for checks is untimed.
Ratios divide the arrow-rs median by the parquet-rt median across 3 processes
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| BYTE_ARRAY skewed plain none | read | 10.622× | 15.931× | 13.133× | 12.424× |
| BYTE_ARRAY skewed plain none | write | 6.682× | 9.278× | 6.857× | 7.303× |
| BYTE_ARRAY skewed plain snappy | read | 7.989× | 9.546× | 7.193× | 6.467× |
| BYTE_ARRAY skewed plain snappy | write | 1.473× | 2.031× | 1.578× | 1.933× |
| BYTE_ARRAY skewed length none | read | 2.400× | 2.385× | 1.725× | 2.725× |
| BYTE_ARRAY skewed length none | write | 3.067× | 3.588× | 2.727× | 2.881× |
| BYTE_ARRAY skewed length snappy | read | 2.619× | 5.678× | 2.754× | 2.017× |
| BYTE_ARRAY skewed length snappy | write | 1.253× | 1.587× | 1.395× | 1.394× |
| BYTE_ARRAY prefix plain none | read | 10.164× | 16.622× | 12.699× | 10.527× |
| BYTE_ARRAY prefix plain none | write | 6.932× | 6.700× | 6.293× | 5.103× |
| BYTE_ARRAY prefix plain snappy | read | 7.431× | 9.516× | 5.355× | 5.618× |
| BYTE_ARRAY prefix plain snappy | write | 3.901× | 6.701× | 4.833× | 5.091× |
| BYTE_ARRAY prefix length none | read | 1.808× | 2.850× | 1.668× | 1.843× |
| BYTE_ARRAY prefix length none | write | 3.452× | 3.994× | 4.124× | 3.168× |
| BYTE_ARRAY prefix length snappy | read | 2.036× | 1.945× | 1.388× | 1.634× |
| BYTE_ARRAY prefix length snappy | write | 5.177× | 4.464× | 5.254× | 4.144× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 12.114× | 18.401× | 14.568× | 14.461× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 13.667× | 13.428× | 8.920× | 9.764× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 3.874× | 5.464× | 4.141× | 4.041× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 3.808× | 4.885× | 4.441× | 4.523× |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 5.313× | 7.317× | 4.001× | 6.573× |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 2.543× | 2.918× | 2.552× | 1.348× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 5.087× | 8.089× | 6.463× | 4.800× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 2.130× | 2.465× | 2.297× | 3.210× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 13.385× | 21.754× | 10.409× | 12.061× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 8.463× | 16.150× | 12.507× | 13.491× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 1.928× | 2.657× | 2.095× | 2.106× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 3.410× | 2.324× | 4.569× | 2.060× |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 4.065× | 8.591× | 4.613× | 6.006× |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 2.789× | 2.977× | 2.374× | 2.858× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 6.456× | 10.625× | 7.960× | 7.188× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 1.984× | 1.931× | 2.341× | 1.909× |

parquet-rt led in **128/128** pooled cells and in every round for **128/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 5.200× | 1.808× |
| read | reuse | 16/16 | 8.340× | 1.945× |
| read | both-tuned | 16/16 | 4.984× | 1.388× |
| read | glibc-only | 16/16 | 5.812× | 1.634× |
| read | all | 64/64 | 5.842× | 1.388× |
| write | default | 16/16 | 3.431× | 1.253× |
| write | reuse | 16/16 | 3.791× | 1.587× |
| write | both-tuned | 16/16 | 4.282× | 1.395× |
| write | glibc-only | 16/16 | 3.189× | 1.348× |
| write | all | 64/64 | 3.520× | 1.253× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY skewed plain none | read | 136.3 | 1447.9 |
| BYTE_ARRAY skewed plain none | write | 130.2 | 869.7 |
| BYTE_ARRAY skewed plain snappy | read | 239.2 | 1911.1 |
| BYTE_ARRAY skewed plain snappy | write | 936.8 | 1379.6 |
| BYTE_ARRAY skewed length none | read | 257.9 | 618.9 |
| BYTE_ARRAY skewed length none | write | 636.4 | 1951.8 |
| BYTE_ARRAY skewed length snappy | read | 270.6 | 708.8 |
| BYTE_ARRAY skewed length snappy | write | 1346.1 | 1686.5 |
| BYTE_ARRAY prefix plain none | read | 121.9 | 1238.6 |
| BYTE_ARRAY prefix plain none | write | 113.6 | 787.3 |
| BYTE_ARRAY prefix plain snappy | read | 292.4 | 2172.6 |
| BYTE_ARRAY prefix plain snappy | write | 879.1 | 3429.6 |
| BYTE_ARRAY prefix length none | read | 335.6 | 606.8 |
| BYTE_ARRAY prefix length none | write | 396.2 | 1367.7 |
| BYTE_ARRAY prefix length snappy | read | 751.2 | 1529.2 |
| BYTE_ARRAY prefix length snappy | write | 812.2 | 4204.4 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 52.8 | 640.2 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 31.9 | 435.3 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 183.2 | 709.7 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 238.4 | 907.6 |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 151.6 | 805.6 |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 220.4 | 560.5 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 156.0 | 793.4 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 258.6 | 550.8 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 41.9 | 560.5 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 35.3 | 298.7 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 495.2 | 954.8 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 379.7 | 1294.7 |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 180.8 | 735.2 |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 210.8 | 588.0 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 153.8 | 992.9 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 306.2 | 607.7 |

## File size and actual compression

| Input | parquet-rt bytes | arrow-rs bytes | parquet-rt compressed pages | arrow-rs compressed pages |
|---|---:|---:|---|---|
| BYTE_ARRAY skewed plain none | 1,693,074 | 1,694,736 | 0 | 0 |
| BYTE_ARRAY skewed plain snappy | 1,646,917 | 1,678,687 | 8 | 8 |
| BYTE_ARRAY skewed length none | 1,549,713 | 1,551,375 | 0 | 0 |
| BYTE_ARRAY skewed length snappy | 1,549,702 | 1,551,482 | 1 | 8 |
| BYTE_ARRAY prefix plain none | 1,439,444 | 1,441,106 | 0 | 0 |
| BYTE_ARRAY prefix plain snappy | 1,022,450 | 1,019,144 | 8 | 8 |
| BYTE_ARRAY prefix length none | 1,272,224 | 1,273,886 | 0 | 0 |
| BYTE_ARRAY prefix length snappy | 1,010,010 | 997,725 | 8 | 8 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | 241,558 | 243,646 | 8 | 8 |
| FIXED_LEN_BYTE_ARRAY skewed split none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | 842,742 | 844,475 | 0 | 8 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | 582,134 | 563,774 | 8 | 8 |
| FIXED_LEN_BYTE_ARRAY prefix split none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | 445,458 | 447,127 | 8 | 8 |
