# mapping_panel_hardware.py
# One fixed panel of mappings, run on a real IBM machine (ibm_fez by default) again and again on different days, to
# answer what one job can't: how well does the machine's own calibration, taken just before a run, predict which
# mappings do well? How much does each mapping change from day to day? Does the noise model that ships with Qiskit
# (FakeFez's numbers, from February 2025) still predict anything? And do Qiskit's own choice of qubits, and the
# choice of using a code or not, hold up on the machine?
#
# The panel is picked the first time the script runs. Every mapping (no correction on each qubit, the bit-flip and
# phase-flip Toffoli codes on each placement) is ranked by the error the noise simulator predicts for it from that
# day's calibration, as in mapping_hardware.py, and PER_OPTION mappings of each option are taken spread evenly from the
# best to the worst. Not only the two ends: mapping_hardware.py's first job showed that the ends of a ranking are where
# a calibration's mistakes collect (qubits whose numbers were off by the time the job ran), and a correlation needs the
# middle too. The spread skips the very top, so TOP_PER_OPTION of each option's best-predicted mappings are added as
# well, labelled "top 1", "top 2"..., to test whether the calibration's own first choices hold up; leave them out
# (by their label) when correlating over the spread alone. Each option also runs on the qubits Qiskit picks for it that
# day (see qiskit_picks), and with HEAD_TO_HEAD, no correction runs on the qubit each code placement is read out on, so
# the code can be compared with no correction on the very same qubit.
#
# Every run after that:
#   - saves the machine's calibration just before submitting (calibration_snapshot.py), and predicts every circuit's
#     error from it and from the noise model as it ships
#   - adds each option on the qubits Qiskit picks today, if they aren't in the panel already
#   - leaves out any panel mapping the machine can't run today (a qubit or connection out of service)
#   - submits everything as one job, keeps the job's plan, its circuits (QPY) and its results in a folder of its own
#     under panel_runs/, writes a short report and plot for that run, and rebuilds the panel's all_runs.csv
#
# Each run's report covers that run alone. Comparing runs (how quickly a calibration stops predicting, and how much of
# the spread comes from the mapping, the code and the day) needs several of them, and all_runs.csv has them all.
#
# The file is in three parts, each under a banner: 1. running the experiment (pick_panel, todays_runs, new_job,
# collect), 2. working out the results (analyze), 3. writing the results (the CSV files, the report and the plot).
# run(), at the bottom, does them in order.
import json
import os
from datetime import datetime, timezone

import numpy as np
from qiskit import qpy
from qiskit.transpiler import PassManager
from qiskit.transpiler.passes import VF2PostLayout
from scipy.stats import spearmanr

# The code the mapping scripts share (importing it also puts the folders of src/ the imports below come from on the
# import path), mapping_pay_off.py's ranking, mapping_hardware.py's calibrated simulator and job files, and
# mapping_sweep_hardware.py's check that the machine can run a circuit today
from mapping_common import (CODES, HERE, OPTION_COLORS, OPTIONS, check_test, log_axis, log_limits, mapping_cells,
                            mapping_circuits, mapping_text, md_table, measured_qubit, noise_simulator, placed, run_batch,
                            save_report, short_name, states_text, test_versions)
from mapping_pay_off import average_states, ranked
from mapping_hardware import (billed_seconds, calibrated_simulator, gates_text, load_plan, load_results, predict_all,
                              read_calibration, read_results, save_plan, split_spread, usable, wait_for)
from mapping_sweep_hardware import runs_on
from calibration_snapshot import CALIBRATION_DIR, save_calibration
from fez_common import DEFAULT_DATA_QUBITS, physical_qubits, working_target
from hardware_common import circuit_stats, get_backend, submit
from output_tools import INK, MUTED, print_table_header, pyplot, read_csv, save_plot, style, write_csv, write_text

PANEL_ROOT = os.path.join(HERE, "panel_runs")
# Qiskit's own limits on VF2PostLayout's search at its default optimization level (2)
VF2_LIMITS = dict(call_limit=50_000, max_trials=2_500)
# About how much QPU time IBM charges per shot, from the two mapping jobs (26 s for 88,000 shots, 22 s for 72,000)
SECONDS_PER_SHOT = 0.0003
QISKIT_TODAY = "Qiskit's pick today"
BOOTSTRAP_DRAWS = 2000
RESULT_COLUMNS = ["submitted", "job_id", "backend", "calibration_file", "calibration_age_hours", "option", "q0", "q1",
                  "q2", "why", "start", "qubits_used", "measured_on", "shots", "ones", "p1", "exact_p1",
                  "measured_error", "measured_error_sd", "predicted_error", "model_error", "gates", "two_qubit_gates",
                  "depth", "duration_us"]
PANEL_COLUMNS = ["option", "q0", "q1", "q2", "why", "predicted_error_when_picked"]


# ==== 1. Running the experiment =======================================================================================
# Picking the panel, Qiskit's own picks, today's circuits and their predicted errors, and the job on the machine

# ---- The machine, and the simulators ----

def model_backend(machine_name):
    # qiskit-ibm-runtime's copy of the machine, with the noise numbers it ships with (FakeFez for ibm_fez, FakeKingston
    # for ibm_kingston). A new one each time, since calibrated_simulator changes the one it is given
    name = machine_name if machine_name.startswith("fake_") else "fake_" + machine_name.removeprefix("ibm_")
    return get_backend(name, None)[0]


def todays_simulator(machine, calibration_dir):
    # Saves the machine's calibration now (calibration_snapshot.py), then builds the noise simulator with its numbers,
    # as mapping_hardware.py does from a downloaded file. Returns the calibration file's path, when it was taken, the
    # usable qubits, and the calibrated backend, its simulator and readout errors
    path = save_calibration(machine, calibration_dir)
    numbers, cz, lengths, taken = read_calibration(path)
    qubits, edges = usable(numbers, cz, machine)
    left_out = sorted(set(range(len(numbers))) - qubits)
    print(f"Usable today: {len(qubits)} qubits and {len(edges)} connections. Left out (numbers missing, or not offered "
          f"by {machine.name}): {left_out or 'none'}")
    backend, sim, readout = calibrated_simulator(numbers, cz, lengths, qubits, edges, model_backend(machine.name))
    return path, taken, qubits, backend, sim, readout


# ---- Qiskit's own picks ----

def qiskit_picks(machine, versions, backend, seed, qubits):
    # For each option, the mapping Qiskit's own noise-aware layout moves its circuit to on the machine today:
    # VF2PostLayout, the pass Qiskit's transpiler runs after routing at optimization levels 1 to 3, which scores every
    # placement of a routed circuit's qubits by the gate and readout errors the machine lists, and moves it to the
    # best. It starts from each circuit on the Fez default qubits (fez_common.py's DEFAULT_DATA_QUBITS) with every test
    # gate in it, and if it finds nothing better the circuit stays there, as in Qiskit. Its pick is turned back into a
    # mapping (where q_0, q_1, q_2 start). Returns {option: mapping}, leaving out a pick that uses a qubit today's
    # calibration has no numbers for
    target = working_target(machine)
    _, plain, encoded = versions[min(versions)]
    picks = {}
    for option in OPTIONS:
        start = tuple(DEFAULT_DATA_QUBITS) if option in CODES else (DEFAULT_DATA_QUBITS[0],)
        circuit = placed([option], start, plain, encoded, backend, seed)[option]
        manager = PassManager([VF2PostLayout(target=target, seed=seed, strict_direction=False, **VF2_LIMITS)])
        manager.run(circuit)
        post = manager.property_set["post_layout"]
        mapping = start if post is None else tuple(post[circuit.qubits[q]] for q in start)
        if set(mapping) <= qubits:
            picks[option] = mapping
        else:
            print(f"Note: Qiskit picks {mapping_text(mapping)} for {option}, which uses a qubit today's calibration has "
                  "no numbers for, so it doesn't run")
    return picks


def with_head_to_head(chosen, versions, backend, seed):
    # chosen ({(option, mapping): [why]}) with, for each code mapping in it, no correction on the Fez qubit that mapping
    # is read out on, so the code can be compared with no correction on the very same qubit
    _, plain, encoded = versions[min(versions)]
    for (option, mapping), _ in list(chosen.items()):
        if option in CODES:
            qubit = measured_qubit(placed([option], mapping, plain, encoded, backend, seed)[option])
            chosen.setdefault((OPTIONS[0], (qubit,)), []).append(
                f"same qubit as {short_name(option)} {mapping_text(mapping)}")
    return chosen


# ---- Picking the panel ----

def spread_evenly(ranking, count):
    # count entries of ranking (lowest error first) spread evenly over it: the middle of each of count equal slices, so
    # the panel covers the whole range without taking the very ends
    if count >= len(ranking):
        return list(ranking)
    return [ranking[int((i + 0.5) * len(ranking) / count)] for i in range(count)]


def pick_panel(machine, settings, versions, backend, sim, readout, qubits, taken):
    # The panel, picked from today's calibration: every mapping's predicted error, then PER_OPTION of each option spread
    # evenly over its ranking, its TOP_PER_OPTION lowest predicted, each option on Qiskit's pick today, and the
    # head-to-head runs. Returns the panel as it
    # is saved: the settings, and [{option, mapping, why, predicted}], predicted being the error today's calibration
    # predicts (averaged over the starting states; None for a mapping outside the ranking)
    print(f"\nPicking the panel: predicting every mapping's error at {settings['num_gates']} gates from today's "
          "calibration (this takes a few minutes):")
    by_state, _ = predict_all(settings["gate_set"], settings["num_gates"], settings["seed"],
                              tuple(settings["start_states"]), backend, sim, readout, qubits)
    errors = average_states(by_state)
    ranking = ranked(errors)
    chosen = {}
    for option in OPTIONS:
        count = settings["per_option"]
        for place, (mapping, _) in enumerate(spread_evenly(ranking[option], count), 1):
            chosen.setdefault((option, mapping), []).append(f"spread {place} of {count}")
        for place, (mapping, _) in enumerate(ranking[option][:settings["top_per_option"]], 1):
            chosen.setdefault((option, mapping), []).append(f"top {place}")
    day = taken.strftime("%Y-%m-%d")
    for option, mapping in qiskit_picks(machine, versions, backend, settings["seed"], qubits).items():
        chosen.setdefault((option, mapping), []).append(f"Qiskit's pick on {day}")
    if settings["head_to_head"]:
        chosen = with_head_to_head(chosen, versions, backend, settings["seed"])
    mappings = [dict(option=option, mapping=list(mapping), why=why, predicted=errors[option].get(mapping))
                for (option, mapping), why in chosen.items()]
    return dict(settings, picked=datetime.now(timezone.utc).isoformat(timespec="seconds"), mappings=mappings)


def load_panel(path, settings):
    # The panel saved earlier. Its test circuit must be this run's: the same starting states and transpiler seed (the
    # gate set and number of gates are in its folder's name). The other settings only matter when a panel is picked
    with open(path) as f:
        panel = json.load(f)
    for key in ("start_states", "seed"):
        if panel[key] != settings[key]:
            raise ValueError(f"the panel in {path} was picked with {key} = {panel[key]}, not {settings[key]}: change it "
                             "back, or set NEW_PANEL = True to pick a new panel")
    for key in ("per_option", "top_per_option", "head_to_head"):
        if panel.get(key, 0) != settings[key]:   # (a panel picked before TOP_PER_OPTION existed took none)
            print(f"Note: the panel was picked with {key.upper()} = {panel.get(key, 0)}; the setting only changes a "
                  "new panel")
    return panel


# ---- Today's runs ----

def todays_mappings(panel, picks, versions, backend, seed, head_to_head):
    # Every mapping to run today, {(option, mapping): [why]}: the panel's, and each option on Qiskit's pick today (with
    # its head-to-head run, if it isn't in the panel already)
    chosen = {(entry["option"], tuple(entry["mapping"])): list(entry["why"]) for entry in panel["mappings"]}
    extra = {}
    for option, mapping in picks.items():
        if (option, mapping) in chosen:
            chosen[option, mapping].append(QISKIT_TODAY)
        else:
            extra[option, mapping] = [QISKIT_TODAY]
    if head_to_head:
        extra = with_head_to_head(extra, versions, backend, seed)
    for key, why in extra.items():
        chosen.setdefault(key, []).extend(why)
    return chosen


def todays_runs(chosen, gate_set, num_gates, seed, start_states, backend, machine, qubits):
    # One run per mapping and starting state, in the order they go in the job: its circuit, transpiled for the machine
    # as in mapping_sweep.py (on the calibrated backend, so the machine runs the very circuit whose error is predicted),
    # and what's needed to read its result. A mapping goes only if every one of its circuits runs on qubits and
    # connections the machine offers today and today's calibration has numbers for. Returns (runs, the mappings left
    # out, [(option, mapping)])
    grouped = {}
    for option, mapping, bit, exact_p1, circuit in mapping_circuits(chosen, gate_set, num_gates, seed, start_states,
                                                                   backend):
        grouped.setdefault((option, mapping), []).append((bit, exact_p1, circuit))
    runs, left_out = [], []
    for (option, mapping), circuits in grouped.items():
        if not all(runs_on(machine, circuit) and set(physical_qubits(circuit)[0]) <= qubits
                   for _, _, circuit in circuits):
            left_out.append((option, mapping))
            continue
        for bit, exact_p1, circuit in circuits:
            used, measured_on = physical_qubits(circuit)
            runs.append(dict(option=option, mapping=list(mapping), why=chosen[option, mapping], start=bit,
                             exact_p1=float(exact_p1), register="out" if option in CODES else "meas", qubits_used=used,
                             measured_on=measured_on, **circuit_stats(circuit, backend.target), circuit=circuit))
    return runs, left_out


def predict(runs, sim, readout, key):
    # Each run's exact error on a noise simulator (no shots), saved in the run under key
    rows = run_batch([(dict(exact_p1=run["exact_p1"]), run["circuit"]) for run in runs], sim, readout)
    for run, row in zip(runs, rows):
        run[key] = row["error"]


# ---- The files that keep track of the panel and its runs ----

def panel_paths(backend_name, gate_set, num_gates, root=PANEL_ROOT):
    # Where a panel's files go: its folder, named after the machine, the gate set and the number of gates, with the
    # panel (JSON, and a CSV to read), every run's results together, and a folder of runs
    folder = os.path.join(root, f"{backend_name}_{gate_set}_{num_gates}")
    return dict(folder=folder, panel=os.path.join(folder, "panel.json"), table=os.path.join(folder, "panel.csv"),
                all_runs=os.path.join(folder, "all_runs.csv"), runs=os.path.join(folder, "runs"))


def run_paths(paths, stamp):
    # Where one run's files go: a folder named after when its job was submitted
    folder = os.path.join(paths["runs"], stamp)
    return {key: os.path.join(folder, name) for key, name in (
        ("job", "job.json"), ("results", "results.csv"), ("circuits", "circuits.qpy"), ("report", "report.md"),
        ("image", "plot.png"))} | dict(folder=folder)


def last_run(paths):
    # The run submitted last: (its paths, plan, runs, whether its results were saved too)
    stamps = sorted(os.listdir(paths["runs"])) if os.path.isdir(paths["runs"]) else []
    if not stamps:
        raise FileNotFoundError(f"no runs in {paths['runs']}: this script hasn't submitted a job for this panel yet")
    rpaths = run_paths(paths, stamps[-1])
    plan, runs = load_plan(rpaths["job"])
    return rpaths, plan, runs, load_results(rpaths["results"], plan, runs)


def save_circuits(path, runs):
    # The circuits that ran, in the job's order, so their errors can be predicted again later from another day's
    # calibration (qiskit.qpy.load reads them back)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        qpy.dump([run["circuit"] for run in runs], f)
    print(f"Wrote {path}")


# ---- Submitting the job, and collecting its results ----

def new_job(settings, shots, backend_name, account, new_panel, use_qiskit, paths, calibration_dir):
    # Saves today's calibration, picks the panel if there is none yet (or new_panel), builds today's runs and predicts
    # their errors, then submits them to the machine as one job. Returns (plan, runs, job, service, the run's paths),
    # with service None on a fake backend
    print(f"Connecting to {backend_name}...")
    machine, service = get_backend(backend_name, account)
    path, taken, qubits, backend, sim, readout = todays_simulator(machine, calibration_dir)
    gate_set, num_gates, seed = settings["gate_set"], settings["num_gates"], settings["seed"]
    start_states = tuple(settings["start_states"])
    versions = test_versions(gate_set, num_gates, seed, start_states)

    if new_panel or not os.path.exists(paths["panel"]):
        if os.path.exists(paths["panel"]):
            kept = paths["panel"].replace(".json", f"_until_{taken:%Y-%m-%d}.json")
            os.replace(paths["panel"], kept)
            print(f"Kept the earlier panel as {os.path.basename(kept)}")
        panel = pick_panel(machine, settings, versions, backend, sim, readout, qubits, taken)
        write_text(paths["panel"], json.dumps(panel, indent=1))
        write_csv(paths["table"], PANEL_COLUMNS, panel_rows(panel))
    else:
        panel = load_panel(paths["panel"], settings)
        print(f"The panel: {len(panel['mappings'])} mappings, picked {panel['picked']}")

    picks = qiskit_picks(machine, versions, backend, seed, qubits) if use_qiskit else {}
    chosen = todays_mappings(panel, picks, versions, backend, seed, settings["head_to_head"])
    runs, left_out = todays_runs(chosen, gate_set, num_gates, seed, start_states, backend, machine, qubits)
    print(f"\nPredicting each circuit's error from today's calibration, and from {model_backend(machine.name).name}'s "
          "noise numbers as they ship")
    predict(runs, sim, readout, "predicted")
    predict(runs, *noise_simulator(model_backend(machine.name)), "model")
    print_plan(runs, shots, machine, left_out)

    print(f"\nSubmitting {len(runs)} circuits x {shots} shots to {machine.name}"
          + (" (a fake backend, so it runs on this computer and uses no QPU time)" if service is None else ""))
    job = submit(runs, machine, shots)
    submitted = datetime.now(timezone.utc)
    stamp = submitted.strftime("%Y-%m-%dT%H_%M_%SZ")
    plan = dict(settings, job_id=job.job_id(), backend=machine.name,
                submitted=submitted.isoformat(timespec="seconds"), shots=shots,
                calibration_file=os.path.basename(path), calibration_taken=taken.isoformat(timespec="seconds"),
                calibration_age_hours=round((submitted - taken).total_seconds() / 3600, 2),
                panel_picked=panel["picked"], qiskit_picks={option: list(mapping) for option, mapping in picks.items()},
                left_out=[[option, list(mapping)] for option, mapping in left_out])
    print(f"Submitted job {plan['job_id']} at {plan['submitted']}")
    rpaths = run_paths(paths, stamp)
    save_plan(rpaths["job"], plan, runs)
    save_circuits(rpaths["circuits"], runs)
    return plan, runs, job, service, rpaths


def collect(job, plan, runs, service, rpaths):
    # Waits for the job, reads its results into runs and saves them, and records the QPU time IBM charged for it.
    # False if there are no results
    result = wait_for(job)
    if result is None:
        return False
    read_results(runs, result)
    write_csv(rpaths["results"], RESULT_COLUMNS, result_rows(plan, runs))
    if service is not None:
        plan["qpu_seconds_used"] = used = billed_seconds(job)
        print(f"IBM charged {used:.1f} s of QPU time for the job" if used else
              "IBM hasn't reported the job's QPU time yet (see the Workloads page on IBM Quantum)")
    save_plan(rpaths["job"], plan, runs)
    return True


# ==== 2. Working out the results ======================================================================================
# This run alone: how well each prediction puts the mappings in the machine's order, the codes against no correction on
# the same qubit, and where Qiskit's picks landed

def per_mapping(runs):
    # The runs averaged over the starting states, {(option, mapping): ...}: the error today's calibration predicts,
    # the shipped model's, the machine's with its standard deviation from shot noise, why it ran, and its readout qubit
    grouped = {}
    for run in runs:
        grouped.setdefault((run["option"], tuple(run["mapping"])), []).append(run)
    return {key: dict(predicted=float(np.mean([run["predicted"] for run in mine])),
                      model=float(np.mean([run["model"] for run in mine])),
                      measured=float(np.mean([run["error"] for run in mine])),
                      sd=float(np.sqrt(sum(run["error_sd"] ** 2 for run in mine)) / len(mine)),
                      why=mine[0]["why"], measured_on=mine[0]["measured_on"])
            for key, mine in grouped.items()}


def rank_correlation(predicted, measured, seed=3):
    # How alike two orders of the same mappings are (Spearman: 1 = the same order, 0 = unrelated), with a 95% range
    # from resampling the mappings (a bootstrap): (rho, low, high), or None with fewer than 4 mappings
    predicted, measured = np.asarray(predicted), np.asarray(measured)
    if len(predicted) < 4 or len(set(predicted)) < 2 or len(set(measured)) < 2:
        return None
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        pick = rng.integers(0, len(predicted), len(predicted))
        if len(set(predicted[pick])) > 1 and len(set(measured[pick])) > 1:   # (a resample with all values equal has
            draws.append(spearmanr(predicted[pick], measured[pick]).statistic)   # no order to compare)
    low, high = np.percentile(draws, [2.5, 97.5])
    return float(spearmanr(predicted, measured).statistic), float(low), float(high)


def correlations(summary):
    # rank_correlation of the machine's errors with each prediction (today's calibration, and the shipped model), over
    # every mapping and over each option's: {(prediction, "all" or option): (rho, low, high) or None}
    groups = {"all": list(summary)} | {option: [key for key in summary if key[0] == option] for option in OPTIONS}
    return {(value, name): rank_correlation([summary[key][value] for key in keys],
                                            [summary[key]["measured"] for key in keys])
            for value in ("predicted", "model") for name, keys in groups.items()}


def same_qubit_pairs(summary):
    # Each code mapping next to no correction on the Fez qubit it was read out on, when that ran too, with how much the
    # code lowered the error (no correction minus the code; below 0 it raised it), predicted and measured
    pairs = []
    for key, entry in summary.items():
        plain_key = (OPTIONS[0], (entry["measured_on"],))
        if key[0] in CODES and plain_key in summary:
            plain = summary[plain_key]
            pairs.append(dict(code=key[0], code_key=key, plain_key=plain_key, qubit=entry["measured_on"],
                              predicted=plain["predicted"] - entry["predicted"],
                              model=plain["model"] - entry["model"], measured=plain["measured"] - entry["measured"],
                              sd=float(np.hypot(plain["sd"], entry["sd"]))))
    return pairs


def place_among(summary, option, key):
    # Where a mapping's measured error comes among its option's mappings that ran: (place, how many), 1 = lowest
    measured = sorted(entry["measured"] for (name, _), entry in summary.items() if name == option)
    return measured.index(summary[key]["measured"]) + 1, len(measured)


def choices(summary):
    # For each option, the mapping Qiskit picked today and the one today's calibration predicts lowest among those that
    # ran, with where each landed on the machine, next to the lowest error measured: {option: {...}}
    out = {}
    for option in OPTIONS:
        mine = {key: entry for key, entry in summary.items() if key[0] == option}
        if not mine:
            continue
        qiskit = next((key for key, entry in mine.items() if QISKIT_TODAY in entry["why"]), None)
        predicted_best = min(mine, key=lambda key: mine[key]["predicted"])
        out[option] = dict(qiskit=qiskit, predicted_best=predicted_best,
                           lowest=min(entry["measured"] for entry in mine.values()),
                           qiskit_place=place_among(summary, option, qiskit) if qiskit else None,
                           predicted_place=place_among(summary, option, predicted_best))
    return out


def analyze(plan, runs):
    # Everything the report and the plot show, as one dict
    summary = per_mapping(runs)
    pairs = same_qubit_pairs(summary)
    shares = {}
    for code in CODES:
        mine = [pair for pair in pairs if pair["code"] == code]
        if len(mine) >= 2:
            shares[code] = {value: split_spread(summary, mine, value) for value in ("predicted", "measured")}
    return dict(summary=summary, rho=correlations(summary), pairs=pairs, shares=shares, choices=choices(summary),
                typical_sd=float(np.median([entry["sd"] for entry in summary.values()])), circuits=len(runs))


# ==== 3. Writing the results ==========================================================================================
# The CSV files, the printed plan, the report and the plot

# ---- The CSV files, and printing ----

def panel_rows(panel):
    # The panel as a CSV file to read: one row per mapping, with why it is in the panel
    return [[entry["option"], *mapping_cells(entry["mapping"]), "; ".join(entry["why"]),
             "" if entry["predicted"] is None else round(entry["predicted"], 6)] for entry in panel["mappings"]]


def result_rows(plan, runs):
    # The run's results CSV file: a row per circuit, with what the machine measured and each prediction
    return [[plan["submitted"], plan["job_id"], plan["backend"], plan["calibration_file"], plan["calibration_age_hours"],
             run["option"], *mapping_cells(run["mapping"]), "; ".join(run["why"]), run["start"],
             " ".join(map(str, run["qubits_used"])), run["measured_on"], run["shots"], run["ones"], round(run["p1"], 6),
             round(run["exact_p1"], 6), round(run["error"], 6), round(run["error_sd"], 6), round(run["predicted"], 6),
             round(run["model"], 6), run["gates"], run["two_qubit_gates"], run["depth"], run.get("duration_us", "")]
            for run in runs]


def write_all_runs(paths):
    # Every run's results in one CSV file, oldest first: the data the analysis across runs works from
    rows = []
    for stamp in sorted(os.listdir(paths["runs"])):
        results = run_paths(paths, stamp)["results"]
        if os.path.exists(results):
            rows += [[row[column] for column in RESULT_COLUMNS] for row in read_csv(results)]
    write_csv(paths["all_runs"], RESULT_COLUMNS, rows)


def print_plan(runs, shots, machine, left_out):
    # The circuits about to be submitted: each mapping, the Fez qubits it uses, its predicted errors and why it runs.
    # Then the mappings left out today, and about how much QPU time the job will take
    print(f"\n{len(runs)} circuits to run on {machine.name}, {shots} shots each (errors averaged over the starting "
          "states):")
    print_table_header(f"  {'option':<22}{'mapping':<18}{'read out on':>12}{'calibration':>13}{'model':>9}   why it runs")
    seen = set()
    for run in runs:
        key = (run["option"], tuple(run["mapping"]))
        if key in seen:
            continue
        seen.add(key)
        mine = [other for other in runs if (other["option"], tuple(other["mapping"])) == key]
        print(f"  {run['option']:<22}{mapping_text(run['mapping']):<18}{run['measured_on']:>12}"
              f"{np.mean([r['predicted'] for r in mine]):>13.4f}{np.mean([r['model'] for r in mine]):>9.4f}   "
              f"{'; '.join(run['why'])}")
    if left_out:
        print("Left out today (a qubit or connection the machine doesn't offer, or the calibration has no numbers for): "
              + ", ".join(f"{short_name(option)} {mapping_text(mapping)}" for option, mapping in left_out))
    seconds = 2 + len(runs) * shots * SECONDS_PER_SHOT
    print(f"About {seconds:.0f} s of QPU time ({len(runs)} x {shots} shots at about {SECONDS_PER_SHOT * 1000:.1f} ms "
          "a shot, as the two mapping jobs were charged)")


# ---- The report ----

def rho_text(rho):
    # A rank correlation with its 95% range, e.g. "0.62 (0.35 to 0.80)"
    return "- (too few mappings)" if rho is None else f"{rho[0]:.2f} ({rho[1]:.2f} to {rho[2]:.2f})"


def place_text(place):
    # Where a mapping's measured error came among its option's, e.g. "3rd lowest of 13"
    number, count = place
    suffix = "th" if 10 <= number % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
    return f"{number}{suffix} lowest of {count}"


def intro_section(plan, analysis, image_path):
    # The title, what ran, and the plot
    model = "Fake" + plan["backend"].removeprefix("ibm_").removeprefix("fake_").capitalize()
    lines = [f"# Panel run on {plan['backend']}, {plan['submitted'][:10]}: "
             f"{gates_text(plan['gate_set'], plan['num_gates'])}", "",
             f"Job `{plan['job_id']}`, submitted {plan['submitted']} (UTC): {analysis['circuits']} circuits of "
             f"{plan['shots']} shots, every mapping starting once in each of {states_text(plan['start_states'])}. The "
             f"panel was picked {plan['panel_picked']}. Each circuit's error is predicted two ways: from the "
             f"calibration saved just before the job (`{plan['calibration_file']}`, {plan['calibration_age_hours']:.1f} "
             f"hours before it was submitted), and from the noise model as it ships ({model}'s numbers).", "",
             f"An error is the chance of reading the wrong answer, averaged over the starting states. With "
             f"{plan['shots']} shots, the machine's errors have shot noise of about ±{analysis['typical_sd']:.3f} (one "
             "standard deviation).", "", f"![predicted vs measured]({image_path})", ""]
    if plan["left_out"]:
        lines += ["Left out today, because the machine doesn't offer a qubit or connection they use, or the calibration "
                  "has no numbers for one: " + ", ".join(f"{short_name(option)} {mapping_text(mapping)}"
                                                        for option, mapping in plan["left_out"]) + ".", ""]
    return lines


def prediction_section(analysis):
    # How well each prediction put the mappings in the machine's order
    rho = analysis["rho"]
    rows = [[name if name == "all" else short_name(name),
             len([key for key in analysis["summary"] if name == "all" or key[0] == name]),
             rho_text(rho["predicted", name]), rho_text(rho["model", name])] for name in ("all", *OPTIONS)]
    return (["## Do the predictions put the mappings in the machine's order?", "",
             "Rank correlation between each prediction and the machine's errors (1 = the same order, 0 = unrelated), "
             "with a 95% range from resampling the mappings. A range that includes 0 means this run alone can't tell "
             "the prediction from guessing.", ""]
            + md_table(["mappings", "how many", "today's calibration", "the shipped model"], rows, "<>>>") + [""])


def code_section(analysis):
    # The codes against no correction on the same qubit
    pairs = analysis["pairs"]
    if not pairs:
        return []
    lines = ["## The codes against no correction on the same qubit", "",
             "Each code mapping next to no correction on the qubit it was read out on. The code lowered the error when "
             "the difference (no correction minus the code) is above 0.", ""]
    for code in CODES:
        mine = [pair for pair in pairs if pair["code"] == code]
        if mine:
            lines.append(f"- {short_name(code)}: lower than no correction on {sum(p['measured'] > 0 for p in mine)} of "
                         f"{len(mine)} on the machine ({sum(p['measured'] > 2 * p['sd'] for p in mine)} by more than two "
                         f"standard deviations), predicted on {sum(p['predicted'] > 0 for p in mine)} of {len(mine)} by "
                         f"today's calibration and {sum(p['model'] > 0 for p in mine)} of {len(mine)} by the model")
    if analysis["shares"]:
        rows = [[f"{short_name(code)}: {label}", f"{shares['predicted'][part]:.0%}", f"{shares['measured'][part]:.0%}"]
                for code, shares in analysis["shares"].items()
                for part, label in (("placement", "which placement"), ("option", "code or no correction"),
                                    ("rest", "the rest"))]
        lines += (["", "The spread of these errors split as in mapping_sweep.py: which placement, whether it uses the "
                       "code, and the rest (the code's benefit changing from placement to placement).", ""]
                  + md_table(["part of the spread", "today's calibration", "machine"], rows, "<>>"))
    return lines + [""]


def choices_section(analysis):
    # Where Qiskit's pick and the calibration's own lowest landed on the machine
    rows = []
    for option, choice in analysis["choices"].items():
        summary = analysis["summary"]
        qiskit = choice["qiskit"]
        rows.append([short_name(option),
                     f"{mapping_text(qiskit[1])}: {summary[qiskit]['measured']:.4f}, "
                     f"{place_text(choice['qiskit_place'])}" if qiskit else "-",
                     f"{mapping_text(choice['predicted_best'][1])}: {summary[choice['predicted_best']]['measured']:.4f}, "
                     f"{place_text(choice['predicted_place'])}", f"{choice['lowest']:.4f}"])
    return (["## Qiskit's pick, and the calibration's", "",
             "For each option: the mapping Qiskit's noise-aware layout (VF2PostLayout) picked today, and the one "
             "today's calibration predicts lowest among those that ran, with the error each measured and where it "
             "came among the option's mappings on the machine.", ""]
            + md_table(["option", "Qiskit's pick", "the calibration's lowest", "lowest measured"], rows, "<<<>") + [""])


def mappings_section(plan, analysis):
    # Every mapping that ran
    rows = [[short_name(option), mapping_text(mapping), "; ".join(entry["why"]), entry["measured_on"],
             f"{entry['predicted']:.4f}", f"{entry['model']:.4f}", f"{entry['measured']:.4f} ± {entry['sd']:.4f}"]
            for (option, mapping), entry in analysis["summary"].items()]
    return (["## Every mapping that ran", ""]
            + md_table(["option", "mapping", "why it ran", "read out on", "today's calibration", "model", "machine"],
                       rows, "<<<>>>>") + [""])


def qpu_section(plan):
    # The QPU time IBM charged for the job
    if plan["backend"].startswith("fake_"):
        text = "Run on this computer's simulator (a fake backend), so it used no QPU time."
    else:
        used = plan.get("qpu_seconds_used")
        text = (f"IBM charged {used:.1f} s of QPU time for the job." if used else
                "IBM hadn't reported the job's QPU time when its results came back (see the Workloads page on IBM "
                "Quantum).")
    return ["## QPU time", "", text, ""]


def report(plan, analysis, image_path):
    # The run's results as Markdown, section by section. image_path is the plot's path from the report's folder
    sections = (intro_section(plan, analysis, image_path), prediction_section(analysis), code_section(analysis),
                choices_section(analysis), mappings_section(plan, analysis), qpu_section(plan),
                ["## What one run can't show", "",
                 "- One day. Whether a mapping's error, and how well it was predicted, hold from day to day needs the "
                 "other runs: all_runs.csv has them all.",
                 "- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk, leakage, "
                 "errors that build up the same way on every gate (a slightly wrong rotation), and drift during the "
                 "day. Where the machine is worse than predicted, these are the likely reasons."])
    return "\n".join(line for section in sections for line in section) + "\n"


# ---- The plot ----

def predicted_panel(ax, plan, analysis, value, title, limits):
    # Every mapping that ran: one prediction of its error (value) against what the machine measured, on log axes, with
    # the line where the two agree. A star for Qiskit's pick today, an open square for a run only there for the
    # head-to-head, a circle for the rest
    from matplotlib.lines import Line2D
    for (option, _), entry in analysis["summary"].items():
        color = OPTION_COLORS[option]
        qiskit = QISKIT_TODAY in entry["why"]
        only_same = all(why.startswith("same qubit") for why in entry["why"])
        marker, size = ("*", 13) if qiskit else ("s", 6) if only_same else ("o", 7)
        ax.errorbar(max(entry[value], limits[0]), max(entry["measured"], limits[0]), yerr=entry["sd"], fmt=marker,
                    ms=size, mfc="white" if only_same and not qiskit else color, mec=color, mew=1.3, ecolor=color,
                    elinewidth=1, zorder=4 if qiskit else 3)
    ax.plot(limits, limits, "--", color=MUTED, lw=1, zorder=1)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(*limits)
    ax.set_ylim(*limits)
    log_axis(ax.xaxis)
    log_axis(ax.yaxis)
    rho = analysis["rho"][value, "all"]
    ax.set_xlabel(f"error predicted from {title}", color=MUTED)
    ax.set_ylabel(f"error measured on {plan['backend']}", color=MUTED)
    ax.set_title(f"{title[0].upper() + title[1:]}: rank correlation {rho_text(rho)}", color=INK, fontsize=11,
                 loc="left")
    handles = [Line2D([], [], ls="", marker="o", ms=7, color=OPTION_COLORS[name]) for name in OPTIONS]
    handles += [Line2D([], [], ls="", marker="*", ms=12, color=MUTED),
                Line2D([], [], ls="", marker="s", ms=6, mfc="white", mec=MUTED),
                Line2D([], [], ls="--", color=MUTED, lw=1)]
    labels = [*OPTIONS, "Qiskit's pick today", "no correction on a code's readout qubit", "machine = prediction"]
    ax.legend(handles, labels, frameon=False, fontsize=8, loc="lower right")
    style(ax)


def plot(plan, analysis, path):
    # Left: the machine's errors against today's calibration's predictions. Right: against the shipped model's. Both on
    # the same scale
    plt = pyplot()
    summary = analysis["summary"].values()
    limits = log_limits([entry[value] for entry in summary for value in ("predicted", "model", "measured")], pad=1.5)
    fig, (left, right) = plt.subplots(1, 2, figsize=(15, 7))
    predicted_panel(left, plan, analysis, "predicted", "today's calibration", limits)
    predicted_panel(right, plan, analysis, "model", "the shipped model", limits)
    fig.suptitle(f"{plan['backend']}, {gates_text(plan['gate_set'], plan['num_gates'])}, {plan['submitted'][:10]}: "
                 f"every panel mapping, predicted against measured\n(job {plan['job_id']}, {plan['shots']} shots per "
                 f"circuit, starting in {states_text(plan['start_states'])}; bars: ±1 standard deviation of shot "
                 "noise)", color=INK)
    save_plot(fig, path)
    plt.close(fig)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(backend_name="ibm_fez", gate_set="y", num_gates=200, start_states=(0, 1), per_option=12, top_per_option=3,
        head_to_head=True, use_qiskit=True, shots=1000, seed=3, new_panel=False, account=None, resume=False,
        root=PANEL_ROOT, calibration_dir=None):
    # Runs the panel once on backend_name (picking it first if there is none yet), and writes that run's results,
    # report and plot, and the panel's all_runs.csv. With resume=True, gets the results of the run submitted last
    # instead (see the settings at the bottom of the file). root and calibration_dir: where the files go. A fake
    # backend's calibrations go in its panel's folder, so they don't mix with the real machine's
    start_states = check_test(gate_set, start_states)
    settings = dict(gate_set=gate_set, num_gates=num_gates, start_states=list(start_states), seed=seed,
                    per_option=per_option, top_per_option=top_per_option, head_to_head=head_to_head)
    paths = panel_paths(backend_name, gate_set, num_gates, root)
    if calibration_dir is None:
        calibration_dir = (os.path.join(paths["folder"], "calibrations") if backend_name.startswith("fake_")
                           else CALIBRATION_DIR)

    # 1. Today's calibration, the panel and today's runs, submitted as one job, and its results. With resume, the
    # results of the run submitted last instead, from its saved files or else from IBM
    if resume and not backend_name.startswith("fake_"):
        rpaths, plan, runs, saved = last_run(paths)
        if not saved:
            print(f"Getting the results of job {plan['job_id']} (submitted {plan['submitted']}) from IBM Quantum")
            _, service = get_backend(backend_name, account)
            if not collect(service.job(plan["job_id"]), plan, runs, service, rpaths):
                return
    else:
        plan, runs, job, service, rpaths = new_job(settings, shots, backend_name, account, new_panel, use_qiskit,
                                                   paths, calibration_dir)
        if not collect(job, plan, runs, service, rpaths):
            return

    # 2. What this run shows
    analysis = analyze(plan, runs)

    # 3. The report and the plot (the run's CSV file was written as the job ran), and every run's results together
    save_report(rpaths["report"], report(plan, analysis, os.path.relpath(rpaths["image"], rpaths["folder"])))
    plot(plan, analysis, rpaths["image"])
    write_all_runs(paths)


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    BACKEND_NAME = "ibm_fez"  # the machine: "ibm_fez", or "ibm_kingston" (the same wiring; free on the Open Plan since
                              # March 2026). "fake_fez" tries the whole script on your own machine, with no QPU time
    GATE_SET = "y"            # the test circuit (a key of compare_fez.py's GATE_SETS): "y" = only Y gates
    NUM_GATES = 200           # gates in the test circuit
    START_STATES = [0, 1]     # every mapping runs once from each; its error is the average over them
    PER_OPTION = 12           # when picking the panel: how many mappings of each option, spread from best to worst
    TOP_PER_OPTION = 3        # when picking the panel: also each option's this many lowest predicted ("top 1", ...)
    HEAD_TO_HEAD = True       # when picking the panel: also no correction on the qubit each code mapping is read out on
    USE_QISKIT = True         # also run each option on the qubits Qiskit's own layout picks today
    SHOTS = 1000              # shots per circuit. About 130 circuits at 1000 shots is about 40 s of QPU time
    SEED = 3                  # the transpiler seed, as in mapping_sweep.py and the other hardware runs
    NEW_PANEL = False         # True picks a new panel from today's calibration; the earlier one is kept, renamed
    ACCOUNT = None            # only used if .env has no API key: name of a saved IBM account; None = default one
    RESUME = False            # True gets the results of the run submitted last instead of submitting a new one, e.g.
                              # after you stopped waiting for it with Ctrl+C

    run(BACKEND_NAME, GATE_SET, NUM_GATES, start_states=START_STATES, per_option=PER_OPTION,
        top_per_option=TOP_PER_OPTION, head_to_head=HEAD_TO_HEAD, use_qiskit=USE_QISKIT, shots=SHOTS, seed=SEED,
        new_panel=NEW_PANEL, account=ACCOUNT, resume=RESUME)
