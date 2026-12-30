# CAHSI-QuantumError

A repository for the CAHSI project: **Reproducible Benchmarking of Small Quantum Error-Correction Circuits for Quantum Software Reliability**.

## Project summary

**The question.** Today's quantum computers make errors on every gate. Quantum error correction is the standard fix: spread one qubit's information over several, so that a single error can be found and undone without destroying the information. But every code adds qubits and gates, and on today's noisy machines each of those brings errors of its own, so a code can make things worse. This project asks **when the smallest codes actually lower a circuit's error rate**, compared with running the same circuit unprotected. The codes are the 3-qubit bit-flip and phase-flip codes and the 9-qubit Shor code, each built two ways.

**How.** Every experiment runs the same simple 1-qubit test circuit (for example, Y gates over and over) with no correction and with each code, and compares how often each reads the wrong answer. Each step builds on the one before:

1. Build the codes in Qiskit, and check on a perfect simulator that each finds and fixes every single error (`src/noiseless/`).
2. Check them against the textbook formulas, under noise whose kind and strength are set by hand (`src/theory_validation/`).
3. Count how many gates a circuit needs before a code beats no correction (its *pay-off point*) on the noise simulators of 8 IBM machines (`src/pay_off/`).
4. Test whether *which qubits* a circuit runs on matters more than whether it uses a code (`src/qubit_mapping/`).
5. Run the codes on IBM's real 156-qubit `ibm_fez`, and check how closely its simulator matches it (`src/real_hardware_runs/`, `src/hardware_vs_simulator/`, `src/simulator_noise_sources/`).
6. Run one fixed set of circuits on two real machines, `ibm_fez` and `ibm_kingston`, again on many days, and test what can predict where a code starts to help (`src/qubit_mapping/`). This is the work behind [the paper](#the-paper).

**What we've found so far.**

- **The codes work as designed.** With no noise, every code gives the exact answer, and under noise set by hand the simulated failure rates match the theory formulas within shot noise.
- **A code only pays off in long enough circuits.** On the simulators, the bit-flip code beats no correction after 48 to 375 X gates on 7 of the 8 machines, depending on the machine, and not within 1500 gates on the eighth (Sherbrooke). See [`pay_off_table.md`](src/pay_off/reports/pay_off_table.md). By 500 Y gates the codes help on average: over every way of placing them on Fez's qubits, the median error is 0.098 with no correction, 0.062 with the bit-flip code and 0.087 with the phase-flip code, and on the same qubits the bit-flip code beats no correction on 78% of placements and the phase-flip code on 55%.
- **Each code protects against one kind of error and makes the other worse.** In the noise sweep, with noise on every gate and measurement, no code ever beat no correction on superposition states like `|+>`.
- **H gates stop the codes paying off.** No code has a protected H, so each H means decoding, applying the H to the bare qubit and encoding again: 4 more two-qubit gates, with the qubit unprotected in between and left in a superposition. With an H every 50 gates or more often, neither code paid off within 500 gates on Fez, apart from the phase-flip code on X gates with an H every 50 (at 130 gates). With an H every 100 gates, the X, Y and Repeat circuits paid off at 40 gates, before the first H. See [`pay_off_h_points.csv`](src/pay_off/csvs/fez/pay_off_h_points.csv).
- **On the simulator, the qubits matter more than the code.** Across every way of placing the circuit on Fez's qubits, which qubits it runs on accounts for 54% of the spread in error, and the choice between no correction and the two codes for 8%. See [`mapping_sweep_y_500.md`](src/qubit_mapping/reports/mapping_sweep_y_500.md). So when a code pays off depends mostly on which qubits each side gets. Against no correction on one of Fez's worst qubits, the codes on their best qubits paid off within 26 Y gates in every pairing; against no correction on one of its best qubits, the codes on their worst qubits never paid off within 1000 gates ([`mapping_pay_off_y_500.md`](src/qubit_mapping/reports/mapping_pay_off_y_500.md)). A good qubit with no correction can make a code look unnecessary, and a bad one can make it look essential.
- **That also makes backends hard to compare.** Every backend's qubits have different noise, so a backend's pay-off point depends on which of its qubits run the circuit as much as on the backend. The pay-off table runs each backend on the qubits whose noise is closest to the Fez defaults' (`PICK_QUBITS = "like fez"`), but no match is exact: the table lists each backend's qubits and their noise.
- **The Toffoli versions do better than the if-block versions.** On Fez they take 13 two-qubit gates instead of 24, need no ancillas, and measure only once, at the end. The if-block versions read the syndrome partway through and fix the qubit by what they read, so a misread syndrome "fixes" a healthy qubit: under measurement noise alone that nearly doubles their error on `|0>` and `|1>`, while the Toffoli versions fail no more often than no correction. The later experiments all use the Toffoli versions.
- **The Shor code only beat no correction where its gates were free.** It applies an X as a Z on all 9 qubits, which adds no noise (see below), so on X circuits its error stays at its fixed cost: 0.016 on Fez with the Toffoli correction and 0.18 with if blocks, which no correction passes after about 50 X gates and somewhere between 500 and 1500 X gates. On Y and Z circuits, where each gate is an X on all 9 qubits, it was worse than no correction at every number of gates tried, and the gap grew: at 1500 Y gates, 0.44 with the Toffoli correction against 0.25. Encoding and correcting it also take far more two-qubit gates on Fez: 64 with a Toffoli and 287 with if blocks, against 13 for the 3-qubit Toffoli codes. These numbers are from single `compare_fez.py` runs (2000 shots, seed 3), not from the committed results.
- **The real machine differs from its simulator.** The Fez simulator's noise numbers match a real `ibm_fez` calibration within a factor of 2 in every area checked on only 13 of its 156 qubits ([`good_qubits.md`](src/hardware_vs_simulator/reports/good_qubits.md)). The first qubit-mapping job on the real machine (November 17) found that using a code changed the error about twice as much as picking the qubits, while the simulator predicted the qubits would matter far more. That was mostly because a few qubits that looked very bad in the 4-day-old calibration file the job was ranked from weren't nearly as bad when it ran. See [`mapping_hardware_ibm_fez_y_200.md`](src/qubit_mapping/reports/mapping_hardware_ibm_fez_y_200.md). The daily runs since then don't show that (next point).
- **On two real machines, the qubits matter more than the code, and where a code starts to help is hard to predict.** This is from the first 7 daily runs (4 on Fez, 3 on Kingston, December 18 to 29, 2026), at 200 Y gates unless it says otherwise. Which placement a code ran on made up 41% to 84% of the spread in error, and whether it was used at all 0% to 21%. The rest is the code helping more on some placements than on others. By 400 gates the codes had beaten no correction on the same qubit in 29 of 32 results on Kingston but only 7 of 40 on Fez. On Fez, one placement didn't break even by 400 gates on the first day, then did at 143, 317 and 70 gates on the next three. Where the difference was clear, a simulator built from the calibration saved just before each run called the winner right 72% of the time on Fez and 45% on Kingston, and the probe did the opposite, 37% and 84%. The best guide was what the same placement did in its last run, 95% and 94%. That only works for a placement that has run before, though, and on Fez always guessing that the code won't help does as well. Few runs are in yet, and many of the results are read out on the same one or two qubits. See [`panel_analysis_y_200.md`](src/qubit_mapping/reports/panel_analysis_y_200.md).

**Things to know when reading the results.**

- **Z, S and T gates add no noise.** IBM's machines do Z rotations (`rz`) in software: instead of sending a pulse, they shift the phase of every pulse after it. So `rz` takes no time and has no error, on the real machines and in their simulators, and Z, S and T are all `rz`. A circuit of only Z gates gets no noisier however long it is, so no code pays off on one: a code can only add its own gates' errors. On Fez, neither 3-qubit code did within 500 gates, and the pay-off table leaves Z out.
- **A Y gate gets the same noise as an X gate.** The transpiler turns each Y into an X and a free `rz`. So the bit-flip code, which applies a Y as a Y on all 3 qubits, pays off at exactly the same number of Y gates as X gates on all 8 machines.
- **Inside the phase-flip code, X gates are free.** It stores 0 and 1 as `|+++>` and `|--->`, so it applies an X as a Z on each qubit, and a Z as an X on each. Its error doesn't grow with the number of X gates at all, so on X circuits its pay-off point only measures how long no correction takes to catch up with the code's fixed cost. On Y circuits, where each Y is three noisy gates, it pays off later than on X circuits in 14 of the table's 16 cells (8 machines, even and odd). The Shor code works the same way (see above).
- **Ending in `|1>` costs more than ending in `|0>`, mostly for the codes.** For X, Y and Repeat circuits, where the answer changes with the number of gates, the odd column of the pay-off table (answer 1) is later in 42 of the 43 cells where both columns paid off: on Fez the bit-flip code needs 155 X gates instead of 48. For ID circuits, where the answer is always 0, it's later in only 4 of 10, so it's the answer that matters, not the number of gates. At 500 Y gates on Fez, no correction's median error is the same from `|0>` and `|1>` (0.098), while the bit-flip code's rises from 0.059 to 0.065. `|1>` is the qubit's excited state, and it can decay to `|0>` while gates run (T1). A code holds its answer on one qubit through the Toffoli correction at the end, so when the answer is 1 that qubit has the whole correction to decay through, while no correction's qubit is read right away. On the real machine there's a second reason: a 1 is misread as 0 about twice as often as a 0 as 1 (median 0.014 against 0.007 in the calibration file), while the Fez simulator's readout error is the same both ways.

**Still to look into.**

- Other repeated gate sequences: the pay-off table only counts X, Y, ID, and X, Y, Z in turn.
- A full pay-off count for the Shor code, which isn't in the pay-off table.

The reasoning behind each choice, and what these results can't show, are in [`notes/experiment_decisions.md`](notes/experiment_decisions.md).

**New to the project?** Start with [`notes/code_guide.md`](notes/code_guide.md): how the code fits together, what order to read it in, and the words it uses. Every experiment script is split into the same three marked parts: running the experiment, working out the results, and writing the results (CSV files, plots and reports). The guide shows where each experiment's parts are. The rest of this README says how to install and run everything.

## The paper

The current work is for a paper on one question: **can you tell beforehand whether a small error-correction code will help on a real machine?** Whether it helps depends on which qubits each side gets, how long the circuit is, and what day it runs. So "this code beats no correction" can't be reproduced unless all three are given. The paper measures how much each one matters, by running the same circuits on two real machines on many days. Then it tests what could have predicted the results.

It asks five questions. The *break-even* is the number of gates from which a code beats no correction.

1. How much of a code's error comes from which qubits it runs on, and how much from the choice of code?
2. How far does the break-even move when each side gets different qubits?
3. Can a simulator built from the machine's own calibration that day predict the machine, and how fast does it go stale?
4. How good are the qubits Qiskit picks by itself, next to the best ones by the calibration?
5. Can a small probe (a few circuits with no code in them) predict where a code breaks even?

### The scripts it runs on

All of these are in `src/qubit_mapping/`. Only `mapping_panel_hardware.py` uses the real machines' time.

| Script | When it runs | What it does | What it gives the paper |
|---|---|---|---|
| `calibration_snapshot.py` | Every day | Saves both machines' calibrations, the error rates IBM measures each day | Question 3: calibrations from the days before each run, to see how fast they go stale |
| `mapping_panel_hardware.py` | On run days, one machine at a time, about 70 to 85 s of QPU time | Runs the same set of circuits every time, plus that day's best picks, Qiskit's picks and the probe | The hardware data for all five questions |
| `panel_analysis.py` | After each run | Puts every run together and works out the answers | The results, with a section for each question: [`panel_analysis_y_200.md`](src/qubit_mapping/reports/panel_analysis_y_200.md) |
| `probe_joint.py` | After each run | Checks the probe's raw shots for qubits that flip together | Question 5: whether the probe's main assumption holds, that a code's qubits flip independently |
| `probe_check.py` | Once for each machine, and again as calibrations build up | Tries the probe on a simulator, where the right break-even is known | Question 5: whether the method works at all, before trusting it on a machine |
| `probe_model.py` | Not run by itself | The math that turns the probe's results into a break-even | Question 5: the method |

How to run them, and what every setting does, is under [The daily runs on the real machines](#the-daily-runs-on-the-real-machines).

### Finished experiments it draws on

| Script | What it gave the paper |
|---|---|
| `src/qubit_mapping/mapping_sweep.py` | Where question 1 comes from. On the simulator, the qubits made up 54% of the spread in error and the code 8% |
| `src/qubit_mapping/mapping_pay_off.py` | Question 2 on the simulator: a code broke even within 26 gates or never, depending on which qubits each side got |
| `src/pay_off/pay_off_parallel.py` | More on question 2: break-evens on the simulators of 8 machines |
| `src/hardware_vs_simulator/model_check.py` | Where question 3 comes from: IBM's own simulator of Fez matches the real machine on only 13 of 156 qubits |
| `src/qubit_mapping/mapping_hardware.py` and `mapping_sweep_hardware.py` | The two pilot jobs on the real Fez (November 2026). They showed that one job on one day can't tell a wrong simulator from a machine that has drifted, which is why the paper repeats its runs |
| `src/theory_validation/` | That the codes do what theory says, so a bad result on a machine isn't a mistake in the circuits |

The daily runs also share code with the rest of the repository: the test circuit and the two Toffoli codes (`src/noisy/`), connecting to IBM (`src/real_hardware_runs/hardware_common.py`), reading calibrations (`src/hardware_vs_simulator/noise_common.py`), and writing plots and files (`src/output_tools/`).

Every script the paper uses says what it is for at the top, in a line that starts with "For the paper". This lists them all:

```bash
grep -rn "For the paper" src --include="*.py"
```

These parts of the repository aren't used for it: the codes on a perfect simulator (`src/noiseless/`), the Shor codes, circuits with H gates (`pay_off_h.py`), the first runs on the real Fez (the three `*_hardware.py` scripts in `src/real_hardware_runs/`), and splitting an error into its sources (`src/simulator_noise_sources/` and `y_gate_test.py`).

## Getting started

These steps are for macOS. If you're on Windows, let me know and I can help find the equivalent steps.

```bash
git clone https://github.com/tikent38/CAHSI-QuantumError.git
cd CAHSI-QuantumError

python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install qiskit==2.5.2 qiskit-aer==0.17.2 qiskit-ibm-runtime==0.50.0 matplotlib==3.11.2 pylatexenc==2.11
```

These are the versions behind the committed results, on Python 3.14.7. Keep them if you want the same numbers: the fake backends' noise data ships inside `qiskit-ibm-runtime`, so another version can change the noise.

`qiskit-ibm-runtime` provides the fake IBM backends (such as `FakeFez`) used for realistic device noise, and connects to the real machines. `matplotlib` draws the plots, and `pylatexenc` is only needed to draw circuits as images.

Check the installation (all commands are run from the repository's main directory):

```bash
python src/installation_tests/qiskit_test.py
python src/installation_tests/aer_test.py
python src/installation_tests/aer_noise_test.py
```

## Project structure

```text
CAHSI-QuantumError/
├── notes/
│   ├── code_guide.md                 # start here: how the code fits together, and the words it uses
│   ├── error_codes.md                # the codes: theory, how they're built, the Toffoli correction
│   ├── experiment_decisions.md       # the choices behind the experiments, and what the results can't show
│   └── research_papers.md            # links to related papers
└── src/
    ├── installation_tests/           # check that Qiskit, Aer and the fake backends work
    │   ├── qiskit_test.py
    │   ├── aer_test.py
    │   └── aer_noise_test.py
    ├── noiseless/                    # the codes with hand-placed errors, no noise
    │   ├── bit_flip_code.py
    │   ├── phase_flip_code.py
    │   ├── shor_code.py
    │   └── error_test.py             # runs a code with an error on each qubit
    ├── noisy/                        # the codes on noise simulators vs. unencoded circuits
    │   ├── bit_flip_encoded.py       # bit-flip code, corrected with if blocks
    │   ├── bit_flip_toffoli.py       # bit-flip code, corrected with a Toffoli (Reed et al. 2012)
    │   ├── phase_flip_encoded.py
    │   ├── phase_flip_toffoli.py
    │   ├── shor_encoded.py
    │   ├── shor_toffoli.py
    │   ├── code_parts.py             # shared: the steps the codes above (and the noiseless ones) are built from
    │   ├── fez_common.py             # shared: default Fez qubits and gates, the Y gate circuit, reading results, wiring
    │   ├── compare_fez.py            # runs a circuit unencoded and with each code, on Fez's noise
    │   ├── compare_backends.py       # the same on any fake backend, built on compare_fez.py (pay_off/ uses this one)
    │   └── benchmarking_csv.py, testbenchmarking.py, matplot_benchmarks.py   # Diana's benchmarking scripts
    ├── theory_validation/            # the codes under noise set by hand, checked against the theory formulas
    │   ├── theory_validation.py      # X or Z errors alone: the codes' failure rates vs. the theory formulas
    │   ├── noise_sweep.py            # depolarizing and measurement noise of any strength, alone and together
    │   ├── csvs/
    │   └── images/
    ├── pay_off/                      # how many gates each code needs before it beats no correction
    │   ├── pay_off.py                # counts up on each backend and gate set in turn, one plot per gate set
    │   ├── pay_off_parallel.py       # the same with one process per backend and gate set
    │   ├── pay_off_h.py              # the same with an H gate every k gates
    │   ├── pay_off_report.py         # writes reports/pay_off_table.md from the pay_off_parallel.py results
    │   ├── pay_off_common.py         # shared: finding the pay-off points, printing, plots, CSV files
    │   ├── csvs/                     # pay_off_h.py results (fez/); pay_off.py writes here too, a folder per backend
    │   ├── images/
    │   ├── parallel_runs/            # the pay-off results (from pay_off_parallel.py): csvs/, images/, logs/, jobs/
    │   └── reports/                  # pay_off_table.md: pay-off points, gate counts and depth by backend
    ├── qubit_mapping/                # which qubits a circuit runs on, against which code it uses
    │   ├── mapping_common.py         # shared by the scripts below: circuits, the simulator, text, CSV rows, plots
    │   ├── mapping_sweep.py          # no correction on every Fez qubit, the Toffoli codes on every placement
    │   ├── mapping_pay_off.py        # each option's best and worst mappings, and pay-off points between them
    │   ├── mapping_hardware.py       # the best and worst mappings on the real ibm_fez, ranked from a calibration file
    │   ├── mapping_hardware_pay_off.py # mapping_pay_off.py's plots for the ibm_fez run, simulator against machine
    │   ├── mapping_sweep_hardware.py # the sweep's good, average and poor mappings on the real ibm_fez, same shots
    │   ├── mapping_panel_hardware.py # the daily run on the real machine: a day-1 set, each day's picks, the probe
    │   ├── probe_model.py            # the probe's model: per-qubit flip rates, and where a code breaks even
    │   ├── probe_check.py            # the probe tested on the calibration data simulator (no QPU time)
    │   ├── probe_joint.py            # do the probe's qubits flip independently? from its raw bits (no QPU time)
    │   ├── panel_analysis.py         # every daily run together: the five research questions (no QPU time)
    │   ├── calibration_snapshot.py   # saves the machines' calibrations in the downloaded file's form (no QPU time)
    │   ├── panel_runs/               # mapping_panel_hardware.py's panels, every run's files, all_runs.csv
    │   ├── csvs/                     # results, the ibm_fez calibration files, and calibrations/ (the saved ones)
    │   ├── images/
    │   └── reports/                  # one per script; panel_analysis_y_200.md has the paper's results so far
    ├── output_tools/                 # shared by every script that writes files
    │   └── output_tools.py           # plot colors and style, plot and printing helpers, CSV and text files
    ├── real_hardware_runs/           # the bit-flip and phase-flip codes on the real ibm_fez
    │   ├── hardware_common.py        # shared code: connecting to IBM, running the jobs, plots
    │   ├── bit_flip_hardware.py      # one bit-flip run
    │   ├── phase_flip_hardware.py    # one phase-flip run
    │   ├── y_sweep_hardware.py       # both codes at several numbers of Y gates
    │   ├── csvs/                     # results and job IDs (single_runs/ and sweep/)
    │   └── images/
    ├── simulator_noise_sources/      # Fez simulator only: each qubit's error split into its noise sources
    │   ├── y_gate_noise_sources.py
    │   ├── csvs/
    │   └── images/
    └── hardware_vs_simulator/        # how well the Fez simulator matches a real ibm_fez calibration
        ├── noise_common.py           # shared code: the Y gate circuit, and which calibration file and reading it
        ├── model_check.py            # the simulator's noise numbers vs. the calibration, per qubit
        ├── y_gate_test.py            # Y gate circuit error: runs the three below and compares them
        ├── simulator_predicted.py    # calculated from the simulator's noise model
        ├── simulator_measured.py     # from running the circuit on the simulator
        ├── calibration_predicted.py  # calculated from the calibration file
        ├── csvs/                     # results, and the ibm_fez calibration file
        ├── images/
        └── reports/                  # good_qubits.md: qubits where the simulator matches the real machine
```

What each directory is for:

- **`notes/`**: Background for the project: the theory behind the codes and how they're built, the decisions behind the experiments, and links to related papers.
- **`src/installation_tests/`**: Small scripts that confirm Qiskit, Aer and the fake IBM backends are installed and working. Run these first on a new machine.
- **`src/noiseless/`**: The bit-flip, phase-flip and Shor codes on a perfect simulator, with errors placed by hand. Shows that each code detects every single error and reports the right correction.
- **`src/noisy/`**: The codes built to protect any 1-qubit circuit, run on a noise simulator next to the same circuit with no correction.
- **`src/theory_validation/`**: Runs the codes under noise whose strength is set by hand, instead of a backend's fixed noise. Checks their failure rates against the theory formulas, and sweeps the strength of X, Z, depolarizing and measurement noise to see when a code helps.
- **`src/pay_off/`**: Runs `compare_backends.py` at many numbers of gates for the chosen backends and gate sets, and plots the error with no correction next to the Toffoli bit-flip and phase-flip codes, to show where each code starts paying off.
- **`src/qubit_mapping/`**: Runs one test circuit on the simulator with no correction on every Fez qubit, and with the Toffoli bit-flip and phase-flip codes on every way of placing their 3 qubits on connected Fez qubits. Shows how much of the difference in logical error comes from the mapping, and how much from the choice of code. Then lists each option's best and worst mappings, and finds when the codes pay off on good or bad qubits against no correction on good or bad qubits. Two jobs then ran some of these on the real ibm_fez, to see whether the mapping matters as much there: the best and worst mappings, ranked from a calibration file, and a good, average and poor mapping of each option from the sweep, with the same circuits and shots on the simulator and the machine. Its daily runs, on ibm_fez and ibm_kingston, repeat one set of circuits on many days and test what can predict where a code breaks even. They are the data for [the paper](#the-paper).
- **`src/output_tools/`**: Shared code every script uses for printing tables, writing CSV and text files, and drawing and saving plots, so they all look the same.
- **`src/real_hardware_runs/`**: Runs the bit-flip and phase-flip codes on the real ibm_fez through IBM Quantum, next to the same circuits on the simulator. Saves every result and job ID.
- **`src/simulator_noise_sources/`**: Simulator only: splits each Fez qubit's error into its sources (readout, gate, T1, T2) to show which ones matter most.
- **`src/hardware_vs_simulator/`**: Checks how well the Fez simulator matches a real ibm_fez calibration file, qubit by qubit. Lists the qubits where the two agree, so experiments can run on the ones the simulator models best.

## Noiseless tests

```bash
python src/noiseless/error_test.py
```

Runs a code with no error and with an error on each qubit, and prints the syndrome and needed correction for each case. Choose which codes to test with `CODES_TO_TEST` at the bottom of the file (`"bit_flip"`, `"phase_flip"`, `"shor"`); `SHOW_DIAGRAMS = True` also opens every Shor circuit as a picture.

## Noisy comparison

```bash
python src/noisy/compare_fez.py
python src/noisy/compare_backends.py
```

`compare_fez.py` builds a one-qubit test circuit and runs it on a noiseless simulator, then on a simulator with IBM Fez noise, with no correction and with each code. It prints the counts, the distance from the exact answer, and the transpiled circuit size for each. `compare_backends.py` does the same on any of the 68 fake backends.

Set the experiment in the settings block at the bottom of each file:

```python
NUM_GATES = 100    # how many gates in the circuit
SHOTS = 1000       # how many times each version of the circuit is run
SEED = None        # a number (e.g. 3) gives the same circuit every time; None picks a new random one
GATE_SET = "x"     # which test circuit (see below)
MIRROR = False     # True adds the circuit's inverse, so the exact answer is always 0
CODES_TO_RUN = ["bit-flip, if blocks", "bit-flip, Toffoli", "phase-flip, if blocks", "phase-flip, Toffoli"]

# compare_backends.py only
BACKEND = "fez"            # which fake backend to run on
PICK_QUBITS = "like fez"   # "like fez" = the qubits whose noise is closest to the Fez defaults', "best" = the least noisy
```

| `GATE_SET` | Test circuit |
|---|---|
| `"all"` | random X, Y, Z, S, T, id |
| `"xz"` | random X and Z |
| `"repeat"` | X, Y, Z in order, over and over |
| `"x"`, `"y"`, `"z"`, `"id"` | only that gate. Z is done in software, so it adds no noise, and id is only waiting |

Notes:

- `compare_fez.py` can't run circuits with H gates, since none of the codes has a protected version of H. `compare_backends.py` can be handed one through `compare(circuit=...)`: the bit-flip and phase-flip codes decode around each H, which leaves the qubit unprotected for that moment.
- All runs start on the same physical qubits, and no correction runs on the qubit each code is measured on, so differences come from the codes and not from qubit placement.
- Connections with an error rate of 0.5 or more are left out when routing. Fake backends list broken connections at 1.0.
- A code a backend can't run is skipped, and the reason is printed.
- The Shor codes (17 qubits with if blocks, 9 with Toffoli gates) are left out by default, since they take most of the run time, and they only run Pauli gates. Run time grows with `NUM_GATES` × `SHOTS`.
- `compare_fez.py` leaves the simulation method to Aer, and `compare_backends.py` always runs each shot on its own (`method="statevector"`), so at the same seed their numbers differ slightly.
- `compare_backends.py` prints a warning about `fake_nighthawk` when it loads the list of backends. You can ignore it unless you run on that backend.

## Theory validation

```bash
python src/theory_validation/theory_validation.py
```

Injects X or Z errors with probability p (from 0 to 0.5) at one step on each qubit, with perfect gates and readout, and compares the logical error rate with the formulas: `p` with no correction, `3p^2 - 2p^3` when the code fixes that error, and `3p(1-p)^2 + p^3` when it doesn't. Writes `src/theory_validation/csvs/theory_validation.csv` and `src/theory_validation/images/theory_validation.png`.

## Noise sweep

```bash
python src/theory_validation/noise_sweep.py
```

Runs the codes next to no correction under noise whose strength is set by hand, one kind of noise at a time and then both together. The whole thing takes about 3 minutes. Its results aren't in the repository yet: running it writes them.

| Experiment | What's noisy | What it sweeps | Checked against |
|---|---|---|---|
| `depolarizing` | One `id` step on every qubit. Gates and measurements are perfect | p from 0 to 1 | A formula for every code |
| `measurement` | Every measurement. Gates are perfect | q from 0 to 0.5 | A formula for every code |
| `both` | Every gate except `rz`, and every measurement | p from 0.00001 to 0.03, 0 to 2000 `id` gates, and q of 0 and 0.01 | A formula for no correction only |

Every run starts in `|0>` and `|1>`, and in `|+>` and `|->`, since each code fixes one kind of flip and makes the other worse, and each kind of state only shows one of them. Results are reported for each kind of state and their average.

Where the results go:

- `src/theory_validation/csvs/noise_sweep_<experiment>.csv`: every result
- `src/theory_validation/images/noise_sweep_depolarizing.png` and `noise_sweep_measurement.png`: theory against simulation
- `src/theory_validation/images/noise_sweep_both_wins_readout_<q>.png`: where each code beats no correction
- `src/theory_validation/images/noise_sweep_both_lines_readout_<q>.png`: logical error against p

Two settings change the `both` results a lot:

```python
TWO_QUBIT_RATIO = 10    # how many times noisier a 2-qubit gate is than a 1-qubit gate
WIRED_LIKE_FEZ = True   # True = q_0 wired to q_1 and q_2 only (13 2-qubit gates), False = no SWAP needed (10)
```

The results, and how much those settings matter, are under "Noise Sweep" in [`notes/experiment_decisions.md`](notes/experiment_decisions.md).

## Pay-off experiments

```bash
python src/pay_off/pay_off_parallel.py
python src/pay_off/pay_off.py
python src/pay_off/pay_off_h.py
```

These count up through numbers of gates, at even and odd numbers separately, until each code beats no correction 5 times in a row. That first number of gates is the code's pay-off point.

| Script | What it runs | Where the results go |
|---|---|---|
| `pay_off_parallel.py` | Each backend and gate set in its settings, as its own process. Set up for the full results: X, Y, Repeat and ID on 8 backends | `src/pay_off/parallel_runs/` |
| `pay_off.py` | The same experiment, one after another | `src/pay_off/csvs/<backend>/` and `src/pay_off/images/<backend>/` |
| `pay_off_h.py` | The same with an H gate every k gates. Set up for Fez | `pay_off_h.csv`, `pay_off_h_points.csv` and `pay_off_h_<gate set>_every_<k>.png` in those same folders |

The settings behind the full results, in `pay_off_parallel.py`:

```python
BACKENDS_TO_RUN = ["fez", "kingston", "marrakesh", "torino", "washington", "brisbane", "kolkata", "sherbrooke"]
GATE_SETS_TO_RUN = ["x", "y", "repeat", "id"]
JOBS_AT_ONCE = 10          # how many processes run at the same time
MAX_GATES = 1500           # stop counting here if a code still hasn't paid off
SHOTS = 5000               # shots per run, at every number of gates
SEED = 3                   # fixes the test circuit, the transpiler and the simulator
PICK_QUBITS = "like fez"   # "like fez" or "best"
```

Notes:

- The full run took about 6.5 hours on a 12-core M2 Max. Most jobs took 10 to 40 minutes. The slowest took up to 5.6 hours, since a code that never pays off counts all the way to `MAX_GATES`. To keep the Mac from sleeping, start it with `caffeinate -i python src/pay_off/pay_off_parallel.py`, and keep the lid open.
- `pay_off_parallel.py` skips jobs that already finished, so a stopped run picks up where it left off. Their results are committed, so delete `src/pay_off/parallel_runs/jobs` to run them again.
- The committed pay-off results are all in `src/pay_off/parallel_runs/`. `src/pay_off/csvs/` and `src/pay_off/images/` only hold the `pay_off_h.py` results for Fez. When `pay_off.py` runs, it writes there too, and it overwrites a backend's CSV files with only the gate sets of that run.
- `python src/pay_off/pay_off_report.py` rebuilds `src/pay_off/reports/pay_off_table.md` from `parallel_runs/csvs/`: each code's pay-off points, with the transpiled gate count and depth at those points. It only transpiles, so it takes about 30 seconds.

The pay-off points come from each backend's full noise model at its fixed strength, on circuits that keep the qubit at 0 or 1, with one correction at the end. So they don't separate depolarizing from measurement noise, don't sweep the physical error rate, and don't count errors that only change the logical phase. `noise_sweep.py` tests those three. See "What the Results Can't Show" in [`notes/experiment_decisions.md`](notes/experiment_decisions.md).

## Qubit mapping sweep

```bash
python src/qubit_mapping/mapping_sweep.py
```

Runs one test circuit on the Fez noise simulator on every mapping, to see which changes the logical error more: which Fez qubits are used, or whether the circuit runs with no correction, the bit-flip code or the phase-flip code.

| Option | Its mappings |
|---|---|
| No correction | Each of Fez's 156 qubits |
| Bit-flip and phase-flip Toffoli codes | Every way of putting `q_0`, `q_1` and `q_2` on 3 connected Fez qubits: 226 lines of 3 qubits, each used 6 ways, so 1356 placements |

The settings, at the bottom of the file:

```python
GATE_SET = "y"          # the test circuit, as in compare_fez.py
NUM_GATES = 500         # gates in the test circuit
START_STATES = [0, 1]   # the states each run starts in; a mapping's error is the average over them
SEED = 3                # the transpiler seed, as in compare_fez.py
MAX_LINES = None        # a number runs only the first that many lines of 3 qubits, for a quick trial run
```

Notes:

- Each run is what `compare_fez.py` does with `DATA_QUBITS` set to that mapping, with one difference: the result is the exact chance of reading the wrong answer, with no shots. So small differences between mappings aren't lost in shot noise.
- Head to head on one placement, no correction is the run on the Fez qubit each code is measured on, as in `compare_fez.py`.
- Placements on 3 qubits that aren't connected are left out, since the transpiler would route them through other qubits.

Where the results go, with `<name>` standing for `mapping_sweep_<gate set>_<gates>`:

- `src/qubit_mapping/csvs/<name>.csv`: every run
- `src/qubit_mapping/csvs/<name>_placements.csv`: one line per placement, with the three options' errors side by side
- `src/qubit_mapping/reports/<name>.md`: the results as tables, which are also printed
- `src/qubit_mapping/images/<name>.png`: every mapping's error, one row of dots per option, with each option's median and the Fez default marked

The results for 500 Y gates are in [`src/qubit_mapping/reports/mapping_sweep_y_500.md`](src/qubit_mapping/reports/mapping_sweep_y_500.md). The choices behind the sweep are under "Qubit Mapping Sweep" in [`notes/experiment_decisions.md`](notes/experiment_decisions.md).

### Best and worst mappings, and when the codes pay off on them

```bash
python src/qubit_mapping/mapping_pay_off.py
```

Reads the sweep's `csvs/mapping_sweep_<gate set>_<gates>.csv` (so run `mapping_sweep.py` first, with the same seed) and lists the 10 best and 10 worst mappings of each option by their error in the sweep. Then it finds how many gates each code needs to pay off in four match-ups: the worst no-correction qubits against the codes' best placements, the best against the worst, best against best, and worst against worst. Each match-up pairs the top 3 of each list. It takes about 3 minutes.

```python
GATE_SET = "y"      # the sweep to use
NUM_GATES = 500     # (the ranking is by each mapping's error at this many gates)
TOP = 10            # how many best and worst mappings of each option to list
COMPARE = 3         # how many of each list go into the match-ups (1 to 4)
MAX_GATES = 1000    # stop counting here if a code still hasn't paid off, and where the plots end
SEED = 3            # the transpiler seed: must be the one the sweep was run with
```

- A code pays off where it starts beating no correction 5 times in a row, as in `pay_off.py`, counting in steps of 2. Unlike `pay_off.py`, no correction runs on the qubit it was picked for, not on the one the code is measured on.
- The errors are exact, as in the sweep. The lists are ranked by the average over starting in `|0>` and `|1>`, but the pay-off points are found for each starting state on its own: each cell of the report reads `|0> / |1>`, and `>1000` means it hadn't paid off by 1000 gates. There is one plot per starting state, on the same scale, with a marker on each code's line where it pays off and the gate counts written beside it. To get the errors at every number of gates quickly, each mapping is transpiled once with one gate, and its test gates are swapped for that gate's noisy channel to the right power. This matches running the full circuits on Aer to 1e-14, and the script checks its errors at the sweep's number of gates against the sweep before using them.
- Results: `csvs/mapping_pay_off_<gate set>_<gates>_ranks.csv` (the lists), `_points.csv` (every pay-off point, from each starting state), `_curves.csv` (every error at every number of gates, from each starting state), `reports/mapping_pay_off_<gate set>_<gates>.md`, and `images/mapping_pay_off_<gate set>_<gates>_start_0.png` and `_start_1.png`.

The results for 500 Y gates are in [`src/qubit_mapping/reports/mapping_pay_off_y_500.md`](src/qubit_mapping/reports/mapping_pay_off_y_500.md).

### The best and worst mappings on the real ibm_fez

```bash
python src/qubit_mapping/mapping_hardware.py
```

`mapping_pay_off.py` on the real machine, at 200 Y gates. It ranks every mapping by the error the simulator predicts for it from a real ibm_fez calibration file. Then it runs the best and worst mappings of each option on ibm_fez in one job, and compares what the machine measures with what the simulator predicted. The report answers two questions: do the mappings matter as much on the machine as on the simulator, and which matters more there, picking good qubits or using a code? It connects to IBM Quantum like the scripts in `src/real_hardware_runs/` (see "Real hardware runs" below).

```python
CALIBRATION_FILE = os.path.join(CSV_DIR, "ibm_fez_calibrations_2026-11-13T16_27_59Z.csv")   # what the ranking uses
GATE_SET = "y"            # the test circuit
NUM_GATES = 200           # gates in the test circuit
START_STATES = [0, 1]     # every mapping runs once from each; its error is the average over them
TOP = 10                  # how many best and worst mappings of each option the report lists
COMPARE = 3               # how many of each list run on the machine, as in mapping_pay_off.py's match-ups (1 to 4)
HEAD_TO_HEAD = True       # also run no correction on the Fez qubit each code placement is read out on
SHOTS = 2000              # shots per circuit
BACKEND_NAME = "ibm_fez"  # "fake_fez" tries the whole script on your own machine, with no account or QPU time
RESUME = False            # True gets the results of the job this script submitted last, instead of submitting a new one
```

- **The ranking.** This is `mapping_sweep.py`'s own sweep, run on FakeFez with every noise number replaced by the calibration file's: T1, T2, gate errors and lengths, CZ errors and lengths, and the two readout errors (0 read as 1, and 1 read as 0). FakeFez's own numbers are from February 2025. Qubits with numbers missing from the file (72, 148 and 149 in the 2026-11-13 file) are left out, as are connections with no CZ error. The ranking takes a few minutes, before anything is submitted.
- **What runs.** The top 3 of each option's best and worst lists run on the machine. With `HEAD_TO_HEAD`, no correction also runs on the qubit each of those code placements is read out on. Each mapping runs once from `|0>` and once from `|1>`, which makes about 50 circuits in one job. Every run records the Fez qubits its circuit used and the one it was read out on, in the printed plan, the CSV file and the report.
- **Submitting.** The script submits the job as soon as the ranking is done: there is no QPU-time estimate, no prompt and no time cap. The first job, 44 circuits of 2000 shots, used 26 s of QPU time; the Open plan gives 10 minutes per 28-day rolling window. The report records the time IBM charged.
- **Running it again.** Every run submits a new job. The earlier job's `csvs/` files are kept, renamed with its job ID; its report and plot are replaced. The job ID is saved in `csvs/<name>_job.json` as soon as the job is submitted, so if you stop waiting for the results (Ctrl+C), set `RESUME = True` and run the script again to get them. Once the results are saved, `RESUME = True` remakes the report and plot without contacting IBM.
- **A fresh calibration file.** IBM recalibrates the machine every day and its qubits drift, so the ranking is best with a calibration file downloaded just before submitting. Download it from ibm_fez's page on IBM Quantum, save it in `src/qubit_mapping/csvs/`, and point `CALIBRATION_FILE` at it.
- **Results**, with `<name>` standing for `mapping_hardware_ibm_fez_y_200`:
  - `csvs/<name>.csv`: every circuit, with its qubits, counts, and measured and predicted error
  - `csvs/<name>_job.json`: the job and its plan
  - `csvs/<name>_predicted.csv`: every mapping's predicted error
  - `csvs/<name>_ranks.csv`: the lists
  - `reports/<name>.md`: the report
  - `images/<name>.png`: the plot

### Plots of the ibm_fez run, as in mapping_pay_off.py

```bash
python src/qubit_mapping/mapping_hardware_pay_off.py
```

Draws `mapping_pay_off.py`'s plots for the job `mapping_hardware.py` ran: one plot per starting state, with a panel for each match-up, on the mappings that ran. In each panel, the lines are the simulator's error at every number of gates, with the noise of the calibration file the job was ranked from. Beside them, each mapping is shown at 200 gates: the simulator's error (hollow dot) and what ibm_fez measured (filled dot, with one standard deviation of shot noise). The machine ran at 200 gates only, so it gives one point per mapping and no pay-off points.

It reads only the job's saved files and its calibration file, so it never contacts IBM and uses no QPU time. It takes under a minute. Before plotting, it rebuilds the job's calibrated simulator and checks that it gives every circuit that ran the error the job predicted for it.

```python
GATE_SET = "y"            # which mapping_hardware.py job to plot: the same three settings as there
NUM_GATES = 200
BACKEND_NAME = "ibm_fez"
MAX_GATES = 400           # where the simulator's lines end
```

- Results: `csvs/mapping_hardware_pay_off_ibm_fez_y_200_curves.csv` (the simulator's error at every number of gates, from each starting state), `reports/mapping_hardware_pay_off_ibm_fez_y_200.md`, and `images/mapping_hardware_pay_off_ibm_fez_y_200_start_0.png` and `_start_1.png`.

The plots for job `dbu8rr8vv3fc73c0vg6g` are in [`src/qubit_mapping/reports/mapping_hardware_pay_off_ibm_fez_y_200.md`](src/qubit_mapping/reports/mapping_hardware_pay_off_ibm_fez_y_200.md).

### Good, average and poor mappings from the sweep, on the real ibm_fez

```bash
python src/qubit_mapping/mapping_sweep_hardware.py
```

Takes three mappings of each option from the sweep's results on the Fez simulator (so run `mapping_sweep.py` first): a good one (the lowest error in the sweep), an average one (the median) and a poor one (the highest). It runs the very circuits the sweep ran, on the simulator and on the real ibm_fez, with the same number of shots on both, so the two can be compared directly: do the mappings that do well on the simulator also do well on the machine? Each mapping runs once from `|0>` and once from `|1>`, so 18 circuits go in one job. Like `mapping_hardware.py`, it connects to IBM Quantum (see "Real hardware runs" below), and submits as soon as the circuits are built.

```python
GATE_SET = "y"            # the sweep to pick from: csvs/mapping_sweep_<GATE_SET>_<NUM_GATES>.csv
NUM_GATES = 500           # the circuits run with this many gates, as in the sweep
SHOTS = 4000              # shots per circuit, on the simulator and the machine alike
BACKEND_NAME = "ibm_fez"  # "fake_fez" tries the whole script on your own machine, with no account or QPU time
SEED = 3                  # the sweep's transpiler seed (it must match)
CALIBRATION_FILE = os.path.join(CSV_DIR, "ibm_fez_calibrations_2026-11-21T02_37_28Z.csv")   # None leaves it out
RESUME = False            # True gets the results of the job this script submitted last
```

- **The same circuits.** Each circuit is built exactly as the sweep built it, and the script checks that it gives the sweep's error before submitting. A mapping the machine can't run today (a qubit or connection it uses is out of service) is passed over for the next one in the sweep's ranking.
- **Today's numbers too.** With a calibration file, the report and the plot also show what the machine's own numbers predict for each circuit. The simulator's numbers are from February 2025, so this tells apart a mapping whose qubits have changed since from one the simulator gets wrong. With the 2026-11-21 file, the sweep's poor no-correction qubit (Fez 75) and its poor bit-flip placement are predicted to be the best of their three today, and its good bit-flip placement the worst. Download a fresh file just before submitting.
- **QPU time.** 18 circuits of 4000 shots come to about 21 s, worked out from the circuits' lengths and the 250 µs the machine waits between shots. The same working out gave 25 s for the first `mapping_hardware.py` job, which IBM charged 26.0 s. IBM's quick rule, 2 s plus 0.35 ms per shot of each circuit, gives at most 27 s, and stays under 4 minutes up to about 37,000 shots per circuit.
- **Running it again.** Every run submits a new job, and the earlier job's `csvs/` files are kept, renamed with its job ID. The job ID is saved as soon as it is submitted, so if you stop waiting (Ctrl+C), set `RESUME = True` and run the script again to get the results.
- **Results**, with `<name>` standing for `mapping_sweep_hardware_ibm_fez_y_500`: `csvs/<name>.csv` (every circuit, with its error in the sweep, on the simulator, from the calibration file and on the machine), `csvs/<name>_job.json` (the job and its plan), `reports/<name>.md` and `images/<name>.png`.

### The daily runs on the real machines

```bash
python src/qubit_mapping/calibration_snapshot.py     # every day, both machines (no QPU time)
python src/qubit_mapping/mapping_panel_hardware.py   # on run days, one machine at a time
python src/qubit_mapping/panel_analysis.py           # any time: every run together (no QPU time)
python src/qubit_mapping/probe_check.py              # once, and again as calibrations build up (no QPU time)
python src/qubit_mapping/probe_joint.py              # after a run: the probe's raw bits, flips counted together (no QPU time)
```

The two jobs above each ran on one day. `mapping_panel_hardware.py` runs on Fez and Kingston again and again, so the runs can be compared across days. They answer [the paper](#the-paper)'s research questions: how much of a code's error comes from the placement and how much from the code, how far the break-even point moves with the qubits, how well the calibration data simulator (a noise simulator built from the calibration saved just before the run) predicts the machine and how fast it goes stale, how Qiskit's own placement compares with the calibration's, and whether a short probe can predict where a code breaks even.

- **Every run ranks every mapping** (no correction on each qubit, both Toffoli codes on every placement) by the error the calibration data simulator predicts at `NUM_GATES`, and takes the calibration's picks from the ranking: the best qubit for no correction, the `PROTECTING` best placements of each code read out on that very qubit (so the code protects it), and each code's best placement anywhere, with no correction on the qubit it is read out on. These run at every length in `LENGTHS`, for break-even.
- **The day-1 set** is picked on a machine's first run and runs again on every run after it, so the same mappings can be followed from day to day: that day's calibration picks, each option on the qubits Qiskit picked that day, and `PER_OPTION` mappings of each option spread evenly from the best to the worst of the ranking (the fairest test of the predictions, since the picks are all predicted low). It is saved in `panel_runs/<machine>_<gate set>_<gates>/panel.json` (and `panel.csv`). `NEW_PANEL = True` picks a new one.
- **Each day's picks** run on top of it: that day's calibration picks and Qiskit's picks. A mapping that is in both runs once, with both labels.
- **The predicted break-even** (`PREDICT_BREAK_EVEN`): the calibration data simulator works out each calibration code pick's error curve from 0 to 1000 gates against no correction on its readout qubit, and the code and its partner also run at the length where the curves cross. IBM's model gets the same curves, for the report.
- **Past 400 gates** (`FAR_LENGTHS`, `FAR_MAPPINGS`): on Fez, four of the day-1 code placements and no correction on their readout qubits also run at 800 and 1600 gates. By December 30, 33 of Fez's 40 code results hadn't broken even by 400 gates, so nothing had checked a prediction further out. The four were chosen that day, before any had run past 400 gates: each code on qubits 7, 8 and 9, whose own errors put the break-even between 400 and 1600 gates in 3 of 4 runs, and each code's best placement anywhere on day 1. Kingston has none, since its codes break even by 400 gates or look like they never will. 28 more circuits, about 10 s of QPU time.
- **The probe** (`PROBE`, see `probe_model.py`): 12 more circuits that run the test gates on every usable qubit at once, with no code, read out normally (bit flips) and with an H before and after (phase flips), at `PROBE_LENGTHS`. From them each qubit gets a readout error and a per-gate flip chance, which give a third prediction of each code's break-even.
- **The probe on halves** (`HALF_PROBE`): 12 more circuits, the probe again on each half of the chip on its own, read out normally only. The heavy-hex wiring splits into two halves (about 90 and 64 qubits) with no connection inside either, so no qubit has a driven neighbour, as a lone qubit with no correction doesn't. Its rates go to no correction, and the all-at-once rates stay with the codes. It tests whether the probe's miss on Fez comes from driving every qubit at once. About 4 s of QPU time.
- **The probe at short lengths** (`SHORT_PROBE_LENGTHS`): 24 more circuits, the probe and its halves at 20, 50 and 100 gates too, to find out how short a probe can be. The probe's main break-even still comes from `PROBE_LENGTHS` alone, so every run stays comparable. About 7 s of QPU time.
- **Qiskit's pick** is where Qiskit's own noise-aware layout pass, `VF2PostLayout`, moves each circuit: the pass Qiskit's transpiler runs after routing at optimization levels 1 to 3, with the limits of its default level. It scores placements by the gate and readout errors the machine lists, but not by T1 and T2, so it can disagree with the simulator.
- **Every circuit's error is predicted two ways**: by the calibration data simulator, and by IBM's noise model as it ships with Qiskit (FakeFez or FakeKingston, whose numbers are many months old).
- **Cost:** the script prints the plan and about how much QPU time it will take before submitting, then submits with no prompt and no time cap, like the other hardware scripts. The first 7 runs were 162 to 270 circuits at 1000 shots, and IBM charged 46 to 75 s each, about 0.28 s a circuit. A run has more circuits when that day's picks differ from day 1's. The halves, the short probe lengths and the runs past 400 gates came after those, and add 64 circuits on Fez (about 18 s) and 36 on Kingston (about 10 s). `PROTECTING = 2` and `LENGTHS = [50, 200, 400]` make a run cheaper.
- **Each run's files** go in `panel_runs/<panel>/runs/<time submitted>/`: `job.json` (the plan and each circuit's predicted errors), `circuits.qpy` (the circuits, so they can be predicted again from other days' calibrations), `results.csv`, `probe.csv`, `probe_bits.npz` (every shot of the probe as read, so any three connected qubits can be read as a repetition code decoded by majority vote, flips that come together included), `ranking.csv` (the day's predicted error of every mapping), `report.md` and `plot.png`. `all_runs.csv` and `all_probes.csv` in the panel folder have every run together. `RESUME = True` gets the results of the run submitted last. `FETCH_PROBE_BITS = True` gets `probe_bits.npz` from IBM Quantum for earlier runs that don't have it (the first two runs were saved before it existed), on every machine, with no QPU time.

```python
BACKEND_NAME = "ibm_fez"  # or "ibm_kingston"; "fake_fez" tries the whole script on your own machine
GATE_SET = "y"            # the test circuit
NUM_GATES = 200           # gates in the test circuit (the length everything runs at)
LENGTHS = [50, 100, 200, 400]   # the calibration's picks also run at these, for break-even
PREDICT_BREAK_EVEN = True # each calibration code pick also runs at its predicted break-even
FAR_LENGTHS = [800, 1600] # the placements in FAR_MAPPINGS (four, on Fez only) also run at these; [] = none
PROBE = True              # also run the probe
PROBE_LENGTHS = [0, 200, 400]   # the probe's lengths
SHORT_PROBE_LENGTHS = [20, 50, 100]   # the probe also runs at these, to see how short it can be; [] = none
HALF_PROBE = True         # also the probe on each half of the chip, no two qubits connected (12 more circuits)
START_STATES = [0, 1]     # every mapping runs once from each
PER_OPTION = 6            # the day-1 set's mappings of each option, spread from best to worst
PROTECTING = 3            # each code's best placements read out on the best qubit
HEAD_TO_HEAD = True       # also no correction on each code mapping's readout qubit
USE_QISKIT = True         # also run each option on the qubits Qiskit's own layout picks that day
SHOTS = 1000              # shots per circuit
SEED = 3                  # the transpiler seed
NEW_PANEL = False         # True picks a new day-1 set from today's calibration
RESUME = False            # True gets the results of the run submitted last
FETCH_PROBE_BITS = False  # True gets earlier runs' probe bits from IBM instead of a new run (no QPU time)
```

`calibration_snapshot.py` saves the calibration of each machine in `BACKEND_NAMES` (Fez and Kingston), without running anything, so it uses no QPU time. If one machine is offline, the others are still saved. Its CSV file has the same columns as the one downloaded from IBM Quantum, and IBM's numbers as they came are kept next to it as JSON. Running it once a day builds up the record the staleness check needs: each run predicted again from calibrations taken 1, 2, 3, 5, 7, 14 and 28 days before it.

`panel_analysis.py` reads every machine's runs and writes `reports/panel_analysis_y_200.md`, two plots and `csvs/panel_analysis_y_200_break_even.csv`, one section per research question. The staleness check takes a minute or so per run the first time; its results are kept in each panel folder's `staleness.csv`. Section 5 scores every break-even prediction machine by machine: the models, the probe three ways (flips independent, counted together, and with no correction's rates from the halves), each pick's own runs up to 200 gates carried on to 400, the mapping's last run as it was and moved by how much the probe changed since, and the code never paying off. Each pick's shortest length isn't scored, since the probe's predictions use the code's own error there. It also sets no correction's measured error against the probe's prediction, from the whole chip and from the halves. Two more tables there: how short the probe could be (its break-evens from no gates and just one other length), and the placements that ran past 400 gates, which are scored on their own so that every other score covers the same lengths in every run.

`probe_joint.py` checks the probe's one big assumption, that a code's three qubits flip independently. The probe reads every qubit in the same shot, so any three connected qubits in it are a repetition code decoded afterwards: from the raw bits (`probe_bits.npz`) it compares how often a majority of three flipped with what independent flips give, for every connected three on each chip, and works out the probe's break-even with the flips counted together (`probe_model.py`), which `panel_analysis.py` scores as "the probe, joint bits". It writes `reports/probe_joint_y_200.md`, a plot and `csvs/probe_joint_y_200.csv`.

`probe_check.py` tests the probe before it is trusted: on the calibration data simulator built from each saved calibration, it compares the probe model's break-even with the simulator's own (from its full error curves), first with exact errors and then with shot noise. It writes `reports/probe_check_<machine>_y.md`.

The daily run has run on the real machines 7 times so far (Fez on December 18, 22, 27 and 29, 2026, and Kingston on December 18, 23 and 29, in UTC). Its newest parts, the halves, the short probe lengths and the runs past 400 gates, have only been tried on `fake_fez`.

## Real hardware runs

```bash
python src/real_hardware_runs/bit_flip_hardware.py
python src/real_hardware_runs/phase_flip_hardware.py
python src/real_hardware_runs/y_sweep_hardware.py
```

These submit jobs to IBM Quantum on your account. To connect, put an API key in a `.env` file in the main directory, which git ignores. Without one, they use your saved IBM account (`ACCOUNT` in the settings).

```text
QISKIT_IBM_TOKEN=your API key
QISKIT_IBM_INSTANCE=your IBM Quantum instance
```

Set `BACKEND_NAME = "fake_fez"` to try a script on your own machine, with no account. Each run saves its results as a CSV file, with a `_job.json` file holding the job ID and settings, in `src/real_hardware_runs/csvs/`.

## Checking the simulator

```bash
python src/simulator_noise_sources/y_gate_noise_sources.py
python src/hardware_vs_simulator/model_check.py
python src/hardware_vs_simulator/y_gate_test.py
```

- `y_gate_noise_sources.py` runs Y gates on every Fez qubit with each noise source turned on by itself (readout, depolarizing gate error, T1, T2), then all together.
- `model_check.py` compares every number the Fez simulator's noise is built from with a real `ibm_fez` calibration file, and writes `src/hardware_vs_simulator/reports/good_qubits.md`.
- `y_gate_test.py` works out a Y gate circuit's error three ways: calculated from the simulator's noise model, measured by running the simulator, and calculated from the calibration file.

## Reproducing results

Each experiment's settings are in a block at the bottom of its script, and its results are written next to the script, from any working directory. The committed results use `SEED = 3`. The `SEED = None` in `compare_fez.py` and `compare_backends.py` picks a new one each run.

Rerunning a script overwrites its committed results. CSV files come back with Windows line endings, so `git status` can list them as modified when no number changed. To check, use `git diff` (which hides this if `core.autocrlf` is `input`) or compare the rows.

Checked on 2026-11-03 from a clean clone with the versions above. Every row of these matched the committed files:

- `src/theory_validation/csvs/theory_validation.csv`
- `src/pay_off/reports/pay_off_table.md`
- `model_check.csv`, `model_check_cz.csv` and `y_gate_test_1000.csv` in `src/hardware_vs_simulator/csvs/`, and `src/hardware_vs_simulator/reports/good_qubits.md`
- `y_gate_noise_sources_1000.csv` and `y_gate_noise_sources_1000_properties.csv` in `src/simulator_noise_sources/csvs/`
- `pay_off.csv` and `pay_off_points.csv` for Repeat on Fez, in `src/pay_off/parallel_runs/jobs/repeat/fez/`

The rest of the pay-off runs weren't repeated from a clean clone, since they take hours. Other checks, in an existing environment with the same versions: X with an H every 50 gates on Fez matched `pay_off_h.csv`, and `pay_off_parallel.py` matched all 37,917 rows it shared with `pay_off.py`'s runs (whose files were later removed as duplicates). numpy isn't pinned: the clean install picked 2.5.4 where the existing environment has 2.5.3, and its rows still matched the committed files.

The results in `src/real_hardware_runs/` won't come back the same: they ran on the real machine, whose noise changes over time.

# Quantum Error Correction Benchmarking

This repository benchmarks quantum error-correction (QEC) codes against an unencoded baseline on IBM's simulated `FakeFez` quantum processor using Qiskit and `AerSimulator`. It measures how effectively different error-correction schemes preserve a logical quantum state as circuit depth and hardware noise increase.

### `benchmarking_csv.py`
`benchmarking_csv.py` runs full cross-code and circuit-depth sweeps on the simulated `FakeFez` backend and exports the results to CSV:

* **Codes & Baseline (`CODES`):** Evaluates quantum error-correction codes—such as the 5-qubit bit-flip code, 5-qubit phase-flip code, and 17-qubit Shor code against an unencoded 1-qubit baseline imported from `compare_fez.py`.
* **Dynamic Mid-Circuit Correction (`if` blocks):** Syndrome ancilla qubits are measured mid circuit between gate layers, and conditional `if` blocks dynamically apply corrective $X$ or $Z$ gates whenever an error syndrome is detected.
* **Hardware-Pinned Transpilation (`set_layout` & `on_fez`):** Because physical qubits on a superconducting chip have varying noise levels and gate fidelities, `set_layout()` locks every QEC code and the unencoded baseline onto the exact same physical qubits on `FakeFez` so results reflect the code's performance rather than qubit placement.
* **Parameter Sweep & CSV Export:** Iterates across circuit types (`"unencoded"` and `"if blocks"` variants), gate depths (`10`, `50`, `100`, `500`), shot counts, and simulator seeds. Each circuit is executed via `compare_fez.test_circuit()`, logical measurement probabilities are calculated with `prob_one()`, and all trial metrics are saved to a CSV file

* **Multiseed Execution:** Executes benchmark trials across 3 independent random simulator seeds under `FakeFez` hardware noise.
* **Seed Logging:** Writes the measurement results of each indvidual seed to CSV so run to run variance and average can be evaluated across seeds.

## Prerequisites

Install Python 3 along with Qiskit, Aer, and the data/plotting packages:

```bash
pip install qiskit qiskit-aer qiskit-ibm-runtime matplotlib pandas
```

## How to Reproduce the Results

1. **Navigate to the project directory:**
   ```bash
   cd CAHSI-QuantumError
   ```

2. **Run multi-seed benchmark trials:**
   ```bash
   python testbenchmarking.py
   ```

3. **Generate the full `FakeFez` comparison CSV:**
   ```bash
   python benchmarking_csv.py
   ```
4. **Generate the comparison plots:**
   ```bash
   python matplot_benchmarks.py
   ```

