# Panel run on ibm_kingston, 2026-12-29: 200 Y gates

Job `dcq2gls12kfc73ch7fu0`, submitted 2026-12-29T21:38:32+00:00 (UTC): 258 circuits of 1000 shots, every mapping starting once in each of |0> and |1>. The panel was picked 2026-12-18T04:44:14+00:00. The calibration's picks ran at 50, 100, 200, 400 gates, for break-even, and each of their codes, with no correction on its qubit, also at the length today's calibration predicted it breaks even at; the rest at 200.

Each circuit's error is predicted two ways: by a simulator built from the calibration saved just before the job (`ibm_kingston_calibrations_2026-12-29T21_14_28Z.csv`, 0.4 hours before it was submitted), and by IBM's model (FakeKingston, numbers from 2026-04-15), the noise model that ships with Qiskit, which is what a simulation of this machine uses without a fresh calibration.

An error is the chance of reading the wrong answer, averaged over the starting states. With 1000 shots, the machine's errors have shot noise of about ±0.006 (one standard deviation).

![predicted vs measured](plot.png)

## How far each prediction can be trusted

The calibration data simulator against IBM's model (FakeKingston, numbers from 2026-04-15), over the mappings that ran at 200 gates. Order: the rank correlation between the prediction and the machine's errors (1 = the same order, 0 = unrelated), with a 95% range from resampling the mappings; a range that includes 0 means this run alone can't tell the prediction from guessing. The spread is the fairest test, since the picks are all predicted low. Level: how many times the predicted error the machine's was (the median over the option's mappings; 1 = right on average, above 1 = the machine was worse). Code or no correction: on how many of the codes' same-qubit pairs the prediction had the lower of the two right.

| check                                 | mappings | calibration data simulator |           IBM's model |
|---------------------------------------|---------:|---------------------------:|----------------------:|
| order: all mappings                   |       53 |        0.44 (0.18 to 0.65) |  0.25 (-0.05 to 0.51) |
| order: the spread only                |       18 |       0.40 (-0.20 to 0.82) | -0.09 (-0.61 to 0.45) |
| order: no correction                  |       23 |       0.08 (-0.37 to 0.51) | -0.03 (-0.43 to 0.41) |
| order: bit-flip                       |       15 |        0.69 (0.31 to 0.93) |  0.43 (-0.15 to 0.83) |
| order: phase-flip                     |       15 |       0.46 (-0.08 to 0.83) |  0.25 (-0.31 to 0.71) |
| level: no correction                  |       23 |                      2.44x |                 2.68x |
| level: bit-flip                       |       15 |                      2.27x |                 2.18x |
| level: phase-flip                     |       15 |                      1.64x |                 1.81x |
| code or no correction: which is lower |       30 |                right on 15 |           right on 15 |

## The codes against no correction on the same qubit

Each code mapping next to no correction on the qubit it was read out on. The code lowered the error when the difference (no correction minus the code) is above 0.

- bit-flip: lower than no correction on 11 of 15 on the machine (9 by more than two standard deviations), predicted on 9 of 15 by today's calibration and 8 of 15 by IBM's model
- phase-flip: lower than no correction on 11 of 15 on the machine (10 by more than two standard deviations), predicted on 8 of 15 by today's calibration and 5 of 15 by IBM's model

The spread of these errors split as in mapping_sweep.py: which placement, whether it uses the code, and the rest (the code's benefit changing from placement to placement).

| part of the spread                | calibration data simulator | machine |
|-----------------------------------|---------------------------:|--------:|
| bit-flip: which placement         |                        91% |     47% |
| bit-flip: code or no correction   |                         0% |      9% |
| bit-flip: the rest                |                         9% |     43% |
| phase-flip: which placement       |                        54% |     84% |
| phase-flip: code or no correction |                         1% |      3% |
| phase-flip: the rest              |                        45% |     13% |

## Break-even: the codes against no correction on the same qubit, by length

How much each code lowered the error against no correction on the qubit it is read out on (no correction minus the code, on the machine, ± one standard deviation of shot noise; above 0 the code did better), and the length from which the code stays better on the machine (counting the length its predicted break-even ran at too). One run is noisy; break-even across days comes from all_runs.csv.

| code       | mapping         | read out on | why it ran                                                         |       50 gates |      100 gates |      200 gates |      400 gates | pays off from |
|------------|-----------------|------------:|--------------------------------------------------------------------|---------------:|---------------:|---------------:|---------------:|--------------:|
| bit-flip   | (16, 3, 23)     |          23 | protects best qubit on 2026-12-18 (1)                              | +0.012 ± 0.005 | +0.013 ± 0.006 | +0.032 ± 0.008 | -0.036 ± 0.011 |    not by 400 |
| bit-flip   | (22, 21, 23)    |          23 | protects best qubit on 2026-12-18 (2)                              | +0.012 ± 0.005 | +0.020 ± 0.006 | +0.057 ± 0.007 | +0.079 ± 0.009 |   50 or fewer |
| bit-flip   | (23, 3, 16)     |          23 | protects best qubit on 2026-12-18 (3)                              | +0.009 ± 0.006 | +0.004 ± 0.007 | -0.045 ± 0.010 | -0.245 ± 0.013 |    not by 400 |
| bit-flip   | (124, 125, 123) |         123 | best anywhere on 2026-12-18                                        | +0.000 ± 0.005 | +0.013 ± 0.006 | +0.012 ± 0.007 | +0.064 ± 0.010 |   50 or fewer |
| phase-flip | (16, 3, 23)     |          23 | protects best qubit on 2026-12-18 (1); best anywhere on 2026-12-18 | +0.006 ± 0.006 | +0.019 ± 0.006 | +0.037 ± 0.008 | -0.035 ± 0.011 |    not by 400 |
| phase-flip | (22, 21, 23)    |          23 | protects best qubit on 2026-12-18 (2)                              | +0.008 ± 0.006 | +0.021 ± 0.006 | +0.055 ± 0.007 | +0.089 ± 0.009 |   50 or fewer |
| phase-flip | (23, 3, 16)     |          23 | protects best qubit on 2026-12-18 (3)                              | +0.010 ± 0.005 | +0.007 ± 0.006 | -0.013 ± 0.009 | -0.202 ± 0.013 |    not by 400 |
| bit-flip   | (143, 142, 144) |         144 | spread 1 of 6; best anywhere today                                 | -0.019 ± 0.005 | -0.013 ± 0.005 | +0.021 ± 0.007 | +0.003 ± 0.009 |           200 |
| bit-flip   | (11, 12, 10)    |          10 | protects best qubit today (1)                                      | -0.008 ± 0.006 | +0.023 ± 0.007 | +0.059 ± 0.008 | +0.112 ± 0.011 |           100 |
| bit-flip   | (12, 11, 10)    |          10 | protects best qubit today (2)                                      | -0.020 ± 0.006 | +0.006 ± 0.007 | +0.043 ± 0.009 | +0.106 ± 0.011 |           100 |
| bit-flip   | (10, 12, 11)    |          10 | protects best qubit today (3)                                      | -0.023 ± 0.006 | +0.010 ± 0.007 | +0.042 ± 0.009 | +0.090 ± 0.011 |           100 |
| phase-flip | (11, 12, 10)    |          10 | protects best qubit today (1)                                      | -0.014 ± 0.006 | +0.022 ± 0.007 | +0.061 ± 0.008 | +0.116 ± 0.011 |           100 |
| phase-flip | (12, 11, 10)    |          10 | protects best qubit today (2)                                      | -0.013 ± 0.006 | +0.006 ± 0.007 | +0.051 ± 0.009 | +0.114 ± 0.011 |           100 |
| phase-flip | (10, 12, 11)    |          10 | protects best qubit today (3)                                      | -0.013 ± 0.006 | +0.014 ± 0.007 | +0.044 ± 0.009 | +0.100 ± 0.011 |           100 |
| phase-flip | (73, 72, 79)    |          79 | best anywhere today                                                | -0.010 ± 0.005 | -0.016 ± 0.006 | -0.016 ± 0.007 | +0.022 ± 0.010 |           400 |

Where each prediction said each of the calibration's code picks would start beating no correction on its qubit, read off error curves worked out from 0 to 1000 gates, and what the machine did at the length today's calibration predicted (the code and no correction on its qubit both ran there). The prediction says the code and no correction are level there, so if the code was lower on the machine, it broke even sooner than predicted, and if higher, later or not at all. The probe's break-even (probe_model.py) comes from the probe run in the same job: each qubit's readout error and per-gate flip chance, and the code's own error at its shortest length.

| code       | mapping         | read out on | the calibration data simulator predicted |                               on the machine there (broke even...) | IBM's model (FakeKingston, numbers from 2026-04-15) predicted | the probe predicted |
|------------|-----------------|------------:|-----------------------------------------:|-------------------------------------------------------------------:|--------------------------------------------------------------:|--------------------:|
| bit-flip   | (16, 3, 23)     |          23 |                                 71 gates |  +0.005 ± 0.005 at 71: can't tell (within two standard deviations) |                                                     160 gates |            84 gates |
| bit-flip   | (22, 21, 23)    |          23 |                                 85 gates |  +0.005 ± 0.006 at 85: can't tell (within two standard deviations) |                                                     205 gates |            73 gates |
| bit-flip   | (23, 3, 16)     |          23 |                                 98 gates |  -0.008 ± 0.007 at 98: can't tell (within two standard deviations) |                                                     228 gates |           112 gates |
| bit-flip   | (124, 125, 123) |         123 |                                152 gates | +0.010 ± 0.006 at 152: can't tell (within two standard deviations) |                                                     185 gates |            29 gates |
| phase-flip | (16, 3, 23)     |          23 |                                 76 gates |  +0.007 ± 0.005 at 76: can't tell (within two standard deviations) |                                                     243 gates |           204 gates |
| phase-flip | (22, 21, 23)    |          23 |                                 90 gates |  +0.011 ± 0.006 at 90: can't tell (within two standard deviations) |                                                   not by 1000 |            84 gates |
| phase-flip | (23, 3, 16)     |          23 |                                107 gates | +0.009 ± 0.006 at 107: can't tell (within two standard deviations) |                                                   not by 1000 |           146 gates |
| bit-flip   | (143, 142, 144) |         144 |                                 54 gates |                         -0.017 ± 0.005 at 54: later, or not at all |                                                      46 gates |         not by 1000 |
| bit-flip   | (11, 12, 10)    |          10 |                              not by 1000 |                                                                  - |                                                     251 gates |            73 gates |
| bit-flip   | (12, 11, 10)    |          10 |                              not by 1000 |                                                                  - |                                                     370 gates |           106 gates |
| bit-flip   | (10, 12, 11)    |          10 |                              not by 1000 |                                                                  - |                                                     438 gates |           118 gates |
| phase-flip | (11, 12, 10)    |          10 |                              not by 1000 |                                                                  - |                                                   not by 1000 |            87 gates |
| phase-flip | (12, 11, 10)    |          10 |                              not by 1000 |                                                                  - |                                                   not by 1000 |            85 gates |
| phase-flip | (10, 12, 11)    |          10 |                              not by 1000 |                                                                  - |                                                   not by 1000 |            85 gates |
| phase-flip | (73, 72, 79)    |          79 |                              not by 1000 |                                                                  - |                                                   not by 1000 |            82 gates |

## Qiskit's pick, and the calibration's

For each option, the error each pick measured at 200 gates and where it came among the option's mappings that ran: the mapping Qiskit's noise-aware layout (VF2PostLayout) picked today; the calibration's pick today (the best qubit for no correction, a code's best placement anywhere); and the calibration's pick on the day the panel was picked, which runs every time.

| option        | Qiskit's pick today                       | the calibration's today                   | the calibration's on day 1                | lowest measured |
|---------------|-------------------------------------------|-------------------------------------------|-------------------------------------------|----------------:|
| no correction | Fez 128: 0.0985, 13th lowest of 23        | Fez 10: 0.1070, 18th lowest of 23         | Fez 23: 0.0870, 10th lowest of 23         |          0.0330 |
| bit-flip      | (109, 110, 118): 0.0480, 4th lowest of 15 | (143, 142, 144): 0.0410, 2nd lowest of 15 | (124, 125, 123): 0.0460, 3rd lowest of 15 |          0.0300 |
| phase-flip    | (109, 110, 118): 0.0465, 3rd lowest of 15 | (73, 72, 79): 0.0540, 7th lowest of 15    | (16, 3, 23): 0.0500, 5th lowest of 15     |          0.0320 |

## Every mapping that ran at 200 gates

| option        | mapping         | why it ran                                                         | read out on | calibration data simulator | IBM's model |         machine |
|---------------|-----------------|--------------------------------------------------------------------|------------:|---------------------------:|------------:|----------------:|
| no correction | Fez 23          | best qubit on 2026-12-18                                           |          23 |                     0.0303 |      0.0153 | 0.0870 ± 0.0063 |
| bit-flip      | (16, 3, 23)     | protects best qubit on 2026-12-18 (1)                              |          23 |                     0.0176 |      0.0135 | 0.0550 ± 0.0051 |
| bit-flip      | (22, 21, 23)    | protects best qubit on 2026-12-18 (2)                              |          23 |                     0.0182 |      0.0154 | 0.0300 ± 0.0038 |
| bit-flip      | (23, 3, 16)     | protects best qubit on 2026-12-18 (3)                              |          23 |                     0.0206 |      0.0164 | 0.1320 ± 0.0076 |
| bit-flip      | (124, 125, 123) | best anywhere on 2026-12-18                                        |         123 |                     0.0203 |      0.0211 | 0.0460 ± 0.0047 |
| no correction | Fez 123         | same qubit as bit-flip (124, 125, 123)                             |         123 |                     0.0224 |      0.0217 | 0.0580 ± 0.0052 |
| phase-flip    | (16, 3, 23)     | protects best qubit on 2026-12-18 (1); best anywhere on 2026-12-18 |          23 |                     0.0205 |      0.0160 | 0.0500 ± 0.0049 |
| phase-flip    | (22, 21, 23)    | protects best qubit on 2026-12-18 (2)                              |          23 |                     0.0208 |      0.0197 | 0.0320 ± 0.0039 |
| phase-flip    | (23, 3, 16)     | protects best qubit on 2026-12-18 (3)                              |          23 |                     0.0234 |      0.0189 | 0.1005 ± 0.0067 |
| no correction | Fez 149         | Qiskit's pick on 2026-12-18                                        |         149 |                     0.0483 |      0.0442 | 0.7430 ± 0.0098 |
| bit-flip      | (149, 150, 148) | Qiskit's pick on 2026-12-18                                        |         148 |                     0.0215 |      0.0237 | 0.0765 ± 0.0059 |
| phase-flip    | (149, 150, 148) | Qiskit's pick on 2026-12-18                                        |         148 |                     0.0217 |      0.0238 | 0.0695 ± 0.0057 |
| no correction | Fez 37          | spread 1 of 6                                                      |          37 |                     0.0189 |      0.0306 | 0.1000 ± 0.0067 |
| no correction | Fez 25          | spread 2 of 6                                                      |          25 |                     0.0278 |      0.0118 | 0.3065 ± 0.0103 |
| no correction | Fez 101         | spread 3 of 6                                                      |         101 |                     0.0380 |      0.0308 | 0.0895 ± 0.0064 |
| no correction | Fez 132         | spread 4 of 6                                                      |         132 |                     0.1034 |      0.4199 | 0.0775 ± 0.0060 |
| no correction | Fez 57          | spread 5 of 6                                                      |          57 |                     0.0553 |      0.0331 | 0.1015 ± 0.0067 |
| no correction | Fez 18          | spread 6 of 6                                                      |          18 |                     0.1398 |      0.0524 | 0.1325 ± 0.0076 |
| bit-flip      | (143, 142, 144) | spread 1 of 6; best anywhere today                                 |         144 |                     0.0137 |      0.0193 | 0.0410 ± 0.0044 |
| bit-flip      | (60, 62, 61)    | spread 2 of 6                                                      |          60 |                     0.0394 |      0.0232 | 0.0780 ± 0.0060 |
| bit-flip      | (24, 23, 22)    | spread 3 of 6                                                      |          22 |                     0.0393 |      0.0388 | 0.0745 ± 0.0059 |
| bit-flip      | (154, 153, 155) | spread 4 of 6                                                      |         155 |                     0.0357 |      0.0397 | 0.0555 ± 0.0051 |
| bit-flip      | (6, 5, 4)       | spread 5 of 6                                                      |           4 |                     0.0452 |      0.0503 | 0.0830 ± 0.0062 |
| bit-flip      | (119, 133, 132) | spread 6 of 6                                                      |         132 |                     0.1414 |      0.4622 | 0.1255 ± 0.0073 |
| phase-flip    | (41, 40, 36)    | spread 1 of 6                                                      |          36 |                     0.0520 |      0.0367 | 0.2655 ± 0.0091 |
| phase-flip    | (53, 54, 52)    | spread 2 of 6                                                      |          52 |                     0.0367 |      0.0435 | 0.0520 ± 0.0050 |
| phase-flip    | (45, 46, 37)    | spread 3 of 6                                                      |          37 |                     0.0496 |      0.0409 | 0.0660 ± 0.0055 |
| phase-flip    | (132, 134, 133) | spread 4 of 6                                                      |         132 |                     0.0465 |      0.4227 | 0.0565 ± 0.0052 |
| phase-flip    | (32, 34, 33)    | spread 5 of 6                                                      |          32 |                     0.0468 |      0.0664 | 0.0470 ± 0.0047 |
| phase-flip    | (77, 84, 85)    | spread 6 of 6                                                      |          77 |                     0.1669 |      0.1382 | 0.2010 ± 0.0084 |
| no correction | Fez 148         | same qubit as bit-flip (149, 150, 148)                             |         148 |                     0.0331 |      0.0321 | 0.0330 ± 0.0040 |
| no correction | Fez 144         | same qubit as bit-flip (143, 142, 144)                             |         144 |                     0.0328 |      0.0460 | 0.0625 ± 0.0054 |
| no correction | Fez 60          | same qubit as bit-flip (60, 62, 61)                                |          60 |                     0.0238 |      0.0314 | 0.0900 ± 0.0064 |
| no correction | Fez 22          | same qubit as bit-flip (24, 23, 22)                                |          22 |                     0.0582 |      0.0532 | 0.0730 ± 0.0058 |
| no correction | Fez 155         | same qubit as bit-flip (154, 153, 155)                             |         155 |                     0.0482 |      0.0552 | 0.0990 ± 0.0067 |
| no correction | Fez 4           | same qubit as bit-flip (6, 5, 4)                                   |           4 |                     0.0360 |      0.0366 | 0.1235 ± 0.0074 |
| no correction | Fez 36          | same qubit as phase-flip (41, 40, 36)                              |          36 |                     0.0471 |      0.0500 | 0.4565 ± 0.0106 |
| no correction | Fez 52          | same qubit as phase-flip (53, 54, 52)                              |          52 |                     0.0564 |      0.0506 | 0.0665 ± 0.0056 |
| no correction | Fez 32          | same qubit as phase-flip (32, 34, 33)                              |          32 |                     0.0579 |      0.0731 | 0.0755 ± 0.0059 |
| no correction | Fez 77          | same qubit as phase-flip (77, 84, 85)                              |          77 |                     0.0332 |      0.0378 | 0.0995 ± 0.0067 |
| no correction | Fez 10          | best qubit today                                                   |          10 |                     0.0124 |      0.0147 | 0.1070 ± 0.0069 |
| bit-flip      | (11, 12, 10)    | protects best qubit today (1)                                      |          10 |                     0.0162 |      0.0160 | 0.0485 ± 0.0048 |
| bit-flip      | (12, 11, 10)    | protects best qubit today (2)                                      |          10 |                     0.0192 |      0.0183 | 0.0640 ± 0.0055 |
| bit-flip      | (10, 12, 11)    | protects best qubit today (3)                                      |          10 |                     0.0198 |      0.0191 | 0.0650 ± 0.0055 |
| phase-flip    | (11, 12, 10)    | protects best qubit today (1)                                      |          10 |                     0.0311 |      0.0254 | 0.0460 ± 0.0047 |
| phase-flip    | (12, 11, 10)    | protects best qubit today (2)                                      |          10 |                     0.0342 |      0.0278 | 0.0560 ± 0.0051 |
| phase-flip    | (10, 12, 11)    | protects best qubit today (3)                                      |          10 |                     0.0345 |      0.0284 | 0.0635 ± 0.0054 |
| phase-flip    | (73, 72, 79)    | best anywhere today                                                |          79 |                     0.0174 |      0.0241 | 0.0540 ± 0.0051 |
| no correction | Fez 79          | same qubit as phase-flip (73, 72, 79)                              |          79 |                     0.0158 |      0.0209 | 0.0385 ± 0.0043 |
| no correction | Fez 128         | Qiskit's pick today                                                |         128 |                     0.0204 |      0.0191 | 0.0985 ± 0.0067 |
| bit-flip      | (109, 110, 118) | Qiskit's pick today                                                |         118 |                     0.0254 |      0.0258 | 0.0480 ± 0.0048 |
| phase-flip    | (109, 110, 118) | Qiskit's pick today                                                |         118 |                     0.0283 |      0.0272 | 0.0465 ± 0.0047 |
| no correction | Fez 118         | same qubit as bit-flip (109, 110, 118)                             |         118 |                     0.0475 |      0.0330 | 0.0695 ± 0.0057 |

## QPU time

IBM charged 75.0 s of QPU time for the job.

## What one run can't show

- One day. Whether a mapping's error, and how well it was predicted, hold from day to day needs the other runs: all_runs.csv has them all.
- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk, leakage, errors that build up the same way on every gate (a slightly wrong rotation), and drift during the day. Where the machine is worse than predicted, these are the likely reasons.
