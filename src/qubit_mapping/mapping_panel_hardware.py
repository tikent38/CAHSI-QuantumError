# mapping_panel_hardware.py
# The mapping experiment, run on a real IBM machine (ibm_fez by default, or ibm_kingston) again and again on different
# days, to answer what one job can't: how well does a simulation built from the machine's own calibration, taken just
# before a run, predict the machine, and how quickly does that go stale? Does IBM's own noise model, the one that ships
# with Qiskit (FakeFez's numbers, from February 2025), predict anything? From how many gates on does a code beat no
# correction on the same qubit (break-even)? And how do the calibration's own picks compare with Qiskit's?
#
# For the paper: this is where its hardware data comes from. It is run on the run days, for one machine at a time, and
# panel_analysis.py answers all five of the paper's research questions from the runs it saves.
#
# Every run ranks every mapping (no correction on each qubit, the bit-flip and phase-flip Toffoli codes on each
# placement) by the error the noise simulator predicts for it from that day's calibration, as in mapping_hardware.py,
# and takes the calibration's picks from the ranking (best_picks): the best qubit for no correction, the PROTECTING
# best placements of each code that are read out on that very qubit (so the code protects it, and can be set against
# no correction on it), and each code's best placement anywhere, with no correction on the qubit it is read out on.
# These run at every length in LENGTHS, so the codes can be set against no correction as the circuit gets longer.
#
# The panel is picked on the first run and runs again on every run after it, so the same mappings can be compared from
# day to day: that day's calibration picks (labelled "on <day>"), each option on the qubits Qiskit picked for it that
# day (see qiskit_picks), and PER_OPTION mappings of each option spread evenly from the best to the worst of the
# ranking, at NUM_GATES gates. The spread is what the correlations and the split of the spread are worked out over: the
# ends of a ranking are where a calibration's mistakes collect (mapping_hardware.py's first job: qubits whose numbers
# were off by the time the job ran), and a correlation needs the middle too. With HEAD_TO_HEAD, no correction also runs
# on the qubit each code placement is read out on, so every code can be compared with no correction on the same qubit.
#
# Every run:
#   - saves the machine's calibration just before submitting (calibration_snapshot.py), and ranks every mapping from it
#   - runs the panel, and on top of it that day's picks, labelled "today": the calibration's and Qiskit's (a mapping
#     that is both runs once, with both labels)
#   - works out from how many gates on that day's calibration predicts each of its code picks beats no correction, and
#     runs the pick, and no correction on its qubit, at that length too (PREDICT_BREAK_EVEN)
#   - runs four of Fez's placements at 800 and 1600 gates as well, for break-evens past 400 (FAR_MAPPINGS, FAR_LENGTHS)
#   - runs the probe: the test circuit's gates on every qubit at once with no code, a few circuits in all, to find out
#     whether so small a run can predict the break-evens (PROBE; probe_model.py has the math). It runs on half the chip
#     at a time too, so that no qubit's neighbours are busy (HALF_PROBE), and at 20, 50 and 100 gates, to find out how
#     short a probe can be (SHORT_PROBE_LENGTHS)
#   - predicts every circuit's error two ways: from that day's calibration, and from IBM's noise model as it ships
#     (FakeFez or FakeKingston, whose numbers are many months old), so every run shows how far each can be trusted
#   - leaves out any mapping the machine can't run today (a qubit or connection out of service)
#   - submits everything as one job, keeps the job's plan, its circuits (QPY) and its results in a folder of its own
#     under panel_runs/, writes a short report and plot for that run, and rebuilds the panel's all_runs.csv (and
#     all_probes.csv, the probe's)
#
# Each run's report covers that run alone. Comparing runs (how quickly a calibration stops predicting, and how much of
# the spread comes from the mapping, the code and the day) needs several of them, and all_runs.csv has them all.
#
# The file is in three parts, each under a banner: 1. running the experiment (pick_panel, todays_runs, new_job,
# collect), 2. working out the results (analyze), 3. writing the results (the CSV files, the report and the plot).
# run(), at the bottom, does them in order.
import json
import os
import re
from datetime import datetime, timezone

import numpy as np
from qiskit import QuantumCircuit, qpy, transpile
from qiskit.quantum_info import Statevector
from qiskit.transpiler import PassManager
from qiskit.transpiler.passes import VF2PostLayout
from scipy.stats import spearmanr

# The code the mapping scripts share (importing it also puts the folders of src/ the imports below come from on the
# import path), mapping_pay_off.py's ranking, mapping_hardware.py's calibrated simulator and job files, and
# mapping_sweep_hardware.py's check that the machine can run a circuit today
from mapping_common import (CODES, HERE, OPTION_COLORS, OPTIONS, check_test, log_axis, log_limits, mapping_cells,
                            mapping_circuits, mapping_text, md_table, measured_qubit, noise_simulator, placed,
                            run_batch, save_report, short_name, states_text, test_versions)
from mapping_pay_off import average_states, curves, gate_section, ranked
from mapping_hardware import (billed_seconds, calibrated_simulator, gates_text, load_plan, load_results, predict_all,
                              read_calibration, read_results, save_plan, split_spread, usable, wait_for)
from mapping_sweep_hardware import runs_on
from calibration_snapshot import CALIBRATION_DIR, fetch_properties, save_calibration, taken_time
from compare_fez import GATE_SETS, test_circuit
from fez_common import DEFAULT_DATA_QUBITS, machine_gates, physical_qubits, working_coupling_map, working_target
from probe_model import BASES, MODEL_GRID, crossing, fit_rates, predict_break_even
from hardware_common import circuit_stats, get_backend, submit
from output_tools import INK, MUTED, print_table_header, pyplot, read_csv, save_plot, style, write_csv, write_text

PANEL_ROOT = os.path.join(HERE, "panel_runs")
# Qiskit's own limits on VF2PostLayout's search at its default optimization level (2)
VF2_LIMITS = dict(call_limit=50_000, max_trials=2_500)
# About how much QPU time IBM charges per shot, from the two mapping jobs (26 s for 88,000 shots, 22 s for 72,000)
SECONDS_PER_SHOT = 0.0003
QISKIT_TODAY = "Qiskit's pick today"   # the label of a mapping Qiskit picked today
BOOTSTRAP_DRAWS = 2000                 # how many times rank_correlation resamples the mappings for its 95% range
# The columns of the CSV files a run writes: its results (a row per circuit), the panel (a row per mapping), the day's
# ranking (a row per mapping on the chip) and the probe (a row per circuit and qubit)
RESULT_COLUMNS = ["submitted", "job_id", "backend", "calibration_file", "calibration_age_hours", "option", "q0", "q1",
                  "q2", "why", "num_gates", "start", "qubits_used", "measured_on", "chain_qubits", "shots", "ones",
                  "p1", "exact_p1", "measured_error", "measured_error_sd", "predicted_error", "model_error", "gates",
                  "two_qubit_gates", "depth", "duration_us"]
PANEL_COLUMNS = ["option", "q0", "q1", "q2", "why", "lengths", "predicted_error_when_picked"]
RANKING_COLUMNS = ["option", "q0", "q1", "q2", "measured_on", "predicted_error"]
PROBE_COLUMNS = ["submitted", "job_id", "backend", "calibration_file", "qubit", "basis", "num_gates", "start", "shots",
                 "ones", "p1", "exact_p1", "measured_error", "measured_error_sd", "driven"]
# The calibration's code picks, by the start of their labels: each runs at the length today's calibration predicts it
# breaks even at, too
CALIBRATION_PICKS = ("protects best qubit", "best anywhere")
# The numbers of gates the predicted break-even is looked for at: the error curves are worked out at each, and where
# they cross is read off the straight line between the two either side. A break-even past the last doesn't run
BREAK_EVEN_GRID = (*range(0, 100, 10), *range(100, 300, 25), *range(300, 1001, 50))
# The code placements that also run at FAR_LENGTHS (800 and 1600 gates), with no correction on the qubits they are read
# out on, by machine. The runs up to 2026-12-30 stopped at 400 gates, and 33 of Fez's 40 code results hadn't broken even
# by then, so nothing could be checked against a break-even further out. These four were picked that day, before any had
# run past 400 gates, from the placements Fez runs every time: each code's on qubits 7, 8 and 9, whose own errors,
# carried on, put the break-even between 400 and 1600 gates in 3 of the 4 runs, and each code's best placement anywhere
# on day 1, so that not all of them are read out on qubit 9. Kingston has none: its codes break even by 400 gates, or
# look like they never will
FAR_MAPPINGS = {"fez": [("bit-flip, Toffoli", (7, 8, 9)), ("phase-flip, Toffoli", (7, 8, 9)),
                        ("bit-flip, Toffoli", (145, 146, 144)), ("phase-flip, Toffoli", (141, 140, 142))]}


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
            print(f"Note: Qiskit picks {mapping_text(mapping)} for {option}, which uses a qubit today's calibration "
                  "has no numbers for, so it doesn't run")
    return picks


# ---- The mappings to run, and why ----
# A set of mappings to run is {(option, mapping): {"why": [labels], "lengths": {numbers of gates}}}

def add(chosen, key, why, lengths):
    # Puts key, (option, mapping), in chosen with the label why at the given lengths, or if it is there already, adds
    # the label (once) and the lengths
    entry = chosen.setdefault(key, dict(why=[], lengths=set()))
    if why not in entry["why"]:
        entry["why"].append(why)
    entry["lengths"] |= set(lengths)


def add_same_qubit(chosen, code, mapping, qubit, lengths):
    # No correction on qubit, the qubit the code mapping is read out on, at the code's lengths. Labelled as being there
    # for the code only if nothing else put it there
    key = (OPTIONS[0], (qubit,))
    if key in chosen:
        chosen[key]["lengths"] |= set(lengths)
    else:
        add(chosen, key, f"same qubit as {short_name(code)} {mapping_text(mapping)}", lengths)


def with_head_to_head(chosen, measured, versions, backend, seed):
    # chosen with, for each code mapping in it, no correction on the Fez qubit that mapping is read out on, at the same
    # lengths, so the code can be compared with no correction on the very same qubit. measured: the readout qubits from
    # the day's ranking ({(option, mapping): qubit}); a mapping it doesn't have is placed to find out
    _, plain, encoded = versions[min(versions)]
    for (option, mapping), entry in list(chosen.items()):
        if option in CODES:
            qubit = measured.get((option, mapping))
            if qubit is None:
                qubit = measured_qubit(placed([option], mapping, plain, encoded, backend, seed)[option])
            add_same_qubit(chosen, option, mapping, qubit, entry["lengths"])
    return chosen


def rank_today(settings, backend, sim, readout, qubits):
    # Every mapping's error as today's calibration predicts it at NUM_GATES (averaged over the starting states), and
    # the qubit each is read out on: ({option: {mapping: error}}, {(option, mapping): qubit})
    print(f"\nRanking every mapping by the error today's calibration predicts at {settings['num_gates']} gates (this "
          "takes a few minutes):")
    by_state, measured = predict_all(settings["gate_set"], settings["num_gates"], settings["seed"],
                                     tuple(settings["start_states"]), backend, sim, readout, qubits)
    return average_states(by_state), measured


def best_picks(errors, measured, protecting, lengths, tag):
    # The calibration's own picks from one day's ranking (errors and measured, from rank_today), each at every length
    # in lengths: the best qubit for no correction; the protecting best placements of each code that are read out on
    # that qubit; and each code's best placement anywhere, with no correction on the qubit it is read out on. tag
    # ("today", or "on <day>") goes in their labels. Returns them as a set of mappings to run
    ranking = ranked(errors)
    best = ranking[OPTIONS[0]][0][0]
    chosen = {}
    add(chosen, (OPTIONS[0], best), f"best qubit {tag}", lengths)
    for code in CODES:
        mine = [mapping for mapping, _ in ranking[code] if measured[code, mapping] == best[0]][:protecting]
        if len(mine) < protecting:
            print(f"Note: only {len(mine)} {short_name(code)} placements are read out on qubit {best[0]}, the best "
                  f"qubit {tag}")
        for place, mapping in enumerate(mine, 1):
            add(chosen, (code, mapping), f"protects best qubit {tag} ({place})", lengths)
        anywhere = ranking[code][0][0]
        add(chosen, (code, anywhere), f"best anywhere {tag}", lengths)
        add_same_qubit(chosen, code, anywhere, measured[code, anywhere], lengths)
    return chosen


# ---- Picking the panel ----

def spread_evenly(ranking, count):
    # count entries of ranking (lowest error first) spread evenly over it: the middle of each of count equal slices, so
    # the panel covers the whole range without taking the very ends
    if count >= len(ranking):
        return list(ranking)
    return [ranking[int((i + 0.5) * len(ranking) / count)] for i in range(count)]


def pick_panel(settings, errors, measured, picks, versions, backend, taken):
    # The panel, from the day's ranking (rank_today): the calibration's picks (best_picks, labelled with the day), each
    # option on Qiskit's pick that day (picks), PER_OPTION of each option spread evenly over the ranking at NUM_GATES,
    # and with HEAD_TO_HEAD no correction on the qubit each code mapping is read out on. Returns the panel as it is
    # saved: the settings, and [{option, mapping, why, lengths, predicted}], predicted being the error the day's
    # calibration predicts at NUM_GATES (averaged over the starting states; None for a mapping outside the ranking)
    day = f"on {taken:%Y-%m-%d}"
    main = [settings["num_gates"]]
    chosen = best_picks(errors, measured, settings["protecting"], settings["lengths"], day)
    for option, mapping in picks.items():
        add(chosen, (option, mapping), f"Qiskit's pick {day}", main)
    ranking = ranked(errors)
    count = settings["per_option"]
    for option in OPTIONS:
        for place, (mapping, _) in enumerate(spread_evenly(ranking[option], count), 1):
            add(chosen, (option, mapping), f"spread {place} of {count}", main)
    if settings["head_to_head"]:
        chosen = with_head_to_head(chosen, measured, versions, backend, settings["seed"])
    mappings = [dict(option=option, mapping=list(mapping), why=entry["why"], lengths=sorted(entry["lengths"]),
                     predicted=errors[option].get(mapping)) for (option, mapping), entry in chosen.items()]
    return dict(settings, picked=datetime.now(timezone.utc).isoformat(timespec="seconds"), mappings=mappings)


def load_panel(path, settings):
    # The panel saved earlier. Its test circuit must be this run's: the same starting states and transpiler seed (the
    # gate set and number of gates are in its folder's name). The other settings only matter when a panel is picked
    with open(path) as f:
        panel = json.load(f)
    for key in ("start_states", "seed"):
        if panel[key] != settings[key]:
            raise ValueError(f"the panel in {path} was picked with {key} = {panel[key]}, not {settings[key]}: change "
                             "it back, or set NEW_PANEL = True to pick a new panel")
    for key in ("per_option", "head_to_head"):
        if panel.get(key) != settings[key]:
            print(f"Note: the panel was picked with {key.upper()} = {panel.get(key)}; the panel keeps that, and the "
                  f"setting ({settings[key]}) only changes today's picks and a new panel")
    for key in ("protecting", "lengths"):
        if panel.get(key) != settings[key]:
            print(f"Note: the panel was picked with {key.upper()} = {panel.get(key)}; today's setting "
                  f"({settings[key]}) applies to the panel's calibration picks too (it can only leave some out)")
    return panel


# ---- Today's runs ----

def todays_mappings(panel, daily, picks, measured, versions, backend, settings):
    # Every mapping to run today, as a set of mappings to run: the panel's; the calibration's picks today (daily, from
    # best_picks); each option on Qiskit's pick today (picks), at NUM_GATES; and with HEAD_TO_HEAD, no correction on
    # the qubit each code mapping is read out on. A mapping that is in more than one of these runs once, with every
    # label. The panel's calibration picks run only at lengths still in LENGTHS, and only its protecting
    # placements numbered up to PROTECTING, so cutting either setting makes every run cheaper (see the settings at the
    # bottom)
    chosen = {}
    for entry in panel["mappings"]:
        lengths = [length for length in entry.get("lengths", [panel["num_gates"]])
                   if length in settings["lengths"] or length == panel["num_gates"]]
        for why in entry["why"]:
            place = re.search(r"\((\d+)\)$", why)   # a protecting placement's number, e.g. the 2 in "... (2)"
            if why.startswith("protects best qubit") and place and int(place.group(1)) > settings["protecting"]:
                continue
            add(chosen, (entry["option"], tuple(entry["mapping"])), why, lengths)
    for key, entry in daily.items():
        for why in entry["why"]:
            add(chosen, key, why, entry["lengths"])
    for option, mapping in picks.items():
        add(chosen, (option, mapping), QISKIT_TODAY, [settings["num_gates"]])
    if settings["head_to_head"]:
        chosen = with_head_to_head(chosen, measured, versions, backend, settings["seed"])
    return chosen


# ---- The predicted break-even ----

def predicted_break_evens(chosen, measured, settings, simulators):
    # Where each prediction says each of the calibration's code picks in chosen (today's, and the panel's from the day
    # it was picked) starts to beat no correction on the qubit it is read out on today (measured, from rank_today):
    # both errors over BREAK_EVEN_GRID (mapping_pay_off.py's curves, averaged over the starting states), and where
    # they cross. simulators: {name: (backend, sim, readout)}, for today's calibration ("calibration") and IBM's model
    # ("model"). Returns [{option, mapping, qubit, name: number of gates or None (see crossing), runs_at}], runs_at
    # being the calibration's break-even rounded to whole rounds of the gate set, or None if it doesn't run (the code
    # is predicted lower from the start, or not lower by the end of BREAK_EVEN_GRID)
    kind, gates = GATE_SETS[settings["gate_set"]]
    if kind != "repeating":
        print(f"Note: gate set '{settings['gate_set']}' is random, so its error curves can't be worked out by "
              "repeating one round, and no predicted break-even runs")
        return []
    period = len(gates)   # how many gates one round of the gate set has: a circuit can only be cut between rounds
    grid = [num_gates for num_gates in BREAK_EVEN_GRID if num_gates % period == 0]
    picks = [key for key, entry in chosen.items()
             if key[0] in CODES and key in measured and any(why.startswith(CALIBRATION_PICKS) for why in entry["why"])]
    partner = {key: (OPTIONS[0], (measured[key],)) for key in picks}   # no correction on each pick's readout qubit
    mappings = list(dict.fromkeys([*picks, *partner.values()]))
    start_states = tuple(settings["start_states"])
    found = [dict(option=option, mapping=list(mapping), qubit=measured[option, mapping]) for option, mapping in picks]
    # On each simulator, both sides' errors at every length in the grid, and where each pick's drops below its partner's
    for name, (backend, sim, readout) in simulators.items():
        by_state = curves(mappings, settings["gate_set"], start_states, settings["seed"], grid, backend, sim, readout)
        error = {key: np.mean([by_state[bit][key] for bit in start_states], axis=0) for key in mappings}
        for key, entry in zip(picks, found):
            point = crossing(grid, error[partner[key]] - error[key])
            entry[name] = None if point is None else round(float(point), 1)
    # The length each pick runs at for it: the calibration's break-even, rounded to whole rounds of the gate set
    for entry in found:
        point = entry.get("calibration")
        entry["runs_at"] = max(period, round(point / period) * period) if point else None
    return found


def add_break_evens(chosen, break_evens):
    # Adds each calibration-predicted break-even that runs to the lengths of its code mapping and of no correction on
    # the qubit it is read out on
    for entry in break_evens:
        if entry["runs_at"]:
            mapping = tuple(entry["mapping"])
            chosen[entry["option"], mapping]["lengths"].add(entry["runs_at"])
            add_same_qubit(chosen, entry["option"], mapping, entry["qubit"], [entry["runs_at"]])
    return chosen


def add_far_lengths(chosen, far, measured, lengths):
    # Adds lengths (FAR_LENGTHS) to each code placement in far (FAR_MAPPINGS) and to no correction on the qubit it is
    # read out on today (measured), to find break-evens past the longest of LENGTHS. Only for a placement that is one of
    # the calibration's picks in chosen: those run at every one of LENGTHS too, and every prediction covers them
    for option, mapping in far:
        entry = chosen.get((option, mapping))
        if entry is None or not any(why.startswith(CALIBRATION_PICKS) for why in entry["why"]):
            print(f"Note: {short_name(option)} {mapping_text(mapping)} (FAR_MAPPINGS) isn't one of the calibration's "
                  f"picks in today's runs, so it doesn't run at {', '.join(map(str, lengths))} gates")
            continue
        if (option, mapping) in measured:   # (if not, today's calibration can't place it, and todays_runs drops it)
            entry["lengths"] |= set(lengths)
            add_same_qubit(chosen, option, mapping, measured[option, mapping], lengths)
    return chosen


def todays_runs(chosen, gate_set, seed, start_states, backend, machine, qubits):
    # One run per mapping, length and starting state, in the order they go in the job (shortest circuits first): its
    # circuit, transpiled for the machine as in mapping_sweep.py (on the calibrated backend, so the machine runs the
    # very circuit whose error is predicted), and what's needed to read its result. A mapping goes only if every one of
    # its circuits runs on qubits and connections the machine offers today and today's calibration has numbers for.
    # Returns (runs, the mappings left out, [(option, mapping)])
    runs, left_out = [], []
    for num_gates in sorted({length for entry in chosen.values() for length in entry["lengths"]}):
        keys = [key for key, entry in chosen.items() if num_gates in entry["lengths"] and key not in left_out]
        grouped = {}
        for option, mapping, bit, exact_p1, circuit in mapping_circuits(keys, gate_set, num_gates, seed, start_states,
                                                                       backend):
            grouped.setdefault((option, mapping), []).append((bit, exact_p1, circuit))
        for (option, mapping), circuits in grouped.items():
            # Every circuit of a mapping has to run, or its error can't be averaged over the starting states
            if not all(runs_on(machine, circuit) and set(physical_qubits(circuit)[0]) <= qubits
                       for _, _, circuit in circuits):
                left_out.append((option, mapping))
                continue
            for bit, exact_p1, circuit in circuits:
                used, measured_on = physical_qubits(circuit)
                # the qubits the test gates ran on (a code's three, after any SWAPs while encoding), for the probe
                chain = sorted(gate_section(circuit, True, bit)[2]) if option in CODES else [measured_on]
                runs.append(dict(option=option, mapping=list(mapping), why=chosen[option, mapping]["why"],
                                 num_gates=num_gates, start=bit, exact_p1=float(exact_p1),
                                 register="out" if option in CODES else "meas", qubits_used=used,
                                 measured_on=measured_on, chain_qubits=chain, **circuit_stats(circuit, backend.target),
                                 circuit=circuit))
    return runs, left_out


# ---- The probe (research question 5) ----

def probe_qubits(runs, qubits, every_qubit):
    # The qubits the probe reads: every usable qubit today, or (every_qubit False, as on a fake backend, whose
    # simulator can't hold the whole chip at once) only those the calibration's code picks and their no-correction
    # partners ran on, which is all the predicted break-evens need
    if every_qubit:
        return sorted(qubits)
    picks = [run for run in runs if run["option"] in CODES and any(why.startswith(CALIBRATION_PICKS)
                                                                     for why in run["why"])]
    return sorted({q for run in picks for q in [*run["chain_qubits"], run["measured_on"]]})


def probe_halves(on_qubits, backend):
    # on_qubits split in two, so that no two qubits in the same half are connected: heavy-hex wiring is bipartite, so
    # colouring it in two (each qubit the other colour from its neighbours) does it. Each half run on its own is the
    # probe with no driven neighbours (probe_model.py). Returns (half, half), each sorted
    mine = set(on_qubits)
    neighbours = {q: set() for q in mine}
    for a, b in working_coupling_map(backend).get_edges():
        if a in mine and b in mine:
            neighbours[a].add(b)
            neighbours[b].add(a)
    # Colour each connected piece, starting from its first qubit and walking outwards
    colour = {}
    for start in sorted(mine):
        if start in colour:
            continue
        colour[start], todo = 0, [start]
        while todo:
            q = todo.pop()
            for other in neighbours[q]:
                if other not in colour:
                    colour[other] = 1 - colour[q]
                    todo.append(other)
                elif colour[other] == colour[q]:
                    raise ValueError(f"{backend.name}'s wiring doesn't split in two halves ({q} and {other} are "
                                     "connected and would be in the same one): set HALF_PROBE = False")
    return tuple(sorted(q for q in mine if colour[q] == half) for half in (0, 1))


def probe_runs(on_qubits, gate_set, seed, start_states, lengths, backend, bases=BASES, driven="all"):
    # The probe's circuits (see probe_model.py): for each way of reading ("z", "x", or only those in bases), length and
    # starting state, one circuit that runs the test circuit's first gates on every qubit in on_qubits at once and reads
    # them all. On each qubit: an X for |1>, an H in "x", the gates, an H in "x" again, and the readout. Transpiled for
    # the machine as the other circuits are, every gate kept. driven labels them: "all" for the probe, "half" for one
    # of probe_halves. Returns [{basis, num_gates, start, exact_p1, qubits, register, driven, circuit}]
    options = dict(optimization_level=0, seed_transpiler=seed, basis_gates=machine_gates(backend),
                   coupling_map=working_coupling_map(backend))
    probes = []
    for basis in bases:
        for num_gates in lengths:
            for bit in start_states:
                # What every qubit runs. The barriers keep the test gates apart from the gates around them
                one = QuantumCircuit(1)
                if bit:
                    one.x(0)
                if basis == "x":
                    one.h(0)
                one.barrier()
                one.compose(test_circuit(gate_set, num_gates, seed, False), inplace=True)
                one.barrier()
                if basis == "x":
                    one.h(0)
                exact_p1 = float(Statevector(one).probabilities()[1])
                # The same on all of them at once, circuit qubit i on the machine's qubit on_qubits[i]
                full = QuantumCircuit(len(on_qubits))
                for i in range(len(on_qubits)):
                    full.compose(one, qubits=[i], inplace=True)
                full.measure_all()
                probes.append(dict(basis=basis, num_gates=num_gates, start=bit, exact_p1=exact_p1,
                                   qubits=list(on_qubits), register="meas", driven=driven,
                                   circuit=transpile(full, initial_layout=list(on_qubits), **options)))
    return probes


def read_probe_results(probes, pubs):
    # Each probe circuit's result: how many shots read 1 on each of its qubits, in order
    for probe, pub in zip(probes, pubs):
        bits = getattr(pub.data, probe["register"])
        probe["shots"] = bits.num_shots
        probe["ones"] = [int(bits.slice_bits([i]).bitcount().sum()) for i in range(len(probe["qubits"]))]


def save_probe_bits(path, plan, probes, pubs):
    # Every shot of the probe as it was read, not only each qubit's count: bits[circuit, shot, i] is what probe qubit
    # qubits[i] read (0 or 1) in that shot of that probe circuit, with the circuits in the order of basis, num_gates and
    # start. The probe reads every qubit in the same shot, so any three connected qubits are a repetition code read out
    # and decoded by majority vote afterwards: their bits together show how often two or three of them flipped in the
    # same shot, which the per-qubit counts in probe.csv can't (flips that come together, from crosstalk say). Only the
    # circuits that drive every qubit at once are kept (not the halves, which read fewer qubits).
    # np.load(path) reads it back
    probes, pubs = zip(*[(probe, pub) for probe, pub in zip(probes, pubs) if probe.get("driven", "all") == "all"])
    bits = np.stack([getattr(pub.data, probe["register"]).to_bool_array(order="little")
                     for probe, pub in zip(probes, pubs)]).astype(np.uint8)
    np.savez_compressed(path, bits=bits, qubits=np.array(probes[0]["qubits"]),
                        basis=np.array([probe["basis"] for probe in probes]),
                        num_gates=np.array([probe["num_gates"] for probe in probes]),
                        start=np.array([probe["start"] for probe in probes]),
                        exact_p1=np.array([probe["exact_p1"] for probe in probes]), job_id=plan["job_id"])
    print(f"Wrote {path}")


def fetch_probe_bits(root, account):
    # For every run under root whose probe bits weren't saved (runs from before save_probe_bits), gets the job's results
    # from IBM again and saves them. Uses no QPU time
    service = None
    for panel in sorted(os.listdir(root)):
        runs_dir = os.path.join(root, panel, "runs")
        if panel.startswith("fake_") or not os.path.isdir(runs_dir):
            continue
        for stamp in sorted(os.listdir(runs_dir)):
            rpaths = run_paths(dict(runs=runs_dir), stamp)
            if os.path.exists(rpaths["probe_bits"]) or not os.path.exists(rpaths["job"]):
                continue
            plan, runs = load_plan(rpaths["job"])
            probes = plan.get("probes", [])
            if not probes:
                continue
            if service is None:
                _, service = get_backend(plan["backend"], account)
            print(f"Getting the probe of job {plan['job_id']} ({plan['backend']}, {plan['submitted']}) from IBM "
                  "Quantum")
            try:
                result = service.job(plan["job_id"]).result()
            except Exception as err:
                print(f"Couldn't get it: {err}")
                continue
            # The probe's circuits come after the mappings' in the job
            save_probe_bits(rpaths["probe_bits"], plan, probes,
                            [result[i] for i in range(len(runs), len(runs) + len(probes))])


def probe_rows(plan, probes):
    # The probe's CSV file: a row per circuit and qubit, with its error (how far P(1) is from the exact answer)
    rows = []
    for probe in probes:
        for qubit, ones in zip(probe["qubits"], probe["ones"]):
            p1 = ones / probe["shots"]
            rows.append([plan["submitted"], plan["job_id"], plan["backend"], plan["calibration_file"], qubit,
                         probe["basis"], probe["num_gates"], probe["start"], probe["shots"], ones, round(p1, 6),
                         round(probe["exact_p1"], 6), round(abs(p1 - probe["exact_p1"]), 6),
                         round(float(np.sqrt(p1 * (1 - p1) / probe["shots"])), 6), probe.get("driven", "all")])
    return rows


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
                all_runs=os.path.join(folder, "all_runs.csv"), all_probes=os.path.join(folder, "all_probes.csv"),
                runs=os.path.join(folder, "runs"))


def run_paths(paths, stamp):
    # Where one run's files go: a folder named after when its job was submitted
    folder = os.path.join(paths["runs"], stamp)
    return {key: os.path.join(folder, name) for key, name in (
        ("job", "job.json"), ("results", "results.csv"), ("circuits", "circuits.qpy"), ("report", "report.md"),
        ("image", "plot.png"), ("probe", "probe.csv"), ("probe_bits", "probe_bits.npz"),
        ("ranking", "ranking.csv"))} | dict(folder=folder)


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

def saved_or_new_panel(settings, paths, new_panel, errors, measured, picks, versions, backend, taken):
    # The panel to run: the one saved earlier, or, on the first run (and with new_panel), one picked from today's
    # ranking (pick_panel) and saved. An earlier panel that a new one replaces is kept, renamed with today's date
    there_already = os.path.exists(paths["panel"])
    if there_already and not new_panel:
        panel = load_panel(paths["panel"], settings)
        print(f"The panel: {len(panel['mappings'])} mappings, picked {panel['picked']}")
        return panel
    if there_already:
        kept = paths["panel"].replace(".json", f"_until_{taken:%Y-%m-%d}.json")
        os.replace(paths["panel"], kept)
        print(f"Kept the earlier panel as {os.path.basename(kept)}")
    panel = pick_panel(settings, errors, measured, picks, versions, backend, taken)
    write_text(paths["panel"], json.dumps(panel, indent=1))
    write_csv(paths["table"], PANEL_COLUMNS, panel_rows(panel))
    return panel


def todays_probe(settings, runs, qubits, backend, every_qubit):
    # The probe's circuits today (probe_runs), at PROBE_LENGTHS and SHORT_PROBE_LENGTHS: every qubit at once, read both
    # ways, then with HALF_PROBE each half of them on its own (probe_halves), read the usual way only. every_qubit as in
    # probe_qubits
    on_qubits = probe_qubits(runs, qubits, every_qubit)
    lengths = sorted({*settings["probe_lengths"], *settings["short_probe_lengths"]})
    test = (settings["gate_set"], settings["seed"], tuple(settings["start_states"]), lengths, backend)
    probes = probe_runs(on_qubits, *test)
    print(f"\nThe probe: {len(probes)} circuits, each reading {len(on_qubits)} qubits at once")
    if settings.get("half_probe"):
        halves = probe_halves(on_qubits, backend)
        for half in halves:
            probes += probe_runs(half, *test, bases=("z",), driven="half")
        print(f"And on each half of them on its own, no two connected ({len(halves[0])} and {len(halves[1])} "
              f"qubits), read the usual way: {sum(probe['driven'] == 'half' for probe in probes)} more circuits")
    return probes


def new_job(settings, shots, backend_name, account, new_panel, use_qiskit, paths, calibration_dir):
    # Saves today's calibration, ranks every mapping from it, picks the panel if there is none yet (or new_panel),
    # builds today's runs (the panel and today's picks) and predicts their errors, then submits them to the machine as
    # one job. Returns (plan, runs, job, service, the run's paths), with service None on a fake backend
    gate_set, num_gates, seed = settings["gate_set"], settings["num_gates"], settings["seed"]
    start_states = tuple(settings["start_states"])

    # Today's calibration, the simulator built from it, and every mapping ranked by the error that simulator gives it
    print(f"Connecting to {backend_name}...")
    machine, service = get_backend(backend_name, account)
    path, taken, qubits, backend, sim, readout = todays_simulator(machine, calibration_dir)
    versions = test_versions(gate_set, num_gates, seed, start_states)
    errors, measured = rank_today(settings, backend, sim, readout, qubits)

    # The mappings to run: the panel's, the calibration's picks today and Qiskit's
    picks = qiskit_picks(machine, versions, backend, seed, qubits) if use_qiskit else {}
    panel = saved_or_new_panel(settings, paths, new_panel, errors, measured, picks, versions, backend, taken)
    daily = best_picks(errors, measured, settings["protecting"], settings["lengths"], "today")
    chosen = todays_mappings(panel, daily, picks, measured, versions, backend, settings)

    # The extra lengths some of them run at: the break-evens today's calibration predicts (worked out on IBM's model as
    # well, to compare), and FAR_LENGTHS
    model = model_backend(machine.name)
    model_date = f"{taken_time(fetch_properties(model)):%Y-%m-%d}"
    model_sim = noise_simulator(model)
    break_evens = []
    if settings["predict_break_even"]:
        print(f"\nWorking out where today's calibration and IBM's model ({model.name}, numbers from {model_date}) "
              f"predict each of the calibration's code picks breaks even, from 0 to {BREAK_EVEN_GRID[-1]} gates")
        break_evens = predicted_break_evens(chosen, measured, settings,
                                            dict(calibration=(backend, sim, readout), model=(model, *model_sim)))
        chosen = add_break_evens(chosen, break_evens)
        print_break_evens(break_evens)
    if settings["far_lengths"]:
        chosen = add_far_lengths(chosen, [(option, tuple(mapping)) for option, mapping in settings["far_mappings"]],
                                 measured, settings["far_lengths"])

    # The circuits: one for each mapping, length and starting state, then the probe's. Each mapping's error is predicted
    # both ways before anything is submitted
    runs, left_out = todays_runs(chosen, gate_set, seed, start_states, backend, machine, qubits)
    probes = todays_probe(settings, runs, qubits, backend, service is not None) if settings["probe"] else []
    print(f"\nPredicting each circuit's error from today's calibration, and from IBM's noise model as it ships with "
          f"Qiskit ({model.name}, numbers from {model_date})")
    predict(runs, sim, readout, "predicted")
    predict(runs, *model_sim, "model")
    print_plan(runs, probes, shots, machine, left_out, num_gates)

    # Submit them all as one job, and save everything needed to read its results: the plan, the circuits and the ranking
    print(f"\nSubmitting {len(runs) + len(probes)} circuits x {shots} shots to {machine.name}"
          + (" (a fake backend, so it runs on this computer and uses no QPU time)" if service is None else ""))
    job = submit(runs + probes, machine, shots)
    submitted = datetime.now(timezone.utc)
    stamp = submitted.strftime("%Y-%m-%dT%H_%M_%SZ")
    plan = dict(settings, job_id=job.job_id(), backend=machine.name,
                submitted=submitted.isoformat(timespec="seconds"), shots=shots,
                calibration_file=os.path.basename(path), calibration_taken=taken.isoformat(timespec="seconds"),
                calibration_age_hours=round((submitted - taken).total_seconds() / 3600, 2),
                panel_picked=panel["picked"], qiskit_picks={option: list(mapping) for option, mapping in picks.items()},
                model=model.name, model_numbers_from=model_date, predicted_break_even=break_evens,
                probes=[{key: value for key, value in probe.items() if key != "circuit"} for probe in probes],
                left_out=[[option, list(mapping)] for option, mapping in left_out])
    print(f"Submitted job {plan['job_id']} at {plan['submitted']}")
    rpaths = run_paths(paths, stamp)
    save_plan(rpaths["job"], plan, runs)
    save_circuits(rpaths["circuits"], runs)
    write_csv(rpaths["ranking"], RANKING_COLUMNS,
              [[option, *mapping_cells(mapping), measured[option, mapping], round(error, 6)]
               for option, by_mapping in errors.items() for mapping, error in by_mapping.items()])
    return plan, runs, job, service, rpaths


def collect(job, plan, runs, service, rpaths):
    # Waits for the job, reads its results into runs and saves them, and records the QPU time IBM charged for it.
    # False if there are no results
    result = wait_for(job)
    if result is None:
        return False
    read_results(runs, result)
    write_csv(rpaths["results"], RESULT_COLUMNS, result_rows(plan, runs))
    probes = plan.get("probes", [])
    if probes:   # its circuits come after the mappings' in the job
        pubs = [result[i] for i in range(len(runs), len(runs) + len(probes))]
        read_probe_results(probes, pubs)
        write_csv(rpaths["probe"], PROBE_COLUMNS, probe_rows(plan, probes))
        save_probe_bits(rpaths["probe_bits"], plan, probes, pubs)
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
    # IBM's model's, the machine's with its standard deviation from shot noise, why it ran, and its readout qubit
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
    # The bootstrap: draw as many mappings as there are, with repeats, and work it out again, many times over. The
    # middle 95% of the answers is the range
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(BOOTSTRAP_DRAWS):
        pick = rng.integers(0, len(predicted), len(predicted))
        if len(set(predicted[pick])) > 1 and len(set(measured[pick])) > 1:   # (a resample with all values equal has
            draws.append(spearmanr(predicted[pick], measured[pick]).statistic)   # no order to compare)
    low, high = np.percentile(draws, [2.5, 97.5])
    return float(spearmanr(predicted, measured).statistic), float(low), float(high)


def correlations(summary):
    # rank_correlation of the machine's errors with each prediction (today's calibration, and IBM's model as it ships),
    # over every mapping, over the spread alone (the fairest test: the calibration's picks are all predicted low, so
    # among them the order says little), and over each option's: {(prediction, "all", "spread" or option): (rho, low,
    # high) or None}
    spread = [key for key, entry in summary.items() if any(why.startswith("spread") for why in entry["why"])]
    groups = ({"all": list(summary), "spread": spread}
              | {option: [key for key in summary if key[0] == option] for option in OPTIONS})
    return {(value, name): rank_correlation([summary[key][value] for key in keys],
                                            [summary[key]["measured"] for key in keys])
            for value in ("predicted", "model") for name, keys in groups.items()}


def levels(summary):
    # For each option and prediction, how many times the predicted error the machine's was (the median over the
    # option's mappings; 1 = right on average, above 1 = the machine was worse): {(prediction, option): ratio or None}
    out = {}
    for option in OPTIONS:
        mine = [entry for (name, _), entry in summary.items() if name == option]
        for value in ("predicted", "model"):
            ratios = [entry["measured"] / entry[value] for entry in mine if entry[value] > 0]
            out[value, option] = float(np.median(ratios)) if ratios else None
    return out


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


def picked_by(summary, option, label):
    # The mapping of option whose labels include one starting with label, or None
    return next((key for key, entry in summary.items()
                 if key[0] == option and any(why.startswith(label) for why in entry["why"])), None)


def choices(summary):
    # For each option: Qiskit's pick today, the calibration's pick today (the best qubit for no correction, the best
    # placement anywhere for a code) and the calibration's pick when the panel was picked, each with where it landed on
    # the machine among the option's mappings, next to the lowest error measured: {option: {...}}
    out = {}
    for option in OPTIONS:
        mine = {key: entry for key, entry in summary.items() if key[0] == option}
        if not mine:
            continue
        own = "best anywhere" if option in CODES else "best qubit"
        keys = dict(qiskit=picked_by(summary, option, QISKIT_TODAY),
                    calibration=picked_by(summary, option, f"{own} today"),
                    first=picked_by(summary, option, f"{own} on"))
        out[option] = dict(keys=keys, places={name: place_among(summary, option, key) if key else None
                                              for name, key in keys.items()},
                           lowest=min(entry["measured"] for entry in mine.values()))
    return out


def pays_off_from(lengths, gains):
    # The length from which a code stays below no correction (gain above 0 there and at every longer length), or None
    for i, length in enumerate(lengths):
        if all(gain > 0 for gain in gains[i:]):
            return length
    return None


def break_even(runs):
    # Each code mapping that ran at more than one length, next to no correction on its readout qubit at the same
    # lengths: how much the code lowered the error at each length (no correction minus the code), on the machine and
    # predicted both ways, and the length from which the code stays lower on the machine. [{code, mapping, qubit, why,
    # lengths, gains: {value: [...]}, sd: [...], pays_off: length or None}]
    lengths = sorted({run["num_gates"] for run in runs})
    by_length = {length: per_mapping([run for run in runs if run["num_gates"] == length]) for length in lengths}
    # Each code mapping's pair (the code, and no correction on its qubit) at every length: {mapping: {length: pair}}
    found = {}
    for length in lengths:
        for pair in same_qubit_pairs(by_length[length]):
            found.setdefault(pair["code_key"], {})[length] = pair
    rows = []
    for key, mine in found.items():
        if len(mine) < 2:
            continue
        ran = sorted(mine)
        gains = {value: [mine[length][value] for length in ran] for value in ("measured", "predicted", "model")}
        rows.append(dict(code=key[0], mapping=key[1], qubit=mine[ran[0]]["qubit"], why=by_length[ran[0]][key]["why"],
                         lengths=ran, gains=gains, sd=[mine[length]["sd"] for length in ran],
                         pays_off=pays_off_from(ran, gains["measured"])))
    return rows


def probe_fits(rows, driven="all", use_lengths=None):
    # Each probed qubit's a and r for each way of reading it (probe_model.py's fit_rates), {(qubit, basis): (a, r)},
    # from the probe's rows (probe.csv), each length's error averaged over the starting states. driven: from the probe
    # that drives every qubit at once ("all"), or from the one run on each half of the chip ("half"). use_lengths: the
    # only lengths to fit (None = every one it ran at)
    errors = {}
    for row in rows:
        if (row.get("driven") or "all") != driven or (use_lengths is not None
                                                      and int(row["num_gates"]) not in use_lengths):
            continue
        key = (int(row["qubit"]), row["basis"])
        errors.setdefault(key, {}).setdefault(int(row["num_gates"]), []).append(float(row["measured_error"]))
    return {key: fit_rates({n: float(np.mean(values)) for n, values in by_length.items()})
            for key, by_length in errors.items()}


def probe_predictions(runs, fits, decays=None, readout_fits=None, grid=MODEL_GRID):
    # The probe's break-even for each of the calibration's code picks, {(code, mapping): (break-even or None, the
    # code's fixed cost)}, from the qubits its chain ran on, its readout qubit, and its measured error at the shortest
    # length it ran at (probe_model.py's predict_break_even). A pick whose qubits the probe missed is left out. decays
    # (probe_model.py's triple_decays, from the probe's raw bits) counts each chain's flips together instead of
    # independently (panel_analysis.py's "joint" probe); readout_fits (probe_fits of the halves) gives no correction its
    # rates from the probe run on half the chip at a time (panel_analysis.py's "half" probe). grid: the numbers of gates
    # the break-even is looked for at
    by_key = {}
    for run in runs:
        if run["option"] in CODES and any(why.startswith(CALIBRATION_PICKS) for why in run["why"]):
            by_key.setdefault((run["option"], tuple(run["mapping"])), {}).setdefault(run["num_gates"], []).append(run)
    out = {}
    for key, by_length in by_key.items():
        shortest = min(by_length)
        mine = by_length[shortest]
        found = predict_break_even(fits, key[0], mine[0]["chain_qubits"], mine[0]["measured_on"],
                                   float(np.mean([run["error"] for run in mine])), shortest, grid=grid,
                                   decays=decays, readout_fits=readout_fits)
        if found is not None:
            out[key] = found
    return out


def at_predicted(plan, rows, probe):
    # Each predicted break-even of the run (plan's predicted_break_even) with the probe's (probe, from
    # probe_predictions; "probe" is missing where there is none) and how much the code lowered the error on the
    # machine at the length it ran at for the calibration's, ± one standard deviation (None where that didn't run).
    # rows: from break_even
    out = []
    for entry in plan.get("predicted_break_even", []):
        key = (entry["option"], tuple(entry["mapping"]))
        entry = dict(entry, **({"probe": probe[key][0]} if key in probe else {}))
        row = next((row for row in rows if (row["code"], tuple(row["mapping"])) == key), None)
        if row is not None and entry["runs_at"] in row["lengths"]:
            i = row["lengths"].index(entry["runs_at"])
            out.append(dict(entry, gain=row["gains"]["measured"][i], sd=row["sd"][i]))
        else:
            out.append(dict(entry, gain=None, sd=None))
    return out


def analyze(plan, runs, probe_rows=()):
    # Everything the report and the plot show, as one dict. All but the break-even rows are worked out at NUM_GATES.
    # probe_rows: the probe's results (probe.csv), if it ran. Its rates are fit to PROBE_LENGTHS only, not to
    # SHORT_PROBE_LENGTHS, so they come from the same lengths in every run (panel_analysis.py looks at the short ones)
    main, probe_at = plan["num_gates"], plan.get("probe_lengths")
    fits, half_fits = probe_fits(probe_rows, "all", probe_at), probe_fits(probe_rows, "half", probe_at)
    summary = per_mapping([run for run in runs if run.get("num_gates", main) == main])
    pairs = same_qubit_pairs(summary)
    # How much of the spread comes from the placement and how much from the code, for each code with two pairs or more
    shares = {}
    for code in CODES:
        mine = [pair for pair in pairs if pair["code"] == code]
        if len(mine) >= 2:
            shares[code] = {value: split_spread(summary, mine, value) for value in ("predicted", "measured")}
    rows = break_even([dict(run, num_gates=run.get("num_gates", main)) for run in runs])
    return dict(summary=summary, rho=correlations(summary), levels=levels(summary), pairs=pairs, shares=shares,
                choices=choices(summary), break_even=rows, fits=fits, half_fits=half_fits,
                at_predicted=at_predicted(plan, rows, probe_predictions(runs, fits) if fits else {}),
                typical_sd=float(np.median([entry["sd"] for entry in summary.values()])), circuits=len(runs))


# ==== 3. Writing the results ==========================================================================================
# The CSV files, the printed plan, the report and the plot

# ---- The CSV files, and printing ----

def panel_rows(panel):
    # The panel as a CSV file to read: one row per mapping, with why it is in the panel and the lengths it runs at
    return [[entry["option"], *mapping_cells(entry["mapping"]), "; ".join(entry["why"]),
             " ".join(map(str, entry.get("lengths", [panel["num_gates"]]))),
             "" if entry["predicted"] is None else round(entry["predicted"], 6)] for entry in panel["mappings"]]


def result_rows(plan, runs):
    # The run's results CSV file: a row per circuit, with what the machine measured and each prediction
    return [[plan["submitted"], plan["job_id"], plan["backend"], plan["calibration_file"],
             plan["calibration_age_hours"], run["option"], *mapping_cells(run["mapping"]), "; ".join(run["why"]),
             run.get("num_gates", plan["num_gates"]), run["start"], " ".join(map(str, run["qubits_used"])),
             run["measured_on"], " ".join(map(str, run.get("chain_qubits", []))), run["shots"], run["ones"],
             round(run["p1"], 6), round(run["exact_p1"], 6), round(run["error"], 6), round(run["error_sd"], 6),
             round(run["predicted"], 6), round(run["model"], 6), run["gates"], run["two_qubit_gates"], run["depth"],
             run.get("duration_us", "")]
            for run in runs]


def write_all_runs(paths):
    # Every run's results in one CSV file, oldest first, and every run's probe in another: the data the analysis
    # across runs works from (panel_analysis.py). A column an older run's file doesn't have is left blank
    for name, columns, out in (("results", RESULT_COLUMNS, paths["all_runs"]),
                               ("probe", PROBE_COLUMNS, paths["all_probes"])):
        rows = []
        for stamp in sorted(os.listdir(paths["runs"])):
            path = run_paths(paths, stamp)[name]
            if os.path.exists(path):
                rows += [[row.get(column, "") for column in columns] for row in read_csv(path)]
        if rows or name == "results":
            write_csv(out, columns, rows)


def break_even_text(point):
    # A predicted break-even as the printout and the report put it
    if point is None:
        return f"not by {BREAK_EVEN_GRID[-1]}"
    return "from the start" if point == 0 else f"{point:.0f} gates"


def print_break_evens(break_evens):
    # Where each prediction says each of the calibration's code picks breaks even, and the length it runs at for it
    print_table_header(f"  {'code':<12}{'mapping':<18}{'read out on':>12}{'calibration':>16}{'IBM model':>16}"
                       f"{'runs at':>9}")
    for entry in break_evens:
        print(f"  {short_name(entry['option']):<12}{mapping_text(entry['mapping']):<18}{entry['qubit']:>12}"
              f"{break_even_text(entry['calibration']):>16}{break_even_text(entry['model']):>16}"
              f"{entry['runs_at'] or '-':>9}")


def print_plan(runs, probes, shots, machine, left_out, main):
    # The circuits about to be submitted: each mapping, the Fez qubit it is read out on, its predicted errors at main
    # gates, the lengths it runs at and why it runs. Then the mappings left out today, the probe, and about how much
    # QPU time the job will take
    print(f"\n{len(runs)} circuits to run on {machine.name}, {shots} shots each (predicted errors at {main} gates, "
          "averaged over the starting states):")
    print_table_header(f"  {'option':<22}{'mapping':<18}{'read out on':>12}{'calibration':>13}{'IBM model':>11}   "
                       f"{'gates':<34}why it runs")
    grouped = {}
    for run in runs:
        grouped.setdefault((run["option"], tuple(run["mapping"])), []).append(run)
    for (option, mapping), mine in grouped.items():
        at = [run for run in mine if run["num_gates"] == main] or mine
        lengths = " ".join(str(length) for length in sorted({run["num_gates"] for run in mine}))
        print(f"  {option:<22}{mapping_text(mapping):<18}{mine[0]['measured_on']:>12}"
              f"{np.mean([run['predicted'] for run in at]):>13.4f}{np.mean([run['model'] for run in at]):>11.4f}   "
              f"{lengths:<34}{'; '.join(mine[0]['why'])}")
    if left_out:
        print("Left out today (a qubit or connection the machine doesn't offer, or the calibration has no numbers "
              "for): " + ", ".join(f"{short_name(option)} {mapping_text(mapping)}" for option, mapping in left_out))
    if probes:
        halves = sum(probe.get("driven") == "half" for probe in probes)
        print(f"The probe: {len(probes) - halves} circuits, each reading {len(probes[0]['qubits'])} qubits at once, at "
              f"{', '.join(map(str, sorted({probe['num_gates'] for probe in probes})))} gates"
              + (f", and {halves} on half of them at a time" if halves else ""))
    count = len(runs) + len(probes)
    seconds = 2 + count * shots * SECONDS_PER_SHOT
    print(f"About {seconds:.0f} s of QPU time ({count} x {shots} shots at about {SECONDS_PER_SHOT * 1000:.1f} ms "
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


def model_label(plan):
    # IBM's noise model as the report names it, e.g. "IBM's model (FakeFez, numbers from 2025-02-26)"
    name = (plan.get("model") or plan["backend"]).removeprefix("ibm_").removeprefix("fake_")
    numbers_from = plan.get("model_numbers_from")
    return f"IBM's model (Fake{name.capitalize()}" + (f", numbers from {numbers_from})" if numbers_from else ")")


def intro_section(plan, analysis, image_path):
    # The title, what ran, and the plot
    lengths, far = sorted(set(plan.get("lengths", [plan["num_gates"]]))), plan.get("far_lengths")
    lines = [f"# Panel run on {plan['backend']}, {plan['submitted'][:10]}: "
             f"{gates_text(plan['gate_set'], plan['num_gates'])}", "",
             f"Job `{plan['job_id']}`, submitted {plan['submitted']} (UTC): {analysis['circuits']} circuits of "
             f"{plan['shots']} shots, every mapping starting once in each of {states_text(plan['start_states'])}. The "
             f"panel was picked {plan['panel_picked']}. The calibration's picks ran at {', '.join(map(str, lengths))} "
             "gates, for break-even" + (", and each of their codes, with no correction on its qubit, also at the "
                                        "length today's calibration predicted it breaks even at"
                                        if plan.get("predicted_break_even") else "")
             + (f", and {len(plan['far_mappings'])} of them also at {' and '.join(map(str, far))} (FAR_MAPPINGS)"
                if far else "") + f"; the rest at {plan['num_gates']}.",
             "", "Each circuit's error is predicted two ways: by a simulator built from the calibration saved just "
             f"before the job (`{plan['calibration_file']}`, {plan['calibration_age_hours']:.1f} hours before it was "
             f"submitted), and by {model_label(plan)}, the noise model that ships with Qiskit, which is what a "
             "simulation of this machine uses without a fresh calibration.", "",
             f"An error is the chance of reading the wrong answer, averaged over the starting states. With "
             f"{plan['shots']} shots, the machine's errors have shot noise of about ±{analysis['typical_sd']:.3f} "
             "(one standard deviation).", "", f"![predicted vs measured]({image_path})", ""]
    if plan["left_out"]:
        lines += ["Left out today, because the machine doesn't offer a qubit or connection they use, or the "
                  "calibration has no numbers for one: " + ", ".join(f"{short_name(option)} {mapping_text(mapping)}"
                                                        for option, mapping in plan["left_out"]) + ".", ""]
    return lines


def ratio_text(ratio):
    # How many times the predicted error the machine's was, e.g. "1.32x"
    return "-" if ratio is None else f"{ratio:.2f}x"


def prediction_section(plan, analysis):
    # How far each prediction can be trusted: today's calibration against IBM's model, check by check
    rho, level, summary, pairs = analysis["rho"], analysis["levels"], analysis["summary"], analysis["pairs"]
    # The mappings each check is over: all of them, the spread, and each option's
    groups = {"all": list(summary), "spread": [key for key, entry in summary.items()
                                               if any(why.startswith("spread") for why in entry["why"])]}
    groups |= {option: [key for key in summary if key[0] == option] for option in OPTIONS}
    names = {"all": "all mappings", "spread": "the spread only"} | {option: short_name(option) for option in OPTIONS}
    # The table: order (rank correlations), then level (how far off the size of the error is), then which side is lower
    rows = [[f"order: {names[name]}", len(groups[name]), rho_text(rho["predicted", name]), rho_text(rho["model", name])]
            for name in ("all", "spread", *OPTIONS)]
    rows += [[f"level: {short_name(option)}", len(groups[option]), ratio_text(level["predicted", option]),
              ratio_text(level["model", option])] for option in OPTIONS]
    if pairs:
        rows.append(["code or no correction: which is lower", len(pairs),
                     *(f"right on {sum((pair[value] > 0) == (pair['measured'] > 0) for pair in pairs)}"
                       for value in ("predicted", "model"))])
    return (["## How far each prediction can be trusted", "",
             f"The calibration data simulator against {model_label(plan)}, over the mappings that ran at "
             f"{plan['num_gates']} gates. "
             "Order: the rank correlation between the prediction and the machine's errors (1 = the same order, 0 = "
             "unrelated), with a 95% range from resampling the mappings; a range that includes 0 means this run alone "
             "can't tell the prediction from guessing. The spread is the fairest test, since the picks are all "
             "predicted low. Level: how many times the predicted error the machine's was (the median over the option's "
             "mappings; 1 = right on average, above 1 = the machine was worse). Code or no correction: on how many of "
             "the codes' same-qubit pairs the prediction had the lower of the two right.", ""]
            + md_table(["check", "mappings", "calibration data simulator", "IBM's model"], rows, "<>>>") + [""])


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
            lines.append(f"- {short_name(code)}: lower than no correction on {sum(p['measured'] > 0 for p in mine)} "
                         f"of {len(mine)} on the machine ({sum(p['measured'] > 2 * p['sd'] for p in mine)} by more "
                         f"than two standard deviations), predicted on {sum(p['predicted'] > 0 for p in mine)} of "
                         f"{len(mine)} by today's calibration and {sum(p['model'] > 0 for p in mine)} of "
                         f"{len(mine)} by IBM's model")
    if analysis["shares"]:
        rows = [[f"{short_name(code)}: {label}", f"{shares['predicted'][part]:.0%}", f"{shares['measured'][part]:.0%}"]
                for code, shares in analysis["shares"].items()
                for part, label in (("placement", "which placement"), ("option", "code or no correction"),
                                    ("rest", "the rest"))]
        lines += (["", "The spread of these errors split as in mapping_sweep.py: which placement, whether it uses the "
                       "code, and the rest (the code's benefit changing from placement to placement).", ""]
                  + md_table(["part of the spread", "calibration data simulator", "machine"], rows, "<>>"))
    return lines + [""]


def from_text(length, lengths):
    # pays_off_from's answer as the report puts it
    if length is None:
        return f"not by {lengths[-1]}"
    return f"{length} or fewer" if length == lengths[0] else str(length)


def where_it_broke_even(gain, sd):
    # Which way the machine was off from a predicted break-even, from how much the code lowered the error there (the
    # prediction says 0 there)
    if gain > 2 * sd:
        return "sooner"
    if gain < -2 * sd:
        return "later, or not at all"
    return "can't tell (within two standard deviations)"


def break_even_section(plan, analysis):
    # The codes against no correction on the same qubit at each length, where each starts to pay off on the machine,
    # and where today's calibration and IBM's model predicted it would
    rows = analysis["break_even"]
    if not rows:
        return []
    lengths = sorted(set(plan.get("lengths") or {length for row in rows for length in row["lengths"]})
                     | set(plan.get("far_lengths", [])))
    # The first table: each code mapping's gain at each length, and the length from which it stays above 0
    table = []
    for row in rows:
        gains = dict(zip(row["lengths"], zip(row["gains"]["measured"], row["sd"])))
        table.append([short_name(row["code"]), mapping_text(row["mapping"]), row["qubit"], "; ".join(row["why"]),
                      *(f"{gains[length][0]:+.3f} ± {gains[length][1]:.3f}" if length in gains else "-"
                        for length in lengths), from_text(row["pays_off"], row["lengths"])])
    lines = (["## Break-even: the codes against no correction on the same qubit, by length", "",
              "How much each code lowered the error against no correction on the qubit it is read out on (no "
              "correction minus the code, on the machine, ± one standard deviation of shot noise; above 0 the code did "
              "better), and the length from which the code stays better on the machine (counting the length its "
              "predicted break-even ran at too). One run is noisy; break-even across days comes from all_runs.csv.", ""]
             + md_table(["code", "mapping", "read out on", "why it ran", *(f"{length} gates" for length in lengths),
                         "pays off from"], table, "<<><" + ">" * (len(lengths) + 1)) + [""])
    # The second: where each prediction put the break-even, and what the machine did at the calibration's
    predicted = analysis["at_predicted"]
    if predicted:
        probed = any("probe" in entry for entry in predicted)
        table = [[short_name(entry["option"]), mapping_text(entry["mapping"]), entry["qubit"],
                  break_even_text(entry["calibration"]),
                  "-" if entry["gain"] is None else (f"{entry['gain']:+.3f} ± {entry['sd']:.3f} at "
                                                     f"{entry['runs_at']}: "
                                                     f"{where_it_broke_even(entry['gain'], entry['sd'])}"),
                  break_even_text(entry["model"])]
                 + ([break_even_text(entry["probe"]) if "probe" in entry else "-"] if probed else [])
                 for entry in predicted]
        lines += (["Where each prediction said each of the calibration's code picks would start beating no correction "
                   "on its qubit, read off error curves worked out from 0 to "
                   f"{BREAK_EVEN_GRID[-1]} gates, and what the machine did at the length today's calibration predicted "
                   "(the code and no correction on its qubit both ran there). The prediction says the code and no "
                   "correction are level there, so if the code was lower on the machine, it broke even sooner than "
                   "predicted, and if higher, later or not at all."
                   + (" The probe's break-even (probe_model.py) comes from the probe run in the same job: each qubit's "
                      "readout error and per-gate flip chance, and the code's own error at its shortest length."
                      if probed else ""), ""]
                  + md_table(["code", "mapping", "read out on", "the calibration data simulator predicted",
                              "on the machine there (broke even...)", model_label(plan) + " predicted",
                              *(["the probe predicted"] if probed else [])],
                             table, "<<>>>>" + (">" if probed else "")) + [""])
    return lines


def choice_text(summary, key, place):
    # A picked mapping, its measured error and where it came, e.g. "13, 12, 14: 0.0312, 2nd lowest of 10"
    return "-" if key is None else f"{mapping_text(key[1])}: {summary[key]['measured']:.4f}, {place_text(place)}"


def choices_section(plan, analysis):
    # Where Qiskit's pick and the calibration's own picks landed on the machine
    summary = analysis["summary"]
    rows = [[short_name(option), *(choice_text(summary, choice["keys"][name], choice["places"][name])
                                   for name in ("qiskit", "calibration", "first")), f"{choice['lowest']:.4f}"]
            for option, choice in analysis["choices"].items()]
    return (["## Qiskit's pick, and the calibration's", "",
             f"For each option, the error each pick measured at {plan['num_gates']} gates and where it came among the "
             "option's mappings that ran: the mapping Qiskit's noise-aware layout (VF2PostLayout) picked today; the "
             "calibration's pick today (the best qubit for no correction, a code's best placement anywhere); and the "
             "calibration's pick on the day the panel was picked, which runs every time.", ""]
            + md_table(["option", "Qiskit's pick today", "the calibration's today", "the calibration's on day 1",
                        "lowest measured"], rows, "<<<<>") + [""])


def mappings_section(plan, analysis):
    # Every mapping that ran at NUM_GATES
    rows = [[short_name(option), mapping_text(mapping), "; ".join(entry["why"]), entry["measured_on"],
             f"{entry['predicted']:.4f}", f"{entry['model']:.4f}", f"{entry['measured']:.4f} ± {entry['sd']:.4f}"]
            for (option, mapping), entry in analysis["summary"].items()]
    return ([f"## Every mapping that ran at {plan['num_gates']} gates", ""]
            + md_table(["option", "mapping", "why it ran", "read out on", "calibration data simulator", "IBM's model",
                        "machine"], rows, "<<<>>>>") + [""])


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
    sections = (intro_section(plan, analysis, image_path), prediction_section(plan, analysis), code_section(analysis),
                break_even_section(plan, analysis), choices_section(plan, analysis), mappings_section(plan, analysis),
                qpu_section(plan),
                ["## What one run can't show", "",
                 "- One day. Whether a mapping's error, and how well it was predicted, hold from day to day needs the "
                 "other runs: all_runs.csv has them all.",
                 "- The simulator's noise comes from the calibration numbers alone: it leaves out crosstalk, leakage, "
                 "errors that build up the same way on every gate (a slightly wrong rotation), and drift during the "
                 "day. Where the machine is worse than predicted, these are the likely reasons."])
    return "\n".join(line for section in sections for line in section) + "\n"


# ---- The plot ----

def predicted_panel(ax, plan, analysis, value, title, limits):
    # Every mapping that ran at NUM_GATES: one prediction of its error (value) against what the machine measured, on
    # log axes, with the line where the two agree. A star for Qiskit's pick today, a diamond for the calibration's,
    # an open square for a run only there for the head-to-head, a circle for the rest
    from matplotlib.lines import Line2D
    # Each mapping's dot, its option's colour. An error below the axes' start is drawn on the edge
    for (option, _), entry in analysis["summary"].items():
        color = OPTION_COLORS[option]
        qiskit = QISKIT_TODAY in entry["why"]
        calibration = any(why.startswith(("best qubit today", "best anywhere today")) for why in entry["why"])
        only_same = all(why.startswith("same qubit") for why in entry["why"])
        marker, size = (("*", 13) if qiskit else ("D", 7) if calibration else ("s", 6) if only_same else ("o", 7))
        ax.errorbar(max(entry[value], limits[0]), max(entry["measured"], limits[0]), yerr=entry["sd"], fmt=marker,
                    ms=size, mfc="white" if only_same and not qiskit else color, mec=color, mew=1.3, ecolor=color,
                    elinewidth=1, zorder=4 if qiskit or calibration else 3)
    # The line where the machine matches the prediction, on the same log scale both ways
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
    # The legend: a colour for each option, then what each kind of marker means
    handles = [Line2D([], [], ls="", marker="o", ms=7, color=OPTION_COLORS[name]) for name in OPTIONS]
    handles += [Line2D([], [], ls="", marker="*", ms=12, color=MUTED),
                Line2D([], [], ls="", marker="D", ms=7, color=MUTED),
                Line2D([], [], ls="", marker="s", ms=6, mfc="white", mec=MUTED),
                Line2D([], [], ls="--", color=MUTED, lw=1)]
    labels = [*OPTIONS, "Qiskit's pick today", "the calibration's pick today",
              "no correction on a code's readout qubit", "machine = prediction"]
    ax.legend(handles, labels, frameon=False, fontsize=8, loc="lower right")
    style(ax)


def plot(plan, analysis, path):
    # Left: the machine's errors against today's calibration's predictions. Right: against IBM's model's. Both on the
    # same scale
    plt = pyplot()
    summary = analysis["summary"].values()
    limits = log_limits([entry[value] for entry in summary for value in ("predicted", "model", "measured")], pad=1.5)
    fig, (left, right) = plt.subplots(1, 2, figsize=(15, 7))
    predicted_panel(left, plan, analysis, "predicted", "the calibration data simulator", limits)
    predicted_panel(right, plan, analysis, "model", model_label(plan), limits)
    fig.suptitle(f"{plan['backend']}, {gates_text(plan['gate_set'], plan['num_gates'])}, {plan['submitted'][:10]}: "
                 f"every mapping, predicted against measured\n(job {plan['job_id']}, {plan['shots']} shots per "
                 f"circuit, starting in {states_text(plan['start_states'])}; bars: ±1 standard deviation of shot "
                 "noise)", color=INK)
    save_plot(fig, path)
    plt.close(fig)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(backend_name="ibm_fez", gate_set="y", num_gates=200, start_states=(0, 1), per_option=6, protecting=3,
        lengths=(50, 100, 200, 400), predict_break_even=True, far_lengths=(800, 1600), probe=True,
        probe_lengths=(0, 200, 400), short_probe_lengths=(20, 50, 100), half_probe=True, head_to_head=True,
        use_qiskit=True, shots=1000, seed=3, new_panel=False, account=None, resume=False, fetch_bits=False,
        root=PANEL_ROOT, calibration_dir=None):
    # Runs the panel once on backend_name (picking it first if there is none yet), and writes that run's results,
    # report and plot, and the panel's all_runs.csv. With resume=True, gets the results of the run submitted last
    # instead; with fetch_bits=True, only the probe bits of earlier runs that don't have them (fetch_probe_bits), on
    # every machine (see the settings at the bottom of the file). root and calibration_dir: where the files go. A fake
    # backend's calibrations go in its panel's folder, so they don't mix with the real machine's
    if fetch_bits:
        fetch_probe_bits(root, account)
        return
    start_states = check_test(gate_set, start_states)
    far = FAR_MAPPINGS.get(backend_name.removeprefix("ibm_").removeprefix("fake_"), []) if far_lengths else []
    settings = dict(gate_set=gate_set, num_gates=num_gates, start_states=list(start_states), seed=seed,
                    per_option=per_option, protecting=protecting, lengths=sorted(set(lengths) | {num_gates}),
                    predict_break_even=predict_break_even, far_lengths=sorted(set(far_lengths)) if far else [],
                    far_mappings=[[option, list(mapping)] for option, mapping in far], probe=probe,
                    probe_lengths=sorted(set(probe_lengths)), short_probe_lengths=sorted(set(short_probe_lengths)),
                    half_probe=probe and half_probe, head_to_head=head_to_head)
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
    analysis = analyze(plan, runs, read_csv(rpaths["probe"]) if os.path.exists(rpaths["probe"]) else [])

    # 3. The report and the plot (the run's CSV file was written as the job ran), and every run's results together
    save_report(rpaths["report"], report(plan, analysis, os.path.relpath(rpaths["image"], rpaths["folder"])))
    plot(plan, analysis, rpaths["image"])
    write_all_runs(paths)


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    BACKEND_NAME = "ibm_kingston"   # the machine: "ibm_fez", or "ibm_kingston" (the same wiring; free on the Open Plan
                              # since March 2026). "fake_fez" tries the whole script on your own computer, with no QPU
                              # time
    GATE_SET = "y"            # the test circuit (a key of compare_fez.py's GATE_SETS): "y" = only Y gates
    NUM_GATES = 200           # gates in the test circuit (the length everything runs at)
    LENGTHS = [50, 100, 200, 400]   # the calibration's picks also run at these, for break-even
    PREDICT_BREAK_EVEN = True # each code pick of the calibration's also runs, with no correction on its qubit, at the
                              # length today's calibration predicts it breaks even at
    FAR_LENGTHS = [800, 1600] # the code placements in FAR_MAPPINGS (near the top of the file; four on Fez, none on
                              # Kingston) also run at these, for break-evens past 400 gates: 28 more circuits, about
                              # 10 s of QPU time. [] = none
    PROBE = True              # also run the probe (probe_model.py): every qubit at once, no code, read two ways
    PROBE_LENGTHS = [0, 200, 400]   # the probe's lengths (12 circuits with both starting states)
    SHORT_PROBE_LENGTHS = [20, 50, 100]   # the probe also runs at these, to find out how short it could be
                              # (panel_analysis.py, section 5): 24 more circuits with the halves, about 7 s of QPU
                              # time. Its main break-even still comes from PROBE_LENGTHS alone. [] = none
    HALF_PROBE = True         # also run the probe on each half of the chip on its own (no two of its qubits connected),
                              # read the usual way only: 12 more circuits, about 4 s of QPU time. Its rates are what no
                              # correction's lone qubit gets, with no driven neighbours (probe_model.py)
    START_STATES = [0, 1]     # every mapping runs once from each; its error is the average over them
    PER_OPTION = 6            # when picking the panel: how many mappings of each option, spread from best to worst
    PROTECTING = 3            # how many of each code's best placements read out on the best qubit run
    HEAD_TO_HEAD = True       # also no correction on the qubit each code mapping is read out on
    USE_QISKIT = True         # also run each option on the qubits Qiskit's own layout picks today
    SHOTS = 1000              # shots per circuit. The plan printed before submitting says about how much QPU time
    SEED = 3                  # the transpiler seed, as in mapping_sweep.py and the other hardware runs
    NEW_PANEL = False         # True picks a new panel from today's calibration; the earlier one is kept, renamed
    ACCOUNT = None            # only used if .env has no API key: name of a saved IBM account; None = default one
    RESUME = False            # True gets the results of the run submitted last instead of submitting a new one, e.g.
                              # after you stopped waiting for it with Ctrl+C
    FETCH_PROBE_BITS = False  # True gets the probe's raw bits (probe_bits.npz) of earlier runs that don't have them,
                              # on every machine, from IBM Quantum (no QPU time), instead of a new run

    run(BACKEND_NAME, GATE_SET, NUM_GATES, start_states=START_STATES, per_option=PER_OPTION, protecting=PROTECTING,
        lengths=LENGTHS, predict_break_even=PREDICT_BREAK_EVEN, far_lengths=FAR_LENGTHS, probe=PROBE,
        probe_lengths=PROBE_LENGTHS, short_probe_lengths=SHORT_PROBE_LENGTHS, half_probe=HALF_PROBE,
        head_to_head=HEAD_TO_HEAD, use_qiskit=USE_QISKIT, shots=SHOTS, seed=SEED, new_panel=NEW_PANEL,
        account=ACCOUNT, resume=RESUME, fetch_bits=FETCH_PROBE_BITS)
