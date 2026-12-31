# The probe checked on the calibration data simulator (ibm_fez)

Each code placement's break-even on the simulator (from its full error curves) against the probe model's (probe_model.py): from the exact probe errors, and with shot noise for 1000 shots (20 draws; the median). 'Within 20%' counts a placement the simulator says never breaks even by 1000 gates as right if the model says so too. 'By 400' is whether both agree the code breaks even by 400 gates.

| calibration                                   | code       | placements | break even by 1000 | exact: within 20% | within 50% | by 400 agrees | noisy: within 20% | within 50% | by 400 agrees |
|-----------------------------------------------|------------|-----------:|-------------------:|------------------:|-----------:|--------------:|------------------:|-----------:|--------------:|
| ibm_fez_calibrations_2026-11-13T16_27_59Z.csv | bit-flip   |        240 |                191 |              100% |       100% |           99% |               98% |       100% |           99% |
| ibm_fez_calibrations_2026-11-13T16_27_59Z.csv | phase-flip |        240 |                155 |               99% |       100% |           99% |               93% |        98% |           98% |
| ibm_fez_calibrations_2026-11-21T02_37_28Z.csv | bit-flip   |        240 |                194 |               97% |        97% |           99% |               95% |        98% |           99% |
| ibm_fez_calibrations_2026-11-21T02_37_28Z.csv | phase-flip |        240 |                170 |               98% |        98% |           99% |               95% |        98% |           99% |
| ibm_fez_calibrations_2026-12-18T00_18_12Z.csv | bit-flip   |        240 |                207 |               99% |        99% |          100% |               94% |        98% |          100% |
| ibm_fez_calibrations_2026-12-18T00_18_12Z.csv | phase-flip |        240 |                187 |               98% |        99% |          100% |               97% |        99% |          100% |

The ten placements the exact model misses most:

| calibration                    | code       | mapping         | simulator | model (exact) | model (noisy, 10-90%) |
|--------------------------------|------------|-----------------|----------:|--------------:|----------------------:|
| ibm_fez_calibrations_2026-11-2 | phase-flip | (148, 150, 149) |        29 |           109 |      119 (101 to 177) |
| ibm_fez_calibrations_2026-11-2 | phase-flip | (150, 149, 148) |        19 |            71 |        87 (67 to 132) |
| ibm_fez_calibrations_2026-11-2 | phase-flip | (149, 150, 148) |        18 |            68 |        84 (63 to 115) |
| ibm_fez_calibrations_2026-11-2 | bit-flip   | (148, 150, 149) |        27 |            88 |        98 (82 to 144) |
| ibm_fez_calibrations_2026-11-2 | bit-flip   | (150, 149, 148) |        18 |            57 |         69 (53 to 94) |
| ibm_fez_calibrations_2026-11-2 | bit-flip   | (149, 150, 148) |        17 |            55 |         70 (56 to 89) |
| ibm_fez_calibrations_2026-12-1 | phase-flip | (150, 149, 148) |        50 |           152 |      198 (147 to 414) |
| ibm_fez_calibrations_2026-12-1 | phase-flip | (149, 150, 148) |        46 |           141 |      231 (153 to 378) |
| ibm_fez_calibrations_2026-12-1 | phase-flip | (148, 150, 149) |        68 |           200 |      284 (177 to 424) |
| ibm_fez_calibrations_2026-12-1 | bit-flip   | (149, 150, 148) |        42 |           105 |      142 (101 to 199) |

