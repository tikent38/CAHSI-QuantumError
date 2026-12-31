# probe_check.py
# Research question 5, tested for free before trusting it on the machine: can the probe (probe_model.py) find a code's
# break-even? Here the calibration data simulator, built from a real day's calibration, stands in for the machine, so
# the right answer is known exactly:
#   1. the probe "runs" on it: each qubit's error at PROBE_LENGTHS, read both ways ("z" and "x"), exactly (no shots)
#   2. probe_model.py fits each qubit's a and r, takes each code's fixed cost from its own error at CODE_LENGTH gates,
#      and predicts its break-even against no correction on its readout qubit
#   3. that is set against the same simulator's own break-even, from the full error curves (mapping_pay_off.py's
#      curves, 0 to 1000 gates)
# It does this for both codes on LINES sets of 3 connected qubits picked at random (every placement on each), first
# with the exact errors (how good the model is), then with shot noise drawn for SHOTS shots, TRIALS times (how good the
# probe is on the machine, with the shots the daily runs use). If the model can't find the simulator's own break-even,
# the probe's break-evens in the daily runs can't be trusted either.
#
# For the paper: this is the test of question 5's method where the right answer is known. So far the model has put
# nearly all of the simulator's break-evens within 20%, so where the probe misses on the real machine, the cause is
# something the simulator doesn't have (crosstalk, say), and not the arithmetic. It is run once for each machine, and
# again as calibrations build up.
#
# Writes a report and a CSV file of every placement. Uses no QPU time and needs no IBM connection; it takes several
# minutes per calibration.
#
# The file is in three parts, each under a banner: 1. running the experiment (pick_lines, placement_qubits,
# probe_errors), 2. working out the results (check, summary_rows), 3. writing the results (the CSV file and the report).
# run(), at the bottom, does them in order.
import os

import numpy as np

from mapping_common import (CODES, CSV_DIR, OPTIONS, REPORT_DIR, mapping_text, md_table, measured_qubit, placed,
                            run_batch, short_name, test_versions)
from mapping_hardware import calibrated_simulator, read_calibration, usable
from mapping_pay_off import curves, gate_section
from mapping_panel_hardware import BREAK_EVEN_GRID, model_backend, probe_runs
from mapping_sweep import connected_lines, placements
from panel_analysis import calibration_files
from output_tools import write_csv, write_text
from probe_model import BASES, CODE_BASIS, crossing, fit_rates, predict_break_even

COLUMNS = ["calibration_file", "code", "q0", "q1", "q2", "read_out_on", "chain_qubits", "simulator_break_even",
           "model_break_even_exact", "model_break_even_noisy_median", "noisy_low", "noisy_high", "code_cost"]
PROBE_LENGTHS = (0, 200, 400)   # the probe's numbers of gates, as in mapping_panel_hardware.py's settings


# ==== 1. Running the experiment =======================================================================================
# The code placements to check, and the probe on the qubits they use, all on the calibration data simulator

def pick_lines(backend, qubits, count, rng):
    # count sets of 3 connected qubits picked at random (rng), out of all those whose qubits the calibration has numbers
    # for (qubits). Each is a line from mapping_sweep.py's connected_lines
    every = [line for line in connected_lines(backend) if set(line) <= qubits]
    return [every[i] for i in sorted(rng.choice(len(every), size=min(count, len(every)), replace=False))]


def placement_qubits(chosen, gate_set, num_gates, seed, start_states, backend):
    # Every placement of both codes on the lines in chosen, with the qubits the model needs for it: {(code, mapping):
    # (the qubit it is read out on, the three qubits its test gates run on)}
    versions = test_versions(gate_set, num_gates, seed, start_states)
    start = min(versions)   # any starting state does: they all run on the same qubits
    _, plain, encoded = versions[start]
    found = {}
    for line in chosen:
        for mapping in placements(line):
            for code in CODES:
                circuit = placed([code], mapping, plain, encoded, backend, seed)[code]
                found[code, tuple(mapping)] = (measured_qubit(circuit), sorted(gate_section(circuit, True, start)[2]))
    return found


def probe_errors(qubits, gate_set, seed, start_states, lengths, backend, sim, readout):
    # Each qubit's exact probe error, {(qubit, basis): {length: {start: error}}}, one qubit at a time (on the simulator
    # the qubits don't affect each other, so this is what the probe on all of them at once would give)
    batch = []
    for qubit in qubits:
        for probe in probe_runs([qubit], gate_set, seed, start_states, lengths, backend):
            batch.append((dict(qubit=qubit, basis=probe["basis"], num_gates=probe["num_gates"], start=probe["start"],
                               exact_p1=probe["exact_p1"]), probe["circuit"]))
    errors = {}
    for row in run_batch(batch, sim, readout):
        by_length = errors.setdefault((row["qubit"], row["basis"]), {})
        by_length.setdefault(row["num_gates"], {})[row["start"]] = row["error"]
    return errors


# ==== 2. Working out the results ======================================================================================
# Each placement's break-even on the simulator, against the one the model works out from the probe

def fits_from(errors, draw=None):
    # fit_rates for every qubit and way, from probe_errors' errors averaged over the starting states; draw(error) adds
    # shot noise to each error first
    out = {}
    for key, by_length in errors.items():
        out[key] = fit_rates({n: float(np.mean([draw(e) if draw else e for e in by_start.values()]))
                              for n, by_start in by_length.items()})
    return out


def check(path, machine, gate_set, seed, start_states, lines, shots, trials, code_length, rng):
    # The whole check on one calibration (path): every placement's break-even on the simulator built from it, and the
    # model's, exact and with shot noise. Returns a row for each placement, [{calibration_file, code, mapping,
    # read_out_on, chain, truth (the simulator's), exact and cost (the model's, from exact errors, and the code's fixed
    # cost), noisy, low and high (the median and the middle 80% of the model's over the trials)}]
    # The simulator that stands in for the machine, and the placements to check on it
    numbers, cz, lengths, _ = read_calibration(path)
    qubits, edges = usable(numbers, cz, model_backend(machine))
    backend, sim, readout = calibrated_simulator(numbers, cz, lengths, qubits, edges, model_backend(machine))
    chosen = pick_lines(backend, qubits, lines, rng)
    info = placement_qubits(chosen, gate_set, code_length, seed, start_states, backend)

    # The probe on every qubit they use
    probed = sorted({q for readout_on, chain in info.values() for q in [readout_on, *chain]})
    print(f"{os.path.basename(path)}: {len(info)} code placements on {len(chosen)} lines; probing {len(probed)} qubits")
    errors = probe_errors(probed, gate_set, seed, start_states, PROBE_LENGTHS, backend, sim, readout)

    # The right answers: every placement's error, and no correction's on its readout qubit, from 0 to 1000 gates
    grid = sorted(set(BREAK_EVEN_GRID) | {code_length})
    mappings = list(info) + sorted({(OPTIONS[0], (readout_on,)) for readout_on, _ in info.values()})
    print(f"  error curves of {len(mappings)} mappings at {len(grid)} lengths")
    by_state = curves(mappings, gate_set, start_states, seed, grid, backend, sim, readout)
    curve = {key: np.mean([by_state[bit][key] for bit in start_states], axis=0) for key in mappings}

    # Each qubit's rates from the exact errors, and from errors with shot noise, trials times
    def draw(error):
        # error as a run of this many shots would measure it
        return rng.binomial(shots, min(max(error, 0.0), 1.0)) / shots

    exact_fits = fits_from(errors)
    noisy_fits = [fits_from(errors, draw) for _ in range(trials)]

    # The model's break-even for each placement from each of those, next to the right answer
    at = grid.index(code_length)   # where the curves have the code's own error, which gives its fixed cost
    rows = []
    for (code, mapping), (readout_on, chain) in info.items():
        truth = crossing(grid, curve[OPTIONS[0], (readout_on,)] - curve[code, mapping])
        found = predict_break_even(exact_fits, code, chain, readout_on, float(curve[code, mapping][at]), code_length)
        noisy = []
        for fits in noisy_fits:
            measured = np.mean([draw(by_state[bit][code, mapping][at]) for bit in start_states])
            point, _ = predict_break_even(fits, code, chain, readout_on, float(measured), code_length)
            noisy.append(np.inf if point is None else point)
        rows.append(dict(calibration_file=os.path.basename(path), code=code, mapping=mapping, read_out_on=readout_on,
                         chain=chain, truth=truth, exact=found[0], cost=found[1],
                         noisy=float(np.percentile(noisy, 50, method="nearest")),
                         low=float(np.percentile(noisy, 10, method="nearest")),
                         high=float(np.percentile(noisy, 90, method="nearest"))))
    return rows


def ratio_ok(predicted, truth, within):
    # Whether a predicted break-even is within a factor (1 + within) of the true one; both "not by the end" counts too
    if truth is None or truth == np.inf:
        return predicted is None or predicted == np.inf or predicted > BREAK_EVEN_GRID[-1]
    if predicted is None or predicted == np.inf:
        return False
    return truth / (1 + within) <= predicted <= truth * (1 + within)


def by_400(point):
    # Whether a break-even is by 400 gates, the longest length every daily run has
    return point is not None and point <= 400


def share(values):
    # How many of some True/False values are True, e.g. "85%"
    return f"{np.mean(values):.0%}"


def summary_rows(rows):
    # For each calibration and code: how many placements, how many break even by 1000 on the simulator, and how often
    # the model (exact, then noisy) is within 20% and within 50% of the simulator's break-even, and agrees on whether
    # the code breaks even by 400 gates
    out = []
    for name in sorted({row["calibration_file"] for row in rows}):
        for code in CODES:
            mine = [row for row in rows if row["calibration_file"] == name and row["code"] == code]
            if not mine:
                continue
            crosses = [row for row in mine if row["truth"] is not None]
            cells = [name, short_name(code), len(mine), len(crosses)]
            for key in ("exact", "noisy"):
                cells += [share([ratio_ok(row[key], row["truth"], 0.2) for row in mine]),
                          share([ratio_ok(row[key], row["truth"], 0.5) for row in mine]),
                          share([by_400(row[key]) == by_400(row["truth"]) for row in mine])]
            out.append(cells)
    return out


# ==== 3. Writing the results ==========================================================================================
# The CSV file of every placement, and the report: how often the model is right, and the placements it misses most

def text(value):
    # A break-even in the CSV file: blank if none by 1000 gates on the simulator, "inf" if none in a noisy draw
    return "" if value is None else "inf" if value == np.inf else round(float(value), 1)


def gates_text(value):
    # A break-even in the report
    return "never" if value is None or value == np.inf else f"{value:.0f}"


def csv_row(row):
    # One placement (a row from check) as a line of the CSV file, in COLUMNS' order
    return [row["calibration_file"], row["code"], *row["mapping"], row["read_out_on"], " ".join(map(str, row["chain"])),
            text(row["truth"]), text(row["exact"]), text(row["noisy"]), text(row["low"]), text(row["high"]),
            round(row["cost"], 5)]


def report(rows, machine, shots, trials):
    # The report as Markdown: how often the model finds the simulator's break-even, for each calibration and code
    # (summary_rows), then the ten placements it is furthest off on
    lines = [f"# The probe checked on the calibration data simulator ({machine})", "",
             "Each code placement's break-even on the simulator (from its full error curves) against the probe "
             "model's (probe_model.py): from the exact probe errors, and with shot noise for "
             f"{shots} shots ({trials} draws; the median). 'Within 20%' counts a placement the simulator says "
             "never breaks even by 1000 gates as right if the model says so too. 'By 400' is whether both agree the "
             "code breaks even by 400 gates.", ""]
    lines += md_table(["calibration", "code", "placements", "break even by 1000", "exact: within 20%", "within 50%",
                       "by 400 agrees", "noisy: within 20%", "within 50%", "by 400 agrees"],
                      summary_rows(rows), "<<>>>>>>>>") + [""]
    worst = sorted((row for row in rows if row["truth"] is not None and row["exact"] is not None),
                   key=lambda row: -abs(np.log(max(row["exact"], 1) / max(row["truth"], 1))))[:10]
    if worst:
        table = [[row["calibration_file"][:30], short_name(row["code"]), mapping_text(row["mapping"]),
                  gates_text(row["truth"]), gates_text(row["exact"]),
                  f"{gates_text(row['noisy'])} ({gates_text(row['low'])} to {gates_text(row['high'])})"]
                 for row in worst]
        lines += ["The ten placements the exact model misses most:", ""]
        lines += md_table(["calibration", "code", "mapping", "simulator", "model (exact)", "model (noisy, 10-90%)"],
                          table, "<<<>>>") + [""]
    return "\n".join(lines) + "\n"


# ==== Start to finish =================================================================================================
# run() does parts 1 and 2 for each calibration in turn, then part 3 for all of them together

def run(machine="ibm_fez", files=None, gate_set="y", seed=3, start_states=(0, 1), lines=40, shots=1000, trials=20,
        code_length=50, report_dir=REPORT_DIR, csv_dir=CSV_DIR):
    # Checks the probe on each calibration in files (paths; None = every saved calibration of machine, as
    # panel_analysis.py finds them), and writes the report and the CSV file
    files = files or [path for _, path in calibration_files(machine, "")]
    if not files:
        print(f"No saved calibrations of {machine} (run calibration_snapshot.py first)")
        return

    # 1 and 2. Each calibration's placements, the probe's break-evens and the right ones
    rng = np.random.default_rng(seed)
    rows = []
    for path in files:
        rows += check(path, machine, gate_set, seed, tuple(start_states), lines, shots, trials, code_length, rng)

    # 3. The CSV file and the report
    name = f"probe_check_{machine}_{gate_set}"
    write_csv(os.path.join(csv_dir, f"{name}.csv"), COLUMNS, [csv_row(row) for row in rows])
    text_out = report(rows, machine, shots, trials)
    write_text(os.path.join(report_dir, f"{name}.md"), text_out)
    print(text_out)


if __name__ == "__main__":
    # ---- Settings ----
    MACHINE = "ibm_kingston"   # whose saved calibrations to use: "ibm_fez" or "ibm_kingston" (one at a time)
    FILES = None          # None = every saved calibration of MACHINE; or a list of paths to calibration CSV files
    LINES = 40            # sets of 3 connected qubits per calibration, picked at random (6 placements each, both codes)
    SHOTS = 1000          # shots per circuit for the noisy check, as in the daily runs
    TRIALS = 20           # shot-noise draws per placement

    run(MACHINE, FILES, lines=LINES, shots=SHOTS, trials=TRIALS)
