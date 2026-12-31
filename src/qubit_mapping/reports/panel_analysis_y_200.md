# The panel runs together: answers to the five research questions

Runs with results: 4 on ibm_fez, 3 on ibm_kingston. Every number here comes from mapping_panel_hardware.py's runs and the daily calibrations; one run's details are in its own report.

![staleness](../images/panel_analysis_y_200_staleness.png)

![break-even](../images/panel_analysis_y_200_break_even.png)

## 1. Placement against code

The spread of the errors split three ways, as in mapping_sweep.py: which placement / whether it uses the code / the rest (the code's benefit changing from placement to placement). On the machine, over the codes' same-qubit pairs that ran at NUM_GATES; on the calibration data simulator, over the same pairs and over every placement on the chip (the run's ranking).

| run                 | code       |         machine | simulator, same pairs | simulator, every placement |
|---------------------|------------|----------------:|----------------------:|---------------------------:|
| fez 2026-12-18      | bit-flip   |  73% / 3% / 24% |        45% / 1% / 54% |             75% / 0% / 25% |
| fez 2026-12-18      | phase-flip |  47% / 1% / 51% |        50% / 1% / 49% |             75% / 0% / 25% |
| fez 2026-12-22      | bit-flip   |  45% / 0% / 54% |        60% / 6% / 34% |             74% / 1% / 25% |
| fez 2026-12-22      | phase-flip |  53% / 1% / 46% |        53% / 2% / 45% |             75% / 0% / 25% |
| fez 2026-12-27      | bit-flip   | 46% / 21% / 33% |        45% / 8% / 47% |             80% / 1% / 19% |
| fez 2026-12-27      | phase-flip |  48% / 4% / 47% |        48% / 2% / 50% |             81% / 0% / 19% |
| fez 2026-12-29      | bit-flip   | 57% / 19% / 24% |        71% / 5% / 24% |             79% / 1% / 21% |
| fez 2026-12-29      | phase-flip |  53% / 1% / 46% |        51% / 0% / 48% |             79% / 0% / 21% |
| kingston 2026-12-18 | bit-flip   |  46% / 2% / 52% |        73% / 1% / 27% |             74% / 0% / 26% |
| kingston 2026-12-18 | phase-flip |  71% / 1% / 28% |        59% / 3% / 38% |             74% / 0% / 26% |
| kingston 2026-12-23 | bit-flip   |  41% / 1% / 58% |        74% / 1% / 25% |             76% / 0% / 24% |
| kingston 2026-12-23 | phase-flip |  45% / 6% / 49% |        52% / 8% / 40% |             74% / 1% / 25% |
| kingston 2026-12-29 | bit-flip   |  47% / 9% / 43% |         91% / 0% / 9% |             75% / 0% / 25% |
| kingston 2026-12-29 | phase-flip |  84% / 3% / 13% |        54% / 1% / 45% |             74% / 0% / 26% |

Day to day on ibm_fez: how much one mapping's measured error moves from run to run (the median standard deviation), next to how much the mappings' averages differ.

| option        | one mapping, run to run | across mappings | mappings |
|---------------|------------------------:|----------------:|---------:|
| no correction |                  0.0157 |          0.0519 |       24 |
| bit-flip      |                  0.0145 |          0.0176 |       12 |
| phase-flip    |                  0.0099 |          0.0626 |       12 |

Day to day on ibm_kingston: how much one mapping's measured error moves from run to run (the median standard deviation), next to how much the mappings' averages differ.

| option        | one mapping, run to run | across mappings | mappings |
|---------------|------------------------:|----------------:|---------:|
| no correction |                  0.0134 |          0.1563 |       19 |
| bit-flip      |                  0.0108 |          0.0348 |       11 |
| phase-flip    |                  0.0117 |          0.0506 |       10 |

## 2. Break-even

Each calibration code pick in each run: where the machine's gains (no correction's error minus the code's) first cross 0 between the lengths it ran at, and from which length they stay above 0, next to where each prediction put it. The same placement in different runs shows how far its break-even moves from day to day; different placements in one run, how far it moves with the qubits.

| run                 | code       | mapping         | read out on | pick                                                 | machine: crosses 0 at | machine: stays above from | calibration data simulator | IBM's model |   the probe | the probe, joint bits |
|---------------------|------------|-----------------|------------:|------------------------------------------------------|----------------------:|--------------------------:|---------------------------:|------------:|------------:|----------------------:|
| fez 2026-12-18      | bit-flip   | (145, 146, 144) |         144 | best anywhere, day 1 and today                       |                     - |                         - |                   23 gates |   124 gates |    35 gates |              37 gates |
| fez 2026-12-18      | phase-flip | (141, 140, 142) |         142 | best anywhere, day 1 and today                       |                     - |                         - |                   43 gates |    57 gates |   282 gates |             292 gates |
| fez 2026-12-18      | bit-flip   | (8, 7, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   229 gates |   127 gates |             137 gates |
| fez 2026-12-18      | bit-flip   | (9, 7, 8)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   308 gates |   136 gates |             147 gates |
| fez 2026-12-18      | bit-flip   | (7, 8, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   352 gates |   339 gates |             343 gates |
| fez 2026-12-18      | phase-flip | (8, 7, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |   106 gates |             120 gates |
| fez 2026-12-18      | phase-flip | (9, 7, 8)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |   114 gates |             130 gates |
| fez 2026-12-18      | phase-flip | (7, 8, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |   147 gates |             170 gates |
| fez 2026-12-22      | bit-flip   | (145, 146, 144) |         144 | best anywhere, day 1                                 |                   148 |                       200 |                   30 gates |   124 gates |    56 gates |              61 gates |
| fez 2026-12-22      | phase-flip | (141, 140, 142) |         142 | best anywhere, day 1                                 |                   143 |                         - |                   43 gates |    57 gates |   112 gates |             118 gates |
| fez 2026-12-22      | bit-flip   | (8, 7, 9)       |           9 | protects best qubit, day 1 and today                 |                   345 |                       400 |                not by 1000 |   229 gates |    73 gates |              73 gates |
| fez 2026-12-22      | bit-flip   | (9, 7, 8)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   308 gates |    84 gates |              84 gates |
| fez 2026-12-22      | bit-flip   | (7, 8, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   352 gates |   104 gates |             104 gates |
| fez 2026-12-22      | phase-flip | (8, 7, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |    74 gates |              74 gates |
| fez 2026-12-22      | phase-flip | (9, 7, 8)       |           9 | protects best qubit, day 1                           |                     - |                         - |                not by 1000 | not by 1000 |    90 gates |              91 gates |
| fez 2026-12-22      | phase-flip | (7, 8, 9)       |           9 | protects best qubit, day 1                           |                     - |                         - |                not by 1000 | not by 1000 |   104 gates |             104 gates |
| fez 2026-12-22      | bit-flip   | (9, 8, 10)      |          10 | best anywhere, today                                 |                     0 |                       200 |                   52 gates |    93 gates | not by 1000 |           not by 1000 |
| fez 2026-12-22      | phase-flip | (10, 11, 9)     |           9 | protects best qubit, today                           |                     - |                         - |                not by 1000 | not by 1000 |    65 gates |              67 gates |
| fez 2026-12-22      | phase-flip | (9, 11, 10)     |           9 | protects best qubit, today                           |                     - |                         - |                not by 1000 | not by 1000 |    70 gates |              72 gates |
| fez 2026-12-22      | phase-flip | (131, 138, 132) |         132 | best anywhere, today                                 |                     - |                         - |                   63 gates |    99 gates | not by 1000 |           not by 1000 |
| fez 2026-12-27      | phase-flip | (141, 140, 142) |         142 | best anywhere, day 1                                 |                   317 |                       400 |                   40 gates |    57 gates |   174 gates |             180 gates |
| fez 2026-12-27      | bit-flip   | (145, 146, 144) |         144 | best anywhere, day 1                                 |                     - |                         - |                   48 gates |   124 gates |   161 gates |             157 gates |
| fez 2026-12-27      | bit-flip   | (47, 46, 48)    |          48 | best anywhere, today                                 |                     - |                         - |                   49 gates |   140 gates |     3 gates |               1 gates |
| fez 2026-12-27      | bit-flip   | (8, 7, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   229 gates |    70 gates |              66 gates |
| fez 2026-12-27      | bit-flip   | (9, 7, 8)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   308 gates |   121 gates |             112 gates |
| fez 2026-12-27      | bit-flip   | (7, 8, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   352 gates |   143 gates |             138 gates |
| fez 2026-12-27      | phase-flip | (8, 7, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |    73 gates |              75 gates |
| fez 2026-12-27      | phase-flip | (9, 7, 8)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |    93 gates |              96 gates |
| fez 2026-12-27      | phase-flip | (7, 8, 9)       |           9 | protects best qubit, day 1                           |                     - |                         - |                not by 1000 | not by 1000 |   101 gates |             104 gates |
| fez 2026-12-27      | phase-flip | (10, 11, 9)     |           9 | protects best qubit, today                           |                     - |                         - |                not by 1000 | not by 1000 |    65 gates |              68 gates |
| fez 2026-12-27      | phase-flip | (3, 4, 2)       |           2 | best anywhere, today                                 |                    58 |                        63 |                   63 gates |   220 gates |   103 gates |             105 gates |
| fez 2026-12-29      | bit-flip   | (145, 146, 144) |         144 | best anywhere, day 1                                 |                     - |                         - |                   45 gates |   124 gates | not by 1000 |           not by 1000 |
| fez 2026-12-29      | phase-flip | (141, 140, 142) |         142 | best anywhere, day 1 and today                       |                    70 |                       100 |                   45 gates |    57 gates |    62 gates |              63 gates |
| fez 2026-12-29      | bit-flip   | (8, 7, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   229 gates |    88 gates |             101 gates |
| fez 2026-12-29      | bit-flip   | (9, 7, 8)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   308 gates |   151 gates |             180 gates |
| fez 2026-12-29      | bit-flip   | (7, 8, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 |   352 gates |   139 gates |             166 gates |
| fez 2026-12-29      | phase-flip | (8, 7, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |    87 gates |              93 gates |
| fez 2026-12-29      | phase-flip | (9, 7, 8)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |   105 gates |             115 gates |
| fez 2026-12-29      | phase-flip | (7, 8, 9)       |           9 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |   112 gates |             123 gates |
| fez 2026-12-29      | bit-flip   | (47, 46, 48)    |          48 | best anywhere, today                                 |                     - |                         - |                   89 gates |   140 gates |     5 gates |               3 gates |
| kingston 2026-12-18 | bit-flip   | (16, 3, 23)     |          23 | protects best qubit, day 1 and today                 |                     0 |                         - |                  195 gates |   160 gates |    16 gates |        from the start |
| kingston 2026-12-18 | bit-flip   | (22, 21, 23)    |          23 | protects best qubit, day 1 and today                 |                    55 |                       100 |                  214 gates |   205 gates |    85 gates |              89 gates |
| kingston 2026-12-18 | bit-flip   | (23, 3, 16)     |          23 | protects best qubit, day 1 and today                 |                    73 |                         - |                  310 gates |   228 gates |   879 gates |             703 gates |
| kingston 2026-12-18 | bit-flip   | (124, 125, 123) |         123 | best anywhere, day 1 and today                       |                    95 |                       100 |                  166 gates |   185 gates |    70 gates |              70 gates |
| kingston 2026-12-18 | phase-flip | (16, 3, 23)     |          23 | protects best qubit / best anywhere, day 1 and today |                     0 |                         - |                not by 1000 |   243 gates |    49 gates |              49 gates |
| kingston 2026-12-18 | phase-flip | (22, 21, 23)    |          23 | protects best qubit, day 1 and today                 |                     0 |                        50 |                not by 1000 | not by 1000 |    65 gates |              68 gates |
| kingston 2026-12-18 | phase-flip | (23, 3, 16)     |          23 | protects best qubit, day 1 and today                 |                    62 |                         - |                not by 1000 | not by 1000 |   717 gates |             972 gates |
| kingston 2026-12-23 | bit-flip   | (49, 48, 50)    |          50 | best anywhere, today                                 |                     - |                         - |                   43 gates |    79 gates | not by 1000 |           not by 1000 |
| kingston 2026-12-23 | bit-flip   | (16, 3, 23)     |          23 | protects best qubit, day 1 and today                 |                    89 |                         - |                  170 gates |   160 gates |   423 gates |             382 gates |
| kingston 2026-12-23 | bit-flip   | (22, 21, 23)    |          23 | protects best qubit, day 1                           |                    64 |                       100 |                  364 gates |   205 gates |    88 gates |              92 gates |
| kingston 2026-12-23 | bit-flip   | (23, 3, 16)     |          23 | protects best qubit, day 1 and today                 |                     - |                         - |                  330 gates |   228 gates |   532 gates |             468 gates |
| kingston 2026-12-23 | bit-flip   | (124, 125, 123) |         123 | best anywhere, day 1                                 |                   141 |                       200 |                  134 gates |   185 gates |    22 gates |              22 gates |
| kingston 2026-12-23 | phase-flip | (16, 3, 23)     |          23 | protects best qubit / best anywhere, day 1 and today |                    88 |                         - |                not by 1000 |   243 gates |   545 gates |             363 gates |
| kingston 2026-12-23 | phase-flip | (22, 21, 23)    |          23 | protects best qubit, day 1 and today                 |                    81 |                       100 |                not by 1000 | not by 1000 |    87 gates |              92 gates |
| kingston 2026-12-23 | phase-flip | (23, 3, 16)     |          23 | protects best qubit, day 1 and today                 |                     - |                         - |                not by 1000 | not by 1000 |   659 gates |             474 gates |
| kingston 2026-12-23 | bit-flip   | (3, 16, 23)     |          23 | protects best qubit, today                           |                   152 |                         - |                not by 1000 |   214 gates |   648 gates |             571 gates |
| kingston 2026-12-23 | phase-flip | (51, 58, 50)    |          50 | best anywhere, today                                 |                    54 |                         - |                   56 gates |   104 gates |   136 gates |             151 gates |
| kingston 2026-12-29 | bit-flip   | (16, 3, 23)     |          23 | protects best qubit, day 1                           |                     0 |                         - |                   71 gates |   160 gates |    84 gates |              80 gates |
| kingston 2026-12-29 | bit-flip   | (22, 21, 23)    |          23 | protects best qubit, day 1                           |                     0 |                        50 |                   85 gates |   205 gates |    73 gates |              74 gates |
| kingston 2026-12-29 | bit-flip   | (23, 3, 16)     |          23 | protects best qubit, day 1                           |                     0 |                         - |                   98 gates |   228 gates |   112 gates |             105 gates |
| kingston 2026-12-29 | bit-flip   | (124, 125, 123) |         123 | best anywhere, day 1                                 |                     0 |                        50 |                  152 gates |   185 gates |    29 gates |              27 gates |
| kingston 2026-12-29 | phase-flip | (16, 3, 23)     |          23 | protects best qubit / best anywhere, day 1           |                     0 |                         - |                   76 gates |   243 gates |   204 gates |             403 gates |
| kingston 2026-12-29 | phase-flip | (22, 21, 23)    |          23 | protects best qubit, day 1                           |                     0 |                        50 |                   90 gates | not by 1000 |    84 gates |              87 gates |
| kingston 2026-12-29 | phase-flip | (23, 3, 16)     |          23 | protects best qubit, day 1                           |                     0 |                         - |                  107 gates | not by 1000 |   146 gates |             357 gates |
| kingston 2026-12-29 | bit-flip   | (143, 142, 144) |         144 | best anywhere, today                                 |                   138 |                       200 |                   54 gates |    46 gates | not by 1000 |           not by 1000 |
| kingston 2026-12-29 | bit-flip   | (11, 12, 10)    |          10 | protects best qubit, today                           |                    63 |                       100 |                not by 1000 |   251 gates |    73 gates |              74 gates |
| kingston 2026-12-29 | bit-flip   | (12, 11, 10)    |          10 | protects best qubit, today                           |                    88 |                       100 |                not by 1000 |   370 gates |   106 gates |             108 gates |
| kingston 2026-12-29 | bit-flip   | (10, 12, 11)    |          10 | protects best qubit, today                           |                    85 |                       100 |                not by 1000 |   438 gates |   118 gates |             121 gates |
| kingston 2026-12-29 | phase-flip | (11, 12, 10)    |          10 | protects best qubit, today                           |                    69 |                       100 |                not by 1000 | not by 1000 |    87 gates |              91 gates |
| kingston 2026-12-29 | phase-flip | (12, 11, 10)    |          10 | protects best qubit, today                           |                    84 |                       100 |                not by 1000 | not by 1000 |    85 gates |              88 gates |
| kingston 2026-12-29 | phase-flip | (10, 12, 11)    |          10 | protects best qubit, today                           |                    74 |                       100 |                not by 1000 | not by 1000 |    85 gates |              88 gates |
| kingston 2026-12-29 | phase-flip | (73, 72, 79)    |          79 | best anywhere, today                                 |                   283 |                       400 |                not by 1000 | not by 1000 |    82 gates |              83 gates |

## 3. How far the calibration data simulator can be trusted

Each run's rank correlation between each prediction and the machine at NUM_GATES (1 = the same order), with a 95% range from resampling the mappings, the level (how many times the predicted error the machine's was, median over the option's mappings) and on how many same-qubit pairs each had the lower of code and no correction right.

| run                 | prediction                 |            order: all |         order: spread | level: none / bit / phase | code call right |
|---------------------|----------------------------|----------------------:|----------------------:|--------------------------:|----------------:|
| fez 2026-12-18      | calibration data simulator |  0.17 (-0.15 to 0.47) |   0.59 (0.13 to 0.85) |     1.05x / 2.30x / 1.80x |        12 of 22 |
| fez 2026-12-18      | IBM's model                |  0.15 (-0.17 to 0.43) |  0.12 (-0.41 to 0.64) |     1.51x / 2.38x / 1.90x |        11 of 22 |
| fez 2026-12-22      | calibration data simulator |  0.08 (-0.20 to 0.34) |  0.33 (-0.27 to 0.72) |     1.15x / 2.58x / 1.84x |        19 of 28 |
| fez 2026-12-22      | IBM's model                |  0.14 (-0.16 to 0.41) |  0.05 (-0.50 to 0.59) |     1.64x / 2.34x / 1.83x |        17 of 28 |
| fez 2026-12-27      | calibration data simulator |  0.00 (-0.31 to 0.29) |  0.31 (-0.25 to 0.70) |     1.31x / 3.08x / 1.81x |        13 of 25 |
| fez 2026-12-27      | IBM's model                |  0.12 (-0.18 to 0.43) |  0.01 (-0.53 to 0.60) |     1.63x / 2.52x / 2.05x |        14 of 25 |
| fez 2026-12-29      | calibration data simulator |  0.18 (-0.13 to 0.46) |   0.56 (0.11 to 0.84) |     1.15x / 3.09x / 1.58x |        17 of 25 |
| fez 2026-12-29      | IBM's model                | -0.08 (-0.38 to 0.25) |  0.05 (-0.50 to 0.61) |     2.08x / 2.50x / 1.55x |        15 of 25 |
| kingston 2026-12-18 | calibration data simulator |  0.31 (-0.03 to 0.60) |  0.48 (-0.03 to 0.82) |     1.64x / 2.35x / 1.66x |         8 of 21 |
| kingston 2026-12-18 | IBM's model                | -0.07 (-0.42 to 0.31) | -0.07 (-0.58 to 0.49) |     2.40x / 2.28x / 1.35x |        11 of 21 |
| kingston 2026-12-23 | calibration data simulator |   0.36 (0.08 to 0.58) |  0.45 (-0.11 to 0.86) |     2.32x / 2.73x / 1.46x |        15 of 24 |
| kingston 2026-12-23 | IBM's model                |  0.17 (-0.13 to 0.44) |  0.11 (-0.41 to 0.63) |     2.69x / 2.50x / 1.42x |        14 of 24 |
| kingston 2026-12-29 | calibration data simulator |   0.44 (0.18 to 0.65) |  0.40 (-0.20 to 0.82) |     2.44x / 2.27x / 1.64x |        15 of 30 |
| kingston 2026-12-29 | IBM's model                |  0.25 (-0.05 to 0.51) | -0.09 (-0.61 to 0.45) |     2.68x / 2.18x / 1.81x |        15 of 30 |

### How fast it goes stale

Each run predicted again from the daily calibration taken about that many days before its own (the spread's rank correlation, median over runs; day 0 is the run's own calibration).

| machine      | calibration age (days) | order: spread | runs |
|--------------|-----------------------:|--------------:|-----:|
| ibm_fez      |                      0 |          0.45 |    4 |
| ibm_fez      |                      1 |          0.03 |    1 |
| ibm_fez      |                      2 |          0.16 |    3 |
| ibm_fez      |                      3 |          0.16 |    3 |
| ibm_fez      |                      5 |          0.21 |    2 |
| ibm_fez      |                      7 |          0.33 |    2 |
| ibm_fez      |            IBM's model |          0.05 |    4 |
| ibm_kingston |                      0 |          0.45 |    3 |
| ibm_kingston |                      1 |          0.51 |    1 |
| ibm_kingston |                      2 |          0.59 |    1 |
| ibm_kingston |                      3 |          0.44 |    2 |
| ibm_kingston |                      5 |          0.43 |    2 |
| ibm_kingston |                      7 |          0.35 |    1 |
| ibm_kingston |            IBM's model |         -0.07 |    3 |

## 4. Qiskit's pick against the calibration's

For each option, how often one pick's measured error was lower than the other's by more than two standard deviations of shot noise, and the median difference (first minus second; below 0, the first was better).

| option        | picks                                          | first lower / higher | median difference |
|---------------|------------------------------------------------|---------------------:|------------------:|
| no correction | Qiskit's today vs the calibration's today      |           1 / 5 of 7 |           +0.0570 |
| no correction | Qiskit's today vs the calibration's day-1 pick |           1 / 5 of 7 |           +0.0570 |
| no correction | the calibration's today vs its day-1 pick      |           0 / 1 of 7 |           +0.0000 |
| bit-flip      | Qiskit's today vs the calibration's today      |           1 / 3 of 7 |           +0.0170 |
| bit-flip      | Qiskit's today vs the calibration's day-1 pick |           2 / 4 of 7 |           +0.0585 |
| bit-flip      | the calibration's today vs its day-1 pick      |           2 / 1 of 7 |           +0.0000 |
| phase-flip    | Qiskit's today vs the calibration's today      |           1 / 4 of 7 |           +0.0205 |
| phase-flip    | Qiskit's today vs the calibration's day-1 pick |           0 / 5 of 7 |           +0.0225 |
| phase-flip    | the calibration's today vs its day-1 pick      |           1 / 2 of 7 |           +0.0000 |

| run                 | option        | Qiskit's today | the calibration's today | the calibration's day 1 | lowest measured |
|---------------------|---------------|---------------:|------------------------:|------------------------:|----------------:|
| fez 2026-12-18      | no correction |         0.0445 |                  0.0690 |                  0.0690 |          0.0305 |
| fez 2026-12-18      | bit-flip      |         0.1315 |                  0.0575 |                  0.0575 |          0.0470 |
| fez 2026-12-18      | phase-flip    |         0.1130 |                  0.0665 |                  0.0665 |          0.0525 |
| fez 2026-12-22      | no correction |         0.1085 |                  0.0745 |                  0.0745 |          0.0345 |
| fez 2026-12-22      | bit-flip      |         0.0435 |                  0.0545 |                  0.0720 |          0.0435 |
| fez 2026-12-22      | phase-flip    |         0.0520 |                  0.0740 |                  0.0295 |          0.0295 |
| fez 2026-12-27      | no correction |         0.1265 |                  0.0695 |                  0.0695 |          0.0290 |
| fez 2026-12-27      | bit-flip      |         0.1495 |                  0.1325 |                  0.0555 |          0.0555 |
| fez 2026-12-27      | phase-flip    |         0.1400 |                  0.0940 |                  0.0455 |          0.0400 |
| fez 2026-12-29      | no correction |         0.1360 |                  0.0725 |                  0.0725 |          0.0390 |
| fez 2026-12-29      | bit-flip      |         0.0525 |                  0.1210 |                  0.1450 |          0.0525 |
| fez 2026-12-29      | phase-flip    |         0.0590 |                  0.0385 |                  0.0385 |          0.0350 |
| kingston 2026-12-18 | no correction |         0.7090 |                  0.0770 |                  0.0770 |          0.0420 |
| kingston 2026-12-18 | bit-flip      |         0.1000 |                  0.0415 |                  0.0415 |          0.0330 |
| kingston 2026-12-18 | phase-flip    |         0.0725 |                  0.0705 |                  0.0705 |          0.0270 |
| kingston 2026-12-23 | no correction |         0.7780 |                  0.0795 |                  0.0795 |          0.0380 |
| kingston 2026-12-23 | bit-flip      |         0.2355 |                  0.0480 |                  0.0420 |          0.0280 |
| kingston 2026-12-23 | phase-flip    |         0.2320 |                  0.0365 |                  0.0670 |          0.0250 |
| kingston 2026-12-29 | no correction |         0.0985 |                  0.1070 |                  0.0870 |          0.0330 |
| kingston 2026-12-29 | bit-flip      |         0.0480 |                  0.0410 |                  0.0460 |          0.0300 |
| kingston 2026-12-29 | phase-flip    |         0.0465 |                  0.0540 |                  0.0500 |          0.0320 |

## 5. The probe, and past runs

Break-even, machine by machine: how each prediction did on the calibration's code picks. Next to the models:

- the probe three ways: its qubits' flips taken as independent; counted together from its raw bits (probe_joint.py shows how far the two differ); and with no correction's rates from the probe run on half the chip at a time, so that no qubit's neighbours are driven too, as no correction's aren't (only runs from 2026-12-30 on have the halves; probe_model.py)
- the pick's own short runs: each side's measured errors up to 200 gates fit with a fixed error and a share that grows to 0.5, and carried on to the longer lengths. It makes no call up to 200 gates, which it was fit to
- the mapping's last run: at each length, what its gain there was then (so only mappings that ran before have one); and that gain moved by how much the probe's gain there changed between that run and today
- a baseline with no model at all: the code never pays off

Each of the probe's predictions takes the code's fixed cost from the code's own error at the shortest length it ran at, so the shortest length isn't scored, for any prediction. Three scores:

- sign: at each length past the shortest where the machine's gain was clear (beyond two standard deviations), whether the prediction had the right sign (the code better past its predicted break-even, or where it says what the gain is, that gain above 0)
- at 400 gates: whether the code clearly beats no correction at the longest length it ran at (400 gates), right of the picks where the machine was clear; then the machine's wins it caught, and its false alarms
- within 2x: over the picks whose gains crossed 0 after the shortest length and stayed above, how many predictions were within a factor of two of where they crossed, and the median of the prediction over the crossing (above 1, the prediction came too late; not for the short runs, whose fit saw most crossings)

- On fez, the code was clearly better than no correction at 5 of 97 clear lengths past the shortest, and at 400 gates on 3 of 26 picks
- On kingston, the code was clearly better than no correction at 47 of 76 clear lengths past the shortest, and at 400 gates on 16 of 30 picks

| machine  | prediction                            | code picks | sign: right / clear | at 400 gates: right | wins caught / false alarms |               within 2x |
|----------|---------------------------------------|-----------:|--------------------:|--------------------:|---------------------------:|------------------------:|
| fez      | the calibration data simulator        |         40 |       70 / 97 (72%) |       20 / 26 (77%) |                 3 of 3 / 6 |   2 of 4 (median 0.42x) |
| fez      | IBM's model                           |         40 |       72 / 97 (74%) |       13 / 26 (50%) |                3 of 3 / 13 |   3 of 5 (median 0.81x) |
| fez      | the probe                             |         40 |       36 / 97 (37%) |        4 / 26 (15%) |                2 of 3 / 21 |   3 of 5 (median 0.55x) |
| fez      | the probe, joint bits                 |         40 |       37 / 97 (38%) |        4 / 26 (15%) |                2 of 3 / 21 |   3 of 5 (median 0.57x) |
| fez      | short runs (to 200 gates), carried on |         40 |       23 / 26 (88%) |       23 / 26 (88%) |                 3 of 3 / 3 |                       - |
| fez      | the mapping's last run                |         26 |       55 / 58 (95%) |       12 / 14 (86%) |                 1 of 1 / 2 |   0 of 2 (median 2.48x) |
| fez      | its last run + the probe's change     |         26 |       55 / 58 (95%) |       13 / 14 (93%) |                 1 of 1 / 1 |   0 of 2 (median 0.23x) |
| fez      | the code never pays off               |         40 |       92 / 97 (95%) |       23 / 26 (88%) |                 0 of 3 / 0 |                       - |
| kingston | the calibration data simulator        |         32 |       34 / 76 (45%) |       12 / 30 (40%) |                7 of 16 / 9 |   2 of 5 (median 1.74x) |
| kingston | IBM's model                           |         32 |       27 / 76 (36%) |       11 / 30 (37%) |               8 of 16 / 11 |   2 of 8 (median 3.48x) |
| kingston | the probe                             |         32 |       64 / 76 (84%) |       24 / 30 (80%) |               16 of 16 / 6 | 10 of 12 (median 1.16x) |
| kingston | the probe, joint bits                 |         32 |       63 / 76 (83%) |       23 / 30 (77%) |               16 of 16 / 7 | 10 of 12 (median 1.18x) |
| kingston | short runs (to 200 gates), carried on |         32 |       25 / 34 (74%) |       21 / 30 (70%) |               15 of 16 / 8 |                       - |
| kingston | the mapping's last run                |         14 |       29 / 31 (94%) |      14 / 14 (100%) |                 6 of 6 / 0 |   2 of 3 (median 0.67x) |
| kingston | its last run + the probe's change     |         14 |       29 / 31 (94%) |      14 / 14 (100%) |                 6 of 6 / 0 |   2 of 3 (median 0.66x) |
| kingston | the code never pays off               |         32 |       29 / 76 (38%) |       14 / 30 (47%) |                0 of 16 / 0 |                       - |
| both     | the calibration data simulator        |         72 |     104 / 173 (60%) |       32 / 56 (57%) |              10 of 19 / 15 |   4 of 9 (median 0.95x) |
| both     | IBM's model                           |         72 |      99 / 173 (57%) |       24 / 56 (43%) |              11 of 19 / 24 |  5 of 13 (median 1.95x) |
| both     | the probe                             |         72 |     100 / 173 (58%) |       28 / 56 (50%) |              18 of 19 / 27 | 13 of 17 (median 1.07x) |
| both     | the probe, joint bits                 |         72 |     100 / 173 (58%) |       27 / 56 (48%) |              18 of 19 / 28 | 13 of 17 (median 1.13x) |
| both     | short runs (to 200 gates), carried on |         72 |       48 / 60 (80%) |       44 / 56 (79%) |              18 of 19 / 11 |                       - |
| both     | the mapping's last run                |         40 |       84 / 89 (94%) |       26 / 28 (93%) |                 7 of 7 / 2 |   2 of 5 (median 0.67x) |
| both     | its last run + the probe's change     |         40 |       84 / 89 (94%) |       27 / 28 (96%) |                 7 of 7 / 1 |   2 of 5 (median 0.46x) |
| both     | the code never pays off               |         72 |     121 / 173 (70%) |       37 / 56 (66%) |                0 of 19 / 0 |                       - |

The same over only the picks that ran before, so that the last run is scored on the same picks as the rest:

| machine  | prediction                            | code picks | sign: right / clear | at 400 gates: right | wins caught / false alarms |             within 2x |
|----------|---------------------------------------|-----------:|--------------------:|--------------------:|---------------------------:|----------------------:|
| fez      | the calibration data simulator        |         26 |       45 / 58 (78%) |       11 / 14 (79%) |                 1 of 1 / 3 | 1 of 3 (median 0.20x) |
| fez      | IBM's model                           |         26 |       47 / 58 (81%) |        7 / 14 (50%) |                 1 of 1 / 7 | 3 of 4 (median 0.74x) |
| fez      | the probe                             |         26 |       19 / 58 (33%) |        2 / 14 (14%) |                1 of 1 / 12 | 2 of 4 (median 0.46x) |
| fez      | the probe, joint bits                 |         26 |       20 / 58 (34%) |        2 / 14 (14%) |                1 of 1 / 12 | 2 of 4 (median 0.49x) |
| fez      | short runs (to 200 gates), carried on |         26 |       13 / 14 (93%) |       13 / 14 (93%) |                 1 of 1 / 1 |                     - |
| fez      | the mapping's last run                |         26 |       55 / 58 (95%) |       12 / 14 (86%) |                 1 of 1 / 2 | 0 of 2 (median 2.48x) |
| fez      | its last run + the probe's change     |         26 |       55 / 58 (95%) |       13 / 14 (93%) |                 1 of 1 / 1 | 0 of 2 (median 0.23x) |
| fez      | the code never pays off               |         26 |       57 / 58 (98%) |       13 / 14 (93%) |                 0 of 1 / 0 |                     - |
| kingston | the calibration data simulator        |         14 |       20 / 31 (65%) |        7 / 14 (50%) |                 5 of 6 / 6 | 1 of 2 (median 3.31x) |
| kingston | IBM's model                           |         14 |       13 / 31 (42%) |        6 / 14 (43%) |                 4 of 6 / 6 | 1 of 2 (median 2.25x) |
| kingston | the probe                             |         14 |       24 / 31 (77%) |       10 / 14 (71%) |                 6 of 6 / 4 | 2 of 3 (median 1.07x) |
| kingston | the probe, joint bits                 |         14 |       23 / 31 (74%) |        9 / 14 (64%) |                 6 of 6 / 5 | 2 of 3 (median 1.13x) |
| kingston | short runs (to 200 gates), carried on |         14 |       12 / 16 (75%) |       10 / 14 (71%) |                 6 of 6 / 4 |                     - |
| kingston | the mapping's last run                |         14 |       29 / 31 (94%) |      14 / 14 (100%) |                 6 of 6 / 0 | 2 of 3 (median 0.67x) |
| kingston | its last run + the probe's change     |         14 |       29 / 31 (94%) |      14 / 14 (100%) |                 6 of 6 / 0 | 2 of 3 (median 0.66x) |
| kingston | the code never pays off               |         14 |       13 / 31 (42%) |        8 / 14 (57%) |                 0 of 6 / 0 |                     - |
| both     | the calibration data simulator        |         40 |       65 / 89 (73%) |       18 / 28 (64%) |                 6 of 7 / 9 | 2 of 5 (median 0.63x) |
| both     | IBM's model                           |         40 |       60 / 89 (67%) |       13 / 28 (46%) |                5 of 7 / 13 | 4 of 6 (median 0.82x) |
| both     | the probe                             |         40 |       43 / 89 (48%) |       12 / 28 (43%) |                7 of 7 / 16 | 4 of 7 (median 0.55x) |
| both     | the probe, joint bits                 |         40 |       43 / 89 (48%) |       11 / 28 (39%) |                7 of 7 / 17 | 4 of 7 (median 0.57x) |
| both     | short runs (to 200 gates), carried on |         40 |       25 / 30 (83%) |       23 / 28 (82%) |                 7 of 7 / 5 |                     - |
| both     | the mapping's last run                |         40 |       84 / 89 (94%) |       26 / 28 (93%) |                 7 of 7 / 2 | 2 of 5 (median 0.67x) |
| both     | its last run + the probe's change     |         40 |       84 / 89 (94%) |       27 / 28 (96%) |                 7 of 7 / 1 | 2 of 5 (median 0.46x) |
| both     | the code never pays off               |         40 |       70 / 89 (79%) |       21 / 28 (75%) |                 0 of 7 / 0 |                     - |

No correction against the probe: each lone qubit's measured error minus what the probe predicts for it, median over every no-correction mapping of every run (how many in brackets; below 0, the probe expected more error than the lone qubit had). If the probe misses because it drives every qubit's neighbours too, the halves miss by less than the whole probe does on the same mappings.

| machine  | gates | every qubit at once | every qubit at once, same mappings as the halves | halves |
|----------|------:|--------------------:|-------------------------------------------------:|-------:|
| fez      |    50 |        -0.0127 (17) |                                                - |      - |
| fez      |   100 |        -0.0208 (17) |                                                - |      - |
| fez      |   200 |        -0.0208 (97) |                                                - |      - |
| fez      |   400 |        -0.0663 (17) |                                                - |      - |
| kingston |    50 |        +0.0002 (10) |                                                - |      - |
| kingston |   100 |        +0.0002 (10) |                                                - |      - |
| kingston |   200 |        +0.0048 (62) |                                                - |      - |
| kingston |   400 |        +0.0059 (10) |                                                - |      - |

### How short could the probe be?

The probe cut down to two lengths, no gates and one other (8 circuits), with everything else the same. Each machine's lengths are scored on the same picks: those of the runs whose probe ran at every length listed. Sign and at 400 gates are the scores above; within 2x is over the picks whose gains crossed 0 after the shortest length and stayed above, at any length they ran at (one it says never breaks even counts as a miss). Where the codes rarely break even, a probe that puts every break-even later gets more signs right without being any better, so its median break-even is next to them. The last two columns don't depend on the codes: each probed qubit's flip chance a gate from that length over the one from the longest (the median over qubits; below 1, errors build up faster at the longer length), and their rank correlation (how well that length puts the qubits in order).

| machine  | prediction |     gates | runs | sign: right / clear | at 400 gates: right | within 2x | median break-even | flip chance, against the longest | same order |
|----------|------------|----------:|-----:|--------------------:|--------------------:|----------:|------------------:|---------------------------------:|-----------:|
| fez      | the probe  | 0 and 200 |    4 |       68 / 97 (70%) |       10 / 26 (38%) |    2 of 5 |               207 |                            0.83x |       0.84 |
| fez      | the probe  | 0 and 400 |    4 |       30 / 97 (31%) |        4 / 26 (15%) |    3 of 5 |                93 |                                - |          - |
| kingston | the probe  | 0 and 200 |    3 |       61 / 76 (80%) |       20 / 30 (67%) |  11 of 13 |                93 |                            0.90x |       0.86 |
| kingston | the probe  | 0 and 400 |    3 |       64 / 76 (84%) |       23 / 30 (77%) |  10 of 13 |                92 |                                - |          - |

### Past 400 gates

The code placements that also ran past 400 gates (FAR_LENGTHS in mapping_panel_hardware.py), which none of the scores above count: at each of those lengths where the machine's gain was clear, whether each prediction had the right sign. The simulators' gains are from the circuits that ran, the probe's from its curves, and the short runs' from each side's errors up to 200 or 400 gates carried on.

None has run past 400 gates yet.

### Picking mappings

Each run after the first, ranked by what was known without it: that day's calibration data simulator, IBM's model, the past runs' own measurements, and (no correction only) the probe of the run before. The rank correlation with the machine, median over runs, and how much higher the measured error of each prediction's top pick was than the lowest measured, median over runs.

| option        | prediction                     | order | top pick above lowest | runs |
|---------------|--------------------------------|------:|----------------------:|-----:|
| no correction | the calibration data simulator |  0.10 |               +0.0405 |    5 |
| no correction | IBM's model                    | -0.17 |               +0.2735 |    5 |
| no correction | past runs                      |  0.69 |               +0.0270 |    5 |
| no correction | the probe                      |  0.31 |               +0.0270 |    5 |
| bit-flip      | the calibration data simulator |  0.30 |               +0.0270 |    5 |
| bit-flip      | IBM's model                    |  0.51 |               +0.0250 |    5 |
| bit-flip      | past runs                      |  0.45 |               +0.0145 |    5 |
| phase-flip    | the calibration data simulator |  0.55 |               +0.0180 |    5 |
| phase-flip    | IBM's model                    |  0.35 |               +0.0055 |    5 |
| phase-flip    | past runs                      |  0.86 |               +0.0035 |    5 |

