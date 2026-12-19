# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/284c54619b08dec498f6d3e7a66845296304f964) · [Raw nanoseconds](../results/binary.csv) · [Reproduction](../perf/README.md)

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
| BYTE_ARRAY random plain none | read | 10.357× | 13.644× | 10.811× | 9.561× |
| BYTE_ARRAY random plain none | write | 5.069× | 4.624× | 3.751× | 3.552× |
| BYTE_ARRAY random plain snappy | read | 2.587× | 3.220× | 2.543× | 2.481× |
| BYTE_ARRAY random plain snappy | write | 1.797× | 1.800× | 1.730× | 1.320× |
| BYTE_ARRAY random length none | read | 1.665× | 3.873× | 2.622× | 2.508× |
| BYTE_ARRAY random length none | write | 3.818× | 5.089× | 3.558× | 5.029× |
| BYTE_ARRAY random length snappy | read | 2.435× | 3.934× | 2.873× | 2.538× |
| BYTE_ARRAY random length snappy | write | 2.038× | 2.758× | 2.939× | 2.400× |
| BYTE_ARRAY periodic plain none | read | 11.161× | 15.989× | 11.580× | 10.543× |
| BYTE_ARRAY periodic plain none | write | 4.953× | 3.841× | 5.412× | 5.551× |
| BYTE_ARRAY periodic plain snappy | read | 10.563× | 10.738× | 9.016× | 8.910× |
| BYTE_ARRAY periodic plain snappy | write | 1.706× | 2.903× | 2.415× | 2.479× |
| BYTE_ARRAY periodic length none | read | 1.741× | 2.508× | 1.768× | 1.709× |
| BYTE_ARRAY periodic length none | write | 3.721× | 4.071× | 4.509× | 3.893× |
| BYTE_ARRAY periodic length snappy | read | 1.836× | 4.065× | 1.860× | 2.035× |
| BYTE_ARRAY periodic length snappy | write | 3.619× | 5.911× | 4.557× | 3.326× |
| FIXED_LEN_BYTE_ARRAY random plain none | read | 14.150× | 20.213× | 12.953× | 11.942× |
| FIXED_LEN_BYTE_ARRAY random plain none | write | 11.700× | 17.791× | 12.893× | 13.479× |
| FIXED_LEN_BYTE_ARRAY random plain snappy | read | 9.915× | 15.676× | 13.172× | 11.195× |
| FIXED_LEN_BYTE_ARRAY random plain snappy | write | 5.257× | 5.359× | 5.496× | 6.039× |
| FIXED_LEN_BYTE_ARRAY random split none | read | 4.025× | 5.585× | 5.190× | 5.135× |
| FIXED_LEN_BYTE_ARRAY random split none | write | 1.166× | 2.426× | 2.513× | 1.728× |
| FIXED_LEN_BYTE_ARRAY random split snappy | read | 4.888× | 7.795× | 3.575× | 4.810× |
| FIXED_LEN_BYTE_ARRAY random split snappy | write | 1.694× | 1.409× | 2.041× | 1.523× |
| FIXED_LEN_BYTE_ARRAY periodic plain none | read | 14.057× | 24.361× | 14.561× | 14.802× |
| FIXED_LEN_BYTE_ARRAY periodic plain none | write | 9.634× | 13.718× | 9.700× | 9.723× |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | read | 11.669× | 20.273× | 9.139× | 11.596× |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | write | 6.977× | 7.585× | 7.016× | 5.852× |
| FIXED_LEN_BYTE_ARRAY periodic split none | read | 4.572× | 7.240× | 5.747× | 4.903× |
| FIXED_LEN_BYTE_ARRAY periodic split none | write | 1.659× | 2.029× | 2.434× | 1.681× |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | read | 3.630× | 5.593× | 4.043× | 4.066× |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | write | 1.565× | 1.741× | 2.266× | 1.341× |

parquet-rt led in **128/128** pooled cells and in every round for **128/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 4.730× | 1.665× |
| read | reuse | 16/16 | 7.518× | 2.508× |
| read | both-tuned | 16/16 | 5.468× | 1.768× |
| read | glibc-only | 16/16 | 5.019× | 1.709× |
| read | all | 64/64 | 5.589× | 1.665× |
| write | default | 16/16 | 3.670× | 1.166× |
| write | reuse | 16/16 | 3.956× | 1.409× |
| write | both-tuned | 16/16 | 3.655× | 1.730× |
| write | glibc-only | 16/16 | 3.439× | 1.320× |
| write | all | 64/64 | 3.670× | 1.166× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY random plain none | read | 123.6 | 1279.9 |
| BYTE_ARRAY random plain none | write | 108.5 | 550.0 |
| BYTE_ARRAY random plain snappy | read | 593.6 | 1535.8 |
| BYTE_ARRAY random plain snappy | write | 890.3 | 1599.8 |
| BYTE_ARRAY random length none | read | 387.3 | 644.8 |
| BYTE_ARRAY random length none | write | 357.9 | 1366.4 |
| BYTE_ARRAY random length snappy | read | 245.1 | 596.9 |
| BYTE_ARRAY random length snappy | write | 595.7 | 1213.8 |
| BYTE_ARRAY periodic plain none | read | 101.2 | 1130.1 |
| BYTE_ARRAY periodic plain none | write | 91.8 | 454.9 |
| BYTE_ARRAY periodic plain snappy | read | 121.1 | 1279.7 |
| BYTE_ARRAY periodic plain snappy | write | 251.0 | 428.2 |
| BYTE_ARRAY periodic length none | read | 397.8 | 692.6 |
| BYTE_ARRAY periodic length none | write | 374.1 | 1392.0 |
| BYTE_ARRAY periodic length snappy | read | 428.3 | 786.4 |
| BYTE_ARRAY periodic length snappy | write | 398.9 | 1443.7 |
| FIXED_LEN_BYTE_ARRAY random plain none | read | 40.5 | 573.1 |
| FIXED_LEN_BYTE_ARRAY random plain none | write | 34.7 | 406.3 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | read | 66.3 | 657.7 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | write | 72.3 | 379.9 |
| FIXED_LEN_BYTE_ARRAY random split none | read | 244.8 | 985.4 |
| FIXED_LEN_BYTE_ARRAY random split none | write | 559.4 | 652.2 |
| FIXED_LEN_BYTE_ARRAY random split snappy | read | 153.9 | 752.5 |
| FIXED_LEN_BYTE_ARRAY random split snappy | write | 357.9 | 606.4 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | read | 39.5 | 555.9 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | write | 30.0 | 288.8 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | read | 51.2 | 597.9 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | write | 49.5 | 345.6 |
| FIXED_LEN_BYTE_ARRAY periodic split none | read | 165.4 | 756.2 |
| FIXED_LEN_BYTE_ARRAY periodic split none | write | 325.4 | 539.8 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | read | 251.6 | 913.4 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | write | 364.1 | 569.7 |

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
