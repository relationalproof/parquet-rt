# Nullable V2 floating-point I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/3ee2baa88ffdb0dcec25eb059e9c6be09323fa35) · [Raw nanoseconds](../results/nullable-floats.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. One optional column of 262,144 rows, 8,192 per V2 page and 20% null probability.
Both writers omit CRCs, statistics, dictionaries and indexes. Seed decoding is outside the timer.
Both readers use the same arrow-rs file. Random inputs preserve arbitrary bit patterns.
Periodic values cycle from −64 to 63.5 in steps of 0.5. The harness checks bitwise equality.
Ratios divide the arrow-rs median by the parquet-rt median across 3 processes
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| FLOAT random plain none | read | 1.650× | 2.030× | 1.797× | 1.691× |
| FLOAT random plain none | write | 26.222× | 22.927× | 17.173× | 18.445× |
| FLOAT random plain snappy | read | 1.531× | 1.910× | 1.395× | 2.540× |
| FLOAT random plain snappy | write | 18.165× | 19.983× | 16.951× | 16.221× |
| FLOAT random split none | read | 1.655× | 3.413× | 2.258× | 2.220× |
| FLOAT random split none | write | 10.465× | 15.501× | 12.555× | 12.622× |
| FLOAT random split snappy | read | 2.204× | 2.731× | 2.171× | 2.119× |
| FLOAT random split snappy | write | 13.256× | 13.681× | 14.351× | 11.813× |
| FLOAT periodic plain none | read | 1.645× | 2.072× | 1.734× | 1.705× |
| FLOAT periodic plain none | write | 31.728× | 34.096× | 19.993× | 18.277× |
| FLOAT periodic plain snappy | read | 1.904× | 2.134× | 1.834× | 1.797× |
| FLOAT periodic plain snappy | write | 14.628× | 15.655× | 14.354× | 23.723× |
| FLOAT periodic split none | read | 3.425× | 2.289× | 2.300× | 2.129× |
| FLOAT periodic split none | write | 13.784× | 13.881× | 13.166× | 13.410× |
| FLOAT periodic split snappy | read | 2.584× | 3.499× | 2.693× | 2.578× |
| FLOAT periodic split snappy | write | 9.733× | 10.177× | 9.615× | 9.600× |
| DOUBLE random plain none | read | 1.954× | 2.134× | 1.980× | 1.789× |
| DOUBLE random plain none | write | 14.298× | 17.979× | 14.514× | 13.902× |
| DOUBLE random plain snappy | read | 1.563× | 1.944× | 1.746× | 1.784× |
| DOUBLE random plain snappy | write | 12.432× | 18.161× | 14.998× | 14.008× |
| DOUBLE random split none | read | 1.374× | 1.471× | 1.558× | 1.277× |
| DOUBLE random split none | write | 6.156× | 6.108× | 5.402× | 4.363× |
| DOUBLE random split snappy | read | 1.127× | 1.416× | 1.338× | 1.366× |
| DOUBLE random split snappy | write | 6.902× | 5.741× | 6.797× | 6.432× |
| DOUBLE periodic plain none | read | 1.944× | 1.992× | 1.911× | 1.852× |
| DOUBLE periodic plain none | write | 13.549× | 18.865× | 10.816× | 10.706× |
| DOUBLE periodic plain snappy | read | 1.878× | 2.313× | 1.585× | 1.661× |
| DOUBLE periodic plain snappy | write | 7.429× | 7.110× | 6.531× | 7.144× |
| DOUBLE periodic split none | read | 1.485× | 1.663× | 1.388× | 1.003× |
| DOUBLE periodic split none | write | 6.266× | 5.240× | 5.157× | 5.679× |
| DOUBLE periodic split snappy | read | 2.383× | 2.803× | 1.931× | 2.215× |
| DOUBLE periodic split snappy | write | 4.076× | 4.997× | 4.222× | 5.987× |

parquet-rt led in **128/128** pooled cells and in every round for **127/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 1.766× | 1.127× |
| read | reuse | 16/16 | 2.103× | 1.416× |
| read | both-tuned | 16/16 | 1.816× | 1.338× |
| read | glibc-only | 16/16 | 1.793× | 1.003× |
| read | all | 64/64 | 1.907× | 1.003× |
| write | default | 16/16 | 12.844× | 4.076× |
| write | reuse | 16/16 | 14.691× | 4.997× |
| write | both-tuned | 16/16 | 12.861× | 4.222× |
| write | glibc-only | 16/16 | 12.217× | 4.363× |
| write | all | 64/64 | 13.211× | 4.076× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| FLOAT random plain none | read | 162.9 | 268.7 |
| FLOAT random plain none | write | 78.0 | 2044.4 |
| FLOAT random plain snappy | read | 178.9 | 273.9 |
| FLOAT random plain snappy | write | 77.5 | 1406.9 |
| FLOAT random split none | read | 212.7 | 352.0 |
| FLOAT random split none | write | 141.3 | 1478.8 |
| FLOAT random split snappy | read | 239.8 | 528.4 |
| FLOAT random split snappy | write | 132.6 | 1757.8 |
| FLOAT periodic plain none | read | 219.1 | 360.4 |
| FLOAT periodic plain none | write | 77.3 | 2451.6 |
| FLOAT periodic plain snappy | read | 212.7 | 405.0 |
| FLOAT periodic plain snappy | write | 101.5 | 1484.3 |
| FLOAT periodic split none | read | 152.7 | 523.2 |
| FLOAT periodic split none | write | 129.7 | 1788.0 |
| FLOAT periodic split snappy | read | 264.4 | 683.2 |
| FLOAT periodic split snappy | write | 172.2 | 1676.2 |
| DOUBLE random plain none | read | 175.7 | 343.2 |
| DOUBLE random plain none | write | 112.4 | 1606.8 |
| DOUBLE random plain snappy | read | 247.0 | 385.9 |
| DOUBLE random plain snappy | write | 123.8 | 1538.9 |
| DOUBLE random split none | read | 376.1 | 516.7 |
| DOUBLE random split none | write | 574.5 | 3536.5 |
| DOUBLE random split snappy | read | 403.7 | 454.8 |
| DOUBLE random split snappy | write | 541.5 | 3737.2 |
| DOUBLE periodic plain none | read | 194.2 | 377.6 |
| DOUBLE periodic plain none | write | 126.9 | 1718.8 |
| DOUBLE periodic plain snappy | read | 185.0 | 347.3 |
| DOUBLE periodic plain snappy | write | 169.8 | 1261.5 |
| DOUBLE periodic split none | read | 296.1 | 439.8 |
| DOUBLE periodic split none | write | 368.6 | 2309.8 |
| DOUBLE periodic split snappy | read | 355.3 | 846.8 |
| DOUBLE periodic split snappy | write | 501.9 | 2045.9 |

## File size and actual compression

| Input | parquet-rt bytes | arrow-rs bytes | parquet-rt compressed pages | arrow-rs compressed pages |
|---|---:|---:|---|---|
| FLOAT random plain none | 871,764 | 878,261 | 0 | 0 |
| FLOAT random plain snappy | 871,764 | 878,453 | 0 | 32 |
| FLOAT random split none | 871,764 | 878,261 | 0 | 0 |
| FLOAT random split snappy | 871,764 | 878,453 | 0 | 32 |
| FLOAT periodic plain none | 871,764 | 878,261 | 0 | 0 |
| FLOAT periodic plain snappy | 105,010 | 111,450 | 32 | 32 |
| FLOAT periodic split none | 871,764 | 878,261 | 0 | 0 |
| FLOAT periodic split snappy | 82,561 | 88,933 | 32 | 32 |
| DOUBLE random plain none | 1,709,575 | 1,716,073 | 0 | 0 |
| DOUBLE random plain snappy | 1,709,575 | 1,716,265 | 0 | 32 |
| DOUBLE random split none | 1,709,575 | 1,716,073 | 0 | 0 |
| DOUBLE random split snappy | 1,709,575 | 1,716,265 | 0 | 32 |
| DOUBLE periodic plain none | 1,709,575 | 1,716,073 | 0 | 0 |
| DOUBLE periodic plain snappy | 141,099 | 147,327 | 32 | 32 |
| DOUBLE periodic split none | 1,709,575 | 1,716,073 | 0 | 0 |
| DOUBLE periodic split snappy | 121,869 | 128,163 | 32 | 32 |

## Ties or losses in any round or overall

| Input | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| DOUBLE periodic split none | read | glibc-only | 0.899× | 1.026× | 1.664× |
