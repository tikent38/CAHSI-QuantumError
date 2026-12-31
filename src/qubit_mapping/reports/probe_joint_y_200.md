# Do the probe's qubits flip independently?

Every three connected qubits in the probe are a repetition code read out together: the chance that 2 or 3 of them flipped in the same shot, as measured from the probe's raw bits, next to what each qubit's own flips give if they flip independently, with the readout divided out (see the top of probe_model.py). The excess is measured minus independent: above 0, a majority flipped more often than independent flips explain, which makes a code on those qubits fail more often than the probe's break-even assumes. Shot noise is one standard deviation.

Left out: every three with a qubit that read wrong more than 25% of the time with no gates in some run (dividing out its readout would blow up the noise): ibm_fez, z: 90, 123; ibm_fez, x: 90, 123, 149; ibm_kingston, z: 121; ibm_kingston, x: 112, 113, 121.

![majority flips, measured against independent](../images/probe_joint_y_200.png)

## Every three connected qubits

Over every run, machine by machine (each three counted once per run):

| machine      | way             | gates | threes | independent (median) | measured (median) | measured / independent | excess above 2 sd |    below -2 sd |
|--------------|-----------------|------:|-------:|---------------------:|------------------:|-----------------------:|------------------:|---------------:|
| ibm_fez      | z (bit flips)   |   200 |    945 |               0.0324 |            0.0398 |                  1.16x |  302 of 945 (32%) | 21 of 945 (2%) |
| ibm_fez      | z (bit flips)   |   400 |    945 |               0.1477 |            0.1488 |                  1.01x |   96 of 945 (10%) | 49 of 945 (5%) |
| ibm_fez      | x (phase flips) |   200 |    942 |               0.0239 |            0.0333 |                  1.26x |  366 of 942 (39%) | 20 of 942 (2%) |
| ibm_fez      | x (phase flips) |   400 |    942 |               0.0978 |            0.1035 |                  1.04x |  221 of 942 (23%) | 41 of 942 (4%) |
| ibm_kingston | z (bit flips)   |   200 |    710 |               0.0180 |            0.0245 |                  1.21x |  244 of 710 (34%) |  3 of 710 (0%) |
| ibm_kingston | z (bit flips)   |   400 |    710 |               0.0912 |            0.0946 |                  1.02x |  101 of 710 (14%) | 21 of 710 (3%) |
| ibm_kingston | x (phase flips) |   200 |    686 |               0.0156 |            0.0220 |                  1.28x |  239 of 686 (35%) |  3 of 686 (0%) |
| ibm_kingston | x (phase flips) |   400 |    686 |               0.0742 |            0.0800 |                  1.05x |  138 of 686 (20%) |  8 of 686 (1%) |

Run by run:

| run                 | way             | gates | threes | independent (median) | measured (median) | measured / independent | excess above 2 sd |    below -2 sd |
|---------------------|-----------------|------:|-------:|---------------------:|------------------:|-----------------------:|------------------:|---------------:|
| fez 2026-12-18      | z (bit flips)   |   200 |    239 |               0.0297 |            0.0397 |                  1.20x |   87 of 239 (36%) |  7 of 239 (3%) |
| fez 2026-12-18      | z (bit flips)   |   400 |    239 |               0.1354 |            0.1422 |                  1.02x |   29 of 239 (12%) | 10 of 239 (4%) |
| fez 2026-12-18      | x (phase flips) |   200 |    239 |               0.0237 |            0.0341 |                  1.29x |  106 of 239 (44%) |  4 of 239 (2%) |
| fez 2026-12-18      | x (phase flips) |   400 |    239 |               0.0922 |            0.0971 |                  1.05x |   67 of 239 (28%) | 14 of 239 (6%) |
| fez 2026-12-22      | z (bit flips)   |   200 |    234 |               0.0335 |            0.0398 |                  1.13x |   72 of 234 (31%) |  5 of 234 (2%) |
| fez 2026-12-22      | z (bit flips)   |   400 |    234 |               0.1511 |            0.1494 |                  1.01x |    19 of 234 (8%) | 17 of 234 (7%) |
| fez 2026-12-22      | x (phase flips) |   200 |    234 |               0.0242 |            0.0336 |                  1.22x |   82 of 234 (35%) |  4 of 234 (2%) |
| fez 2026-12-22      | x (phase flips) |   400 |    234 |               0.1008 |            0.1072 |                  1.03x |   51 of 234 (22%) |  9 of 234 (4%) |
| fez 2026-12-27      | z (bit flips)   |   200 |    233 |               0.0356 |            0.0429 |                  1.16x |   74 of 233 (32%) |  8 of 233 (3%) |
| fez 2026-12-27      | z (bit flips)   |   400 |    233 |               0.1659 |            0.1637 |                  1.01x |   24 of 233 (10%) | 12 of 233 (5%) |
| fez 2026-12-27      | x (phase flips) |   200 |    233 |               0.0253 |            0.0327 |                  1.24x |   83 of 233 (36%) |  6 of 233 (3%) |
| fez 2026-12-27      | x (phase flips) |   400 |    233 |               0.1085 |            0.1130 |                  1.04x |   49 of 233 (21%) | 12 of 233 (5%) |
| fez 2026-12-29      | z (bit flips)   |   200 |    239 |               0.0299 |            0.0374 |                  1.16x |   69 of 239 (29%) |  1 of 239 (0%) |
| fez 2026-12-29      | z (bit flips)   |   400 |    239 |               0.1404 |            0.1414 |                  1.01x |   24 of 239 (10%) | 10 of 239 (4%) |
| fez 2026-12-29      | x (phase flips) |   200 |    236 |               0.0222 |            0.0333 |                  1.32x |   95 of 236 (40%) |  6 of 236 (3%) |
| fez 2026-12-29      | x (phase flips) |   400 |    236 |               0.0918 |            0.0986 |                  1.06x |   54 of 236 (23%) |  6 of 236 (3%) |
| kingston 2026-12-18 | z (bit flips)   |   200 |    235 |               0.0133 |            0.0199 |                  1.37x |   97 of 235 (41%) |  1 of 235 (0%) |
| kingston 2026-12-18 | z (bit flips)   |   400 |    235 |               0.0692 |            0.0740 |                  1.04x |   42 of 235 (18%) |  7 of 235 (3%) |
| kingston 2026-12-18 | x (phase flips) |   200 |    227 |               0.0109 |            0.0175 |                  1.40x |   94 of 227 (41%) |  2 of 227 (1%) |
| kingston 2026-12-18 | x (phase flips) |   400 |    227 |               0.0517 |            0.0574 |                  1.09x |   63 of 227 (28%) |  1 of 227 (0%) |
| kingston 2026-12-23 | z (bit flips)   |   200 |    240 |               0.0243 |            0.0293 |                  1.15x |   78 of 240 (32%) |  2 of 240 (1%) |
| kingston 2026-12-23 | z (bit flips)   |   400 |    240 |               0.1207 |            0.1194 |                  1.00x |   30 of 240 (12%) |  9 of 240 (4%) |
| kingston 2026-12-23 | x (phase flips) |   200 |    232 |               0.0199 |            0.0276 |                  1.22x |   71 of 232 (31%) |  1 of 232 (0%) |
| kingston 2026-12-23 | x (phase flips) |   400 |    232 |               0.1034 |            0.1063 |                  1.03x |   33 of 232 (14%) |  4 of 232 (2%) |
| kingston 2026-12-29 | z (bit flips)   |   200 |    235 |               0.0204 |            0.0254 |                  1.18x |   69 of 235 (29%) |  0 of 235 (0%) |
| kingston 2026-12-29 | z (bit flips)   |   400 |    235 |               0.0990 |            0.1067 |                  1.02x |   29 of 235 (12%) |  5 of 235 (2%) |
| kingston 2026-12-29 | x (phase flips) |   200 |    227 |               0.0161 |            0.0223 |                  1.28x |   74 of 227 (33%) |  0 of 227 (0%) |
| kingston 2026-12-29 | x (phase flips) |   400 |    227 |               0.0774 |            0.0849 |                  1.05x |   42 of 227 (19%) |  3 of 227 (1%) |

## The most correlated threes at 400 gates

The 8 with the highest excess averaged over the runs, for each machine and way, and the code picks whose chain they were.

| machine      | way             | qubits          | runs | independent | measured |           excess | a code pick's chain |
|--------------|-----------------|-----------------|-----:|------------:|---------:|-----------------:|---------------------|
| ibm_fez      | z (bit flips)   | (32, 33, 39)    |    4 |      0.5647 |   0.6342 | +0.0695 ± 0.0028 | -                   |
| ibm_fez      | z (bit flips)   | (32, 33, 34)    |    4 |      0.5841 |   0.6456 | +0.0615 ± 0.0028 | -                   |
| ibm_fez      | z (bit flips)   | (31, 32, 33)    |    4 |      0.6462 |   0.6876 | +0.0415 ± 0.0030 | -                   |
| ibm_fez      | z (bit flips)   | (118, 128, 129) |    4 |      0.0460 |   0.0627 | +0.0167 ± 0.0022 | -                   |
| ibm_fez      | z (bit flips)   | (109, 118, 129) |    4 |      0.0592 |   0.0725 | +0.0133 ± 0.0022 | -                   |
| ibm_fez      | z (bit flips)   | (61, 62, 76)    |    4 |      0.0888 |   0.1016 | +0.0128 ± 0.0027 | -                   |
| ibm_fez      | z (bit flips)   | (57, 66, 67)    |    4 |      0.1236 |   0.1348 | +0.0112 ± 0.0028 | -                   |
| ibm_fez      | z (bit flips)   | (109, 110, 118) |    4 |      0.0506 |   0.0616 | +0.0110 ± 0.0020 | -                   |
| ibm_fez      | x (phase flips) | (32, 33, 39)    |    4 |      0.5373 |   0.6478 | +0.1105 ± 0.0029 | -                   |
| ibm_fez      | x (phase flips) | (32, 33, 34)    |    4 |      0.5628 |   0.6588 | +0.0960 ± 0.0029 | -                   |
| ibm_fez      | x (phase flips) | (31, 32, 33)    |    4 |      0.5973 |   0.6721 | +0.0747 ± 0.0031 | -                   |
| ibm_fez      | x (phase flips) | (98, 110, 111)  |    4 |      0.0310 |   0.0540 | +0.0230 ± 0.0020 | -                   |
| ibm_fez      | x (phase flips) | (8, 9, 10)      |    4 |      0.0467 |   0.0661 | +0.0194 ± 0.0022 | -                   |
| ibm_fez      | x (phase flips) | (139, 154, 155) |    4 |      0.0539 |   0.0712 | +0.0173 ± 0.0022 | -                   |
| ibm_fez      | x (phase flips) | (11, 12, 18)    |    4 |      0.0840 |   0.1008 | +0.0168 ± 0.0027 | -                   |
| ibm_fez      | x (phase flips) | (41, 42, 43)    |    4 |      0.1021 |   0.1188 | +0.0167 ± 0.0040 | -                   |
| ibm_kingston | z (bit flips)   | (130, 131, 138) |    3 |      0.7185 |   0.7580 | +0.0396 ± 0.0034 | -                   |
| ibm_kingston | z (bit flips)   | (129, 130, 131) |    3 |      0.7083 |   0.7472 | +0.0389 ± 0.0032 | -                   |
| ibm_kingston | z (bit flips)   | (130, 131, 132) |    3 |      0.7140 |   0.7495 | +0.0355 ± 0.0033 | -                   |
| ibm_kingston | z (bit flips)   | (98, 110, 111)  |    3 |      0.0366 |   0.0539 | +0.0174 ± 0.0023 | -                   |
| ibm_kingston | z (bit flips)   | (84, 85, 86)    |    3 |      0.0825 |   0.0967 | +0.0142 ± 0.0027 | -                   |
| ibm_kingston | z (bit flips)   | (47, 48, 57)    |    3 |      0.0285 |   0.0415 | +0.0130 ± 0.0021 | -                   |
| ibm_kingston | z (bit flips)   | (109, 110, 111) |    3 |      0.0449 |   0.0569 | +0.0120 ± 0.0024 | -                   |
| ibm_kingston | z (bit flips)   | (85, 86, 87)    |    3 |      0.1194 |   0.1307 | +0.0113 ± 0.0032 | -                   |
| ibm_kingston | x (phase flips) | (84, 85, 86)    |    3 |      0.0543 |   0.0773 | +0.0230 ± 0.0026 | -                   |
| ibm_kingston | x (phase flips) | (86, 87, 97)    |    3 |      0.0556 |   0.0741 | +0.0185 ± 0.0028 | -                   |
| ibm_kingston | x (phase flips) | (85, 86, 87)    |    3 |      0.0676 |   0.0856 | +0.0180 ± 0.0029 | -                   |
| ibm_kingston | x (phase flips) | (98, 110, 111)  |    3 |      0.0336 |   0.0510 | +0.0174 ± 0.0022 | -                   |
| ibm_kingston | x (phase flips) | (38, 49, 50)    |    3 |      0.0783 |   0.0953 | +0.0170 ± 0.0026 | -                   |
| ibm_kingston | x (phase flips) | (51, 52, 53)    |    3 |      0.0716 |   0.0873 | +0.0157 ± 0.0028 | -                   |
| ibm_kingston | x (phase flips) | (131, 138, 151) |    3 |      0.5944 |   0.6095 | +0.0151 ± 0.0061 | -                   |
| ibm_kingston | x (phase flips) | (29, 38, 49)    |    3 |      0.0942 |   0.1090 | +0.0148 ± 0.0028 | -                   |

## The calibration's code picks

Each pick's chain, read the way its code corrects (z for bit-flip, x for phase-flip) at 400 gates, and the probe's break-even with the chain's flips taken as independent and counted together, next to where the machine's gains crossed 0 and from where they stayed above it (panel_analysis.py scores both).

| run                 | code       | mapping         | gates | independent | measured |           excess |   the probe | the probe, joint bits | machine: crosses 0 at | machine: stays above from |
|---------------------|------------|-----------------|------:|------------:|---------:|-----------------:|------------:|----------------------:|----------------------:|--------------------------:|
| fez 2026-12-18      | bit-flip   | (145, 146, 144) |   400 |      0.1643 |   0.1694 | +0.0051 ± 0.0054 |    35 gates |              37 gates |                     - |                         - |
| fez 2026-12-18      | phase-flip | (141, 140, 142) |   400 |      0.0176 |   0.0195 | +0.0019 ± 0.0029 |   282 gates |             292 gates |                     - |                         - |
| fez 2026-12-18      | bit-flip   | (8, 7, 9)       |   400 |      0.1757 |   0.1763 | +0.0006 ± 0.0054 |   127 gates |             137 gates |                     - |                         - |
| fez 2026-12-18      | bit-flip   | (9, 7, 8)       |   400 |      0.1757 |   0.1763 | +0.0006 ± 0.0054 |   136 gates |             147 gates |                     - |                         - |
| fez 2026-12-18      | bit-flip   | (7, 8, 9)       |   400 |      0.1757 |   0.1763 | +0.0006 ± 0.0054 |   339 gates |             343 gates |                     - |                         - |
| fez 2026-12-18      | phase-flip | (8, 7, 9)       |   400 |      0.1084 |   0.1200 | +0.0117 ± 0.0050 |   106 gates |             120 gates |                     - |                         - |
| fez 2026-12-18      | phase-flip | (9, 7, 8)       |   400 |      0.1084 |   0.1200 | +0.0117 ± 0.0050 |   114 gates |             130 gates |                     - |                         - |
| fez 2026-12-18      | phase-flip | (7, 8, 9)       |   400 |      0.1084 |   0.1200 | +0.0117 ± 0.0050 |   147 gates |             170 gates |                     - |                         - |
| fez 2026-12-22      | bit-flip   | (145, 146, 144) |   400 |      0.1578 |   0.1632 | +0.0054 ± 0.0055 |    56 gates |              61 gates |                   148 |                       200 |
| fez 2026-12-22      | phase-flip | (141, 140, 142) |   400 |      0.0166 |   0.0213 | +0.0047 ± 0.0031 |   112 gates |             118 gates |                   143 |                         - |
| fez 2026-12-22      | bit-flip   | (8, 7, 9)       |   400 |      0.1826 |   0.1814 | -0.0011 ± 0.0056 |    73 gates |              73 gates |                   345 |                       400 |
| fez 2026-12-22      | bit-flip   | (9, 7, 8)       |   400 |      0.1826 |   0.1814 | -0.0011 ± 0.0056 |    84 gates |              84 gates |                     - |                         - |
| fez 2026-12-22      | bit-flip   | (7, 8, 9)       |   400 |      0.1826 |   0.1814 | -0.0011 ± 0.0056 |   104 gates |             104 gates |                     - |                         - |
| fez 2026-12-22      | phase-flip | (8, 7, 9)       |   400 |      0.1241 |   0.1229 | -0.0012 ± 0.0053 |    74 gates |              74 gates |                     - |                         - |
| fez 2026-12-22      | phase-flip | (9, 7, 8)       |   400 |      0.1241 |   0.1229 | -0.0012 ± 0.0053 |    90 gates |              91 gates |                     - |                         - |
| fez 2026-12-22      | phase-flip | (7, 8, 9)       |   400 |      0.1241 |   0.1229 | -0.0012 ± 0.0053 |   104 gates |             104 gates |                     - |                         - |
| fez 2026-12-22      | bit-flip   | (9, 8, 10)      |   400 |      0.0685 |   0.0761 | +0.0077 ± 0.0044 | not by 1000 |           not by 1000 |                     0 |                       200 |
| fez 2026-12-22      | phase-flip | (10, 11, 9)     |   400 |      0.1183 |   0.1244 | +0.0062 ± 0.0050 |    65 gates |              67 gates |                     - |                         - |
| fez 2026-12-22      | phase-flip | (9, 11, 10)     |   400 |      0.1183 |   0.1244 | +0.0062 ± 0.0050 |    70 gates |              72 gates |                     - |                         - |
| fez 2026-12-22      | phase-flip | (131, 138, 132) |   400 |      0.1292 |   0.1291 | -0.0002 ± 0.0061 | not by 1000 |           not by 1000 |                     - |                         - |
| fez 2026-12-27      | phase-flip | (141, 140, 142) |   400 |      0.0196 |   0.0234 | +0.0038 ± 0.0034 |   174 gates |             180 gates |                   317 |                       400 |
| fez 2026-12-27      | bit-flip   | (145, 146, 144) |   400 |      0.1059 |   0.1047 | -0.0012 ± 0.0052 |   161 gates |             157 gates |                     - |                         - |
| fez 2026-12-27      | bit-flip   | (47, 46, 48)    |   400 |      0.4432 |   0.4474 | +0.0043 ± 0.0055 |     3 gates |               1 gates |                     - |                         - |
| fez 2026-12-27      | bit-flip   | (8, 7, 9)       |   400 |      0.1813 |   0.1752 | -0.0061 ± 0.0056 |    70 gates |              66 gates |                     - |                         - |
| fez 2026-12-27      | bit-flip   | (9, 7, 8)       |   400 |      0.1813 |   0.1752 | -0.0061 ± 0.0056 |   121 gates |             112 gates |                     - |                         - |
| fez 2026-12-27      | bit-flip   | (7, 8, 9)       |   400 |      0.1813 |   0.1752 | -0.0061 ± 0.0056 |   143 gates |             138 gates |                     - |                         - |
| fez 2026-12-27      | phase-flip | (8, 7, 9)       |   400 |      0.1077 |   0.1112 | +0.0036 ± 0.0053 |    73 gates |              75 gates |                     - |                         - |
| fez 2026-12-27      | phase-flip | (9, 7, 8)       |   400 |      0.1077 |   0.1112 | +0.0036 ± 0.0053 |    93 gates |              96 gates |                     - |                         - |
| fez 2026-12-27      | phase-flip | (7, 8, 9)       |   400 |      0.1077 |   0.1112 | +0.0036 ± 0.0053 |   101 gates |             104 gates |                     - |                         - |
| fez 2026-12-27      | phase-flip | (10, 11, 9)     |   400 |      0.0687 |   0.0878 | +0.0191 ± 0.0056 |    65 gates |              68 gates |                     - |                         - |
| fez 2026-12-27      | phase-flip | (3, 4, 2)       |   400 |      0.0499 |   0.0544 | +0.0045 ± 0.0046 |   103 gates |             105 gates |                    58 |                        63 |
| fez 2026-12-29      | bit-flip   | (145, 146, 144) |   400 |      0.1393 |   0.1524 | +0.0131 ± 0.0077 | not by 1000 |           not by 1000 |                     - |                         - |
| fez 2026-12-29      | phase-flip | (141, 140, 142) |   400 |      0.0222 |   0.0296 | +0.0074 ± 0.0036 |    62 gates |              63 gates |                    70 |                       100 |
| fez 2026-12-29      | bit-flip   | (8, 7, 9)       |   400 |      0.1400 |   0.1478 | +0.0078 ± 0.0052 |    88 gates |             101 gates |                     - |                         - |
| fez 2026-12-29      | bit-flip   | (9, 7, 8)       |   400 |      0.1400 |   0.1478 | +0.0078 ± 0.0052 |   151 gates |             180 gates |                     - |                         - |
| fez 2026-12-29      | bit-flip   | (7, 8, 9)       |   400 |      0.1400 |   0.1478 | +0.0078 ± 0.0052 |   139 gates |             166 gates |                     - |                         - |
| fez 2026-12-29      | phase-flip | (8, 7, 9)       |   400 |      0.0919 |   0.1016 | +0.0097 ± 0.0049 |    87 gates |              93 gates |                     - |                         - |
| fez 2026-12-29      | phase-flip | (9, 7, 8)       |   400 |      0.0919 |   0.1016 | +0.0097 ± 0.0049 |   105 gates |             115 gates |                     - |                         - |
| fez 2026-12-29      | phase-flip | (7, 8, 9)       |   400 |      0.0919 |   0.1016 | +0.0097 ± 0.0049 |   112 gates |             123 gates |                     - |                         - |
| fez 2026-12-29      | bit-flip   | (47, 46, 48)    |   400 |      0.3508 |   0.3498 | -0.0010 ± 0.0050 |     5 gates |               3 gates |                     - |                         - |
| kingston 2026-12-18 | bit-flip   | (16, 3, 23)     |   400 |      0.0816 |   0.0870 | +0.0054 ± 0.0044 |    16 gates |        from the start |                     0 |                         - |
| kingston 2026-12-18 | bit-flip   | (22, 21, 23)    |   400 |      0.0154 |   0.0219 | +0.0065 ± 0.0029 |    85 gates |              89 gates |                    55 |                       100 |
| kingston 2026-12-18 | bit-flip   | (23, 3, 16)     |   400 |      0.0816 |   0.0870 | +0.0054 ± 0.0044 |   879 gates |             703 gates |                    73 |                         - |
| kingston 2026-12-18 | bit-flip   | (124, 125, 123) |   400 |      0.0414 |   0.0425 | +0.0011 ± 0.0041 |    70 gates |              70 gates |                    95 |                       100 |
| kingston 2026-12-18 | phase-flip | (16, 3, 23)     |   400 |      0.0851 |   0.0804 | -0.0047 ± 0.0045 |    49 gates |              49 gates |                     0 |                         - |
| kingston 2026-12-18 | phase-flip | (22, 21, 23)    |   400 |      0.0129 |   0.0236 | +0.0107 ± 0.0030 |    65 gates |              68 gates |                     0 |                        50 |
| kingston 2026-12-18 | phase-flip | (23, 3, 16)     |   400 |      0.0851 |   0.0804 | -0.0047 ± 0.0045 |   717 gates |             972 gates |                    62 |                         - |
| kingston 2026-12-23 | bit-flip   | (49, 48, 50)    |   400 |      0.0719 |   0.0738 | +0.0019 ± 0.0044 | not by 1000 |           not by 1000 |                     - |                         - |
| kingston 2026-12-23 | bit-flip   | (16, 3, 23)     |   400 |      0.0695 |   0.0726 | +0.0031 ± 0.0043 |   423 gates |             382 gates |                    89 |                         - |
| kingston 2026-12-23 | bit-flip   | (22, 21, 23)    |   400 |      0.0384 |   0.0428 | +0.0045 ± 0.0038 |    88 gates |              92 gates |                    64 |                       100 |
| kingston 2026-12-23 | bit-flip   | (23, 3, 16)     |   400 |      0.0695 |   0.0726 | +0.0031 ± 0.0043 |   532 gates |             468 gates |                     - |                         - |
| kingston 2026-12-23 | bit-flip   | (124, 125, 123) |   400 |      0.1508 |   0.1510 | +0.0002 ± 0.0061 |    22 gates |              22 gates |                   141 |                       200 |
| kingston 2026-12-23 | phase-flip | (16, 3, 23)     |   400 |      0.0779 |   0.0874 | +0.0095 ± 0.0044 |   545 gates |             363 gates |                    88 |                         - |
| kingston 2026-12-23 | phase-flip | (22, 21, 23)    |   400 |      0.0212 |   0.0288 | +0.0076 ± 0.0034 |    87 gates |              92 gates |                    81 |                       100 |
| kingston 2026-12-23 | phase-flip | (23, 3, 16)     |   400 |      0.0779 |   0.0874 | +0.0095 ± 0.0044 |   659 gates |             474 gates |                     - |                         - |
| kingston 2026-12-23 | bit-flip   | (3, 16, 23)     |   400 |      0.0695 |   0.0726 | +0.0031 ± 0.0043 |   648 gates |             571 gates |                   152 |                         - |
| kingston 2026-12-23 | phase-flip | (51, 58, 50)    |   400 |      0.0526 |   0.0552 | +0.0026 ± 0.0043 |   136 gates |             151 gates |                    54 |                         - |
| kingston 2026-12-29 | bit-flip   | (16, 3, 23)     |   400 |      0.0677 |   0.0675 | -0.0002 ± 0.0040 |    84 gates |              80 gates |                     0 |                         - |
| kingston 2026-12-29 | bit-flip   | (22, 21, 23)    |   400 |      0.0357 |   0.0381 | +0.0023 ± 0.0036 |    73 gates |              74 gates |                     0 |                        50 |
| kingston 2026-12-29 | bit-flip   | (23, 3, 16)     |   400 |      0.0677 |   0.0675 | -0.0002 ± 0.0040 |   112 gates |             105 gates |                     0 |                         - |
| kingston 2026-12-29 | bit-flip   | (124, 125, 123) |   400 |      0.0925 |   0.0975 | +0.0050 ± 0.0054 |    29 gates |              27 gates |                     0 |                        50 |
| kingston 2026-12-29 | phase-flip | (16, 3, 23)     |   400 |      0.0696 |   0.0649 | -0.0047 ± 0.0041 |   204 gates |             403 gates |                     0 |                         - |
| kingston 2026-12-29 | phase-flip | (22, 21, 23)    |   400 |      0.0164 |   0.0209 | +0.0046 ± 0.0030 |    84 gates |              87 gates |                     0 |                        50 |
| kingston 2026-12-29 | phase-flip | (23, 3, 16)     |   400 |      0.0696 |   0.0649 | -0.0047 ± 0.0041 |   146 gates |             357 gates |                     0 |                         - |
| kingston 2026-12-29 | bit-flip   | (143, 142, 144) |   400 |      0.0400 |   0.0423 | +0.0023 ± 0.0041 | not by 1000 |           not by 1000 |                   138 |                       200 |
| kingston 2026-12-29 | bit-flip   | (11, 12, 10)    |   400 |      0.0645 |   0.0676 | +0.0031 ± 0.0051 |    73 gates |              74 gates |                    63 |                       100 |
| kingston 2026-12-29 | bit-flip   | (12, 11, 10)    |   400 |      0.0645 |   0.0676 | +0.0031 ± 0.0051 |   106 gates |             108 gates |                    88 |                       100 |
| kingston 2026-12-29 | bit-flip   | (10, 12, 11)    |   400 |      0.0645 |   0.0676 | +0.0031 ± 0.0051 |   118 gates |             121 gates |                    85 |                       100 |
| kingston 2026-12-29 | phase-flip | (11, 12, 10)    |   400 |      0.0481 |   0.0574 | +0.0094 ± 0.0048 |    87 gates |              91 gates |                    69 |                       100 |
| kingston 2026-12-29 | phase-flip | (12, 11, 10)    |   400 |      0.0481 |   0.0574 | +0.0094 ± 0.0048 |    85 gates |              88 gates |                    84 |                       100 |
| kingston 2026-12-29 | phase-flip | (10, 12, 11)    |   400 |      0.0481 |   0.0574 | +0.0094 ± 0.0048 |    85 gates |              88 gates |                    74 |                       100 |
| kingston 2026-12-29 | phase-flip | (73, 72, 79)    |   400 |      0.0762 |   0.0823 | +0.0060 ± 0.0049 |    82 gates |              83 gates |                   283 |                       400 |

