# Large-buffer allocator experiment

`./perf/build-retained.sh` builds a second native CLI in `.cache/pqrt-retained`.
The pinned Rattle heap recycles freed mappings by size class. A 64 MiB
payload plus its headers exceeds the largest class and four 16 MiB decoded
columns exceed the two slots in their class. The [overlay](heap.py) redistributes
the existing slots without changing any contracts, the compiler or the sibling
checkout. Bazel checks the modified heap and runs the same Rattle tests.
The script restores the default CLI in bazel-bin.

| Allocation size | Default slots | Retained slots |
|---|---:|---:|
| 2 to <4 MiB | 16 | 10 |
| 4 to <8 MiB | 16 | 16 |
| 8 to <16 MiB | 2 | 4 |
| 16 to <32 MiB | 2 | 4 |
| 32 to <64 MiB | 1 | 2 |
| 64 to <128 MiB | 0 | 1 |

Smaller classes are unchanged. This trades higher potential retained RSS and
fewer cached medium buffers for less large-mapping churn. The allocator is
process-wide. No decoded data or previous results are cached by the library.

## Acceptance matrix

Build the normal driver with `./run.sh --check-only`, then run
`./perf/build-retained.sh` and
`python3 -m perf.compare --measure --cpu 6 --strict samples.csv`.
Repeat without `--measure` to validate an archive. The strict check fails
if **any** cell has a median throughput ratio at or below 1.0. Inputs,
sizes, affinity, timers, output checks and iteration counts come from bench.py.
The profiles, in order, use stock allocators with fresh outputs, stock allocators
with reused outputs, both allocators tuned with fresh outputs, and the original
asymmetric glibc-only control. The glibc thresholds are 128 MiB for mmap and
256 MiB for trim. No profile is silently substituted for another.

## Indexed UINT64 scans

```sh
./run.sh --check-only
./perf/build-retained.sh
python3 -m perf.scan --measure --strict --cpu 6 .cache/uint-scan.csv "$(git rev-parse HEAD)"
```

This read benchmark measures inclusive range predicates on one required
UINT64 column. PyArrow writes the same indexed file for both readers.
Each file has 262,144 rows in four row groups, 16 V2 pages per group and
4,096 rows per page. Files use PLAIN or DELTA_BINARY_PACKED with Snappy
or no compression. They have no dictionary, Bloom filter or CRC. The
runner checks the page headers and unsigned bounds against the generated
values with the Apache Thrift IDL and reads the file back with PyArrow.

The sorted values are even integers starting at 2⁶³ − 262,144. The
permuted case takes the value at position `(i * 104729) % 262144`.
This spreads values above and below the signed boundary across each page.
The test checks the following counts independently of either reader.

| Query | Inclusive bounds relative to 2⁶³ | Hits | Sorted pages read | Permuted pages read |
|---|---|---:|---:|---:|
| Absent | +262,144 through +262,145 | 0 | 0 | 0 |
| Narrow | −2,048 through +2,047 | 2,048 | 2 | 64 |
| Half | −131,072 through +131,071 | 131,072 | 32 | 64 |

Each timed call parses metadata and both indexes, skips pages by bounds
and compares candidate values. The [typed arrow-rs reader](../arrow/src/scan.rs)
uses `with_page_index`, opens column readers only on demand, skips contiguous
gaps with `skip_records` and calls `read_records` for each selected page.
It interprets physical INT64 words and bounds as unsigned for these known
fixtures. The [parquet-rt reader](../parquet/src/scan.rt) checks the schema
and column order, then seeks directly to candidate page offsets.
Both return separate vectors of file row positions and UINT64 values.
The reuse profile retains both output vectors. Temporary decoding buffers
live for one scan. Disk I/O and comparison of the final outputs and page
counts against a Python oracle are outside the timer.

There are 96 comparisons across three queries, eight files and the four
[allocation policies](#acceptance-matrix). Each CSV includes the input
SHA-256 digest, file length, matched row count, decoded and skipped page
counts and raw nanoseconds. Drop `--measure` and supply the original CSV
and driver revision to replay. The strict check fails for any pooled
ratio at or below one. Individual rounds appear separately.

The [baseline](https://github.com/relationalproof/parquet-rt/blob/d3d8224d914da00538d9c32d96c41193a1a54729/reports/uint-scan.md)
and [repeat](https://github.com/relationalproof/parquet-rt/blob/d3d8224d914da00538d9c32d96c41193a1a54729/reports/uint-scan-repeat.md)
led in 55 and 60 of 96 comparisons. Permuted delta reads used the scalar
bit unpacker for 20-bit residuals. The updated decoder reads pairs of
20, 24, 28 or 32 bit residuals with bounded word loads. It also appends
arithmetic progressions in batches. Required PLAIN scans now read 64-bit
words from the page payload directly and batch runs of hits or misses.

After these changes, the [first run](https://github.com/relationalproof/parquet-rt/blob/e4007323888c438ddde7a8a5af28187c0c09ccca/reports/uint-scan.md)
led in 83 of 96 comparisons and the [repeat](https://github.com/relationalproof/parquet-rt/blob/e4007323888c438ddde7a8a5af28187c0c09ccca/reports/uint-scan-repeat.md)
led in 84. On permuted PLAIN with Snappy, each run lost seven of the
eight comparisons with matches. Many pairs of commands in those files
produce eight bytes from a one- or two-byte literal and a back-reference.
The decoder now combines these commands into one output word when all
eight source bytes are in the decoded history. Other copies use the
existing paths. The delta decoder also selects its paired bit width
once per miniblock.

The [next run](https://github.com/relationalproof/parquet-rt/blob/a171a2866aa14330749d941b3021c422060400f4/reports/uint-scan.md)
and [repeat](https://github.com/relationalproof/parquet-rt/blob/a171a2866aa14330749d941b3021c422060400f4/reports/uint-scan-repeat.md)
led in 91 and 94 of 96 pooled comparisons. Both lost the sorted
uncompressed delta half-range query with reused outputs.

For required INT64 and UINT64 scans, the reader now checks the endpoints
of constant-step delta runs. It accepts or excludes a whole run only when
the progression cannot wrap in the declared order and the bounds decide
every value. It also filters groups of eight values directly while unpacking
20-, 24-, 28- and 32-bit residuals. With these changes the
[first run](https://github.com/relationalproof/parquet-rt/blob/f35ed892f21d69cfdfe783dab69c7b698fc42fb7/reports/uint-scan.md)
and [repeat](https://github.com/relationalproof/parquet-rt/blob/f35ed892f21d69cfdfe783dab69c7b698fc42fb7/reports/uint-scan-repeat.md)
led in 95 and 94 pooled comparisons. All three losses involved permuted
delta values and a query matching half the rows.

The next version checked each value in those groups with one unsigned
distance comparison. Flipping the sign bit for signed inputs puts their
keys in ascending unsigned order. Subtracting the lower bound with wrapping
arithmetic maps every key below it beyond the inclusive range length.
The [measurement](https://github.com/relationalproof/parquet-rt/blob/4847acff5d0a12a035ab18bb75933ce7d577df3a/reports/uint-scan.md)
and [repeat](https://github.com/relationalproof/parquet-rt/blob/4847acff5d0a12a035ab18bb75933ce7d577df3a/reports/uint-scan-repeat.md)
led in 91 and 90 pooled comparisons, including every delta comparison.
All losses occurred on uncompressed permuted PLAIN. The narrow query lost
under all four allocation policies in both runs.

Extending that distance check to required 64-bit PLAIN batches and
scalar tails gave [96 pooled leads](https://github.com/relationalproof/parquet-rt/blob/780657afe5719db5b9c35c69b5a3f0b7f3dafe70/reports/uint-scan.md)
and [95 on repeat](https://github.com/relationalproof/parquet-rt/blob/780657afe5719db5b9c35c69b5a3f0b7f3dafe70/reports/uint-scan-repeat.md).
The repeat lost the default absent query on permuted Snappy delta data
at 0.952×. Neither reader decoded any data pages.

Even absent queries parse the page locations, bounds and counts for
each group. The index reader now reserves space from the validated list
lengths, capped at 4,096 entries per vector. It still checks every index
entry. The [latest run](../reports/uint-scan.md) and
[repeat](../reports/uint-scan-repeat.md) used the same eight input hashes
on CPU 6 of a busy shared host. The table shows pooled wins and the
median of the 24 ratios for each policy.

| Policy | First leads | Median | Repeat leads | Repeat median |
|---|---:|---:|---:|---:|
| Default | 24/24 | 1.623× | 24/24 | 1.627× |
| Reuse | 24/24 | 1.514× | 24/24 | 1.514× |
| Both tuned | 24/24 | 1.523× | 24/24 | 1.554× |
| glibc only | 24/24 | 1.541× | 24/24 | 1.548× |
| All | 96/96 | 1.543× | 96/96 | 1.561× |

Both runs passed the strict check. All 32 absent queries led in every
round, with pooled medians of 1.534× and 1.547× for the previously
trailing case. Each run led in every round for 95 of 96 comparisons.
The exceptions were uncompressed PLAIN half-range queries. Permuted
data with reuse trailed in round two at 0.984× in the first run.
Sorted data with tuned glibc alone trailed in round three at 0.953×
in the repeat. These timings cover one required UINT64 column.

## Indexed LIST of UINT64 scans

```sh
./run.sh --check-only
./perf/build-retained.sh
python3 -m perf.scan --lists --measure --strict --cpu 6 .cache/list-scan.csv "$(git rev-parse HEAD)"
```

The [required UINT64 method](#indexed-uint64-scans) also applies here.
PyArrow writes a nullable LIST of nullable UINT64. Starting with the
sorted or permuted base value `v` for each row, the following shapes
repeat every eight rows.

```text
null   []   [null]   [v,null,v]   [v]   [v,v+1]   [null,v]   [v,v,null,v]
```

Each page has 4,096 rows, 7,680 level positions and 4,608 present values.
The Python oracle flattens the source lists, retaining the original row
number for each hit. Both readers must return duplicates in order and
agree on the number of selected and skipped pages.

| Query | Hits | Sorted pages selected | Permuted pages selected |
|---|---:|---:|---:|
| Absent | 0 | 0 | 0 |
| Narrow | 2,304 | 2 | 64 |
| Half | 147,456 | 32 | 64 |

The typed arrow-rs reader calls `read_records` with definition and
repetition buffers. It reuses those buffers across pages within a scan.
For whole groups of eight packed positions, parquet-rt checks continuations
and counts with masks and counts row starts through each match. RLE,
partial groups and fragmented payloads fall back to the compact LIST
decoder. Both engines reuse the two result vectors across timed calls
only in the reuse profile. This benchmark measures predicate reads.
See [LIST V2](../reports/list-v2.md) and [LIST V2 Snappy](../reports/list-v2-snappy.md)
for separate full-column reads and writes.

The following runs used CPU 6 on a busy shared host. All eight file
hashes match across runs. Ratios divide the median arrow-rs time by
the median parquet-rt time. Each row links to both sets of raw samples
via their reports. The strict check requires a pooled lead in every
comparison. Individual rounds can vary.

| Implementation | Pooled leads | Median | Repeat leads | Repeat median |
|---|---:|---:|---:|---:|
| Generic repeated reader | [35/96](https://github.com/relationalproof/parquet-rt/blob/c1a81b323246c84abab80d935ceac4a498f9bc63/reports/list-scan.md) | 0.680× | [36/96](https://github.com/relationalproof/parquet-rt/blob/c1a81b323246c84abab80d935ceac4a498f9bc63/reports/list-scan-repeat.md) | 0.643× |
| Compact LIST decoder | [83/96](https://github.com/relationalproof/parquet-rt/blob/9379a99f69fc21e5bf063c12fb23790158647fb0/reports/list-scan.md) | 1.237× | [82/96](https://github.com/relationalproof/parquet-rt/blob/9379a99f69fc21e5bf063c12fb23790158647fb0/reports/list-scan-repeat.md) | 1.268× |
| Snappy word copies | [88/96](https://github.com/relationalproof/parquet-rt/blob/c8dda18f5e2850b1fbe65f1cb09d8f633c69f925/reports/list-scan.md) | 1.299× | [89/96](https://github.com/relationalproof/parquet-rt/blob/c8dda18f5e2850b1fbe65f1cb09d8f633c69f925/reports/list-scan-repeat.md) | 1.355× |
| Packed level masks | [95/96](https://github.com/relationalproof/parquet-rt/blob/eb8cb88a3679362154a2af52b199d51fc7d6e30d/reports/list-scan.md) | 1.642× | [93/96](https://github.com/relationalproof/parquet-rt/blob/eb8cb88a3679362154a2af52b199d51fc7d6e30d/reports/list-scan-repeat.md) | 1.649× |
| Short Thrift fields | [95/96](https://github.com/relationalproof/parquet-rt/blob/38887dbd78079983c4286ae7aef64606a721e0bd/reports/list-scan.md) | 1.608× | [96/96](https://github.com/relationalproof/parquet-rt/blob/38887dbd78079983c4286ae7aef64606a721e0bd/reports/list-scan-repeat.md) | 1.596× |
| Batched index reads | [96/96](../reports/list-scan.md) | 1.615× | [96/96](../reports/list-scan-repeat.md) | 1.620× |

The short-field parser handles common varints, consecutive integer tags
and struct terminators directly. It still checks extended field IDs,
skipped fields, overflow and truncation. Only its repeat passed the strict
check. In the first run the sorted uncompressed PLAIN absent query with
both allocators tuned trailed at 0.947×. Neither reader decoded a page.

The index reader now checks runs of eight-byte bounds and two-byte
nonnegative counts before decoding them in batches. Mixed widths and
null pages still use the general bounds parser. Pooled ratios for the
previously trailing query reached 1.483× and 1.405×. The overall medians
are close to the short-field runs. The timings include shared-host noise.

| Policy | First leads | Median | Repeat leads | Repeat median |
|---|---:|---:|---:|---:|
| Default | 24/24 | 1.721× | 24/24 | 1.690× |
| Reuse | 24/24 | 1.604× | 24/24 | 1.625× |
| Both tuned | 24/24 | 1.605× | 24/24 | 1.598× |
| glibc only | 24/24 | 1.624× | 24/24 | 1.618× |

Both latest runs passed the strict check. The first led in all rounds
for 95 comparisons, the repeat for 94. All three individual losses used
permuted Snappy data. Each report lists the affected queries and policies.

## Segmented output

Use `python3 -m perf.compare --measure --segmented --cpu 6 --strict segments.csv`
for the additional fresh-output comparison. Both drivers keep complete row
groups together, target 524,288 values per column per read batch, and start
a new write segment after at least 4 MiB of input. Both reserve the same
capacities. The arrow-rs writer flushes before moving out the current
vector, keeping the file writer and its offsets live. The timed result owns
all batches or segments, with no file I/O and no joining. The harness
concatenates the last output and checks it byte for byte against each
driver's contiguous writer or the expected raw values. The original
contiguous gate stays independent.

## Variation across rounds

Run `python3 -m perf.report REVISION "CPU model"` to render both archived
CSVs as Markdown. It validates the same input dimensions and sample counts
as the strict checks, and requires both archives to use the same logical CPU.
Per-round wins are diagnostic. The acceptance threshold uses all measured
iterations, with the original per-process warmup excluded.

## Fresh output diagnostics

`python3 -m perf.growth --measure --cpu 6 samples.csv REVISION` runs
the two 64 MiB cases with direct reservation, staged growth and the
low-level arrow-rs driver with tuned glibc. Omit `--measure` to render
an archive. This separate experiment leaves the original matrices intact.
Each of three rounds rotates the first engine. All outputs are checked
byte for byte. Each process handles six warmups and twelve measured calls.

`Reservation::Grow` first requests 2 MiB minus 4 KiB for an empty buffer
with a final request of at least 16 MiB. The pinned Rattle allocator rounds
the first mapping to 2 MiB, which triggers a Linux transparent huge page
hint. Growth before filling may preserve that advice on remap. The final
capacity request matches direct reservation. Neither mode caches decoded
results. Memory pressure, fragmentation and host policy can make compaction
expensive. Inspect the worst sample including warmup alongside the median.
A low minor fault count alone does not establish huge page usage.

## Staged growth matrix

`python3 -m perf.compare --measure --growth --cpu 6 --strict growth-matrix.csv`
runs the same 40 comparisons with the fresh Rattle commands `grow-read`
and `grow-write`. This includes both stock and retained heap runs. The
reuse commands remain unchanged. The reader rejects samples from a different
reservation policy. Use `--growth` when checking the archived CSV as well.
The two policies have independent strict results.

## Physical FLOAT and DOUBLE

```sh
python3 -m perf.floats --measure --strict --cpu 6 .cache/floats.csv "$(git rev-parse HEAD)"
```

The [floating-point comparison](../reports/floats.md) uses the four allocation
profiles above. Each file holds one required FLOAT or DOUBLE leaf with 262,144
rows, one row group and one V2 page. PLAIN and BYTE_STREAM_SPLIT each run
with and without Snappy. Both writers omit CRCs, dictionaries, statistics
and page indexes. Each writer reserves the same initial output capacity.

The random fixture uses `Random(381).randbytes` and preserves all bits through
PyArrow buffers. Periodic values cycle from −64 through 63.5 in steps of 0.5.
The harness parses both files through the Apache IDL, checks sizes and page
counts, decompresses the values independently and verifies each byte lane.
It requires actual compression on every periodic Snappy page. PyArrow and
both low-level readers must preserve all original bytes from both writers.

Before timing a write, both engines decode the same PyArrow seed. parquet-rt
uses `PhysicalTable::write_v2` with physical bytes. The reference uses
`SerializedFileWriter` and typed columns with native float vectors. Schema
and writer property setup are outside the timer. Both readers time the
same arrow-rs file, including footer parsing and result construction.
The reuse profile retains read buffers or the output file vector. Transport
conversion and disk I/O are excluded. Every timed process returns its last
output for a byte comparison against the untimed result. Omit `--measure`
and supply the archived CSV and driver revision to regenerate the report.

The [baseline](https://github.com/relationalproof/parquet-rt/blob/0b1ec37d6561c144a948199038450cba3cafea5d/reports/floats.md)
led in 97 of 128 pooled comparisons. The 31 losses were all on split data.
The next build gathers bytes from fixed-width words and reconstructs a
tile of 128 words before appending its bytes. Measurements ran on a busy
shared host. Per-round results are included for any pooled or individual loss.

The rerun led in all 128 pooled comparisons and every individual round.
Output lengths and compression flags matched the baseline for each engine.
All 16 parquet-rt files were smaller than the arrow-rs files. Twelve had
only a 33-byte difference. Both writers compressed the four periodic Snappy
pages and stored the four random Snappy pages raw.

## Nullable binary columns

```sh
./run.sh --check-only
./perf/build-retained.sh
python3 -m perf.floats --binary --measure --strict --cpu 6 .cache/binary.csv "$(git rev-parse HEAD)"
```

The [binary matrix](../reports/binary.md) shares the physical I/O runner
and allocation policies with the floating-point tests. Each file has 65,536
rows, one optional leaf, one row group and eight V2 pages. Seed 958 selects
nulls with probability 0.2. Present values use random bytes from seed 381.
The periodic cases repeat a 256-value sequence. BYTE_ARRAY lengths cycle
through 0 to 31 in both cases. FIXED_LEN_BYTE_ARRAY has width 16. The
matrix pairs PLAIN and DELTA_LENGTH_BYTE_ARRAY for variable values, PLAIN
and BYTE_STREAM_SPLIT for fixed values, each with and without Snappy.

Both writers decode a shared seed before timing. They reserve the dense
PLAIN byte count plus 1/128 of that size and 4,096 bytes. Variable-length
values count four prefix bytes each. The readers use the same arrow-rs
file and time metadata parsing and native result construction. parquet-rt
owns compact bytes and u8 definition levels. Typed arrow-rs returns
`ByteArray` or `FixedLenByteArray` values with i16 levels. Reuse retains
the destination vectors. Payload ownership and per-value overhead differ
between APIs. Timing excludes transport conversion and disk I/O.

Before measuring, the runner checks the Apache Thrift headers, definition
levels and dense bytes, unpacks delta lengths, verifies split lanes and
reads each file with both engines and PyArrow. Full periodic Snappy pages
must be compressed. Every timed process also returns its last output for
byte comparison. Drop `--measure` and pass the archived CSV and driver
revision to replay the strict check.

On the shared host, parquet-rt led in all 128 pooled comparisons in
the [first measurement](../reports/binary.md) and [repeat](../reports/binary-repeat.md). The
table gives the median of 16 pooled throughput ratios per operation.
The only individual loss came in the second round of the repeat, at
0.959× for random fixed binary split writes without compression in
the glibc-only profile.

| Policy | Read | Read repeat | Write | Write repeat |
|---|---:|---:|---:|---:|
| Default | 4.730× | 4.395× | 3.670× | 3.860× |
| Reuse | 7.518× | 5.802× | 3.956× | 4.028× |
| Both tuned | 5.468× | 4.313× | 3.655× | 3.995× |
| glibc only | 5.019× | 4.195× | 3.439× | 3.896× |

Before sampling fixed binary payloads, random split writes with Snappy
and both allocators tuned measured
[1.031×](https://github.com/relationalproof/parquet-rt/blob/16980f9880956b8d877f78cdbe8019a9ed1a29b5/reports/binary.md)
and [0.984×](https://github.com/relationalproof/parquet-rt/blob/3d1ee8103bdbe1fb78733ded89b83da222d3d9a8/reports/binary.md).
The writer now probes three 8 KiB regions on payloads of at least 64 KiB.
The same case measured 2.041× and 2.698×. File lengths and compressed
page counts matched the earlier runs for each engine.

Both writers compressed all 32 periodic Snappy pages and all 16 random
variable-length Snappy pages. On random fixed binary values, parquet-rt
stored all 16 Snappy pages raw while arrow-rs compressed them. The 16
parquet-rt files were 0.16–54.73% smaller than the corresponding arrow-rs
files. The largest difference came from periodic fixed-length PLAIN with
Snappy.

## Mixed binary distributions

```sh
python3 -m perf.floats --binary-mixed --measure --strict --cpu 6 .cache/binary-mixed.csv "$(git rev-parse HEAD)"
```

The [mixed run](../reports/binary-mixed.md) and [repeat](../reports/binary-mixed-repeat.md)
use the binary setup above, including both buffers and allocator controls.
The input generator advances only for present values.

- In the skewed case, each BYTE_ARRAY value has a 1/128 chance of a length
  from 512 to 4,096 and otherwise uses 0 to 23 bytes. Both ranges are
  uniform. Fixed values draw from a pool of 32 with probability 0.9.
  The remaining values are fresh random bytes.
- In the prefix case, all values start with the eight bytes `acct-id/`.
  Random suffixes are 0 to 31 bytes for variable values or eight bytes
  for fixed values.

The [baseline](https://github.com/relationalproof/parquet-rt/blob/35d5b39ca2a3f8eceb6114ce296eceafd0b9e222/reports/binary-mixed.md)
led in 105 of 128 pooled comparisons. All 23 losses used Snappy.
The updated writer checks for common prefixes and repeated 16-byte
records at known value boundaries. It can keep long values in literal
runs when matching length prefixes. The reader handles short Snappy
commands and delta-length values with bounded fixed-size loads.

After those changes, [one run](https://github.com/relationalproof/parquet-rt/blob/8299792d66690ec8fcc6eb3b638366778986d084/reports/binary-mixed.md)
led in 126 comparisons and its [repeat](https://github.com/relationalproof/parquet-rt/blob/8299792d66690ec8fcc6eb3b638366778986d084/reports/binary-mixed-repeat.md)
led in 125. Remaining losses were all on prefix-heavy Snappy reads with
DELTA_LENGTH_BYTE_ARRAY. The next build reuses decompression scratch within
each chunk and reserves output for PLAIN and delta-length byte arrays using
the remaining uncompressed chunk size. The speculative reservation is capped
at the smaller of 4 MiB and the page limit. A short Snappy literal and its
following copy can now be decoded in the same iteration.

With scratch reuse, both the [next measurement](https://github.com/relationalproof/parquet-rt/blob/0b495f59854ca49d66041d631ebdfa862bb2e0a4/reports/binary-mixed.md)
and its [repeat](https://github.com/relationalproof/parquet-rt/blob/0b495f59854ca49d66041d631ebdfa862bb2e0a4/reports/binary-mixed-repeat.md)
led in 126 of 128 comparisons. The two losses in each run were still
prefix-heavy Snappy reads with DELTA_LENGTH_BYTE_ARRAY. The reader now
uses a mask to select the copy offset for short literal and copy pairs.
It checks the available history before copying.

On the shared host, the updated reader and writer led in all 128 pooled
comparisons in both runs. Each entry below is the median of 16 ratios
for one policy and operation. Both readers produce their native results
as described above.

| Policy | Read | Read repeat | Write | Write repeat |
|---|---:|---:|---:|---:|
| Default | 4.828× | 5.200× | 2.950× | 3.431× |
| Reuse | 6.636× | 8.340× | 3.748× | 3.791× |
| Both tuned | 4.013× | 4.984× | 3.304× | 4.282× |
| glibc only | 5.514× | 5.812× | 3.217× | 3.189× |

The narrowest pooled lead was 1.038× in the first run and 1.253× in
the repeat. In the first run, 126 comparisons led in all three rounds.
Two Snappy cases with DELTA_LENGTH_BYTE_ARRAY fell behind for one round
each. Skewed writes with default allocation measured 0.896× in round two
and prefix reads with only glibc tuned measured 0.993× in round three.
All 128 comparisons led in every round of the repeat.

Both runs produced identical file sizes and compressed page counts per
engine. Of 64 Snappy pages, parquet-rt compressed 49 and arrow-rs compressed
all 64. Of 16 files, 13 were smaller with parquet-rt by up to 1.89%.
The three larger files used shared prefixes and Snappy. The largest increase
was 3.26% on fixed-width PLAIN, at 582,134 bytes versus 563,774.

## Nullable FLOAT and DOUBLE

```sh
python3 -m perf.floats --nullable --measure --strict --cpu 6 .cache/nullable-floats.csv "$(git rev-parse HEAD)"
```

The [nullable matrix](../reports/nullable-floats.md) keeps the 16 type, input,
encoding and codec combinations above. Each file has one row group of
262,144 rows and 32 V2 pages of 8,192 rows. Seed 958 selects a null when
`randrange(5)` returns zero. The random and periodic value generators advance
only on present rows. The harness checks every decoded definition level,
dense value bit pattern, page boundary, encoding and size before timing.

Both APIs receive compact values and definition levels. The physical API uses
one u8 per level and stores dense floats as little-endian bytes. The typed
arrow-rs API uses i16 levels and native float vectors. Each engine decodes
the same seed before timing writes. The harness compares read results in
a common byte format after timing. Both readers use the same arrow-rs file.
The four allocation policies, initial file reservations and checksum settings
match the required-column comparison. These results include the work each
API does with its own in-memory representation.

On this shared machine both writers compressed all 128 periodic Snappy pages.
On the 128 random Snappy pages, parquet-rt stored raw values and arrow-rs
compressed them. The file sizes include the raw level streams. The 16 files
were 0.38–7.16% smaller with parquet-rt. The table reports the median of the
16 pooled ratios for each operation and profile.

| Profile | Read | Write |
|---|---:|---:|
| Default | 1.766× | 12.844× |
| Reuse | 2.103× | 14.691× |
| Both tuned | 1.816× | 12.861× |
| glibc only | 1.793× | 12.217× |

The [first run](https://github.com/relationalproof/parquet-rt/blob/2843e4b081c555e4d4746ca5923e8f337eb26d62/reports/nullable-floats.md)
led in all three rounds for every cell, with median read and write ratios of
1.84× and 11.78×. The published rerun after the integer index changes kept
the same file sizes and compression decisions. It led in all 128 pooled
cells and in all rounds for 127. The glibc-only uncompressed periodic DOUBLE
split read ranged from 0.899× to 1.664× with a pooled ratio of 1.003×.
Treat this result as close to a tie given the shared host.

## Compact INT64

Build the same two binaries as for the dense matrix. From the repository root
with the conformance dependencies installed, run

```sh
python3 -m perf.flat --measure --cpu 6 --strict .cache/flat.csv "$(git rev-parse HEAD)"
```

Omit `--measure` and supply the archived CSV and its driver revision to replay
the report. The strict check fails on any pooled tie or loss. The report also
counts cells that won in every individual round. Tests check the archive and
report without depending on runner speed.

Both sides accept compact non-null values and, for nullable inputs, a separate
i16 definition buffer. The default, reuse, both-tuned and glibc-only profiles
are identical to the dense matrix. With reuse, both readers keep the values and
levels buffers, and both writers keep their output vector. The benchmark includes
metadata parsing, page processing and result construction. It excludes transport
conversion, schema and writer property setup, file I/O and process startup.

| Case | Input | Encoding | Codec |
|---|---|---|---|
| nullable | Random signed INT64, 20% null probability | PLAIN | None |
| dictionary | Uniform integers from −32 through 31 | Dictionary | None |
| periodic-snappy | Row number modulo 256 | PLAIN | Snappy |
| random-snappy | Random signed INT64 | PLAIN | Snappy |
| nullable-dict-snappy | Uniform integers from −32 through 31, 20% null probability | Dictionary | Snappy |

Each case restarts the PRNG with seed 14. The harness inspects actual V1 page
boundaries, sizes, encodings, dictionary use and codec through the Apache IDL.
Both native readers and PyArrow check both writers before measurement. The last
output of each timed process must equal the reference bytes for that engine.
All readers time the same arrow-rs file. Compression ratios can differ across
writers, so the [report](../reports/flat.md) includes output sizes.

## Indexed compact INT64

```sh
./run.sh --check-only
./perf/build-retained.sh
python3 -m perf.flat --flat-indexed --measure --strict --cpu 6 .cache/flat-indexed.csv "$(git rev-parse HEAD)"
```

Repeat with `.cache/flat-indexed-repeat.csv`. To replay a report, omit
`--measure` and supply the published CSV and linked driver revision.
The [run](../reports/flat-indexed.md) and [repeat](../reports/flat-indexed-repeat.md)
use the [four allocation policies](#acceptance-matrix) on a busy shared host.
There are 24 inputs, two operations and four profiles. Each cell uses
three processes per engine, six warmups and twelve timed calls per process.

| Input | Columns | Rows | Rows per group | Rows per V2 page | Data pages per file |
|---|---:|---:|---:|---:|---:|
| Required or nullable | 1 | 262,144 | 65,536 | 8,192 | 32 |
| Mixed | 8 | 32,768 | 8,192 | 1,024 | 256 |

Mixed files alternate required and optional INT64, starting with required.
The CSV uses `optional=-1` for this shape. The other values are 0 for
required and 1 for nullable. Both writers receive identical dense values
and optional i16 definition levels. PLAIN and BYTE_STREAM_SPLIT share
random signed values. Dictionary values use 64 keys. DELTA_BINARY_PACKED
uses increasing values with steps of 1–16. Each runs with and without Snappy.

Before timing, the [layout check](../conformance/test_flat.py) parses
the headers and levels and the [index check](../conformance/flat_index.py)
recomputes exact chunk and page bounds, null counts, level histograms and
page locations from the input and page extents. Both low-level readers
and PyArrow read both files. Each timed write must reproduce that writer's
output bytes. Full reads share the arrow-rs file and return all columns
without loading the indexes. Output reuse retains values and levels for
reads and the serialized vector for writes. Disk I/O and output comparisons
are outside the timer.

Both writers enable page indexes and chunk statistics and disable CRCs,
Bloom filters and inline page statistics. parquet-rt writes level counts
even for zero maximum levels. arrow-rs omits those optional histograms and
includes legacy chunk extrema. In six required single-column cases
parquet-rt wrote 153 extra bytes per file, at most 0.111% larger. Its
other 18 files were smaller. V2 permits raw value bytes on individual
pages. The reports show how many data pages each writer compressed.
The timings include these choices. For example, on mixed delta input
with Snappy the writers compressed 15 and 128 of 256 pages respectively.

| Policy | Read | Repeat read | Write | Repeat write |
|---|---:|---:|---:|---:|
| Default | 1.959× | 2.003× | 3.886× | 4.217× |
| Reuse | 1.910× | 2.016× | 3.939× | 4.366× |
| Both tuned | 2.019× | 1.924× | 4.781× | 4.082× |
| glibc only | 1.959× | 1.919× | 3.813× | 4.524× |
| All | 1.959× | 1.964× | 3.950× | 4.355× |

Each policy row gives the median of 24 pooled arrow-rs time / parquet-rt
time ratios per operation. Both runs passed all 192 pooled comparisons.
The first led in every round for 190. The two exceptions were uncompressed
required split writes under the default policy at 0.853× in round one and
Snappy nullable split reads with only glibc tuned at 0.857× in round two.
The repeat led in every round for all 192 comparisons.

## Compact INT64 with V2 data pages

```sh
python3 -m perf.flat --flat-v2 --cpu 6 --strict --measure .cache/flat-v2.csv "$(git rev-parse HEAD)"
```

The [V2 matrix](../reports/flat-v2.md) uses the four allocation profiles above.
Each input has 262,144 rows in four groups, each with eight 8,192-row pages.
Both writers omit page CRCs, value statistics and indexes. Both readers time
the same typed arrow-rs file. Every case restarts the random generator with
seed 942. Nullable columns have 20% null probability. Nulls leave the dense
periodic and increasing sequences at their current position.

| Encoding | Random input | Second input |
|---|---|---|
| PLAIN | Signed INT64 | Cycle through 0–255 |
| RLE_DICTIONARY | Random values reduced to −32 through 31 | Cycle through 0–63 |
| DELTA_BINARY_PACKED | Signed INT64 | Increasing steps of 1–16 |
| BYTE_STREAM_SPLIT | Signed INT64 | Cycle through 0–255 |

Each row covers required and optional leaves, uncompressed and Snappy.
Before timing, the harness checks both writers with PyArrow and both native
readers, inspects every page through the Apache IDL and decodes the definition
levels independently. It also checks per-page null counts, encoding counts,
the delta block layout, and Snappy output lengths. Both writers must compress
every periodic Snappy data page. Other V2 pages can store raw values. The
report records actual compressed data page counts separately from file sizes,
which include dictionary pages and metadata.

The [first run](https://github.com/relationalproof/parquet-rt/blob/9ab4e4ac4c566ec3fb48bcbe2fbeaecd80de0b0d/reports/flat-v2.md)
led in 243 of 256 pooled cells. Twelve losses came from writing random
required values with Snappy and one from reading periodic dictionary values.
The revised writer samples the encoded value stream before attempting Snappy
on non-dictionary pages. This can miss matches. The reader reuses decoded
dictionary values only after comparing the entire packed run with its
candidate period. Both runs used CPU 6 on a busy shared machine.

The [second run](https://github.com/relationalproof/parquet-rt/blob/a171a2866aa14330749d941b3021c422060400f4/reports/flat-v2.md)
led in all 256 pooled cells and in all three rounds for 254.
Of 512 Snappy data pages, parquet-rt compressed 192 and arrow-rs compressed
352. The previous parquet-rt build compressed 273. Skipping those 81 pages
increased three delta files by 480, 484 and 6,663 bytes. Other sizes stayed
the same. Against arrow-rs, 31 of the 32 files were smaller. The nullable
periodic PLAIN file with Snappy was 4.60% larger.

The [latest run](../reports/flat-v2.md) checks the shared delta decoder
on CPU 6. All 32 file sizes and compressed page counts for each writer
matched the second run. The median read ratio fell from 2.08× to 1.84×
on the shared host. The write ratio went from 2.90× to 2.91×. All 256
pooled comparisons led, including the 32 delta reads and 32 delta writes.
Of the 256 comparisons, 255 led in every round. The exception was writing
uncompressed random required BYTE_STREAM_SPLIT values with reused buffers
at 0.912×, 1.238× and 1.192×.

| Profile | Median read ratio | Median write ratio |
|---|---:|---:|
| Default | 1.812× | 2.827× |
| Reuse | 1.774× | 3.015× |
| Both tuned | 1.875× | 3.067× |
| glibc only | 1.840× | 2.862× |

Each entry is the median of the 32 per-input ratios for that operation and
profile. Each ratio uses the median of 36 timed calls per engine.

## Dictionary fallback on compact INT64

```sh
python3 -m perf.flat --flat-fallback --cpu 6 --strict --measure .cache/flat-fallback.csv "$(git rev-parse HEAD)"
```

The [mixed-page run](../reports/flat-fallback.md) pairs required and optional
columns with ordered or seeded random keys, uncompressed or Snappy. The two
row groups have 131,072 rows each. Both writers limit a dictionary to 65,536
INT64 keys (512 KiB). Each row group has 16 V1 data pages of 8,192 rows.

* Four pages repeat 64 keys. The next eight cover exactly 65,536 keys.
* Three pages introduce additional keys. The final page reuses the first
  64 keys and must stay PLAIN.
* Nullable inputs replace every fifth value in the first four and first
  three PLAIN pages with nulls, leaving the first overflowing value present.

The Apache IDL check rejects a different dictionary length, page size or
switch point. Both readers consume the same arrow-rs file. Writers may
choose different index widths and level encodings. Both omit statistics,
indexes and CRCs. The four allocation policies and strict rule are unchanged.
LIST fallback on V1 and V2 is tested separately for interoperability.

The [first run](https://github.com/relationalproof/parquet-rt/blob/e78f7b810b4f6447a05ad5a266f010273c96faa8/reports/flat-fallback.md)
won all 32 pooled writes and lost all 32 reads. Subsequent changes include
decoding wide dictionary IDs in groups, borrowing dictionary payloads and
combining consecutive Snappy literal and copy commands. Writers select
index widths from the IDs used on each page.

## Varying the number of columns

The [width comparison](../reports/widths.md) uses the same required INT64
drivers and four policies as the dense comparison. Build both CLIs first.
The row group and page limits stay fixed at 8,192 and 1,024 rows. Varying
the width changes the number of groups, while the input remains 8 MiB with
128 chunks and 1,024 pages. The harness checks all nine reader and writer
pairs for each shape before timing the low-level API.

```sh
python3 -m perf.compare --widths --cpu 6 --strict --measure .cache/widths.csv
python3 -m perf.report --widths .cache/widths.csv "$(git rev-parse HEAD)" "$(lscpu | sed -n 's/^Model name: *//p')"
```

Omit `--measure` to validate an existing CSV. The width check requires its
own complete matrix and leaves the dense, segmented and growth checks intact.

Run the [column-major comparison](../reports/matrix.md) separately with
`--matrix` in place of `--widths` in both commands and a different CSV.
Both readers append columns to one vector, with the data already in
column-major order before the timer stops. The arrow-rs reader retains the
row group readers during a call. The Rattle reader records validated chunk
ranges before decoding. The write API is unchanged and timed again.

## Multi-column nullable INT64

With the stock and retained binaries built, run

```sh
python3 -m perf.flat --batch --cpu 6 --strict --measure .cache/nullable.csv "$(git rev-parse HEAD)"
```

The [batch comparison](../reports/nullable.md) uses the same timing boundaries,
allocator profiles, cross-reader checks and strict rule as the single column
comparison. Both writers receive compact non-null i64 values and per-column
i16 definitions. Profiles with reuse keep both vectors for each reader column
and the output byte vector for each writer. The input generator starts from
seed 14 for each case. It partitions 262,144 cells in column-major order into
2, 8, 32 or 128 columns with 20% null probability. PLAIN uses uniform signed
64-bit values. The dictionary cases use values from −32 through 31 and Snappy.

Every file has 128 column chunks and 512 data pages. Both writers are checked
for column paths, row counts, actual page encodings, codec, chunk offsets,
compressed and uncompressed sizes, and the absence of auxiliary indexes and
statistics. The batch CSV includes a column count and separate command names
so that replay rejects samples from the original single-column comparison.

## Nullable LIST of nullable INT64

Build the stock and retained binaries, then run

```sh
python3 -m perf.flat --lists --cpu 6 --strict --measure .cache/lists.csv "$(git rev-parse HEAD)"
```

The three cases use 131,072, 32,768 and 4,096 rows. Each file has four
equal row groups, each with one uncompressed V1 PLAIN page. Starting at
row zero, multiples of 17 are null lists. Remaining multiples of 13 are
empty. Other lists draw lengths uniformly from 1–3, 1–15 or 1–127,
respectively. The generator restarts at seed 75 per case. Each element
has 20% null probability and present values span signed INT64.

Both APIs consume or produce two i16 level buffers and a compact i64
vector. Row group splitting is timed. Transport conversion, input loading,
and the arrow-rs writer schema and properties are outside the timer.
Readers reserve space for the number of positions recorded in the footer.
The Rattle reader allows seven extra i16 slots per level stream for padding.
Writers reserve the same output capacity. Reuse keeps the three reader
vectors or the writer output buffer. Both readers check both files before
timing and decode the same arrow-rs file during measurement. PyArrow
checks nested values and the Apache IDL checks the actual page layout.
The four allocator profiles and strict median rule match the flat cases.

The [first LIST run](https://github.com/relationalproof/parquet-rt/blob/85c200d041e11132f196256fbc1cb4167c162e61/reports/lists.md)
recorded a short-list read loss in one round. The [current run](../reports/lists.md)
uses direct repetition unpacking and counts row starts during validation.
Both reports link to the corresponding driver and raw samples. CPU frequency
and other activity on the host can change between runs.

## LIST encoding and compression comparison

```sh
python3 -m perf.flat --list-codecs --cpu 6 --strict --measure .cache/list-codecs.csv "$(git rev-parse HEAD)"
```

The generator reuses the three LIST distributions above. For each length
range, it writes PLAIN and RLE_DICTIONARY with and without Snappy. It maps
present values to `(value mod 64) − 32` for the dictionary cases, preserving
the levels. Each column chunk contains one V1 data page. Dictionary chunks
also contain a PLAIN dictionary page. The layout check validates the key
count, page encodings, offsets, sizes, codec and row group boundaries for
both writers before timing. An unexpected fallback fails the run.

The 96 comparisons use the same four allocation policies and timing
boundaries as the original LIST run. PLAIN with Snappy may write diverse
values as one literal after compressing the levels. Compare output bytes
alongside the timings. This experiment excludes V2, checksums, DELTA and
BYTE_STREAM_SPLIT.

The [first encoding run](https://github.com/relationalproof/parquet-rt/blob/97d53f92641c6fe86bee390d652767d40ef323d8/reports/list-codecs.md)
includes one round where the short PLAIN Snappy read with reuse fell
behind. The follow-up reader borrows all-literal Snappy fragments on
PLAIN V1 LIST pages when both level streams fit in the first fragment.
It assembles split words across fragment boundaries and uses the standard
decoder for other Snappy streams. The timing protocol stays the same.

## Indexed V2 LIST of INT64

```sh
./run.sh --check-only
./perf/build-retained.sh
python3 -m perf.flat --list-indexed --measure --strict --cpu 6 .cache/list-indexed.csv "$(git rev-parse HEAD)"
```

Repeat with `.cache/list-indexed-repeat.csv`. Omit `--measure` and use
the archived CSV and linked revision to replay a report. The
[first run](../reports/list-indexed.md) and [repeat](../reports/list-indexed-repeat.md)
use the [four allocation policies](#acceptance-matrix) and the same
timing protocol as the other compact LIST comparisons. A fresh output
or reused vector holds the completed file. Reads return dense i64
values and both i16 level streams. Reuse retains all three vectors.

Both writers receive identical lists with nullable elements. Short
inputs have 131,072 rows with 1–3 elements in each nonempty list.
Long inputs have 4,096 rows with 1–127 elements. Each file has four
row groups of eight data pages. Page boundaries count whole lists.
PLAIN and BYTE_STREAM_SPLIT share random signed values. Dictionary
inputs reduce those values to 64 keys. DELTA_BINARY_PACKED uses
positive increments of 1–16. Each shape and encoding runs with
Snappy and without compression.

The [typed writer](../arrow/src/list.rs) enables page statistics and
offset indexes. Both writers omit CRCs and inline page statistics.
Both emit exact signed chunk bounds, null counts, page encoding
counts, level histograms, ColumnIndex and OffsetIndex. The arrow-rs
writer also emits legacy chunk extrema. Before timing, the
[wire checks](../conformance/list_index.py) compare both writers with
source rows and parsed page boundaries. PyArrow and both typed readers
decode each output. Timed reads use the same arrow-rs file and decode
the whole column without loading its indexes. Timed writes must reproduce
the corresponding writer's bytes. The [predicate experiment](#indexed-list-of-uint64-scans)
measures index parsing and pruning separately.

On these inputs all 16 parquet-rt files were smaller. With Snappy,
arrow-rs stored every data page compressed. parquet-rt stored uncompressed
values for PLAIN, dictionary IDs and split pages. It compressed 19 of 32
short-list delta pages and 23 of 32 long-list delta pages. V2 permits
that choice per page. The timings include these different compression
decisions. Dictionary pages use the column codec and are excluded from
the data page counts.

Both runs led in all 128 pooled comparisons. Each policy has 16 ratios
per operation. These medians compare arrow-rs time with parquet-rt time
on a busy shared host. Ratios above one favor parquet-rt.

| Policy | Read | Repeat read | Write | Repeat write |
|---|---:|---:|---:|---:|
| Default | 1.988× | 2.091× | 1.822× | 1.797× |
| Reuse | 2.288× | 2.220× | 1.828× | 1.836× |
| Both tuned | 2.123× | 2.179× | 1.857× | 1.952× |
| glibc only | 2.077× | 2.064× | 1.932× | 1.909× |
| All | 2.100× | 2.123× | 1.838× | 1.877× |

All 64 read comparisons led in every round in both runs. Writes led in
every round for 61 of 64 comparisons in the first run and 63 of 64
in the repeat. All four individual losses were on short lists. The
smallest pooled lead was 1.138× on a Snappy PLAIN write with both
allocators tuned in the repeat.

## V2 LIST value encodings

```sh
python3 -m perf.flat --list-v2 --cpu 6 --strict --measure .cache/list-v2.csv "$(git rev-parse HEAD)"
```

The V2 run uses the LIST row counts and four allocation policies above.
It times five cases for each length distribution. PLAIN, BYTE_STREAM_SPLIT
and random DELTA_BINARY_PACKED share the original signed INT64 values.
The increasing delta case starts at zero and adds 1 plus the low four bits
of each non-null input value. Nulls leave the accumulator unchanged. The
dictionary case maps the same values to 64 keys. All cases preserve level
positions and row boundaries.

Both writers emit one uncompressed V2 data page per group, without page
checksums, statistics or indexes. The arrow-rs driver uses PARQUET_2_0 with
explicit encodings. The Rattle driver selects `write_v2_without_crc`.
The Apache IDL checks page types, encodings, row and null counts, level
lengths, dictionary pages, offsets and byte counts before timing. It also
requires four 64-value miniblocks per INT64 delta block. Both
readers consume the same arrow-rs file. The usual `write_v2` method keeps
its page checksums. The next matrix enables Snappy.

The [initial V2 run](https://github.com/relationalproof/parquet-rt/blob/1269cac5a423188bff1cf0ed57b2ece481a048b1/reports/list-v2.md)
used one bit-packed run per level stream. In the [follow-up](https://github.com/relationalproof/parquet-rt/blob/780657afe5719db5b9c35c69b5a3f0b7f3dafe70/reports/list-v2.md)
the compact LIST writer considers hybrid RLE and bit packing for repetition levels on
pages averaging at least 24 positions per row. It reverts to a packed run
if the extra headers would make the stream larger. Definition levels and
the benchmark inputs stay unchanged.

In the [latest V2 run](../reports/list-v2.md), all 120 comparisons led
in each of three rounds. Each of the 15 files was smaller than its arrow-rs
counterpart. Compared with the follow-up run, parquet-rt output grew by
64 bytes for dictionary and 36 bytes otherwise. These differences match
the size of the page encoding counts now written in the four column chunks.

## Snappy V2 LIST value encodings

```sh
python3 -m perf.flat --list-v2-snappy --cpu 6 --strict --measure .cache/list-v2-snappy.csv "$(git rev-parse HEAD)"
```

The [Snappy run](../reports/list-v2-snappy.md) repeats the 15 V2 inputs above
with Snappy enabled. It adds 12 periodic cases across the same lengths and
four encodings. The counter advances only for non-null elements, cycling
through 0–255 for PLAIN, byte stream split and delta, and 0–63 for the
dictionary. Both writers must compress every periodic data page. This gives
96 comparisons with all data pages compressed and another 120 where the
writers can make different compression decisions.

The file codec alone cannot tell how many V2 data pages were compressed.
For each page the driver reads the compression flag (true if absent),
skips the two level streams and checks the length of the value section,
using PyArrow's Snappy decoder for compressed values. The CSV records the
count of compressed data pages in the actual file used by each operation.
Both read timings use the arrow-rs file. Write timings use each engine's own
output. Dictionary pages use the column codec and are excluded from the count.
Both writers still omit page CRCs, indexes and statistics.

The [first run](https://github.com/relationalproof/parquet-rt/blob/e93aa5d485e84082eb9be0a193e4a224bf17ce86/reports/list-v2-snappy.md)
led in 204 of 216 pooled comparisons. All twelve losses were periodic
delta reads. Wrapping from 255 back to zero makes the difference between
the minimum and maximum deltas 256, which needs nine bits. The updated
decoder reads groups of eight residuals from two overlapping words for
widths 9–16. The PLAIN reader also borrows large Snappy literals after the
V2 level streams. Other Snappy commands still use the block decoder.

The [previous Snappy run](https://github.com/relationalproof/parquet-rt/blob/780657afe5719db5b9c35c69b5a3f0b7f3dafe70/reports/list-v2-snappy.md)
and the [latest](../reports/list-v2-snappy.md) both led in all 216
comparisons in every round. CPU, arrow-rs sizes and the number of
compressed data pages per file matched. All 27 parquet-rt files remained
smaller than arrow-rs output. The largest increase over the prior run was
2,118 bytes (1.29%) on periodic PLAIN lists of 1–3 elements.

The table summarizes the latest [uncompressed](../reports/list-v2.md)
and [Snappy](../reports/list-v2-snappy.md) runs. Each entry is the median
of the pooled arrow-rs to parquet-rt time ratios across 15 or 27 inputs.
These runs measure complete LIST reads and writes with compact level
buffers. They exclude selective predicates.

| Profile | Uncompressed read | Uncompressed write | Snappy read | Snappy write |
|---|---:|---:|---:|---:|
| Default | 1.871× | 4.056× | 2.003× | 2.892× |
| Reuse | 1.880× | 4.410× | 2.001× | 2.909× |
| Both tuned | 1.891× | 3.789× | 1.977× | 2.851× |
| glibc only | 1.811× | 3.832× | 1.981× | 2.921× |
| All | 1.866× | 3.907× | 1.982× | 2.901× |

## Dictionary fallback on LIST of INT64

```sh
python3 -m perf.flat --list-fallback --cpu 6 --strict --measure .cache/list-fallback.csv "$(git rev-parse HEAD)"
```

The [LIST fallback comparison](../reports/list-fallback.md) uses the same
ordered and random values as the required flat fallback cases. Each data
page adds exactly 2,048 null elements to 8,192 present values. A fixed
seed selects null positions and cuts the resulting stream into lists.
Every seventeenth row within a page is null, starting with row zero.
Other rows whose index is divisible by thirteen hold an empty list.
The three shapes have 4,096, 1,024 and 128 rows per page. Every file has
two row groups with 16 whole-row data pages per group.

For each shape, both writers use V1 and V2 with and without Snappy, giving
24 inputs. Four buffer and allocator profiles and two operations yield
192 comparisons. The typed arrow-rs writer receives one batch per page
because the batch size counts level positions and the page limit counts
rows. Page boundaries are located inside the timed write for both engines.

Before timing, the harness checks the declared per-encoding page counts
against page headers, decodes both hybrid level streams and compares them
with the expected row boundaries and null positions. Each chunk must have
a 65,536-entry dictionary and switch to PLAIN on data page 13. Both engines
read the same arrow-rs file. Both writers omit value statistics, indexes
and CRCs. The compressed page counts exclude dictionary pages. When Snappy
is enabled all V1 bodies use it. V2 can leave the value bytes uncompressed
on individual pages, and the level streams always remain uncompressed.
