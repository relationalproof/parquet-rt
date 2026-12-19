# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/191089e12be989b4d1b0184176599c2eabd4b107) · [Raw nanoseconds](../results/binary-mixed.csv) · [Reproduction](../perf/README.md)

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
| BYTE_ARRAY skewed plain none | read | 10.869× | 12.867× | 9.583× | 10.606× |
| BYTE_ARRAY skewed plain none | write | 7.101× | 8.752× | 6.266× | 6.490× |
| BYTE_ARRAY skewed plain snappy | read | 8.195× | 10.797× | 10.045× | 6.667× |
| BYTE_ARRAY skewed plain snappy | write | 1.363× | 1.912× | 1.484× | 1.369× |
| BYTE_ARRAY skewed length none | read | 2.712× | 3.622× | 2.622× | 2.616× |
| BYTE_ARRAY skewed length none | write | 2.355× | 3.014× | 2.433× | 2.727× |
| BYTE_ARRAY skewed length snappy | read | 1.774× | 3.552× | 1.746× | 1.803× |
| BYTE_ARRAY skewed length snappy | write | 1.038× | 1.321× | 1.467× | 1.248× |
| BYTE_ARRAY prefix plain none | read | 12.411× | 14.991× | 10.961× | 11.497× |
| BYTE_ARRAY prefix plain none | write | 5.905× | 7.194× | 5.759× | 5.914× |
| BYTE_ARRAY prefix plain snappy | read | 5.957× | 5.908× | 4.395× | 5.501× |
| BYTE_ARRAY prefix plain snappy | write | 3.666× | 4.312× | 5.173× | 4.076× |
| BYTE_ARRAY prefix length none | read | 1.698× | 2.918× | 1.416× | 1.555× |
| BYTE_ARRAY prefix length none | write | 4.154× | 4.560× | 4.296× | 3.673× |
| BYTE_ARRAY prefix length snappy | read | 1.508× | 1.926× | 1.252× | 1.058× |
| BYTE_ARRAY prefix length snappy | write | 3.948× | 4.372× | 3.492× | 3.992× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 14.577× | 24.541× | 13.844× | 15.849× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 10.037× | 12.738× | 9.659× | 10.346× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 3.787× | 5.670× | 3.575× | 3.637× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 3.525× | 5.006× | 4.246× | 4.364× |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 5.698× | 6.162× | 3.631× | 5.552× |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 2.035× | 2.990× | 3.116× | 2.760× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 3.812× | 7.567× | 3.532× | 5.527× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 1.699× | 2.877× | 2.356× | 2.522× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 12.070× | 27.897× | 12.184× | 13.935× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 9.571× | 16.213× | 9.847× | 10.177× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 1.857× | 2.872× | 2.246× | 2.350× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 2.310× | 2.969× | 2.531× | 2.756× |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 5.365× | 9.615× | 4.821× | 5.464× |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 2.375× | 3.185× | 2.474× | 2.613× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 4.292× | 7.110× | 6.195× | 8.360× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 1.818× | 1.772× | 1.740× | 2.241× |

parquet-rt led in **128/128** pooled cells and in every round for **126/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 4.828× | 1.508× |
| read | reuse | 16/16 | 6.636× | 1.926× |
| read | both-tuned | 16/16 | 4.013× | 1.252× |
| read | glibc-only | 16/16 | 5.514× | 1.058× |
| read | all | 64/64 | 5.514× | 1.058× |
| write | default | 16/16 | 2.950× | 1.038× |
| write | reuse | 16/16 | 3.748× | 1.321× |
| write | both-tuned | 16/16 | 3.304× | 1.467× |
| write | glibc-only | 16/16 | 3.217× | 1.248× |
| write | all | 64/64 | 3.338× | 1.038× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY skewed plain none | read | 135.7 | 1474.9 |
| BYTE_ARRAY skewed plain none | write | 145.0 | 1029.6 |
| BYTE_ARRAY skewed plain snappy | read | 195.6 | 1603.3 |
| BYTE_ARRAY skewed plain snappy | write | 974.2 | 1327.6 |
| BYTE_ARRAY skewed length none | read | 233.4 | 633.1 |
| BYTE_ARRAY skewed length none | write | 808.0 | 1903.2 |
| BYTE_ARRAY skewed length snappy | read | 486.7 | 863.3 |
| BYTE_ARRAY skewed length snappy | write | 1976.4 | 2052.4 |
| BYTE_ARRAY prefix plain none | read | 106.0 | 1315.4 |
| BYTE_ARRAY prefix plain none | write | 110.5 | 652.4 |
| BYTE_ARRAY prefix plain snappy | read | 367.1 | 2187.0 |
| BYTE_ARRAY prefix plain snappy | write | 816.5 | 2993.4 |
| BYTE_ARRAY prefix length none | read | 363.2 | 616.7 |
| BYTE_ARRAY prefix length none | write | 455.0 | 1890.1 |
| BYTE_ARRAY prefix length snappy | read | 1044.4 | 1575.2 |
| BYTE_ARRAY prefix length snappy | write | 1142.8 | 4512.3 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 39.8 | 579.5 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 31.0 | 311.0 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 197.9 | 749.6 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 251.7 | 887.1 |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 157.4 | 896.9 |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 265.4 | 540.2 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 258.7 | 986.2 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 516.7 | 877.9 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 57.6 | 695.0 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 32.0 | 306.5 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 424.8 | 788.7 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 399.2 | 922.2 |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 158.9 | 852.6 |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 220.7 | 524.2 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 237.5 | 1019.4 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 339.6 | 617.2 |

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

## Ties or losses in any round or overall

| Input | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| BYTE_ARRAY skewed length snappy | write | default | 1.487× | 0.896× | 1.015× |
| BYTE_ARRAY prefix length snappy | read | glibc-only | 1.428× | 1.427× | 0.993× |
