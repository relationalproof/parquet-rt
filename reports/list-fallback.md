# Dictionary fallback on LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/c055493d50e21849660ad154d92f6efd38457127) · [Raw nanoseconds](../results/list-fallback.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. Two groups of 16 data pages with 4,096, 1,024 or 128 lists per page on CPU 6.
Both readers use the same arrow-rs file. Both APIs use compact i64 values
and i16 repetition and definition levels. Both omit value statistics, indexes and CRCs.
Both writers report page counts by encoding. The harness checks them against page headers.
Each page contains null and empty lists, 2,048 null elements and 8,192 values.
Both writers use a 512 KiB dictionary limit. Each group starts with four pages of
64 recurring keys, then eight pages covering 65,536 keys. Three pages introduce
new keys. The last page returns to the first 64 keys and remains PLAIN.
The wire check verifies both level streams, a 65,536-key dictionary and exactly
12 RLE_DICTIONARY pages followed by four PLAIN pages. V1 compresses the whole
page body with Snappy. V2 leaves levels uncompressed and can skip value compression.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| short V1 ordered none | read | 1.627× | 1.460× | 2.718× | 1.734× |
| short V1 ordered none | write | 2.856× | 2.528× | 1.593× | 1.892× |
| short V1 ordered snappy | read | 2.072× | 2.060× | 1.639× | 1.996× |
| short V1 ordered snappy | write | 2.347× | 2.013× | 2.014× | 2.187× |
| short V1 random none | read | 2.179× | 2.072× | 1.845× | 1.652× |
| short V1 random none | write | 2.710× | 2.397× | 1.867× | 1.889× |
| short V1 random snappy | read | 2.002× | 2.577× | 1.663× | 1.678× |
| short V1 random snappy | write | 1.785× | 2.442× | 1.286× | 1.293× |
| short V2 ordered none | read | 1.872× | 1.907× | 1.743× | 1.624× |
| short V2 ordered none | write | 3.288× | 2.685× | 2.126× | 2.198× |
| short V2 ordered snappy | read | 1.578× | 2.086× | 2.067× | 2.026× |
| short V2 ordered snappy | write | 2.668× | 2.728× | 2.456× | 2.604× |
| short V2 random none | read | 1.706× | 1.772× | 1.841× | 1.567× |
| short V2 random none | write | 2.257× | 2.272× | 1.824× | 1.975× |
| short V2 random snappy | read | 1.584× | 2.043× | 1.564× | 1.631× |
| short V2 random snappy | write | 1.795× | 1.910× | 1.591× | 1.635× |
| medium V1 ordered none | read | 1.896× | 1.880× | 1.862× | 1.695× |
| medium V1 ordered none | write | 3.242× | 3.350× | 2.509× | 2.930× |
| medium V1 ordered snappy | read | 1.393× | 2.137× | 1.374× | 1.842× |
| medium V1 ordered snappy | write | 2.030× | 2.802× | 2.137× | 2.137× |
| medium V1 random none | read | 1.737× | 1.713× | 1.642× | 1.848× |
| medium V1 random none | write | 2.949× | 2.847× | 1.805× | 2.158× |
| medium V1 random snappy | read | 1.859× | 2.011× | 1.709× | 1.867× |
| medium V1 random snappy | write | 1.520× | 1.338× | 1.396× | 1.517× |
| medium V2 ordered none | read | 2.091× | 1.795× | 1.572× | 1.811× |
| medium V2 ordered none | write | 3.516× | 3.110× | 2.410× | 2.500× |
| medium V2 ordered snappy | read | 1.483× | 2.449× | 2.169× | 1.727× |
| medium V2 ordered snappy | write | 3.466× | 3.723× | 2.916× | 2.787× |
| medium V2 random none | read | 1.769× | 1.347× | 2.039× | 2.034× |
| medium V2 random none | write | 2.570× | 2.726× | 2.129× | 2.134× |
| medium V2 random snappy | read | 1.963× | 2.295× | 1.766× | 1.863× |
| medium V2 random snappy | write | 2.094× | 2.134× | 1.824× | 1.944× |
| long V1 ordered none | read | 1.790× | 1.946× | 1.788× | 1.757× |
| long V1 ordered none | write | 2.689× | 3.352× | 2.571× | 2.669× |
| long V1 ordered snappy | read | 1.246× | 2.117× | 2.123× | 1.735× |
| long V1 ordered snappy | write | 2.162× | 3.691× | 2.435× | 2.039× |
| long V1 random none | read | 2.634× | 1.848× | 1.757× | 1.763× |
| long V1 random none | write | 2.439× | 2.498× | 2.029× | 1.940× |
| long V1 random snappy | read | 1.574× | 2.072× | 1.588× | 2.069× |
| long V1 random snappy | write | 1.561× | 1.661× | 1.574× | 1.432× |
| long V2 ordered none | read | 2.050× | 1.880× | 1.956× | 2.137× |
| long V2 ordered none | write | 2.645× | 3.369× | 2.769× | 2.730× |
| long V2 ordered snappy | read | 1.958× | 1.933× | 2.172× | 1.627× |
| long V2 ordered snappy | write | 3.006× | 3.370× | 2.935× | 2.675× |
| long V2 random none | read | 1.738× | 1.918× | 1.856× | 1.769× |
| long V2 random none | write | 2.055× | 2.707× | 1.828× | 2.226× |
| long V2 random snappy | read | 1.943× | 2.252× | 2.151× | 1.886× |
| long V2 random snappy | write | 1.516× | 1.979× | 1.696× | 1.829× |

parquet-rt led in **192/192** pooled cells and in all rounds for **189/192** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| short V1 ordered none | read | 418.6 | 681.0 |
| short V1 ordered none | write | 4036.1 | 11526.5 |
| short V1 ordered snappy | read | 904.8 | 1875.1 |
| short V1 ordered snappy | write | 5220.2 | 12250.1 |
| short V1 random none | read | 501.8 | 1093.5 |
| short V1 random none | write | 5060.4 | 13711.8 |
| short V1 random snappy | read | 771.2 | 1543.7 |
| short V1 random snappy | write | 7236.8 | 12917.3 |
| short V2 ordered none | read | 636.9 | 1192.0 |
| short V2 ordered none | write | 3465.9 | 11396.4 |
| short V2 ordered snappy | read | 1606.1 | 2534.4 |
| short V2 ordered snappy | write | 4877.5 | 13012.3 |
| short V2 random none | read | 549.9 | 937.9 |
| short V2 random none | write | 4136.7 | 9337.7 |
| short V2 random snappy | read | 543.5 | 860.7 |
| short V2 random snappy | write | 4272.0 | 7668.4 |
| medium V1 ordered none | read | 636.4 | 1206.6 |
| medium V1 ordered none | write | 2296.0 | 7442.9 |
| medium V1 ordered snappy | read | 1299.7 | 1810.0 |
| medium V1 ordered snappy | write | 3203.0 | 6503.1 |
| medium V1 random none | read | 490.1 | 851.5 |
| medium V1 random none | write | 2185.7 | 6446.2 |
| medium V1 random snappy | read | 636.3 | 1182.8 |
| medium V1 random snappy | write | 3402.2 | 5171.9 |
| medium V2 ordered none | read | 481.7 | 1007.2 |
| medium V2 ordered none | write | 1703.5 | 5990.2 |
| medium V2 ordered snappy | read | 1338.4 | 1985.0 |
| medium V2 ordered snappy | write | 2762.9 | 9577.4 |
| medium V2 random none | read | 714.8 | 1264.3 |
| medium V2 random none | write | 2788.9 | 7167.5 |
| medium V2 random snappy | read | 776.4 | 1523.8 |
| medium V2 random snappy | write | 3685.0 | 7717.0 |
| long V1 ordered none | read | 526.7 | 942.6 |
| long V1 ordered none | write | 2159.4 | 5807.0 |
| long V1 ordered snappy | read | 1164.1 | 1451.0 |
| long V1 ordered snappy | write | 2354.7 | 5089.8 |
| long V1 random none | read | 330.9 | 871.6 |
| long V1 random none | write | 2237.0 | 5456.8 |
| long V1 random snappy | read | 414.2 | 652.0 |
| long V1 random snappy | write | 2671.8 | 4171.6 |
| long V2 ordered none | read | 455.0 | 932.6 |
| long V2 ordered none | write | 2181.8 | 5771.0 |
| long V2 ordered snappy | read | 911.7 | 1784.9 |
| long V2 ordered snappy | write | 2324.3 | 6987.7 |
| long V2 random none | read | 532.8 | 925.9 |
| long V2 random none | write | 2854.3 | 5865.1 |
| long V2 random snappy | read | 558.1 | 1084.3 |
| long V2 random snappy | write | 3483.3 | 5280.3 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| short V1 ordered none | 2,000,707 | 2,004,475 |
| short V1 ordered snappy | 1,103,526 | 1,126,327 |
| short V1 random none | 2,000,707 | 2,004,475 |
| short V1 random snappy | 1,824,957 | 1,851,234 |
| short V2 ordered none | 2,000,739 | 2,004,507 |
| short V2 ordered snappy | 1,108,988 | 1,113,437 |
| short V2 random none | 2,000,739 | 2,004,507 |
| short V2 random snappy | 1,830,371 | 1,834,525 |
| medium V1 ordered none | 1,995,811 | 2,002,992 |
| medium V1 ordered snappy | 1,085,037 | 1,110,451 |
| medium V1 random none | 1,995,811 | 2,002,992 |
| medium V1 random snappy | 1,806,470 | 1,832,399 |
| medium V2 ordered none | 1,995,843 | 2,003,024 |
| medium V2 ordered snappy | 1,104,092 | 1,111,954 |
| medium V2 random none | 1,995,843 | 2,003,024 |
| medium V2 random snappy | 1,825,475 | 1,833,042 |
| long V1 ordered none | 1,966,882 | 1,967,863 |
| long V1 ordered snappy | 1,057,005 | 1,069,525 |
| long V1 random none | 1,966,882 | 1,967,863 |
| long V1 random snappy | 1,778,437 | 1,791,073 |
| long V2 ordered none | 1,966,914 | 1,967,895 |
| long V2 ordered snappy | 1,075,163 | 1,076,825 |
| long V2 random none | 1,966,914 | 1,967,895 |
| long V2 random snappy | 1,796,546 | 1,797,913 |

## Speed by input family

The median and minimum summarize pooled ratios within each row.

| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |
|---|---|---:|---:|---:|---:|
| V1 | read | 48/48 | 48/48 | 1.844× | 1.246× |
| V1 | write | 48/48 | 46/48 | 2.148× | 1.286× |
| V2 | read | 48/48 | 47/48 | 1.876× | 1.347× |
| V2 | write | 48/48 | 48/48 | 2.433× | 1.516× |

## Snappy-compressed data pages out of 32

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| short V1 ordered none | 0 | 0 |
| short V1 ordered snappy | 32 | 32 |
| short V1 random none | 0 | 0 |
| short V1 random snappy | 32 | 32 |
| short V2 ordered none | 0 | 0 |
| short V2 ordered snappy | 16 | 32 |
| short V2 random none | 0 | 0 |
| short V2 random snappy | 10 | 32 |
| medium V1 ordered none | 0 | 0 |
| medium V1 ordered snappy | 32 | 32 |
| medium V1 random none | 0 | 0 |
| medium V1 random snappy | 32 | 32 |
| medium V2 ordered none | 0 | 0 |
| medium V2 ordered snappy | 16 | 32 |
| medium V2 random none | 0 | 0 |
| medium V2 random snappy | 10 | 32 |
| long V1 ordered none | 0 | 0 |
| long V1 ordered snappy | 32 | 32 |
| long V1 random none | 0 | 0 |
| long V1 random snappy | 32 | 32 |
| long V2 ordered none | 0 | 0 |
| long V2 ordered snappy | 16 | 32 |
| long V2 random none | 0 | 0 |
| long V2 random snappy | 10 | 32 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| short V1 random snappy | write | both-tuned | 1.315× | 1.393× | 0.838× |
| short V1 random snappy | write | glibc-only | 1.491× | 1.419× | 0.855× |
| short V2 random none | read | glibc-only | 1.569× | 2.395× | 0.916× |
