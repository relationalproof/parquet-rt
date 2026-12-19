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
