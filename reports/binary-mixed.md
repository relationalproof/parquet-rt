# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/89bc76e177afdbb86a876768982eb2229b6b6e0c) · [Raw nanoseconds](../results/binary-mixed.csv) · [Reproduction](../perf/README.md)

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
| BYTE_ARRAY skewed plain none | read | 9.606× | 13.199× | 9.735× | 11.222× |
| BYTE_ARRAY skewed plain none | write | 7.208× | 8.992× | 7.006× | 7.217× |
| BYTE_ARRAY skewed plain snappy | read | 3.817× | 4.855× | 3.799× | 3.792× |
| BYTE_ARRAY skewed plain snappy | write | 0.436× | 0.463× | 0.393× | 0.451× |
| BYTE_ARRAY skewed length none | read | 1.087× | 1.772× | 1.144× | 1.208× |
| BYTE_ARRAY skewed length none | write | 2.674× | 2.924× | 2.753× | 3.028× |
| BYTE_ARRAY skewed length snappy | read | 1.331× | 2.181× | 1.316× | 1.254× |
| BYTE_ARRAY skewed length snappy | write | 1.324× | 1.365× | 1.320× | 1.314× |
| BYTE_ARRAY prefix plain none | read | 10.674× | 13.900× | 11.007× | 10.048× |
| BYTE_ARRAY prefix plain none | write | 6.675× | 7.277× | 6.413× | 5.972× |
| BYTE_ARRAY prefix plain snappy | read | 1.795× | 2.414× | 1.765× | 1.930× |
| BYTE_ARRAY prefix plain snappy | write | 0.604× | 0.737× | 0.741× | 0.600× |
| BYTE_ARRAY prefix length none | read | 1.351× | 1.908× | 1.384× | 1.349× |
| BYTE_ARRAY prefix length none | write | 3.467× | 3.462× | 3.737× | 3.398× |
| BYTE_ARRAY prefix length snappy | read | 0.728× | 1.189× | 0.742× | 0.748× |
| BYTE_ARRAY prefix length snappy | write | 0.800× | 0.822× | 0.769× | 0.732× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 12.253× | 20.324× | 12.341× | 11.298× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 13.981× | 19.473× | 12.893× | 12.162× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 2.022× | 2.619× | 1.826× | 1.926× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 0.650× | 0.694× | 0.705× | 0.665× |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 4.028× | 5.825× | 4.022× | 4.162× |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 2.436× | 2.885× | 1.887× | 2.510× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 3.618× | 5.543× | 4.268× | 5.220× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 2.175× | 2.645× | 1.670× | 2.958× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 11.542× | 25.967× | 13.373× | 14.344× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 13.419× | 18.201× | 13.419× | 10.534× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 1.080× | 1.346× | 1.005× | 1.175× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 0.564× | 0.427× | 0.466× | 0.554× |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 5.397× | 6.029× | 3.547× | 4.907× |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 2.453× | 3.067× | 2.114× | 2.679× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 4.164× | 5.391× | 5.891× | 6.117× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 1.341× | 2.087× | 1.819× | 2.046× |

parquet-rt led in **105/128** pooled cells and in every round for **104/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 15/16 | 3.718× | 0.728× |
| read | reuse | 16/16 | 5.123× | 1.189× |
| read | both-tuned | 15/16 | 3.673× | 0.742× |
| read | glibc-only | 15/16 | 3.977× | 0.748× |
| read | all | 61/64 | 3.808× | 0.728× |
| write | default | 11/16 | 2.306× | 0.436× |
| write | reuse | 11/16 | 2.765× | 0.427× |
| write | both-tuned | 11/16 | 1.853× | 0.393× |
| write | glibc-only | 11/16 | 2.595× | 0.451× |
| write | all | 44/64 | 2.306× | 0.393× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY skewed plain none | read | 136.9 | 1315.0 |
| BYTE_ARRAY skewed plain none | write | 132.4 | 954.3 |
| BYTE_ARRAY skewed plain snappy | read | 390.6 | 1490.9 |
| BYTE_ARRAY skewed plain snappy | write | 3557.0 | 1552.5 |
| BYTE_ARRAY skewed length none | read | 545.7 | 593.4 |
| BYTE_ARRAY skewed length none | write | 686.1 | 1834.9 |
| BYTE_ARRAY skewed length snappy | read | 630.0 | 838.6 |
| BYTE_ARRAY skewed length snappy | write | 1399.9 | 1853.4 |
| BYTE_ARRAY prefix plain none | read | 122.3 | 1304.9 |
| BYTE_ARRAY prefix plain none | write | 113.7 | 758.7 |
| BYTE_ARRAY prefix plain snappy | read | 971.2 | 1743.1 |
| BYTE_ARRAY prefix plain snappy | write | 4062.3 | 2451.9 |
| BYTE_ARRAY prefix length none | read | 572.5 | 773.6 |
| BYTE_ARRAY prefix length none | write | 497.9 | 1726.1 |
| BYTE_ARRAY prefix length snappy | read | 1636.5 | 1191.0 |
| BYTE_ARRAY prefix length snappy | write | 4537.4 | 3631.8 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 57.6 | 705.5 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 35.5 | 496.8 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 409.1 | 827.1 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 1371.2 | 891.0 |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 234.4 | 944.2 |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 336.1 | 818.5 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 252.0 | 911.7 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 370.0 | 805.0 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 52.6 | 606.7 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 35.7 | 478.8 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 858.5 | 927.0 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 2260.9 | 1276.2 |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 157.0 | 847.3 |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 340.4 | 835.1 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 237.3 | 988.1 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 474.1 | 635.7 |

## File size and actual compression

| Input | parquet-rt bytes | arrow-rs bytes | parquet-rt compressed pages | arrow-rs compressed pages |
|---|---:|---:|---|---|
| BYTE_ARRAY skewed plain none | 1,693,074 | 1,694,736 | 0 | 0 |
| BYTE_ARRAY skewed plain snappy | 1,652,935 | 1,678,687 | 8 | 8 |
| BYTE_ARRAY skewed length none | 1,549,713 | 1,551,375 | 0 | 0 |
| BYTE_ARRAY skewed length snappy | 1,549,702 | 1,551,482 | 1 | 8 |
| BYTE_ARRAY prefix plain none | 1,439,444 | 1,441,106 | 0 | 0 |
| BYTE_ARRAY prefix plain snappy | 1,019,870 | 1,019,144 | 8 | 8 |
| BYTE_ARRAY prefix length none | 1,272,224 | 1,273,886 | 0 | 0 |
| BYTE_ARRAY prefix length snappy | 996,814 | 997,725 | 8 | 8 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | 240,535 | 243,646 | 8 | 8 |
| FIXED_LEN_BYTE_ARRAY skewed split none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | 842,742 | 844,475 | 0 | 8 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | 563,615 | 563,774 | 8 | 8 |
| FIXED_LEN_BYTE_ARRAY prefix split none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | 445,458 | 447,127 | 8 | 8 |

## Ties or losses in any round or overall

| Input | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| BYTE_ARRAY skewed plain snappy | write | default | 0.439× | 0.452× | 0.453× |
| BYTE_ARRAY skewed plain snappy | write | reuse | 0.463× | 0.466× | 0.446× |
| BYTE_ARRAY skewed plain snappy | write | both-tuned | 0.367× | 0.405× | 0.397× |
| BYTE_ARRAY skewed plain snappy | write | glibc-only | 0.460× | 0.403× | 0.451× |
| BYTE_ARRAY prefix plain snappy | write | default | 0.627× | 0.630× | 0.563× |
| BYTE_ARRAY prefix plain snappy | write | reuse | 0.612× | 0.927× | 0.808× |
| BYTE_ARRAY prefix plain snappy | write | both-tuned | 0.766× | 0.778× | 0.728× |
| BYTE_ARRAY prefix plain snappy | write | glibc-only | 0.662× | 0.609× | 0.530× |
| BYTE_ARRAY prefix length snappy | read | default | 0.715× | 0.732× | 0.751× |
| BYTE_ARRAY prefix length snappy | read | both-tuned | 0.681× | 0.809× | 0.752× |
| BYTE_ARRAY prefix length snappy | read | glibc-only | 0.746× | 0.725× | 0.763× |
| BYTE_ARRAY prefix length snappy | write | default | 0.796× | 0.714× | 0.788× |
| BYTE_ARRAY prefix length snappy | write | reuse | 0.869× | 0.826× | 0.790× |
| BYTE_ARRAY prefix length snappy | write | both-tuned | 0.574× | 0.840× | 0.799× |
| BYTE_ARRAY prefix length snappy | write | glibc-only | 0.783× | 0.798× | 0.728× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | default | 0.631× | 0.649× | 0.665× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | reuse | 0.713× | 0.627× | 0.740× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | both-tuned | 0.692× | 0.708× | 0.715× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | glibc-only | 0.651× | 0.656× | 0.684× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | both-tuned | 1.208× | 0.930× | 1.000× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | default | 0.527× | 0.622× | 0.451× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | reuse | 0.410× | 0.412× | 0.499× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | both-tuned | 0.456× | 0.464× | 0.496× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | glibc-only | 0.562× | 0.580× | 0.465× |
