# Physical V2 floating-point I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/ea9bbd1446c31b7dece3dc37fcaf2ce058395cdf) · [Raw nanoseconds](../results/floats.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. One required column of 262,144 values in one V2 data page.
Both writers omit CRCs, statistics, dictionaries and indexes. Seed decoding is outside the timer.
Both readers use the same arrow-rs file. Random inputs preserve arbitrary bit patterns.
Periodic values cycle from −64 to 63.5 in steps of 0.5. The harness checks bitwise equality.
Ratios divide the arrow-rs median by the parquet-rt median across 3 processes
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| FLOAT random plain none | read | 1.534× | 1.565× | 1.655× | 1.628× |
| FLOAT random plain none | write | 18.937× | 3.102× | 3.290× | 3.260× |
| FLOAT random plain snappy | read | 1.566× | 1.522× | 1.516× | 1.566× |
| FLOAT random plain snappy | write | 5.141× | 5.087× | 5.564× | 5.243× |
| FLOAT random split none | read | 3.552× | 3.906× | 3.658× | 3.868× |
| FLOAT random split none | write | 6.870× | 3.505× | 3.328× | 4.074× |
| FLOAT random split snappy | read | 3.441× | 3.427× | 4.007× | 3.562× |
| FLOAT random split snappy | write | 3.718× | 3.960× | 3.845× | 3.991× |
| FLOAT periodic plain none | read | 1.549× | 1.504× | 1.562× | 1.411× |
| FLOAT periodic plain none | write | 20.352× | 3.174× | 3.385× | 3.403× |
| FLOAT periodic plain snappy | read | 7.029× | 2.082× | 2.108× | 2.040× |
| FLOAT periodic plain snappy | write | 2.002× | 2.113× | 2.038× | 1.934× |
| FLOAT periodic split none | read | 3.522× | 3.744× | 3.752× | 3.436× |
| FLOAT periodic split none | write | 7.078× | 3.261× | 3.412× | 3.384× |
| FLOAT periodic split snappy | read | 7.489× | 4.981× | 5.138× | 4.902× |
| FLOAT periodic split snappy | write | 3.470× | 3.517× | 3.444× | 3.323× |
| DOUBLE random plain none | read | 1.469× | 1.531× | 1.457× | 1.498× |
| DOUBLE random plain none | write | 23.823× | 3.266× | 3.206× | 3.116× |
| DOUBLE random plain snappy | read | 1.439× | 1.598× | 1.449× | 1.546× |
| DOUBLE random plain snappy | write | 4.988× | 5.279× | 6.025× | 5.349× |
| DOUBLE random split none | read | 1.164× | 1.101× | 1.117× | 1.168× |
| DOUBLE random split none | write | 3.684× | 1.665× | 1.632× | 1.700× |
| DOUBLE random split snappy | read | 1.144× | 1.143× | 1.173× | 1.098× |
| DOUBLE random split snappy | write | 1.755× | 1.823× | 1.765× | 1.801× |
| DOUBLE periodic plain none | read | 1.526× | 1.529× | 1.544× | 1.556× |
| DOUBLE periodic plain none | write | 23.816× | 3.057× | 3.206× | 3.060× |
| DOUBLE periodic plain snappy | read | 4.667× | 1.521× | 1.513× | 1.493× |
| DOUBLE periodic plain snappy | write | 2.405× | 2.297× | 2.469× | 2.548× |
| DOUBLE periodic split none | read | 1.183× | 1.115× | 1.125× | 1.136× |
| DOUBLE periodic split none | write | 3.681× | 1.758× | 1.572× | 1.568× |
| DOUBLE periodic split snappy | read | 5.447× | 3.044× | 2.966× | 3.009× |
| DOUBLE periodic split snappy | write | 1.650× | 1.784× | 1.725× | 1.597× |

parquet-rt led in **128/128** pooled cells and in every round for **128/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 1.557× | 1.144× |
| read | reuse | 16/16 | 1.548× | 1.101× |
| read | both-tuned | 16/16 | 1.553× | 1.117× |
| read | glibc-only | 16/16 | 1.561× | 1.098× |
| read | all | 64/64 | 1.559× | 1.098× |
| write | default | 16/16 | 4.353× | 1.650× |
| write | reuse | 16/16 | 3.138× | 1.665× |
| write | both-tuned | 16/16 | 3.248× | 1.572× |
| write | glibc-only | 16/16 | 3.188× | 1.568× |
| write | all | 64/64 | 3.278× | 1.568× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| FLOAT random plain none | read | 17.5 | 26.9 |
| FLOAT random plain none | write | 17.5 | 331.3 |
| FLOAT random plain snappy | read | 18.3 | 28.7 |
| FLOAT random plain snappy | write | 18.4 | 94.4 |
| FLOAT random split none | read | 67.8 | 240.9 |
| FLOAT random split none | write | 94.9 | 651.9 |
| FLOAT random split snappy | read | 64.6 | 222.2 |
| FLOAT random split snappy | write | 94.6 | 351.5 |
| FLOAT periodic plain none | read | 18.5 | 28.6 |
| FLOAT periodic plain none | write | 18.0 | 367.0 |
| FLOAT periodic plain snappy | read | 47.3 | 332.4 |
| FLOAT periodic plain snappy | write | 46.3 | 92.6 |
| FLOAT periodic split none | read | 65.2 | 229.7 |
| FLOAT periodic split none | write | 97.2 | 687.8 |
| FLOAT periodic split snappy | read | 96.2 | 720.4 |
| FLOAT periodic split snappy | write | 109.6 | 380.3 |
| DOUBLE random plain none | read | 38.9 | 57.2 |
| DOUBLE random plain none | write | 36.2 | 862.8 |
| DOUBLE random plain snappy | read | 38.5 | 55.4 |
| DOUBLE random plain snappy | write | 39.6 | 197.5 |
| DOUBLE random split none | read | 166.0 | 193.3 |
| DOUBLE random split none | write | 475.9 | 1753.3 |
| DOUBLE random split snappy | read | 167.3 | 191.5 |
| DOUBLE random split snappy | write | 525.2 | 921.8 |
| DOUBLE periodic plain none | read | 39.4 | 60.2 |
| DOUBLE periodic plain none | write | 37.7 | 897.7 |
| DOUBLE periodic plain snappy | read | 167.2 | 780.2 |
| DOUBLE periodic plain snappy | write | 107.6 | 258.7 |
| DOUBLE periodic split none | read | 165.1 | 195.2 |
| DOUBLE periodic split none | write | 479.7 | 1765.9 |
| DOUBLE periodic split snappy | read | 248.3 | 1352.7 |
| DOUBLE periodic split snappy | write | 495.3 | 817.4 |

## File size and actual compression

| Input | parquet-rt bytes | arrow-rs bytes | parquet-rt compressed | arrow-rs compressed |
|---|---:|---:|---|---|
| FLOAT random plain none | 1,048,711 | 1,048,744 | False | False |
| FLOAT random plain snappy | 1,048,711 | 1,048,744 | False | False |
| FLOAT random split none | 1,048,711 | 1,048,744 | False | False |
| FLOAT random split snappy | 1,048,711 | 1,048,744 | False | False |
| FLOAT periodic plain none | 1,048,711 | 1,048,744 | False | False |
| FLOAT periodic plain snappy | 50,279 | 65,096 | True | True |
| FLOAT periodic split none | 1,048,711 | 1,048,744 | False | False |
| FLOAT periodic split snappy | 49,573 | 50,440 | True | True |
| DOUBLE random plain none | 2,097,287 | 2,097,320 | False | False |
| DOUBLE random plain snappy | 2,097,287 | 2,097,320 | False | False |
| DOUBLE random split none | 2,097,287 | 2,097,320 | False | False |
| DOUBLE random split snappy | 2,097,287 | 2,097,320 | False | False |
| DOUBLE periodic plain none | 2,097,287 | 2,097,320 | False | False |
| DOUBLE periodic plain snappy | 99,323 | 126,569 | True | True |
| DOUBLE periodic split none | 2,097,287 | 2,097,320 | False | False |
| DOUBLE periodic split snappy | 98,735 | 99,525 | True | True |
