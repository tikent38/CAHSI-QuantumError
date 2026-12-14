# Good, average and poor mappings from the sweep, on the real ibm_fez: 500 Y gates

Job `dc0u76uq4uuc73a379ug`, submitted 2026-11-21T18:31:55+00:00 (UTC): 18 circuits of 4000 shots each. For each option, three mappings from `csvs/mapping_sweep_y_500.csv` (mapping_sweep.py, on the Fez noise simulator): a good one (the lowest error in the sweep), an average one (the median) and a poor one (the highest). Each ran the sweep's own circuit, starting once in each of |0> and |1>, on the simulator and on the machine with the same number of shots.

An error is the chance of reading the wrong answer, averaged over |0> and |1>. With 4000 shots, each error has shot noise of about ±0.004 (one standard deviation), so smaller differences aren't clear.

![simulator vs machine](../images/mapping_sweep_hardware_ibm_fez_y_500.png)

## In short

- **No correction:** on the machine, good 0.194, average 0.127, poor 0.448 (in the order average, good, poor, lowest first). From the good mapping to the poor one, the error rose by 0.430 in the sweep and by +0.254 ± 0.007 on the machine.
- **Bit-flip:** on the machine, good 0.153, average 0.316, poor 0.183 (in the order good, poor, average, lowest first). From the good mapping to the poor one, the error rose by 0.240 in the sweep and by +0.030 ± 0.006 on the machine.
- **Phase-flip:** on the machine, good 0.123, average 0.185, poor 0.514 (the same order as on the simulator). From the good mapping to the poor one, the error rose by 0.315 in the sweep and by +0.391 ± 0.007 on the machine.
- Rank correlation between the sweep's errors and the machine's, over all 9 mappings: 0.50 (1 = the same order, 0 = unrelated). Between the sweep and the simulator with the same shots: 1.00.
- Between the calibration file's predictions and the machine: 0.30.

## Each mapping

The sweep's error is exact (no shots). The simulator and the machine ran the same circuits with the same shots. The calibration column is each circuit's exact error with the noise of the machine's own numbers, from `ibm_fez_calibrations_2026-11-21T02_37_28Z.csv` (taken 2026-11-21 02:37 UTC).

| option        | pick    | mapping         | place in the sweep | ran on Fez qubits | read out on | sweep (exact) |       simulator | calibration |         machine |
|---------------|---------|-----------------|-------------------:|-------------------|------------:|--------------:|----------------:|------------:|----------------:|
| no correction | good    | Fez 14          |           1 of 156 | 14                |          14 |        0.0295 | 0.0309 ± 0.0019 |      0.1038 | 0.1936 ± 0.0044 |
| no correction | average | Fez 69          |          78 of 156 | 69                |          69 |        0.0978 | 0.0960 ± 0.0033 |      0.1217 | 0.1270 ± 0.0037 |
| no correction | poor    | Fez 75          |         156 of 156 | 75                |          75 |        0.4590 | 0.4584 ± 0.0056 |      0.0972 | 0.4475 ± 0.0056 |
| bit-flip      | good    | (125, 117, 126) |          1 of 1356 | 117, 125, 126     |         126 |        0.0293 | 0.0302 ± 0.0019 |      0.1642 | 0.1526 ± 0.0040 |
| bit-flip      | average | (56, 62, 63)    |        678 of 1356 | 56, 62, 63        |          56 |        0.0623 | 0.0646 ± 0.0027 |      0.1018 | 0.3156 ± 0.0052 |
| bit-flip      | poor    | (154, 152, 153) |       1356 of 1356 | 152, 153, 154     |         154 |        0.2691 | 0.2601 ± 0.0049 |      0.0594 | 0.1829 ± 0.0043 |
| phase-flip    | good    | (143, 144, 136) |          1 of 1356 | 136, 143, 144     |         136 |        0.0347 | 0.0314 ± 0.0019 |      0.0586 | 0.1229 ± 0.0037 |
| phase-flip    | average | (108, 107, 97)  |        678 of 1356 | 97, 107, 108      |          97 |        0.0874 | 0.0881 ± 0.0032 |      0.1275 | 0.1854 ± 0.0043 |
| phase-flip    | poor    | (148, 150, 149) |       1356 of 1356 | 148, 149, 150     |         148 |        0.3498 | 0.3545 ± 0.0053 |      0.4902 | 0.5136 ± 0.0055 |

## QPU time

IBM charged 22.0 s of QPU time for the job.

## What this can't show

- One job, on one day, and three mappings per option. The machine's qubits drift from day to day.
- The sweep's simulator builds its noise from FakeFez's numbers, which are from February 2025, so a mapping can do differently on the machine because its qubits have changed since, not only because the simulator leaves something out. The calibration column shows what the machine's numbers on the day predict, and mapping_hardware.py ranks the mappings from a recent calibration file instead.
