# mapping_sweep_hardware.py
# Three mappings of each option, picked from mapping_sweep.py's results on the Fez noise simulator, run on the real
# ibm_fez: a good one (the lowest error in the sweep), an average one (the median) and a poor one (the highest). Each
# runs the very circuit the sweep ran (the same gates, Fez qubits and transpiler settings), from the same starting
# states, and with the same number of shots on the simulator and on the machine, so the two can be compared directly:
# do the mappings that do well on the simulator also do well on the machine? A mapping the machine can't run today (a
# qubit or connection it uses is out of service) is passed over for the next one in the sweep's ranking. With a recent
# calibration file, the report also shows what the machine's own numbers predict for each circuit, which tells apart a
# mapping whose qubits have changed since the simulator's numbers (February 2025) from one the simulator gets wrong.
# All the circuits go to the machine as one job. As in mapping_hardware.py, the job's ID is saved as soon as it is
# submitted, and RESUME = True gets the results of the job this script submitted last.
#
# For the paper: already run, as the second pilot job (November 21, 2026). The daily runs use its check that the machine
# can run a circuit today (runs_on).
#
# The file is in three parts, each under a banner: 1. running the experiment (pick_mappings, simulate, new_job,
# collect), 2. working out the results (analyze), 3. writing the results (the CSV file, the report and the plot).
# run(), at the bottom, does them in order.
import math
import os
import random
from datetime import datetime, timezone

import numpy as np
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeFez
from scipy.stats import spearmanr

# The code the mapping scripts share (importing it also puts the folders of src/ the imports below come from on the
# import path), the sweep's results, and mapping_hardware.py's job files
from mapping_common import (CODES, CSV_DIR, IMAGE_DIR, OPTION_COLORS, OPTIONS, REPORT_DIR, check_test, heading,
                            mapping_cells, mapping_text, md_table, noise_simulator, placed, run_batch, save_report,
                            short_name, states_text, test_versions)
from mapping_sweep import sweep_name
from mapping_pay_off import load_sweep, ranked
from mapping_hardware import (billed_seconds, calibrated_simulator, gates_text, load_plan, load_results,
                              read_calibration, read_results, save_plan, set_aside, usable, wait_for)
from fez_common import physical_qubits, prob_one, standard_error
from hardware_common import circuit_stats, get_backend, submit
from output_tools import GRID, INK, MUTED, print_table_header, pyplot, save_plot, style, write_csv

PICKS = ("good", "average", "poor")   # each option's mappings that run: the sweep's best, median and worst
RESULT_COLUMNS = ["job_id", "backend", "option", "pick", "q0", "q1", "q2", "place_in_sweep", "mappings_in_sweep",
                  "start", "qubits_used", "measured_on", "shots", "exact_p1", "sweep_error", "simulator_ones",
                  "simulator_error", "simulator_error_sd", "calibration_error", "ones", "p1", "measured_error",
                  "measured_error_sd", "gates", "two_qubit_gates", "depth", "duration_us"]


# ==== 1. Running the experiment =======================================================================================
# The mappings picked from the sweep, their circuits (the sweep's own), the same circuits on the simulator with the
# job's shots, and the job on the machine

# ---- Picking the mappings ----

def candidates(ranking, pick):
    # The mappings to try for one pick, from the sweep's ranking [(mapping, error)], lowest error first: from the top
    # for "good", from the bottom for "poor", and outwards from the middle for "average"
    if pick == "good":
        return ranking
    if pick == "poor":
        return ranking[::-1]
    middle = (len(ranking) - 1) // 2
    return [ranking[i] for i in sorted(range(len(ranking)), key=lambda i: (abs(i - middle), i))]


def runs_on(machine, circuit):
    # Whether the machine can run a transpiled circuit as it is: every gate on qubits (and connections) its target
    # offers today. IBM leaves a real machine's faulty qubits and connections out of its target
    target = machine.target
    return all(target.instruction_supported(inst.operation.name, tuple(circuit.find_bit(q).index for q in inst.qubits))
               for inst in circuit.data if inst.operation.name != "barrier")


def pick_mappings(errors, versions, backend, seed, machine):
    # For each option, its good, average and poor mapping (see PICKS): the first one in candidates' order whose circuits
    # the machine can run today, built exactly as the sweep built them (on backend, FakeFez, with the sweep's seed).
    # versions: test_versions'. Returns {(option, pick): (mapping, its place in the sweep's ranking from 1, {start:
    # circuit})}, and the mappings passed over, [(option, pick, mapping)]
    ranking = ranked(errors)
    chosen, passed_over = {}, []
    for option in OPTIONS:
        places = {mapping: place for place, (mapping, _) in enumerate(ranking[option], 1)}
        for pick in PICKS:
            taken = {found[0] for key, found in chosen.items() if key[0] == option}
            for mapping, _ in candidates(ranking[option], pick):
                if mapping in taken:
                    continue   # already picked (only possible for an option with very few mappings)
                circuits = {bit: placed([option], mapping, plain, encoded, backend, seed)[option]
                            for bit, (_, plain, encoded) in versions.items()}
                if all(runs_on(machine, circuit) for circuit in circuits.values()):
                    chosen[option, pick] = (mapping, places[mapping], circuits)
                    break
                passed_over.append((option, pick, mapping))
            else:
                raise RuntimeError(f"none of {option}'s mappings can run on {machine.name} today")
    return chosen, passed_over


def build_runs(chosen, versions, sweep_by_state, mapping_counts, machine):
    # One run per chosen mapping and starting state, in the order they go in the job: its circuit (the sweep's own),
    # what's needed to read its result, the Fez qubits it uses (IBM runs a transpiled circuit as it is, so these are the
    # qubits it runs on), its size and length on the machine, and its error in the sweep from that starting state
    runs = []
    for (option, pick), (mapping, place, circuits) in chosen.items():
        for bit, (exact_p1, _, _) in versions.items():
            used, measured_on = physical_qubits(circuits[bit])
            runs.append(dict(option=option, pick=pick, mapping=list(mapping), place=place,
                             mappings=mapping_counts[option], start=bit, exact_p1=float(exact_p1),
                             register="out" if option in CODES else "meas", qubits_used=used,
                             measured_on=measured_on, **circuit_stats(circuits[bit], machine.target),
                             sweep_error=sweep_by_state[bit][option][mapping], circuit=circuits[bit]))
    return runs


def check_same_as_sweep(runs, sim, readout):
    # The circuits must be the sweep's own: each one's exact error on the noise simulator is checked against the
    # sweep's (its CSV file rounds them to 6 decimals). Otherwise something differs from the sweep, such as the seed
    rows = run_batch([(dict(exact_p1=run["exact_p1"]), run["circuit"]) for run in runs], sim, readout)
    off = max(abs(row["error"] - run["sweep_error"]) for row, run in zip(rows, runs))
    if off > 1e-5:
        raise RuntimeError(f"the circuits' errors differ from the sweep's by up to {off:.1e}; was the sweep run with "
                           "the same seed?")
    print(f"Checked: the circuits are the sweep's own (their errors match the sweep's to {off:.1e})")


# ---- The simulator and the machine, with the same shots ----

def simulate(runs, backend, shots, seed):
    # The same circuits on the Fez noise simulator, with as many shots as the machine gets, so both have the same shot
    # noise. Adds each run's result: simulator_ones, simulator_error and simulator_error_sd
    sim = AerSimulator.from_backend(backend)
    rng = random.Random(seed)
    for run in runs:
        counts = sim.run(run["circuit"], shots=shots, seed_simulator=rng.randrange(2**31)).result().get_counts()
        ones, zeros = prob_one(counts)
        p1 = ones / (ones + zeros)
        run.update(simulator_ones=ones, simulator_error=abs(p1 - run["exact_p1"]),
                   simulator_error_sd=standard_error(p1, shots))


def predict_from_calibration(runs, calibration_file, machine):
    # Each circuit's exact error with the noise of a real calibration file (mapping_hardware.py's calibrated simulator),
    # added to its run as calibration_error: what the machine's own numbers predict for it. None for a circuit using a
    # qubit the file has no numbers for, or a connection it doesn't list. Returns when the file was taken
    numbers, cz, lengths, taken = read_calibration(calibration_file)
    qubits, edges = usable(numbers, cz, machine)
    _, sim, readout = calibrated_simulator(numbers, cz, lengths, qubits, edges)
    rows = run_batch([(dict(exact_p1=run["exact_p1"]), run["circuit"]) for run in runs], sim, readout)
    for run, row in zip(runs, rows):
        circuit = run["circuit"]
        pairs = {tuple(sorted(circuit.find_bit(q).index for q in inst.qubits)) for inst in circuit.data
                 if len(inst.qubits) == 2 and inst.operation.name != "barrier"}
        covered = set(run["qubits_used"]) <= qubits and pairs <= edges
        run["calibration_error"] = row["error"] if covered else None
    return taken


def job_paths(backend_name, gate_set, num_gates, csv_dir=CSV_DIR, image_dir=IMAGE_DIR, report_dir=REPORT_DIR):
    # Where the job's files go, {"job", "results", "report", "image": path}, named after the backend, the gate set and
    # the number of gates
    name = f"mapping_sweep_hardware_{backend_name}_{gate_set}_{num_gates}"
    return {key: os.path.join(folder, name + suffix) for key, folder, suffix in (
        ("job", csv_dir, "_job.json"), ("results", csv_dir, ".csv"), ("report", report_dir, ".md"),
        ("image", image_dir, ".png"))}


def saved_job(paths):
    # The job this script submitted last with these settings, from its files: (plan, runs, whether its results were
    # saved too). If they were, they are read into runs
    if not os.path.exists(paths["job"]):
        raise FileNotFoundError(f"{paths['job']} doesn't exist: mapping_sweep_hardware.py hasn't submitted a job with "
                                "these settings")
    plan, runs = load_plan(paths["job"])
    return plan, runs, load_results(paths["results"], plan, runs)


def new_job(gate_set, num_gates, shots, backend_name, account, seed, calibration_file, csv_dir, paths):
    # Picks the mappings from the sweep, builds their circuits, checks they are the sweep's own, runs them on the
    # simulator, works out what the calibration file predicts for them (if one is given), and submits them to the
    # machine as one job. Returns (plan, runs, job, service), with service None on a fake backend
    print(f"Connecting to {backend_name}...")
    machine, service = get_backend(backend_name, account)
    errors, start_states, sweep_by_state = load_sweep(gate_set, num_gates, csv_dir)
    check_test(gate_set, start_states)
    backend = FakeFez()   # the sweep's simulator: the circuits are built on it, exactly as the sweep built them
    versions = test_versions(gate_set, num_gates, seed, start_states)
    chosen, passed_over = pick_mappings(errors, versions, backend, seed, machine)
    runs = build_runs(chosen, versions, sweep_by_state, {name: len(errors[name]) for name in OPTIONS}, machine)
    check_same_as_sweep(runs, *noise_simulator(backend))
    print(f"Running the {len(runs)} circuits on the simulator, {shots} shots each")
    simulate(runs, backend, shots, seed)
    taken = predict_from_calibration(runs, calibration_file, machine) if calibration_file else None
    if service is not None and os.path.exists(paths["job"]):   # (a fake backend's files are just replaced)
        set_aside(paths, ("job", "results"))
    print_plan(runs, shots, machine, passed_over)

    print(f"\nSubmitting {len(runs)} circuits x {shots} shots to {machine.name}"
          + (" (a fake backend, so it runs on this computer and uses no QPU time)" if service is None else ""))
    job = submit(runs, machine, shots)
    plan = dict(job_id=job.job_id(), backend=machine.name,
                submitted=datetime.now(timezone.utc).isoformat(timespec="seconds"), gate_set=gate_set,
                num_gates=num_gates, start_states=list(start_states), shots=shots, seed=seed,
                sweep=f"{sweep_name(gate_set, num_gates)}.csv",
                calibration_file=os.path.basename(calibration_file) if calibration_file else None,
                calibration_taken=taken.strftime("%Y-%m-%d %H:%M UTC") if taken else None,
                passed_over=[[option, pick, list(mapping)] for option, pick, mapping in passed_over])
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
    write_csv(paths["results"], RESULT_COLUMNS, result_rows(plan, runs))
    if service is not None:
        plan["qpu_seconds_used"] = used = billed_seconds(job)
        print(f"IBM charged {used:.1f} s of QPU time for the job" if used else
              "IBM hasn't reported the job's QPU time yet (see the Workloads page on IBM Quantum)")
    save_plan(paths["job"], plan, runs)
    return True


# ==== 2. Working out the results ======================================================================================
# Each mapping's errors, averaged over the starting states, and whether the machine puts them in the simulator's order

def mapping_results(runs):
    # Each mapping's errors averaged over the starting states, {(option, pick): {...}}: the sweep's (exact), and the
    # simulator's and the machine's with the job's shots, each of those two with its standard deviation from shot
    # noise. Also the mapping, its place in the sweep's ranking, and the Fez qubits it ran on
    grouped = {}
    for run in runs:
        grouped.setdefault((run["option"], run["pick"]), []).append(run)
    results = {}
    for key, mine in grouped.items():
        count = len(mine)
        results[key] = dict(mapping=tuple(mine[0]["mapping"]), place=mine[0]["place"], mappings=mine[0]["mappings"],
                            sweep=sum(run["sweep_error"] for run in mine) / count,
                            simulator=sum(run["simulator_error"] for run in mine) / count,
                            simulator_sd=math.sqrt(sum(run["simulator_error_sd"] ** 2 for run in mine)) / count,
                            calibration=(None if any(run.get("calibration_error") is None for run in mine) else
                                         sum(run["calibration_error"] for run in mine) / count),
                            machine=sum(run["error"] for run in mine) / count,
                            machine_sd=math.sqrt(sum(run["error_sd"] ** 2 for run in mine)) / count,
                            qubits_used=sorted({q for run in mine for q in run["qubits_used"]}),
                            measured_on=sorted({run["measured_on"] for run in mine}))
    return results


def analyze(plan, runs):
    # Everything the report and the plot show: each mapping's errors (mapping_results), and for each option, the order
    # its three mappings come in on the machine and how far apart its good and poor mappings are, on the simulator and
    # on the machine. Also how alike the machine's order of all the mappings is to the sweep's, to the simulator's with
    # the job's shots, and to the calibration file's (Spearman: 1 = the same order, 0 = unrelated; None without a
    # prediction for every mapping)
    results = mapping_results(runs)
    options = {}
    for option in OPTIONS:
        mine = {pick: results[option, pick] for pick in PICKS}
        order = sorted(PICKS, key=lambda pick: mine[pick]["machine"])
        options[option] = dict(order=order, same_order=order == list(PICKS),
                               gap_sweep=mine["poor"]["sweep"] - mine["good"]["sweep"],
                               gap_machine=mine["poor"]["machine"] - mine["good"]["machine"],
                               gap_sd=math.hypot(mine["poor"]["machine_sd"], mine["good"]["machine_sd"]))
    sweep = [result["sweep"] for result in results.values()]
    calibration = [result["calibration"] for result in results.values()]
    machine = [result["machine"] for result in results.values()]
    return dict(results=results, options=options,
                rho_machine=float(spearmanr(sweep, machine).statistic),
                rho_simulator=float(spearmanr(sweep, [result["simulator"] for result in results.values()]).statistic),
                rho_calibration=(None if None in calibration else float(spearmanr(calibration, machine).statistic)),
                typical_sd=float(np.median([result["machine_sd"] for result in results.values()])))


# ==== 3. Writing the results ==========================================================================================
# The printed plan, the CSV file, the report and the plot

def print_plan(runs, shots, machine, passed_over):
    # The circuits about to be submitted: each mapping, its place in the sweep's ranking, the Fez qubits it uses and its
    # error in the sweep from each starting state. Then any mapping passed over because the machine can't run it
    print(f"\n{len(runs)} circuits to run on {machine.name}, {shots} shots each (the sweep's error from each starting "
          "state):")
    print_table_header(f"  {'option':<22}{'pick':<9}{'mapping':<18}{'place in sweep':>16}{'Fez qubits used':>20}"
                       f"{'sweep error':>18}")
    grouped = {}
    for run in runs:
        grouped.setdefault((run["option"], run["pick"]), []).append(run)
    for (option, pick), mine in grouped.items():
        first = mine[0]
        place = f"{first['place']} of {first['mappings']}"
        errors = " / ".join(f"{run['sweep_error']:.4f}" for run in mine)
        print(f"  {option:<22}{pick:<9}{mapping_text(first['mapping']):<18}{place:>16}"
              f"{', '.join(map(str, first['qubits_used'])):>20}{errors:>18}")
    for option, pick, mapping in passed_over:
        print(f"  Passed over for {short_name(option)}'s {pick} mapping: {mapping_text(mapping)} (the machine can't "
              "run it today)")


def result_rows(plan, runs):
    # The results CSV file: a row per circuit that ran, with its error in the sweep, on the simulator and on the machine
    return [[plan["job_id"], plan["backend"], run["option"], run["pick"], *mapping_cells(run["mapping"]), run["place"],
             run["mappings"], run["start"], " ".join(map(str, run["qubits_used"])), run["measured_on"], run["shots"],
             round(run["exact_p1"], 6), round(run["sweep_error"], 6), run["simulator_ones"],
             round(run["simulator_error"], 6), round(run["simulator_error_sd"], 6),
             "" if run.get("calibration_error") is None else round(run["calibration_error"], 6), run["ones"],
             round(run["p1"], 6),
             round(run["error"], 6), round(run["error_sd"], 6), run["gates"], run["two_qubit_gates"], run["depth"],
             run.get("duration_us", "")] for run in runs]


def answer_lines(analysis):
    # The answer in a few lines: for each option, its three mappings' errors on the machine and whether they come in the
    # sweep's order, then how alike the two orders of all the mappings are
    lines = []
    for option in OPTIONS:
        info, results = analysis["options"][option], analysis["results"]
        errors = ", ".join(f"{pick} {results[option, pick]['machine']:.3f}" for pick in PICKS)
        order = ("the same order as on the simulator" if info["same_order"] else
                 f"in the order {', '.join(info['order'])}, lowest first")
        lines.append(f"- **{heading(short_name(option))}:** on the machine, {errors} ({order}). From the good mapping "
                     f"to the poor one, the error rose by {info['gap_sweep']:.3f} in the sweep and by "
                     f"{info['gap_machine']:+.3f} ± {info['gap_sd']:.3f} on the machine.")
    count = len(analysis["results"])
    lines.append(f"- Rank correlation between the sweep's errors and the machine's, over all {count} mappings: "
                 f"{analysis['rho_machine']:.2f} (1 = the same order, 0 = unrelated). Between the sweep and the "
                 f"simulator with the same shots: {analysis['rho_simulator']:.2f}.")
    if analysis["rho_calibration"] is not None:
        lines.append("- Between the calibration file's predictions and the machine: "
                     f"{analysis['rho_calibration']:.2f}.")
    return lines


def report(plan, analysis, image_path):
    # The results as Markdown. image_path is the plot's path from the report's folder
    states, results = states_text(plan["start_states"]), analysis["results"]
    machine = plan["backend"] if plan["backend"].startswith("fake_") else f"the real {plan['backend']}"
    lines = [f"# Good, average and poor mappings from the sweep, on {machine}: "
             f"{gates_text(plan['gate_set'], plan['num_gates'])}", "",
             f"Job `{plan['job_id']}`, submitted {plan['submitted']} (UTC): {2 * len(results)} circuits of "
             f"{plan['shots']} shots each. For each option, three mappings from `csvs/{plan['sweep']}` "
             "(mapping_sweep.py, on the Fez noise simulator): a good one (the lowest error in the sweep), an average "
             "one (the median) and a poor one (the highest). Each ran the sweep's own circuit, starting once in each "
             f"of {states}, on the simulator and on the machine with the same number of shots.", "",
             f"An error is the chance of reading the wrong answer, averaged over {states}. With {plan['shots']} shots, "
             f"each error has shot noise of about ±{analysis['typical_sd']:.3f} (one standard deviation), so smaller "
             "differences aren't clear.", "",
             f"![simulator vs machine]({image_path})", "", "## In short", ""] + answer_lines(analysis) + [""]

    # Every mapping's errors side by side
    rows = [[short_name(option), pick, mapping_text(result["mapping"]), f"{result['place']} of {result['mappings']}",
             ", ".join(map(str, result["qubits_used"])), "/".join(map(str, result["measured_on"])),
             f"{result['sweep']:.4f}", f"{result['simulator']:.4f} ± {result['simulator_sd']:.4f}",
             "-" if result["calibration"] is None else f"{result['calibration']:.4f}",
             f"{result['machine']:.4f} ± {result['machine_sd']:.4f}"]
            for (option, pick), result in results.items()]
    calibration = (f"`{plan['calibration_file']}` (taken {plan['calibration_taken']})"
                   if plan["calibration_file"] else "no calibration file")
    lines += ["## Each mapping", "",
              "The sweep's error is exact (no shots). The simulator and the machine ran the same circuits with the "
              "same shots. The calibration column is each circuit's exact error with the noise of the machine's own "
              f"numbers, from {calibration}.", ""]
    lines += md_table(["option", "pick", "mapping", "place in the sweep", "ran on Fez qubits", "read out on",
                       "sweep (exact)", "simulator", "calibration", "machine"], rows, "<<<><>>>>>") + [""]
    if plan["passed_over"]:
        lines += ["Passed over, since the machine couldn't run them: "
                  + "; ".join(f"{mapping_text(mapping)} for {short_name(option)}'s {pick} mapping"
                              for option, pick, mapping in plan["passed_over"]) + ".", ""]

    # The QPU time, and what one job can't show
    used = plan.get("qpu_seconds_used")
    lines += ["## QPU time", "",
              "Run on this computer's simulator (a fake backend), so it used no QPU time."
              if plan["backend"].startswith("fake_") else
              f"IBM charged {used:.1f} s of QPU time for the job." if used else
              "IBM hadn't reported the job's QPU time when its results came back (see the Workloads page on IBM "
              "Quantum).", ""]
    lines += ["## What this can't show", "",
              "- One job, on one day, and three mappings per option. The machine's qubits drift from day to day.",
              "- The sweep's simulator builds its noise from FakeFez's numbers, which are from February 2025, so a "
              "mapping can do differently on the machine because its qubits have changed since, not only because the "
              "simulator leaves something out. The calibration column shows what the machine's numbers on the day "
              "predict, and mapping_hardware.py ranks the mappings from a recent calibration file instead."]
    return "\n".join(lines) + "\n"


def plot(plan, analysis, path):
    # Each option's good, average and poor mapping side by side: the error on the simulator (hollow dot) and on the
    # machine (filled dot), each with ±1 standard deviation of shot noise, the sweep's exact error (a dash), and what
    # the calibration file predicts (a cross)
    from matplotlib.lines import Line2D
    plt = pyplot()
    fig, ax = plt.subplots(figsize=(12, 6.5))
    results, positions, labels = analysis["results"], [], []
    for option_index, option in enumerate(OPTIONS):
        color = OPTION_COLORS[option]
        for pick_index, pick in enumerate(PICKS):
            # One mapping's column: the sweep's dash, the two dots either side of the middle, and the cross
            result, x = results[option, pick], option_index * (len(PICKS) + 1) + pick_index
            ax.plot([x - 0.35, x + 0.35], [result["sweep"]] * 2, color=MUTED, lw=1.5, zorder=1)
            ax.errorbar(x - 0.15, result["simulator"], yerr=result["simulator_sd"], fmt="o", ms=8, mfc="white",
                        mec=color, mew=1.5, ecolor=color, elinewidth=1, capsize=2, zorder=3)
            ax.errorbar(x + 0.15, result["machine"], yerr=result["machine_sd"], fmt="o", ms=8, color=color,
                        mec="white", mew=0.8, ecolor=INK, elinewidth=1, capsize=2, zorder=3)
            if result["calibration"] is not None:
                ax.plot(x, result["calibration"], "x", ms=8, mew=2, color=INK, zorder=4)
            positions.append(x)
            labels.append(f"{pick}\n{mapping_text(result['mapping'])}")
        # The option's name over its three columns, and a line between it and the option before
        ax.text(option_index * (len(PICKS) + 1) + 1, 1.02, option, transform=ax.get_xaxis_transform(), ha="center",
                color=color, fontsize=10)
        if option_index:
            ax.axvline(option_index * (len(PICKS) + 1) - 1, color=GRID, lw=1)
    ax.set_xticks(positions, labels, fontsize=8, color=INK)
    ax.set_ylim(bottom=0)
    ax.set_ylabel("logical error", color=MUTED)
    # The legend, under the plot
    handles = [Line2D([], [], ls="", marker="o", ms=8, mfc="white", mec=INK, mew=1.5),
               Line2D([], [], ls="", marker="o", ms=8, color=INK),
               Line2D([], [], color=MUTED, lw=1.5)]
    labels = [f"simulator ({plan['shots']} shots)", f"{plan['backend']} ({plan['shots']} shots)",
              "sweep (exact, no shots)"]
    if plan["calibration_file"]:
        handles.append(Line2D([], [], ls="", marker="x", ms=8, mew=2, color=INK))
        labels.append(f"predicted from the calibration taken {plan['calibration_taken']}")
    ax.legend(handles, labels, frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12),
              ncol=len(labels))
    fig.suptitle(f"{plan['backend']}, {gates_text(plan['gate_set'], plan['num_gates'])}: good, average and poor "
                 f"mappings from the sweep, simulator against machine\n(job {plan['job_id']}, starting in "
                 f"{states_text(plan['start_states'])}, ±1 sd of shot noise)", color=INK)
    style(ax, grid_axis="y")
    save_plot(fig, path)
    plt.close(fig)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(gate_set="y", num_gates=500, shots=4000, backend_name="ibm_fez", account=None, seed=3, calibration_file=None,
        resume=False, csv_dir=CSV_DIR, image_dir=IMAGE_DIR, report_dir=REPORT_DIR):
    # Picks each option's good, average and poor mapping from the sweep of gate_set at num_gates (it must have been run
    # with the same seed), runs them on the simulator and on backend_name with shots shots each, and writes the
    # results, the report and the plot. calibration_file: a real calibration file whose predictions the report also
    # shows (None leaves them out). With resume=True, gets the results of the job submitted last instead
    if backend_name not in ("ibm_fez", "fake_fez"):
        raise ValueError(f"the sweep's mappings are Fez qubits, so use \"ibm_fez\" or \"fake_fez\", not "
                         f"\"{backend_name}\"")
    paths = job_paths(backend_name, gate_set, num_gates, csv_dir, image_dir, report_dir)

    # 1. Pick the mappings, run them on the simulator, submit them to the machine as one job, and collect its results.
    # With resume, the results of the job submitted last instead, from its saved files or else from IBM
    if resume and not backend_name.startswith("fake_"):
        plan, runs, saved = saved_job(paths)
        if not saved:
            print(f"Getting the results of job {plan['job_id']} (submitted {plan['submitted']}) from IBM Quantum")
            _, service = get_backend(backend_name, account)
            if not collect(service.job(plan["job_id"]), plan, runs, service, paths):
                return
    else:
        plan, runs, job, service = new_job(gate_set, num_gates, shots, backend_name, account, seed, calibration_file,
                                           csv_dir, paths)
        if not collect(job, plan, runs, service, paths):
            return

    # 2. Each mapping's errors, and whether the machine keeps the simulator's order
    analysis = analyze(plan, runs)

    # 3. The report and the plot (the CSV file was written as the job's results came in)
    save_report(paths["report"], report(plan, analysis, os.path.relpath(paths["image"], report_dir)))
    plot(plan, analysis, paths["image"])


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    GATE_SET = "y"            # the sweep to pick from: csvs/mapping_sweep_<GATE_SET>_<NUM_GATES>.csv (mapping_sweep.py)
    NUM_GATES = 500           # the circuits run with this many gates, as in the sweep
    SHOTS = 4000              # shots per circuit, on the simulator and the machine alike. 18 circuits of 4000 shots
                              # come to about 21 s of QPU time (IBM's quick rule says 27 s at most)
    BACKEND_NAME = "ibm_fez"  # "fake_fez" tries the whole script on your own machine, with no account or QPU time
    ACCOUNT = None            # only used if .env has no API key: name of a saved IBM account; None = default one
    SEED = 3                  # the sweep's transpiler seed (it must match), and the simulator's shots' seed
    # A real ibm_fez calibration file, downloaded from IBM Quantum: the report also shows what its numbers predict for
    # each circuit. The machine drifts, so download a fresh one just before submitting. None leaves it out
    CALIBRATION_FILE = os.path.join(CSV_DIR, "ibm_fez_calibrations_2026-11-21T02_37_28Z.csv")
    RESUME = False            # True gets the results of the job this script submitted last (its csvs/..._job.json)
                              # instead of submitting a new one, e.g. after you stopped waiting for it with Ctrl+C

    run(GATE_SET, NUM_GATES, shots=SHOTS, backend_name=BACKEND_NAME, account=ACCOUNT, seed=SEED,
        calibration_file=CALIBRATION_FILE, resume=RESUME)
