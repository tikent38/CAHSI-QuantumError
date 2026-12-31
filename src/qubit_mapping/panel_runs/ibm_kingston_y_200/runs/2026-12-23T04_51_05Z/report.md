# Panel run on ibm_kingston, 2026-12-23: 200 Y gates

Job `dcll6ecf4m3s73chu0k0`, submitted 2026-12-23T04:51:05+00:00 (UTC): 190 circuits of 1000 shots, every mapping starting once in each of |0> and |1>. The panel was picked 2026-12-18T04:44:14+00:00. The calibration's picks ran at 50, 100, 200, 400 gates, for break-even, and each of their codes, with no correction on its qubit, also at the length today's calibration predicted it breaks even at; the rest at 200.

Each circuit's error is predicted two ways: by a simulator built from the calibration saved just before the job (`ibm_kingston_calibrations_2026-12-23T01_11_44Z.csv`, 3.7 hours before it was submitted), and by IBM's model (FakeKingston, numbers from 2026-04-15), the noise model that ships with Qiskit, which is what a simulation of this machine uses without a fresh calibration.

An error is the chance of reading the wrong answer, averaged over the starting states. With 1000 shots, the machine's errors have shot noise of about ±0.006 (one standard deviation).

![predicted vs measured](plot.png)

## How far each prediction can be trusted

The calibration data simulator against IBM's model (FakeKingston, numbers from 2026-04-15), over the mappings that ran at 200 gates. Order: the rank correlation between the prediction and the machine's errors (1 = the same order, 0 = unrelated), with a 95% range from resampling the mappings; a range that includes 0 means this run alone can't tell the prediction from guessing. The spread is the fairest test, since the picks are all predicted low. Level: how many times the predicted error the machine's was (the median over the option's mappings; 1 = right on average, above 1 = the machine was worse). Code or no correction: on how many of the codes' same-qubit pairs the prediction had the lower of the two right.

| check                                 | mappings | calibration data simulator |           IBM's model |
|---------------------------------------|---------:|---------------------------:|----------------------:|
| order: all mappings                   |       44 |        0.36 (0.08 to 0.58) |  0.17 (-0.13 to 0.44) |
| order: the spread only                |       18 |       0.45 (-0.11 to 0.86) |  0.11 (-0.41 to 0.63) |
| order: no correction                  |       20 |       0.06 (-0.40 to 0.51) | -0.11 (-0.53 to 0.35) |
| order: bit-flip                       |       13 |        0.58 (0.12 to 0.80) |  0.52 (-0.03 to 0.81) |
| order: phase-flip                     |       11 |       0.35 (-0.33 to 0.89) |  0.03 (-0.55 to 0.63) |
| level: no correction                  |       20 |                      2.32x |                 2.69x |
| level: bit-flip                       |       13 |                      2.73x |                 2.50x |
| level: phase-flip                     |       11 |                      1.46x |                 1.42x |
| code or no correction: which is lower |       24 |                right on 15 |           right on 14 |

## The codes against no correction on the same qubit

Each code mapping next to no correction on the qubit it was read out on. The code lowered the error when the difference (no correction minus the code) is above 0.

- bit-flip: lower than no correction on 7 of 13 on the machine (4 by more than two standard deviations), predicted on 7 of 13 by today's calibration and 8 of 13 by IBM's model
- phase-flip: lower than no correction on 6 of 11 on the machine (4 by more than two standard deviations), predicted on 3 of 11 by today's calibration and 5 of 11 by IBM's model

The spread of these errors split as in mapping_sweep.py: which placement, whether it uses the code, and the rest (the code's benefit changing from placement to placement).

| part of the spread                | calibration data simulator | machine |
|-----------------------------------|---------------------------:|--------:|
| bit-flip: which placement         |                        74% |     41% |
| bit-flip: code or no correction   |                         1% |      1% |
| bit-flip: the rest                |                        25% |     58% |
| phase-flip: which placement       |                        52% |     45% |
| phase-flip: code or no correction |                         8% |      6% |
| phase-flip: the rest              |                        40% |     49% |

## Break-even: the codes against no correction on the same qubit, by length

How much each code lowered the error against no correction on the qubit it is read out on (no correction minus the code, on the machine, ± one standard deviation of shot noise; above 0 the code did better), and the length from which the code stays better on the machine (counting the length its predicted break-even ran at too). One run is noisy; break-even across days comes from all_runs.csv.

| code       | mapping         | read out on | why it ran                                                                                        |       50 gates |      100 gates |      200 gates |      400 gates | pays off from |
|------------|-----------------|------------:|---------------------------------------------------------------------------------------------------|---------------:|---------------:|---------------:|---------------:|--------------:|
| bit-flip   | (49, 48, 50)    |          50 | best anywhere today                                                                               | -0.016 ± 0.005 | -0.021 ± 0.005 | -0.007 ± 0.007 | -0.018 ± 0.009 |    not by 400 |
| bit-flip   | (16, 3, 23)     |          23 | protects best qubit on 2026-12-18 (1); protects best qubit today (1)                              | -0.011 ± 0.005 | +0.003 ± 0.006 | +0.012 ± 0.008 | -0.055 ± 0.011 |    not by 400 |
| bit-flip   | (22, 21, 23)    |          23 | protects best qubit on 2026-12-18 (2)                                                             | -0.002 ± 0.005 | +0.005 ± 0.006 | +0.051 ± 0.007 | +0.074 ± 0.009 |           100 |
| bit-flip   | (23, 3, 16)     |          23 | protects best qubit on 2026-12-18 (3); protects best qubit today (2)                              | -0.015 ± 0.006 | -0.010 ± 0.006 | -0.043 ± 0.009 | -0.246 ± 0.013 |    not by 400 |
| bit-flip   | (124, 125, 123) |         123 | best anywhere on 2026-12-18                                                                       | -0.003 ± 0.005 | -0.007 ± 0.005 | +0.031 ± 0.007 | +0.046 ± 0.011 |           200 |
| phase-flip | (16, 3, 23)     |          23 | protects best qubit on 2026-12-18 (1); best anywhere on 2026-12-18; protects best qubit today (1) | -0.006 ± 0.005 | +0.002 ± 0.006 | +0.013 ± 0.008 | -0.052 ± 0.011 |    not by 400 |
| phase-flip | (22, 21, 23)    |          23 | protects best qubit on 2026-12-18 (2); protects best qubit today (2)                              | -0.003 ± 0.005 | +0.002 ± 0.006 | +0.054 ± 0.007 | +0.078 ± 0.009 |           100 |
| phase-flip | (23, 3, 16)     |          23 | protects best qubit on 2026-12-18 (3); protects best qubit today (3)                              | -0.011 ± 0.005 | -0.022 ± 0.007 | -0.045 ± 0.010 | -0.214 ± 0.013 |    not by 400 |
| bit-flip   | (3, 16, 23)     |          23 | protects best qubit today (3)                                                                     | -0.020 ± 0.006 | -0.007 ± 0.006 | +0.006 ± 0.008 | -0.082 ± 0.012 |    not by 400 |
| phase-flip | (51, 58, 50)    |          50 | best anywhere today                                                                               | -0.003 ± 0.004 | -0.012 ± 0.005 | +0.005 ± 0.006 | -0.001 ± 0.008 |    not by 400 |

Where each prediction said each of the calibration's code picks would start beating no correction on its qubit, read off error curves worked out from 0 to 1000 gates, and what the machine did at the length today's calibration predicted (the code and no correction on its qubit both ran there). The prediction says the code and no correction are level there, so if the code was lower on the machine, it broke even sooner than predicted, and if higher, later or not at all. The probe's break-even (probe_model.py) comes from the probe run in the same job: each qubit's readout error and per-gate flip chance, and the code's own error at its shortest length.

| code       | mapping         | read out on | the calibration data simulator predicted |                               on the machine there (broke even...) | IBM's model (FakeKingston, numbers from 2026-04-15) predicted | the probe predicted |
|------------|-----------------|------------:|-----------------------------------------:|-------------------------------------------------------------------:|--------------------------------------------------------------:|--------------------:|
| bit-flip   | (16, 3, 23)     |          23 |                                170 gates | +0.003 ± 0.007 at 170: can't tell (within two standard deviations) |                                                     160 gates |           423 gates |
| bit-flip   | (22, 21, 23)    |          23 |                                364 gates |                                      +0.062 ± 0.009 at 364: sooner |                                                     205 gates |            88 gates |
| bit-flip   | (23, 3, 16)     |          23 |                                330 gates |                        -0.206 ± 0.012 at 330: later, or not at all |                                                     228 gates |           532 gates |
| bit-flip   | (124, 125, 123) |         123 |                                134 gates | -0.004 ± 0.006 at 134: can't tell (within two standard deviations) |                                                     185 gates |            22 gates |
| phase-flip | (16, 3, 23)     |          23 |                              not by 1000 |                                                                  - |                                                     243 gates |           545 gates |
| phase-flip | (22, 21, 23)    |          23 |                              not by 1000 |                                                                  - |                                                   not by 1000 |            87 gates |
| phase-flip | (23, 3, 16)     |          23 |                              not by 1000 |                                                                  - |                                                   not by 1000 |           659 gates |
| bit-flip   | (3, 16, 23)     |          23 |                              not by 1000 |                                                                  - |                                                     214 gates |           648 gates |
| bit-flip   | (49, 48, 50)    |          50 |                                 43 gates |                         -0.016 ± 0.005 at 43: later, or not at all |                                                      79 gates |         not by 1000 |
| phase-flip | (51, 58, 50)    |          50 |                                 56 gates |  +0.001 ± 0.005 at 56: can't tell (within two standard deviations) |                                                     104 gates |           136 gates |

## Qiskit's pick, and the calibration's

For each option, the error each pick measured at 200 gates and where it came among the option's mappings that ran: the mapping Qiskit's noise-aware layout (VF2PostLayout) picked today; the calibration's pick today (the best qubit for no correction, a code's best placement anywhere); and the calibration's pick on the day the panel was picked, which runs every time.

| option        | Qiskit's pick today                        | the calibration's today                | the calibration's on day 1                | lowest measured |
|---------------|--------------------------------------------|----------------------------------------|-------------------------------------------|----------------:|
| no correction | Fez 149: 0.7780, 20th lowest of 20         | Fez 23: 0.0795, 7th lowest of 20       | Fez 23: 0.0795, 7th lowest of 20          |          0.0380 |
| bit-flip      | (149, 150, 148): 0.2355, 13th lowest of 13 | (49, 48, 50): 0.0480, 4th lowest of 13 | (124, 125, 123): 0.0420, 2nd lowest of 13 |          0.0280 |
| phase-flip    | (149, 150, 148): 0.2320, 11th lowest of 11 | (51, 58, 50): 0.0365, 2nd lowest of 11 | (16, 3, 23): 0.0670, 6th lowest of 11     |          0.0250 |

## Every mapping that ran at 200 gates

| option        | mapping         | why it ran                                                                                        | read out on | calibration data simulator | IBM's model |         machine |
|---------------|-----------------|---------------------------------------------------------------------------------------------------|------------:|---------------------------:|------------:|----------------:|
| no correction | Fez 23          | best qubit on 2026-12-18; best qubit today                                                        |          23 |                     0.0157 |      0.0153 | 0.0795 ± 0.0060 |
| bit-flip      | (16, 3, 23)     | protects best qubit on 2026-12-18 (1); protects best qubit today (1)                              |          23 |                     0.0150 |      0.0135 | 0.0675 ± 0.0056 |
| bit-flip      | (22, 21, 23)    | protects best qubit on 2026-12-18 (2)                                                             |          23 |                     0.0189 |      0.0154 | 0.0280 ± 0.0037 |
| bit-flip      | (23, 3, 16)     | protects best qubit on 2026-12-18 (3); protects best qubit today (2)                              |          23 |                     0.0175 |      0.0164 | 0.1220 ± 0.0073 |
| bit-flip      | (124, 125, 123) | best anywhere on 2026-12-18                                                                       |         123 |                     0.0167 |      0.0211 | 0.0420 ± 0.0045 |
| no correction | Fez 123         | same qubit as bit-flip (124, 125, 123)                                                            |         123 |                     0.0201 |      0.0217 | 0.0735 ± 0.0058 |
| phase-flip    | (16, 3, 23)     | protects best qubit on 2026-12-18 (1); best anywhere on 2026-12-18; protects best qubit today (1) |          23 |                     0.0237 |      0.0160 | 0.0670 ± 0.0056 |
| phase-flip    | (22, 21, 23)    | protects best qubit on 2026-12-18 (2); protects best qubit today (2)                              |          23 |                     0.0255 |      0.0197 | 0.0250 ± 0.0035 |
| phase-flip    | (23, 3, 16)     | protects best qubit on 2026-12-18 (3); protects best qubit today (3)                              |          23 |                     0.0262 |      0.0189 | 0.1245 ± 0.0074 |
| no correction | Fez 149         | Qiskit's pick on 2026-12-18; Qiskit's pick today                                                  |         149 |                     0.0517 |      0.0442 | 0.7780 ± 0.0093 |
| bit-flip      | (149, 150, 148) | Qiskit's pick on 2026-12-18; Qiskit's pick today                                                  |         148 |                     0.0248 |      0.0237 | 0.2355 ± 0.0095 |
| phase-flip    | (149, 150, 148) | Qiskit's pick on 2026-12-18; Qiskit's pick today                                                  |         148 |                     0.0254 |      0.0238 | 0.2320 ± 0.0094 |
| no correction | Fez 37          | spread 1 of 6                                                                                     |          37 |                     0.0226 |      0.0306 | 0.0845 ± 0.0062 |
| no correction | Fez 25          | spread 2 of 6                                                                                     |          25 |                     0.0282 |      0.0118 | 0.3660 ± 0.0108 |
| no correction | Fez 101         | spread 3 of 6                                                                                     |         101 |                     0.0411 |      0.0308 | 0.1085 ± 0.0069 |
| no correction | Fez 132         | spread 4 of 6                                                                                     |         132 |                     0.0570 |      0.4199 | 0.0925 ± 0.0065 |
| no correction | Fez 57          | spread 5 of 6                                                                                     |          57 |                     0.0562 |      0.0331 | 0.0880 ± 0.0063 |
| no correction | Fez 18          | spread 6 of 6                                                                                     |          18 |                     0.1395 |      0.0524 | 0.1495 ± 0.0080 |
| bit-flip      | (143, 142, 144) | spread 1 of 6                                                                                     |         144 |                     0.0165 |      0.0193 | 0.0475 ± 0.0047 |
| bit-flip      | (60, 62, 61)    | spread 2 of 6                                                                                     |          60 |                     0.0447 |      0.0232 | 0.0865 ± 0.0063 |
| bit-flip      | (24, 23, 22)    | spread 3 of 6                                                                                     |          22 |                     0.0705 |      0.0388 | 0.0840 ± 0.0062 |
| bit-flip      | (154, 153, 155) | spread 4 of 6                                                                                     |         155 |                     0.0332 |      0.0397 | 0.0485 ± 0.0048 |
| bit-flip      | (6, 5, 4)       | spread 5 of 6                                                                                     |           4 |                     0.0462 |      0.0503 | 0.1260 ± 0.0074 |
| bit-flip      | (119, 133, 132) | spread 6 of 6                                                                                     |         132 |                     0.1523 |      0.4622 | 0.1250 ± 0.0073 |
| phase-flip    | (41, 40, 36)    | spread 1 of 6                                                                                     |          36 |                     0.0697 |      0.0367 | 0.1020 ± 0.0067 |
| phase-flip    | (53, 54, 52)    | spread 2 of 6                                                                                     |          52 |                     0.0487 |      0.0435 | 0.0535 ± 0.0050 |
| phase-flip    | (45, 46, 37)    | spread 3 of 6                                                                                     |          37 |                     0.0612 |      0.0409 | 0.1275 ± 0.0074 |
| phase-flip    | (132, 134, 133) | spread 4 of 6                                                                                     |         132 |                     0.0444 |      0.4227 | 0.0615 ± 0.0054 |
| phase-flip    | (32, 34, 33)    | spread 5 of 6                                                                                     |          32 |                     0.0506 |      0.0664 | 0.0555 ± 0.0051 |
| phase-flip    | (77, 84, 85)    | spread 6 of 6                                                                                     |          77 |                     0.1591 |      0.1382 | 0.1910 ± 0.0082 |
| no correction | Fez 148         | same qubit as bit-flip (149, 150, 148)                                                            |         148 |                     0.0252 |      0.0321 | 0.0380 ± 0.0043 |
| no correction | Fez 144         | same qubit as bit-flip (143, 142, 144)                                                            |         144 |                     0.0381 |      0.0460 | 0.0920 ± 0.0065 |
| no correction | Fez 60          | same qubit as bit-flip (60, 62, 61)                                                               |          60 |                     0.0208 |      0.0314 | 0.1050 ± 0.0069 |
| no correction | Fez 22          | same qubit as bit-flip (24, 23, 22)                                                               |          22 |                     0.0886 |      0.0532 | 0.0630 ± 0.0054 |
| no correction | Fez 155         | same qubit as bit-flip (154, 153, 155)                                                            |         155 |                     0.0361 |      0.0552 | 0.0805 ± 0.0061 |
| no correction | Fez 4           | same qubit as bit-flip (6, 5, 4)                                                                  |           4 |                     0.0205 |      0.0366 | 0.1025 ± 0.0068 |
| no correction | Fez 36          | same qubit as phase-flip (41, 40, 36)                                                             |          36 |                     0.0378 |      0.0500 | 0.0635 ± 0.0055 |
| no correction | Fez 52          | same qubit as phase-flip (53, 54, 52)                                                             |          52 |                     0.0526 |      0.0506 | 0.0715 ± 0.0058 |
| no correction | Fez 32          | same qubit as phase-flip (32, 34, 33)                                                             |          32 |                     0.0490 |      0.0731 | 0.0810 ± 0.0061 |
| no correction | Fez 77          | same qubit as phase-flip (77, 84, 85)                                                             |          77 |                     0.0336 |      0.0378 | 0.1025 ± 0.0068 |
| bit-flip      | (3, 16, 23)     | protects best qubit today (3)                                                                     |          23 |                     0.0180 |      0.0159 | 0.0735 ± 0.0058 |
| bit-flip      | (49, 48, 50)    | best anywhere today                                                                               |          50 |                     0.0130 |      0.0185 | 0.0480 ± 0.0048 |
| no correction | Fez 50          | same qubit as bit-flip (49, 48, 50)                                                               |          50 |                     0.0413 |      0.0357 | 0.0415 ± 0.0045 |
| phase-flip    | (51, 58, 50)    | best anywhere today                                                                               |          50 |                     0.0178 |      0.0256 | 0.0365 ± 0.0042 |

## QPU time

IBM charged 57.0 s of QPU time for the job.

## What one run can't show

- One day. Whether a mapping's error, and how well it was predicted, hold from day to day needs the other runs: all_runs.csv has them all.
- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk, leakage, errors that build up the same way on every gate (a slightly wrong rotation), and drift during the day. Where the machine is worse than predicted, these are the likely reasons.
