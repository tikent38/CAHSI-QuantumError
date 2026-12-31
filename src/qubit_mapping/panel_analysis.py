# panel_analysis.py
# Every panel run (mapping_panel_hardware.py) on every machine, pooled, to answer the paper's five research questions
# as far as the runs so far can:
#   1. How much of a small code's error comes from qubit placement, and how much from the choice of code? The split of
#      the spread on the machine (every run), on the calibration data simulator over every placement (every run's
#      ranking.csv), and how much one mapping's error moves from day to day next to how much mappings differ
#   2. How far does the break-even point move when each side gets different qubits? Each calibration code pick's
#      break-even on the machine in every run, side by side for the same placement across days
#   3. Can the calibration data simulator predict the machine? Order, level and the code-or-no-correction call in every
#      run, against IBM's model; and how fast it goes stale: every run predicted again from older daily calibrations
#   4. How good is Qiskit's own placement compared with the calibration's? Their measured errors, run by run
#   5. Can a short probe predict where a code breaks even, and can the probe or past runs pick better qubits than the
#      calibration does? Every break-even prediction scored against the machine, on each machine: the calibration data
#      simulator's, IBM's model's, the probe's (its qubits' flips taken as independent; counted together from its raw
#      bits; and with no correction's rates from the probe run on half the chip at a time, see probe_model.py), the
#      pick's own short runs carried on to the longer lengths, the same mapping's last run, that last run moved by how
#      much the probe changed since, and a baseline with no model at all: the code never pays off. Then whether the
#      probe's miss on no correction comes from driving every qubit at once (the halves against the whole), and each
#      run's no-correction errors predicted from the run before (its probe, and the past runs' own measurements) against
#      that day's calibration data simulator. Two more tables there: how short the probe could be (its break-evens from
#      no gates and just one other length, for each length it ran at), and the placements that also ran past 400 gates
#      (FAR_LENGTHS), scored on their own so that every other score stays on the same lengths in every run
#
# For the paper: this turns the hardware data into its results. It is run after every panel run, and its report has the
# answers so far, with a section for each question in the order above.
#
# It uses no QPU time and needs no IBM connection: it reads each machine's panel folder under panel_runs/, and the
# daily calibrations calibration_snapshot.py saves. The staleness check predicts each run's circuits again from older
# calibrations, which takes a minute or so per run the first time; the results are kept in each panel folder's
# staleness.csv, so running this script again only works out what's new.
#
# The file is in three parts, each under a banner: 1. reading the runs, 2. working out the answers, 3. writing them (a
# report, two plots and a CSV file of every break-even). run(), at the bottom, does them in order.
import contextlib
import io
import os
import re
from datetime import datetime, timedelta

import numpy as np
from qiskit import qpy
from scipy.optimize import curve_fit
from scipy.stats import spearmanr

from mapping_common import CODES, CSV_DIR, IMAGE_DIR, OPTIONS, REPORT_DIR, mapping_text, md_table, run_batch, short_name
from mapping_hardware import calibrated_simulator, load_plan, load_results, read_calibration, split_spread, usable
from mapping_panel_hardware import (CALIBRATION_PICKS, PANEL_ROOT, analyze, break_even_text, model_backend,
                                    pays_off_from, probe_fits, probe_predictions, rank_correlation, rho_text, run_paths)
from calibration_snapshot import CALIBRATION_DIR
from output_tools import INK, MUTED, pyplot, read_csv, save_plot, style, write_csv, write_text
from probe_model import CODE_BASIS, MODEL_GRID, bare_error, code_error, crossing, triple_decays

# The calibration ages the staleness check predicts each run from, in days: for each, the daily calibration taken
# closest to that long before the run's own (within half a day)
STALE_AGES_DAYS = (1, 2, 3, 5, 7, 14, 28)
# The columns of each panel folder's staleness.csv (a row per run and older calibration) and of the break-even CSV file
# (a row per code pick and run)
STALE_COLUMNS = ["job_id", "machine", "run_date", "calibration_file", "age_days", "rho_all", "rho_spread", "mappings"]
BREAK_EVEN_COLUMNS = ["machine", "run_date", "job_id", "code", "q0", "q1", "q2", "read_out_on", "pick", "lengths",
                      "measured_gains", "gain_sds", "machine_crossing", "machine_pays_off_from", "calibration", "model",
                      "probe", "joint_probe", "half_probe", "short_runs", "last_run", "last_run_plus_probe"]
# Every break-even prediction scored in section 5, in the order the report lists them: the three models, the probe
# with its chain's flips counted together and with no correction's rates from the halves, the pick's own short runs
# carried on, its last run as it was and moved by the probe's change, and a baseline with no model at all
PREDICTIONS = ("calibration", "model", "probe", "joint", "half", "short", "last", "diff", "never")
# The short runs' prediction is fit to each side's errors up to this many gates, and makes no call there
SHORT_UPTO = 200
# The predictions scored past the longest of LENGTHS (400 gates), on the placements that ran there: those that say what
# the gain is at any length, and "long", the pick's own runs up to 400 gates carried on
FAR_PREDICTIONS = ("calibration", "model", "probe", "half", "short", "long", "last", "diff", "never")
# Where the break-evens of a probe cut to two lengths are looked for: past twice the longest of FAR_LENGTHS, so that one
# within a factor of two of any break-even the machine showed can be found
LONG_GRID = np.arange(0, 4001)
MACHINE_COLORS = {"fez": "#2a6fdb", "kingston": "#d9480f"}   # each machine's colour in the plots


# ==== 1. Reading the runs =============================================================================================
# Every run with results on every machine, each with the analysis its own report was written from, and the break-evens
# its probe gives in each of the ways section 5 compares

def machine_folders(root, gate_set, num_gates):
    # Each machine's panel folder for this test circuit: {machine name: folder}
    suffix = f"_{gate_set}_{num_gates}"
    if not os.path.isdir(root):
        return {}
    return {name.removesuffix(suffix): os.path.join(root, name) for name in sorted(os.listdir(root))
            if name.endswith(suffix) and os.path.isdir(os.path.join(root, name, "runs"))}


def joint_predictions(runs, fits, bits_path, probe_at):
    # The probe's break-even for each calibration code pick with its chain's flips counted together instead of taken
    # as independent (probe_model.py's triple_decays, from the probe's raw bits at PROBE_LENGTHS, probe_at): {(code,
    # mapping): break-even or None}, {} for a run without the raw bits
    if not fits or not os.path.exists(bits_path):
        return {}
    with np.load(bits_path) as saved:
        data = dict(saved)
    wanted = {(tuple(run["chain_qubits"]), CODE_BASIS[run["option"]]) for run in runs if run["option"] in CODES}
    return {key: found[0]
            for key, found in probe_predictions(runs, fits, triple_decays(data, wanted, probe_at)).items()}


def half_predictions(runs, fits, half_fits):
    # The probe's break-even for each calibration code pick with no correction's rates from the probe run on half the
    # chip at a time (probe_model.py): {(code, mapping): break-even or None}, {} for a run without the halves
    if not fits or not half_fits:
        return {}
    return {key: found[0] for key, found in probe_predictions(runs, fits, readout_fits=half_fits).items()}


def probe_curves(runs, fits, half_fits=None):
    # For each calibration code pick the probe covers, what probe_gain needs: {(code, mapping): (a, r, c, rates)}, its
    # readout qubit's error with no gates and flip chance a gate (from half_fits, the probe on half the chip at a time,
    # if given), the code's fixed cost, and its chain's flip chances, from the same qubits and length probe_predictions
    # uses
    out, readout = {}, fits if half_fits is None else half_fits
    for key, (_, c) in (probe_predictions(runs, fits, readout_fits=half_fits) if fits else {}).items():
        first = min((run for run in runs if (run["option"], tuple(run["mapping"])) == key),
                    key=lambda run: run["num_gates"])
        rates = [fits[q, CODE_BASIS[key[0]]][1] for q in first["chain_qubits"]]
        out[key] = (*readout[first["measured_on"], "z"], c, rates)
    return out


def two_length_probes(runs, probe):
    # What a shorter probe would have said: for each length past 0 the probe ran at, its fits from no gates and that
    # length alone, and the break-even they give each calibration code pick, looked for over LONG_GRID ("probe"), and
    # with no correction's rates from the halves cut the same way ("half", {} where they didn't run): {length: {fits,
    # probe: {(code, mapping): break-even or None}, half: {...}}}
    out = {}
    for n in sorted({int(row["num_gates"]) for row in probe} - {0}):
        fits, half_fits = probe_fits(probe, "all", (0, n)), probe_fits(probe, "half", (0, n))
        out[n] = dict(fits=fits)
        for name, readout in (("probe", None), ("half", half_fits)):
            found = probe_predictions(runs, fits, readout_fits=readout, grid=LONG_GRID)
            out[n][name] = {key: point for key, (point, _) in found.items()}
    return out


def load_runs(folder):
    # Every run in a panel folder whose results came back, oldest first, each with its analysis
    # (mapping_panel_hardware.py's analyze), the joint probe's and the half probe's break-evens (joint_predictions,
    # half_predictions), the probe's and the half probe's gain curves (probe_curves) and what a shorter probe would have
    # said (two_length_probes): [{plan, runs, probe, ranking, paths, analysis, joint, half, curves, half_curves,
    # two_lengths}]
    paths = dict(runs=os.path.join(folder, "runs"))
    entries = []
    for stamp in sorted(os.listdir(paths["runs"])):
        rpaths = run_paths(paths, stamp)
        if not os.path.exists(rpaths["job"]):
            continue
        # The run's plan, and what the machine measured (load_results adds it to runs; what it prints isn't needed here)
        plan, runs = load_plan(rpaths["job"])
        with contextlib.redirect_stdout(io.StringIO()):
            saved = load_results(rpaths["results"], plan, runs)
        if not saved:
            print(f"Note: run {stamp} in {folder} has no results yet (get them with RESUME = True); left out")
            continue
        for run in runs:   # the first runs were all at one length, and didn't write it down
            run.setdefault("num_gates", plan["num_gates"])
        probe = read_csv(rpaths["probe"]) if os.path.exists(rpaths["probe"]) else []
        ranking = read_csv(rpaths["ranking"]) if os.path.exists(rpaths["ranking"]) else []
        analysis = analyze(plan, runs, probe)
        fits, half_fits = analysis["fits"], analysis["half_fits"]
        entries.append(dict(plan=plan, runs=runs, probe=probe, ranking=ranking, paths=rpaths, analysis=analysis,
                            joint=joint_predictions(runs, fits, rpaths["probe_bits"], plan.get("probe_lengths")),
                            half=half_predictions(runs, fits, half_fits), curves=probe_curves(runs, fits),
                            half_curves=probe_curves(runs, fits, half_fits),
                            two_lengths=two_length_probes(runs, probe)))
    return entries


def run_label(entry):
    # A run as the report names it: its machine and the day it was submitted, e.g. "fez 2026-12-17"
    plan = entry["plan"]
    return f"{plan['backend'].removeprefix('ibm_').removeprefix('fake_')} {plan['submitted'][:10]}"


def calibration_files(machine, folder):
    # Every saved calibration of machine, [(when it was taken, path)], oldest first: the daily snapshots, and the ones
    # the panel runs saved (a fake backend's are in its panel folder)
    found = {}
    for where in (CALIBRATION_DIR, os.path.join(folder, "calibrations"), CSV_DIR):
        if not os.path.isdir(where):
            continue
        for name in os.listdir(where):
            # The time is in the file's name, e.g. ibm_fez_calibrations_2026-12-17T02_37_28Z.csv
            stamp = re.search(r"(\d{4}-\d{2}-\d{2})T(\d{2})_(\d{2})_(\d{2})Z", name)
            if name.startswith(f"{machine}_calibrations_") and name.endswith(".csv") and stamp:
                taken = datetime.fromisoformat("{}T{}:{}:{}+00:00".format(*stamp.groups()))
                found.setdefault(name, (taken, os.path.join(where, name)))
    return sorted(found.values())


# ==== 2. Working out the answers ======================================================================================
# One part for each research question, numbered as in the report. Part 3 turns what they return into text

# ---- 1. Placement against code ----

def ranking_shares(rows):
    # The calibration data simulator's split of the spread over every placement of each code, from a run's ranking.csv:
    # each placement next to no correction on the qubit it is read out on. {code: {placement, option, rest}}
    summary, keys = {}, []
    for row in rows:
        mapping = tuple(int(row[q]) for q in ("q0", "q1", "q2") if row[q] != "")
        summary[row["option"], mapping] = dict(predicted=float(row["predicted_error"]))
        keys.append((row["option"], mapping, int(row["measured_on"])))
    # Pair each placement with no correction on its readout qubit, then split the spread of the pairs' errors
    shares = {}
    for code in CODES:
        pairs = [dict(code_key=(option, mapping), plain_key=(OPTIONS[0], (qubit,)))
                 for option, mapping, qubit in keys if option == code and (OPTIONS[0], (qubit,)) in summary]
        if len(pairs) >= 2:
            shares[code] = split_spread(summary, pairs, "predicted")
    return shares


def day_to_day(entries):
    # For each option, over the mappings of one machine that ran at NUM_GATES in two or more runs: the typical standard
    # deviation of one mapping's measured error from run to run, next to the standard deviation across the mappings'
    # averages. {option: (within, across, mappings)} or {} with fewer than two runs
    by_key = {}   # every measured error of each mapping, one for each run it was in
    for entry in entries:
        for key, mapping in entry["analysis"]["summary"].items():
            by_key.setdefault(key, []).append(mapping["measured"])
    out = {}
    for option in OPTIONS:
        mine = [values for (name, _), values in by_key.items() if name == option and len(values) >= 2]
        if len(mine) >= 2:
            out[option] = (float(np.median([np.std(values, ddof=1) for values in mine])),
                           float(np.std([np.mean(values) for values in mine], ddof=1)), len(mine))
    return out


# ---- 2. Break-even ----
# Every prediction's break-even next to the machine's, for each code pick in each run (break_even_rows), and the scores
# section 5 gives them. The gain at a length is no correction's error minus the code's, so above 0 the code is better,
# and the break-even is where the gain first gets above 0

def pick_group(why):
    # Which of the calibration's picks a code mapping is, from its labels: protecting the best qubit or the best
    # placement anywhere, picked on day 1 (the panel), today, or both
    kinds, days = [], []
    for label in why:
        for kind in CALIBRATION_PICKS:
            if label.startswith(kind):
                kinds.append(kind)
                days.append("today" if label.startswith(f"{kind} today") else "day 1")
    if not kinds:
        return "-"
    return f"{' / '.join(dict.fromkeys(kinds))}, {' and '.join(sorted(set(days)))}"


def probe_gain(curve, n):
    # The probe model's gain after n gates (no correction's error minus the code's), from one of probe_curves' values
    a, r, c, rates = curve
    return float(bare_error(a, r, n) - code_error(c, rates, n))


def side_errors(runs, option, mapping):
    # One mapping's measured error at each length it ran at, averaged over the starting states: {length: error}
    found = {}
    for run in runs:
        if run["option"] == option and tuple(run["mapping"]) == tuple(mapping):
            found.setdefault(run["num_gates"], []).append(run["error"])
    return {n: float(np.mean(errors)) for n, errors in found.items()}


def short_curve(n, fixed, decay):
    # An error after n gates: a fixed part, and a share that heads for 0.5, shrinking by decay a gate
    return fixed + (1 - 2 * fixed) * (1 - decay ** np.asarray(n, dtype=float)) / 2


def fit_short(errors, upto):
    # short_curve's two numbers fit to errors ({length: error}) up to upto gates, or None with fewer than two lengths
    # there or no fit
    lengths = sorted(n for n in errors if n <= upto)
    if len(lengths) < 2:
        return None
    ys = [errors[n] for n in lengths]
    try:
        found, _ = curve_fit(short_curve, lengths, ys, p0=(min(ys[0] * 0.8, 0.48), 0.999),
                             bounds=([0, 0.9], [0.49, 1.0]))
    except (RuntimeError, ValueError):
        return None
    return tuple(found)


def short_run_gains(runs, code, mapping, qubit, lengths, upto=SHORT_UPTO):
    # The short runs' prediction for one code pick: each side (the code, and no correction on qubit) fit with
    # short_curve to its own measured errors up to upto gates, and carried on. ({length: the gain there, None up to
    # upto, where the fit saw the answer}, where the carried-on gains cross 0 on MODEL_GRID), or None if a side doesn't
    # fit
    bare, coded = fit_short(side_errors(runs, OPTIONS[0], (qubit,)), upto), fit_short(side_errors(runs, code, mapping),
                                                                                     upto)
    if bare is None or coded is None:
        return None
    gains = {n: None if n <= upto else float(short_curve(n, *bare) - short_curve(n, *coded)) for n in lengths}
    return gains, crossing(MODEL_GRID, short_curve(MODEL_GRID, *bare) - short_curve(MODEL_GRID, *coded))


def crossing_of(gains):
    # crossing() of gains given as {length: gain}
    lengths = sorted(gains)
    return crossing(lengths, [gains[n] for n in lengths])


def last_run_gains(before, curve, far=False):
    # What a pick's last run (before, {gains, far, curve}, or None) says its gains are now: as they were ("last"), and
    # each moved by how much the probe's gain at that length changed between then and today (curve) ("diff"), where the
    # probe covered the pick both times. At the lengths up to the longest of LENGTHS, or (far) past it. {name: {length:
    # gain}}, {} without a last run, or one that didn't run there
    gains = before["far" if far else "gains"] if before else {}
    if not gains:
        return {}
    said = dict(last=gains)
    if curve is not None and before["curve"] is not None:
        said["diff"] = {n: gain + probe_gain(curve, n) - probe_gain(before["curve"], n) for n, gain in gains.items()}
    return said


def far_part(entry, row, near, before):
    # What a code pick did past the longest of LENGTHS (at FAR_LENGTHS, or a predicted break-even out there), and what
    # each of FAR_PREDICTIONS said its gain would be there: {lengths, gains, sd, said: {name: {length: gain}}}, or None
    # if it didn't run there. row: from mapping_panel_hardware.py's break_even, near how many of its lengths come before
    # these; before: the pick's last run (last_run_gains). The two simulators' gains are from the circuits that ran, the
    # probe's from its curves; a baseline that the code never pays off counts as a gain of 0
    key, lengths = (row["code"], tuple(row["mapping"])), row["lengths"][near:]
    if not lengths:
        return None
    gains = {value: dict(zip(lengths, row["gains"][value][near:])) for value in ("measured", "predicted", "model")}
    said = dict(calibration=gains["predicted"], model=gains["model"], never=dict.fromkeys(lengths, 0.0))
    for name, curves in (("probe", entry["curves"]), ("half", entry["half_curves"])):
        if key in curves:
            said[name] = {n: probe_gain(curves[key], n) for n in lengths}
    for name, upto in (("short", SHORT_UPTO), ("long", max(entry["plan"]["lengths"]))):
        carried_on = short_run_gains(entry["runs"], *key, row["qubit"], lengths, upto)
        if carried_on is not None:
            said[name] = carried_on[0]
    said |= last_run_gains(before, entry["curves"].get(key), far=True)
    return dict(lengths=lengths, gains=list(gains["measured"].values()), sd=row["sd"][near:], said=said)


def break_even_rows(entries):
    # Every calibration code pick in every run of one machine (entries oldest first): its measured gains by length,
    # where the machine's gains cross 0 and from where they stay above it, and each prediction's break-even
    # (PREDICTIONS; "missing" where there is none): the models'; the joint probe's and the half probe's; the short runs'
    # (short_run_gains); where the same mapping's gains crossed 0 in its last run before this one ("last"), and where
    # they cross once each is moved by how much the probe's gain there changed since that run ("diff": the last run's
    # gain plus today's probe gain minus the last run's probe gain); and never ("never", None everywhere). Where a
    # prediction says what the gain is at each length (the last run, moved or not, and the short runs), "said" has it,
    # {name: {length: gain}}, for says_better. A cut-down probe's break-evens are in "two_lengths", {(name, length):
    # break-even} (two_length_probes).
    # All of that is over the lengths up to the longest of LENGTHS (400 gates), which every run has, so every run's
    # scores are over the same lengths. What a pick did past it is in "far" (far_part), and what the machine did over
    # every length it ran at in "full" ({lengths, gains, sd, crossing, pays_off})
    rows, last = [], {}   # last: what each pick did in its last run, for the runs after it (last_run_gains)
    for entry in entries:
        predicted = {(item["option"], tuple(item["mapping"])): item for item in entry["analysis"]["at_predicted"]}
        longest = max(entry["plan"]["lengths"])
        for row in entry["analysis"]["break_even"]:
            key = (row["code"], tuple(row["mapping"]))
            item, curve, before = predicted.get(key, {}), entry["curves"].get(key), last.get(key)
            # Its lengths in two: up to 400 gates, which every score is over, and past it
            near = sum(n <= longest for n in row["lengths"])
            lengths, gains = row["lengths"][:near], row["gains"]["measured"][:near]
            far = far_part(entry, row, near, before)
            # The predictions that say what the gain is at each length: the last run's two, and the short runs'
            said = last_run_gains(before, curve)
            short = short_run_gains(entry["runs"], *key, row["qubit"], lengths)
            if short is not None:
                said["short"] = short[0]
            rows.append(dict(label=run_label(entry), job_id=entry["plan"]["job_id"], code=row["code"],
                             mapping=tuple(row["mapping"]), qubit=row["qubit"], pick=pick_group(row["why"]),
                             lengths=lengths, gains=gains, sd=row["sd"][:near], crossing=crossing(lengths, gains),
                             pays_off=pays_off_from(lengths, gains), far=far,
                             full=dict(lengths=row["lengths"], gains=row["gains"]["measured"], sd=row["sd"],
                                       crossing=crossing(row["lengths"], row["gains"]["measured"]),
                                       pays_off=row["pays_off"]),
                             two_lengths={(name, n): found[name].get(key, "missing")
                                          for n, found in entry["two_lengths"].items() for name in ("probe", "half")},
                             **{name: item.get(name, "missing") for name in ("calibration", "model", "probe")},
                             joint=entry["joint"].get(key, "missing"), half=entry["half"].get(key, "missing"),
                             short="missing" if short is None else short[1],
                             **{name: crossing_of(said[name]) if name in said else "missing"
                                for name in ("last", "diff")},
                             never=None, said=said))
            last[key] = dict(gains=dict(zip(lengths, gains)), curve=curve,
                             far=dict(zip(far["lengths"], far["gains"])) if far else {})
    return rows


def says_better(row, name, length):
    # Whether a prediction (a key of PREDICTIONS) says the code beats no correction at this length: past its
    # break-even, or, for one that says what the gain is at this length (row["said"]: a break-even can't say "better,
    # then worse again", as a code next to a noisier qubit does), that gain above 0. None where it makes no call (the
    # short runs, at the lengths they were fit to)
    said = row["said"].get(name, {})
    if length in said:
        return None if said[length] is None else said[length] > 0
    return row[name] is not None and length > row[name]


def sign_score(row, name):
    # How a prediction does against the machine: at each length past the shortest the code ran at where the machine's
    # gain was clear (beyond two standard deviations of shot noise), whether it had the sign right (says_better). The
    # shortest is left out for every prediction: the probe's predictions take the code's fixed cost from its own error
    # there, so they would be scored partly on what they were fit to. (right, clear)
    right = clear = 0
    for length, gain, sd in list(zip(row["lengths"], row["gains"], row["sd"]))[1:]:
        says = says_better(row, name, length)
        if abs(gain) <= 2 * sd or says is None:
            continue
        clear += 1
        right += (gain > 0) == says
    return right, clear


def verdict(row):
    # What the machine said at the longest length a code pick ran at: True if the code was clearly better than no
    # correction there (by more than two standard deviations), False if clearly worse, None if it can't tell
    gain, sd = row["gains"][-1], row["sd"][-1]
    return True if gain > 2 * sd else False if gain < -2 * sd else None


def prediction_scores(rows, name):
    # How one prediction (a key of PREDICTIONS) did over rows (break_even_rows), three ways:
    #   - sign: sign_score at every length where the machine was clear
    #   - the call at each pick's longest length (400 gates): does the code clearly beat no correction there
    #     (says_better)? How many calls it got right, of the picks where the machine was clear, the wins it caught and
    #     its false alarms
    #   - how close: its break-even over where the machine's gains crossed 0, for the picks whose gains crossed after
    #     the shortest length and stayed above (not for the short runs: those crossings are mostly among the lengths
    #     they were fit to)
    # None if the prediction is missing for every row
    mine = [row for row in rows if row[name] != "missing"]
    if not mine:
        return None
    signs = [sign_score(row, name) for row in mine]
    calls = [(says_better(row, name, row["lengths"][-1]), verdict(row)) for row in mine if verdict(row) is not None]
    calls = [(says, did) for says, did in calls if says is not None]
    ratios = [] if name == "short" else [row[name] / row["crossing"] for row in mine
                                         if row[name] is not None and row["crossing"] and row["pays_off"] is not None]
    return dict(picks=len(mine), right=sum(r for r, _ in signs), clear=sum(c for _, c in signs), calls=len(calls),
                calls_right=sum(says == did for says, did in calls), wins=sum(did for _, did in calls),
                caught=sum(says and did for says, did in calls), false=sum(says and not did for says, did in calls),
                ratios=ratios)


def rate_agreement(entries, n):
    # How well no gates and n gates alone give each probed qubit's flip chance a gate, against no gates and the probe's
    # longest length: over every qubit and way of reading it, the median of the first over the second, and their rank
    # correlation, each the median over the runs
    ratios, rhos = [], []
    for entry in entries:
        fits, longest = entry["two_lengths"][n]["fits"], entry["two_lengths"][max(entry["two_lengths"])]["fits"]
        pairs = np.array([(fits[key][1], longest[key][1]) for key in longest if longest[key][1] > 0])
        ratios.append(np.median(pairs[:, 0] / pairs[:, 1]))
        rhos.append(spearmanr(pairs[:, 0], pairs[:, 1]).statistic)
    return float(np.median(ratios)), float(np.median(rhos))


def short_probe_scores(entries, rows):
    # How each cut-down probe (two_length_probes) does on one machine's code picks (rows, from break_even_rows), over
    # only the runs whose probe ran at every length any of them did, so that every length is scored on the same picks:
    # [{name, num_gates, runs, scores (prediction_scores), median (the median break-even, inf for none by the end of
    # LONG_GRID), close, crossed, ratio, rho}]. close: of the picks that crossed 0 after their shortest length and
    # stayed above, at any length they ran at (crossed), how many it put within a factor of two of there; ratio and rho
    # from rate_agreement
    lengths = sorted({n for entry in entries for n in entry["two_lengths"]})
    same = [entry for entry in entries if set(lengths) <= set(entry["two_lengths"])]
    jobs = {entry["plan"]["job_id"] for entry in same}
    out = []
    for name in ("probe", "half"):
        for n in lengths if same else ():
            mine = [dict(row, two=row["two_lengths"][name, n]) for row in rows if row["job_id"] in jobs]
            mine = [row for row in mine if row["two"] != "missing"]
            if not mine:
                continue
            ends = [(row["two"], row["full"]["crossing"]) for row in mine
                    if row["full"]["crossing"] and row["full"]["pays_off"] is not None]
            ratio, rho = rate_agreement(same, n)
            out.append(dict(name=name, num_gates=n, runs=len(same), scores=prediction_scores(mine, "two"),
                            median=float(np.median([np.inf if row["two"] is None else row["two"] for row in mine])),
                            close=sum(said is not None and 0.5 <= said / end <= 2 for said, end in ends),
                            crossed=len(ends), ratio=ratio, rho=rho))
    return out


def far_score(rows, name):
    # How one of FAR_PREDICTIONS does past the longest of LENGTHS, over the picks that ran there: at each length where
    # the machine's gain was clear (beyond two standard deviations of shot noise), whether it had the sign right.
    # (right, clear), or None if it says nothing about any of them
    found = [(far["said"][name][n], gain, sd) for far in (row["far"] for row in rows if row["far"])
             for n, gain, sd in zip(far["lengths"], far["gains"], far["sd"]) if n in far["said"].get(name, {})]
    clear = [(says > 0) == (gain > 0) for says, gain, sd in found if abs(gain) > 2 * sd]
    return (sum(clear), len(clear)) if found else None


# ---- 3. How far the calibration data simulator can be trusted, and how fast it goes stale ----

def older_calibrations(files, own):
    # The daily calibrations to predict a run again from, out of all of its machine's (files, from calibration_files):
    # for each of STALE_AGES_DAYS, the one taken closest to that long before the run's own calibration (own, when it was
    # taken), if one is within half a day of it. {path: when it was taken}
    wanted = {}
    for age in STALE_AGES_DAYS:
        near = [(abs((own - taken) - timedelta(days=age)), taken, path) for taken, path in files
                if (own - taken) >= timedelta(hours=12)]
        if near and min(near)[0] <= timedelta(hours=12):
            _, taken, path = min(near)
            wanted[path] = taken
    return wanted


def predict_again(entry, circuits, path):
    # One run's circuits at NUM_GATES (circuits: all of the run's) predicted again from the older calibration at path,
    # and the rank correlation of that prediction with what the machine measured: ({"all": over every mapping, "spread":
    # over the spread, each as rank_correlation returns it}, how many mappings)
    plan, runs, summary = entry["plan"], entry["runs"], entry["analysis"]["summary"]
    # The calibration data simulator, built from the older numbers
    numbers, cz, lengths, _ = read_calibration(path)
    qubits, edges = usable(numbers, cz, model_backend(plan["backend"]))
    _, sim, readout = calibrated_simulator(numbers, cz, lengths, qubits, edges, model_backend(plan["backend"]))
    # Each mapping's error on it, one for each starting state
    main = [i for i, run in enumerate(runs) if run["num_gates"] == plan["num_gates"]]
    by_key = {}
    for i, row in zip(main, run_batch([(dict(exact_p1=runs[i]["exact_p1"]), circuits[i]) for i in main], sim,
                                      readout)):
        by_key.setdefault((runs[i]["option"], tuple(runs[i]["mapping"])), []).append(row["error"])
    # How alike the simulator's order of the mappings and the machine's are
    keys = [key for key in by_key if key in summary]
    spread = [key for key in keys if any(why.startswith("spread") for why in summary[key]["why"])]
    rho = {name: rank_correlation([np.mean(by_key[key]) for key in mine], [summary[key]["measured"] for key in mine])
           for name, mine in (("all", keys), ("spread", spread))}
    return rho, len(keys)


def staleness(entries, machine, folder, cache_path):
    # Every run predicted again from the daily calibrations taken STALE_AGES_DAYS before its own (older_calibrations):
    # the rank correlation of each old prediction with the machine's errors at NUM_GATES, over every mapping and over
    # the spread (predict_again). Kept in cache_path, so only new runs and calibrations are worked out. Returns the
    # rows, [{STALE_COLUMNS}]
    done = {(row["job_id"], row["calibration_file"]): row for row in read_csv(cache_path)} if os.path.exists(
        cache_path) else {}
    files = calibration_files(machine, folder)
    for entry in entries:
        plan = entry["plan"]
        own = datetime.fromisoformat(plan["calibration_taken"])
        new = {path: taken for path, taken in older_calibrations(files, own).items()
               if (plan["job_id"], os.path.basename(path)) not in done}
        if not new:
            continue
        with open(entry["paths"]["circuits"], "rb") as f:   # the very circuits that ran on the machine
            circuits = qpy.load(f)
        for path, taken in new.items():
            rho, count = predict_again(entry, circuits, path)
            done[plan["job_id"], os.path.basename(path)] = dict(
                job_id=plan["job_id"], machine=machine, run_date=plan["submitted"][:10],
                calibration_file=os.path.basename(path), age_days=round((own - taken).total_seconds() / 86400, 2),
                rho_all="" if rho["all"] is None else round(rho["all"][0], 4),
                rho_spread="" if rho["spread"] is None else round(rho["spread"][0], 4), mappings=count)
            print(f"Staleness: {run_label(entry)} predicted from {os.path.basename(path)}")
    rows = list(done.values())
    write_csv(cache_path, STALE_COLUMNS, [[row[column] for column in STALE_COLUMNS] for row in rows])
    return rows


# ---- 4. Qiskit's pick against the calibration's ----

def choice_rows(entries):
    # For every run and option, the measured error (and its standard deviation) of Qiskit's pick today, the
    # calibration's pick today and its pick on day 1, and the lowest measured: [{label, option, qiskit, calibration,
    # first, lowest}], each pick (error, sd) or None
    rows = []
    for entry in entries:
        summary = entry["analysis"]["summary"]
        for option, choice in entry["analysis"]["choices"].items():
            picks = {name: (summary[key]["measured"], summary[key]["sd"]) if key else None
                     for name, key in choice["keys"].items()}
            rows.append(dict(label=run_label(entry), option=option, lowest=choice["lowest"], **picks))
    return rows


def head_to_head(rows, first, second):
    # Over rows (choice_rows) where both picks ran: how often first's error was lower than second's by more than two
    # standard deviations, how often higher, and the median difference (first minus second)
    pairs = [(row[first], row[second]) for row in rows if row[first] and row[second]]
    if not pairs:
        return None
    gaps = [a[0] - b[0] for a, b in pairs]
    sds = [np.hypot(a[1], b[1]) for a, b in pairs]
    return dict(lower=sum(g < -2 * s for g, s in zip(gaps, sds)), higher=sum(g > 2 * s for g, s in zip(gaps, sds)),
                runs=len(pairs), median=float(np.median(gaps)))


# ---- 5. The probe and past runs ----

def bare_misses(entries):
    # No correction's measured error minus what the probe predicts for it (bare_error), for every no-correction mapping
    # of every run of one machine at each of the run's LENGTHS: {length: {"all": [...], "both": [...], "half": [...]}},
    # "all" from the probe on every qubit at once, "half" from the probe on half the chip at a time, and "both" the
    # first over only the mappings the second has, so the two can be set side by side
    out = {}
    for entry in entries:
        fits, half = entry["analysis"]["fits"], entry["analysis"]["half_fits"]
        by_key = {}
        for run in entry["runs"]:
            if run["option"] == OPTIONS[0] and run["num_gates"] in entry["plan"].get("lengths", ()):
                by_key.setdefault((run["measured_on"], run["num_gates"]), []).append(run["error"])
        for (qubit, n), errors in by_key.items():
            if (qubit, "z") not in fits:
                continue
            measured, mine = float(np.mean(errors)), out.setdefault(n, dict(all=[], both=[], half=[]))
            mine["all"].append(measured - float(bare_error(*fits[qubit, "z"], n)))
            if (qubit, "z") in half:
                mine["both"].append(mine["all"][-1])
                mine["half"].append(measured - float(bare_error(*half[qubit, "z"], n)))
    return out


def next_run_rows(entries):
    # Each run after the first on a machine, its mappings at NUM_GATES ranked by four predictions made before or
    # without it: that day's calibration data simulator, IBM's model, the past runs (each mapping's average measured
    # error in the runs before), and, for no correction, the run before's probe (its z-way fit on that qubit). For each
    # prediction and option: the rank correlation with the machine and the measured error of the mapping it ranks
    # lowest, over the mappings every prediction covers. [{label, option, name, rho, pick, lowest, mappings}]
    rows = []
    for k in range(1, len(entries)):
        entry, before = entries[k], entries[k - 1]
        summary = entry["analysis"]["summary"]
        past = {}
        for earlier in entries[:k]:
            for key, mapping in earlier["analysis"]["summary"].items():
                past.setdefault(key, []).append(mapping["measured"])
        fits, main = before["analysis"]["fits"], entry["plan"]["num_gates"]
        for option in OPTIONS:
            # Each prediction's error for every mapping that ran both today and before
            keys = [key for key in summary if key[0] == option and key in past]
            guesses = dict(calibration={key: summary[key]["predicted"] for key in keys},
                           model={key: summary[key]["model"] for key in keys},
                           past={key: float(np.mean(past[key])) for key in keys})
            if option == OPTIONS[0] and fits:
                guesses["probe"] = {key: float(bare_error(*fits[key[1][0], "z"], main)) for key in keys
                                    if (key[1][0], "z") in fits}
            common = [key for key in keys if all(key in guess for guess in guesses.values())]
            if len(common) < 4 and "probe" in guesses:   # the probe missed too many qubits: leave it out instead
                del guesses["probe"]
                common = keys
            if len(common) < 4:
                continue
            # How well each puts them in order, and how the one it would have picked did
            lowest = min(summary[key]["measured"] for key in common)
            for name, guess in guesses.items():
                rho = rank_correlation([guess[key] for key in common], [summary[key]["measured"] for key in common])
                pick = min(common, key=lambda key: guess[key])
                rows.append(dict(label=run_label(entry), option=option, name=name, rho=rho,
                                 pick=summary[pick]["measured"], lowest=lowest, mappings=len(common)))
    return rows


# ==== 3. Writing the answers ==========================================================================================
# The report, a section for each research question (rq1_section to rq5_section), then the CSV file of every break-even
# and the two plots

# What the report and the plots call each prediction
NAMES = dict(calibration="the calibration data simulator", model="IBM's model", probe="the probe",
             joint="the probe, joint bits", half="the probe, halves for no correction",
             short=f"short runs (to {SHORT_UPTO} gates), carried on",
             long="its runs up to 400 gates, carried on", last="the mapping's last run",
             diff="its last run + the probe's change", never="the code never pays off", past="past runs")


def share_text(shares):
    # A split of the spread, e.g. "54% / 9% / 36%" (placement / code or no correction / the rest)
    return "-" if not shares else f"{shares['placement']:.0%} / {shares['option']:.0%} / {shares['rest']:.0%}"


def rq1_section(machines):
    # Question 1, whether the placement or the code matters more: each run's split of the spread on the machine and on
    # the calibration data simulator, then how much one mapping's error moves from day to day on each machine
    lines = ["## 1. Placement against code", "",
             "The spread of the errors split three ways, as in mapping_sweep.py: which placement / whether it uses the "
             "code / the rest (the code's benefit changing from placement to placement). On the machine, over the "
             "codes' same-qubit pairs that ran at NUM_GATES; on the calibration data simulator, over the same pairs "
             "and over every placement on the chip (the run's ranking).", ""]
    rows = []
    for machine, entries in machines.items():
        for entry in entries:
            everywhere = ranking_shares(entry["ranking"])
            for code in CODES:
                shares = entry["analysis"]["shares"].get(code, {})
                rows.append([run_label(entry), short_name(code), share_text(shares.get("measured")),
                             share_text(shares.get("predicted")), share_text(everywhere.get(code))])
    lines += md_table(["run", "code", "machine", "simulator, same pairs", "simulator, every placement"], rows,
                      "<<>>>") + [""]
    for machine, entries in machines.items():
        moves = day_to_day(entries)
        if moves:
            lines += [f"Day to day on {machine}: how much one mapping's measured error moves from run to run (the "
                      "median standard deviation), next to how much the mappings' averages differ.", ""]
            lines += md_table(["option", "one mapping, run to run", "across mappings", "mappings"],
                              [[short_name(option), f"{within:.4f}", f"{across:.4f}", count]
                               for option, (within, across, count) in moves.items()], "<>>>") + [""]
    return lines


def prediction_text(value):
    # A predicted break-even in the report: "-" where there is none
    return "-" if value == "missing" else break_even_text(value)


def rq2_section(rows):
    # Question 2, how far the break-even moves with the qubits: each code pick's break-even on the machine in each run,
    # next to each prediction's (rows: break_even_rows, every machine's)
    lines = ["## 2. Break-even", "",
             "Each calibration code pick in each run: where the machine's gains (no correction's error minus the "
             "code's) first cross 0 between the lengths it ran at, and from which length they stay above 0, next to "
             "where each prediction put it. The same placement in different runs shows how far its break-even moves "
             "from day to day; different placements in one run, how far it moves with the qubits.", ""]
    if not rows:
        return lines + ["No code pick ran at more than one length yet.", ""]
    table = [[row["label"], short_name(row["code"]), mapping_text(row["mapping"]), row["qubit"], row["pick"],
              "-" if row["full"]["crossing"] is None else f"{row['full']['crossing']:.0f}",
              "-" if row["full"]["pays_off"] is None else row["full"]["pays_off"], prediction_text(row["calibration"]),
              prediction_text(row["model"]), prediction_text(row["probe"]), prediction_text(row["joint"])]
             for row in rows]
    lines += md_table(["run", "code", "mapping", "read out on", "pick", "machine: crosses 0 at",
                       "machine: stays above from", "calibration data simulator", "IBM's model", "the probe",
                       "the probe, joint bits"], table, "<<<><>>>>>>") + [""]
    return lines


def trust_part(machines):
    # Section 3's first table: how well each run's own calibration, and IBM's model, predicted it
    lines = ["## 3. How far the calibration data simulator can be trusted", "",
             "Each run's rank correlation between each prediction and the machine at NUM_GATES (1 = the same order), "
             "with a 95% range from resampling the mappings, the level (how many times the predicted error the "
             "machine's was, median over the option's mappings) and on how many same-qubit pairs each had the lower "
             "of code and no correction right.", ""]
    rows = []
    for entries in machines.values():
        for entry in entries:
            a = entry["analysis"]
            pairs = a["pairs"]
            for value in ("predicted", "model"):
                name = "calibration data simulator" if value == "predicted" else "IBM's model"
                rows.append([run_label(entry), name, rho_text(a["rho"][value, "all"]),
                             rho_text(a["rho"][value, "spread"]),
                             " / ".join("-" if a["levels"][value, option] is None
                                        else f"{a['levels'][value, option]:.2f}x" for option in OPTIONS),
                             f"{sum((p[value] > 0) == (p['measured'] > 0) for p in pairs)} of {len(pairs)}"])
    return lines + md_table(["run", "prediction", "order: all", "order: spread", "level: none / bit / phase",
                             "code call right"], rows, "<<>>>>") + [""]


def stale_part(machines, stale):
    # Section 3's second: the same rank correlation when each run is predicted from older and older calibrations (stale,
    # from staleness), from the run's own (day 0) down to IBM's model, whose numbers are the oldest
    lines = ["### How fast it goes stale", "",
             "Each run predicted again from the daily calibration taken about that many days before its own (the "
             "spread's rank correlation, median over runs; day 0 is the run's own calibration).", ""]
    table = []
    for machine, entries in machines.items():
        own = [entry["analysis"]["rho"]["predicted", "spread"] for entry in entries]
        own = [rho[0] for rho in own if rho]
        model = [entry["analysis"]["rho"]["model", "spread"] for entry in entries]
        model = [rho[0] for rho in model if rho]
        if own:
            table.append([machine, "0", f"{np.median(own):.2f}", len(own)])
        mine = [row for row in stale if row["machine"] == machine and row["rho_spread"] != ""]
        for age in STALE_AGES_DAYS:
            near = [float(row["rho_spread"]) for row in mine if abs(float(row["age_days"]) - age) <= 0.5]
            if near:
                table.append([machine, str(age), f"{np.median(near):.2f}", len(near)])
        if model:
            table.append([machine, "IBM's model", f"{np.median(model):.2f}", len(model)])
    return lines + (md_table(["machine", "calibration age (days)", "order: spread", "runs"], table, "<>>>") if table
                    else ["No older daily calibrations saved yet."]) + [""]


def rq3_section(machines, stale):
    # Question 3, whether the calibration data simulator predicts the machine, and how fast it goes stale
    return trust_part(machines) + stale_part(machines, stale)


def rq4_section(rows):
    # Question 4, Qiskit's own pick against the calibration's: how often each was better, over every run, then every
    # run's picks (rows: choice_rows, every machine's)
    lines = ["## 4. Qiskit's pick against the calibration's", "",
             "For each option, how often one pick's measured error was lower than the other's by more than two "
             "standard deviations of shot noise, and the median difference (first minus second; below 0, the first was "
             "better).", ""]
    table = []
    for option in OPTIONS:
        mine = [row for row in rows if row["option"] == option]
        for first, second, label in (("qiskit", "calibration", "Qiskit's today vs the calibration's today"),
                                     ("qiskit", "first", "Qiskit's today vs the calibration's day-1 pick"),
                                     ("calibration", "first", "the calibration's today vs its day-1 pick")):
            found = head_to_head(mine, first, second)
            if found:
                table.append([short_name(option), label, f"{found['lower']} / {found['higher']} of {found['runs']}",
                              f"{found['median']:+.4f}"])
    lines += md_table(["option", "picks", "first lower / higher", "median difference"], table, "<<>>") + [""]
    lines += md_table(["run", "option", "Qiskit's today", "the calibration's today", "the calibration's day 1",
                       "lowest measured"],
                      [[row["label"], short_name(row["option"]),
                        *("-" if row[name] is None else f"{row[name][0]:.4f}" for name in ("qiskit", "calibration",
                                                                                            "first")),
                        f"{row['lowest']:.4f}"] for row in rows], "<<>>>>") + [""]
    return lines


def fraction_text(part, whole):
    # e.g. "16 / 20 (80%)", or "-" of nothing
    return f"{part} / {whole} ({part / whole:.0%})" if whole else "-"


def machine_of(row):
    # The machine a break_even_rows row ran on, as run_label names it, e.g. "fez"
    return row["label"].split()[0]


def score_table(rows, machines):
    # prediction_scores as section 5's table shows them: a line for each machine (and both together) and prediction
    groups = [(machine, [row for row in rows if machine_of(row) == machine]) for machine in machines]
    if len(groups) > 1:
        groups.append(("both", rows))
    table = []
    for machine, mine in groups:
        for name in PREDICTIONS:
            found = prediction_scores(mine, name)
            if found is None:
                continue
            ratios = found["ratios"]
            close = "-" if not ratios else (f"{sum(0.5 <= x <= 2 for x in ratios)} of {len(ratios)} "
                                            f"(median {np.median(ratios):.2f}x)")
            table.append([machine, NAMES[name], found["picks"], fraction_text(found["right"], found["clear"]),
                          fraction_text(found["calls_right"], found["calls"]),
                          f"{found['caught']} of {found['wins']} / {found['false']}", close])
    return table


def miss_text(values):
    # The median of no correction's misses (bare_misses), with how many, e.g. "-0.0370 (24)"
    return f"{np.median(values):+.4f} ({len(values)})" if values else "-"


def short_probe_section(machines, rows):
    # Section 5's table of how short the probe could be
    lines = ["### How short could the probe be?", "",
             "The probe cut down to two lengths, no gates and one other (8 circuits), with everything else the same. "
             "Each machine's lengths are scored on the same picks: those of the runs whose probe ran at every length "
             "listed. Sign and at 400 gates are the scores above; within 2x is over the picks whose gains crossed 0 "
             "after the shortest length and stayed above, at any length they ran at (one it says never breaks even "
             "counts as a miss). Where the codes rarely break even, a probe that puts every break-even later gets more "
             "signs right without being any better, so its median break-even is next to them. The last two columns "
             "don't depend on the codes: each probed qubit's flip chance a gate from that length over the one from the "
             "longest (the median over qubits; below 1, errors build up faster at the longer length), and their rank "
             "correlation (how well that length puts the qubits in order).", ""]
    table = []
    for machine, entries in machines.items():
        name = machine.removeprefix("ibm_").removeprefix("fake_")
        every = short_probe_scores(entries, [row for row in rows if machine_of(row) == name])
        for found in every:
            scores, longest = found["scores"], found["num_gates"] == max(other["num_gates"] for other in every)
            table.append([name, NAMES[found["name"]], f"0 and {found['num_gates']}", found["runs"],
                          fraction_text(scores["right"], scores["clear"]),
                          fraction_text(scores["calls_right"], scores["calls"]),
                          f"{found['close']} of {found['crossed']}",
                          f"past {LONG_GRID[-1]}" if np.isinf(found["median"]) else f"{found['median']:.0f}",
                          "-" if longest else f"{found['ratio']:.2f}x", "-" if longest else f"{found['rho']:.2f}"])
    return lines + (md_table(["machine", "prediction", "gates", "runs", "sign: right / clear", "at 400 gates: right",
                              "within 2x", "median break-even", "flip chance, against the longest", "same order"],
                             table, "<<>>>>>>>>") if table else ["No probe results yet."]) + [""]


def far_section(rows, machines):
    # Section 5's table of the placements that also ran past the longest of LENGTHS
    lines = ["### Past 400 gates", "",
             "The code placements that also ran past 400 gates (FAR_LENGTHS in mapping_panel_hardware.py), which none "
             "of the scores above count: at each of those lengths where the machine's gain was clear, whether each "
             "prediction had the right sign. The simulators' gains are from the circuits that ran, the probe's from "
             "its curves, and the short runs' from each side's errors up to 200 or 400 gates carried on.", ""]
    table = []
    for machine in machines:
        mine = [row for row in rows if machine_of(row) == machine and row["far"]]
        if not mine:
            continue
        ends = [row["full"]["crossing"] for row in mine if row["full"]["crossing"] is not None]
        lines.append(f"- {machine}: {len(mine)} results on {len({(row['code'], row['mapping']) for row in mine})} "
                     f"placements; the machine's gains first crossed 0 by 400 gates in {sum(n <= 400 for n in ends)}, "
                     f"past 400 in {sum(n > 400 for n in ends)}, and not by the longest length in "
                     f"{len(mine) - len(ends)}")
        table += [[machine, NAMES[name], fraction_text(*score)] for name in FAR_PREDICTIONS
                  if (score := far_score(mine, name)) is not None]
    if not table:
        return lines + ["None has run past 400 gates yet.", ""]
    return lines + [""] + md_table(["machine", "prediction", "sign: right / clear"], table, "<<>") + [""]


def scores_part(rows, names):
    # Section 5's main tables: every break-even prediction scored against the machine (score_table), over all of the
    # calibration's code picks, then over only those that ran before. names: the machines
    lines = ["Break-even, machine by machine: how each prediction did on the calibration's code picks. Next to the "
             "models:", "",
             "- the probe three ways: its qubits' flips taken as independent; counted together from its raw bits "
             "(probe_joint.py shows how far the two differ); and with no correction's rates from the probe run on half "
             "the chip at a time, so that no qubit's neighbours are driven too, as no correction's aren't (only runs "
             "from 2026-12-30 on have the halves; probe_model.py)",
             f"- the pick's own short runs: each side's measured errors up to {SHORT_UPTO} gates fit with a fixed "
             "error and a share that grows to 0.5, and carried on to the longer lengths. It makes no call up to "
             f"{SHORT_UPTO} gates, which it was fit to",
             "- the mapping's last run: at each length, what its gain there was then (so only mappings that ran before "
             "have one); and that gain moved by how much the probe's gain there changed between that run and today",
             "- a baseline with no model at all: the code never pays off", "",
             "Each of the probe's predictions takes the code's fixed cost from the code's own error at the shortest "
             "length it ran at, so the shortest length isn't scored, for any prediction. Three scores:", "",
             "- sign: at each length past the shortest where the machine's gain was clear (beyond two standard "
             "deviations), whether the prediction had the right sign (the code better past its predicted break-even, "
             "or where it says what the gain is, that gain above 0)",
             "- at 400 gates: whether the code clearly beats no correction at the longest length it ran at (400 "
             "gates), right of the picks where the machine was clear; then the machine's wins it caught, and its false "
             "alarms",
             "- within 2x: over the picks whose gains crossed 0 after the shortest length and stayed above, how many "
             "predictions were within a factor of two of where they crossed, and the median of the prediction over the "
             "crossing (above 1, the prediction came too late; not for the short runs, whose fit saw most crossings)",
             ""]
    # How often the code beat no correction on each machine, which is what the baseline is scored on
    for machine in names:
        mine = [row for row in rows if machine_of(row) == machine]
        clear = [gain > 0 for row in mine for gain, sd in list(zip(row["gains"], row["sd"]))[1:] if abs(gain) > 2 * sd]
        calls = [verdict(row) for row in mine if verdict(row) is not None]
        lines.append(f"- On {machine}, the code was clearly better than no correction at {sum(clear)} of {len(clear)} "
                     f"clear lengths past the shortest, and at 400 gates on {sum(calls)} of {len(calls)} picks")
    header = ["machine", "prediction", "code picks", "sign: right / clear", "at 400 gates: right",
              "wins caught / false alarms", "within 2x"]
    lines += [""] + md_table(header, score_table(rows, names), "<<>>>>>") + [""]
    repeat = [row for row in rows if row["last"] != "missing"]
    lines += ["The same over only the picks that ran before, so that the last run is scored on the same picks as the "
              "rest:", ""]
    return lines + (md_table(header, score_table(repeat, names), "<<>>>>>") if repeat
                    else ["No code pick has run twice yet."]) + [""]


def lone_qubit_part(machines):
    # Section 5's table of how far off the probe is for no correction (bare_misses): the probe on every qubit at once,
    # and on half the chip at a time
    lines = ["No correction against the probe: each lone qubit's measured error minus what the probe predicts for it, "
             "median over every no-correction mapping of every run (how many in brackets; below 0, the probe expected "
             "more error than the lone qubit had). If the probe misses because it drives every qubit's neighbours "
             "too, the halves miss by less than the whole probe does on the same mappings.", ""]
    table = []
    for machine, entries in machines.items():
        for n, misses in sorted(bare_misses(entries).items()):
            table.append([machine.removeprefix("ibm_"), n, miss_text(misses["all"]), miss_text(misses["both"]),
                          miss_text(misses["half"])])
    return lines + md_table(["machine", "gates", "every qubit at once",
                             "every qubit at once, same mappings as the halves", "halves"], table, "<>>>>") + [""]


def picking_part(next_rows):
    # Section 5's table of how well each prediction would have picked mappings (next_run_rows, every machine's)
    lines = ["### Picking mappings", "",
             "Each run after the first, ranked by what was known without it: that day's calibration "
             "data simulator, IBM's model, the past runs' own measurements, and (no correction only) the probe of "
             "the run before. The rank correlation with the machine, median over runs, and how much higher the "
             "measured error of each prediction's top pick was than the lowest measured, median over runs.", ""]
    table = []
    for option in OPTIONS:
        for name in ("calibration", "model", "past", "probe"):
            mine = [row for row in next_rows if row["option"] == option and row["name"] == name]
            rhos = [row["rho"][0] for row in mine if row["rho"]]
            if mine:
                table.append([short_name(option), NAMES[name], f"{np.median(rhos):.2f}" if rhos else "-",
                              f"{np.median([row['pick'] - row['lowest'] for row in mine]):+.4f}", len(mine)])
    return lines + (md_table(["option", "prediction", "order", "top pick above lowest", "runs"], table, "<<>>>")
                    if table else ["Needs two runs on a machine."]) + [""]


def rq5_section(machines, rows, next_rows):
    # Question 5, whether a probe (or a pick's own short runs, or its last run) can predict the break-even, and whether
    # the probe or past runs pick better mappings than the calibration. Its tables, in order
    names = list(dict.fromkeys(machine_of(row) for row in rows))
    return (["## 5. The probe, and past runs", ""] + scores_part(rows, names) + lone_qubit_part(machines)
            + short_probe_section(machines, rows) + far_section(rows, names) + picking_part(next_rows))


def report(machines, rows, stale, choice, next_rows, images):
    # The whole report as Markdown: how many runs it is from, the plots (images, {name: path from the report}), then a
    # section for each research question
    counts = ", ".join(f"{len(entries)} on {machine}" for machine, entries in machines.items())
    lines = ["# The panel runs together: answers to the five research questions", "",
             f"Runs with results: {counts or 'none'}. Every number here comes from mapping_panel_hardware.py's runs "
             "and the daily calibrations; one run's details are in its own report.", ""]
    for name, path in images.items():
        lines += [f"![{name}]({path})", ""]
    for section in (rq1_section(machines), rq2_section(rows), rq3_section(machines, stale), rq4_section(choice),
                    rq5_section(machines, rows, next_rows)):
        lines += section
    return "\n".join(lines) + "\n"


def break_even_csv_rows(rows):
    # Every code pick in every run as a row of the break-even CSV file (BREAK_EVEN_COLUMNS): the machine's gains at each
    # length and where they crossed 0, and each prediction's break-even
    def text(value):
        # A break-even's cell: "missing" with no prediction, blank for never
        return "missing" if value == "missing" else "" if value is None else value
    return [[row["label"].split()[0], row["label"].split()[1], row["job_id"], row["code"], *row["mapping"],
             row["qubit"], row["pick"], " ".join(map(str, row["full"]["lengths"])),
             " ".join(f"{gain:.4f}" for gain in row["full"]["gains"]),
             " ".join(f"{sd:.4f}" for sd in row["full"]["sd"]),
             "" if row["full"]["crossing"] is None else round(row["full"]["crossing"], 1),
             text(row["full"]["pays_off"]),
             *(text(row[name]) for name in ("calibration", "model", "probe", "joint", "half", "short", "last", "diff"))]
            for row in rows]


def stale_plot(machines, stale, path):
    # The spread's rank correlation against the calibration's age, every run a dot, each machine a colour; day 0 is the
    # run's own calibration, and IBM's model is the dashed line (the median over runs)
    plt = pyplot()
    fig, ax = plt.subplots(figsize=(8, 5))
    for machine, entries in machines.items():
        color = next((c for name, c in MACHINE_COLORS.items() if name in machine), INK)
        # The dots: every run from its own calibration, at 0 days, then from each older one
        own = [entry["analysis"]["rho"]["predicted", "spread"] for entry in entries]
        xs = [0] * len(own)
        ys = [rho[0] if rho else np.nan for rho in own]
        for row in stale:
            if row["machine"] == machine and row["rho_spread"] != "":
                xs.append(float(row["age_days"]))
                ys.append(float(row["rho_spread"]))
        ax.plot(xs, ys, "o", color=color, alpha=0.7, label=machine)
        model = [entry["analysis"]["rho"]["model", "spread"] for entry in entries]
        model = [rho[0] for rho in model if rho]
        if model:
            ax.axhline(np.median(model), color=color, ls="--", lw=1)
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_xlabel("age of the calibration the run was predicted from (days)", color=MUTED)
    ax.set_ylabel("rank correlation with the machine (the spread)", color=MUTED)
    ax.set_title("How fast the calibration data simulator goes stale (dashed: IBM's model)", color=INK, fontsize=11,
                 loc="left")
    ax.legend(frameon=False, fontsize=9)
    style(ax)
    save_plot(fig, path)
    plt.close(fig)


def break_even_plot(rows, path):
    # Each prediction's break-even against where the machine's gains crossed 0, for the code picks where both exist.
    # The probe's two versions share a colour: the joint one is the hollow dots
    plt = pyplot()
    fig, ax = plt.subplots(figsize=(7, 6))
    colors = dict(calibration="#2a6fdb", model="#868e96", probe="#d9480f", joint="#d9480f")
    top = 1
    for name, color in colors.items():
        pairs = [(row[name], row["full"]["crossing"]) for row in rows
                 if row[name] not in ("missing", None) and row["full"]["crossing"] is not None]
        if pairs:
            xs, ys = zip(*pairs)
            top = max(top, *xs, *ys)
            ax.plot(xs, ys, "o", color=color, alpha=0.75, label=NAMES[name],
                    **(dict(markerfacecolor="none", markeredgewidth=1.5) if name == "joint" else {}))
    ax.plot([0, top * 1.1], [0, top * 1.1], "--", color=MUTED, lw=1)   # where a prediction is right
    ax.set_xlabel("predicted break-even (gates)", color=MUTED)
    ax.set_ylabel("where the machine's gains crossed 0 (gates)", color=MUTED)
    ax.set_title("Break-even: predicted against the machine", color=INK, fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=9)
    style(ax)
    save_plot(fig, path)
    plt.close(fig)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(gate_set="y", num_gates=200, root=PANEL_ROOT, stale=True, report_dir=REPORT_DIR, image_dir=IMAGE_DIR,
        csv_dir=CSV_DIR):
    # Reads every machine's runs of this test circuit, works out the answers, and writes the report, the plots and the
    # break-even CSV file. stale=False skips predicting the runs again from older calibrations
    # 1. Every machine's runs with results: {machine: [its runs, oldest first]}
    folders = machine_folders(root, gate_set, num_gates)
    machines = {machine: load_runs(folder) for machine, folder in folders.items()}
    machines = {machine: entries for machine, entries in machines.items() if entries}
    if not machines:
        print(f"No panel runs with results under {root} for {gate_set}, {num_gates} gates yet")
        return

    # 2. The answers: every code pick's break-evens (questions 2 and 5), the runs predicted again from older
    # calibrations (3), the picks (4), and each run's mappings ranked from the runs before (5). Question 1's splits are
    # worked out as its section is written
    rows = [row for entries in machines.values() for row in break_even_rows(entries)]
    stale_rows = []
    if stale:
        for machine, entries in machines.items():
            stale_rows += staleness(entries, machine, folders[machine], os.path.join(folders[machine],
                                                                                    "staleness.csv"))
    choice = [row for entries in machines.values() for row in choice_rows(entries)]
    next_rows = [row for entries in machines.values() for row in next_run_rows(entries)]

    # 3. The plots, the CSV file and the report
    name = f"panel_analysis_{gate_set}_{num_gates}"
    images = {"staleness": os.path.join(image_dir, f"{name}_staleness.png"),
              "break-even": os.path.join(image_dir, f"{name}_break_even.png")}
    stale_plot(machines, stale_rows, images["staleness"])
    break_even_plot(rows, images["break-even"])
    write_csv(os.path.join(csv_dir, f"{name}_break_even.csv"), BREAK_EVEN_COLUMNS, break_even_csv_rows(rows))
    text = report(machines, rows, stale_rows, choice, next_rows,
                  {key: os.path.relpath(path, report_dir) for key, path in images.items()})
    write_text(os.path.join(report_dir, f"{name}.md"), text)
    print(text)


if __name__ == "__main__":
    # ---- Settings ----
    GATE_SET = "y"      # the panel's test circuit, as in mapping_panel_hardware.py
    NUM_GATES = 200
    STALE = True        # also predict every run again from older daily calibrations (slow the first time)

    run(GATE_SET, NUM_GATES, stale=STALE)
