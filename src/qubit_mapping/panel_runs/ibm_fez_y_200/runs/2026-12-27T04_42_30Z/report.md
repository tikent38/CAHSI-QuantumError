# Panel run on ibm_fez, 2026-12-27: 200 Y gates

Job `dco9ede3bgfs73dvqalg`, submitted 2026-12-27T04:42:30+00:00 (UTC): 212 circuits of 1000 shots, every mapping starting once in each of |0> and |1>. The panel was picked 2026-12-18T01:16:52+00:00. The calibration's picks ran at 50, 100, 200, 400 gates, for break-even, and each of their codes, with no correction on its qubit, also at the length today's calibration predicted it breaks even at; the rest at 200.

Each circuit's error is predicted two ways: by a simulator built from the calibration saved just before the job (`ibm_fez_calibrations_2026-12-27T04_19_07Z.csv`, 0.4 hours before it was submitted), and by IBM's model (FakeFez, numbers from 2025-02-26), the noise model that ships with Qiskit, which is what a simulation of this machine uses without a fresh calibration.

An error is the chance of reading the wrong answer, averaged over the starting states. With 1000 shots, the machine's errors have shot noise of about ±0.006 (one standard deviation).

![predicted vs measured](plot.png)

## How far each prediction can be trusted

The calibration data simulator against IBM's model (FakeFez, numbers from 2025-02-26), over the mappings that ran at 200 gates. Order: the rank correlation between the prediction and the machine's errors (1 = the same order, 0 = unrelated), with a 95% range from resampling the mappings; a range that includes 0 means this run alone can't tell the prediction from guessing. The spread is the fairest test, since the picks are all predicted low. Level: how many times the predicted error the machine's was (the median over the option's mappings; 1 = right on average, above 1 = the machine was worse). Code or no correction: on how many of the codes' same-qubit pairs the prediction had the lower of the two right.

| check                                 | mappings | calibration data simulator |           IBM's model |
|---------------------------------------|---------:|---------------------------:|----------------------:|
| order: all mappings                   |       50 |       0.00 (-0.31 to 0.29) |  0.12 (-0.18 to 0.43) |
| order: the spread only                |       18 |       0.31 (-0.25 to 0.70) |  0.01 (-0.53 to 0.60) |
| order: no correction                  |       25 |      -0.17 (-0.61 to 0.29) | -0.19 (-0.56 to 0.25) |
| order: bit-flip                       |       12 |       0.10 (-0.53 to 0.69) |  0.50 (-0.20 to 0.93) |
| order: phase-flip                     |       13 |        0.70 (0.21 to 0.94) |  0.42 (-0.30 to 0.97) |
| level: no correction                  |       25 |                      1.31x |                 1.63x |
| level: bit-flip                       |       12 |                      3.08x |                 2.52x |
| level: phase-flip                     |       13 |                      1.81x |                 2.05x |
| code or no correction: which is lower |       25 |                right on 13 |           right on 14 |

## The codes against no correction on the same qubit

Each code mapping next to no correction on the qubit it was read out on. The code lowered the error when the difference (no correction minus the code) is above 0.

- bit-flip: lower than no correction on 2 of 12 on the machine (1 by more than two standard deviations), predicted on 6 of 12 by today's calibration and 6 of 12 by IBM's model
- phase-flip: lower than no correction on 4 of 13 on the machine (3 by more than two standard deviations), predicted on 6 of 13 by today's calibration and 3 of 13 by IBM's model

The spread of these errors split as in mapping_sweep.py: which placement, whether it uses the code, and the rest (the code's benefit changing from placement to placement).

| part of the spread                | calibration data simulator | machine |
|-----------------------------------|---------------------------:|--------:|
| bit-flip: which placement         |                        45% |     46% |
| bit-flip: code or no correction   |                         8% |     21% |
| bit-flip: the rest                |                        47% |     33% |
| phase-flip: which placement       |                        48% |     48% |
| phase-flip: code or no correction |                         2% |      4% |
| phase-flip: the rest              |                        50% |     47% |

## Break-even: the codes against no correction on the same qubit, by length

How much each code lowered the error against no correction on the qubit it is read out on (no correction minus the code, on the machine, ± one standard deviation of shot noise; above 0 the code did better), and the length from which the code stays better on the machine (counting the length its predicted break-even ran at too). One run is noisy; break-even across days comes from all_runs.csv.

| code       | mapping         | read out on | why it ran                                                           |       50 gates |      100 gates |      200 gates |      400 gates | pays off from |
|------------|-----------------|------------:|----------------------------------------------------------------------|---------------:|---------------:|---------------:|---------------:|--------------:|
| phase-flip | (141, 140, 142) |         142 | best anywhere on 2026-12-18                                          | -0.022 ± 0.006 | -0.030 ± 0.006 | -0.012 ± 0.006 | +0.009 ± 0.008 |           400 |
| bit-flip   | (145, 146, 144) |         144 | best anywhere on 2026-12-18                                          | -0.027 ± 0.005 | -0.017 ± 0.005 | -0.026 ± 0.006 | -0.042 ± 0.008 |    not by 400 |
| bit-flip   | (47, 46, 48)    |          48 | best anywhere today                                                  | -0.011 ± 0.007 | -0.028 ± 0.008 | -0.064 ± 0.009 | -0.134 ± 0.011 |    not by 400 |
| bit-flip   | (8, 7, 9)       |           9 | protects best qubit on 2026-12-18 (1); protects best qubit today (1) | -0.026 ± 0.007 | -0.028 ± 0.008 | -0.012 ± 0.008 | -0.036 ± 0.010 |    not by 400 |
| bit-flip   | (9, 7, 8)       |           9 | protects best qubit on 2026-12-18 (2); protects best qubit today (2) | -0.043 ± 0.007 | -0.040 ± 0.008 | -0.035 ± 0.009 | -0.072 ± 0.011 |    not by 400 |
| bit-flip   | (7, 8, 9)       |           9 | protects best qubit on 2026-12-18 (3); protects best qubit today (3) | -0.049 ± 0.007 | -0.045 ± 0.008 | -0.034 ± 0.009 | -0.016 ± 0.010 |    not by 400 |
| phase-flip | (8, 7, 9)       |           9 | protects best qubit on 2026-12-18 (1); protects best qubit today (1) | -0.033 ± 0.007 | -0.020 ± 0.008 | -0.032 ± 0.009 | -0.037 ± 0.010 |    not by 400 |
| phase-flip | (9, 7, 8)       |           9 | protects best qubit on 2026-12-18 (2); protects best qubit today (3) | -0.045 ± 0.007 | -0.036 ± 0.008 | -0.031 ± 0.009 | -0.060 ± 0.011 |    not by 400 |
| phase-flip | (7, 8, 9)       |           9 | protects best qubit on 2026-12-18 (3)                                | -0.049 ± 0.007 | -0.051 ± 0.008 | -0.032 ± 0.009 | -0.035 ± 0.010 |    not by 400 |
| phase-flip | (10, 11, 9)     |           9 | protects best qubit today (2)                                        | -0.028 ± 0.007 | -0.025 ± 0.008 | -0.021 ± 0.009 | -0.040 ± 0.011 |    not by 400 |
| phase-flip | (3, 4, 2)       |           2 | best anywhere today                                                  | -0.021 ± 0.009 | +0.035 ± 0.010 | +0.046 ± 0.010 | +0.139 ± 0.013 |            63 |

Where each prediction said each of the calibration's code picks would start beating no correction on its qubit, read off error curves worked out from 0 to 1000 gates, and what the machine did at the length today's calibration predicted (the code and no correction on its qubit both ran there). The prediction says the code and no correction are level there, so if the code was lower on the machine, it broke even sooner than predicted, and if higher, later or not at all. The probe's break-even (probe_model.py) comes from the probe run in the same job: each qubit's readout error and per-gate flip chance, and the code's own error at its shortest length.

| code       | mapping         | read out on | the calibration data simulator predicted |                              on the machine there (broke even...) | IBM's model (FakeFez, numbers from 2025-02-26) predicted | the probe predicted |
|------------|-----------------|------------:|-----------------------------------------:|------------------------------------------------------------------:|---------------------------------------------------------:|--------------------:|
| bit-flip   | (8, 7, 9)       |           9 |                              not by 1000 |                                                                 - |                                                229 gates |            70 gates |
| bit-flip   | (9, 7, 8)       |           9 |                              not by 1000 |                                                                 - |                                                308 gates |           121 gates |
| bit-flip   | (7, 8, 9)       |           9 |                              not by 1000 |                                                                 - |                                                352 gates |           143 gates |
| bit-flip   | (145, 146, 144) |         144 |                                 48 gates |                        -0.028 ± 0.005 at 48: later, or not at all |                                                124 gates |           161 gates |
| phase-flip | (8, 7, 9)       |           9 |                              not by 1000 |                                                                 - |                                              not by 1000 |            73 gates |
| phase-flip | (9, 7, 8)       |           9 |                              not by 1000 |                                                                 - |                                              not by 1000 |            93 gates |
| phase-flip | (7, 8, 9)       |           9 |                              not by 1000 |                                                                 - |                                              not by 1000 |           101 gates |
| phase-flip | (141, 140, 142) |         142 |                                 40 gates |                        -0.024 ± 0.006 at 40: later, or not at all |                                                 57 gates |           174 gates |
| bit-flip   | (47, 46, 48)    |          48 |                                 49 gates |                        -0.017 ± 0.007 at 49: later, or not at all |                                                140 gates |             3 gates |
| phase-flip | (10, 11, 9)     |           9 |                              not by 1000 |                                                                 - |                                              not by 1000 |            65 gates |
| phase-flip | (3, 4, 2)       |           2 |                                 63 gates | +0.012 ± 0.009 at 63: can't tell (within two standard deviations) |                                                220 gates |           103 gates |

## Qiskit's pick, and the calibration's

For each option, the error each pick measured at 200 gates and where it came among the option's mappings that ran: the mapping Qiskit's noise-aware layout (VF2PostLayout) picked today; the calibration's pick today (the best qubit for no correction, a code's best placement anywhere); and the calibration's pick on the day the panel was picked, which runs every time.

| option        | Qiskit's pick today                  | the calibration's today                 | the calibration's on day 1                | lowest measured |
|---------------|--------------------------------------|-----------------------------------------|-------------------------------------------|----------------:|
| no correction | Fez 50: 0.1265, 19th lowest of 25    | Fez 9: 0.0695, 11th lowest of 25        | Fez 9: 0.0695, 11th lowest of 25          |          0.0290 |
| bit-flip      | (5, 6, 4): 0.1495, 11th lowest of 12 | (47, 46, 48): 0.1325, 10th lowest of 12 | (145, 146, 144): 0.0555, 1st lowest of 12 |          0.0555 |
| phase-flip    | (5, 6, 4): 0.1400, 11th lowest of 13 | (3, 4, 2): 0.0940, 6th lowest of 13     | (141, 140, 142): 0.0455, 2nd lowest of 13 |          0.0400 |

## Every mapping that ran at 200 gates

| option        | mapping         | why it ran                                                           | read out on | calibration data simulator | IBM's model |         machine |
|---------------|-----------------|----------------------------------------------------------------------|------------:|---------------------------:|------------:|----------------:|
| no correction | Fez 9           | best qubit on 2026-12-18; best qubit today                           |           9 |                     0.0211 |      0.0306 | 0.0695 ± 0.0057 |
| bit-flip      | (8, 7, 9)       | protects best qubit on 2026-12-18 (1); protects best qubit today (1) |           9 |                     0.0271 |      0.0329 | 0.0810 ± 0.0061 |
| bit-flip      | (9, 7, 8)       | protects best qubit on 2026-12-18 (2); protects best qubit today (2) |           9 |                     0.0317 |      0.0389 | 0.1040 ± 0.0068 |
| bit-flip      | (7, 8, 9)       | protects best qubit on 2026-12-18 (3); protects best qubit today (3) |           9 |                     0.0323 |      0.0420 | 0.1030 ± 0.0068 |
| bit-flip      | (145, 146, 144) | best anywhere on 2026-12-18                                          |         144 |                     0.0279 |      0.0292 | 0.0555 ± 0.0051 |
| no correction | Fez 144         | same qubit as bit-flip (145, 146, 144)                               |         144 |                     0.0758 |      0.0373 | 0.0290 ± 0.0038 |
| phase-flip    | (8, 7, 9)       | protects best qubit on 2026-12-18 (1); protects best qubit today (1) |           9 |                     0.0506 |      0.0402 | 0.1015 ± 0.0067 |
| phase-flip    | (9, 7, 8)       | protects best qubit on 2026-12-18 (2); protects best qubit today (3) |           9 |                     0.0551 |      0.0461 | 0.1000 ± 0.0067 |
| phase-flip    | (7, 8, 9)       | protects best qubit on 2026-12-18 (3)                                |           9 |                     0.0559 |      0.0493 | 0.1010 ± 0.0067 |
| phase-flip    | (141, 140, 142) | best anywhere on 2026-12-18                                          |         142 |                     0.0231 |      0.0314 | 0.0455 ± 0.0047 |
| no correction | Fez 142         | same qubit as phase-flip (141, 140, 142)                             |         142 |                     0.0599 |      0.0628 | 0.0335 ± 0.0040 |
| no correction | Fez 6           | Qiskit's pick on 2026-12-18                                          |           6 |                     0.0292 |      0.0500 | 0.1495 ± 0.0080 |
| bit-flip      | (5, 6, 4)       | Qiskit's pick on 2026-12-18; Qiskit's pick today                     |           4 |                     0.0472 |      0.0581 | 0.1495 ± 0.0079 |
| phase-flip    | (5, 6, 4)       | Qiskit's pick on 2026-12-18; Qiskit's pick today                     |           4 |                     0.0612 |      0.0588 | 0.1400 ± 0.0077 |
| no correction | Fez 91          | spread 1 of 6                                                        |          91 |                     0.0317 |      0.0352 | 0.1600 ± 0.0082 |
| no correction | Fez 109         | spread 2 of 6                                                        |         109 |                     0.0503 |      0.0636 | 0.0845 ± 0.0062 |
| no correction | Fez 117         | spread 3 of 6                                                        |         117 |                     0.0712 |      0.0372 | 0.0555 ± 0.0051 |
| no correction | Fez 40          | spread 4 of 6                                                        |          40 |                     0.0729 |      0.0484 | 0.0520 ± 0.0050 |
| no correction | Fez 92          | spread 5 of 6                                                        |          92 |                     0.0827 |      0.0496 | 0.0725 ± 0.0058 |
| no correction | Fez 100         | spread 6 of 6                                                        |         100 |                     0.1221 |      0.0225 | 0.4095 ± 0.0110 |
| bit-flip      | (131, 138, 132) | spread 1 of 6                                                        |         132 |                     0.0240 |      0.0353 | 0.0795 ± 0.0060 |
| bit-flip      | (122, 124, 123) | spread 2 of 6                                                        |         122 |                     0.0387 |      0.0464 | 0.1940 ± 0.0088 |
| bit-flip      | (53, 52, 39)    | spread 3 of 6                                                        |          39 |                     0.0390 |      0.0305 | 0.0980 ± 0.0066 |
| bit-flip      | (136, 142, 143) | spread 4 of 6                                                        |         136 |                     0.0708 |      0.0315 | 0.0700 ± 0.0057 |
| bit-flip      | (93, 79, 73)    | spread 5 of 6                                                        |          73 |                     0.0610 |      0.0441 | 0.1315 ± 0.0075 |
| bit-flip      | (82, 96, 83)    | spread 6 of 6                                                        |          82 |                     0.0751 |      0.0802 | 0.1010 ± 0.0067 |
| phase-flip    | (107, 106, 108) | spread 1 of 6                                                        |         108 |                     0.0371 |      0.5000 | 0.0400 ± 0.0044 |
| phase-flip    | (124, 125, 117) | spread 2 of 6                                                        |         117 |                     0.0384 |      0.0333 | 0.0500 ± 0.0049 |
| phase-flip    | (88, 97, 87)    | spread 3 of 6                                                        |          88 |                     0.0592 |      0.0425 | 0.0705 ± 0.0057 |
| phase-flip    | (100, 101, 116) | spread 4 of 6                                                        |         116 |                     0.0710 |      0.0662 | 0.2100 ± 0.0091 |
| phase-flip    | (54, 53, 52)    | spread 5 of 6                                                        |          52 |                     0.0919 |      0.0771 | 0.0975 ± 0.0066 |
| phase-flip    | (150, 149, 151) | spread 6 of 6                                                        |         151 |                     0.2170 |      0.1600 | 0.2475 ± 0.0096 |
| no correction | Fez 4           | same qubit as bit-flip (5, 6, 4)                                     |           4 |                     0.0526 |      0.0408 | 0.0625 ± 0.0054 |
| no correction | Fez 132         | same qubit as bit-flip (131, 138, 132)                               |         132 |                     0.0786 |      0.0510 | 0.0405 ± 0.0044 |
| no correction | Fez 122         | same qubit as bit-flip (122, 124, 123)                               |         122 |                     0.0796 |      0.0554 | 0.0700 ± 0.0057 |
| no correction | Fez 39          | same qubit as bit-flip (53, 52, 39)                                  |          39 |                     0.1140 |      0.0382 | 0.0625 ± 0.0054 |
| no correction | Fez 136         | same qubit as bit-flip (136, 142, 143)                               |         136 |                     0.0516 |      0.0451 | 0.0710 ± 0.0057 |
| no correction | Fez 73          | same qubit as bit-flip (93, 79, 73)                                  |          73 |                     0.0610 |      0.0349 | 0.0840 ± 0.0062 |
| no correction | Fez 82          | same qubit as bit-flip (82, 96, 83)                                  |          82 |                     0.0362 |      0.0512 | 0.1715 ± 0.0084 |
| no correction | Fez 108         | same qubit as phase-flip (107, 106, 108)                             |         108 |                     0.1076 |      0.0498 | 0.1060 ± 0.0069 |
| no correction | Fez 88          | same qubit as phase-flip (88, 97, 87)                                |          88 |                     0.0766 |      0.0458 | 0.0640 ± 0.0055 |
| no correction | Fez 116         | same qubit as phase-flip (100, 101, 116)                             |         116 |                     0.0756 |      0.0388 | 0.0990 ± 0.0067 |
| no correction | Fez 52          | same qubit as phase-flip (54, 53, 52)                                |          52 |                     0.0785 |      0.0389 | 0.2060 ± 0.0090 |
| no correction | Fez 151         | same qubit as phase-flip (150, 149, 151)                             |         151 |                     0.0486 |      0.0521 | 0.0620 ± 0.0054 |
| bit-flip      | (47, 46, 48)    | best anywhere today                                                  |          48 |                     0.0177 |      0.0236 | 0.1325 ± 0.0076 |
| no correction | Fez 48          | same qubit as bit-flip (47, 46, 48)                                  |          48 |                     0.0444 |      0.0301 | 0.0690 ± 0.0057 |
| phase-flip    | (10, 11, 9)     | protects best qubit today (2)                                        |           9 |                     0.0540 |      0.0374 | 0.0900 ± 0.0064 |
| phase-flip    | (3, 4, 2)       | best anywhere today                                                  |           2 |                     0.0213 |      0.0349 | 0.0940 ± 0.0065 |
| no correction | Fez 2           | same qubit as phase-flip (3, 4, 2)                                   |           2 |                     0.0427 |      0.0332 | 0.1400 ± 0.0078 |
| no correction | Fez 50          | Qiskit's pick today                                                  |          50 |                     0.0447 |      0.0388 | 0.1265 ± 0.0074 |

## QPU time

IBM charged 62.0 s of QPU time for the job.

## What one run can't show

- One day. Whether a mapping's error, and how well it was predicted, hold from day to day needs the other runs: all_runs.csv has them all.
- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk, leakage, errors that build up the same way on every gate (a slightly wrong rotation), and drift during the day. Where the machine is worse than predicted, these are the likely reasons.
