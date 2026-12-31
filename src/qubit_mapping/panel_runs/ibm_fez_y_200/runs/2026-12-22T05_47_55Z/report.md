# Panel run on ibm_fez, 2026-12-22: 200 Y gates

Job `dcl0u2pkg2os73en2n1g`, submitted 2026-12-22T05:47:55+00:00 (UTC): 224 circuits of 1000 shots, every mapping starting once in each of |0> and |1>. The panel was picked 2026-12-18T01:16:52+00:00. The calibration's picks ran at 50, 100, 200, 400 gates, for break-even, and each of their codes, with no correction on its qubit, also at the length today's calibration predicted it breaks even at; the rest at 200.

Each circuit's error is predicted two ways: by a simulator built from the calibration saved just before the job (`ibm_fez_calibrations_2026-12-22T02_40_50Z.csv`, 3.1 hours before it was submitted), and by IBM's model (FakeFez, numbers from 2025-02-26), the noise model that ships with Qiskit, which is what a simulation of this machine uses without a fresh calibration.

An error is the chance of reading the wrong answer, averaged over the starting states. With 1000 shots, the machine's errors have shot noise of about ±0.006 (one standard deviation).

![predicted vs measured](plot.png)

## How far each prediction can be trusted

The calibration data simulator against IBM's model (FakeFez, numbers from 2025-02-26), over the mappings that ran at 200 gates. Order: the rank correlation between the prediction and the machine's errors (1 = the same order, 0 = unrelated), with a 95% range from resampling the mappings; a range that includes 0 means this run alone can't tell the prediction from guessing. The spread is the fairest test, since the picks are all predicted low. Level: how many times the predicted error the machine's was (the median over the option's mappings; 1 = right on average, above 1 = the machine was worse). Code or no correction: on how many of the codes' same-qubit pairs the prediction had the lower of the two right.

| check                                 | mappings | calibration data simulator |           IBM's model |
|---------------------------------------|---------:|---------------------------:|----------------------:|
| order: all mappings                   |       53 |       0.08 (-0.20 to 0.34) |  0.14 (-0.16 to 0.41) |
| order: the spread only                |       18 |       0.33 (-0.27 to 0.72) |  0.05 (-0.50 to 0.59) |
| order: no correction                  |       25 |       0.16 (-0.25 to 0.53) | -0.22 (-0.60 to 0.23) |
| order: bit-flip                       |       13 |       0.01 (-0.57 to 0.57) |  0.38 (-0.30 to 0.85) |
| order: phase-flip                     |       15 |       0.34 (-0.22 to 0.80) |   0.66 (0.10 to 0.97) |
| level: no correction                  |       25 |                      1.15x |                 1.64x |
| level: bit-flip                       |       13 |                      2.58x |                 2.34x |
| level: phase-flip                     |       15 |                      1.84x |                 1.83x |
| code or no correction: which is lower |       28 |                right on 19 |           right on 17 |

## The codes against no correction on the same qubit

Each code mapping next to no correction on the qubit it was read out on. The code lowered the error when the difference (no correction minus the code) is above 0.

- bit-flip: lower than no correction on 5 of 13 on the machine (2 by more than two standard deviations), predicted on 7 of 13 by today's calibration and 7 of 13 by IBM's model
- phase-flip: lower than no correction on 6 of 15 on the machine (4 by more than two standard deviations), predicted on 7 of 15 by today's calibration and 5 of 15 by IBM's model

The spread of these errors split as in mapping_sweep.py: which placement, whether it uses the code, and the rest (the code's benefit changing from placement to placement).

| part of the spread                | calibration data simulator | machine |
|-----------------------------------|---------------------------:|--------:|
| bit-flip: which placement         |                        60% |     45% |
| bit-flip: code or no correction   |                         6% |      0% |
| bit-flip: the rest                |                        34% |     54% |
| phase-flip: which placement       |                        53% |     53% |
| phase-flip: code or no correction |                         2% |      1% |
| phase-flip: the rest              |                        45% |     46% |

## Break-even: the codes against no correction on the same qubit, by length

How much each code lowered the error against no correction on the qubit it is read out on (no correction minus the code, on the machine, ± one standard deviation of shot noise; above 0 the code did better), and the length from which the code stays better on the machine (counting the length its predicted break-even ran at too). One run is noisy; break-even across days comes from all_runs.csv.

| code       | mapping         | read out on | why it ran                                                           |       50 gates |      100 gates |      200 gates |      400 gates | pays off from |
|------------|-----------------|------------:|----------------------------------------------------------------------|---------------:|---------------:|---------------:|---------------:|--------------:|
| bit-flip   | (145, 146, 144) |         144 | best anywhere on 2026-12-18                                          | -0.021 ± 0.006 | -0.007 ± 0.007 | +0.008 ± 0.008 | +0.008 ± 0.011 |           200 |
| phase-flip | (141, 140, 142) |         142 | best anywhere on 2026-12-18                                          | -0.005 ± 0.005 | -0.005 ± 0.005 | +0.006 ± 0.006 | -0.005 ± 0.007 |    not by 400 |
| bit-flip   | (8, 7, 9)       |           9 | protects best qubit on 2026-12-18 (1); protects best qubit today (1) | -0.028 ± 0.007 | -0.046 ± 0.007 | -0.016 ± 0.009 | +0.006 ± 0.010 |           400 |
| bit-flip   | (9, 7, 8)       |           9 | protects best qubit on 2026-12-18 (2); protects best qubit today (3) | -0.034 ± 0.007 | -0.059 ± 0.008 | -0.037 ± 0.009 | -0.038 ± 0.011 |    not by 400 |
| bit-flip   | (7, 8, 9)       |           9 | protects best qubit on 2026-12-18 (3); protects best qubit today (2) | -0.043 ± 0.007 | -0.062 ± 0.008 | -0.026 ± 0.009 | -0.007 ± 0.010 |    not by 400 |
| phase-flip | (8, 7, 9)       |           9 | protects best qubit on 2026-12-18 (1); protects best qubit today (1) | -0.031 ± 0.007 | -0.053 ± 0.007 | -0.022 ± 0.009 | -0.019 ± 0.011 |    not by 400 |
| phase-flip | (9, 7, 8)       |           9 | protects best qubit on 2026-12-18 (2)                                | -0.042 ± 0.007 | -0.053 ± 0.007 | -0.041 ± 0.009 | -0.017 ± 0.011 |    not by 400 |
| phase-flip | (7, 8, 9)       |           9 | protects best qubit on 2026-12-18 (3)                                | -0.051 ± 0.008 | -0.065 ± 0.008 | -0.028 ± 0.009 | -0.012 ± 0.011 |    not by 400 |
| bit-flip   | (9, 8, 10)      |          10 | best anywhere today                                                  | +0.004 ± 0.006 | -0.010 ± 0.006 | +0.008 ± 0.007 | +0.037 ± 0.009 |           200 |
| phase-flip | (10, 11, 9)     |           9 | protects best qubit today (2)                                        | -0.025 ± 0.007 | -0.037 ± 0.007 | -0.012 ± 0.009 | -0.012 ± 0.011 |    not by 400 |
| phase-flip | (9, 11, 10)     |           9 | protects best qubit today (3)                                        | -0.029 ± 0.007 | -0.049 ± 0.007 | -0.022 ± 0.009 | -0.025 ± 0.011 |    not by 400 |
| phase-flip | (131, 138, 132) |         132 | best anywhere today                                                  | -0.034 ± 0.006 | -0.030 ± 0.006 | -0.039 ± 0.007 | -0.113 ± 0.010 |    not by 400 |

Where each prediction said each of the calibration's code picks would start beating no correction on its qubit, read off error curves worked out from 0 to 1000 gates, and what the machine did at the length today's calibration predicted (the code and no correction on its qubit both ran there). The prediction says the code and no correction are level there, so if the code was lower on the machine, it broke even sooner than predicted, and if higher, later or not at all. The probe's break-even (probe_model.py) comes from the probe run in the same job: each qubit's readout error and per-gate flip chance, and the code's own error at its shortest length.

| code       | mapping         | read out on | the calibration data simulator predicted |       on the machine there (broke even...) | IBM's model (FakeFez, numbers from 2025-02-26) predicted | the probe predicted |
|------------|-----------------|------------:|-----------------------------------------:|-------------------------------------------:|---------------------------------------------------------:|--------------------:|
| bit-flip   | (8, 7, 9)       |           9 |                              not by 1000 |                                          - |                                                229 gates |            73 gates |
| bit-flip   | (9, 7, 8)       |           9 |                              not by 1000 |                                          - |                                                308 gates |            84 gates |
| bit-flip   | (7, 8, 9)       |           9 |                              not by 1000 |                                          - |                                                352 gates |           104 gates |
| bit-flip   | (145, 146, 144) |         144 |                                 30 gates | -0.013 ± 0.006 at 30: later, or not at all |                                                124 gates |            56 gates |
| phase-flip | (8, 7, 9)       |           9 |                              not by 1000 |                                          - |                                              not by 1000 |            74 gates |
| phase-flip | (9, 7, 8)       |           9 |                              not by 1000 |                                          - |                                              not by 1000 |            90 gates |
| phase-flip | (7, 8, 9)       |           9 |                              not by 1000 |                                          - |                                              not by 1000 |           104 gates |
| phase-flip | (141, 140, 142) |         142 |                                 43 gates | -0.014 ± 0.005 at 43: later, or not at all |                                                 57 gates |           112 gates |
| bit-flip   | (9, 8, 10)      |          10 |                                 52 gates | -0.015 ± 0.005 at 52: later, or not at all |                                                 93 gates |         not by 1000 |
| phase-flip | (10, 11, 9)     |           9 |                              not by 1000 |                                          - |                                              not by 1000 |            65 gates |
| phase-flip | (9, 11, 10)     |           9 |                              not by 1000 |                                          - |                                              not by 1000 |            70 gates |
| phase-flip | (131, 138, 132) |         132 |                                 63 gates | -0.046 ± 0.006 at 63: later, or not at all |                                                 99 gates |         not by 1000 |

## Qiskit's pick, and the calibration's

For each option, the error each pick measured at 200 gates and where it came among the option's mappings that ran: the mapping Qiskit's noise-aware layout (VF2PostLayout) picked today; the calibration's pick today (the best qubit for no correction, a code's best placement anywhere); and the calibration's pick on the day the panel was picked, which runs every time.

| option        | Qiskit's pick today                    | the calibration's today                   | the calibration's on day 1                | lowest measured |
|---------------|----------------------------------------|-------------------------------------------|-------------------------------------------|----------------:|
| no correction | Fez 50: 0.1085, 19th lowest of 25      | Fez 9: 0.0745, 14th lowest of 25          | Fez 9: 0.0745, 14th lowest of 25          |          0.0345 |
| bit-flip      | (71, 58, 70): 0.0435, 1st lowest of 13 | (9, 8, 10): 0.0545, 2nd lowest of 13      | (145, 146, 144): 0.0720, 5th lowest of 13 |          0.0435 |
| phase-flip    | (71, 58, 70): 0.0520, 3rd lowest of 15 | (131, 138, 132): 0.0740, 6th lowest of 15 | (141, 140, 142): 0.0295, 1st lowest of 15 |          0.0295 |

## Every mapping that ran at 200 gates

| option        | mapping         | why it ran                                                                       | read out on | calibration data simulator | IBM's model |         machine |
|---------------|-----------------|----------------------------------------------------------------------------------|------------:|---------------------------:|------------:|----------------:|
| no correction | Fez 9           | best qubit on 2026-12-18; best qubit today                                       |           9 |                     0.0132 |      0.0306 | 0.0745 ± 0.0059 |
| bit-flip      | (8, 7, 9)       | protects best qubit on 2026-12-18 (1); protects best qubit today (1)             |           9 |                     0.0218 |      0.0329 | 0.0905 ± 0.0064 |
| bit-flip      | (9, 7, 8)       | protects best qubit on 2026-12-18 (2); protects best qubit today (3)             |           9 |                     0.0269 |      0.0389 | 0.1110 ± 0.0070 |
| bit-flip      | (7, 8, 9)       | protects best qubit on 2026-12-18 (3); protects best qubit today (2)             |           9 |                     0.0264 |      0.0420 | 0.1005 ± 0.0067 |
| bit-flip      | (145, 146, 144) | best anywhere on 2026-12-18                                                      |         144 |                     0.0314 |      0.0292 | 0.0720 ± 0.0058 |
| no correction | Fez 144         | same qubit as bit-flip (145, 146, 144)                                           |         144 |                     0.0911 |      0.0373 | 0.0800 ± 0.0061 |
| phase-flip    | (8, 7, 9)       | protects best qubit on 2026-12-18 (1); protects best qubit today (1)             |           9 |                     0.0404 |      0.0402 | 0.0960 ± 0.0066 |
| phase-flip    | (9, 7, 8)       | protects best qubit on 2026-12-18 (2)                                            |           9 |                     0.0454 |      0.0461 | 0.1155 ± 0.0071 |
| phase-flip    | (7, 8, 9)       | protects best qubit on 2026-12-18 (3)                                            |           9 |                     0.0452 |      0.0493 | 0.1025 ± 0.0068 |
| phase-flip    | (141, 140, 142) | best anywhere on 2026-12-18                                                      |         142 |                     0.0456 |      0.0314 | 0.0295 ± 0.0038 |
| no correction | Fez 142         | same qubit as phase-flip (141, 140, 142)                                         |         142 |                     0.0610 |      0.0628 | 0.0360 ± 0.0042 |
| no correction | Fez 6           | Qiskit's pick on 2026-12-18                                                      |           6 |                     0.0479 |      0.0500 | 0.0530 ± 0.0050 |
| bit-flip      | (5, 6, 4)       | Qiskit's pick on 2026-12-18                                                      |           4 |                     0.0481 |      0.0581 | 0.1240 ± 0.0073 |
| phase-flip    | (5, 6, 4)       | Qiskit's pick on 2026-12-18                                                      |           4 |                     0.0488 |      0.0588 | 0.1075 ± 0.0068 |
| no correction | Fez 91          | spread 1 of 6                                                                    |          91 |                     0.0381 |      0.0352 | 0.0735 ± 0.0058 |
| no correction | Fez 109         | spread 2 of 6                                                                    |         109 |                     0.0865 |      0.0636 | 0.1250 ± 0.0074 |
| no correction | Fez 117         | spread 3 of 6                                                                    |         117 |                     0.0634 |      0.0372 | 0.0535 ± 0.0050 |
| no correction | Fez 40          | spread 4 of 6                                                                    |          40 |                     0.0645 |      0.0484 | 0.0515 ± 0.0049 |
| no correction | Fez 92          | spread 5 of 6                                                                    |          92 |                     0.0918 |      0.0496 | 0.0685 ± 0.0056 |
| no correction | Fez 100         | spread 6 of 6                                                                    |         100 |                     0.1735 |      0.0225 | 0.2380 ± 0.0095 |
| bit-flip      | (131, 138, 132) | spread 1 of 6                                                                    |         132 |                     0.0246 |      0.0353 | 0.0990 ± 0.0067 |
| bit-flip      | (122, 124, 123) | spread 2 of 6                                                                    |         122 |                     0.0482 |      0.0464 | 0.0780 ± 0.0060 |
| bit-flip      | (53, 52, 39)    | spread 3 of 6                                                                    |          39 |                     0.0373 |      0.0305 | 0.1110 ± 0.0070 |
| bit-flip      | (136, 142, 143) | spread 4 of 6                                                                    |         136 |                     0.0579 |      0.0315 | 0.0635 ± 0.0055 |
| bit-flip      | (93, 79, 73)    | spread 5 of 6                                                                    |          73 |                     0.0561 |      0.0441 | 0.1030 ± 0.0068 |
| bit-flip      | (82, 96, 83)    | spread 6 of 6                                                                    |          82 |                     0.0794 |      0.0802 | 0.0655 ± 0.0055 |
| phase-flip    | (107, 106, 108) | spread 1 of 6                                                                    |         108 |                     0.0399 |      0.5000 | 0.0590 ± 0.0053 |
| phase-flip    | (124, 125, 117) | spread 2 of 6                                                                    |         117 |                     0.0553 |      0.0333 | 0.0465 ± 0.0047 |
| phase-flip    | (88, 97, 87)    | spread 3 of 6                                                                    |          88 |                     0.0557 |      0.0425 | 0.0555 ± 0.0051 |
| phase-flip    | (100, 101, 116) | spread 4 of 6                                                                    |         116 |                     0.0679 |      0.0662 | 0.1250 ± 0.0074 |
| phase-flip    | (54, 53, 52)    | spread 5 of 6                                                                    |          52 |                     0.0823 |      0.0771 | 0.0880 ± 0.0063 |
| phase-flip    | (150, 149, 151) | spread 6 of 6                                                                    |         151 |                     0.1937 |      0.1600 | 0.2080 ± 0.0091 |
| no correction | Fez 4           | same qubit as bit-flip (5, 6, 4)                                                 |           4 |                     0.0463 |      0.0408 | 0.1340 ± 0.0076 |
| no correction | Fez 132         | same qubit as bit-flip (131, 138, 132); same qubit as phase-flip (131, 138, 132) |         132 |                     0.0483 |      0.0510 | 0.0345 ± 0.0041 |
| no correction | Fez 122         | same qubit as bit-flip (122, 124, 123)                                           |         122 |                     0.0909 |      0.0554 | 0.0685 ± 0.0056 |
| no correction | Fez 39          | same qubit as bit-flip (53, 52, 39)                                              |          39 |                     0.0812 |      0.0382 | 0.0615 ± 0.0054 |
| no correction | Fez 136         | same qubit as bit-flip (136, 142, 143)                                           |         136 |                     0.0543 |      0.0451 | 0.0500 ± 0.0049 |
| no correction | Fez 73          | same qubit as bit-flip (93, 79, 73)                                              |          73 |                     0.0776 |      0.0349 | 0.0890 ± 0.0064 |
| no correction | Fez 82          | same qubit as bit-flip (82, 96, 83)                                              |          82 |                     0.0376 |      0.0512 | 0.1555 ± 0.0081 |
| no correction | Fez 108         | same qubit as phase-flip (107, 106, 108)                                         |         108 |                     0.1193 |      0.0498 | 0.0815 ± 0.0061 |
| no correction | Fez 88          | same qubit as phase-flip (88, 97, 87)                                            |          88 |                     0.0695 |      0.0458 | 0.0450 ± 0.0046 |
| no correction | Fez 116         | same qubit as phase-flip (100, 101, 116)                                         |         116 |                     0.0583 |      0.0388 | 0.0830 ± 0.0062 |
| no correction | Fez 52          | same qubit as phase-flip (54, 53, 52)                                            |          52 |                     0.0825 |      0.0389 | 0.1960 ± 0.0089 |
| no correction | Fez 151         | same qubit as phase-flip (150, 149, 151)                                         |         151 |                     0.0462 |      0.0521 | 0.0540 ± 0.0051 |
| bit-flip      | (9, 8, 10)      | best anywhere today                                                              |          10 |                     0.0181 |      0.0261 | 0.0545 ± 0.0051 |
| no correction | Fez 10          | same qubit as bit-flip (9, 8, 10)                                                |          10 |                     0.0389 |      0.0453 | 0.0625 ± 0.0054 |
| phase-flip    | (10, 11, 9)     | protects best qubit today (2)                                                    |           9 |                     0.0413 |      0.0374 | 0.0865 ± 0.0063 |
| phase-flip    | (9, 11, 10)     | protects best qubit today (3)                                                    |           9 |                     0.0442 |      0.0442 | 0.0960 ± 0.0066 |
| phase-flip    | (131, 138, 132) | best anywhere today                                                              |         132 |                     0.0232 |      0.0347 | 0.0740 ± 0.0059 |
| no correction | Fez 50          | Qiskit's pick today                                                              |          50 |                     0.0566 |      0.0388 | 0.1085 ± 0.0070 |
| bit-flip      | (71, 58, 70)    | Qiskit's pick today                                                              |          70 |                     0.0319 |      0.0321 | 0.0435 ± 0.0046 |
| phase-flip    | (71, 58, 70)    | Qiskit's pick today                                                              |          70 |                     0.0333 |      0.0372 | 0.0520 ± 0.0050 |
| no correction | Fez 70          | same qubit as bit-flip (71, 58, 70)                                              |          70 |                     0.0536 |      0.0636 | 0.1185 ± 0.0072 |

## QPU time

IBM charged 65.0 s of QPU time for the job.

## What one run can't show

- One day. Whether a mapping's error, and how well it was predicted, hold from day to day needs the other runs: all_runs.csv has them all.
- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk, leakage, errors that build up the same way on every gate (a slightly wrong rotation), and drift during the day. Where the machine is worse than predicted, these are the likely reasons.
