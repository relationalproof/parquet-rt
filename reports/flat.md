# Compact INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/06f29e1ddac991c04e02a18d8b93980e891f1b0c) · [Raw nanoseconds](../results/flat.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. One V1 leaf, 262,144 rows, 65,536 rows per group and 8,192 per page on CPU 6.
Both readers use the same arrow-rs file. Values are compact and optional columns
carry one i16 definition level per row. Both writers omit statistics, indexes and CRCs.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| nullable | read | 1.851× | 1.862× | 1.988× | 1.874× |
| nullable | write | 7.867× | 7.731× | 7.506× | 7.279× |
| dictionary | read | 1.805× | 1.728× | 1.913× | 1.836× |
| dictionary | write | 2.578× | 1.858× | 1.746× | 1.824× |
| periodic-snappy | read | 1.420× | 1.423× | 1.291× | 1.493× |
| periodic-snappy | write | 1.108× | 3.689× | 1.082× | 1.095× |
| random-snappy | read | 1.551× | 1.652× | 1.300× | 1.385× |
| random-snappy | write | 3.055× | 2.931× | 3.042× | 3.114× |
| nullable-dict-snappy | read | 1.792× | 1.906× | 1.751× | 1.838× |
| nullable-dict-snappy | write | 3.113× | 3.162× | 3.088× | 3.026× |

parquet-rt led in **40/40** pooled cells and in all rounds for **38/40** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| nullable | read | 183.0 | 338.7 |
| nullable | write | 181.6 | 1428.8 |
| dictionary | read | 208.6 | 376.5 |
| dictionary | write | 718.7 | 1852.8 |
| periodic-snappy | read | 171.5 | 243.5 |
| periodic-snappy | write | 241.5 | 267.5 |
| random-snappy | read | 71.5 | 110.8 |
| random-snappy | write | 50.7 | 155.0 |
| nullable-dict-snappy | read | 351.7 | 630.4 |
| nullable-dict-snappy | write | 749.9 | 2334.8 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| nullable | 1,712,638 | 1,719,224 |
| dictionary | 199,728 | 200,342 |
| periodic-snappy | 129,085 | 129,187 |
| random-snappy | 2,098,303 | 2,098,407 |
| nullable-dict-snappy | 192,762 | 199,911 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| periodic-snappy | read | both-tuned | 0.993× | 1.337× | 1.287× |
| periodic-snappy | write | glibc-only | 0.992× | 1.170× | 1.031× |
