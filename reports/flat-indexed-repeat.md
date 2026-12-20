# Indexed compact V2 INT64 versus typed arrow-rs

[Driver](https://github.com/relationalproof/parquet-rt/tree/bd29bc909990951c7f4099f045aeacbd785a3ba4) · [Raw nanoseconds](../results/flat-indexed-repeat.csv) · [Reproduction](../perf/README.md)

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
| required indexed PLAIN random none | read | 1.590× | 1.570× | 1.583× | 1.530× |
| required indexed PLAIN random none | write | 2.247× | 2.249× | 2.100× | 2.156× |
| required indexed PLAIN random snappy | read | 1.589× | 1.558× | 1.540× | 1.559× |
| required indexed PLAIN random snappy | write | 2.618× | 2.635× | 2.729× | 2.619× |
| required indexed dict random none | read | 1.652× | 1.507× | 1.670× | 1.626× |
| required indexed dict random none | write | 1.883× | 1.765× | 1.827× | 1.755× |
| required indexed dict random snappy | read | 1.677× | 1.650× | 1.871× | 1.670× |
| required indexed dict random snappy | write | 1.976× | 2.249× | 1.858× | 1.695× |
| required indexed delta increasing none | read | 1.722× | 1.743× | 1.690× | 1.801× |
| required indexed delta increasing none | write | 4.142× | 4.337× | 4.226× | 4.565× |
| required indexed delta increasing snappy | read | 1.640× | 1.610× | 1.641× | 1.654× |
| required indexed delta increasing snappy | write | 4.290× | 4.396× | 4.373× | 4.411× |
| required indexed split random none | read | 1.408× | 1.477× | 1.437× | 1.533× |
| required indexed split random none | write | 1.297× | 1.240× | 1.262× | 1.261× |
| required indexed split random snappy | read | 1.431× | 1.490× | 1.599× | 1.468× |
| required indexed split random snappy | write | 1.351× | 1.432× | 1.441× | 1.484× |
| nullable indexed PLAIN random none | read | 2.028× | 2.013× | 2.012× | 1.932× |
| nullable indexed PLAIN random none | write | 7.778× | 7.752× | 7.799× | 7.614× |
| nullable indexed PLAIN random snappy | read | 1.971× | 2.001× | 1.894× | 2.257× |
| nullable indexed PLAIN random snappy | write | 8.349× | 9.435× | 9.671× | 10.148× |
| nullable indexed dict random none | read | 1.961× | 2.413× | 1.967× | 1.812× |
| nullable indexed dict random none | write | 5.918× | 4.812× | 3.255× | 4.483× |
| nullable indexed dict random snappy | read | 2.111× | 2.019× | 1.989× | 1.924× |
| nullable indexed dict random snappy | write | 4.144× | 5.342× | 5.150× | 5.579× |
| nullable indexed delta increasing none | read | 2.006× | 2.093× | 1.962× | 1.914× |
| nullable indexed delta increasing none | write | 10.181× | 14.441× | 10.108× | 7.439× |
| nullable indexed delta increasing snappy | read | 2.318× | 2.085× | 1.906× | 1.965× |
| nullable indexed delta increasing snappy | write | 10.401× | 13.939× | 15.018× | 11.511× |
| nullable indexed split random none | read | 1.999× | 2.093× | 1.887× | 1.994× |
| nullable indexed split random none | write | 4.575× | 6.776× | 7.381× | 5.514× |
| nullable indexed split random snappy | read | 1.461× | 1.855× | 1.791× | 1.791× |
| nullable indexed split random snappy | write | 4.622× | 7.405× | 3.095× | 5.307× |
| mixed indexed PLAIN random none | read | 5.377× | 3.661× | 3.280× | 3.546× |
| mixed indexed PLAIN random none | write | 7.113× | 8.185× | 5.475× | 7.544× |
| mixed indexed PLAIN random snappy | read | 4.624× | 3.767× | 2.417× | 3.458× |
| mixed indexed PLAIN random snappy | write | 10.251× | 8.226× | 7.764× | 7.069× |
| mixed indexed dict random none | read | 3.252× | 2.344× | 2.587× | 2.375× |
| mixed indexed dict random none | write | 4.665× | 4.039× | 4.532× | 4.737× |
| mixed indexed dict random snappy | read | 3.483× | 2.332× | 2.259× | 2.370× |
| mixed indexed dict random snappy | write | 3.032× | 2.544× | 2.489× | 2.571× |
| mixed indexed delta increasing none | read | 3.045× | 2.126× | 2.217× | 2.161× |
| mixed indexed delta increasing none | write | 6.848× | 6.377× | 6.790× | 6.266× |
| mixed indexed delta increasing snappy | read | 3.419× | 2.545× | 2.197× | 2.182× |
| mixed indexed delta increasing snappy | write | 4.050× | 4.000× | 3.937× | 4.072× |
| mixed indexed split random none | read | 2.620× | 1.443× | 1.942× | 1.815× |
| mixed indexed split random none | write | 2.659× | 2.654× | 2.762× | 2.637× |
| mixed indexed split random snappy | read | 2.303× | 2.054× | 2.617× | 2.438× |
| mixed indexed split random snappy | write | 2.604× | 2.685× | 3.240× | 3.649× |

parquet-rt led in **192/192** pooled cells and in all rounds for **192/192** cells. The strict check requires every pooled cell.

## Default median time in microseconds

| Case | Operation | parquet-rt | arrow-rs |
|---|---|---:|---:|
| required indexed PLAIN random none | read | 46.0 | 73.1 |
| required indexed PLAIN random none | write | 103.8 | 233.2 |
| required indexed PLAIN random snappy | read | 40.4 | 64.1 |
| required indexed PLAIN random snappy | write | 110.9 | 290.3 |
| required indexed dict random none | read | 226.2 | 373.7 |
| required indexed dict random none | write | 829.5 | 1561.7 |
| required indexed dict random snappy | read | 232.2 | 389.4 |
| required indexed dict random snappy | write | 906.0 | 1790.4 |
| required indexed delta increasing none | read | 154.9 | 266.7 |
| required indexed delta increasing none | write | 248.1 | 1027.7 |
| required indexed delta increasing snappy | read | 156.7 | 256.9 |
| required indexed delta increasing snappy | write | 245.9 | 1054.8 |
| required indexed split random none | read | 142.0 | 199.9 |
| required indexed split random none | write | 616.0 | 799.0 |
| required indexed split random snappy | read | 143.6 | 205.5 |
| required indexed split random snappy | write | 638.7 | 862.7 |
| nullable indexed PLAIN random none | read | 180.6 | 366.2 |
| nullable indexed PLAIN random none | write | 210.6 | 1638.1 |
| nullable indexed PLAIN random snappy | read | 185.4 | 365.5 |
| nullable indexed PLAIN random snappy | write | 199.7 | 1667.6 |
| nullable indexed dict random none | read | 346.2 | 678.8 |
| nullable indexed dict random none | write | 793.0 | 4692.7 |
| nullable indexed dict random snappy | read | 333.1 | 703.0 |
| nullable indexed dict random snappy | write | 1057.1 | 4380.6 |
| nullable indexed delta increasing none | read | 271.8 | 545.4 |
| nullable indexed delta increasing none | write | 345.4 | 3516.6 |
| nullable indexed delta increasing snappy | read | 295.6 | 685.1 |
| nullable indexed delta increasing snappy | write | 327.0 | 3401.3 |
| nullable indexed split random none | read | 317.6 | 634.9 |
| nullable indexed split random none | write | 744.4 | 3405.9 |
| nullable indexed split random snappy | read | 428.6 | 626.2 |
| nullable indexed split random snappy | write | 737.0 | 3406.4 |
| mixed indexed PLAIN random none | read | 146.0 | 784.9 |
| mixed indexed PLAIN random none | write | 199.0 | 1415.1 |
| mixed indexed PLAIN random snappy | read | 156.4 | 723.4 |
| mixed indexed PLAIN random snappy | write | 386.3 | 3960.3 |
| mixed indexed dict random none | read | 306.9 | 997.9 |
| mixed indexed dict random none | write | 908.3 | 4237.0 |
| mixed indexed dict random snappy | read | 321.4 | 1119.7 |
| mixed indexed dict random snappy | write | 1149.0 | 3483.8 |
| mixed indexed delta increasing none | read | 231.7 | 705.4 |
| mixed indexed delta increasing none | write | 326.7 | 2237.3 |
| mixed indexed delta increasing snappy | read | 233.0 | 796.5 |
| mixed indexed delta increasing snappy | write | 537.5 | 2177.3 |
| mixed indexed split random none | read | 226.9 | 594.4 |
| mixed indexed split random none | write | 716.5 | 1905.0 |
| mixed indexed split random snappy | read | 237.7 | 547.6 |
| mixed indexed split random snappy | write | 750.0 | 1953.1 |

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
| required | read | 32/32 | 32/32 | 1.595× | 1.408× |
| required | write | 32/32 | 32/32 | 2.128× | 1.240× |
| nullable | read | 32/32 | 32/32 | 1.980× | 1.461× |
| nullable | write | 32/32 | 32/32 | 7.422× | 3.095× |
| mixed | read | 32/32 | 32/32 | 2.428× | 1.443× |
| mixed | write | 32/32 | 32/32 | 4.061× | 2.489× |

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
