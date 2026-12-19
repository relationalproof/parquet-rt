# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/27b4b45b5c93cea5113456cba7d3a3b41d3e76e5) · [Raw nanoseconds](../results/binary-mixed-repeat.csv) · [Reproduction](../perf/README.md)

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
| BYTE_ARRAY skewed plain none | read | 10.398× | 13.183× | 9.932× | 9.927× |
| BYTE_ARRAY skewed plain none | write | 7.097× | 9.658× | 5.613× | 7.332× |
| BYTE_ARRAY skewed plain snappy | read | 4.138× | 7.093× | 4.222× | 5.207× |
| BYTE_ARRAY skewed plain snappy | write | 1.377× | 1.810× | 1.593× | 2.119× |
| BYTE_ARRAY skewed length none | read | 1.767× | 2.441× | 1.898× | 1.738× |
| BYTE_ARRAY skewed length none | write | 2.577× | 3.237× | 2.805× | 3.222× |
| BYTE_ARRAY skewed length snappy | read | 1.858× | 3.105× | 1.810× | 1.755× |
| BYTE_ARRAY skewed length snappy | write | 1.297× | 1.786× | 1.502× | 1.532× |
| BYTE_ARRAY prefix plain none | read | 9.633× | 14.549× | 12.216× | 10.996× |
| BYTE_ARRAY prefix plain none | write | 7.156× | 6.355× | 6.987× | 7.464× |
| BYTE_ARRAY prefix plain snappy | read | 2.421× | 4.416× | 2.703× | 3.136× |
| BYTE_ARRAY prefix plain snappy | write | 4.058× | 3.769× | 4.387× | 3.241× |
| BYTE_ARRAY prefix length none | read | 1.441× | 2.044× | 1.495× | 1.442× |
| BYTE_ARRAY prefix length none | write | 3.546× | 4.284× | 3.678× | 3.626× |
| BYTE_ARRAY prefix length snappy | read | 0.919× | 1.521× | 0.921× | 0.947× |
| BYTE_ARRAY prefix length snappy | write | 3.570× | 3.787× | 3.928× | 4.096× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 12.512× | 20.100× | 12.272× | 11.593× |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 13.726× | 17.758× | 12.205× | 13.813× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 2.747× | 3.959× | 2.866× | 2.795× |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 3.633× | 4.078× | 3.484× | 3.607× |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 4.371× | 6.197× | 4.109× | 4.434× |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 3.005× | 4.041× | 2.889× | 3.160× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 6.707× | 6.018× | 3.843× | 4.105× |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 2.610× | 3.204× | 2.337× | 2.615× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 11.556× | 21.218× | 13.117× | 12.447× |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 13.921× | 19.621× | 13.210× | 13.816× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 1.219× | 1.614× | 1.197× | 1.184× |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 1.921× | 2.839× | 1.915× | 1.915× |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 4.117× | 5.633× | 3.843× | 4.413× |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 3.160× | 4.120× | 2.628× | 3.614× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 4.412× | 6.178× | 5.476× | 3.997× |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 2.012× | 2.279× | 1.747× | 1.943× |

parquet-rt led in **125/128** pooled cells and in every round for **124/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 15/16 | 4.128× | 0.919× |
| read | reuse | 16/16 | 5.825× | 1.521× |
| read | both-tuned | 15/16 | 3.843× | 0.921× |
| read | glibc-only | 15/16 | 4.051× | 0.947× |
| read | all | 61/64 | 4.113× | 0.919× |
| write | default | 16/16 | 3.353× | 1.297× |
| write | reuse | 16/16 | 3.914× | 1.786× |
| write | both-tuned | 16/16 | 3.187× | 1.502× |
| write | glibc-only | 16/16 | 3.424× | 1.532× |
| write | all | 64/64 | 3.558× | 1.297× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY skewed plain none | read | 137.9 | 1433.7 |
| BYTE_ARRAY skewed plain none | write | 148.2 | 1051.5 |
| BYTE_ARRAY skewed plain snappy | read | 408.2 | 1689.5 |
| BYTE_ARRAY skewed plain snappy | write | 1225.2 | 1686.9 |
| BYTE_ARRAY skewed length none | read | 461.8 | 815.8 |
| BYTE_ARRAY skewed length none | write | 853.0 | 2197.7 |
| BYTE_ARRAY skewed length snappy | read | 497.4 | 924.0 |
| BYTE_ARRAY skewed length snappy | write | 1702.0 | 2208.0 |
| BYTE_ARRAY prefix plain none | read | 127.9 | 1232.4 |
| BYTE_ARRAY prefix plain none | write | 119.8 | 857.1 |
| BYTE_ARRAY prefix plain snappy | read | 752.9 | 1823.1 |
| BYTE_ARRAY prefix plain snappy | write | 918.0 | 3725.2 |
| BYTE_ARRAY prefix length none | read | 509.7 | 734.6 |
| BYTE_ARRAY prefix length none | write | 507.7 | 1800.2 |
| BYTE_ARRAY prefix length snappy | read | 1265.7 | 1163.0 |
| BYTE_ARRAY prefix length snappy | write | 1253.0 | 4473.2 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | read | 54.0 | 675.6 |
| FIXED_LEN_BYTE_ARRAY skewed plain none | write | 35.0 | 479.9 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | read | 322.7 | 886.7 |
| FIXED_LEN_BYTE_ARRAY skewed plain snappy | write | 271.4 | 986.2 |
| FIXED_LEN_BYTE_ARRAY skewed split none | read | 242.0 | 1057.9 |
| FIXED_LEN_BYTE_ARRAY skewed split none | write | 277.1 | 832.5 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | read | 158.3 | 1061.9 |
| FIXED_LEN_BYTE_ARRAY skewed split snappy | write | 343.6 | 896.7 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | read | 58.2 | 673.0 |
| FIXED_LEN_BYTE_ARRAY prefix plain none | write | 35.3 | 492.0 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | read | 807.1 | 983.9 |
| FIXED_LEN_BYTE_ARRAY prefix plain snappy | write | 736.8 | 1415.4 |
| FIXED_LEN_BYTE_ARRAY prefix split none | read | 253.1 | 1042.2 |
| FIXED_LEN_BYTE_ARRAY prefix split none | write | 288.5 | 911.7 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | read | 305.9 | 1349.7 |
| FIXED_LEN_BYTE_ARRAY prefix split snappy | write | 447.1 | 899.3 |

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
| BYTE_ARRAY skewed length snappy | write | glibc-only | 1.803× | 0.923× | 1.308× |
| BYTE_ARRAY prefix length snappy | read | default | 0.770× | 1.203× | 0.883× |
| BYTE_ARRAY prefix length snappy | read | both-tuned | 0.934× | 0.918× | 0.883× |
| BYTE_ARRAY prefix length snappy | read | glibc-only | 0.954× | 1.320× | 1.103× |
