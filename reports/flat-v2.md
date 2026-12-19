# Compact V2 INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/0c80b1ed62eac87d04ebd4f6849b2be0f2eaeb8a) · [Raw nanoseconds](../results/flat-v2.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. One V2 leaf, 262,144 rows, 65,536 rows per group and 8,192 per page on CPU 6.
Both readers use the same arrow-rs file. Values are compact and optional columns
carry one i16 definition level per row. Both writers omit value statistics, indexes and CRCs.
The wire check verifies page boundaries, optional levels, null counts, encodings and page counts.
Nullable inputs have 20% null probability. PLAIN, split and delta share random signed INT64s.
Dictionary keys use 64 values. Increasing delta uses steps of 1–16. Periodic inputs cycle
through 0–255 (0–63 for dictionary) and advance only on present values.
Both writers compress all periodic Snappy data pages. Other pages may store raw values.
Compressed page counts exclude dictionaries. Definition levels always remain uncompressed.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| required PLAIN random none | read | 1.602× | 1.625× | 1.499× | 1.527× |
| required PLAIN random none | write | 1.459× | 1.428× | 1.665× | 1.314× |
| required PLAIN random snappy | read | 1.464× | 1.718× | 1.543× | 1.684× |
| required PLAIN random snappy | write | 2.001× | 2.099× | 2.064× | 2.049× |
| required PLAIN periodic none | read | 1.588× | 1.542× | 1.562× | 1.501× |
| required PLAIN periodic none | write | 1.383× | 1.433× | 1.437× | 1.421× |
| required PLAIN periodic snappy | read | 2.237× | 2.210× | 2.208× | 2.258× |
| required PLAIN periodic snappy | write | 1.965× | 1.949× | 1.935× | 1.962× |
| required dict random none | read | 2.494× | 2.082× | 1.920× | 1.923× |
| required dict random none | write | 1.219× | 2.057× | 1.663× | 2.134× |
| required dict random snappy | read | 1.861× | 1.293× | 1.918× | 1.893× |
| required dict random snappy | write | 1.729× | 1.976× | 1.618× | 1.730× |
| required dict periodic none | read | 3.612× | 3.545× | 2.865× | 3.910× |
| required dict periodic none | write | 1.206× | 1.803× | 1.628× | 1.849× |
| required dict periodic snappy | read | 3.421× | 3.132× | 3.404× | 3.418× |
| required dict periodic snappy | write | 1.906× | 1.870× | 1.369× | 1.913× |
| required delta random none | read | 1.490× | 1.696× | 1.538× | 1.629× |
| required delta random none | write | 5.494× | 4.852× | 6.222× | 7.282× |
| required delta random snappy | read | 1.255× | 1.483× | 1.416× | 1.477× |
| required delta random snappy | write | 6.670× | 5.808× | 5.329× | 5.368× |
| required delta increasing none | read | 1.775× | 1.713× | 2.116× | 1.773× |
| required delta increasing none | write | 4.720× | 5.107× | 4.942× | 4.693× |
| required delta increasing snappy | read | 1.429× | 1.748× | 1.730× | 2.082× |
| required delta increasing snappy | write | 4.837× | 4.799× | 6.078× | 5.318× |
| required split random none | read | 2.659× | 3.267× | 4.154× | 4.377× |
| required split random none | write | 1.052× | 1.132× | 1.116× | 1.220× |
| required split random snappy | read | 3.899× | 4.019× | 3.353× | 4.703× |
| required split random snappy | write | 1.058× | 1.204× | 1.453× | 1.174× |
| required split periodic none | read | 3.992× | 4.386× | 4.109× | 3.791× |
| required split periodic none | write | 1.247× | 1.200× | 1.113× | 1.109× |
| required split periodic snappy | read | 6.771× | 8.111× | 6.753× | 6.676× |
| required split periodic snappy | write | 1.247× | 1.195× | 1.189× | 1.186× |
| nullable PLAIN random none | read | 2.013× | 1.838× | 2.176× | 2.103× |
| nullable PLAIN random none | write | 10.048× | 6.489× | 7.585× | 7.000× |
| nullable PLAIN random snappy | read | 2.001× | 1.731× | 1.955× | 1.695× |
| nullable PLAIN random snappy | write | 8.772× | 7.989× | 9.501× | 7.959× |
| nullable PLAIN periodic none | read | 2.907× | 2.340× | 1.435× | 2.138× |
| nullable PLAIN periodic none | write | 8.000× | 9.423× | 7.638× | 8.123× |
| nullable PLAIN periodic snappy | read | 1.376× | 1.821× | 2.227× | 2.188× |
| nullable PLAIN periodic snappy | write | 8.854× | 6.400× | 4.860× | 5.792× |
| nullable dict random none | read | 1.591× | 1.788× | 1.886× | 2.254× |
| nullable dict random none | write | 2.682× | 2.195× | 3.529× | 4.196× |
| nullable dict random snappy | read | 1.858× | 1.975× | 2.507× | 1.489× |
| nullable dict random snappy | write | 3.618× | 3.001× | 3.028× | 3.848× |
| nullable dict periodic none | read | 2.613× | 2.385× | 2.590× | 3.228× |
| nullable dict periodic none | write | 4.122× | 3.614× | 3.167× | 3.921× |
| nullable dict periodic snappy | read | 2.456× | 2.581× | 2.323× | 2.600× |
| nullable dict periodic snappy | write | 2.123× | 3.488× | 3.231× | 3.554× |
| nullable delta random none | read | 1.773× | 1.783× | 1.806× | 1.869× |
| nullable delta random none | write | 8.146× | 7.740× | 7.853× | 7.694× |
| nullable delta random snappy | read | 1.721× | 1.686× | 1.771× | 1.801× |
| nullable delta random snappy | write | 9.561× | 8.515× | 9.917× | 7.920× |
| nullable delta increasing none | read | 2.016× | 1.988× | 1.987× | 1.952× |
| nullable delta increasing none | write | 10.948× | 7.482× | 7.453× | 7.458× |
| nullable delta increasing snappy | read | 2.001× | 1.960× | 2.025× | 2.005× |
| nullable delta increasing snappy | write | 8.042× | 8.372× | 7.595× | 8.392× |
| nullable split random none | read | 2.714× | 2.710× | 2.757× | 2.708× |
| nullable split random none | write | 2.864× | 2.986× | 2.836× | 2.840× |
| nullable split random snappy | read | 2.537× | 2.553× | 2.497× | 2.557× |
| nullable split random snappy | write | 2.834× | 2.874× | 2.856× | 2.925× |
| nullable split periodic none | read | 2.763× | 3.997× | 2.723× | 2.745× |
| nullable split periodic none | write | 2.871× | 3.016× | 2.881× | 2.850× |
| nullable split periodic snappy | read | 4.983× | 4.971× | 4.883× | 5.073× |
| nullable split periodic snappy | write | 2.711× | 2.775× | 2.735× | 2.817× |

parquet-rt led in **256/256** pooled cells and in all rounds for **254/256** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| required PLAIN random none | read | 37.8 | 60.5 |
| required PLAIN random none | write | 61.2 | 89.2 |
| required PLAIN random snappy | read | 46.4 | 68.0 |
| required PLAIN random snappy | write | 77.0 | 154.1 |
| required PLAIN periodic none | read | 38.0 | 60.4 |
| required PLAIN periodic none | write | 71.7 | 99.2 |
| required PLAIN periodic snappy | read | 77.8 | 174.0 |
| required PLAIN periodic snappy | write | 88.1 | 173.0 |
| required dict random none | read | 156.2 | 389.4 |
| required dict random none | write | 634.6 | 773.8 |
| required dict random snappy | read | 154.7 | 287.8 |
| required dict random snappy | write | 739.4 | 1278.3 |
| required dict periodic none | read | 47.6 | 172.0 |
| required dict periodic none | write | 646.2 | 779.3 |
| required dict periodic snappy | read | 51.8 | 177.2 |
| required dict periodic snappy | write | 431.7 | 822.9 |
| required delta random none | read | 129.0 | 192.2 |
| required delta random none | write | 206.2 | 1132.8 |
| required delta random snappy | read | 213.1 | 267.5 |
| required delta random snappy | write | 153.6 | 1024.3 |
| required delta increasing none | read | 111.7 | 198.4 |
| required delta increasing none | write | 144.6 | 682.5 |
| required delta increasing snappy | read | 154.6 | 220.8 |
| required delta increasing snappy | write | 147.6 | 713.9 |
| required split random none | read | 137.2 | 364.9 |
| required split random none | write | 544.7 | 573.3 |
| required split random snappy | read | 105.5 | 411.5 |
| required split random snappy | write | 560.8 | 593.3 |
| required split periodic none | read | 135.7 | 541.7 |
| required split periodic none | write | 520.4 | 648.9 |
| required split periodic snappy | read | 187.1 | 1266.8 |
| required split periodic snappy | write | 539.2 | 672.5 |
| nullable PLAIN random none | read | 199.9 | 402.2 |
| nullable PLAIN random none | write | 135.2 | 1358.9 |
| nullable PLAIN random snappy | read | 174.1 | 348.3 |
| nullable PLAIN random snappy | write | 131.9 | 1157.1 |
| nullable PLAIN periodic none | read | 113.2 | 329.2 |
| nullable PLAIN periodic none | write | 175.2 | 1401.3 |
| nullable PLAIN periodic snappy | read | 289.5 | 398.3 |
| nullable PLAIN periodic snappy | write | 171.6 | 1519.5 |
| nullable dict random none | read | 304.5 | 484.4 |
| nullable dict random none | write | 616.5 | 1653.3 |
| nullable dict random snappy | read | 244.0 | 453.5 |
| nullable dict random snappy | write | 483.9 | 1750.9 |
| nullable dict periodic none | read | 121.1 | 316.6 |
| nullable dict periodic none | write | 440.0 | 1813.5 |
| nullable dict periodic snappy | read | 140.3 | 344.5 |
| nullable dict periodic snappy | write | 714.7 | 1517.3 |
| nullable delta random none | read | 181.7 | 322.1 |
| nullable delta random none | write | 198.3 | 1615.5 |
| nullable delta random snappy | read | 211.0 | 363.2 |
| nullable delta random snappy | write | 201.2 | 1924.1 |
| nullable delta increasing none | read | 168.3 | 339.2 |
| nullable delta increasing none | write | 190.2 | 2082.3 |
| nullable delta increasing snappy | read | 170.7 | 341.7 |
| nullable delta increasing snappy | write | 190.0 | 1528.3 |
| nullable split random none | read | 170.8 | 463.7 |
| nullable split random none | write | 446.3 | 1278.0 |
| nullable split random snappy | read | 187.8 | 476.3 |
| nullable split random snappy | write | 456.3 | 1293.2 |
| nullable split periodic none | read | 165.5 | 457.4 |
| nullable split periodic none | write | 442.1 | 1269.6 |
| nullable split periodic snappy | read | 186.4 | 929.0 |
| nullable split periodic snappy | write | 477.6 | 1294.8 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| required PLAIN random none | 2,098,371 | 2,098,439 |
| required PLAIN random snappy | 2,098,371 | 2,098,439 |
| required PLAIN periodic none | 2,098,371 | 2,098,439 |
| required PLAIN periodic snappy | 129,409 | 129,411 |
| required dict random none | 200,016 | 200,566 |
| required dict random snappy | 199,024 | 199,590 |
| required dict periodic none | 200,016 | 200,566 |
| required dict periodic snappy | 13,232 | 14,708 |
| required delta random none | 2,113,171 | 2,113,239 |
| required delta random snappy | 2,113,171 | 2,113,239 |
| required delta increasing none | 137,615 | 137,681 |
| required delta increasing snappy | 137,615 | 137,681 |
| required split random none | 2,098,371 | 2,098,439 |
| required split random snappy | 2,098,371 | 2,098,439 |
| required split periodic none | 2,098,371 | 2,098,439 |
| required split periodic snappy | 107,617 | 107,747 |
| nullable PLAIN random none | 1,711,746 | 1,718,464 |
| nullable PLAIN random snappy | 1,711,746 | 1,718,656 |
| nullable PLAIN periodic none | 1,711,746 | 1,718,464 |
| nullable PLAIN periodic snappy | 156,149 | 149,276 |
| nullable dict random none | 193,660 | 200,747 |
| nullable dict random snappy | 192,667 | 199,930 |
| nullable dict periodic none | 193,660 | 200,747 |
| nullable dict periodic snappy | 44,378 | 52,503 |
| nullable delta random none | 1,731,202 | 1,737,920 |
| nullable delta random snappy | 1,731,202 | 1,738,115 |
| nullable delta increasing none | 143,748 | 150,465 |
| nullable delta increasing snappy | 143,748 | 150,837 |
| nullable split random none | 1,711,746 | 1,718,464 |
| nullable split random snappy | 1,711,746 | 1,718,656 |
| nullable split periodic none | 1,711,746 | 1,718,464 |
| nullable split periodic snappy | 120,926 | 127,756 |

## Speed by input family

The median and minimum summarize pooled ratios within each row.

| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |
|---|---|---:|---:|---:|---:|
| required | read | 64/64 | 63/64 | 2.002× | 1.255× |
| required | write | 64/64 | 63/64 | 1.766× | 1.052× |
| nullable | read | 64/64 | 64/64 | 2.121× | 1.376× |
| nullable | write | 64/64 | 64/64 | 4.528× | 2.123× |

## Snappy-compressed data pages out of 32

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| required PLAIN random none | 0 | 0 |
| required PLAIN random snappy | 0 | 0 |
| required PLAIN periodic none | 0 | 0 |
| required PLAIN periodic snappy | 32 | 32 |
| required dict random none | 0 | 0 |
| required dict random snappy | 0 | 0 |
| required dict periodic none | 0 | 0 |
| required dict periodic snappy | 32 | 32 |
| required delta random none | 0 | 0 |
| required delta random snappy | 0 | 0 |
| required delta increasing none | 0 | 0 |
| required delta increasing snappy | 0 | 0 |
| required split random none | 0 | 0 |
| required split random snappy | 0 | 0 |
| required split periodic none | 0 | 0 |
| required split periodic snappy | 32 | 32 |
| nullable PLAIN random none | 0 | 0 |
| nullable PLAIN random snappy | 0 | 32 |
| nullable PLAIN periodic none | 0 | 0 |
| nullable PLAIN periodic snappy | 32 | 32 |
| nullable dict random none | 0 | 0 |
| nullable dict random snappy | 0 | 32 |
| nullable dict periodic none | 0 | 0 |
| nullable dict periodic snappy | 32 | 32 |
| nullable delta random none | 0 | 0 |
| nullable delta random snappy | 0 | 32 |
| nullable delta increasing none | 0 | 0 |
| nullable delta increasing snappy | 0 | 32 |
| nullable split random none | 0 | 0 |
| nullable split random snappy | 0 | 32 |
| nullable split periodic none | 0 | 0 |
| nullable split periodic snappy | 32 | 32 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| required delta random snappy | read | both-tuned | 1.500× | 0.940× | 1.500× |
| required split random none | write | default | 1.120× | 1.252× | 0.964× |
