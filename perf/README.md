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
