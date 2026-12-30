# A Guide to the Code

New to the project? This page explains how the code in `src/` fits together, what order to read it in, and the words it uses. The other documents go deeper:

- [README](../README.md): how to install everything and run each experiment, with its settings and where its results go
- [error_codes.md](error_codes.md): the error-correction codes themselves, and how they're built
- [experiment_decisions.md](experiment_decisions.md): the choices behind the experiments, what the results show, and what they can't

## The question

Quantum error correction protects one qubit by spreading it over several: 3 for the bit-flip and phase-flip codes, 9 for the Shor code. That lets a code fix some errors, but every code also adds qubits and gates, and each of those brings errors of its own. So a code doesn't always help.

Every experiment here asks the same question in a different setting: **when does a code actually lower the error?** Each one runs the same small 1-qubit circuit with no correction and with each code, and compares how often each reads the wrong answer. That chance is the *logical error*.

## Where to start reading

1. **[error_codes.md](error_codes.md)**, for the theory: what a syndrome is, and how the codes find and fix an error.
2. **`src/noiseless/`**: each code on a perfect simulator, with errors placed by hand. Read `bit_flip_code.py`, then run `error_test.py` to watch the syndrome point at each error. This is the quickest way to see a code work.
3. **`src/noisy/bit_flip_encoded.py`, then `bit_flip_toffoli.py`**: the same code, now built to protect any 1-qubit circuit, in the two ways of correcting it (see "if blocks and Toffoli" below). Then the phase-flip and Shor versions. `code_parts.py` holds the steps they share.
4. **`src/noisy/compare_fez.py`**: the core experiment. It runs one test circuit with no correction and with each code on the noise simulator of IBM's Fez machine, and prints how far each result is from the exact answer. Almost everything else builds on it.
5. **The experiment you're working on**, from the table below.

## The experiments

| Folder | What it finds out | Start with |
|---|---|---|
| `src/noiseless/` | That each code finds and fixes every single error | `error_test.py` |
| `src/noisy/` | Each code next to no correction, on one backend's noise | `compare_fez.py` |
| `src/theory_validation/` | Whether the simulated codes match the textbook formulas, and under which kinds and strengths of noise a code helps | `theory_validation.py`, then `noise_sweep.py` |
| `src/pay_off/` | How many gates a circuit needs before a code beats no correction (its pay-off point), on 8 IBM machines' noise | `pay_off.py` |
| `src/qubit_mapping/` | Whether *which qubits* a circuit runs on matters more than whether it uses a code, on the simulator and on the real ibm_fez. Its daily runs on two real machines are for the paper (see below) | `mapping_sweep.py`, then `mapping_panel_hardware.py` |
| `src/real_hardware_runs/` | The codes on the real ibm_fez | `bit_flip_hardware.py` |
| `src/simulator_noise_sources/` | Which kinds of noise make up a Fez qubit's error | `y_gate_noise_sources.py` |
| `src/hardware_vs_simulator/` | How closely the Fez simulator matches the real machine, qubit by qubit | `model_check.py` |

`src/installation_tests/` checks your setup, and `src/output_tools/` holds the code every script uses to print, plot and write files.

## The code behind the paper

The current work is for a paper on whether you can tell beforehand that a small code will help on a real machine. The [README](../README.md#the-paper) has its five questions and what each script gives it. The scripts are all in `src/qubit_mapping/`, and pass their results on through files:

```mermaid
flowchart LR
    snapshot["calibration_snapshot.py<br/>every day"] --> calibrations["csvs/calibrations/"]
    panel["mapping_panel_hardware.py<br/>on run days"] --> calibrations
    panel --> runs["panel_runs/"]
    calibrations --> analysis["panel_analysis.py"]
    runs --> analysis
    runs --> joint["probe_joint.py"]
    calibrations --> check["probe_check.py"]
    analysis --> reports["reports/"]
    joint --> reports
    check --> reports
```

To read them, go in this order:

1. **`probe_model.py`**: the comment at the top has the whole model in a page: how a code's error and no correction's error grow with the number of gates, and so where they cross. All the others except `calibration_snapshot.py` use it.
2. **`mapping_panel_hardware.py`**: start at `run()`, at the bottom, then read `new_job`, which is a whole run day in order. It saves the calibration, ranks every mapping by it, picks what to run, builds the circuits, predicts each one's error and submits the job.
3. **`panel_analysis.py`**: `load_runs` reads every run. After that, each of the five questions has its own group of functions in part 2 and its own section function in part 3 (`rq1_section` to `rq5_section`).
4. **`probe_joint.py` and `probe_check.py`**: the two tests of the probe itself, one on the machines' raw shots and one on a simulator.

The paper also draws on some finished experiments. Every script it uses, new or old, says what for in a line at the top that starts with "For the paper".

## How the folders depend on each other

The codes and the shared helpers in `src/noisy/` are at the bottom. Every other folder builds on them, and an arrow means "is used by":

```mermaid
flowchart LR
    codes["noisy/ codes and code_parts.py"] --> fez["noisy/compare_fez.py"]
    common["noisy/fez_common.py"] --> fez
    fez --> backends["noisy/compare_backends.py"]
    backends --> payoff["pay_off/"]
    fez --> mapping["qubit_mapping/"]
    payoff --> mapping
    hardware["real_hardware_runs/"] --> mapping
    hvs["hardware_vs_simulator/"] --> mapping
    codes --> noiseless["noiseless/"]
    codes --> theory["theory_validation/"]
    codes --> hardware
    common --> hardware
    common --> hvs
    common --> sources["simulator_noise_sources/"]
```

The same, in words:

- `noiseless/`, `theory_validation/` and `real_hardware_runs/` use the codes in `noisy/`
- `pay_off/` uses `compare_backends.py`, which is `compare_fez.py` on any of IBM's fake backends
- `qubit_mapping/` uses `compare_fez.py`, the pay-off rules from `pay_off/`, connecting to IBM from `real_hardware_runs/`, and reading calibration files from `hardware_vs_simulator/`
- `simulator_noise_sources/` and `hardware_vs_simulator/` only use `fez_common.py`
- almost every script uses `output_tools/output_tools.py` (left out of the diagram)

## The shared files

Each folder with more than one script keeps the code its scripts share in one file, so a change only has to be made once.

| File | What it holds |
|---|---|
| `noisy/code_parts.py` | The steps the codes are built from: the parity and sign checks, the syndrome table, the correction, measuring the result |
| `noisy/fez_common.py` | The default Fez qubits, the Y gate circuit and its answer, reading counts, shot noise, how Aer splits a gate's error, and a backend's wiring without its broken connections |
| `noisy/compare_fez.py` | The test circuits (`GATE_SETS`), the table of codes (`CODES`), and the steps that prepare, transpile, run and print a comparison |
| `noisy/compare_backends.py` | The same on any fake backend, and picking good qubits on it |
| `output_tools/output_tools.py` | Plot colors and style, saving plots, printed tables, and CSV and text files |
| `pay_off/pay_off_common.py` | Counting up through numbers of gates until a code pays off, and its plots and CSV files |
| `qubit_mapping/mapping_common.py` | The options compared, placing a circuit on chosen Fez qubits, exact errors, and the text and plot helpers |
| `qubit_mapping/probe_model.py` | The probe's math: each qubit's error rates from the probe's results, and where a code should break even with them |
| `real_hardware_runs/hardware_common.py` | Connecting to IBM Quantum, building and submitting jobs, and their results |
| `hardware_vs_simulator/noise_common.py` | Reading a calibration file downloaded from IBM Quantum |

## The three parts of every experiment

Every experiment script is split into the same three parts, in the same order, each under a banner like this one:

```python
# ==== 1. Running the experiment =======================================================================================
```

1. **Running the experiment**: everything up to the raw results. The test circuit and each code's version of it, the noise, placing the circuits on a machine's qubits, running them on a simulator or a real machine, and reading back what each run measured. Progress printed while it runs stays here. A script that only reads saved data calls this part **Collecting the data** or **Reading the runs** instead (`model_check.py`, `pay_off_report.py`, `panel_analysis.py`).
2. **Working out the results**: everything calculated from the raw results: averages, comparisons with theory or with no correction, pay-off points, rankings, and the numbers a report shows.
3. **Writing the results**: printed tables, CSV files, plots and Markdown reports. A function here may do the small sums its own table or plot needs, such as a mean or a maximum.

Under the three parts, **Start to finish** holds `run()` (or `compare()`), which does the three parts in order. Its steps are marked `# 1.`, `# 2.` and `# 3.`, so reading `run()` from top to bottom shows the whole experiment. The comment at the top of each script names the main function of each part.

When a part happens in another file, its banner is still there, with a note saying where: `y_gate_test.py`'s running is done by three other files, for example, and `compare_backends.py` works out its results with `compare_fez.py`'s `run_errors`. Shared files (`fez_common.py`, `mapping_common.py`, `hardware_common.py`, `pay_off_common.py`, `noise_common.py`) use the same banners for the parts they hold. `output_tools.py` is all part 3, `probe_model.py` is all part 2, and the codes themselves (`src/noisy/*_encoded.py`, `*_toffoli.py`, `code_parts.py`) are all part 1.

Where each experiment's three parts are:

| Script | 1. Running the experiment | 2. Working out the results | 3. What it writes |
|---|---|---|---|
| `noiseless/error_test.py` | `run_code`, `run_shor` | `three_qubit_result`, `shor_result` | printed only |
| `noisy/compare_fez.py` | `prepare`, `on_fez`, `run_all` | `run_errors` | printed only |
| `noisy/compare_backends.py` | `set_layout`, `on_backend`, then `compare_fez.py`'s `run_all` | `compare_fez.py`'s `run_errors` | printed only |
| `theory_validation/theory_validation.py` | `simulate` | `result_rows` | CSV file, plot |
| `theory_validation/noise_sweep.py` | `simulate_single`, `simulate_both` | `single_rows`, `both_rows` | CSV files, plots |
| `pay_off/pay_off.py`, `pay_off_h.py` (the code is in `pay_off_common.py`) | `find_pay_off` | `update_pay_offs` | CSV files, plots |
| `pay_off/pay_off_report.py` | collects: `read_all_points`, `backend_numbers` | done when the pay-off run ran | `pay_off_table.md` |
| `qubit_mapping/mapping_sweep.py` | `sweep` | `summarize` | CSV files, report, plot |
| `qubit_mapping/mapping_pay_off.py` | `curves` | `pay_off_points` | CSV files, report, plots |
| `qubit_mapping/mapping_hardware.py` | `new_job`, `collect` (real hardware) | `analyze` | CSV files, report, plot |
| `qubit_mapping/mapping_hardware_pay_off.py` | `rebuilt_simulator`, then `curves` | `machine_errors` | CSV file, report, plots |
| `qubit_mapping/mapping_sweep_hardware.py` | `pick_mappings`, `simulate`, `new_job`, `collect` (real hardware) | `analyze` | CSV file, report, plot |
| `qubit_mapping/mapping_panel_hardware.py` | `pick_panel`, `todays_runs`, `new_job`, `collect` (real hardware) | `analyze` | panel and CSV files, report, plot |
| `qubit_mapping/calibration_snapshot.py` | collects: `fetch_properties` | `calibration_rows` | CSV and JSON files |
| `qubit_mapping/panel_analysis.py` | collects: `load_runs` | `break_even_rows`, `staleness`, `choice_rows`, `next_run_rows` | CSV files, report, plots |
| `qubit_mapping/probe_joint.py` | collects: `panel_analysis.py`'s `load_runs` | `check_runs` | CSV file, report, plot |
| `qubit_mapping/probe_check.py` | `pick_lines`, `placement_qubits`, `probe_errors` | `check`, `summary_rows` | CSV file, report |
| `real_hardware_runs/*_hardware.py` (the code is in `hardware_common.py`) | `build_jobs`, `submit` (real hardware) | `average_failure_rates` | CSV file, plot |
| `real_hardware_runs/y_sweep_hardware.py` | `run_sweep` | `summary_rows` | printed summary (each run writes its own CSV file and plot) |
| `hardware_vs_simulator/model_check.py` | collects: `simulator_model`, `load_calibration` | `compare_models`, `good_qubit_lists` | CSV files, report, plot |
| `hardware_vs_simulator/y_gate_test.py` | `simulator_predicted.py`, `simulator_measured.py`, `calibration_predicted.py` | `compare_three` | CSV file, plot |
| `simulator_noise_sources/y_gate_noise_sources.py` | `measure_errors` | `best_qubits` | CSV files, plots |

## How every script is laid out

- **A comment at the top** says what the script does, and names the main function of each of its three parts (see above).
- **The settings are at the bottom**, under `if __name__ == "__main__":`. To change an experiment, change them there and run the file. Everything above them is functions.
- **One function runs the whole experiment** with the settings as arguments: `run()` in most scripts, `compare()` in `compare_fez.py` and `compare_backends.py`. So another script, or a quick test, can call it with different settings.
- **Results go next to the script**, in its folder's `csvs/`, `images/` and `reports/`, wherever you run it from. Rerunning a script overwrites the results that are committed there.
- **Run every script from the repository's main folder**, as `python src/<folder>/<script>.py`. There is no package to install: a script that needs another folder adds it to Python's import path at the top, with `sys.path.insert(0, os.path.join(HERE, "..", "noisy"))`. A shared file like `mapping_common.py` does this for its whole folder. In VS Code, Go to Definition and hovering over a name still work across folders, because `.vscode/settings.json` lists them for Pylance.
- **Comments, not docstrings.** Each function starts with a comment saying what it does and what it returns. Comments explain *why*, so read them.
- **Long reports and plots are built from parts.** In `qubit_mapping/`, a report is put together from one `..._section` function per heading, in the order they appear, and a figure with several panels from one function per panel (`..._panel`). To change one part, look for its function.
- **`SEED = 3`** is behind every committed result. The same seed gives the same numbers.

## Words the code uses

**Logical error, or just error**: how far the measured chance of reading 1 is from the exact answer, `|P(1) - exact P(1)|`. For the circuits here, that is the chance of reading the wrong answer.

**Exact answer** (`exact_p1`): the chance of reading 1 with no noise, worked out from the circuit's state instead of from shots.

**Shots and shot noise**: a circuit is run many times (shots), and a chance is measured as a fraction of them. With a limited number of shots that fraction is only known to within about √(p(1−p)/shots), its standard error. Differences smaller than that can be luck. Some experiments avoid shot noise by working out each error exactly from a density matrix.

**No correction**: the test circuit on one bare qubit, which every code is compared with. In `qubit_mapping/` the three things compared, no correction and the two codes, are called *options*.

**Data qubits and ancillas**: `q_0, q_1, ...` hold the protected qubit between them, and `a_0, a_1, ...` are helpers that measure the syndrome.

**Syndrome**: the result of a code's checks, which says which qubit (if any) has an error, without measuring the protected state itself.

**If blocks and Toffoli**: the two ways a code here corrects an error. The *if-block* codes measure the syndrome partway through the circuit, then apply the fix with a switch on that result. The *Toffoli* codes skip the measurement: after decoding, a Toffoli gate fixes the error inside the circuit (Reed et al. 2012). The bit-flip and phase-flip Toffoli versions take only 3 qubits, with no ancillas and only one measurement, at the end. The pay-off, qubit-mapping and real hardware runs use them.

**Encode, decode, logical gate**: encoding spreads one qubit over the data qubits, and decoding brings it back. A logical gate acts on the encoded qubit without decoding it, for example X on all 3 qubits of the bit-flip code. A gate with no logical version, like H, has to be applied by decoding around it, which leaves the qubit unprotected for that moment.

**Gate set**: which test circuit runs, from `GATE_SETS` in `compare_fez.py`. `"y"` is Y gates over and over, `"repeat"` is X, Y, Z in order, `"id"` is only waiting, and `"all"` and `"xz"` are random gates.

**Fez, ibm_fez and FakeFez**: `ibm_fez` is a real 156-qubit IBM machine. `FakeFez` is its *fake backend*: a copy of its wiring and noise, as measured on one day, that Qiskit Aer can simulate. The other 67 fake backends copy other IBM machines.

**Transpiling, layout and routing**: transpiling rewrites a circuit in the machine's own gates and puts it on its physical qubits. The *layout* says which physical qubit each circuit qubit starts on. *Routing* adds SWAP gates where two qubits that need to interact aren't wired together, so a result can end up *measured on* a different physical qubit than it started on.

**Mapping and placement** (`qubit_mapping/`): a mapping is which Fez qubits a circuit runs on. For a code it is a *placement*: which Fez qubit plays `q_0`, `q_1` and `q_2`. Three wired qubits in a row form a *line*.

**Pay-off point**: the first number of gates at which a code beats no correction 5 times in a row (`IN_A_ROW`), so one lucky result doesn't count.

**Break-even**: the paper's word for the same idea in the daily runs, which only run at a few lengths: the number of gates where the code's error drops below no correction's. A code's *gain* is no correction's error minus the code's, so the break-even is where the gain crosses 0.

**Calibration file**: the error rates IBM measures on a real machine every day, downloaded from IBM Quantum as a CSV file. `calibration_snapshot.py` saves the same numbers in the same form.

**Calibration data simulator, and IBM's model**: the two simulators the daily runs predict each circuit's error with. The *calibration data simulator* is built from the calibration saved just before the run. *IBM's model* is the fake backend as it comes with Qiskit (`FakeFez` or `FakeKingston`), whose numbers are many months old.

**The panel, or day-1 set, and the picks** (`mapping_panel_hardware.py`): the *panel* is the set of mappings chosen on a machine's first run and run again on every run after it, so the same mapping can be followed from day to day. The *picks* are the mappings that day's calibration ranks best, and the ones Qiskit chooses by itself.

**The probe**: a few circuits that run the test gates on every qubit at once, with no code. They give each qubit's own error rates on that day, which `probe_model.py` turns into a predicted break-even.

**QPU time**: time on a real quantum computer. IBM's free Open plan gives 10 minutes per 28-day window, and every job on a real machine uses some.

## Names in the code

Some variable names come up in almost every file, and always mean the same thing:

| Name | What it holds |
|---|---|
| `plain` | the test circuit with no correction, ready to measure |
| `encoded` | each code's version of the test circuit, `{code name: circuit}` |
| `exact_p1` | the exact chance of reading 1, with no noise or shots |
| `bit`, `start` | a starting state: 0 for `\|0>`, 1 for `\|1>` (`start_states` is the list of them run) |
| `num_gates` | a number of test gates; `gate_counts` is a list of them, such as every number a sweep runs |
| `q`, `qubits` | a physical qubit's number, and a list of them |
| `p` | a chance of an error (in the noise formulas) |
| `backend`, `sim`, `readout` | the IBM machine (or its fake copy), the Aer simulator built from its noise, and each qubit's readout error |
| `layouts` | which physical qubits each code starts on |
| `compared_with` | which no-correction run each code is compared with, `{code name: run name}` |
| `option`, `mapping`, `key` | in `qubit_mapping/`: no correction or a code, the Fez qubits it runs on, and the pair `(option, mapping)` |
| `row`, `rows` | one result (a dict), and a list of them, one per line of a CSV file |
| `run`, `runs` | in the hardware scripts: one circuit for the machine, with what is needed to read its result; a job sends a list of them |
| `pair` | in `mapping_hardware.py`: a code placement and a no-correction qubit compared with each other, with the difference between their errors |
| `plan` | in the hardware scripts: everything about a job that isn't a circuit, such as its settings, job ID and calibration file (saved as `job.json` or `_job.json`) |
| `entry`, `entries` | in `panel_analysis.py`: one daily run with its plan, results and analysis, and a machine's runs, oldest first |
| `fits` | in the probe's code: each qubit's two numbers from the probe, its error with no gates and its chance of flipping at each gate |
| `error_type` | `"X"` or `"Z"`, the kind of error `theory_validation.py` injects |
| `p_values` | the error chances a sweep runs, one at a time |
| `summary`, `analysis` | everything a report and its plot show, worked out once |

## Common tasks

- **Try something quickly**: in `compare_fez.py`, set `NUM_GATES = 50` and run it. It takes seconds.
- **Add a test circuit**: add it to `GATE_SETS` in `compare_fez.py`.
- **Add a code**: write a function that takes a 1-qubit circuit and `measure=True`, and returns the protected circuit with its result measured into a register named `out`. Then add it to `CODES` in `compare_fez.py`. To check it against theory, add it to `CODES` in `theory_validation.py` too.
- **Run on other Fez qubits**: change `DATA_QUBITS` in a script's settings, or the defaults in `fez_common.py` to change them everywhere.
- **Run on another machine's noise**: set `BACKEND` in `compare_backends.py`. `print(BACKENDS)` lists all 68.

## Before you run anything

- **Some scripts use real hardware.** `real_hardware_runs/*_hardware.py`, `qubit_mapping/mapping_hardware.py`, `qubit_mapping/mapping_sweep_hardware.py` and `qubit_mapping/mapping_panel_hardware.py` submit jobs to IBM Quantum as soon as they run, and use the account's QPU time. Set `BACKEND_NAME = "fake_fez"` to try one on your own computer first. `calibration_snapshot.py` connects to IBM too, but only to read the calibration, which is free. Every other script only simulates or reads saved results.
- **Never commit your IBM API key.** It goes in the `.env` file in the main folder, which git ignores (see "Real hardware runs" in the README).
- **Some runs take hours.** The full pay-off run took about 6.5 hours. The README gives each experiment's run time where it is long.
