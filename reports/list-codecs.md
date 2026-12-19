# PLAIN and dictionary LIST of INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/86b49b4e691b721319f4fa3c7c65af25d5983948) · [Raw nanoseconds](../results/list-codecs.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. Four row groups per file and one V1 data page per group on CPU 6.
Both readers use the same arrow-rs file. Both APIs use compact i64 values
and i16 repetition and definition levels. Writers omit statistics, indexes and CRCs.
Each range describes nonempty lists. The inputs also include null and empty lists
and 20% null probability per element. Row counts are 131,072, 32,768 and 4,096.
PLAIN values span signed INT64. Dictionary cases map the same values to 64 keys.
List lengths, null positions and row group boundaries are identical across encodings.
Snappy covers both level streams and the value stream in each data page.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| 1–3 items / PLAIN | read | 1.489× | 1.607× | 1.492× | 1.689× |
| 1–3 items / PLAIN | write | 3.369× | 3.732× | 4.070× | 3.421× |
| 1–3 items / PLAIN Snappy | read | 1.591× | 1.924× | 1.765× | 1.749× |
| 1–3 items / PLAIN Snappy | write | 2.681× | 3.653× | 2.487× | 2.702× |
| 1–3 items / dict | read | 1.642× | 1.889× | 1.386× | 2.237× |
| 1–3 items / dict | write | 3.323× | 2.608× | 2.996× | 3.334× |
| 1–3 items / dict Snappy | read | 1.837× | 1.696× | 1.696× | 1.722× |
| 1–3 items / dict Snappy | write | 2.134× | 2.335× | 2.426× | 2.584× |
| 1–15 items / PLAIN | read | 1.499× | 2.012× | 1.938× | 2.455× |
| 1–15 items / PLAIN | write | 5.315× | 5.739× | 4.520× | 3.969× |
| 1–15 items / PLAIN Snappy | read | 1.318× | 1.370× | 1.498× | 1.452× |
| 1–15 items / PLAIN Snappy | write | 2.742× | 4.212× | 3.059× | 3.058× |
| 1–15 items / dict | read | 2.337× | 2.015× | 1.446× | 1.830× |
| 1–15 items / dict | write | 3.788× | 4.453× | 3.612× | 3.929× |
| 1–15 items / dict Snappy | read | 1.524× | 1.611× | 1.584× | 1.587× |
| 1–15 items / dict Snappy | write | 2.635× | 2.579× | 2.573× | 2.620× |
| 1–127 items / PLAIN | read | 2.301× | 2.408× | 2.240× | 2.189× |
| 1–127 items / PLAIN | write | 5.239× | 10.338× | 5.074× | 5.391× |
| 1–127 items / PLAIN Snappy | read | 1.706× | 1.630× | 2.133× | 1.626× |
| 1–127 items / PLAIN Snappy | write | 2.609× | 4.152× | 2.568× | 1.805× |
| 1–127 items / dict | read | 1.892× | 2.540× | 1.566× | 2.663× |
| 1–127 items / dict | write | 3.584× | 3.597× | 3.906× | 3.152× |
| 1–127 items / dict Snappy | read | 1.906× | 1.284× | 1.676× | 1.704× |
| 1–127 items / dict Snappy | write | 2.877× | 2.718× | 2.006× | 2.429× |

parquet-rt led in **96/96** pooled cells and in all rounds for **96/96** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| 1–3 items / PLAIN | read | 158.3 | 235.8 |
| 1–3 items / PLAIN | write | 628.1 | 2116.4 |
| 1–3 items / PLAIN Snappy | read | 236.1 | 375.7 |
| 1–3 items / PLAIN Snappy | write | 1038.5 | 2783.9 |
| 1–3 items / dict | read | 252.8 | 415.1 |
| 1–3 items / dict | write | 796.7 | 2647.6 |
| 1–3 items / dict Snappy | read | 333.5 | 612.6 |
| 1–3 items / dict Snappy | write | 1380.4 | 2945.6 |
| 1–15 items / PLAIN | read | 351.4 | 526.8 |
| 1–15 items / PLAIN | write | 412.5 | 2192.8 |
| 1–15 items / PLAIN Snappy | read | 381.3 | 502.7 |
| 1–15 items / PLAIN Snappy | write | 766.4 | 2101.3 |
| 1–15 items / dict | read | 494.3 | 1155.3 |
| 1–15 items / dict | write | 864.1 | 3272.9 |
| 1–15 items / dict Snappy | read | 653.5 | 995.8 |
| 1–15 items / dict Snappy | write | 1313.2 | 3460.8 |
| 1–127 items / PLAIN | read | 145.7 | 335.3 |
| 1–127 items / PLAIN | write | 286.9 | 1503.1 |
| 1–127 items / PLAIN Snappy | read | 362.6 | 618.7 |
| 1–127 items / PLAIN Snappy | write | 732.8 | 1911.9 |
| 1–127 items / dict | read | 297.2 | 562.4 |
| 1–127 items / dict | write | 626.7 | 2245.9 |
| 1–127 items / dict Snappy | read | 362.4 | 690.7 |
| 1–127 items / dict Snappy | write | 887.5 | 2553.2 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| 1–3 items / PLAIN | 1,549,774 | 1,551,209 |
| 1–3 items / PLAIN Snappy | 1,547,355 | 1,551,293 |
| 1–3 items / dict | 230,962 | 232,783 |
| 1–3 items / dict Snappy | 227,545 | 231,834 |
| 1–15 items / PLAIN | 1,548,298 | 1,558,926 |
| 1–15 items / PLAIN Snappy | 1,538,046 | 1,548,623 |
| 1–15 items / dict | 226,588 | 237,604 |
| 1–15 items / dict Snappy | 215,329 | 226,264 |
| 1–127 items / PLAIN | 1,537,358 | 1,523,425 |
| 1–127 items / PLAIN Snappy | 1,505,664 | 1,510,485 |
| 1–127 items / dict | 223,826 | 210,278 |
| 1–127 items / dict Snappy | 191,127 | 196,303 |
