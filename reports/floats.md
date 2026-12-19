# Physical V2 floating-point I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/3fedbc9bb16303371818a55ff9663338df5854b4) · [Raw nanoseconds](../results/floats.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. One required column of 262,144 values in one V2 data page.
Both writers omit CRCs, statistics, dictionaries and indexes. Seed decoding is outside the timer.
Both readers use the same arrow-rs file. Random inputs preserve arbitrary bit patterns.
Periodic values cycle from −64 to 63.5 in steps of 0.5. The harness checks bitwise equality.
Ratios divide the arrow-rs median by the parquet-rt median across 3 processes
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| FLOAT random plain none | read | 1.540× | 1.567× | 1.596× | 1.505× |
| FLOAT random plain none | write | 18.593× | 3.284× | 3.316× | 3.405× |
| FLOAT random plain snappy | read | 1.627× | 1.569× | 1.520× | 1.538× |
| FLOAT random plain snappy | write | 5.238× | 5.484× | 5.320× | 5.268× |
| FLOAT random split none | read | 1.273× | 1.248× | 1.242× | 1.397× |
| FLOAT random split none | write | 1.163× | 0.552× | 0.822× | 0.550× |
| FLOAT random split snappy | read | 1.318× | 1.270× | 1.251× | 1.329× |
| FLOAT random split snappy | write | 0.616× | 0.579× | 0.945× | 0.648× |
| FLOAT periodic plain none | read | 1.539× | 1.494× | 1.542× | 1.565× |
| FLOAT periodic plain none | write | 18.101× | 3.177× | 3.343× | 3.193× |
| FLOAT periodic plain snappy | read | 6.964× | 2.146× | 2.140× | 1.997× |
| FLOAT periodic plain snappy | write | 1.925× | 2.103× | 2.034× | 2.104× |
| FLOAT periodic split none | read | 1.281× | 1.464× | 1.422× | 1.236× |
| FLOAT periodic split none | write | 1.119× | 0.566× | 0.869× | 0.557× |
| FLOAT periodic split snappy | read | 3.321× | 2.185× | 2.166× | 2.211× |
| FLOAT periodic split snappy | write | 0.587× | 0.582× | 0.931× | 0.586× |
| DOUBLE random plain none | read | 1.477× | 1.509× | 1.421× | 1.377× |
| DOUBLE random plain none | write | 22.573× | 3.110× | 3.101× | 3.019× |
| DOUBLE random plain snappy | read | 1.466× | 1.517× | 1.565× | 1.590× |
| DOUBLE random plain snappy | write | 5.408× | 5.328× | 4.923× | 5.155× |
| DOUBLE random split none | read | 0.334× | 0.327× | 0.299× | 0.300× |
| DOUBLE random split none | write | 2.362× | 1.074× | 0.657× | 1.033× |
| DOUBLE random split snappy | read | 0.309× | 0.337× | 0.282× | 0.307× |
| DOUBLE random split snappy | write | 1.221× | 1.165× | 0.712× | 1.179× |
| DOUBLE periodic plain none | read | 1.573× | 1.547× | 1.596× | 1.538× |
| DOUBLE periodic plain none | write | 23.329× | 3.263× | 2.995× | 3.127× |
| DOUBLE periodic plain snappy | read | 4.890× | 1.609× | 1.484× | 1.510× |
| DOUBLE periodic plain snappy | write | 2.774× | 2.418× | 2.548× | 2.467× |
| DOUBLE periodic split none | read | 0.325× | 0.324× | 0.273× | 0.306× |
| DOUBLE periodic split none | write | 2.122× | 1.075× | 0.663× | 1.069× |
| DOUBLE periodic split snappy | read | 1.975× | 0.890× | 1.075× | 1.078× |
| DOUBLE periodic split snappy | write | 1.068× | 1.053× | 0.704× | 1.104× |

parquet-rt led in **97/128** pooled cells and in every round for **93/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 13/16 | 1.508× | 0.309× |
| read | reuse | 12/16 | 1.502× | 0.324× |
| read | both-tuned | 13/16 | 1.453× | 0.273× |
| read | glibc-only | 13/16 | 1.451× | 0.300× |
| read | all | 51/64 | 1.489× | 0.273× |
| write | default | 14/16 | 2.242× | 0.587× |
| write | reuse | 12/16 | 1.634× | 0.552× |
| write | both-tuned | 8/16 | 1.489× | 0.657× |
| write | glibc-only | 12/16 | 1.641× | 0.550× |
| write | all | 46/64 | 2.069× | 0.550× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| FLOAT random plain none | read | 18.1 | 27.9 |
| FLOAT random plain none | write | 18.1 | 336.2 |
| FLOAT random plain snappy | read | 17.7 | 28.7 |
| FLOAT random plain snappy | write | 17.9 | 93.9 |
| FLOAT random split none | read | 184.5 | 234.9 |
| FLOAT random split none | write | 603.1 | 701.3 |
| FLOAT random split snappy | read | 174.2 | 229.6 |
| FLOAT random split snappy | write | 582.6 | 358.7 |
| FLOAT periodic plain none | read | 18.4 | 28.3 |
| FLOAT periodic plain none | write | 18.4 | 333.4 |
| FLOAT periodic plain snappy | read | 46.5 | 324.1 |
| FLOAT periodic plain snappy | write | 43.6 | 83.8 |
| FLOAT periodic split none | read | 179.1 | 229.5 |
| FLOAT periodic split none | write | 604.5 | 676.5 |
| FLOAT periodic split snappy | read | 212.7 | 706.6 |
| FLOAT periodic split snappy | write | 618.7 | 363.3 |
| DOUBLE random plain none | read | 39.6 | 58.4 |
| DOUBLE random plain none | write | 39.3 | 887.4 |
| DOUBLE random plain snappy | read | 40.3 | 59.1 |
| DOUBLE random plain snappy | write | 38.1 | 206.1 |
| DOUBLE random split none | read | 538.9 | 180.0 |
| DOUBLE random split none | write | 768.8 | 1815.6 |
| DOUBLE random split snappy | read | 604.3 | 186.5 |
| DOUBLE random split snappy | write | 733.8 | 896.0 |
| DOUBLE periodic plain none | read | 38.2 | 60.2 |
| DOUBLE periodic plain none | write | 38.6 | 901.1 |
| DOUBLE periodic plain snappy | read | 156.1 | 763.1 |
| DOUBLE periodic plain snappy | write | 110.8 | 307.3 |
| DOUBLE periodic split none | read | 570.2 | 185.4 |
| DOUBLE periodic split none | write | 738.4 | 1567.0 |
| DOUBLE periodic split snappy | read | 679.7 | 1342.1 |
| DOUBLE periodic split snappy | write | 744.3 | 794.5 |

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

## Ties or losses in any round or overall

| Input | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| FLOAT random split none | write | reuse | 0.577× | 0.573× | 0.532× |
| FLOAT random split none | write | both-tuned | 0.838× | 0.868× | 0.793× |
| FLOAT random split none | write | glibc-only | 0.544× | 0.548× | 0.548× |
| FLOAT random split snappy | write | default | 0.625× | 0.600× | 0.623× |
| FLOAT random split snappy | write | reuse | 0.576× | 0.571× | 0.619× |
| FLOAT random split snappy | write | both-tuned | 0.900× | 0.948× | 0.964× |
| FLOAT random split snappy | write | glibc-only | 0.616× | 0.640× | 0.921× |
| FLOAT periodic split none | read | default | 1.332× | 1.313× | 0.881× |
| FLOAT periodic split none | write | reuse | 0.555× | 0.571× | 0.590× |
| FLOAT periodic split none | write | both-tuned | 0.856× | 0.842× | 0.887× |
| FLOAT periodic split none | write | glibc-only | 0.568× | 0.560× | 0.537× |
| FLOAT periodic split snappy | write | default | 0.585× | 0.590× | 0.608× |
| FLOAT periodic split snappy | write | reuse | 0.580× | 0.581× | 0.576× |
| FLOAT periodic split snappy | write | both-tuned | 0.963× | 0.915× | 0.897× |
| FLOAT periodic split snappy | write | glibc-only | 0.719× | 0.583× | 0.576× |
| DOUBLE random plain snappy | read | default | 0.996× | 1.540× | 1.518× |
| DOUBLE random split none | read | default | 0.332× | 0.337× | 0.329× |
| DOUBLE random split none | read | reuse | 0.335× | 0.315× | 0.323× |
| DOUBLE random split none | read | both-tuned | 0.301× | 0.295× | 0.290× |
| DOUBLE random split none | read | glibc-only | 0.289× | 0.310× | 0.306× |
| DOUBLE random split none | write | both-tuned | 0.680× | 0.663× | 0.652× |
| DOUBLE random split none | write | glibc-only | 0.947× | 1.092× | 1.088× |
| DOUBLE random split snappy | read | default | 0.307× | 0.311× | 0.322× |
| DOUBLE random split snappy | read | reuse | 0.303× | 0.344× | 0.343× |
| DOUBLE random split snappy | read | both-tuned | 0.242× | 0.309× | 0.294× |
| DOUBLE random split snappy | read | glibc-only | 0.268× | 0.295× | 0.335× |
| DOUBLE random split snappy | write | both-tuned | 0.770× | 0.692× | 0.735× |
| DOUBLE periodic split none | read | default | 0.327× | 0.318× | 0.339× |
| DOUBLE periodic split none | read | reuse | 0.326× | 0.312× | 0.328× |
| DOUBLE periodic split none | read | both-tuned | 0.278× | 0.259× | 0.277× |
| DOUBLE periodic split none | read | glibc-only | 0.289× | 0.301× | 0.309× |
| DOUBLE periodic split none | write | both-tuned | 0.616× | 0.682× | 0.641× |
| DOUBLE periodic split snappy | read | reuse | 0.980× | 0.891× | 0.814× |
| DOUBLE periodic split snappy | write | default | 0.983× | 1.098× | 1.109× |
| DOUBLE periodic split snappy | write | both-tuned | 0.822× | 0.696× | 0.638× |
