# Panel run on ibm_kingston, 2026-12-18: 200 Y gates

Job `dcibkdm3bgfs73dncj00`, submitted 2026-12-18T04:44:38+00:00 (UTC): 150 circuits of 1000 shots, every mapping starting once in each of |0> and |1>. The panel was picked 2026-12-18T04:44:14+00:00. The calibration's picks ran at 50, 100, 200, 400 gates, for break-even, and each of their codes, with no correction on its qubit, also at the length today's calibration predicted it breaks even at; the rest at 200.

Each circuit's error is predicted two ways: by a simulator built from the calibration saved just before the job (`ibm_kingston_calibrations_2026-12-18T03_58_31Z.csv`, 0.8 hours before it was submitted), and by IBM's model (FakeKingston, numbers from 2026-04-15), the noise model that ships with Qiskit, which is what a simulation of this machine uses without a fresh calibration.

An error is the chance of reading the wrong answer, averaged over the starting states. With 1000 shots, the machine's errors have shot noise of about ±0.006 (one standard deviation).

![predicted vs measured](plot.png)

## How far each prediction can be trusted

The calibration data simulator against IBM's model (FakeKingston, numbers from 2026-04-15), over the mappings that ran at 200 gates. Order: the rank correlation between the prediction and the machine's errors (1 = the same order, 0 = unrelated), with a 95% range from resampling the mappings; a range that includes 0 means this run alone can't tell the prediction from guessing. The spread is the fairest test, since the picks are all predicted low. Level: how many times the predicted error the machine's was (the median over the option's mappings; 1 = right on average, above 1 = the machine was worse). Code or no correction: on how many of the codes' same-qubit pairs the prediction had the lower of the two right.

| check                                 | mappings | calibration data simulator |            IBM's model |
|---------------------------------------|---------:|---------------------------:|-----------------------:|
| order: all mappings                   |       40 |       0.31 (-0.03 to 0.60) |  -0.07 (-0.42 to 0.31) |
| order: the spread only                |       18 |       0.48 (-0.03 to 0.82) |  -0.07 (-0.58 to 0.49) |
| order: no correction                  |       19 |       0.16 (-0.36 to 0.57) | -0.52 (-0.79 to -0.06) |
| order: bit-flip                       |       11 |       0.63 (-0.02 to 0.97) |   0.51 (-0.18 to 0.94) |
| order: phase-flip                     |       10 |       0.28 (-0.62 to 0.88) |  -0.03 (-0.77 to 0.73) |
| level: no correction                  |       19 |                      1.64x |                  2.40x |
| level: bit-flip                       |       11 |                      2.35x |                  2.28x |
| level: phase-flip                     |       10 |                      1.66x |                  1.35x |
| code or no correction: which is lower |       21 |                 right on 8 |            right on 11 |

## The codes against no correction on the same qubit

Each code mapping next to no correction on the qubit it was read out on. The code lowered the error when the difference (no correction minus the code) is above 0.

- bit-flip: lower than no correction on 4 of 11 on the machine (2 by more than two standard deviations), predicted on 6 of 11 by today's calibration and 7 of 11 by IBM's model
- phase-flip: lower than no correction on 5 of 10 on the machine (2 by more than two standard deviations), predicted on 4 of 10 by today's calibration and 4 of 10 by IBM's model

The spread of these errors split as in mapping_sweep.py: which placement, whether it uses the code, and the rest (the code's benefit changing from placement to placement).

| part of the spread                | calibration data simulator | machine |
|-----------------------------------|---------------------------:|--------:|
| bit-flip: which placement         |                        73% |     46% |
| bit-flip: code or no correction   |                         1% |      2% |
| bit-flip: the rest                |                        27% |     52% |
| phase-flip: which placement       |                        59% |     71% |
| phase-flip: code or no correction |                         3% |      1% |
| phase-flip: the rest              |                        38% |     28% |

## Break-even: the codes against no correction on the same qubit, by length

How much each code lowered the error against no correction on the qubit it is read out on (no correction minus the code, on the machine, ± one standard deviation of shot noise; above 0 the code did better), and the length from which the code stays better on the machine (counting the length its predicted break-even ran at too). One run is noisy; break-even across days comes from all_runs.csv.

| code       | mapping         | read out on | why it ran                                                                                                             |       50 gates |      100 gates |      200 gates |      400 gates | pays off from |
|------------|-----------------|------------:|------------------------------------------------------------------------------------------------------------------------|---------------:|---------------:|---------------:|---------------:|--------------:|
| bit-flip   | (16, 3, 23)     |          23 | protects best qubit on 2026-12-18 (1); protects best qubit today (1)                                                   | +0.014 ± 0.005 | +0.018 ± 0.006 | +0.016 ± 0.008 | -0.057 ± 0.011 |    not by 400 |
| bit-flip   | (22, 21, 23)    |          23 | protects best qubit on 2026-12-18 (2); protects best qubit today (2)                                                   | -0.001 ± 0.005 | +0.015 ± 0.006 | +0.044 ± 0.007 | +0.065 ± 0.009 |           100 |
| bit-flip   | (23, 3, 16)     |          23 | protects best qubit on 2026-12-18 (3); protects best qubit today (3)                                                   | -0.007 ± 0.005 | +0.008 ± 0.006 | -0.034 ± 0.009 | -0.240 ± 0.013 |    not by 400 |
| bit-flip   | (124, 125, 123) |         123 | best anywhere on 2026-12-18; best anywhere today                                                                       | -0.009 ± 0.006 | +0.001 ± 0.006 | +0.039 ± 0.008 | +0.052 ± 0.009 |           100 |
| phase-flip | (16, 3, 23)     |          23 | protects best qubit on 2026-12-18 (1); best anywhere on 2026-12-18; protects best qubit today (1); best anywhere today | +0.008 ± 0.005 | +0.018 ± 0.006 | +0.007 ± 0.008 | -0.066 ± 0.011 |    not by 400 |
| phase-flip | (22, 21, 23)    |          23 | protects best qubit on 2026-12-18 (2); protects best qubit today (2)                                                   | +0.004 ± 0.005 | +0.025 ± 0.006 | +0.050 ± 0.007 | +0.079 ± 0.008 |   50 or fewer |
| phase-flip | (23, 3, 16)     |          23 | protects best qubit on 2026-12-18 (3); protects best qubit today (3)                                                   | -0.002 ± 0.005 | +0.007 ± 0.006 | -0.041 ± 0.009 | -0.193 ± 0.013 |    not by 400 |

Where each prediction said each of the calibration's code picks would start beating no correction on its qubit, read off error curves worked out from 0 to 1000 gates, and what the machine did at the length today's calibration predicted (the code and no correction on its qubit both ran there). The prediction says the code and no correction are level there, so if the code was lower on the machine, it broke even sooner than predicted, and if higher, later or not at all. The probe's break-even (probe_model.py) comes from the probe run in the same job: each qubit's readout error and per-gate flip chance, and the code's own error at its shortest length.

| code       | mapping         | read out on | the calibration data simulator predicted |                               on the machine there (broke even...) | IBM's model (FakeKingston, numbers from 2026-04-15) predicted | the probe predicted |
|------------|-----------------|------------:|-----------------------------------------:|-------------------------------------------------------------------:|--------------------------------------------------------------:|--------------------:|
| bit-flip   | (16, 3, 23)     |          23 |                                195 gates | +0.008 ± 0.008 at 195: can't tell (within two standard deviations) |                                                     160 gates |            16 gates |
| bit-flip   | (22, 21, 23)    |          23 |                                214 gates |                                      +0.035 ± 0.007 at 214: sooner |                                                     205 gates |            85 gates |
| bit-flip   | (23, 3, 16)     |          23 |                                310 gates |                        -0.149 ± 0.012 at 310: later, or not at all |                                                     228 gates |           879 gates |
| bit-flip   | (124, 125, 123) |         123 |                                166 gates |                                      +0.021 ± 0.007 at 166: sooner |                                                     185 gates |            70 gates |
| phase-flip | (16, 3, 23)     |          23 |                              not by 1000 |                                                                  - |                                                     243 gates |            49 gates |
| phase-flip | (22, 21, 23)    |          23 |                              not by 1000 |                                                                  - |                                                   not by 1000 |            65 gates |
| phase-flip | (23, 3, 16)     |          23 |                              not by 1000 |                                                                  - |                                                   not by 1000 |           717 gates |

## Qiskit's pick, and the calibration's

For each option, the error each pick measured at 200 gates and where it came among the option's mappings that ran: the mapping Qiskit's noise-aware layout (VF2PostLayout) picked today; the calibration's pick today (the best qubit for no correction, a code's best placement anywhere); and the calibration's pick on the day the panel was picked, which runs every time.

| option        | Qiskit's pick today                       | the calibration's today                   | the calibration's on day 1                | lowest measured |
|---------------|-------------------------------------------|-------------------------------------------|-------------------------------------------|----------------:|
| no correction | Fez 149: 0.7090, 19th lowest of 19        | Fez 23: 0.0770, 10th lowest of 19         | Fez 23: 0.0770, 10th lowest of 19         |          0.0420 |
| bit-flip      | (149, 150, 148): 0.1000, 9th lowest of 11 | (124, 125, 123): 0.0415, 2nd lowest of 11 | (124, 125, 123): 0.0415, 2nd lowest of 11 |          0.0330 |
| phase-flip    | (149, 150, 148): 0.0725, 7th lowest of 10 | (16, 3, 23): 0.0705, 6th lowest of 10     | (16, 3, 23): 0.0705, 6th lowest of 10     |          0.0270 |

## Every mapping that ran at 200 gates

| option        | mapping         | why it ran                                                                                                             | read out on | calibration data simulator | IBM's model |         machine |
|---------------|-----------------|------------------------------------------------------------------------------------------------------------------------|------------:|---------------------------:|------------:|----------------:|
| no correction | Fez 23          | best qubit on 2026-12-18; best qubit today                                                                             |          23 |                     0.0144 |      0.0153 | 0.0770 ± 0.0060 |
| bit-flip      | (16, 3, 23)     | protects best qubit on 2026-12-18 (1); protects best qubit today (1)                                                   |          23 |                     0.0143 |      0.0135 | 0.0615 ± 0.0054 |
| bit-flip      | (22, 21, 23)    | protects best qubit on 2026-12-18 (2); protects best qubit today (2)                                                   |          23 |                     0.0149 |      0.0154 | 0.0330 ± 0.0040 |
| bit-flip      | (23, 3, 16)     | protects best qubit on 2026-12-18 (3); protects best qubit today (3)                                                   |          23 |                     0.0167 |      0.0164 | 0.1105 ± 0.0070 |
| bit-flip      | (124, 125, 123) | best anywhere on 2026-12-18; best anywhere today                                                                       |         123 |                     0.0136 |      0.0211 | 0.0415 ± 0.0045 |
| no correction | Fez 123         | same qubit as bit-flip (124, 125, 123)                                                                                 |         123 |                     0.0148 |      0.0217 | 0.0810 ± 0.0061 |
| phase-flip    | (16, 3, 23)     | protects best qubit on 2026-12-18 (1); best anywhere on 2026-12-18; protects best qubit today (1); best anywhere today |          23 |                     0.0171 |      0.0160 | 0.0705 ± 0.0057 |
| phase-flip    | (22, 21, 23)    | protects best qubit on 2026-12-18 (2); protects best qubit today (2)                                                   |          23 |                     0.0171 |      0.0197 | 0.0270 ± 0.0036 |
| phase-flip    | (23, 3, 16)     | protects best qubit on 2026-12-18 (3); protects best qubit today (3)                                                   |          23 |                     0.0194 |      0.0189 | 0.1175 ± 0.0072 |
| no correction | Fez 149         | Qiskit's pick on 2026-12-18; Qiskit's pick today                                                                       |         149 |                     0.0504 |      0.0442 | 0.7090 ± 0.0102 |
| bit-flip      | (149, 150, 148) | Qiskit's pick on 2026-12-18; Qiskit's pick today                                                                       |         148 |                     0.0333 |      0.0237 | 0.1000 ± 0.0067 |
| phase-flip    | (149, 150, 148) | Qiskit's pick on 2026-12-18; Qiskit's pick today                                                                       |         148 |                     0.0337 |      0.0238 | 0.0725 ± 0.0058 |
| no correction | Fez 37          | spread 1 of 6                                                                                                          |          37 |                     0.0234 |      0.0306 | 0.0825 ± 0.0061 |
| no correction | Fez 25          | spread 2 of 6                                                                                                          |          25 |                     0.0328 |      0.0118 | 0.1240 ± 0.0074 |
| no correction | Fez 101         | spread 3 of 6                                                                                                          |         101 |                     0.0459 |      0.0308 | 0.1040 ± 0.0068 |
| no correction | Fez 132         | spread 4 of 6                                                                                                          |         132 |                     0.0530 |      0.4199 | 0.0420 ± 0.0045 |
| no correction | Fez 57          | spread 5 of 6                                                                                                          |          57 |                     0.0676 |      0.0331 | 0.0895 ± 0.0064 |
| no correction | Fez 18          | spread 6 of 6                                                                                                          |          18 |                     0.1105 |      0.0524 | 0.1380 ± 0.0077 |
| bit-flip      | (143, 142, 144) | spread 1 of 6                                                                                                          |         144 |                     0.0212 |      0.0193 | 0.0460 ± 0.0047 |
| bit-flip      | (60, 62, 61)    | spread 2 of 6                                                                                                          |          60 |                     0.0267 |      0.0232 | 0.0615 ± 0.0054 |
| bit-flip      | (24, 23, 22)    | spread 3 of 6                                                                                                          |          22 |                     0.0318 |      0.0388 | 0.0745 ± 0.0059 |
| bit-flip      | (154, 153, 155) | spread 4 of 6                                                                                                          |         155 |                     0.0377 |      0.0397 | 0.0905 ± 0.0063 |
| bit-flip      | (6, 5, 4)       | spread 5 of 6                                                                                                          |           4 |                     0.0463 |      0.0503 | 0.0625 ± 0.0054 |
| bit-flip      | (119, 133, 132) | spread 6 of 6                                                                                                          |         132 |                     0.1441 |      0.4622 | 0.1010 ± 0.0067 |
| phase-flip    | (41, 40, 36)    | spread 1 of 6                                                                                                          |          36 |                     0.0250 |      0.0367 | 0.0595 ± 0.0053 |
| phase-flip    | (53, 54, 52)    | spread 2 of 6                                                                                                          |          52 |                     0.0312 |      0.0435 | 0.0540 ± 0.0050 |
| phase-flip    | (45, 46, 37)    | spread 3 of 6                                                                                                          |          37 |                     0.0372 |      0.0409 | 0.0490 ± 0.0048 |
| phase-flip    | (132, 134, 133) | spread 4 of 6                                                                                                          |         132 |                     0.0438 |      0.4227 | 0.0445 ± 0.0046 |
| phase-flip    | (32, 34, 33)    | spread 5 of 6                                                                                                          |          32 |                     0.0539 |      0.0664 | 0.0790 ± 0.0060 |
| phase-flip    | (77, 84, 85)    | spread 6 of 6                                                                                                          |          77 |                     0.1636 |      0.1382 | 0.1835 ± 0.0083 |
| no correction | Fez 148         | same qubit as bit-flip (149, 150, 148)                                                                                 |         148 |                     0.0514 |      0.0321 | 0.0770 ± 0.0060 |
| no correction | Fez 144         | same qubit as bit-flip (143, 142, 144)                                                                                 |         144 |                     0.0275 |      0.0460 | 0.0420 ± 0.0045 |
| no correction | Fez 60          | same qubit as bit-flip (60, 62, 61)                                                                                    |          60 |                     0.0256 |      0.0314 | 0.0705 ± 0.0057 |
| no correction | Fez 22          | same qubit as bit-flip (24, 23, 22)                                                                                    |          22 |                     0.0452 |      0.0532 | 0.0530 ± 0.0050 |
| no correction | Fez 155         | same qubit as bit-flip (154, 153, 155)                                                                                 |         155 |                     0.0486 |      0.0552 | 0.0695 ± 0.0057 |
| no correction | Fez 4           | same qubit as bit-flip (6, 5, 4)                                                                                       |           4 |                     0.0347 |      0.0366 | 0.0570 ± 0.0052 |
| no correction | Fez 36          | same qubit as phase-flip (41, 40, 36)                                                                                  |          36 |                     0.0294 |      0.0500 | 0.0435 ± 0.0046 |
| no correction | Fez 52          | same qubit as phase-flip (53, 54, 52)                                                                                  |          52 |                     0.0300 |      0.0506 | 0.0590 ± 0.0053 |
| no correction | Fez 32          | same qubit as phase-flip (32, 34, 33)                                                                                  |          32 |                     0.0626 |      0.0731 | 0.0555 ± 0.0051 |
| no correction | Fez 77          | same qubit as phase-flip (77, 84, 85)                                                                                  |          77 |                     0.0365 |      0.0378 | 0.1040 ± 0.0068 |

## QPU time

IBM charged 46.0 s of QPU time for the job.

## What one run can't show

- One day. Whether a mapping's error, and how well it was predicted, hold from day to day needs the other runs: all_runs.csv has them all.
- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk, leakage, errors that build up the same way on every gate (a slightly wrong rotation), and drift during the day. Where the machine is worse than predicted, these are the likely reasons.
