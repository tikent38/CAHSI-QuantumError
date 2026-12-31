# The probe checked on the calibration data simulator (ibm_kingston)

Each code placement's break-even on the simulator (from its full error curves) against the probe model's (probe_model.py): from the exact probe errors, and with shot noise for 1000 shots (20 draws; the median). 'Within 20%' counts a placement the simulator says never breaks even by 1000 gates as right if the model says so too. 'By 400' is whether both agree the code breaks even by 400 gates.

| calibration                                        | code       | placements | break even by 1000 | exact: within 20% | within 50% | by 400 agrees | noisy: within 20% | within 50% | by 400 agrees |
|----------------------------------------------------|------------|-----------:|-------------------:|------------------:|-----------:|--------------:|------------------:|-----------:|--------------:|
| ibm_kingston_calibrations_2026-12-18T00_27_03Z.csv | bit-flip   |        240 |                234 |               99% |        99% |          100% |               94% |       100% |          100% |
| ibm_kingston_calibrations_2026-12-18T00_27_03Z.csv | phase-flip |        240 |                189 |               99% |        99% |           99% |               94% |        97% |           98% |
| ibm_kingston_calibrations_2026-12-18T01_48_22Z.csv | bit-flip   |        240 |                203 |               99% |        99% |           99% |               95% |        98% |           98% |
| ibm_kingston_calibrations_2026-12-18T01_48_22Z.csv | phase-flip |        240 |                158 |               99% |        99% |           99% |               94% |       100% |          100% |
| ibm_kingston_calibrations_2026-12-18T03_58_31Z.csv | bit-flip   |        240 |                204 |               98% |        99% |           99% |               93% |        99% |          100% |
| ibm_kingston_calibrations_2026-12-18T03_58_31Z.csv | phase-flip |        240 |                159 |              100% |       100% |          100% |               93% |        98% |           99% |
| ibm_kingston_calibrations_2026-12-19T01_06_25Z.csv | bit-flip   |        240 |                196 |               96% |        96% |          100% |               90% |        95% |           98% |
| ibm_kingston_calibrations_2026-12-19T01_06_25Z.csv | phase-flip |        240 |                163 |               97% |        97% |          100% |               89% |        96% |           99% |

The ten placements the exact model misses most:

| calibration                    | code       | mapping         | simulator | model (exact) | model (noisy, 10-90%) |
|--------------------------------|------------|-----------------|----------:|--------------:|----------------------:|
| ibm_kingston_calibrations_2026 | phase-flip | (113, 133, 119) |        10 |           139 |      173 (137 to 289) |
| ibm_kingston_calibrations_2026 | bit-flip   | (113, 133, 119) |        10 |           139 |      178 (139 to 340) |
| ibm_kingston_calibrations_2026 | phase-flip | (121, 123, 122) |        10 |           134 |      194 (128 to 319) |
| ibm_kingston_calibrations_2026 | bit-flip   | (121, 123, 122) |        10 |           129 |      228 (128 to 295) |
| ibm_kingston_calibrations_2026 | phase-flip | (133, 119, 113) |         8 |            81 |       102 (59 to 229) |
| ibm_kingston_calibrations_2026 | bit-flip   | (133, 119, 113) |         8 |            81 |       111 (66 to 198) |
| ibm_kingston_calibrations_2026 | phase-flip | (123, 122, 121) |         7 |            75 |       126 (78 to 208) |
| ibm_kingston_calibrations_2026 | phase-flip | (122, 123, 121) |         7 |            74 |       137 (74 to 232) |
| ibm_kingston_calibrations_2026 | phase-flip | (119, 133, 113) |         7 |            74 |       103 (59 to 158) |
| ibm_kingston_calibrations_2026 | bit-flip   | (119, 133, 113) |         7 |            74 |       100 (53 to 241) |

