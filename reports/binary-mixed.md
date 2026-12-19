# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/27b4b45b5c93cea5113456cba7d3a3b41d3e76e5) · [Raw nanoseconds](../results/binary-mixed.csv) · [Reproduction](../perf/README.md)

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
| BYTE_ARRAY skewed plain none | read | 10.834× | 17.246× | 10.362× | 10.701× |
| BYTE_ARRAY skewed plain none | write | 8.314× | 10.801× | 8.325× | 8.412× |
| BYTE_ARRAY skewed plain snappy | read | 4.556× | 10.249× | 3.871× | 6.551× |
| BYTE_ARRAY skewed plain snappy | write | 1.580× | 2.097× | 1.563× | 1.656× |
| BYTE_ARRAY skewed length none | read | 2.716× | 2.337× | 3.017× | 1.532× |
| BYTE_ARRAY skewed length none | write | 2.476× | 3.807× | 2.452× | 2.562× |
| BYTE_ARRAY skewed length snappy | read | 1.682× | 3.223× | 1.783× | 1.709× |
| BYTE_ARRAY skewed length snappy | write | 1.354× | 1.442× | 2.073× | 1.748× |
| BYTE_ARRAY prefix plain none | read | 10.040× | 13.236× | 10.336× | 10.008× |
| BYTE_ARRAY prefix plain none | write | 7.184× | 7.468× | 6.923× | 6.768× |
| BYTE_ARRAY prefix plain snappy | read | 2.387× | 4.484× | 3.217× | 2.460× |
| BYTE_ARRAY prefix plain snappy | write | 3.014× | 7.170× | 4.075× | 3.311× |
| BYTE_ARRAY prefix length none | read | 1.385× | 2.194× | 1.520× | 1.378× |
| BYTE_ARRAY prefix length none | write | 3.598× | 5.022× | 3.171× | 3.690× |
| BYTE_ARRAY prefix length snappy | read | 1.019× | 1.959× | 0.985× | 0.948× |
| BYTE_ARRAY prefix length snappy | write | 3.767× | 4.430× | 4.053× | 3.803× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 11.299× | 19.514× | 12.646× | 11.108× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 12.980× | 18.126× | 12.804× | 13.459× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 2.692× | 3.881× | 2.664× | 2.693× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 3.729× | 4.213× | 3.477× | 3.898× |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 3.910× | 5.598× | 4.346× | 4.126× |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 3.226× | 3.908× | 2.623× | 3.076× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 3.902× | 6.363× | 4.176× | 4.627× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 2.672× | 2.832× | 2.399× | 2.634× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 12.939× | 20.903× | 13.446× | 12.823× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 13.487× | 19.070× | 13.067× | 13.491× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 1.265× | 1.653× | 1.207× | 1.283× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 1.988× | 3.019× | 1.982× | 2.308× |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 4.008× | 5.350× | 4.030× | 4.195× |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 3.224× | 3.558× | 2.605× | 2.912× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 5.040× | 6.139× | 4.391× | 4.651× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 1.936× | 2.344× | 2.053× | 2.097× |

parquet-rt led in **126/128** pooled cells and in every round for **124/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 3.906× | 1.019× |
| read | reuse | 16/16 | 5.474× | 1.653× |
| read | both-tuned | 15/16 | 3.951× | 0.985× |
| read | glibc-only | 15/16 | 4.161× | 0.948× |
| read | all | 62/64 | 4.078× | 0.948× |
| write | default | 16/16 | 3.225× | 1.354× |
| write | reuse | 16/16 | 4.061× | 1.442× |
| write | both-tuned | 16/16 | 2.897× | 1.563× |
| write | glibc-only | 16/16 | 3.194× | 1.656× |
| write | all | 64/64 | 3.394× | 1.354× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY skewed plain none | read | 153.5 | 1663.0 |
| BYTE_ARRAY skewed plain none | write | 143.1 | 1189.8 |
| BYTE_ARRAY skewed plain snappy | read | 375.6 | 1711.2 |
| BYTE_ARRAY skewed plain snappy | write | 1388.0 | 2192.5 |
| BYTE_ARRAY skewed length none | read | 271.4 | 737.1 |
| BYTE_ARRAY skewed length none | write | 849.3 | 2103.4 |
| BYTE_ARRAY skewed length snappy | read | 536.2 | 902.1 |
| BYTE_ARRAY skewed length snappy | write | 1568.6 | 2123.2 |
| BYTE_ARRAY prefix plain none | read | 128.5 | 1290.5 |
| BYTE_ARRAY prefix plain none | write | 119.3 | 857.2 |
| BYTE_ARRAY prefix plain snappy | read | 746.2 | 1781.4 |
| BYTE_ARRAY prefix plain snappy | write | 881.5 | 2656.8 |
| BYTE_ARRAY prefix length none | read | 532.9 | 738.3 |
| BYTE_ARRAY prefix length none | write | 491.4 | 1768.0 |
| BYTE_ARRAY prefix length snappy | read | 1309.5 | 1334.4 |
| BYTE_ARRAY prefix length snappy | write | 1317.9 | 4965.3 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 56.9 | 642.8 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 34.7 | 450.7 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 337.3 | 908.1 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 255.8 | 953.9 |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 258.8 | 1011.9 |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 268.8 | 867.2 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 274.5 | 1071.2 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 345.7 | 923.7 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 56.0 | 725.1 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 36.1 | 486.5 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 769.3 | 973.3 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 695.0 | 1382.0 |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 248.5 | 996.0 |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 265.3 | 855.3 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 244.3 | 1231.3 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 431.4 | 835.4 |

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
| BYTE_ARRAY skewed plain snappy | write | default | 1.542× | 1.797× | 0.962× |
| BYTE_ARRAY prefix length snappy | read | default | 0.945× | 1.051× | 1.239× |
| BYTE_ARRAY prefix length snappy | read | both-tuned | 0.955× | 0.952× | 1.000× |
| BYTE_ARRAY prefix length snappy | read | glibc-only | 0.938× | 0.935× | 0.975× |
