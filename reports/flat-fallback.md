# Dictionary fallback on flat INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/70b50f4bd44d86cd338df254319562e1aaace763) · [Raw nanoseconds](../results/flat-fallback.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. 262,144 rows per file, two row groups and 16 V1 data pages per group on CPU 6.
Both readers use the same arrow-rs file. Values are compact and optional columns
carry one i16 definition level per row. Both writers omit statistics, indexes and CRCs.
Both writers have a 512 KiB dictionary limit. Each group starts with four pages of
64 recurring keys, then eight pages covering 65,536 distinct keys. The next three
pages introduce more keys. The last page repeats the first 64 keys.
Nullable inputs contain nulls in the first four and the three overflow pages.
The wire check requires a 65,536-entry dictionary, 12 RLE_DICTIONARY pages, then
four PLAIN pages. Both readers use the arrow-rs output even after the switch.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| required ordered none | read | 1.361× | 1.371× | 1.489× | 1.415× |
| required ordered none | write | 9.017× | 9.621× | 5.316× | 6.607× |
| required ordered snappy | read | 1.671× | 2.177× | 1.462× | 1.551× |
| required ordered snappy | write | 5.398× | 8.239× | 5.334× | 4.766× |
| required random none | read | 2.064× | 1.346× | 1.147× | 1.155× |
| required random none | write | 3.888× | 5.296× | 2.504× | 2.910× |
| required random snappy | read | 1.185× | 2.780× | 1.536× | 1.540× |
| required random snappy | write | 2.223× | 2.507× | 2.238× | 1.761× |
| nullable ordered none | read | 1.455× | 1.399× | 1.460× | 1.433× |
| nullable ordered none | write | 5.734× | 6.502× | 4.346× | 4.751× |
| nullable ordered snappy | read | 2.075× | 1.886× | 1.579× | 1.501× |
| nullable ordered snappy | write | 3.188× | 3.787× | 3.448× | 3.033× |
| nullable random none | read | 1.241× | 1.685× | 1.889× | 1.357× |
| nullable random none | write | 2.726× | 3.318× | 2.473× | 2.439× |
| nullable random snappy | read | 1.413× | 2.860× | 1.388× | 1.452× |
| nullable random snappy | write | 1.601× | 2.359× | 1.905× | 2.003× |

parquet-rt led in **64/64** pooled cells and in all rounds for **62/64** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| required ordered none | read | 167.5 | 228.0 |
| required ordered none | write | 655.8 | 5913.4 |
| required ordered snappy | read | 792.1 | 1323.4 |
| required ordered snappy | write | 1347.0 | 7271.1 |
| required random none | read | 123.8 | 255.5 |
| required random none | write | 1258.5 | 4892.9 |
| required random snappy | read | 194.2 | 230.1 |
| required random snappy | write | 1528.8 | 3399.1 |
| nullable ordered none | read | 146.6 | 213.3 |
| nullable ordered none | write | 788.6 | 4522.0 |
| nullable ordered snappy | read | 556.4 | 1154.7 |
| nullable ordered snappy | write | 1526.0 | 4865.3 |
| nullable random none | read | 159.6 | 198.0 |
| nullable random none | write | 1194.9 | 3257.2 |
| nullable random snappy | read | 241.6 | 341.3 |
| nullable random snappy | write | 2016.1 | 3227.8 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| required ordered none | 1,870,796 | 1,871,252 |
| required ordered snappy | 979,141 | 980,190 |
| required random none | 1,870,796 | 1,871,252 |
| required random snappy | 1,700,560 | 1,701,278 |
| nullable ordered none | 1,796,928 | 1,797,552 |
| nullable ordered snappy | 941,528 | 943,221 |
| nullable random none | 1,796,928 | 1,797,552 |
| nullable random snappy | 1,623,614 | 1,624,866 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| nullable random none | read | reuse | 0.991× | 1.476× | 2.096× |
| nullable random none | read | glibc-only | 2.016× | 1.333× | 0.953× |
