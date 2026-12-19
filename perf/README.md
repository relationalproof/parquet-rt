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
| 4 to <8 MiB | 16 | 10 |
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
