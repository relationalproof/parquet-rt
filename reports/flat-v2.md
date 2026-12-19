# Compact V2 INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/427301a39ef502e71f2d6ecbe644f3a40b515500) · [Raw nanoseconds](../results/flat-v2.csv) · [Reproduction](../perf/README.md)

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
| required PLAIN random none | read | 1.633× | 1.838× | 1.575× | 1.816× |
| required PLAIN random none | write | 1.406× | 1.420× | 1.430× | 1.269× |
| required PLAIN random snappy | read | 1.614× | 1.579× | 1.596× | 1.560× |
| required PLAIN random snappy | write | 0.190× | 0.192× | 0.192× | 0.178× |
| required PLAIN periodic none | read | 1.619× | 1.494× | 1.623× | 1.584× |
| required PLAIN periodic none | write | 1.358× | 1.430× | 1.391× | 1.366× |
| required PLAIN periodic snappy | read | 1.945× | 1.968× | 1.926× | 1.930× |
| required PLAIN periodic snappy | write | 2.057× | 1.925× | 1.926× | 1.943× |
| required dict random none | read | 1.665× | 1.685× | 1.661× | 1.681× |
| required dict random none | write | 1.742× | 1.780× | 1.593× | 1.752× |
| required dict random snappy | read | 1.706× | 1.658× | 1.659× | 1.785× |
| required dict random snappy | write | 1.709× | 1.602× | 1.522× | 1.790× |
| required dict periodic none | read | 1.019× | 1.038× | 1.072× | 0.981× |
| required dict periodic none | write | 1.777× | 1.662× | 1.617× | 1.680× |
| required dict periodic snappy | read | 1.012× | 1.087× | 1.049× | 1.072× |
| required dict periodic snappy | write | 1.793× | 1.620× | 1.601× | 1.716× |
| required delta random none | read | 1.417× | 1.601× | 1.281× | 1.372× |
| required delta random none | write | 5.473× | 5.894× | 5.359× | 6.323× |
| required delta random snappy | read | 1.344× | 1.325× | 1.291× | 1.231× |
| required delta random snappy | write | 0.766× | 0.826× | 0.769× | 0.703× |
| required delta increasing none | read | 1.540× | 1.385× | 1.702× | 1.679× |
| required delta increasing none | write | 4.911× | 4.353× | 3.894× | 4.040× |
| required delta increasing snappy | read | 1.818× | 1.676× | 1.835× | 1.699× |
| required delta increasing snappy | write | 1.947× | 2.121× | 1.911× | 1.809× |
| required split random none | read | 4.574× | 4.183× | 4.052× | 4.085× |
| required split random none | write | 1.112× | 1.120× | 1.201× | 1.160× |
| required split random snappy | read | 4.278× | 4.240× | 4.347× | 4.315× |
| required split random snappy | write | 0.565× | 0.570× | 0.566× | 0.512× |
| required split periodic none | read | 4.046× | 3.267× | 4.198× | 4.172× |
| required split periodic none | write | 1.080× | 1.105× | 1.139× | 1.099× |
| required split periodic snappy | read | 6.535× | 6.498× | 7.089× | 6.671× |
| required split periodic snappy | write | 1.179× | 1.177× | 1.174× | 1.170× |
| nullable PLAIN random none | read | 1.773× | 2.923× | 2.024× | 2.799× |
| nullable PLAIN random none | write | 7.048× | 6.904× | 7.034× | 6.448× |
| nullable PLAIN random snappy | read | 1.962× | 1.763× | 1.978× | 1.611× |
| nullable PLAIN random snappy | write | 1.976× | 1.773× | 1.758× | 1.780× |
| nullable PLAIN periodic none | read | 1.795× | 1.837× | 2.242× | 1.898× |
| nullable PLAIN periodic none | write | 6.575× | 6.800× | 6.198× | 7.307× |
| nullable PLAIN periodic snappy | read | 1.892× | 1.916× | 2.195× | 1.924× |
| nullable PLAIN periodic snappy | write | 6.393× | 7.577× | 5.416× | 5.773× |
| nullable dict random none | read | 1.313× | 1.834× | 2.044× | 1.977× |
| nullable dict random none | write | 2.900× | 3.697× | 3.100× | 2.599× |
| nullable dict random snappy | read | 1.968× | 2.133× | 2.064× | 2.044× |
| nullable dict random snappy | write | 3.110× | 2.893× | 2.050× | 2.942× |
| nullable dict periodic none | read | 2.109× | 1.538× | 1.473× | 1.542× |
| nullable dict periodic none | write | 3.036× | 4.130× | 4.920× | 3.296× |
| nullable dict periodic snappy | read | 1.570× | 1.572× | 1.462× | 1.516× |
| nullable dict periodic snappy | write | 2.383× | 3.591× | 3.054× | 3.206× |
| nullable delta random none | read | 1.707× | 2.067× | 1.600× | 1.620× |
| nullable delta random none | write | 6.870× | 8.290× | 6.663× | 9.271× |
| nullable delta random snappy | read | 1.783× | 1.618× | 1.774× | 1.726× |
| nullable delta random snappy | write | 1.593× | 1.705× | 1.668× | 1.549× |
| nullable delta increasing none | read | 1.833× | 2.149× | 1.831× | 1.685× |
| nullable delta increasing none | write | 6.713× | 7.555× | 6.748× | 7.245× |
| nullable delta increasing snappy | read | 2.021× | 2.136× | 1.765× | 1.800× |
| nullable delta increasing snappy | write | 4.277× | 4.566× | 4.405× | 6.573× |
| nullable split random none | read | 3.037× | 2.768× | 3.163× | 3.020× |
| nullable split random none | write | 3.192× | 2.958× | 3.170× | 3.172× |
| nullable split random snappy | read | 2.637× | 2.603× | 2.626× | 2.728× |
| nullable split random snappy | write | 1.697× | 1.736× | 1.615× | 1.316× |
| nullable split periodic none | read | 2.600× | 2.754× | 3.069× | 2.108× |
| nullable split periodic none | write | 3.029× | 3.392× | 2.713× | 2.821× |
| nullable split periodic snappy | read | 4.250× | 4.494× | 4.168× | 4.822× |
| nullable split periodic snappy | write | 2.938× | 2.851× | 3.047× | 2.923× |

parquet-rt led in **243/256** pooled cells and in all rounds for **237/256** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| required PLAIN random none | read | 37.8 | 61.7 |
| required PLAIN random none | write | 65.1 | 91.5 |
| required PLAIN random snappy | read | 44.0 | 71.0 |
| required PLAIN random snappy | write | 821.2 | 156.4 |
| required PLAIN periodic none | read | 44.3 | 71.7 |
| required PLAIN periodic none | write | 73.9 | 100.3 |
| required PLAIN periodic snappy | read | 114.8 | 223.4 |
| required PLAIN periodic snappy | write | 113.4 | 233.3 |
| required dict random none | read | 224.3 | 373.6 |
| required dict random none | write | 777.6 | 1354.8 |
| required dict random snappy | read | 224.8 | 383.5 |
| required dict random snappy | write | 804.3 | 1374.2 |
| required dict periodic none | read | 231.6 | 236.1 |
| required dict periodic none | write | 789.4 | 1402.6 |
| required dict periodic snappy | read | 248.9 | 251.8 |
| required dict periodic snappy | write | 890.1 | 1595.5 |
| required delta random none | read | 200.5 | 284.1 |
| required delta random none | write | 203.0 | 1110.8 |
| required delta random snappy | read | 189.2 | 254.4 |
| required delta random snappy | write | 1365.9 | 1046.9 |
| required delta increasing none | read | 156.3 | 240.7 |
| required delta increasing none | write | 152.1 | 747.2 |
| required delta increasing snappy | read | 150.9 | 274.3 |
| required delta increasing snappy | write | 490.8 | 955.5 |
| required split random none | read | 135.6 | 620.1 |
| required split random none | write | 592.4 | 658.5 |
| required split random snappy | read | 141.4 | 605.1 |
| required split random snappy | write | 1304.9 | 737.7 |
| required split periodic none | read | 144.5 | 584.7 |
| required split periodic none | write | 598.4 | 646.1 |
| required split periodic snappy | read | 190.5 | 1245.1 |
| required split periodic snappy | write | 638.0 | 752.4 |
| nullable PLAIN random none | read | 199.6 | 353.9 |
| nullable PLAIN random none | write | 191.1 | 1347.2 |
| nullable PLAIN random snappy | read | 196.7 | 386.0 |
| nullable PLAIN random snappy | write | 701.6 | 1386.6 |
| nullable PLAIN periodic none | read | 174.8 | 313.8 |
| nullable PLAIN periodic none | write | 182.9 | 1202.4 |
| nullable PLAIN periodic snappy | read | 232.4 | 439.6 |
| nullable PLAIN periodic snappy | write | 214.5 | 1371.5 |
| nullable dict random none | read | 347.1 | 455.8 |
| nullable dict random none | write | 701.2 | 2033.3 |
| nullable dict random snappy | read | 322.3 | 634.1 |
| nullable dict random snappy | write | 616.4 | 1916.8 |
| nullable dict periodic none | read | 275.1 | 580.2 |
| nullable dict periodic none | write | 843.8 | 2561.7 |
| nullable dict periodic snappy | read | 238.7 | 374.7 |
| nullable dict periodic snappy | write | 747.4 | 1780.7 |
| nullable delta random none | read | 218.2 | 372.6 |
| nullable delta random none | write | 246.8 | 1695.6 |
| nullable delta random snappy | read | 235.9 | 420.7 |
| nullable delta random snappy | write | 1001.0 | 1594.4 |
| nullable delta increasing none | read | 215.2 | 394.4 |
| nullable delta increasing none | write | 270.4 | 1815.0 |
| nullable delta increasing snappy | read | 254.5 | 514.3 |
| nullable delta increasing snappy | write | 471.0 | 2014.3 |
| nullable split random none | read | 256.6 | 779.5 |
| nullable split random none | write | 604.0 | 1928.2 |
| nullable split random snappy | read | 292.4 | 771.2 |
| nullable split random snappy | write | 1003.9 | 1703.5 |
| nullable split periodic none | read | 177.6 | 461.8 |
| nullable split periodic none | write | 451.1 | 1366.6 |
| nullable split periodic snappy | read | 316.2 | 1343.7 |
| nullable split periodic snappy | write | 644.0 | 1892.3 |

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
| required delta increasing snappy | 137,135 | 137,681 |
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
| nullable delta random snappy | 1,724,539 | 1,738,115 |
| nullable delta increasing none | 143,748 | 150,465 |
| nullable delta increasing snappy | 143,264 | 150,837 |
| nullable split random none | 1,711,746 | 1,718,464 |
| nullable split random snappy | 1,711,746 | 1,718,656 |
| nullable split periodic none | 1,711,746 | 1,718,464 |
| nullable split periodic snappy | 120,926 | 127,756 |

## Speed by input family

The median and minimum summarize pooled ratios within each row.

| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |
|---|---|---:|---:|---:|---:|
| required | read | 63/64 | 58/64 | 1.671× | 0.981× |
| required | write | 52/64 | 51/64 | 1.476× | 0.178× |
| nullable | read | 64/64 | 64/64 | 1.973× | 1.313× |
| nullable | write | 64/64 | 64/64 | 3.182× | 1.316× |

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
| required delta increasing snappy | 32 | 0 |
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
| nullable delta random snappy | 25 | 32 |
| nullable delta increasing none | 0 | 0 |
| nullable delta increasing snappy | 24 | 32 |
| nullable split random none | 0 | 0 |
| nullable split random snappy | 0 | 32 |
| nullable split periodic none | 0 | 0 |
| nullable split periodic snappy | 32 | 32 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| required PLAIN random snappy | write | default | 0.210× | 0.181× | 0.188× |
| required PLAIN random snappy | write | reuse | 0.196× | 0.199× | 0.189× |
| required PLAIN random snappy | write | both-tuned | 0.197× | 0.180× | 0.203× |
| required PLAIN random snappy | write | glibc-only | 0.192× | 0.181× | 0.184× |
| required dict periodic none | read | default | 1.039× | 1.021× | 0.967× |
| required dict periodic none | read | both-tuned | 1.289× | 1.028× | 0.924× |
| required dict periodic none | read | glibc-only | 0.964× | 1.023× | 0.982× |
| required dict periodic snappy | read | default | 0.890× | 1.020× | 1.052× |
| required dict periodic snappy | read | reuse | 1.170× | 1.228× | 0.723× |
| required dict periodic snappy | read | glibc-only | 1.068× | 0.935× | 1.048× |
| required delta random snappy | write | default | 0.672× | 0.790× | 0.819× |
| required delta random snappy | write | reuse | 0.761× | 0.908× | 0.763× |
| required delta random snappy | write | both-tuned | 0.845× | 0.769× | 0.700× |
| required delta random snappy | write | glibc-only | 0.713× | 0.645× | 0.807× |
| required split random none | write | reuse | 1.190× | 0.987× | 1.098× |
| required split random snappy | write | default | 0.518× | 0.632× | 0.558× |
| required split random snappy | write | reuse | 0.608× | 0.677× | 0.533× |
| required split random snappy | write | both-tuned | 0.545× | 0.571× | 0.543× |
| required split random snappy | write | glibc-only | 0.496× | 0.573× | 0.513× |
