# Dictionary fallback on flat INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/039ce8b5e52c7c3cf836eeb421f29009f5deb914) · [Raw nanoseconds](../results/flat-fallback.csv) · [Reproduction](../perf/README.md)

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
| required ordered none | read | 0.392× | 0.358× | 0.366× | 0.389× |
| required ordered none | write | 6.126× | 6.510× | 4.755× | 5.076× |
| required ordered snappy | read | 0.563× | 0.691× | 0.509× | 0.542× |
| required ordered snappy | write | 1.431× | 1.806× | 1.247× | 1.034× |
| required random none | read | 0.376× | 0.367× | 0.382× | 0.464× |
| required random none | write | 3.626× | 3.486× | 3.271× | 3.574× |
| required random snappy | read | 0.442× | 0.868× | 0.435× | 0.449× |
| required random snappy | write | 2.687× | 2.801× | 1.909× | 1.965× |
| nullable ordered none | read | 0.428× | 0.418× | 0.431× | 0.470× |
| nullable ordered none | write | 5.985× | 6.574× | 4.867× | 4.670× |
| nullable ordered snappy | read | 0.567× | 0.726× | 0.565× | 0.540× |
| nullable ordered snappy | write | 1.341× | 1.660× | 1.334× | 1.269× |
| nullable random none | read | 0.453× | 0.445× | 0.480× | 0.436× |
| nullable random none | write | 3.418× | 3.647× | 2.524× | 2.557× |
| nullable random snappy | read | 0.518× | 0.923× | 0.483× | 0.518× |
| nullable random snappy | write | 1.922× | 2.777× | 1.886× | 2.032× |

parquet-rt led in **32/64** pooled cells and in all rounds for **30/64** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| required ordered none | read | 627.6 | 245.9 |
| required ordered none | write | 746.9 | 4575.2 |
| required ordered snappy | read | 2095.5 | 1179.5 |
| required ordered snappy | write | 3906.3 | 5590.4 |
| required random none | read | 630.8 | 236.9 |
| required random none | write | 1375.4 | 4986.7 |
| required random snappy | read | 640.2 | 283.1 |
| required random snappy | write | 1779.3 | 4780.2 |
| nullable ordered none | read | 641.2 | 274.7 |
| nullable ordered none | write | 806.6 | 4827.7 |
| nullable ordered snappy | read | 2063.1 | 1168.8 |
| nullable ordered snappy | write | 3891.7 | 5217.7 |
| nullable random none | read | 640.0 | 290.0 |
| nullable random none | write | 1512.4 | 5169.3 |
| nullable random snappy | read | 676.2 | 350.3 |
| nullable random snappy | write | 2106.1 | 4047.3 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| required ordered none | 1,967,068 | 1,871,252 |
| required ordered snappy | 998,213 | 980,190 |
| required random none | 1,967,068 | 1,871,252 |
| required random snappy | 1,719,360 | 1,701,278 |
| nullable ordered none | 1,895,276 | 1,797,552 |
| nullable ordered snappy | 961,322 | 943,221 |
| nullable random none | 1,895,276 | 1,797,552 |
| nullable random snappy | 1,643,206 | 1,624,866 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| required ordered none | read | default | 0.389× | 0.439× | 0.392× |
| required ordered none | read | reuse | 0.363× | 0.375× | 0.355× |
| required ordered none | read | both-tuned | 0.370× | 0.311× | 0.353× |
| required ordered none | read | glibc-only | 0.374× | 0.442× | 0.389× |
| required ordered snappy | read | default | 0.546× | 0.507× | 0.579× |
| required ordered snappy | read | reuse | 0.691× | 0.691× | 0.694× |
| required ordered snappy | read | both-tuned | 0.465× | 0.508× | 0.558× |
| required ordered snappy | read | glibc-only | 0.541× | 0.532× | 0.550× |
| required ordered snappy | write | both-tuned | 0.994× | 1.227× | 1.291× |
| required ordered snappy | write | glibc-only | 1.277× | 0.753× | 1.257× |
| required random none | read | default | 0.360× | 0.375× | 0.401× |
| required random none | read | reuse | 0.373× | 0.382× | 0.363× |
| required random none | read | both-tuned | 0.380× | 0.370× | 0.399× |
| required random none | read | glibc-only | 0.455× | 0.485× | 0.504× |
| required random snappy | read | default | 0.431× | 0.451× | 0.441× |
| required random snappy | read | reuse | 0.928× | 0.930× | 0.851× |
| required random snappy | read | both-tuned | 0.426× | 0.439× | 0.428× |
| required random snappy | read | glibc-only | 0.447× | 0.451× | 0.448× |
| nullable ordered none | read | default | 0.429× | 0.422× | 0.444× |
| nullable ordered none | read | reuse | 0.433× | 0.436× | 0.421× |
| nullable ordered none | read | both-tuned | 0.445× | 0.438× | 0.404× |
| nullable ordered none | read | glibc-only | 0.468× | 0.567× | 0.469× |
| nullable ordered snappy | read | default | 0.578× | 0.558× | 0.574× |
| nullable ordered snappy | read | reuse | 0.713× | 0.701× | 0.753× |
| nullable ordered snappy | read | both-tuned | 0.551× | 0.594× | 0.563× |
| nullable ordered snappy | read | glibc-only | 0.562× | 0.548× | 0.537× |
| nullable random none | read | default | 0.427× | 0.464× | 0.474× |
| nullable random none | read | reuse | 0.429× | 0.457× | 0.431× |
| nullable random none | read | both-tuned | 0.474× | 0.528× | 0.428× |
| nullable random none | read | glibc-only | 0.427× | 0.432× | 0.442× |
| nullable random snappy | read | default | 0.523× | 0.523× | 0.483× |
| nullable random snappy | read | reuse | 0.921× | 0.883× | 0.934× |
| nullable random snappy | read | both-tuned | 0.536× | 0.464× | 0.472× |
| nullable random snappy | read | glibc-only | 0.555× | 0.512× | 0.496× |
