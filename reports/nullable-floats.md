# Nullable V2 floating-point I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/203caa63982f660b50ace67c67aae5a4d75c8ae4) · [Raw nanoseconds](../results/nullable-floats.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S, CPU 6. One optional column of 262,144 rows, 8,192 per V2 page and 20% null probability.
Both writers omit CRCs, statistics, dictionaries and indexes. Seed decoding is outside the timer.
Both readers use the same arrow-rs file. Random inputs preserve arbitrary bit patterns.
Periodic values cycle from −64 to 63.5 in steps of 0.5. The harness checks bitwise equality.
Ratios divide the arrow-rs median by the parquet-rt median across 3 processes
with 6 warmups and 12 timed calls each. Above 1 favors parquet-rt.

| Input | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| FLOAT random plain none | read | 1.826× | 1.954× | 1.725× | 1.675× |
| FLOAT random plain none | write | 16.507× | 22.517× | 18.357× | 18.211× |
| FLOAT random plain snappy | read | 1.795× | 1.914× | 1.734× | 1.799× |
| FLOAT random plain snappy | write | 16.931× | 21.085× | 16.727× | 16.611× |
| FLOAT random split none | read | 2.225× | 2.373× | 2.256× | 2.224× |
| FLOAT random split none | write | 11.621× | 14.449× | 12.331× | 11.505× |
| FLOAT random split snappy | read | 2.278× | 2.385× | 2.234× | 2.136× |
| FLOAT random split snappy | write | 11.204× | 12.721× | 10.975× | 11.537× |
| FLOAT periodic plain none | read | 1.575× | 1.906× | 1.713× | 1.827× |
| FLOAT periodic plain none | write | 17.009× | 21.557× | 17.830× | 17.851× |
| FLOAT periodic plain snappy | read | 1.908× | 3.058× | 1.851× | 2.144× |
| FLOAT periodic plain snappy | write | 13.103× | 13.337× | 14.273× | 13.327× |
| FLOAT periodic split none | read | 2.156× | 2.492× | 2.193× | 2.236× |
| FLOAT periodic split none | write | 10.920× | 12.663× | 11.335× | 11.519× |
| FLOAT periodic split snappy | read | 2.796× | 3.032× | 2.650× | 2.463× |
| FLOAT periodic split snappy | write | 9.414× | 9.245× | 9.260× | 9.164× |
| DOUBLE random plain none | read | 1.627× | 1.896× | 1.803× | 1.771× |
| DOUBLE random plain none | write | 12.999× | 17.462× | 12.455× | 13.745× |
| DOUBLE random plain snappy | read | 1.755× | 1.644× | 1.890× | 1.715× |
| DOUBLE random plain snappy | write | 13.158× | 17.131× | 13.014× | 11.948× |
| DOUBLE random split none | read | 1.523× | 1.381× | 1.599× | 1.502× |
| DOUBLE random split none | write | 4.519× | 4.594× | 4.126× | 4.673× |
| DOUBLE random split snappy | read | 1.649× | 1.679× | 1.473× | 1.323× |
| DOUBLE random split snappy | write | 4.529× | 4.993× | 4.709× | 4.179× |
| DOUBLE periodic plain none | read | 1.689× | 2.103× | 1.929× | 2.034× |
| DOUBLE periodic plain none | write | 13.778× | 16.552× | 13.581× | 13.295× |
| DOUBLE periodic plain snappy | read | 1.731× | 1.646× | 1.762× | 1.729× |
| DOUBLE periodic plain snappy | write | 6.844× | 6.879× | 6.990× | 7.418× |
| DOUBLE periodic split none | read | 1.395× | 1.441× | 1.273× | 1.468× |
| DOUBLE periodic split none | write | 4.364× | 4.607× | 4.454× | 4.222× |
| DOUBLE periodic split snappy | read | 2.439× | 2.628× | 2.409× | 2.353× |
| DOUBLE periodic split snappy | write | 3.831× | 3.994× | 4.218× | 4.010× |

parquet-rt led in **128/128** pooled cells and in every round for **128/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 1.775× | 1.395× |
| read | reuse | 16/16 | 1.934× | 1.381× |
| read | both-tuned | 16/16 | 1.827× | 1.273× |
| read | glibc-only | 16/16 | 1.813× | 1.323× |
| read | all | 64/64 | 1.839× | 1.273× |
| write | default | 16/16 | 11.412× | 3.831× |
| write | reuse | 16/16 | 13.029× | 3.994× |
| write | both-tuned | 16/16 | 11.833× | 4.126× |
| write | glibc-only | 16/16 | 11.528× | 4.010× |
| write | all | 64/64 | 11.784× | 3.831× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| FLOAT random plain none | read | 167.7 | 306.2 |
| FLOAT random plain none | write | 77.9 | 1286.5 |
| FLOAT random plain snappy | read | 200.4 | 359.7 |
| FLOAT random plain snappy | write | 82.6 | 1397.8 |
| FLOAT random split none | read | 214.8 | 478.0 |
| FLOAT random split none | write | 135.7 | 1576.8 |
| FLOAT random split snappy | read | 223.8 | 509.9 |
| FLOAT random split snappy | write | 137.8 | 1544.2 |
| FLOAT periodic plain none | read | 194.1 | 305.6 |
| FLOAT periodic plain none | write | 76.6 | 1302.7 |
| FLOAT periodic plain snappy | read | 187.7 | 358.0 |
| FLOAT periodic plain snappy | write | 99.5 | 1303.8 |
| FLOAT periodic split none | read | 225.6 | 486.4 |
| FLOAT periodic split none | write | 142.7 | 1558.7 |
| FLOAT periodic split snappy | read | 247.1 | 690.7 |
| FLOAT periodic split snappy | write | 163.8 | 1542.0 |
| DOUBLE random plain none | read | 188.8 | 307.1 |
| DOUBLE random plain none | write | 122.0 | 1585.4 |
| DOUBLE random plain snappy | read | 226.4 | 397.4 |
| DOUBLE random plain snappy | write | 127.6 | 1679.0 |
| DOUBLE random split none | read | 307.7 | 468.6 |
| DOUBLE random split none | write | 454.0 | 2051.3 |
| DOUBLE random split snappy | read | 316.6 | 522.1 |
| DOUBLE random split snappy | write | 490.1 | 2219.5 |
| DOUBLE periodic plain none | read | 188.2 | 317.8 |
| DOUBLE periodic plain none | write | 119.5 | 1646.4 |
| DOUBLE periodic plain snappy | read | 280.4 | 485.5 |
| DOUBLE periodic plain snappy | write | 241.8 | 1654.9 |
| DOUBLE periodic split none | read | 318.1 | 443.7 |
| DOUBLE periodic split none | write | 467.7 | 2040.7 |
| DOUBLE periodic split snappy | read | 378.0 | 921.8 |
| DOUBLE periodic split snappy | write | 505.1 | 1934.8 |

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
