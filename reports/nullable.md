# Multi-column nullable INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/4976c148b11b39dffb708d636682635bb74d5db8) · [Raw nanoseconds](../results/nullable.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. 262,144 optional INT64 cells per file, 2,048 rows per group and 512 rows per V1 page on CPU 6.
Both readers use the same arrow-rs file. Values are compact and optional columns
carry one i16 definition level per row. Both writers omit statistics, indexes and CRCs.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 2 columns PLAIN | read | 3.664× | 2.926× | 2.718× | 3.600× |
| 2 columns PLAIN | write | 9.139× | 7.667× | 9.435× | 9.280× |
| 2 columns dict Snappy | read | 3.082× | 2.709× | 2.010× | 2.335× |
| 2 columns dict Snappy | write | 2.716× | 3.559× | 2.538× | 2.407× |
| 8 columns PLAIN | read | 4.201× | 3.345× | 2.593× | 2.901× |
| 8 columns PLAIN | write | 8.543× | 8.078× | 10.218× | 8.108× |
| 8 columns dict Snappy | read | 2.750× | 2.170× | 2.207× | 2.029× |
| 8 columns dict Snappy | write | 2.591× | 2.264× | 2.467× | 2.349× |
| 32 columns PLAIN | read | 2.353× | 2.611× | 3.302× | 2.233× |
| 32 columns PLAIN | write | 8.677× | 7.327× | 7.888× | 9.968× |
| 32 columns dict Snappy | read | 3.316× | 3.339× | 2.862× | 2.588× |
| 32 columns dict Snappy | write | 2.566× | 3.987× | 2.979× | 3.635× |
| 128 columns PLAIN | read | 4.493× | 3.549× | 2.286× | 1.899× |
| 128 columns PLAIN | write | 9.133× | 6.330× | 11.581× | 12.054× |
| 128 columns dict Snappy | read | 1.774× | 2.098× | 1.961× | 1.929× |
| 128 columns dict Snappy | write | 3.591× | 3.278× | 2.319× | 2.785× |

parquet-rt led in **64/64** pooled cells and in all rounds for **64/64** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 2 columns PLAIN | read | 239.5 | 877.7 |
| 2 columns PLAIN | write | 214.0 | 1955.6 |
| 2 columns dict Snappy | read | 464.6 | 1431.8 |
| 2 columns dict Snappy | write | 1189.5 | 3230.8 |
| 8 columns PLAIN | read | 222.2 | 933.6 |
| 8 columns PLAIN | write | 209.0 | 1785.5 |
| 8 columns dict Snappy | read | 495.2 | 1361.9 |
| 8 columns dict Snappy | write | 1249.3 | 3237.2 |
| 32 columns PLAIN | read | 226.9 | 534.0 |
| 32 columns PLAIN | write | 216.3 | 1876.9 |
| 32 columns dict Snappy | read | 318.9 | 1057.5 |
| 32 columns dict Snappy | write | 1210.4 | 3105.6 |
| 128 columns PLAIN | read | 148.6 | 667.6 |
| 128 columns PLAIN | write | 147.0 | 1342.7 |
| 128 columns dict Snappy | read | 676.3 | 1199.8 |
| 128 columns dict Snappy | write | 920.5 | 3305.6 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 2 columns PLAIN | 1,729,765 | 1,737,657 |
| 2 columns dict Snappy | 249,476 | 258,989 |
| 8 columns PLAIN | 1,729,339 | 1,736,750 |
| 8 columns dict Snappy | 249,114 | 258,231 |
| 32 columns PLAIN | 1,729,549 | 1,736,908 |
| 32 columns dict Snappy | 249,324 | 258,394 |
| 128 columns PLAIN | 1,730,565 | 1,738,183 |
| 128 columns dict Snappy | 250,339 | 259,668 |
