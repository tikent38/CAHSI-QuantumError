# mapping_hardware.py
# mapping_pay_off.py on the real ibm_fez, at one number of Y gates (200 by default). Every mapping (no correction on
# each Fez qubit, the bit-flip and phase-flip Toffoli codes on each placement) is ranked by the error the noise
# simulator predicts for it from a real ibm_fez calibration file. Then the best and worst mappings of each option run
# on the machine, all in one job, and the report sets what the machine measured against what the simulator predicted,
# to answer two questions: do the mappings matter as much on the machine as on the simulator, and which matters more
# there, picking good qubits or using a code? Every run reports the Fez qubits it ran on.
#
# For the paper: already run, as the first pilot job (November 17, 2026). What it showed, that one job on one day can't
# tell drift from a wrong simulator, is why the daily runs repeat one fixed panel. They use this file's simulator built
# from a calibration (calibrated_simulator, called the calibration data simulator in the paper), its predictions of
# every mapping and its job files.
#
# The file is in three parts, each under a banner: 1. running the experiment (new_job, collect), 2. working out the
# results (analyze), 3. writing the results (the CSV files, the report and the plot). run(), at the bottom, does them in
# order.

import json
import math
import os
import re
import time
from datetime import datetime, timezone

import numpy as np
from qiskit_ibm_runtime.fake_provider import FakeFez
from scipy.stats import spearmanr

# The code the mapping scripts share (importing it also puts the folders of src/ the imports below come from on the
# import path), the sweep, and mapping_pay_off.py's lists and match-ups
from mapping_common import (CODES, CSV_DIR, IMAGE_DIR, OPTION_COLORS, OPTIONS, REPORT_DIR, check_test, heading,
                            log_axis, log_limits, mapping_cells, mapping_circuits, mapping_text, md_table,
                            noise_simulator, run_batch, save_report, short_name, states_text)
from mapping_sweep import spread_parts, sweep
from mapping_pay_off import (KINDS, MATCHUPS, RANK_COLUMNS, average_states, best_and_worst, check_compare, lists_table,
                             rank_rows, ranked, top_of)
from compare_fez import GATE_SETS
from fez_common import physical_qubits, prob_one, standard_error, working_coupling_map
from hardware_common import circuit_stats, get_backend, submit
from noise_common import load_calibration, pair_values
from output_tools import GRID, INK, MUTED, print_table_header, pyplot, read_csv, save_plot, style, write_csv, write_text

MAX_CZ_ERROR = 0.5   # a connection with a CZ error this high is left out, as fez_common.py's working_coupling_map does
# The numbers a qubit needs in the calibration file for the simulator to predict its errors (noise_common.py's names)
NEEDED = ("t1_us", "t2_us", "sx_error", "x_error", "gate_length_ns", "readout_length_ns", "p1_given_0", "p0_given_1")
HARDWARE_COLUMNS = ["job_id", "backend", "option", "q0", "q1", "q2", "why", "start", "qubits_used", "measured_on",
                    "shots", "ones", "p1", "exact_p1", "measured_error", "measured_error_sd", "predicted_error",
                    "gates", "two_qubit_gates", "depth", "duration_us"]
PREDICTED_COLUMNS = ["option", "q0", "q1", "q2", "measured_on", "start", "predicted_error"]


# ==== 1. Running the experiment =======================================================================================
# Ranking every mapping from a real calibration file, picking the runs, submitting them to the machine as one
# job, and collecting its results

# ---- The calibration file, and a simulator with its noise ----

def read_calibration(path):
    # A real ibm_fez calibration file downloaded from IBM Quantum: each qubit's numbers ({qubit: numbers}, as
    # noise_common.py's load_calibration reads them), each connection's CZ error and CZ length in ns ({(a, b): value},
    # with a < b), and when it was taken, from the time IBM puts in the file's name (None if it has none)
    rows = read_csv(path)
    numbers, cz = load_calibration(path, [int(row["Qubit"]) for row in rows])
    lengths = {tuple(sorted((int(row["Qubit"]), neighbour))): length for row in rows
               for neighbour, length in pair_values(row["Gate length (ns)"]).items()}
    found = re.search(r"(\d{4}-\d{2}-\d{2})T(\d{2})_(\d{2})_(\d{2})Z", os.path.basename(path))
    taken = datetime.fromisoformat("{}T{}:{}:{}+00:00".format(*found.groups())) if found else None
    return numbers, cz, lengths, taken


def working_edges(cz, qubits, offered=None):
    # The connections the runs may use, as a set of (a, b) with a < b: a CZ error below MAX_CZ_ERROR, both qubits in
    # qubits, and, when offered is given, among the connections the machine offers
    return {pair for pair, error in cz.items()
            if error < MAX_CZ_ERROR and set(pair) <= qubits and (offered is None or pair in offered)}


def usable(numbers, cz, machine):
    # The Fez qubits and connections the runs may use, as (set of qubits, set of (a, b) with a < b). A qubit needs every
    # number in NEEDED and IBM marking it working; a connection needs a CZ error below MAX_CZ_ERROR and both its qubits
    # usable. Both must also be in the machine's current target (IBM leaves faulty qubits and connections out of it),
    # so every circuit can run there
    target = machine.target
    qubits = {q for q, cal in numbers.items() if cal["operational"] and all(cal[key] is not None for key in NEEDED)
              and q < target.num_qubits and (q,) in target["x"] and (q,) in target["measure"]}
    offered = {tuple(sorted(pair)) for pair in working_coupling_map(machine).get_edges()}
    return qubits, working_edges(cz, qubits, offered)


def calibrated_fez(numbers, cz, lengths, qubits, edges, base=None):
    # FakeFez with its noise numbers swapped for the calibration file's, so the noise simulator models the machine as it
    # was when the file was taken (FakeFez's own numbers are from February 2025). Unusable qubits keep FakeFez's numbers
    # but lose every connection, as does each connection outside edges: their CZ error is set to 1, which
    # working_coupling_map leaves out, so no placement or SWAP uses them. base: another fake backend to start from
    # instead of FakeFez, for another machine's calibration (FakeKingston for ibm_kingston); it is changed in place
    backend = base if base is not None else FakeFez()
    backend._set_props_dict_from_json()   # FakeFez's numbers, in the form IBM sends them
    props = backend._props_dict
    names = {"T1": "t1_us", "T2": "t2_us", "readout_error": "readout_error", "prob_meas0_prep1": "p0_given_1",
             "prob_meas1_prep0": "p1_given_0", "readout_length": "readout_length_ns"}
    for q in qubits:
        for entry in props["qubits"][q]:
            if numbers[q].get(names.get(entry["name"])) is not None:
                entry["value"] = numbers[q][names[entry["name"]]]
    for gate in props["gates"]:
        gate_qubits = tuple(gate["qubits"])
        parameters = {parameter["name"]: parameter for parameter in gate["parameters"]}
        if gate["gate"] in ("id", "rx", "sx", "x") and gate_qubits[0] in qubits:
            # The file has two single-qubit gate errors for each qubit, X's and √X's (sx): id, rx and sx take √X's
            calibration = numbers[gate_qubits[0]]
            parameters["gate_error"]["value"] = calibration["x_error" if gate["gate"] == "x" else "sx_error"]
            parameters["gate_length"]["value"] = calibration["gate_length_ns"]
        elif gate["gate"] == "cz":
            pair = tuple(sorted(gate_qubits))
            parameters["gate_error"]["value"] = cz[pair] if pair in edges else 1.0
            if pair in edges and pair in lengths:
                parameters["gate_length"]["value"] = lengths[pair]
    backend._target = None   # rebuilt from the new numbers the next time it is used
    return backend


def calibrated_simulator(numbers, cz, lengths, qubits, edges, base=None):
    # calibrated_fez's backend, its noise simulator, and each qubit's readout error as mapping_common.py's read_one
    # takes it. That uses both of the calibration file's readout errors, which differ (a 1 is read as 0 more often,
    # since the qubit can decay while it is read): [[P(read 0 | 0), P(read 1 | 0)], [P(read 0 | 1), P(read 1 | 1)]].
    # Qubits missing them keep the backend's own, the same both ways. base: as in calibrated_fez
    backend = calibrated_fez(numbers, cz, lengths, qubits, edges, base)
    readout = {q: [[1 - cal["p1_given_0"], cal["p1_given_0"]], [cal["p0_given_1"], 1 - cal["p0_given_1"]]]
               for q, cal in numbers.items() if cal["p1_given_0"] is not None and cal["p0_given_1"] is not None}
    return (backend, *noise_simulator(backend, readout))


# ---- Ranking the mappings, and picking the runs ----

def predict_all(gate_set, num_gates, seed, start_states, backend, sim, readout, qubits):
    # Every mapping's error on the noise simulator with the calibration's noise, worked out exactly as mapping_sweep.py
    # does (its own sweep, run on the calibrated backend): no correction on every usable qubit, and both codes on every
    # placement on 3 connected usable qubits. Returns each mapping's error from each starting state, {start: {option:
    # {mapping: error}}} (as mapping_pay_off.py reads them from a sweep), and {(option, mapping): the Fez qubit its
    # result is read out on}
    by_state, measured = {}, {}
    for row in sweep(gate_set, num_gates, seed, start_states, None, backend, sim, readout):
        if row["option"] == OPTIONS[0] and row["placement"][0] not in qubits:
            continue   # the calibration file is missing numbers for this qubit
        mapping = tuple(row["placement"])
        by_state.setdefault(row["start"], {}).setdefault(row["option"], {})[mapping] = row["error"]
        measured[row["option"], mapping] = row["measured_on"]
    return by_state, measured


def choose_runs(compared, measured, head_to_head):
    # The mappings that run on the machine, {(option, mapping): [why]}: the top of each option's best and worst lists
    # (compared, mapping_pay_off.py's match-ups), and with head_to_head, no correction on the Fez qubit each of those
    # code placements is read out on, so the code can be compared with no correction on the very same qubit
    chosen = {}
    for name in OPTIONS:
        for kind in KINDS:
            for rank, (mapping, _) in enumerate(compared[name][kind], 1):
                chosen.setdefault((name, mapping), []).append(f"{kind} {rank}")
    if head_to_head:
        for code in CODES:
            for kind in KINDS:
                for mapping, _ in compared[code][kind]:
                    key = (OPTIONS[0], (measured[code, mapping],))
                    chosen.setdefault(key, []).append(f"same qubit as {short_name(code)} {mapping_text(mapping)}")
    return chosen


def build_runs(chosen, gate_set, num_gates, seed, start_states, backend, by_state):
    # One run per chosen mapping and starting state, in the order they go in the job: its circuit, transpiled for Fez
    # exactly as in the sweep (so the machine runs the very circuit whose error was predicted), and what's needed to
    # read its result. IBM runs a transpiled circuit as it is, on the Fez qubits in it, so qubits_used and measured_on
    # are the qubits it ran on. duration_us is how long the circuit takes with the calibration's gate lengths
    runs = []
    for option, mapping, bit, exact_p1, circuit in mapping_circuits(chosen, gate_set, num_gates, seed, start_states,
                                                                   backend):
        used, measured_on = physical_qubits(circuit)
        runs.append(dict(option=option, mapping=list(mapping), why=chosen[option, mapping], start=bit,
                         exact_p1=float(exact_p1), register="out" if option in CODES else "meas", qubits_used=used,
                         measured_on=measured_on, **circuit_stats(circuit, backend.target),
                         predicted=by_state[bit][option][mapping], circuit=circuit))
    return runs


def check_predictions(runs, sim, readout):
    # Each circuit that will run must have the predicted error the ranking used, since it is the same circuit. If the
    # transpiler ever placed one differently the second time, its own error is used instead
    rows = run_batch([(dict(exact_p1=run["exact_p1"]), run["circuit"]) for run in runs], sim, readout)
    off = max(abs(row["error"] - run["predicted"]) for row, run in zip(rows, runs))
    if off > 1e-9:
        print(f"Note: some circuits came out different from the ranking's (errors differ by up to {off:.1e}); "
              "using the errors of the circuits that run")
        for row, run in zip(rows, runs):
            run["predicted"] = row["error"]
    else:
        print(f"Checked: the circuits that will run have the errors the ranking used (largest difference {off:.1e})")


# ---- The job, and the files that keep track of it ----

def job_paths(backend_name, gate_set, num_gates, csv_dir=CSV_DIR, image_dir=IMAGE_DIR, report_dir=REPORT_DIR):
    # Where a job's files go, {"job", "results", "predicted", "ranks", "report", "image": path}, named after the
    # backend, the gate set and the number of gates (mapping_hardware_pay_off.py finds a job by them)
    name = f"mapping_hardware_{backend_name}_{gate_set}_{num_gates}"
    return {key: os.path.join(folder, name + suffix) for key, folder, suffix in (
        ("job", csv_dir, "_job.json"), ("results", csv_dir, ".csv"), ("predicted", csv_dir, "_predicted.csv"),
        ("ranks", csv_dir, "_ranks.csv"), ("report", report_dir, ".md"), ("image", image_dir, ".png"))}


def set_aside(paths, keys=("job", "results", "predicted", "ranks")):
    # Before a new job's files are written, the earlier job's are kept, renamed with its job ID. Its report and plot
    # are replaced, but can be made again from these: give them back their names and run with RESUME = True.
    # keys: which of paths hold the job's data (mapping_sweep_hardware.py has only a job file and a results file)
    with open(paths["job"]) as f:
        old = json.load(f).get("job_id", "earlier")
    for key in keys:
        if os.path.exists(paths[key]):
            stem, ext = os.path.splitext(paths[key])
            os.replace(paths[key], f"{stem}_{old}{ext}")
            print(f"Kept the earlier job's {os.path.basename(paths[key])} as {os.path.basename(stem)}_{old}{ext}")


def wait_for(job):
    # The job's result, once it finishes. None if it failed or was cancelled, or you stop waiting with Ctrl+C (the job
    # keeps going, and RESUME = True gets its results)
    print("Waiting for the results. You can stop the script (Ctrl+C) while it waits: the job keeps going, and running "
          "the script again with RESUME = True gets its results.")
    try:
        return job.result()
    except KeyboardInterrupt:
        print("\nStopped waiting. The job is still on IBM Quantum: set RESUME = True and run the script again to get "
              "its results.")
    except Exception as err:
        try:
            status = job.status()
        except Exception:
            status = "unknown"
        print(f"\nThe job ended without results (status {status}): {err}")
    return None


def billed_seconds(job, tries=6):
    # The QPU time IBM charged for the job, in seconds, once IBM has worked it out (it can take a little while after the
    # results come back); None if it hasn't by then
    for _ in range(tries):
        try:
            seconds = job.usage()
        except Exception:
            return None
        if seconds:
            return float(seconds)
        time.sleep(10)
    return None


def save_plan(path, plan, runs):
    # The job and everything needed to read its results and write the report later, without the circuits
    kept = [{key: value for key, value in run.items()
             if key not in ("circuit", "shots", "ones", "p1", "error", "error_sd")} for run in runs]
    write_text(path, json.dumps(dict(plan, runs=kept), indent=2))


def load_plan(path):
    # A job file written by save_plan: (the plan, the runs)
    with open(path) as f:
        plan = json.load(f)
    return plan, plan.pop("runs")


def saved_job(paths):
    # The job this script submitted last with these settings, from its files: (plan, runs, whether its results were
    # saved too). If they were, they are read into runs
    if not os.path.exists(paths["job"]):
        raise FileNotFoundError(f"{paths['job']} doesn't exist: mapping_hardware.py hasn't submitted a job with these "
                                "settings")
    plan, runs = load_plan(paths["job"])
    return plan, runs, load_results(paths["results"], plan, runs)


def plan_lists(plan):
    # The job's best and worst lists as mapping_pay_off.py's lists gives them, {option: {"best"/"worst": [(mapping,
    # error)]}} (the job file keeps each mapping as a list)
    return {name: {kind: [(tuple(mapping), error) for mapping, error in mine] for kind, mine in by_kind.items()}
            for name, by_kind in plan["lists"].items()}


def add_result(run, ones, shots):
    # A run's result: P(1), its error (how far P(1) is from the exact answer) and the error's standard deviation from
    # shot noise
    p1 = ones / shots
    run.update(shots=shots, ones=ones, p1=p1, error=abs(p1 - run["exact_p1"]), error_sd=standard_error(p1, shots))


def read_results(runs, result):
    # Each run's result from the job, in the order the circuits were sent
    for run, pub in zip(runs, result):
        ones, zeros = prob_one(getattr(pub.data, run["register"]).get_counts())
        add_result(run, ones, ones + zeros)


def load_results(path, plan, runs):
    # The results an earlier run of this script saved for this job, so the report and plot can be made again without
    # asking IBM. False if there are none, or they are another job's
    if not os.path.exists(path):
        return False
    rows = read_csv(path)
    if len(rows) != len(runs) or any(row["job_id"] != plan["job_id"] or row["option"] != run["option"]
                                     or int(row["start"]) != run["start"] for row, run in zip(rows, runs)):
        return False
    for run, row in zip(runs, rows):
        add_result(run, int(row["ones"]), int(row["shots"]))
    print(f"Read the results of job {plan['job_id']} from {path}")
    return True


# ---- Submitting the job, and collecting its results ----

def new_job(calibration_file, gate_set, num_gates, start_states, top, compare, head_to_head, shots, backend_name,
            account, seed, paths):
    # Ranks every mapping from the calibration, picks the runs and submits them to the machine as one job. Returns
    # (plan, runs, job, service), with service None on a fake backend
    # The machine, the calibration, and the simulator built from it
    print(f"Connecting to {backend_name}...")
    machine, service = get_backend(backend_name, account)
    numbers, cz, lengths, taken = read_calibration(calibration_file)
    print(f"Calibration file {os.path.basename(calibration_file)}, taken {age_text(taken)} ago")
    if taken is not None and (datetime.now(timezone.utc) - taken).total_seconds() > 24 * 3600:
        print("  Note: IBM recalibrates the machine every day and its qubits drift, so the ranking is best with a "
              "calibration file downloaded just before submitting (from ibm_fez's page on IBM Quantum)")
    qubits, edges = usable(numbers, cz, machine)
    left_out = sorted(set(range(len(numbers))) - qubits)
    print(f"Usable: {len(qubits)} qubits and {len(edges)} connections. Left out (numbers missing from the file, or not "
          f"offered by {machine.name}): {left_out or 'none'}")
    backend, sim, readout = calibrated_simulator(numbers, cz, lengths, qubits, edges)

    # Rank every mapping on it, and take the best and worst of each option
    print(f"\nPredicting every mapping's error at {num_gates} gates from the calibration (this takes a few minutes):")
    by_state, measured = predict_all(gate_set, num_gates, seed, start_states, backend, sim, readout, qubits)
    picked = best_and_worst(ranked(average_states(by_state)), top)
    chosen = choose_runs(top_of(picked, compare), measured, head_to_head)
    runs = build_runs(chosen, gate_set, num_gates, seed, start_states, backend, by_state)
    check_predictions(runs, sim, readout)
    if service is not None and os.path.exists(paths["job"]):   # (a fake backend's files are just replaced)
        set_aside(paths)
    write_csv(paths["predicted"], PREDICTED_COLUMNS, predicted_rows(by_state, measured))
    write_csv(paths["ranks"], RANK_COLUMNS, rank_rows(picked))
    print_plan(runs, shots, machine)

    # Submit them as one job, and save everything needed to read its results
    print(f"\nSubmitting {len(runs)} circuits x {shots} shots to {machine.name}"
          + (" (a fake backend, so it runs on this computer and uses no QPU time)" if service is None else ""))
    job = submit(runs, machine, shots)
    plan = dict(job_id=job.job_id(), backend=machine.name,
                submitted=datetime.now(timezone.utc).isoformat(timespec="seconds"), gate_set=gate_set,
                num_gates=num_gates, start_states=list(start_states), shots=shots, seed=seed, top=top, compare=compare,
                head_to_head=head_to_head, calibration_file=os.path.basename(calibration_file),
                calibration_taken=taken.strftime("%Y-%m-%d %H:%M UTC") if taken else None,
                calibration_age=age_text(taken), left_out=left_out,
                lists={name: {kind: [[list(mapping), error] for mapping, error in mine]
                              for kind, mine in by_kind.items()} for name, by_kind in picked.items()})
    print(f"Submitted job {plan['job_id']} at {plan['submitted']}")
    save_plan(paths["job"], plan, runs)
    return plan, runs, job, service


def collect(job, plan, runs, service, paths):
    # Waits for the job, reads its results into runs and saves them, and records the QPU time IBM charged for it.
    # False if there are no results
    result = wait_for(job)
    if result is None:
        return False
    read_results(runs, result)
    write_csv(paths["results"], HARDWARE_COLUMNS, hardware_rows(plan, runs))
    if service is not None:
        plan["qpu_seconds_used"] = used = billed_seconds(job)
        print(f"IBM charged {used:.1f} s of QPU time for the job" if used else
              "IBM hasn't reported the job's QPU time yet (see the Workloads page on IBM Quantum)")
    save_plan(paths["job"], plan, runs)
    return True


# ==== 2. Working out the results ======================================================================================
# analyze() works out everything the report and the plot show. The runs are grouped by key, an (option, mapping)
# pair. Every difference is the error without a choice minus the error with it (the worst mappings minus the
# best, or no correction minus a code), so a difference above 0 means the choice lowered the error

def per_mapping(runs):
    # The runs grouped by mapping, {(option, mapping): [one run per starting state]}
    grouped = {}
    for run in runs:
        grouped.setdefault((run["option"], tuple(run["mapping"])), []).append(run)
    return grouped


def group(items):
    # The average predicted and measured error of some runs or mappings (each a dict with "predicted", "measured" and
    # "sd", the measured error's standard deviation), and the standard deviation of the measured average
    return dict(predicted=float(np.mean([item["predicted"] for item in items])),
                measured=float(np.mean([item["measured"] for item in items])),
                sd=math.sqrt(sum(item["sd"] ** 2 for item in items)) / len(items))


def averaged_runs(runs):
    # The runs averaged over the starting states, {key: ...}: the predicted and measured errors, the measured one's
    # standard deviation from shot noise, each starting state's measured error, why it ran, and the Fez qubits it ran on
    out = {}
    for key, mine in per_mapping(runs).items():
        errors = [dict(predicted=run["predicted"], measured=run["error"], sd=run["error_sd"]) for run in mine]
        out[key] = dict(**group(errors), by_state={run["start"]: run["error"] for run in mine}, why=mine[0]["why"],
                        qubits_used=sorted({q for run in mine for q in run["qubits_used"]}),
                        measured_on=sorted({run["measured_on"] for run in mine}))
    return out


def difference(a, b):
    # a minus b, for two results of group() (or two mappings of averaged_runs()), with the difference's standard
    # deviation
    return dict(predicted=a["predicted"] - b["predicted"], measured=a["measured"] - b["measured"],
                sd=math.hypot(a["sd"], b["sd"]))


def matchup_pairs(summary, picked):
    # mapping_pay_off.py's match-ups at the job's number of gates: every code placement against every no-correction
    # qubit in each match-up. Returns each pair's difference (no correction minus the code), {(match-up, code key,
    # no-correction key): difference}, and for each match-up and code, in how many of its pairs the code had the lower
    # error: on the machine, on the machine by more than two standard deviations, and on the simulator
    pairs, counts = {}, {}
    for matchup, plain_list, code_list in MATCHUPS:
        for code in CODES:
            mine = {(matchup, code_key, plain_key): difference(summary[plain_key], summary[code_key])
                    for code_key in picked[code][code_list] for plain_key in picked[OPTIONS[0]][plain_list]}
            pairs |= mine
            differences = list(mine.values())
            counts[matchup, code] = dict(pairs=len(differences),
                                         machine=sum(pair["measured"] > 0 for pair in differences),
                                         clear=sum(pair["measured"] > 2 * pair["sd"] for pair in differences),
                                         simulator=sum(pair["predicted"] > 0 for pair in differences))
    return pairs, counts


def head_to_head(summary, picked):
    # Each code placement next to no correction on the Fez qubit that placement was read out on (the head-to-head
    # runs), so both were read out by the same qubit, with their difference (no correction minus the code)
    same = []
    for code in CODES:
        for kind in KINDS:
            for code_key in picked[code][kind]:
                qubit = summary[code_key]["measured_on"][0]
                plain_key = (OPTIONS[0], (qubit,))
                if plain_key in summary:
                    same.append(dict(code=code, kind=kind, placement=code_key[1], qubit=qubit, code_key=code_key,
                                     plain_key=plain_key, **difference(summary[plain_key], summary[code_key])))
    return same


def split_spread(summary, same, value):
    # mapping_sweep.py's split of the spread of the errors (spread_parts) over one code's placements and two options:
    # the code, and no correction on the qubit it is read out on. value: "predicted" or "measured". Returns each part's
    # share: the placement, the option, and the rest (the code's benefit changing from placement to placement)
    errors = np.array([[[summary[pair["plain_key"]][value], summary[pair["code_key"]][value]]] for pair in same])
    shares = spread_parts(errors)   # errors[placement, 0, option]: its "qubits" part is the placement's
    return dict(placement=shares["qubits"] + shares["roles"], option=shares["option"], rest=shares["rest"])


def same_qubit_shares(summary, same):
    # split_spread for each code with at least 2 head-to-head pairs, on the simulator and on the machine:
    # {code: {"predicted"/"measured": shares}}
    shares = {}
    for code in CODES:
        mine = [pair for pair in same if pair["code"] == code]
        if len(mine) >= 2:
            shares[code] = {value: split_spread(summary, mine, value) for value in ("predicted", "measured")}
    return shares


def code_effects(summary, picked, same):
    # How much using a code instead of no correction lowers the error, for each code's best and worst placements,
    # {(code, "best"/"worst"): difference}. With the head-to-head runs it is against no correction on the very qubit
    # each placement is read out on, so only the code changes; without them, against no correction on qubits of the
    # same quality (best with best, worst with worst), as in the match-ups
    effects = {}
    for code in CODES:
        for kind in KINDS:
            mine = [pair for pair in same if pair["code"] == code and pair["kind"] == kind]
            plain_keys = [pair["plain_key"] for pair in mine] if mine else picked[OPTIONS[0]][kind]
            code_keys = [pair["code_key"] for pair in mine] if mine else picked[code][kind]
            effects[code, kind] = difference(group([summary[key] for key in plain_keys]),
                                             group([summary[key] for key in code_keys]))
    return effects


def rank_correlation(summary, keys):
    # How alike the simulator's and the machine's orders of these mappings are (Spearman: 1 = the same order,
    # 0 = unrelated)
    predicted = [summary[key]["predicted"] for key in keys]
    measured = [summary[key]["measured"] for key in keys]
    return float(spearmanr(predicted, measured).statistic)


def answers(mapping_effect, code_effect, counts):
    # The numbers the report's two questions are answered with. Each effect is the average size of its rows, whether
    # they raised or lowered the error: picking the mapping (mapping_effect) and using a code (code_effect), on the
    # machine and on the simulator, and the machine's mapping effect over the simulator's (ratio). Then, in the
    # match-up of good qubits with no correction against bad qubits with a code, how many pairs there are and in how
    # many no correction had the lower error, on the machine and on the simulator
    mapping_machine = float(np.mean([abs(effect["measured"]) for effect in mapping_effect.values()]))
    mapping_sim = float(np.mean([abs(effect["predicted"]) for effect in mapping_effect.values()]))
    code_machine = float(np.mean([abs(effect["measured"]) for effect in code_effect.values()]))
    code_sim = float(np.mean([abs(effect["predicted"]) for effect in code_effect.values()]))
    crux = next(name for name, plain_list, code_list in MATCHUPS if (plain_list, code_list) == ("best", "worst"))
    crux_counts = [counts[crux, code] for code in CODES]
    pairs = sum(tally["pairs"] for tally in crux_counts)
    return dict(mapping_machine=mapping_machine, mapping_sim=mapping_sim, code_machine=code_machine, code_sim=code_sim,
                ratio=mapping_machine / mapping_sim if mapping_sim else float("nan"), pairs=pairs,
                plain_wins=pairs - sum(tally["machine"] for tally in crux_counts),
                plain_wins_sim=pairs - sum(tally["simulator"] for tally in crux_counts))


def analyze(plan, runs):
    # Everything the report and the plot show, as one dict
    summary = averaged_runs(runs)
    compared = top_of(plan_lists(plan), plan["compare"])
    # The keys of each option's best and worst mappings that ran: {option: {"best"/"worst": [key]}}
    picked = {name: {kind: [(name, mapping) for mapping, _ in compared[name][kind]] for kind in KINDS}
              for name in OPTIONS}
    groups = {(name, kind): group([summary[key] for key in picked[name][kind]]) for name in OPTIONS for kind in KINDS}
    # How much picking the best mappings instead of the worst lowers each option's error
    mapping_effect = {name: difference(groups[name, "worst"], groups[name, "best"]) for name in OPTIONS}
    pairs, counts = matchup_pairs(summary, picked)
    same = head_to_head(summary, picked) if plan["head_to_head"] else []
    # The order every mapping is listed in: the lists' mappings, then the head-to-head runs not in them
    listed = list(dict.fromkeys(key for name in OPTIONS for kind in KINDS for key in picked[name][kind]))
    by_option = {name: [key for key in summary if key[0] == name] for name in OPTIONS}
    code_effect = code_effects(summary, picked, same)
    return dict(summary=summary, picked=picked, groups=groups, mapping_effect=mapping_effect, code_effect=code_effect,
                answers=answers(mapping_effect, code_effect, counts), same_qubits=bool(same), pairs=pairs,
                counts=counts, same=same, shares=same_qubit_shares(summary, same), count=len(summary),
                circuits=len(runs), order=listed + sorted(set(summary) - set(listed)),
                rho=rank_correlation(summary, list(summary)),
                rho_by_option={name: rank_correlation(summary, keys) for name, keys in by_option.items()
                               if len(keys) >= 3},
                typical_sd=float(np.median([entry["sd"] for entry in summary.values()])))


# ==== 3. Writing the results ==========================================================================================
# The CSV files, the printed plan, the report and the plot

# ---- The CSV files, and printing ----

def hardware_rows(plan, runs):
    # The results CSV file: a row per circuit that ran, with what the machine measured and the simulator predicted
    return [[plan["job_id"], plan["backend"], run["option"], *mapping_cells(run["mapping"]), "; ".join(run["why"]),
             run["start"], " ".join(map(str, run["qubits_used"])), run["measured_on"], run["shots"], run["ones"],
             round(run["p1"], 6), round(run["exact_p1"], 6), round(run["error"], 6), round(run["error_sd"], 6),
             round(run["predicted"], 6), run["gates"], run["two_qubit_gates"], run["depth"], run.get("duration_us", "")]
            for run in runs]


def predicted_rows(by_state, measured):
    # The predicted CSV file: every mapping's predicted error from each starting state, and the Fez qubit it is read
    # out on
    return [[option, *mapping_cells(mapping), qubit, bit, round(by_state[bit][option][mapping], 6)]
            for (option, mapping), qubit in measured.items() for bit in sorted(by_state)]


def age_text(taken):
    # How long ago the calibration was taken, e.g. "3.2 days"
    if taken is None:
        return "an unknown time"
    hours = (datetime.now(timezone.utc) - taken).total_seconds() / 3600
    return f"{hours:.0f} hours" if hours < 48 else f"{hours / 24:.1f} days"


def print_plan(runs, shots, machine):
    # The circuits about to be submitted: each mapping, the Fez qubits it uses, its predicted error and why it runs
    print(f"\n{len(runs)} circuits to run on {machine.name}, {shots} shots each (the predicted error from each "
          "starting state):")
    print_table_header(f"  {'option':<22}{'mapping':<18}{'Fez qubits used':<20}{'read out on':>12}{'predicted':>18}"
                       "   why it runs")
    for (option, mapping), mine in per_mapping(runs).items():
        first = mine[0]
        predicted = " / ".join(f"{run['predicted']:.4f}" for run in mine)
        print(f"  {option:<22}{mapping_text(mapping):<18}{', '.join(map(str, first['qubits_used'])):<20}"
              f"{first['measured_on']:>12}{predicted:>18}   {'; '.join(first['why'])}")


# ---- The answers in words ----

def against_text(analysis):
    # What a code is compared with in code_effect
    return ("no correction on the same qubits" if analysis["same_qubits"] else
            "no correction on qubits of the same quality")


def how_much(ratio):
    # The machine's mapping effect over the simulator's, in words
    if ratio != ratio:   # not a number
        return "Can't tell"
    if ratio >= 1.33:
        return "More"
    if ratio >= 0.75:
        return "About as much"
    return "Less" if ratio >= 0.4 else "Much less"


def order_text(rho):
    # A rank correlation, in words
    if rho != rho:
        return "an order that can't be compared with"
    if rho >= 0.8:
        return "nearly the same order"
    if rho >= 0.5:
        return "a similar order"
    return "a loosely similar order" if rho >= 0.2 else "a different order"


def times_text(mapping, code):
    # Which of the mapping's and the code's effects is bigger, and how many times bigger, e.g. ("the mapping", 3.2)
    if mapping >= code:
        return "the mapping", mapping / code if code else float("inf")
    return "the code", code / mapping if mapping else float("inf")


def verdict(plan, analysis):
    # The answers to the two questions in a few lines, from the numbers answers() worked out
    numbers = analysis["answers"]
    mapping_machine, mapping_sim = numbers["mapping_machine"], numbers["mapping_sim"]
    code_machine, code_sim, ratio = numbers["code_machine"], numbers["code_sim"], numbers["ratio"]
    pairs, plain_wins, plain_wins_sim = numbers["pairs"], numbers["plain_wins"], numbers["plain_wins_sim"]
    more, times = times_text(mapping_machine, code_machine)
    more_sim, times_sim = times_text(mapping_sim, code_sim)
    return [f"- **Do the mappings matter as much on {plan['backend']} as on the simulator? {how_much(ratio)}.** Going "
            f"from the worst to the best mappings lowered the error by {mapping_machine:.3f} on the machine (averaged "
            f"over the three options), against {mapping_sim:.3f} on the simulator: {ratio:.0%} as much.",
            f"- The simulator put the {analysis['count']} mappings that ran in {order_text(analysis['rho'])} as the "
            f"machine did (rank correlation {analysis['rho']:.2f}, where 1 is the same order and 0 unrelated).",
            f"- **Picking good qubits or using a code?** On the machine, {more} mattered more: picking the mapping "
            f"changed the error by {mapping_machine:.3f} on average, and using a code (against "
            f"{against_text(analysis)}) by {code_machine:.3f}, so {more} mattered {times:.1f} times as much. On the "
            f"simulator: {mapping_sim:.3f} and {code_sim:.3f} ({more_sim} {times_sim:.1f} times as much).",
            f"- Good qubits with no correction against bad qubits with a code: no correction had the lower error in "
            f"{plain_wins} of {pairs} pairs on the machine, and in {plain_wins_sim} of {pairs} on the simulator."]


# ---- The report ----
# report() puts the sections below together, in order

def gates_text(gate_set, num_gates):
    # "200 Y gates", or "200 gates of the repeat gate set"
    gates = GATE_SETS[gate_set][1]
    if len(gates) == 1:
        return f"{num_gates} {gates[0].upper()} gates"
    return f"{num_gates} gates of the {gate_set} gate set"


def errors_text(entry):
    # A mapping's error on the machine, with the simulator's in brackets
    return f"{entry['measured']:.3f} (sim {entry['predicted']:.3f})"


def winner_text(pair):
    # One match-up pair (no correction minus the code): which had the lower error on the machine and by how much, then
    # which the simulator predicted
    sim = "code" if pair["predicted"] > 0 else "none"
    if abs(pair["measured"]) < 2 * pair["sd"]:
        return f"too close, {pair['measured']:+.3f} (sim: {sim})"
    return f"{'code' if pair['measured'] > 0 else 'none'}, {abs(pair['measured']):.3f} lower (sim: {sim})"


def matchup_table(analysis, matchup, plain_list, code_list):
    # One match-up as a table: a row per code placement, a column per no-correction qubit, and who won each pair
    summary, plain_keys = analysis["summary"], analysis["picked"][OPTIONS[0]][plain_list]
    header = ["code", f"{code_list} placements"] + [f"vs {mapping_text(key[1])}: {errors_text(summary[key])}"
                                                    for key in plain_keys]
    rows = [[short_name(code), f"{mapping_text(code_key[1])}: {errors_text(summary[code_key])}"]
            + [winner_text(analysis["pairs"][matchup, code_key, plain_key]) for plain_key in plain_keys]
            for code in CODES for code_key in analysis["picked"][code][code_list]]
    return md_table(header, rows, "<<" + ">" * len(plain_keys))


def intro_section(plan, analysis, image_path):
    # The title, what ran and how its mappings were picked, the plot, and the answers in short
    states, compare = states_text(plan["start_states"]), plan["compare"]
    head = (", and no correction on the Fez qubit each of those code placements is read out on (the head-to-head "
            "runs)" if plan["head_to_head"] else "")
    lines = [f"# Best and worst mappings on the real {plan['backend']}: "
             f"{gates_text(plan['gate_set'], plan['num_gates'])}", "",
             f"Job `{plan['job_id']}`, submitted {plan['submitted']} (UTC): {analysis['circuits']} circuits of "
             f"{plan['shots']} shots each, every mapping starting once in each of {states}. The mappings are ranked by "
             f"the error the noise simulator predicts for them from the calibration file `{plan['calibration_file']}` "
             f"(taken {plan['calibration_taken'] or 'at an unknown time'}): mapping_sweep.py's simulator and circuits, "
             f"with the calibration's noise numbers instead of FakeFez's. The machine ran the top {compare} of each "
             f"option's best and worst lists{head}.", "",
             f"An error is the chance of reading the wrong answer, averaged over {states}. The machine's errors have "
             f"shot noise of about ±{analysis['typical_sd']:.3f} (one standard deviation), so smaller differences "
             f"aren't clear.", ""]
    if plan["left_out"]:
        lines += ["Left out of the ranking (numbers missing from the calibration file, or not offered by the machine): "
                  f"Fez {', '.join(map(str, plan['left_out']))}.", ""]
    return lines + [f"![simulator vs machine]({image_path})", "", "## In short", ""] + verdict(plan, analysis) + [""]


def lists_section(plan):
    # The best and worst lists the ranking made, marking the mappings that ran
    ranking, lines = plan_lists(plan), []
    for kind in KINDS:
        lines += [f"## The {plan['top']} {kind} mappings of each option, as predicted", "",
                  f"\"(ran)\" marks the top {plan['compare']}, which ran on the machine.", ""]
        lines += lists_table(ranking, kind, "predicted", plan["compare"]) + [""]
    return lines


def measured_section(plan, analysis):
    # Every mapping that ran: why, on which Fez qubits, and its error on the simulator and on the machine
    summary, rows = analysis["summary"], []
    for key in analysis["order"]:
        (option, mapping), entry = key, summary[key]
        rows.append([short_name(option), "; ".join(entry["why"]), mapping_text(mapping),
                     ", ".join(map(str, entry["qubits_used"])), "/".join(map(str, entry["measured_on"])),
                     f"{entry['predicted']:.4f}", f"{entry['measured']:.4f} ± {entry['sd']:.4f}",
                     " / ".join(f"{entry['by_state'][bit]:.4f}" for bit in plan["start_states"])])
    # (no "|0>" in the header: a | would split the Markdown table's column)
    header = ["option", "why it ran", "mapping", "ran on Fez qubits", "read out on", "simulator", "machine",
              "machine, starting in " + " / ".join(map(str, plan["start_states"]))]
    return (["## What the machine measured", "",
             "Every mapping that ran, with the Fez qubits its circuits used (routing can add one, through a SWAP) and "
             "the one its result was read out on.", ""]
            + md_table(header, rows, "<<<<>>>>") + [""])


def mapping_section(plan, analysis):
    # The first question: how much picking the best mappings instead of the worst lowers each option's error, on the
    # simulator and on the machine, and whether the two put the mappings in the same order
    rows = []
    for name in OPTIONS:
        best, worst = analysis["groups"][name, "best"], analysis["groups"][name, "worst"]
        gap = analysis["mapping_effect"][name]
        ratio = f"{gap['measured'] / gap['predicted']:.0%}" if gap["predicted"] else "-"
        rows.append([short_name(name), f"{best['predicted']:.4f}", f"{best['measured']:.4f}",
                     f"{worst['predicted']:.4f}", f"{worst['measured']:.4f}", f"{gap['predicted']:.4f}",
                     f"{gap['measured']:.4f} ± {gap['sd']:.4f}", ratio])
    by_option = ", ".join(f"{short_name(name)} {rho:.2f}" for name, rho in analysis["rho_by_option"].items())
    return (["## Do the mappings matter as much on the machine?", "",
             f"Each option's top {plan['compare']} best and worst mappings, averaged, and the gap between them: how "
             "much picking the best mappings instead of the worst lowers the error.", ""]
            + md_table(["option", "best: simulator", "best: machine", "worst: simulator", "worst: machine",
                        "gap: simulator", "gap: machine", "machine / simulator"], rows, "<>>>>>>>")
            + ["", f"- Rank correlation between the simulator's errors and the machine's, over all "
                   f"{analysis['count']} mappings that ran: {analysis['rho']:.2f} (1 = the same order, 0 = unrelated). "
                   f"By option: {by_option}", ""])


def code_section(plan, analysis):
    # The second question: how much using a code lowers the error, next to how much picking the mapping does, then
    # every match-up pair
    compare = plan["compare"]
    against = ("no correction on the very Fez qubit each of its placements is read out on (the head-to-head runs "
               "below), so only the code changes" if analysis["same_qubits"] else
               "no correction on qubits of the same quality, best with best and worst with worst, as in "
               "mapping_pay_off.py's match-ups")
    # The first table: a row for each option's best mappings instead of its worst, then one for each code instead of no
    # correction
    rows = [[f"best instead of worst mappings, {short_name(name)}", f"{effect['predicted']:+.4f}",
             f"{effect['measured']:+.4f} ± {effect['sd']:.4f}"] for name, effect in analysis["mapping_effect"].items()]
    rows += [[f"{short_name(code)} instead of no correction, {kind} placements", f"{effect['predicted']:+.4f}",
              f"{effect['measured']:+.4f} ± {effect['sd']:.4f}"]
             for (code, kind), effect in analysis["code_effect"].items()]
    lines = (["## Picking good qubits or using a code?", "",
              "How much each choice lowers the error (below 0: raises it). Picking the mapping is each option's gap "
              f"from the table above, with the option held fixed. Using a code compares each code's best and worst "
              f"placements with {against}.", ""]
             + md_table(["choice", "simulator", "machine"], rows, "<>>")
             + ["", "### The match-ups", "",
                f"As in mapping_pay_off.py, each match-up pairs every one of the {compare} code placements with every "
                f"one of the {compare} no-correction qubits, here at {plan['num_gates']} gates. Each cell says which "
                "had the lower error on the machine and by how much (\"too close\" when the gap is under two standard "
                "deviations of shot noise), then which the simulator predicted. The headers give each mapping's error "
                "on the machine, with the simulator's in brackets.", ""])
    # Then a table for each match-up, with how many of its pairs each code won
    for matchup, plain_list, code_list in MATCHUPS:
        lines += [f"#### {heading(matchup)}", ""] + matchup_table(analysis, matchup, plain_list, code_list) + [""]
        for code in CODES:
            tally = analysis["counts"][matchup, code]
            lines.append(f"- {short_name(code)}: lower than no correction in {tally['machine']} of {tally['pairs']} "
                         f"pairs on the machine ({tally['clear']} by more than two standard deviations), and in "
                         f"{tally['simulator']} of {tally['pairs']} on the simulator")
        lines.append("")
    return lines


def same_qubits_section(analysis):
    # The head-to-head runs: each code placement next to no correction on the qubit it is read out on, so only the
    # code changes. Empty if there were none
    if not analysis["same"]:
        return []
    summary = analysis["summary"]
    rows = [[short_name(pair["code"]), pair["kind"], mapping_text(pair["placement"]), f"Fez {pair['qubit']}",
             errors_text(summary[pair["code_key"]]), errors_text(summary[pair["plain_key"]]),
             f"{pair['predicted']:+.4f}", f"{pair['measured']:+.4f} ± {pair['sd']:.4f}"] for pair in analysis["same"]]
    lines = (["### On the same qubits", "",
              "Each code placement next to no correction on the Fez qubit that placement is read out on, so both are "
              "read out by the same qubit: how much the code itself changes the error, with the qubits held fixed.", ""]
             + md_table(["code", "list", "placement", "read out on", "code: machine (sim)",
                         "no correction: machine (sim)", "the code lowers the error by: simulator", "machine"], rows,
                        "<<<<>>>>") + [""])
    # How often each code helped, then how much of the spread was the placement and how much the code
    for code in CODES:
        mine = [pair for pair in analysis["same"] if pair["code"] == code]
        lines.append(f"- {short_name(code)} lowered the error on {sum(pair['measured'] > 0 for pair in mine)} of "
                     f"{len(mine)} placements on the machine, and on {sum(pair['predicted'] > 0 for pair in mine)} of "
                     f"{len(mine)} on the simulator")
    if analysis["shares"]:
        rows = [[f"{short_name(code)}: {label}", f"{shares['predicted'][part]:.0%}", f"{shares['measured'][part]:.0%}"]
                for code, shares in analysis["shares"].items()
                for part, label in (("placement", "which placement"), ("option", "code or no correction"),
                                    ("rest", "the rest"))]
        lines += (["", "The spread of these errors split as in mapping_sweep.py, for each code: which placement, the "
                       "code or no correction, and the rest (the code's benefit changing from placement to "
                       "placement). The placements are the ends of the ranking, so the placement's share is bigger "
                       "here than over all placements, for the simulator and the machine alike.", ""]
                  + md_table(["part of the spread", "simulator", "machine"], rows, "<>>"))
    return lines + [""]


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


def limits_section(plan):
    # What one job like this can't show
    return ["## What this can't show", "",
            f"- One job, on one day. The mappings were ranked from a calibration taken {plan['calibration_age']} "
            "before the job was submitted, and the qubits drift between calibrations, so some of the machine's "
            "differences from the simulator may be drift rather than the simulator being wrong.",
            "- The best and worst mappings are the two ends of the ranking, so the gap between them is bigger than "
            "between typical mappings. That is so for the simulator and the machine alike, so comparing the two is "
            "fair, but it is a best case for how much picking the mapping matters.",
            "- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk between "
            "neighbouring qubits, leakage, noise on qubits waiting while others work, and drift during the day. Where "
            "the machine is worse than predicted, these are the likely reasons."]


def report(plan, analysis, image_path):
    # The results as Markdown, section by section. image_path is the plot's path from the report's folder
    sections = (intro_section(plan, analysis, image_path), lists_section(plan), measured_section(plan, analysis),
                mapping_section(plan, analysis), code_section(plan, analysis), same_qubits_section(analysis),
                qpu_section(plan), limits_section(plan))
    return "\n".join(line for section in sections for line in section) + "\n"


# ---- The plot ----

def mappings_panel(ax, plan, analysis):
    # Every mapping that ran: the simulator's error against the machine's, on log axes, with the line where the two
    # agree. A circle for one of the best mappings, a triangle for one of the worst, and an open square for a
    # head-to-head run
    from matplotlib.lines import Line2D
    summary = analysis["summary"]
    every_error = [error for entry in summary.values() for error in (entry["predicted"], entry["measured"])]
    low, high = log_limits(every_error, pad=1.5)
    markers = {"best": "o", "worst": "^"}
    # Each mapping's marker, its option's colour. An error below the axes' start is drawn on the edge
    for key in analysis["order"]:
        entry, color = summary[key], OPTION_COLORS[key[0]]
        kind = next((which for which in KINDS if key in analysis["picked"][key[0]][which]), None)
        ax.errorbar(max(entry["predicted"], low), max(entry["measured"], low), yerr=entry["sd"],
                    fmt=markers.get(kind, "s"), ms=8 if kind else 6, mfc=color if kind else "white", mec=color,
                    mew=1.4, ecolor=color, elinewidth=1, zorder=3)
    # The line where the machine matches the simulator, on the same log scale both ways
    ax.plot([low, high], [low, high], "--", color=MUTED, lw=1, zorder=1)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(low, high)
    ax.set_ylim(low, high)
    log_axis(ax.xaxis)
    log_axis(ax.yaxis)
    ax.set_xlabel("error predicted by the simulator from the calibration", color=MUTED)
    ax.set_ylabel(f"error measured on {plan['backend']}", color=MUTED)
    ax.set_title("Every mapping that ran (bars: ±1 standard deviation of shot noise)", color=INK, fontsize=11,
                 loc="left")
    # The legend: a colour for each option, then what each marker means
    handles = [Line2D([], [], ls="", marker="o", ms=8, color=OPTION_COLORS[name]) for name in OPTIONS]
    labels = list(OPTIONS)
    shapes = [("o", "one of the best mappings"), ("^", "one of the worst mappings")]
    if analysis["same"]:
        shapes.append(("s", "no correction on a code's readout qubit"))
    handles += [Line2D([], [], ls="", marker=marker, ms=8, mfc="white" if marker == "s" else MUTED, mec=MUTED)
                for marker, _ in shapes]
    labels += [label for _, label in shapes]
    handles.append(Line2D([], [], ls="--", color=MUTED, lw=1))
    labels.append("machine = simulator")
    ax.legend(handles, labels, frameon=False, fontsize=8, loc="lower right")
    style(ax)


def effects_panel(ax, plan, analysis):
    # How much each choice lowers the error, one row of two bars per choice: the simulator's effect (open bar) above
    # the machine's (filled, with ±1 standard deviation). First the mapping rows (each option's best mappings instead
    # of its worst), then the code rows (each code instead of no correction)
    from matplotlib.patches import Patch
    rows = [(f"best instead of worst\n{short_name(name)} mappings", name, analysis["mapping_effect"][name])
            for name in OPTIONS]
    rows += [(f"{short_name(code)} instead of\nno correction, {kind} placements", code,
              analysis["code_effect"][code, kind]) for code in CODES for kind in KINDS]
    rows_y = np.arange(len(rows))[::-1].astype(float)   # the first row on top
    height, ends = 0.38, [0.0]
    for y, (_, name, effect) in zip(rows_y, rows):
        color = OPTION_COLORS[name]
        ax.barh(y + height / 2, effect["predicted"], height * 0.92, color="white", edgecolor=color, lw=1.5, zorder=2)
        ax.barh(y - height / 2, effect["measured"], height * 0.92, color=color, zorder=2)
        ax.errorbar(effect["measured"], y - height / 2, xerr=effect["sd"], fmt="none", ecolor=INK, elinewidth=1,
                    capsize=2, zorder=3)
        end = effect["measured"] + math.copysign(effect["sd"], effect["measured"])   # the far end of the error bar
        ax.annotate(f"{effect['measured']:+.3f}", (end, y - height / 2), xytext=(4 if end >= 0 else -4, 0),
                    textcoords="offset points", ha="left" if end >= 0 else "right", va="center", fontsize=8, color=INK)
        ends += [effect["predicted"], end]
    pad = 0.25 * ((max(ends) - min(ends)) or 1)
    ax.set_xlim(min(ends) - pad, max(ends) + pad)
    ax.axvline(0, color=MUTED, lw=0.8, zorder=1)
    ax.axhline(rows_y[len(OPTIONS)] + 0.5, color=GRID, lw=1.2)   # between the mapping rows and the code rows
    ax.set_yticks(rows_y, [label for label, _, _ in rows], fontsize=9, color=INK)
    ax.set_xlabel("how much the choice lowers the error (below 0: raises it)", color=MUTED)
    ax.set_title("Picking the mapping, or using a code", color=INK, fontsize=11, loc="left")
    ax.legend([Patch(facecolor="white", edgecolor=MUTED, lw=1.5), Patch(facecolor=MUTED)],
              ["simulator (predicted)", f"{plan['backend']} (measured, ±1 sd)"], frameon=False, fontsize=8,
              loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
    style(ax, grid_axis="x")


def plot(plan, analysis, path):
    # Left: every mapping that ran, the simulator's error against the machine's (mappings_panel). Right: how much each
    # choice lowers the error, picking the mapping against using a code, on the simulator and on the machine
    # (effects_panel)
    plt = pyplot()
    fig, (left, right) = plt.subplots(1, 2, figsize=(15, 7), gridspec_kw={"width_ratios": [1, 1.2]})
    mappings_panel(left, plan, analysis)
    effects_panel(right, plan, analysis)
    fig.suptitle(f"{plan['backend']}, {gates_text(plan['gate_set'], plan['num_gates'])}: the best and worst mappings "
                 f"of no correction and the Toffoli codes, simulator against machine\n(ranked from the calibration "
                 f"taken {plan['calibration_taken'] or 'at an unknown time'}; job {plan['job_id']}, {plan['shots']} "
                 f"shots per circuit, starting in {states_text(plan['start_states'])})", color=INK)
    save_plot(fig, path)   # tight_layout leaves room for the title itself
    plt.close(fig)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(calibration_file, gate_set="y", num_gates=200, start_states=(0, 1), top=10, compare=3, head_to_head=True,
        shots=2000, backend_name="ibm_fez", account=None, seed=3, resume=False, csv_dir=CSV_DIR, image_dir=IMAGE_DIR,
        report_dir=REPORT_DIR):
    # Ranks the mappings from calibration_file, runs the best and worst of them on backend_name as one job, and writes
    # the results, the report and the plot. With resume=True, gets the results of the job submitted last instead (see
    # the settings at the bottom of the file)
    start_states = check_test(gate_set, start_states)
    check_compare(compare, top)
    if backend_name not in ("ibm_fez", "fake_fez"):
        raise ValueError(f"this script is built for Fez (its calibration file and layout), so use \"ibm_fez\" or "
                         f"\"fake_fez\", not \"{backend_name}\"")
    paths = job_paths(backend_name, gate_set, num_gates, csv_dir, image_dir, report_dir)

    # 1. Rank the mappings, submit the best and worst of them as one job, and collect its results. With resume, the
    # results of the job submitted last instead, from its saved files or else from IBM
    if resume and not backend_name.startswith("fake_"):
        plan, runs, saved = saved_job(paths)
        if not saved:
            print(f"Getting the results of job {plan['job_id']} (submitted {plan['submitted']}) from IBM Quantum")
            _, service = get_backend(backend_name, account)
            if not collect(service.job(plan["job_id"]), plan, runs, service, paths):
                return
    else:
        plan, runs, job, service = new_job(calibration_file, gate_set, num_gates, start_states, top, compare,
                                           head_to_head, shots, backend_name, account, seed, paths)
        if not collect(job, plan, runs, service, paths):
            return

    # 2. What the runs show
    analysis = analyze(plan, runs)

    # 3. The report and the plot (the CSV files were written as the job ran)
    save_report(paths["report"], report(plan, analysis, os.path.relpath(paths["image"], report_dir)))
    plot(plan, analysis, paths["image"])


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    # The ibm_fez calibration file the mappings are ranked from, downloaded from IBM Quantum (the time it was taken is
    # in its name). The machine drifts, so for the best ranking download a fresh one, save it in csvs/ and name it here
    CALIBRATION_FILE = os.path.join(CSV_DIR, "ibm_fez_calibrations_2026-11-13T16_27_59Z.csv")
    GATE_SET = "y"            # the test circuit (a key of compare_fez.py's GATE_SETS): "y" = only Y gates
    NUM_GATES = 200           # gates in the test circuit
    START_STATES = [0, 1]     # every mapping runs once from each; its error is the average over them
    TOP = 10                  # how many best and worst mappings of each option the report lists
    COMPARE = 3               # how many of each list run on the machine, as in mapping_pay_off.py's match-ups (1 to 4)
    HEAD_TO_HEAD = True       # also run no correction on the Fez qubit each code placement is read out on
    SHOTS = 2000              # shots per circuit (the first job, 44 circuits of 2000 shots, used 26 s of QPU time)
    BACKEND_NAME = "ibm_fez"  # "fake_fez" tries the whole script on your own machine, with no account or QPU time
    ACCOUNT = None            # only used if .env has no API key: name of a saved IBM account; None = default one
    SEED = 3                  # the transpiler seed, as in mapping_sweep.py and the hardware runs
    RESUME = False            # True gets the results of the job this script submitted last (its csvs/..._job.json)
                              # instead of submitting a new one, e.g. after you stopped waiting for it with Ctrl+C

    run(CALIBRATION_FILE, GATE_SET, NUM_GATES, start_states=START_STATES, top=TOP, compare=COMPARE,
        head_to_head=HEAD_TO_HEAD, shots=SHOTS, backend_name=BACKEND_NAME, account=ACCOUNT, seed=SEED, resume=RESUME)
