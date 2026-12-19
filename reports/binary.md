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
| BYTE_ARRAY random plain none | read | 10.911× | 14.111× | 15.851× | 11.406× |
| BYTE_ARRAY random plain none | write | 5.960× | 6.270× | 5.735× | 6.196× |
| BYTE_ARRAY random plain snappy | read | 2.756× | 3.739× | 2.689× | 2.643× |
| BYTE_ARRAY random plain snappy | write | 2.063× | 1.927× | 1.773× | 1.675× |
| BYTE_ARRAY random length none | read | 1.728× | 2.722× | 1.829× | 1.782× |
| BYTE_ARRAY random length none | write | 4.265× | 4.666× | 4.211× | 4.407× |
| BYTE_ARRAY random length snappy | read | 1.867× | 2.567× | 1.861× | 1.867× |
| BYTE_ARRAY random length snappy | write | 2.265× | 2.376× | 2.335× | 2.304× |
| BYTE_ARRAY periodic plain none | read | 10.395× | 13.874× | 10.223× | 10.317× |
| BYTE_ARRAY periodic plain none | write | 5.189× | 5.462× | 5.277× | 5.287× |
| BYTE_ARRAY periodic plain snappy | read | 8.704× | 11.768× | 8.960× | 8.722× |
| BYTE_ARRAY periodic plain snappy | write | 2.362× | 2.619× | 2.536× | 2.386× |
| BYTE_ARRAY periodic length none | read | 1.650× | 2.371× | 1.790× | 1.705× |
| BYTE_ARRAY periodic length none | write | 4.475× | 4.729× | 4.960× | 4.745× |
| BYTE_ARRAY periodic length snappy | read | 1.849× | 2.580× | 1.931× | 1.876× |
| BYTE_ARRAY periodic length snappy | write | 4.256× | 4.661× | 5.101× | 4.397× |
| FIXED_LEN_BYTE_ARRAY random plain none | read | 13.170× | 20.478× | 13.054× | 11.141× |
| FIXED_LEN_BYTE_ARRAY random plain none | write | 13.343× | 16.881× | 9.104× | 12.732× |
| FIXED_LEN_BYTE_ARRAY random plain snappy | read | 9.910× | 17.065× | 11.549× | 11.433× |
| FIXED_LEN_BYTE_ARRAY random plain snappy | write | 1.489× | 1.658× | 1.702× | 1.673× |
| FIXED_LEN_BYTE_ARRAY random split none | read | 5.437× | 5.840× | 4.161× | 3.810× |
| FIXED_LEN_BYTE_ARRAY random split none | write | 2.971× | 3.201× | 1.623× | 2.747× |
| FIXED_LEN_BYTE_ARRAY random split snappy | read | 4.281× | 6.178× | 4.117× | 4.029× |
| FIXED_LEN_BYTE_ARRAY random split snappy | write | 1.387× | 1.585× | 1.031× | 1.417× |
| FIXED_LEN_BYTE_ARRAY periodic plain none | read | 11.192× | 20.677× | 12.385× | 12.074× |
| FIXED_LEN_BYTE_ARRAY periodic plain none | write | 12.611× | 18.652× | 13.794× | 12.882× |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | read | 9.929× | 16.522× | 9.958× | 10.257× |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | write | 9.777× | 9.995× | 9.703× | 9.197× |
| FIXED_LEN_BYTE_ARRAY periodic split none | read | 3.844× | 5.768× | 4.036× | 3.929× |
| FIXED_LEN_BYTE_ARRAY periodic split none | write | 2.438× | 3.649× | 1.572× | 2.640× |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | read | 4.121× | 5.856× | 4.227× | 3.915× |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | write | 2.176× | 2.311× | 1.378× | 2.386× |

parquet-rt led in **128/128** pooled cells and in every round for **128/128** cells.
The strict check requires every pooled ratio to exceed 1.

## Ratios by operation and allocation policy

| Operation | Profile | Pooled wins | Median | Minimum |
|---|---|---:|---:|---:|
| read | default | 16/16 | 4.859× | 1.650× |
| read | reuse | 16/16 | 6.017× | 2.371× |
| read | both-tuned | 16/16 | 4.194× | 1.790× |
| read | glibc-only | 16/16 | 3.979× | 1.705× |
| read | all | 64/64 | 5.602× | 1.650× |
| write | default | 16/16 | 3.613× | 1.387× |
| write | reuse | 16/16 | 4.155× | 1.585× |
| write | both-tuned | 16/16 | 3.374× | 1.031× |
| write | glibc-only | 16/16 | 3.572× | 1.417× |
| write | all | 64/64 | 3.930× | 1.031× |

## Default median time in microseconds

| Input | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| BYTE_ARRAY random plain none | read | 121.6 | 1327.0 |
| BYTE_ARRAY random plain none | write | 108.1 | 644.4 |
| BYTE_ARRAY random plain snappy | read | 631.1 | 1739.5 |
| BYTE_ARRAY random plain snappy | write | 1034.4 | 2134.1 |
| BYTE_ARRAY random length none | read | 408.7 | 706.2 |
| BYTE_ARRAY random length none | write | 339.8 | 1449.3 |
| BYTE_ARRAY random length snappy | read | 411.5 | 768.1 |
| BYTE_ARRAY random length snappy | write | 645.1 | 1460.9 |
| BYTE_ARRAY periodic plain none | read | 120.4 | 1251.4 |
| BYTE_ARRAY periodic plain none | write | 102.9 | 534.1 |
| BYTE_ARRAY periodic plain snappy | read | 161.5 | 1405.3 |
| BYTE_ARRAY periodic plain snappy | write | 268.0 | 633.0 |
| BYTE_ARRAY periodic length none | read | 395.1 | 652.2 |
| BYTE_ARRAY periodic length none | write | 328.5 | 1470.1 |
| BYTE_ARRAY periodic length snappy | read | 415.9 | 769.0 |
| BYTE_ARRAY periodic length snappy | write | 349.2 | 1486.3 |
| FIXED_LEN_BYTE_ARRAY random plain none | read | 51.8 | 682.0 |
| FIXED_LEN_BYTE_ARRAY random plain none | write | 36.1 | 482.3 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | read | 69.1 | 685.2 |
| FIXED_LEN_BYTE_ARRAY random plain snappy | write | 298.5 | 444.4 |
| FIXED_LEN_BYTE_ARRAY random split none | read | 236.3 | 1284.6 |
| FIXED_LEN_BYTE_ARRAY random split none | write | 295.2 | 876.9 |
| FIXED_LEN_BYTE_ARRAY random split snappy | read | 243.4 | 1041.9 |
| FIXED_LEN_BYTE_ARRAY random split snappy | write | 583.7 | 809.7 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | read | 57.7 | 645.6 |
| FIXED_LEN_BYTE_ARRAY periodic plain none | write | 35.2 | 444.2 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | read | 74.0 | 734.9 |
| FIXED_LEN_BYTE_ARRAY periodic plain snappy | write | 51.4 | 502.3 |
| FIXED_LEN_BYTE_ARRAY periodic split none | read | 243.6 | 936.4 |
| FIXED_LEN_BYTE_ARRAY periodic split none | write | 347.3 | 846.5 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | read | 247.0 | 1018.1 |
| FIXED_LEN_BYTE_ARRAY periodic split snappy | write | 423.5 | 921.5 |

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
