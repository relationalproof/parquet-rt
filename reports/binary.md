# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/c11c1379ba9f95c42d59d4c2c076fcb1f894f55b) · [Raw nanoseconds](../results/binary.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. One optional column of 65,536 rows, 8,192 per V2 page and 20% null probability.
Both writers omit CRCs, statistics, dictionaries and indexes. Seed decoding is outside the timer.
Both readers use the same arrow-rs file. BYTE_ARRAY lengths cycle through 0 to 31 bytes.
FIXED_LEN_BYTE_ARRAY values have 16 bytes. Periodic inputs repeat 256 random values.
Readers return native results. parquet-rt owns dense bytes with length prefixes for variable values
and byte levels. arrow-rs returns typed byte arrays and i16 levels. Conversion for checks is untimed.
Ratios divide the arrow-rs median by the parquet-rt median across 3 processes
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| BYTE_ARRAY random plain none | read | 10.383× | 14.223× | 10.400× | 10.234× |
| BYTE_ARRAY random plain none | write | 5.313× | 5.429× | 5.129× | 5.243× |
| BYTE_ARRAY random plain snappy | read | 2.650× | 3.164× | 2.692× | 2.624× |
| BYTE_ARRAY random plain snappy | write | 1.656× | 2.225× | 2.965× | 1.733× |
| BYTE_ARRAY random length none | read | 1.788× | 4.341× | 1.763× | 1.782× |
| BYTE_ARRAY random length none | write | 4.555× | 5.169× | 4.522× | 6.792× |
| BYTE_ARRAY random length snappy | read | 1.784× | 2.678× | 1.982× | 2.381× |
| BYTE_ARRAY random length snappy | write | 2.626× | 2.780× | 2.225× | 2.406× |
| BYTE_ARRAY periodic plain none | read | 10.916× | 14.775× | 10.425× | 12.343× |
| BYTE_ARRAY periodic plain none | write | 5.852× | 5.937× | 5.516× | 6.131× |
| BYTE_ARRAY periodic plain snappy | read | 8.675× | 10.710× | 8.521× | 8.648× |
| BYTE_ARRAY periodic plain snappy | write | 2.547× | 2.632× | 2.486× | 2.438× |
| BYTE_ARRAY periodic length none | read | 1.670× | 2.573× | 1.825× | 1.716× |
| BYTE_ARRAY periodic length none | write | 4.334× | 4.637× | 4.200× | 4.400× |
| BYTE_ARRAY periodic length snappy | read | 2.972× | 2.798× | 1.873× | 1.780× |
| BYTE_ARRAY periodic length snappy | write | 4.436× | 4.638× | 4.092× | 4.204× |
| FIXED_LEN_BYTE_ARRAY random plain none | read | 12.145× | 19.426× | 11.733× | 11.156× |
| FIXED_LEN_BYTE_ARRAY random plain none | write | 12.589× | 18.390× | 11.999× | 11.925× |
| FIXED_LEN_BYTE_ARRAY random plain snappy | read | 9.804× | 17.776× | 11.502× | 10.016× |
| FIXED_LEN_BYTE_ARRAY random plain snappy | write | 1.441× | 1.849× | 1.625× | 1.530× |
| FIXED_LEN_BYTE_ARRAY random split none | read | 4.657× | 6.571× | 4.694× | 4.731× |
| FIXED_LEN_BYTE_ARRAY random split none | write | 2.233× | 3.791× | 1.593× | 3.175× |
| FIXED_LEN_BYTE_ARRAY random split snappy | read | 4.880× | 6.162× | 4.026× | 6.164× |
| FIXED_LEN_BYTE_ARRAY random split snappy | write | 1.442× | 1.577× | 0.984× | 1.345× |
| FIXED_LEN_BYTE_ARRAY periodic plain none | read | 12.218× | 19.123× | 16.991× | 11.953× |
| FIXED_LEN_BYTE_ARRAY periodic plain none | write | 12.997× | 18.751× | 9.139× | 12.292× |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | read | 10.101× | 15.236× | 10.072× | 11.053× |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | write | 9.955× | 12.684× | 10.009× | 9.720× |
| FIXED_LEN_BYTE_ARRAY periodic split none | read | 4.499× | 5.852× | 4.373× | 4.187× |
| FIXED_LEN_BYTE_ARRAY periodic split none | write | 2.795× | 3.577× | 1.565× | 2.726× |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | read | 3.975× | 5.848× | 4.319× | 4.140× |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | write | 2.045× | 2.485× | 1.690× | 2.257× |

parquet-rt led in **127/128** pooled cells and in every round for **127/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 4.768× | 1.670× |
| read | reuse | 16/16 | 6.367× | 2.573× |
| read | both-tuned | 16/16 | 4.533× | 1.763× |
| read | glibc-only | 16/16 | 5.448× | 1.716× |
| read | all | 64/64 | 5.850× | 1.670× |
| write | default | 16/16 | 3.565× | 1.441× |
| write | reuse | 16/16 | 4.214× | 1.577× |
| write | both-tuned | 15/16 | 3.529× | 0.984× |
| write | glibc-only | 16/16 | 3.689× | 1.345× |
| write | all | 63/64 | 3.941× | 0.984× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY random plain none | read | 124.3 | 1290.8 |
| BYTE_ARRAY random plain none | write | 103.8 | 551.2 |
| BYTE_ARRAY random plain snappy | read | 607.9 | 1610.7 |
| BYTE_ARRAY random plain snappy | write | 1039.8 | 1722.1 |
| BYTE_ARRAY random length none | read | 404.0 | 722.3 |
| BYTE_ARRAY random length none | write | 344.3 | 1568.3 |
| BYTE_ARRAY random length snappy | read | 425.9 | 760.0 |
| BYTE_ARRAY random length snappy | write | 690.9 | 1813.9 |
| BYTE_ARRAY periodic plain none | read | 121.5 | 1326.7 |
| BYTE_ARRAY periodic plain none | write | 105.2 | 615.9 |
| BYTE_ARRAY periodic plain snappy | read | 159.9 | 1387.0 |
| BYTE_ARRAY periodic plain snappy | write | 269.1 | 685.3 |
| BYTE_ARRAY periodic length none | read | 427.3 | 713.3 |
| BYTE_ARRAY periodic length none | write | 344.7 | 1493.7 |
| BYTE_ARRAY periodic length snappy | read | 247.5 | 735.4 |
| BYTE_ARRAY periodic length snappy | write | 361.2 | 1602.3 |
| FIXED_LEN_BYTE_ARRAY random plain none | read | 53.3 | 647.7 |
| FIXED_LEN_BYTE_ARRAY random plain none | write | 36.5 | 459.2 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | read | 69.5 | 681.7 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | write | 304.3 | 438.5 |
| FIXED_LEN_BYTE_ARRAY random split none | read | 249.2 | 1160.5 |
| FIXED_LEN_BYTE_ARRAY random split none | write | 349.5 | 780.3 |
| FIXED_LEN_BYTE_ARRAY random split snappy | read | 212.4 | 1036.4 |
| FIXED_LEN_BYTE_ARRAY random split snappy | write | 679.5 | 979.6 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | read | 59.4 | 725.3 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | write | 36.4 | 472.9 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | read | 73.1 | 738.1 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | write | 55.7 | 554.4 |
| FIXED_LEN_BYTE_ARRAY periodic split none | read | 240.4 | 1081.5 |
| FIXED_LEN_BYTE_ARRAY periodic split none | write | 317.8 | 888.3 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | read | 249.6 | 992.1 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | write | 429.8 | 878.8 |

## File size and actual compression

| Input | parquet-rt bytes | arrow-rs bytes | parquet-rt compressed pages | arrow-rs compressed pages |
|---|---:|---:|---|---|
| BYTE_ARRAY random plain none | 1,025,120 | 1,026,781 | 0 | 0 |
| BYTE_ARRAY random plain snappy | 971,666 | 979,584 | 8 | 8 |
| BYTE_ARRAY random length none | 857,828 | 859,489 | 0 | 0 |
| BYTE_ARRAY random length snappy | 818,809 | 820,480 | 8 | 8 |
| BYTE_ARRAY periodic plain none | 1,025,120 | 1,026,781 | 0 | 0 |
| BYTE_ARRAY periodic plain snappy | 93,029 | 132,450 | 8 | 8 |
| BYTE_ARRAY periodic length none | 857,828 | 859,489 | 0 | 0 |
| BYTE_ARRAY periodic length snappy | 79,046 | 111,947 | 8 | 8 |
| FIXED_LEN_BYTE_ARRAY random plain none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | 842,742 | 844,475 | 0 | 8 |
| FIXED_LEN_BYTE_ARRAY random split none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY random split snappy | 842,742 | 844,475 | 0 | 8 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | 79,053 | 174,636 | 8 | 8 |
| FIXED_LEN_BYTE_ARRAY periodic split none | 842,742 | 844,403 | 0 | 0 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | 79,786 | 83,350 | 8 | 8 |

## Ties or losses in any round or overall

| Input | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| FIXED_LEN_BYTE_ARRAY random split snappy | write | both-tuned | 0.966× | 1.002× | 0.992× |
