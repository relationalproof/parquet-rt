# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/b5cde996f4c3a181ca4b4029ae3f56e4e4c9998c) · [Raw nanoseconds](../results/binary-mixed-repeat.csv) · [Reproduction](../perf/README.md)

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
| BYTE_ARRAY skewed plain none | read | 9.838× | 12.297× | 9.957× | 10.058× |
| BYTE_ARRAY skewed plain none | write | 7.589× | 9.511× | 7.098× | 7.852× |
| BYTE_ARRAY skewed plain snappy | read | 4.336× | 6.147× | 4.329× | 4.105× |
| BYTE_ARRAY skewed plain snappy | write | 1.787× | 1.894× | 1.824× | 1.775× |
| BYTE_ARRAY skewed length none | read | 1.801× | 2.649× | 1.628× | 1.672× |
| BYTE_ARRAY skewed length none | write | 2.693× | 2.983× | 2.927× | 2.638× |
| BYTE_ARRAY skewed length snappy | read | 2.036× | 3.388× | 1.890× | 1.829× |
| BYTE_ARRAY skewed length snappy | write | 1.319× | 1.501× | 1.331× | 1.264× |
| BYTE_ARRAY prefix plain none | read | 10.419× | 13.264× | 10.208× | 11.089× |
| BYTE_ARRAY prefix plain none | write | 6.803× | 6.889× | 6.855× | 6.416× |
| BYTE_ARRAY prefix plain snappy | read | 2.424× | 3.377× | 2.534× | 2.546× |
| BYTE_ARRAY prefix plain snappy | write | 2.728× | 2.969× | 2.906× | 2.724× |
| BYTE_ARRAY prefix length none | read | 1.533× | 2.184× | 1.521× | 1.479× |
| BYTE_ARRAY prefix length none | write | 3.285× | 3.845× | 3.390× | 3.414× |
| BYTE_ARRAY prefix length snappy | read | 0.952× | 1.419× | 1.004× | 0.999× |
| BYTE_ARRAY prefix length snappy | write | 2.796× | 2.867× | 2.820× | 2.641× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 12.203× | 20.154× | 11.754× | 11.663× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 13.045× | 16.300× | 12.685× | 12.270× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 3.112× | 4.185× | 2.908× | 2.896× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 3.735× | 4.108× | 3.487× | 3.411× |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 4.124× | 5.447× | 4.144× | 4.048× |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 2.407× | 3.022× | 2.554× | 2.541× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 3.927× | 5.976× | 4.052× | 4.134× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 2.292× | 2.519× | 2.159× | 2.348× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 12.877× | 19.930× | 11.617× | 12.134× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 12.308× | 17.042× | 14.011× | 12.940× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 1.164× | 1.600× | 1.244× | 1.158× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 1.876× | 1.905× | 1.905× | 1.789× |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 3.869× | 5.496× | 4.031× | 4.471× |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 2.585× | 3.022× | 2.475× | 2.540× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 5.015× | 6.786× | 4.566× | 4.572× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 1.701× | 2.031× | 1.763× | 1.763× |

parquet-rt led in **126/128** pooled cells and in every round for **125/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 15/16 | 3.898× | 0.952× |
| read | reuse | 16/16 | 5.472× | 1.419× |
| read | both-tuned | 16/16 | 4.042× | 1.004× |
| read | glibc-only | 15/16 | 4.076× | 0.999× |
| read | all | 62/64 | 4.079× | 0.952× |
| write | default | 16/16 | 2.710× | 1.319× |
| write | reuse | 16/16 | 3.003× | 1.501× |
| write | both-tuned | 16/16 | 2.863× | 1.331× |
| write | glibc-only | 16/16 | 2.640× | 1.264× |
| write | all | 64/64 | 2.808× | 1.264× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY skewed plain none | read | 135.4 | 1331.6 |
| BYTE_ARRAY skewed plain none | write | 136.7 | 1037.1 |
| BYTE_ARRAY skewed plain snappy | read | 357.0 | 1548.2 |
| BYTE_ARRAY skewed plain snappy | write | 904.2 | 1615.4 |
| BYTE_ARRAY skewed length none | read | 412.8 | 743.5 |
| BYTE_ARRAY skewed length none | write | 693.7 | 1867.8 |
| BYTE_ARRAY skewed length snappy | read | 461.0 | 938.5 |
| BYTE_ARRAY skewed length snappy | write | 1525.1 | 2011.5 |
| BYTE_ARRAY prefix plain none | read | 122.4 | 1275.6 |
| BYTE_ARRAY prefix plain none | write | 114.1 | 776.2 |
| BYTE_ARRAY prefix plain snappy | read | 709.7 | 1720.5 |
| BYTE_ARRAY prefix plain snappy | write | 945.5 | 2579.4 |
| BYTE_ARRAY prefix length none | read | 472.0 | 723.6 |
| BYTE_ARRAY prefix length none | write | 525.0 | 1724.6 |
| BYTE_ARRAY prefix length snappy | read | 1237.0 | 1177.8 |
| BYTE_ARRAY prefix length snappy | write | 1248.6 | 3491.1 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 55.6 | 679.1 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 35.6 | 464.5 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 286.1 | 890.3 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 262.1 | 978.9 |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 248.3 | 1023.8 |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 340.4 | 819.4 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 265.5 | 1042.5 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 380.3 | 871.6 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 54.8 | 705.5 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 36.1 | 444.8 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 794.1 | 924.7 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 741.9 | 1391.4 |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 256.8 | 993.4 |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 327.8 | 847.5 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 248.1 | 1244.4 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 507.1 | 862.8 |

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
| BYTE_ARRAY prefix length snappy | read | default | 0.956× | 0.945× | 0.976× |
| BYTE_ARRAY prefix length snappy | read | both-tuned | 1.012× | 0.978× | 1.008× |
| BYTE_ARRAY prefix length snappy | read | glibc-only | 0.975× | 1.023× | 0.981× |
