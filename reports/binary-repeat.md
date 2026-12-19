# Nullable V2 binary I/O versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/284c54619b08dec498f6d3e7a66845296304f964) · [Raw nanoseconds](../results/binary-repeat.csv) · [Reproduction](../perf/README.md)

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
| BYTE_ARRAY random plain none | read | 11.495× | 14.588× | 11.056× | 11.412× |
| BYTE_ARRAY random plain none | write | 4.808× | 3.959× | 3.431× | 5.482× |
| BYTE_ARRAY random plain snappy | read | 3.478× | 5.334× | 2.426× | 2.642× |
| BYTE_ARRAY random plain snappy | write | 1.708× | 1.255× | 1.807× | 1.874× |
| BYTE_ARRAY random length none | read | 2.768× | 4.084× | 2.669× | 1.494× |
| BYTE_ARRAY random length none | write | 4.863× | 4.171× | 4.558× | 3.985× |
| BYTE_ARRAY random length snappy | read | 2.634× | 2.735× | 1.761× | 2.522× |
| BYTE_ARRAY random length snappy | write | 2.211× | 2.335× | 2.242× | 2.137× |
| BYTE_ARRAY periodic plain none | read | 9.962× | 14.263× | 10.391× | 10.232× |
| BYTE_ARRAY periodic plain none | write | 4.017× | 4.829× | 5.245× | 5.697× |
| BYTE_ARRAY periodic plain snappy | read | 9.045× | 13.619× | 9.723× | 9.254× |
| BYTE_ARRAY periodic plain snappy | write | 2.986× | 2.666× | 2.762× | 2.499× |
| BYTE_ARRAY periodic length none | read | 1.751× | 2.597× | 1.733× | 1.845× |
| BYTE_ARRAY periodic length none | write | 3.989× | 4.328× | 4.722× | 4.013× |
| BYTE_ARRAY periodic length snappy | read | 1.889× | 2.541× | 1.983× | 1.813× |
| BYTE_ARRAY periodic length snappy | write | 3.731× | 4.097× | 4.656× | 3.806× |
| FIXED_LEN_BYTE_ARRAY random plain none | read | 11.840× | 19.381× | 12.359× | 11.659× |
| FIXED_LEN_BYTE_ARRAY random plain none | write | 13.166× | 18.407× | 13.897× | 13.336× |
| FIXED_LEN_BYTE_ARRAY random plain snappy | read | 11.018× | 17.529× | 10.737× | 10.653× |
| FIXED_LEN_BYTE_ARRAY random plain snappy | write | 6.772× | 7.784× | 6.395× | 6.954× |
| FIXED_LEN_BYTE_ARRAY random split none | read | 4.561× | 5.616× | 4.311× | 4.033× |
| FIXED_LEN_BYTE_ARRAY random split none | write | 1.466× | 1.864× | 3.222× | 1.519× |
| FIXED_LEN_BYTE_ARRAY random split snappy | read | 4.230× | 5.840× | 3.994× | 3.875× |
| FIXED_LEN_BYTE_ARRAY random split snappy | write | 1.450× | 1.614× | 2.698× | 1.457× |
| FIXED_LEN_BYTE_ARRAY periodic plain none | read | 11.466× | 20.252× | 11.892× | 11.717× |
| FIXED_LEN_BYTE_ARRAY periodic plain none | write | 12.457× | 18.053× | 12.760× | 13.203× |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | read | 10.141× | 15.887× | 11.212× | 9.658× |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | write | 8.177× | 8.774× | 7.771× | 7.853× |
| FIXED_LEN_BYTE_ARRAY periodic split none | read | 3.938× | 5.464× | 4.315× | 4.233× |
| FIXED_LEN_BYTE_ARRAY periodic split none | write | 1.461× | 1.867× | 2.978× | 1.471× |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | read | 3.842× | 5.764× | 4.007× | 4.158× |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | write | 1.344× | 1.423× | 2.525× | 1.368× |

parquet-rt led in **128/128** pooled cells and in every round for **127/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 4.395× | 1.751× |
| read | reuse | 16/16 | 5.802× | 2.541× |
| read | both-tuned | 16/16 | 4.313× | 1.733× |
| read | glibc-only | 16/16 | 4.195× | 1.494× |
| read | all | 64/64 | 5.399× | 1.494× |
| write | default | 16/16 | 3.860× | 1.344× |
| write | reuse | 16/16 | 4.028× | 1.255× |
| write | both-tuned | 16/16 | 3.995× | 1.807× |
| write | glibc-only | 16/16 | 3.896× | 1.368× |
| write | all | 64/64 | 3.972× | 1.255× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY random plain none | read | 106.0 | 1218.2 |
| BYTE_ARRAY random plain none | write | 98.2 | 472.0 |
| BYTE_ARRAY random plain snappy | read | 408.8 | 1421.7 |
| BYTE_ARRAY random plain snappy | write | 962.5 | 1643.8 |
| BYTE_ARRAY random length none | read | 250.3 | 692.8 |
| BYTE_ARRAY random length none | write | 248.1 | 1206.6 |
| BYTE_ARRAY random length snappy | read | 248.9 | 655.6 |
| BYTE_ARRAY random length snappy | write | 649.8 | 1436.9 |
| BYTE_ARRAY periodic plain none | read | 124.7 | 1241.9 |
| BYTE_ARRAY periodic plain none | write | 97.1 | 389.9 |
| BYTE_ARRAY periodic plain snappy | read | 164.6 | 1489.0 |
| BYTE_ARRAY periodic plain snappy | write | 218.1 | 651.4 |
| BYTE_ARRAY periodic length none | read | 424.5 | 743.4 |
| BYTE_ARRAY periodic length none | write | 379.1 | 1512.4 |
| BYTE_ARRAY periodic length snappy | read | 439.7 | 830.8 |
| BYTE_ARRAY periodic length snappy | write | 411.3 | 1534.6 |
| FIXED_LEN_BYTE_ARRAY random plain none | read | 58.8 | 695.9 |
| FIXED_LEN_BYTE_ARRAY random plain none | write | 37.2 | 490.3 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | read | 70.2 | 773.8 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | write | 73.3 | 496.5 |
| FIXED_LEN_BYTE_ARRAY random split none | read | 235.5 | 1073.9 |
| FIXED_LEN_BYTE_ARRAY random split none | write | 576.4 | 845.0 |
| FIXED_LEN_BYTE_ARRAY random split snappy | read | 262.2 | 1109.0 |
| FIXED_LEN_BYTE_ARRAY random split snappy | write | 648.8 | 940.9 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | read | 59.3 | 679.5 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | write | 37.2 | 464.0 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | read | 77.6 | 787.1 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | write | 65.8 | 538.0 |
| FIXED_LEN_BYTE_ARRAY periodic split none | read | 261.1 | 1028.2 |
| FIXED_LEN_BYTE_ARRAY periodic split none | write | 573.1 | 837.5 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | read | 253.0 | 971.9 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | write | 609.2 | 818.7 |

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
| FIXED_LEN_BYTE_ARRAY random split none | write | glibc-only | 1.507× | 0.959× | 1.636× |
