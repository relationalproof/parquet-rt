# Indexed compact V2 INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/bd29bc909990951c7f4099f045aeacbd785a3ba4) · [Raw nanoseconds](../results/flat-indexed.csv) · [Reproduction](../perf/README.md)

AMD RYZEN AI MAX+ 395 w/ Radeon 8060S. 262,144 cells, four row groups and eight V2 pages per column per group on CPU 6.
Both readers use the same arrow-rs file. Values are compact and optional columns
carry one i16 definition level per row. Mixed files alternate four required columns
with four nullable columns. Single-column inputs have 262,144 rows, mixed inputs 32,768.
The writers emit chunk statistics and both page indexes, without CRCs or inline page statistics.
The wire check compares source values, nulls, bounds, level counts and actual page locations.
Full reads decode all columns without loading the indexes. The readers share the arrow-rs file.
PLAIN and split use the same random values. Dictionary inputs have 64 keys and delta inputs
increase by 1–16. Nullable columns have 20% null probability. The codec pairs share inputs.
Each ratio is the arrow-rs median time divided by the parquet-rt median.
Each engine ran 3 processes per cell with 6 warmups and 12 timed calls each. Ratios above 1 favor parquet-rt.

| Case | Operation | Default | Reuse | Both tuned | glibc only |
|---|---|---:|---:|---:|---:|
| required indexed PLAIN random none | read | 1.587× | 1.520× | 1.759× | 1.680× |
| required indexed PLAIN random none | write | 2.189× | 2.344× | 2.373× | 2.206× |
| required indexed PLAIN random snappy | read | 1.637× | 1.569× | 1.555× | 1.620× |
| required indexed PLAIN random snappy | write | 2.718× | 2.609× | 2.633× | 2.622× |
| required indexed dict random none | read | 1.418× | 1.639× | 1.716× | 1.730× |
| required indexed dict random none | write | 1.798× | 1.729× | 1.764× | 1.753× |
| required indexed dict random snappy | read | 1.731× | 1.563× | 1.522× | 1.709× |
| required indexed dict random snappy | write | 1.773× | 1.745× | 1.776× | 1.693× |
| required indexed delta increasing none | read | 1.740× | 1.873× | 1.932× | 1.748× |
| required indexed delta increasing none | write | 4.085× | 4.271× | 4.563× | 4.234× |
| required indexed delta increasing snappy | read | 1.849× | 1.858× | 1.844× | 1.814× |
| required indexed delta increasing snappy | write | 4.664× | 4.785× | 4.999× | 4.416× |
| required indexed split random none | read | 2.134× | 1.552× | 1.485× | 1.506× |
| required indexed split random none | write | 1.219× | 1.220× | 1.320× | 1.272× |
| required indexed split random snappy | read | 1.522× | 1.467× | 1.465× | 1.441× |
| required indexed split random snappy | write | 1.448× | 1.416× | 1.437× | 1.427× |
| nullable indexed PLAIN random none | read | 1.600× | 2.258× | 2.027× | 2.098× |
| nullable indexed PLAIN random none | write | 10.406× | 7.615× | 8.238× | 8.142× |
| nullable indexed PLAIN random snappy | read | 1.741× | 1.705× | 2.010× | 2.314× |
| nullable indexed PLAIN random snappy | write | 8.150× | 9.872× | 11.653× | 10.212× |
| nullable indexed dict random none | read | 2.083× | 1.933× | 1.888× | 2.099× |
| nullable indexed dict random none | write | 9.270× | 3.370× | 6.510× | 7.012× |
| nullable indexed dict random snappy | read | 1.974× | 1.859× | 2.066× | 2.262× |
| nullable indexed dict random snappy | write | 5.427× | 5.366× | 5.980× | 5.407× |
| nullable indexed delta increasing none | read | 1.945× | 2.001× | 2.100× | 1.953× |
| nullable indexed delta increasing none | write | 12.085× | 11.452× | 13.752× | 14.520× |
| nullable indexed delta increasing snappy | read | 1.988× | 2.032× | 2.132× | 1.787× |
| nullable indexed delta increasing snappy | write | 9.523× | 13.274× | 11.469× | 7.182× |
| nullable indexed split random none | read | 1.827× | 1.875× | 1.857× | 1.914× |
| nullable indexed split random none | write | 3.686× | 3.526× | 3.186× | 3.812× |
| nullable indexed split random snappy | read | 1.841× | 1.887× | 1.939× | 1.815× |
| nullable indexed split random snappy | write | 3.346× | 4.290× | 5.421× | 3.372× |
| mixed indexed PLAIN random none | read | 5.321× | 2.201× | 2.458× | 2.312× |
| mixed indexed PLAIN random none | write | 7.831× | 7.625× | 7.466× | 7.113× |
| mixed indexed PLAIN random snappy | read | 3.222× | 2.257× | 2.474× | 2.123× |
| mixed indexed PLAIN random snappy | write | 7.006× | 7.076× | 7.040× | 7.285× |
| mixed indexed dict random none | read | 3.168× | 2.178× | 2.265× | 2.111× |
| mixed indexed dict random none | write | 3.292× | 3.028× | 3.103× | 3.222× |
| mixed indexed dict random snappy | read | 2.703× | 2.198× | 2.514× | 2.631× |
| mixed indexed dict random snappy | write | 2.433× | 2.688× | 3.286× | 3.051× |
| mixed indexed delta increasing none | read | 3.424× | 2.150× | 2.402× | 2.333× |
| mixed indexed delta increasing none | write | 9.208× | 6.300× | 8.081× | 8.235× |
| mixed indexed delta increasing snappy | read | 3.198× | 2.558× | 2.607× | 2.622× |
| mixed indexed delta increasing snappy | write | 5.574× | 4.603× | 5.823× | 3.814× |
| mixed indexed split random none | read | 5.200× | 2.258× | 2.393× | 2.903× |
| mixed indexed split random none | write | 3.123× | 2.693× | 2.772× | 3.014× |
| mixed indexed split random snappy | read | 4.044× | 2.551× | 2.678× | 1.966× |
| mixed indexed split random snappy | write | 3.177× | 3.607× | 2.405× | 3.016× |

parquet-rt led in **192/192** pooled cells and in all rounds for **190/192** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| required indexed PLAIN random none | read | 46.1 | 73.2 |
| required indexed PLAIN random none | write | 104.2 | 228.2 |
| required indexed PLAIN random snappy | read | 46.6 | 76.3 |
| required indexed PLAIN random snappy | write | 104.4 | 283.9 |
| required indexed dict random none | read | 226.8 | 321.7 |
| required indexed dict random none | write | 802.2 | 1442.8 |
| required indexed dict random snappy | read | 235.7 | 408.1 |
| required indexed dict random snappy | write | 875.0 | 1551.6 |
| required indexed delta increasing none | read | 168.3 | 292.8 |
| required indexed delta increasing none | write | 260.2 | 1062.9 |
| required indexed delta increasing snappy | read | 155.7 | 287.9 |
| required indexed delta increasing snappy | write | 221.1 | 1031.3 |
| required indexed split random none | read | 151.5 | 323.3 |
| required indexed split random none | write | 692.9 | 844.7 |
| required indexed split random snappy | read | 147.2 | 224.1 |
| required indexed split random snappy | write | 681.2 | 986.1 |
| nullable indexed PLAIN random none | read | 188.6 | 301.9 |
| nullable indexed PLAIN random none | write | 212.1 | 2207.0 |
| nullable indexed PLAIN random snappy | read | 261.0 | 454.4 |
| nullable indexed PLAIN random snappy | write | 205.1 | 1671.3 |
| nullable indexed dict random none | read | 377.5 | 786.2 |
| nullable indexed dict random none | write | 823.9 | 7637.1 |
| nullable indexed dict random snappy | read | 385.4 | 760.6 |
| nullable indexed dict random snappy | write | 902.9 | 4899.6 |
| nullable indexed delta increasing none | read | 288.4 | 560.8 |
| nullable indexed delta increasing none | write | 337.5 | 4078.4 |
| nullable indexed delta increasing snappy | read | 285.2 | 566.9 |
| nullable indexed delta increasing snappy | write | 331.1 | 3152.7 |
| nullable indexed split random none | read | 285.6 | 521.6 |
| nullable indexed split random none | write | 691.1 | 2547.4 |
| nullable indexed split random snappy | read | 330.2 | 607.8 |
| nullable indexed split random snappy | write | 627.6 | 2099.6 |
| mixed indexed PLAIN random none | read | 128.4 | 683.0 |
| mixed indexed PLAIN random none | write | 180.5 | 1413.7 |
| mixed indexed PLAIN random snappy | read | 160.6 | 517.6 |
| mixed indexed PLAIN random snappy | write | 215.3 | 1508.6 |
| mixed indexed dict random none | read | 309.4 | 980.1 |
| mixed indexed dict random none | write | 831.9 | 2738.3 |
| mixed indexed dict random snappy | read | 354.8 | 958.8 |
| mixed indexed dict random snappy | write | 1105.3 | 2688.8 |
| mixed indexed delta increasing none | read | 282.2 | 966.3 |
| mixed indexed delta increasing none | write | 372.6 | 3431.0 |
| mixed indexed delta increasing snappy | read | 245.1 | 783.8 |
| mixed indexed delta increasing snappy | write | 594.3 | 3312.3 |
| mixed indexed split random none | read | 277.2 | 1441.2 |
| mixed indexed split random none | write | 952.2 | 2973.6 |
| mixed indexed split random snappy | read | 260.5 | 1053.6 |
| mixed indexed split random snappy | write | 948.2 | 3012.7 |

## Output bytes

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| required indexed PLAIN random none | 2,099,958 | 2,099,805 |
| required indexed PLAIN random snappy | 2,099,958 | 2,099,805 |
| required indexed dict random none | 201,545 | 201,876 |
| required indexed dict random snappy | 200,553 | 200,900 |
| required indexed delta increasing none | 139,143 | 138,990 |
| required indexed delta increasing snappy | 139,143 | 138,990 |
| required indexed split random none | 2,099,958 | 2,099,805 |
| required indexed split random snappy | 2,099,958 | 2,099,805 |
| nullable indexed PLAIN random none | 1,713,416 | 1,720,046 |
| nullable indexed PLAIN random snappy | 1,713,416 | 1,720,238 |
| nullable indexed dict random none | 195,277 | 202,277 |
| nullable indexed dict random snappy | 194,284 | 201,460 |
| nullable indexed delta increasing none | 145,364 | 151,994 |
| nullable indexed delta increasing snappy | 145,364 | 152,366 |
| nullable indexed split random none | 1,713,416 | 1,720,046 |
| nullable indexed split random snappy | 1,713,416 | 1,720,238 |
| mixed indexed PLAIN random none | 1,924,677 | 1,927,359 |
| mixed indexed PLAIN random snappy | 1,924,677 | 1,927,999 |
| mixed indexed dict random none | 232,000 | 234,842 |
| mixed indexed dict random snappy | 224,063 | 227,663 |
| mixed indexed delta increasing none | 163,163 | 165,846 |
| mixed indexed delta increasing snappy | 162,984 | 166,484 |
| mixed indexed split random none | 1,924,677 | 1,927,359 |
| mixed indexed split random snappy | 1,924,677 | 1,927,999 |

## Speed by input family

The median and minimum summarize pooled ratios within each row.

| Inputs | Operation | Pooled wins | Wins in all rounds | Median | Minimum |
|---|---|---:|---:|---:|---:|
| required | read | 32/32 | 32/32 | 1.638× | 1.418× |
| required | write | 32/32 | 31/32 | 1.994× | 1.219× |
| nullable | read | 32/32 | 31/32 | 1.949× | 1.600× |
| nullable | write | 32/32 | 32/32 | 7.398× | 3.186× |
| mixed | read | 32/32 | 32/32 | 2.494× | 1.966× |
| mixed | write | 32/32 | 32/32 | 3.710× | 2.405× |

## Snappy-compressed data pages out of 32 (single) or 256 (mixed)

| Case | parquet-rt | arrow-rs |
|---|---:|---:|
| required indexed PLAIN random none | 0 | 0 |
| required indexed PLAIN random snappy | 0 | 0 |
| required indexed dict random none | 0 | 0 |
| required indexed dict random snappy | 0 | 0 |
| required indexed delta increasing none | 0 | 0 |
| required indexed delta increasing snappy | 0 | 0 |
| required indexed split random none | 0 | 0 |
| required indexed split random snappy | 0 | 0 |
| nullable indexed PLAIN random none | 0 | 0 |
| nullable indexed PLAIN random snappy | 0 | 32 |
| nullable indexed dict random none | 0 | 0 |
| nullable indexed dict random snappy | 0 | 32 |
| nullable indexed delta increasing none | 0 | 0 |
| nullable indexed delta increasing snappy | 0 | 32 |
| nullable indexed split random none | 0 | 0 |
| nullable indexed split random snappy | 0 | 32 |
| mixed indexed PLAIN random none | 0 | 0 |
| mixed indexed PLAIN random snappy | 0 | 128 |
| mixed indexed dict random none | 0 | 0 |
| mixed indexed dict random snappy | 0 | 128 |
| mixed indexed delta increasing none | 0 | 0 |
| mixed indexed delta increasing snappy | 15 | 128 |
| mixed indexed split random none | 0 | 0 |
| mixed indexed split random snappy | 0 | 128 |

## Cases with a tie or loss in at least one round or overall

| Case | Operation | Profile | Round 1 | Round 2 | Round 3 |
|---|---|---|---:|---:|---:|
| required indexed split random none | write | default | 0.853× | 1.276× | 1.235× |
| nullable indexed split random snappy | read | glibc-only | 0.857× | 2.042× | 2.242× |
