# Panel run on ibm_fez, 2026-12-18: 200 Y gates

Job `dci8j7u3bgfs73dn84o0`, submitted 2026-12-18T01:17:20+00:00 (UTC): 162 circuits of 1000 shots, every mapping starting once in each of |0> and |1>. The panel was picked 2026-12-18T01:16:52+00:00. The calibration's picks ran at 50, 100, 200, 400 gates, for break-even, and each of their codes, with no correction on its qubit, also at the length today's calibration predicted it breaks even at; the rest at 200.

Each circuit's error is predicted two ways: by a simulator built from the calibration saved just before the job (`ibm_fez_calibrations_2026-12-18T00_18_12Z.csv`, 1.0 hours before it was submitted), and by IBM's model (FakeFez, numbers from 2025-02-26), the noise model that ships with Qiskit, which is what a simulation of this machine uses without a fresh calibration.

An error is the chance of reading the wrong answer, averaged over the starting states. With 1000 shots, the machine's errors have shot noise of about ±0.006 (one standard deviation).

![predicted vs measured](plot.png)

## How far each prediction can be trusted

The calibration data simulator against IBM's model (FakeFez, numbers from 2025-02-26), over the mappings that ran at 200 gates. Order: the rank correlation between the prediction and the machine's errors (1 = the same order, 0 = unrelated), with a 95% range from resampling the mappings; a range that includes 0 means this run alone can't tell the prediction from guessing. The spread is the fairest test, since the picks are all predicted low. Level: how many times the predicted error the machine's was (the median over the option's mappings; 1 = right on average, above 1 = the machine was worse). Code or no correction: on how many of the codes' same-qubit pairs the prediction had the lower of the two right.

| check                                 | mappings | calibration data simulator |           IBM's model |
|---------------------------------------|---------:|---------------------------:|----------------------:|
| order: all mappings                   |       44 |       0.17 (-0.15 to 0.47) |  0.15 (-0.17 to 0.43) |
| order: the spread only                |       18 |        0.59 (0.13 to 0.85) |  0.12 (-0.41 to 0.64) |
| order: no correction                  |       22 |       0.08 (-0.41 to 0.49) | -0.08 (-0.51 to 0.36) |
| order: bit-flip                       |       11 |       0.64 (-0.00 to 0.93) |  0.63 (-0.08 to 1.00) |
| order: phase-flip                     |       11 |        0.66 (0.13 to 0.94) |  0.48 (-0.19 to 0.94) |
| level: no correction                  |       22 |                      1.05x |                 1.51x |
| level: bit-flip                       |       11 |                      2.30x |                 2.38x |
| level: phase-flip                     |       11 |                      1.80x |                 1.90x |
| code or no correction: which is lower |       22 |                right on 12 |           right on 11 |

## The codes against no correction on the same qubit

Each code mapping next to no correction on the qubit it was read out on. The code lowered the error when the difference (no correction minus the code) is above 0.

- bit-flip: lower than no correction on 3 of 11 on the machine (3 by more than two standard deviations), predicted on 7 of 11 by today's calibration and 5 of 11 by IBM's model
- phase-flip: lower than no correction on 4 of 11 on the machine (3 by more than two standard deviations), predicted on 6 of 11 by today's calibration and 3 of 11 by IBM's model

The spread of these errors split as in mapping_sweep.py: which placement, whether it uses the code, and the rest (the code's benefit changing from placement to placement).

| part of the spread                | calibration data simulator | machine |
|-----------------------------------|---------------------------:|--------:|
| bit-flip: which placement         |                        45% |     73% |
| bit-flip: code or no correction   |                         1% |      3% |
| bit-flip: the rest                |                        54% |     24% |
| phase-flip: which placement       |                        50% |     47% |
| phase-flip: code or no correction |                         1% |      1% |
| phase-flip: the rest              |                        49% |     51% |

## Break-even: the codes against no correction on the same qubit, by length

How much each code lowered the error against no correction on the qubit it is read out on (no correction minus the code, on the machine, ± one standard deviation of shot noise; above 0 the code did better), and the length from which the code stays better on the machine (counting the length its predicted break-even ran at too). One run is noisy; break-even across days comes from all_runs.csv.

| code       | mapping         | read out on | why it ran                                                           |       50 gates |      100 gates |      200 gates |      400 gates | pays off from |
|------------|-----------------|------------:|----------------------------------------------------------------------|---------------:|---------------:|---------------:|---------------:|--------------:|
| bit-flip   | (145, 146, 144) |         144 | best anywhere on 2026-12-18; best anywhere today                     | -0.016 ± 0.004 | -0.015 ± 0.005 | -0.021 ± 0.007 | -0.004 ± 0.010 |    not by 400 |
| phase-flip | (141, 140, 142) |         142 | best anywhere on 2026-12-18; best anywhere today                     | -0.033 ± 0.006 | -0.032 ± 0.006 | -0.031 ± 0.007 | -0.022 ± 0.007 |    not by 400 |
| bit-flip   | (8, 7, 9)       |           9 | protects best qubit on 2026-12-18 (1); protects best qubit today (1) | -0.033 ± 0.006 | -0.055 ± 0.008 | -0.010 ± 0.008 | -0.058 ± 0.010 |    not by 400 |
| bit-flip   | (9, 7, 8)       |           9 | protects best qubit on 2026-12-18 (2); protects best qubit today (2) | -0.035 ± 0.006 | -0.060 ± 0.008 | -0.032 ± 0.009 | -0.106 ± 0.010 |    not by 400 |
| bit-flip   | (7, 8, 9)       |           9 | protects best qubit on 2026-12-18 (3); protects best qubit today (3) | -0.050 ± 0.007 | -0.046 ± 0.007 | -0.029 ± 0.009 | -0.059 ± 0.010 |    not by 400 |
| phase-flip | (8, 7, 9)       |           9 | protects best qubit on 2026-12-18 (1); protects best qubit today (1) | -0.039 ± 0.007 | -0.034 ± 0.007 | -0.008 ± 0.008 | -0.063 ± 0.010 |    not by 400 |
| phase-flip | (9, 7, 8)       |           9 | protects best qubit on 2026-12-18 (2); protects best qubit today (2) | -0.042 ± 0.007 | -0.044 ± 0.007 | -0.041 ± 0.009 | -0.099 ± 0.010 |    not by 400 |
| phase-flip | (7, 8, 9)       |           9 | protects best qubit on 2026-12-18 (3); protects best qubit today (3) | -0.054 ± 0.007 | -0.055 ± 0.008 | -0.044 ± 0.009 | -0.059 ± 0.010 |    not by 400 |

Where each prediction said each of the calibration's code picks would start beating no correction on its qubit, read off error curves worked out from 0 to 1000 gates, and what the machine did at the length today's calibration predicted (the code and no correction on its qubit both ran there). The prediction says the code and no correction are level there, so if the code was lower on the machine, it broke even sooner than predicted, and if higher, later or not at all. The probe's break-even (probe_model.py) comes from the probe run in the same job: each qubit's readout error and per-gate flip chance, and the code's own error at its shortest length.

| code       | mapping         | read out on | the calibration data simulator predicted |       on the machine there (broke even...) | IBM's model (FakeFez, numbers from 2025-02-26) predicted | the probe predicted |
|------------|-----------------|------------:|-----------------------------------------:|-------------------------------------------:|---------------------------------------------------------:|--------------------:|
| bit-flip   | (8, 7, 9)       |           9 |                              not by 1000 |                                          - |                                                229 gates |           127 gates |
| bit-flip   | (9, 7, 8)       |           9 |                              not by 1000 |                                          - |                                                308 gates |           136 gates |
| bit-flip   | (7, 8, 9)       |           9 |                              not by 1000 |                                          - |                                                352 gates |           339 gates |
| bit-flip   | (145, 146, 144) |         144 |                                 23 gates | -0.018 ± 0.004 at 23: later, or not at all |                                                124 gates |            35 gates |
| phase-flip | (8, 7, 9)       |           9 |                              not by 1000 |                                          - |                                              not by 1000 |           106 gates |
| phase-flip | (9, 7, 8)       |           9 |                              not by 1000 |                                          - |                                              not by 1000 |           114 gates |
| phase-flip | (7, 8, 9)       |           9 |                              not by 1000 |                                          - |                                              not by 1000 |           147 gates |
| phase-flip | (141, 140, 142) |         142 |                                 43 gates | -0.035 ± 0.006 at 43: later, or not at all |                                                 57 gates |           282 gates |

## Qiskit's pick, and the calibration's

For each option, the error each pick measured at 200 gates and where it came among the option's mappings that ran: the mapping Qiskit's noise-aware layout (VF2PostLayout) picked today; the calibration's pick today (the best qubit for no correction, a code's best placement anywhere); and the calibration's pick on the day the panel was picked, which runs every time.

| option        | Qiskit's pick today                  | the calibration's today                   | the calibration's on day 1                | lowest measured |
|---------------|--------------------------------------|-------------------------------------------|-------------------------------------------|----------------:|
| no correction | Fez 6: 0.0445, 5th lowest of 22      | Fez 9: 0.0690, 11th lowest of 22          | Fez 9: 0.0690, 11th lowest of 22          |          0.0305 |
| bit-flip      | (5, 6, 4): 0.1315, 11th lowest of 11 | (145, 146, 144): 0.0575, 2nd lowest of 11 | (145, 146, 144): 0.0575, 2nd lowest of 11 |          0.0470 |
| phase-flip    | (5, 6, 4): 0.1130, 10th lowest of 11 | (141, 140, 142): 0.0665, 4th lowest of 11 | (141, 140, 142): 0.0665, 4th lowest of 11 |          0.0525 |

## Every mapping that ran at 200 gates

| option        | mapping         | why it ran                                                           | read out on | calibration data simulator | IBM's model |         machine |
|---------------|-----------------|----------------------------------------------------------------------|------------:|---------------------------:|------------:|----------------:|
| no correction | Fez 9           | best qubit on 2026-12-18; best qubit today                           |           9 |                     0.0147 |      0.0306 | 0.0690 ± 0.0057 |
| bit-flip      | (8, 7, 9)       | protects best qubit on 2026-12-18 (1); protects best qubit today (1) |           9 |                     0.0262 |      0.0329 | 0.0785 ± 0.0060 |
| bit-flip      | (9, 7, 8)       | protects best qubit on 2026-12-18 (2); protects best qubit today (2) |           9 |                     0.0310 |      0.0389 | 0.1010 ± 0.0067 |
| bit-flip      | (7, 8, 9)       | protects best qubit on 2026-12-18 (3); protects best qubit today (3) |           9 |                     0.0323 |      0.0420 | 0.0980 ± 0.0066 |
| bit-flip      | (145, 146, 144) | best anywhere on 2026-12-18; best anywhere today                     |         144 |                     0.0188 |      0.0292 | 0.0575 ± 0.0052 |
| no correction | Fez 144         | same qubit as bit-flip (145, 146, 144)                               |         144 |                     0.0847 |      0.0373 | 0.0360 ± 0.0042 |
| phase-flip    | (8, 7, 9)       | protects best qubit on 2026-12-18 (1); protects best qubit today (1) |           9 |                     0.0424 |      0.0402 | 0.0765 ± 0.0059 |
| phase-flip    | (9, 7, 8)       | protects best qubit on 2026-12-18 (2); protects best qubit today (2) |           9 |                     0.0472 |      0.0461 | 0.1095 ± 0.0069 |
| phase-flip    | (7, 8, 9)       | protects best qubit on 2026-12-18 (3); protects best qubit today (3) |           9 |                     0.0486 |      0.0493 | 0.1130 ± 0.0071 |
| phase-flip    | (141, 140, 142) | best anywhere on 2026-12-18; best anywhere today                     |         142 |                     0.0233 |      0.0314 | 0.0665 ± 0.0055 |
| no correction | Fez 142         | same qubit as phase-flip (141, 140, 142)                             |         142 |                     0.0575 |      0.0628 | 0.0350 ± 0.0041 |
| no correction | Fez 6           | Qiskit's pick on 2026-12-18; Qiskit's pick today                     |           6 |                     0.0433 |      0.0500 | 0.0445 ± 0.0046 |
| bit-flip      | (5, 6, 4)       | Qiskit's pick on 2026-12-18; Qiskit's pick today                     |           4 |                     0.0571 |      0.0581 | 0.1315 ± 0.0075 |
| phase-flip    | (5, 6, 4)       | Qiskit's pick on 2026-12-18; Qiskit's pick today                     |           4 |                     0.0585 |      0.0588 | 0.1130 ± 0.0070 |
| no correction | Fez 91          | spread 1 of 6                                                        |          91 |                     0.0324 |      0.0352 | 0.0585 ± 0.0052 |
| no correction | Fez 109         | spread 2 of 6                                                        |         109 |                     0.0502 |      0.0636 | 0.0930 ± 0.0065 |
| no correction | Fez 117         | spread 3 of 6                                                        |         117 |                     0.0606 |      0.0372 | 0.0610 ± 0.0054 |
| no correction | Fez 40          | spread 4 of 6                                                        |          40 |                     0.0748 |      0.0484 | 0.0575 ± 0.0052 |
| no correction | Fez 92          | spread 5 of 6                                                        |          92 |                     0.0901 |      0.0496 | 0.0665 ± 0.0056 |
| no correction | Fez 100         | spread 6 of 6                                                        |         100 |                     0.1562 |      0.0225 | 0.2420 ± 0.0096 |
| bit-flip      | (131, 138, 132) | spread 1 of 6                                                        |         132 |                     0.0291 |      0.0353 | 0.0980 ± 0.0066 |
| bit-flip      | (122, 124, 123) | spread 2 of 6                                                        |         122 |                     0.0357 |      0.0464 | 0.0470 ± 0.0047 |
| bit-flip      | (53, 52, 39)    | spread 3 of 6                                                        |          39 |                     0.0425 |      0.0305 | 0.0865 ± 0.0063 |
| bit-flip      | (136, 142, 143) | spread 4 of 6                                                        |         136 |                     0.0535 |      0.0315 | 0.0935 ± 0.0065 |
| bit-flip      | (93, 79, 73)    | spread 5 of 6                                                        |          73 |                     0.0738 |      0.0441 | 0.1065 ± 0.0069 |
| bit-flip      | (82, 96, 83)    | spread 6 of 6                                                        |          82 |                     0.1965 |      0.0802 | 0.1110 ± 0.0070 |
| phase-flip    | (107, 106, 108) | spread 1 of 6                                                        |         108 |                     0.0343 |      0.5000 | 0.0575 ± 0.0052 |
| phase-flip    | (124, 125, 117) | spread 2 of 6                                                        |         117 |                     0.0411 |      0.0333 | 0.0525 ± 0.0050 |
| phase-flip    | (88, 97, 87)    | spread 3 of 6                                                        |          88 |                     0.0487 |      0.0425 | 0.0565 ± 0.0051 |
| phase-flip    | (100, 101, 116) | spread 4 of 6                                                        |         116 |                     0.0596 |      0.0662 | 0.1125 ± 0.0071 |
| phase-flip    | (54, 53, 52)    | spread 5 of 6                                                        |          52 |                     0.0821 |      0.0771 | 0.0930 ± 0.0065 |
| phase-flip    | (150, 149, 151) | spread 6 of 6                                                        |         151 |                     0.2055 |      0.1600 | 0.3285 ± 0.0105 |
| no correction | Fez 4           | same qubit as bit-flip (5, 6, 4)                                     |           4 |                     0.0588 |      0.0408 | 0.1985 ± 0.0089 |
| no correction | Fez 132         | same qubit as bit-flip (131, 138, 132)                               |         132 |                     0.0413 |      0.0510 | 0.0410 ± 0.0044 |
| no correction | Fez 122         | same qubit as bit-flip (122, 124, 123)                               |         122 |                     0.0706 |      0.0554 | 0.0750 ± 0.0059 |
| no correction | Fez 39          | same qubit as bit-flip (53, 52, 39)                                  |          39 |                     0.1156 |      0.0382 | 0.0305 ± 0.0038 |
| no correction | Fez 136         | same qubit as bit-flip (136, 142, 143)                               |         136 |                     0.2002 |      0.0451 | 0.0700 ± 0.0057 |
| no correction | Fez 73          | same qubit as bit-flip (93, 79, 73)                                  |          73 |                     0.0899 |      0.0349 | 0.0765 ± 0.0059 |
| no correction | Fez 82          | same qubit as bit-flip (82, 96, 83)                                  |          82 |                     0.0237 |      0.0512 | 0.1395 ± 0.0077 |
| no correction | Fez 108         | same qubit as phase-flip (107, 106, 108)                             |         108 |                     0.0910 |      0.0498 | 0.1560 ± 0.0081 |
| no correction | Fez 88          | same qubit as phase-flip (88, 97, 87)                                |          88 |                     0.1057 |      0.0458 | 0.0450 ± 0.0046 |
| no correction | Fez 116         | same qubit as phase-flip (100, 101, 116)                             |         116 |                     0.0603 |      0.0388 | 0.0815 ± 0.0061 |
| no correction | Fez 52          | same qubit as phase-flip (54, 53, 52)                                |          52 |                     0.0770 |      0.0389 | 0.1595 ± 0.0082 |
| no correction | Fez 151         | same qubit as phase-flip (150, 149, 151)                             |         151 |                     0.0528 |      0.0521 | 0.0695 ± 0.0057 |

## QPU time

IBM charged 49.0 s of QPU time for the job.

## What one run can't show

- One day. Whether a mapping's error, and how well it was predicted, hold from day to day needs the other runs: all_runs.csv has them all.
- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk, leakage, errors that build up the same way on every gate (a slightly wrong rotation), and drift during the day. Where the machine is worse than predicted, these are the likely reasons.
