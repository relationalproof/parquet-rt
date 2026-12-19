# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/b5cde996f4c3a181ca4b4029ae3f56e4e4c9998c) · [Raw nanoseconds](../results/binary-mixed.csv) · [Reproduction](../perf/README.md)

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
| BYTE_ARRAY skewed plain none | read | 9.856× | 12.578× | 10.817× | 10.265× |
| BYTE_ARRAY skewed plain none | write | 7.266× | 9.171× | 7.685× | 7.530× |
| BYTE_ARRAY skewed plain snappy | read | 4.362× | 5.710× | 4.470× | 4.348× |
| BYTE_ARRAY skewed plain snappy | write | 1.986× | 2.085× | 1.625× | 1.696× |
| BYTE_ARRAY skewed length none | read | 1.860× | 2.627× | 1.779× | 1.899× |
| BYTE_ARRAY skewed length none | write | 2.953× | 3.214× | 3.133× | 2.731× |
| BYTE_ARRAY skewed length snappy | read | 1.905× | 3.365× | 1.891× | 1.792× |
| BYTE_ARRAY skewed length snappy | write | 1.424× | 1.682× | 1.329× | 1.392× |
| BYTE_ARRAY prefix plain none | read | 10.635× | 13.231× | 10.793× | 10.464× |
| BYTE_ARRAY prefix plain none | write | 7.791× | 6.965× | 6.914× | 6.999× |
| BYTE_ARRAY prefix plain snappy | read | 2.649× | 3.480× | 2.625× | 2.518× |
| BYTE_ARRAY prefix plain snappy | write | 2.868× | 2.827× | 2.927× | 2.794× |
| BYTE_ARRAY prefix length none | read | 1.527× | 2.081× | 1.507× | 1.571× |
| BYTE_ARRAY prefix length none | write | 3.473× | 3.463× | 3.209× | 3.435× |
| BYTE_ARRAY prefix length snappy | read | 0.988× | 1.463× | 0.974× | 1.052× |
| BYTE_ARRAY prefix length snappy | write | 2.738× | 2.864× | 2.585× | 2.785× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 13.085× | 21.178× | 12.160× | 10.827× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 12.475× | 18.480× | 12.917× | 12.138× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 2.969× | 4.091× | 3.076× | 3.208× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 3.687× | 3.398× | 3.606× | 3.730× |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 4.109× | 5.695× | 4.030× | 4.301× |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 2.512× | 3.063× | 2.370× | 2.667× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 4.165× | 6.158× | 4.370× | 4.003× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 2.191× | 2.524× | 2.185× | 2.328× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 12.108× | 20.968× | 12.073× | 12.276× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 12.111× | 18.094× | 14.228× | 12.988× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 1.218× | 1.576× | 1.207× | 1.179× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 1.799× | 2.089× | 1.842× | 1.841× |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 4.175× | 5.354× | 4.454× | 4.221× |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 2.490× | 3.093× | 2.413× | 2.560× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 4.336× | 6.729× | 4.637× | 4.495× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 1.856× | 1.941× | 1.888× | 1.722× |

parquet-rt led in **126/128** pooled cells and in every round for **125/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 15/16 | 4.137× | 0.988× |
| read | reuse | 16/16 | 5.525× | 1.463× |
| read | both-tuned | 15/16 | 4.200× | 0.974× |
| read | glibc-only | 16/16 | 4.112× | 1.052× |
| read | all | 62/64 | 4.170× | 0.974× |
| write | default | 16/16 | 2.803× | 1.424× |
| write | reuse | 16/16 | 3.078× | 1.682× |
| write | both-tuned | 16/16 | 2.756× | 1.329× |
| write | glibc-only | 16/16 | 2.758× | 1.392× |
| write | all | 64/64 | 2.845× | 1.329× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY skewed plain none | read | 135.9 | 1338.9 |
| BYTE_ARRAY skewed plain none | write | 137.0 | 995.7 |
| BYTE_ARRAY skewed plain snappy | read | 372.7 | 1626.0 |
| BYTE_ARRAY skewed plain snappy | write | 1025.9 | 2037.0 |
| BYTE_ARRAY skewed length none | read | 416.6 | 774.7 |
| BYTE_ARRAY skewed length none | write | 679.6 | 2006.6 |
| BYTE_ARRAY skewed length snappy | read | 459.4 | 875.2 |
| BYTE_ARRAY skewed length snappy | write | 1466.5 | 2088.5 |
| BYTE_ARRAY prefix plain none | read | 128.7 | 1369.1 |
| BYTE_ARRAY prefix plain none | write | 112.8 | 878.6 |
| BYTE_ARRAY prefix plain snappy | read | 718.9 | 1904.3 |
| BYTE_ARRAY prefix plain snappy | write | 985.1 | 2825.0 |
| BYTE_ARRAY prefix length none | read | 486.5 | 742.9 |
| BYTE_ARRAY prefix length none | write | 527.7 | 1832.6 |
| BYTE_ARRAY prefix length snappy | read | 1299.5 | 1283.5 |
| BYTE_ARRAY prefix length snappy | write | 1293.1 | 3540.9 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 56.2 | 735.4 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 36.4 | 454.5 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 272.0 | 807.8 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 265.2 | 977.7 |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 231.9 | 952.8 |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 333.9 | 838.6 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 245.5 | 1022.4 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 401.2 | 879.1 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 55.5 | 672.1 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 36.8 | 445.3 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 774.9 | 943.5 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 745.8 | 1341.9 |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 243.9 | 1018.5 |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 344.1 | 856.6 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 269.8 | 1170.1 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 484.9 | 899.9 |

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
| BYTE_ARRAY prefix length snappy | read | default | 0.955× | 0.977× | 1.051× |
| BYTE_ARRAY prefix length snappy | read | both-tuned | 0.973× | 0.976× | 1.028× |
| BYTE_ARRAY prefix length snappy | read | glibc-only | 0.898× | 1.007× | 1.283× |
