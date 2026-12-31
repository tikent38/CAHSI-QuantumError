# mapping_pay_off.py
# Uses one mapping sweep (mapping_sweep.py's runs CSV file, so run that first) to list each option's TOP best and worst
# mappings: the Fez qubits to run no correction on, and the placements (Fez qubits for q_0, q_1, q_2) to run the
# bit-flip and phase-flip Toffoli codes on. Then finds how many gates each code needs to pay off against no correction
# when each runs on a mapping picked from those lists, in four match-ups:
#   worst no correction vs best codes    no correction on its worst qubits, the codes on their best placements
#   best no correction vs worst codes    the other way round
#   best no correction vs best codes
#   worst no correction vs worst codes
# Each match-up takes COMPARE mappings from each list and pairs every code placement with every no-correction qubit.
# Every pay-off point is found for each starting state on its own. Writes the lists and the pay-off points to CSV files
# and a report (also printed), and plots the errors, one plot per starting state, with a marker where each code pays
# off.
#
# The ranking: a mapping's error is the sweep's, at the sweep's number of gates, averaged over its starting states, so
# "best" means lowest error there. The sweep only places the codes on 3 connected Fez qubits (see mapping_sweep.py).
#
# The pay-off point is counted the way pay_off.py counts it: the first number of gates where the code starts beating no
# correction IN_A_ROW times in a row, counting up from 0 in steps of pay_off.py's STEPS for the gate set, up to
# max_gates. Two things differ from pay_off.py:
#   - no correction runs on the Fez qubit it was picked for, not on the qubit the code is measured on, since comparing
#     good and bad qubits is the point here
#   - the errors are exact, as in mapping_sweep.py (the exact chance of reading 1, with the readout error added), so
#     there is no shot noise, and the pay-off point is found for each of the sweep's starting states
#
# For the paper: already run. It is the simulated side of research question 2: how far the break-even moves when each
# side gets good or bad qubits. The daily runs use this file's error curves and ranking.
#
# The file is in three parts, each under a banner: 1. running the experiment (picking the mappings from the sweep, then
# curves), 2. working out the results (pay_off_points), 3. writing the results (the CSV files, the report and the
# plots). run(), at the bottom, does them in order.
import os

import numpy as np
from qiskit.quantum_info import Kraus, Operator, Statevector, SuperOp
from qiskit_aer.noise.device import basic_device_gate_errors
from qiskit_ibm_runtime.fake_provider import FakeFez

# The code the mapping scripts share (importing it also puts src/noisy, src/output_tools and src/pay_off on the import
# path), and the name of the sweep's files
from mapping_common import (CODES, CSV_DIR, IMAGE_DIR, OPTION_COLORS, OPTIONS, REPORT_DIR, heading, log_axis,
                            log_limits, mapping_cells, mapping_circuits, mapping_text, md_table, noise_simulator,
                            run_batch, save_report, short_name, states_text)
from mapping_sweep import sweep_name
from compare_fez import GATE_SETS, test_circuit
from output_tools import INK, MUTED, pyplot, read_csv, save_plot, style, write_csv
from pay_off import STEPS
from pay_off_common import IN_A_ROW

# The four match-ups: (name, which list no correction's qubits come from, which list the codes' placements come from)
MATCHUPS = [
    ("worst no correction vs best codes", "worst", "best"),
    ("best no correction vs worst codes", "best", "worst"),
    ("best no correction vs best codes", "best", "best"),
    ("worst no correction vs worst codes", "worst", "worst"),
]
KINDS = ("best", "worst")   # the two lists of each option's mappings (see lists)
# In the plots, each option keeps its color, and its 1st, 2nd, ... mapping in a match-up gets these line styles
LINE_STYLES = ["-", "--", ":", "-."]
RANKS = ("1st", "2nd", "3rd", "4th")
RANK_COLUMNS = ["option", "list", "rank", "q0", "q1", "q2", "error"]
POINT_COLUMNS = ["matchup", "start", "code", "q0", "q1", "q2", "code_error", "no_correction_qubit",
                 "no_correction_error", "pays_off_at_gates"]
CURVE_COLUMNS = ["option", "q0", "q1", "q2", "start", "gates", "error"]


# ==== 1. Running the experiment =======================================================================================
# The mappings to run, picked from the sweep's results, and each one's exact error at every number of gates on
# the Fez noise simulator

# ---- The settings ----

def gate_count_range(gate_set, max_gates):
    # The numbers of gates the errors are worked out at, 0 to max_gates in steps of pay_off.py's STEPS for the gate
    # set, and the step. curves gets them by repeating one round of the gate set's gates, so the gate set must repeat
    # and the step must be a whole number of rounds
    kind, gates = GATE_SETS[gate_set]
    if kind != "repeating":
        raise ValueError(f"gate set '{gate_set}' is random, so its gates can't be counted up by repeating one round; "
                         "use a repeating one (x, y, z, id, repeat)")
    step = STEPS.get(gate_set, 20)
    if step % len(gates):
        raise ValueError(f"the step ({step}) must be a whole number of rounds of {len(gates)} gates")
    return list(range(0, max_gates + 1, step)), step


def check_compare(compare, top):
    # compare, how many of each list go into the match-ups, must be from 1 to top, and the plots' line styles can only
    # tell 4 apart
    if not 1 <= compare <= min(top, len(LINE_STYLES)):
        raise ValueError(f"compare must be from 1 to {min(top, len(LINE_STYLES))}, got {compare}")


# ---- Picking the mappings from the sweep's results ----

def load_sweep(gate_set, num_gates, csv_dir):
    # Each mapping's error in the sweep, averaged over the starting states: {option: {mapping: error}}, with mapping
    # (q,) for no correction and (q_0, q_1, q_2) for the codes. Also the starting states, and each mapping's error from
    # each of them: {start: {option: {mapping: error}}}
    path = os.path.join(csv_dir, f"{sweep_name(gate_set, num_gates)}.csv")
    if not os.path.exists(path):
        raise FileNotFoundError(f"{path} doesn't exist: run mapping_sweep.py with GATE_SET = \"{gate_set}\" and "
                                f"NUM_GATES = {num_gates} first")
    by_state = {}
    for row in read_csv(path):
        mapping = tuple(int(row[column]) for column in ("q0", "q1", "q2") if row[column] != "")
        by_state.setdefault(int(row["start"]), {}).setdefault(row["option"], {})[mapping] = float(row["error"])
    return average_states(by_state), tuple(sorted(by_state)), by_state


def average_states(by_state):
    # Each mapping's error averaged over the starting states, {option: {mapping: error}}, from its error from each of
    # them, {start: {option: {mapping: error}}}
    states = sorted(by_state)
    return {name: {mapping: float(np.mean([by_state[bit][name][mapping] for bit in states]))
                   for mapping in by_state[states[0]][name]} for name in OPTIONS}


def ranked(errors):
    # Each option's mappings, lowest error first: {option: [(mapping, error)]}
    return {name: sorted(mine.items(), key=lambda item: (item[1], item[0])) for name, mine in errors.items()}


def best_and_worst(ranks, top):
    # Each option's n best (lowest error first) and n worst (highest error first): {option: {"best"/"worst": [...]}}
    return {name: {"best": mine[:top], "worst": mine[::-1][:top]} for name, mine in ranks.items()}


def top_of(picked, compare):
    # The top compare of each list, the mappings in the match-ups: {option: {"best"/"worst": [(mapping, error)]}}
    return {name: {kind: mine[:compare] for kind, mine in by_kind.items()} for name, by_kind in picked.items()}


def in_matchups(compared):
    # Every mapping in the match-ups once, as [(option, mapping)]: each option's best, then its worst
    return list(dict.fromkeys((name, mapping) for name in OPTIONS for kind in KINDS
                              for mapping, _ in compared[name][kind]))


# ---- Errors at every number of gates ----

def gate_channel(instructions, qubit, gate_errors):
    # The channel (a SuperOp matrix) of instructions on one Fez qubit, each gate followed by its error on that qubit,
    # as Aer's noise model applies it
    channel = SuperOp(np.eye(4))
    for inst in instructions:
        step = SuperOp(Operator(inst.operation))
        error = gate_errors.get((inst.operation.name, (qubit,)))
        if error is not None:
            step = step.compose(error.to_quantumchannel())
        channel = channel.compose(step)
    return channel.data


def gate_section(circuit, coded, bit):
    # Where a transpiled circuit's test gates are, as (first index, index after the last), and the gates by Fez qubit,
    # {qubit: [instructions]}. The codes put a barrier on each side of them. With no correction they run from the start
    # (after the X that prepares |1>) up to the barrier measure_all puts before the measurement
    barriers = [i for i, inst in enumerate(circuit.data) if inst.operation.name == "barrier"]
    first, stop = (barriers[0] + 1, barriers[1]) if coded else (bit, barriers[0])
    gates = {}
    for inst in circuit.data[first:stop]:
        if len(inst.qubits) != 1:
            raise ValueError(f"expected only 1-qubit test gates between indices {first} and {stop}, got "
                             f"'{inst.operation.name}' on {len(inst.qubits)} qubits")
        gates.setdefault(circuit.find_bit(inst.qubits[0]).index, []).append(inst)
    return first, stop, gates


def with_channels(circuit, first, stop, channels):
    # The circuit with its test gates swapped for {qubit: channel matrix}, each added as one instruction
    out = circuit.copy_empty_like()
    for inst in circuit.data[:first]:
        out.append(inst)
    for qubit, matrix in channels.items():
        out.append(Kraus(SuperOp(matrix)), [qubit])
    for inst in circuit.data[stop:]:
        out.append(inst)
    return out


def exact_answers(gate_set, period, seed, bit, rounds):
    # The exact chance of 1 after 0, 1, 2, ... rounds of the gate set's gates (period gates each), starting in |bit>
    one_round = Operator(test_circuit(gate_set, period, seed, False))
    state, answers = Statevector.from_int(bit, 2), []
    for _ in range(rounds + 1):
        answers.append(float(state.probabilities()[1]))
        state = state.evolve(one_round)
    return answers


def curves(mappings, gate_set, start_states, seed, gate_counts, backend, sim, readout):
    # Each mapping's error at every number of gates in gate_counts, from each starting state: {start: {(option,
    # mapping): array of errors}}. mappings: [(option, mapping)]
    period = len(GATE_SETS[gate_set][1])
    gate_errors = {(name, tuple(on_qubits)): error
                   for name, on_qubits, error in basic_device_gate_errors(target=backend.target)}
    exact = {bit: exact_answers(gate_set, period, seed, bit, gate_counts[-1] // period) for bit in start_states}
    batch = []
    # Each circuit has one round of gates (period of them)
    for option, mapping, bit, _, circuit in mapping_circuits(mappings, gate_set, period, seed, start_states, backend):
        first, stop, gates = gate_section(circuit, option in CODES, bit)
        one_round = {qubit: gate_channel(instructions, qubit, gate_errors) for qubit, instructions in gates.items()}
        for num_gates in gate_counts:
            channels = {qubit: np.linalg.matrix_power(channel, num_gates // period)
                        for qubit, channel in one_round.items()}
            # num_gates, not gates: run_batch adds the circuit's size as "gates"
            row = dict(option=option, mapping=mapping, num_gates=num_gates, start=bit,
                       exact_p1=exact[bit][num_gates // period])
            batch.append((row, with_channels(circuit, first, stop, channels)))
    errors = {bit: {} for bit in start_states}
    for row in run_batch(batch, sim, readout):
        errors[row["start"]].setdefault((row["option"], row["mapping"]), {})[row["num_gates"]] = row["error"]
    return {bit: {key: np.array([by_gates[num_gates] for num_gates in gate_counts]) for key, by_gates in mine.items()}
            for bit, mine in errors.items()}


def check_against_sweep(by_state, start_states, errors, gate_counts, num_gates):
    # The errors here at the sweep's number of gates, averaged over the starting states, must be the sweep's own (its
    # CSV file rounds them to 6 decimals), or something differs from the sweep, such as the seed
    if num_gates not in gate_counts:
        print(f"Note: {num_gates} gates isn't among the numbers of gates counted, so the errors weren't checked "
              "against the sweep")
        return
    average_curves = {key: np.mean([by_state[bit][key] for bit in start_states], axis=0)
                      for key in by_state[start_states[0]]}
    i = gate_counts.index(num_gates)
    off = {key: abs(curve[i] - errors[key[0]][key[1]]) for key, curve in average_curves.items()}
    worst = max(off, key=off.get)
    if off[worst] > 1e-5:
        raise RuntimeError(f"{worst[0]} on {mapping_text(worst[1])}: {average_curves[worst][i]:.6f} here but "
                           f"{errors[worst[0]][worst[1]]:.6f} in the sweep at {num_gates} gates; was the sweep run "
                           "with the same seed?")
    print(f"Checked against the sweep at {num_gates} gates: largest difference {off[worst]:.1e}")


# ==== 2. Working out the results ======================================================================================
# Where each code pays off against each no-correction qubit, in every match-up

def pay_off_point(code, plain, gate_counts):
    # The first number of gates where code's error starts being lower than plain's IN_A_ROW times in a row, or None.
    # code and plain: the errors at each number of gates in gate_counts
    streak = 0
    for i in range(len(gate_counts)):
        streak = streak + 1 if code[i] < plain[i] else 0
        if streak == IN_A_ROW:
            return gate_counts[i - IN_A_ROW + 1]
    return None


def pay_off_points(picked, by_state, gate_counts):
    # Every pay-off point: one row per match-up, code placement, no-correction qubit and starting state. by_state:
    # {start: {(option, mapping): errors}}
    points = []
    for matchup, plain_list, code_list in MATCHUPS:
        for code in CODES:
            for placement, code_error in picked[code][code_list]:
                for (qubit,), plain_error in picked[OPTIONS[0]][plain_list]:
                    for bit, state_curves in by_state.items():
                        points.append(dict(matchup=matchup, start=bit, code=code, placement=placement,
                                           code_error=code_error, qubit=qubit, plain_error=plain_error,
                                           pays_off_at=pay_off_point(state_curves[code, placement],
                                                                     state_curves[OPTIONS[0], (qubit,)], gate_counts)))
    return points


# ==== 3. Writing the results ==========================================================================================
# The CSV files, the report, and a plot for each starting state

# ---- The CSV files ----

def rank_rows(picked):
    # The ranks CSV file: a row per mapping on each option's best and worst lists, with its place on the list
    return [[name, kind, rank, *mapping_cells(mapping), round(error, 6)]
            for name, by_kind in picked.items() for kind, mine in by_kind.items()
            for rank, (mapping, error) in enumerate(mine, 1)]


def point_rows(points):
    # The points CSV file: a row per pay-off point (pays_off_at_gates is blank if the code never paid off)
    return [[point["matchup"], point["start"], point["code"], *point["placement"], round(point["code_error"], 6),
             point["qubit"], round(point["plain_error"], 6),
             "" if point["pays_off_at"] is None else point["pays_off_at"]] for point in points]


def write_curves(path, by_state, gate_counts):
    # Every mapping's error at every number of gates, from each starting state, as a CSV file
    rows = []
    for bit, state_curves in by_state.items():
        for (option, mapping), errors in state_curves.items():
            for num_gates, error in zip(gate_counts, errors):
                rows.append([option, *mapping_cells(mapping), bit, num_gates, round(float(error), 6)])
    write_csv(path, CURVE_COLUMNS, rows)


# ---- The report ----

def pay_off_text(num_gates, max_gates):
    # As in pay_off_table.md: ">N" when it still hadn't paid off at N gates
    return f">{max_gates}" if num_gates is None else str(num_gates)


def range_text(numbers):
    # Numbers as their range, e.g. "200 to 340", or "200" if they are all the same
    return f"{min(numbers)}" if min(numbers) == max(numbers) else f"{min(numbers)} to {max(numbers)}"


def lists_table(picked, kind, value="error", ran=0):
    # One kind of list ("best" or "worst") of every option side by side, as a Markdown table: each mapping and its
    # error, in a column named value. The first ran mappings of each list get "(ran)" after them
    top = min(len(picked[name][kind]) for name in OPTIONS)
    rows = [[i + 1] + [cell for name in OPTIONS for cell in
                       (mapping_text(picked[name][kind][i][0]) + (" (ran)" if i < ran else ""),
                        f"{picked[name][kind][i][1]:.4f}")] for i in range(top)]
    return md_table(["rank"] + [title for name in OPTIONS for title in (short_name(name), value)], rows,
                    ">" + "<>" * len(OPTIONS))


def matchup_section(matchup, code_list, compared, points, start_states, max_gates):
    # One match-up as a table, a row per code placement and a column per no-correction qubit, with the pay-off point
    # from each starting state in each cell, then how often each code paid off
    in_matchup = [point for point in points if point["matchup"] == matchup]
    plain_qubits = list(dict.fromkeys((point["qubit"], point["plain_error"]) for point in in_matchup))
    rows = []
    for code in CODES:
        for placement, code_error in compared[code][code_list]:
            pay_offs = {(point["qubit"], point["start"]): point["pays_off_at"] for point in in_matchup
                        if point["code"] == code and point["placement"] == placement}
            rows.append([short_name(code), f"{mapping_text(placement)} ({code_error:.4f})"]
                        + [" / ".join(pay_off_text(pay_offs[qubit, bit], max_gates) for bit in start_states)
                           for qubit, _ in plain_qubits])
    header = ["code", f"{code_list} placements"]
    header += [f"vs Fez {qubit} ({error:.4f})" for qubit, error in plain_qubits]
    lines = [f"### {heading(matchup)}", ""] + md_table(header, rows, "<<" + ">" * len(plain_qubits)) + [""]
    for code in CODES:
        parts = []
        for bit in start_states:
            pay_off_gates = [point["pays_off_at"] for point in in_matchup
                             if point["code"] == code and point["start"] == bit]
            paid = [gates for gates in pay_off_gates if gates is not None]
            parts.append(f"{len(paid)} of {len(pay_off_gates)} pairs from |{bit}>"
                         + (f" ({range_text(paid)} gates)" if paid else ""))
        lines.append(f"- {short_name(code)}: pays off in " + " and ".join(parts))
    return lines + [""]


def report(picked, compared, points, gate_set, num_gates, start_states, top, max_gates, step, plot_paths):
    # The lists (picked) and the pay-off points of the mappings in the match-ups (compared, the top of each list) as
    # Markdown, ending with a section per match-up. plot_paths: {start: that starting state's plot's path from the
    # report's folder}
    compare = len(compared[OPTIONS[0]]["best"])
    states = states_text(start_states)
    out = [f"# Best and worst mappings on Fez, and when the codes pay off: {gate_set} gate set", "",
           f"From `csvs/{sweep_name(gate_set, num_gates)}.csv` (mapping_sweep.py): the exact error at {num_gates} "
           f"gates on the Fez noise simulator, averaged over starting in {states}. The codes' placements are q_0, q_1, "
           "q_2 on 3 connected Fez qubits.", ""]
    for kind in KINDS:
        out += [f"## The {top} {kind} mappings of each option", ""] + lists_table(picked, kind) + [""]

    out += ["## When the codes pay off", "",
            f"Each match-up pairs every one of the {compare} code placements with every one of the {compare} "
            f"no-correction qubits, taken from the top of the lists above. A code pays off at the first number of "
            f"gates where its error starts being lower than no correction's {IN_A_ROW} times in a row (as in "
            f"pay_off.py), counting from 0 in steps of {step} up to {max_gates}. Here no correction runs on its own "
            f"qubit, not on the one the code is measured on. Errors are exact, and each starting state is counted on "
            f"its own: each cell is the pay-off point starting in {' / '.join(f'|{bit}>' for bit in start_states)} "
            f"(>{max_gates}: it hadn't paid off by {max_gates} gates). The number in brackets is each mapping's error "
            f"at {num_gates} gates, averaged over starting in {states} (what the lists are ranked by).", "",
            "One plot per starting state, with a marker where each code pays off:", ""]
    for bit, path in plot_paths.items():
        out += [f"![error vs number of gates in each match-up, starting in |{bit}>]({path})", ""]
    for matchup, _, code_list in MATCHUPS:
        out += matchup_section(matchup, code_list, compared, points, start_states, max_gates)
    return "\n".join(out)


# ---- The plots ----

def matchup_lines(compared, plain_list, code_list):
    # The mappings in one match-up's panel, in the order they are drawn: each option's from its list in the match-up
    # (no correction's from plain_list, the codes' from code_list). Yields (option, its place on that list from 0, how
    # many of the option's mappings there are, mapping, its line style)
    for name in OPTIONS:
        mine = compared[name][plain_list if name == OPTIONS[0] else code_list]
        for place, ((mapping, _), line_style) in enumerate(zip(mine, LINE_STYLES)):
            yield name, place, len(mine), mapping, line_style


def error_panel(ax, matchup, gate_counts, limits, legend_title, row, column, legend_x=0.5):
    # The rest of one match-up's panel, once its lines are drawn: the log scale every panel shares, the match-up as its
    # title, and its legend underneath, one column per option, centred at legend_x (in the panel's widths). The x axis
    # is labelled on the bottom row of panels and the y axis on the left column
    ax.set_yscale("log")
    ax.set_ylim(*limits)
    ax.set_xlim(gate_counts[0], gate_counts[-1])
    log_axis(ax.yaxis)
    ax.set_title(heading(matchup), color=INK, fontsize=11, loc="left")
    ax.legend(ncol=len(OPTIONS), frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(legend_x, -0.1),
              title=legend_title, title_fontsize=8)
    style(ax)
    if row == 1:
        ax.set_xlabel("number of gates", color=MUTED)
    if column == 0:
        ax.set_ylabel("logical error", color=MUTED)


def matchup_legend(fig, title, shown, extra, y):
    # The figure's title, and the legend above the panels at height y: each option's color, the line style of each of
    # the first shown places on a list, then extra [(handle, label)]
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=OPTION_COLORS[name], lw=2) for name in OPTIONS]
    handles += [Line2D([], [], ls=ls, color=INK, lw=2) for ls in LINE_STYLES[:shown]]
    labels = list(OPTIONS) + [f"{rank} on its list" for rank in RANKS[:shown]]
    handles += [handle for handle, _ in extra]
    labels += [label for _, label in extra]
    fig.suptitle(title, color=INK)
    fig.legend(handles, labels, loc="upper center", ncol=len(labels), frameon=False, fontsize=9,
               bbox_to_anchor=(0.5, y))


def state_plots(name, start_states, image_dir, report_dir):
    # One plot per starting state: {start: its path}, and {start: its path from the report's folder}
    images = {bit: os.path.join(image_dir, f"{name}_start_{bit}.png") for bit in start_states}
    return images, {bit: os.path.relpath(path, report_dir) for bit, path in images.items()}


def clusters(marks, ax, reach=14):
    # Groups marks [(gates, error, ...)] that sit within reach pixels of each other on ax, so each group gets one label
    to_pixels = ax.transData.transform
    groups = []
    for mark in sorted(marks):
        x, y = to_pixels((mark[0], mark[1]))
        for group in groups:
            if any(np.hypot(x - gx, y - gy) <= reach for gx, gy in group["pixels"]):
                group["marks"].append(mark)
                group["pixels"].append((x, y))
                break
        else:
            groups.append(dict(marks=[mark], pixels=[(x, y)]))
    return [group["marks"] for group in groups]


def label_pay_offs(ax, marks):
    # One marker per pay-off point, [(gates, error, code)], on the code's line, and one label per group of markers that
    # sit together, with the gates where they pay off. Each label goes in the nearest spot to its group that is inside
    # the panel and clear of the labels and markers already placed, or, if there is none, the spot inside the panel
    # that overlaps the fewest of them
    from matplotlib.text import Text
    renderer = ax.figure.canvas.get_renderer()
    for gates, error, code in marks:
        ax.scatter([gates], [error], s=40, color=OPTION_COLORS[code], edgecolors="white", linewidths=1.2, zorder=5)
    inside = ax.get_window_extent(renderer)
    taken = [ax.transData.transform((gates, error)) for gates, error, _ in marks]
    boxes = []
    # Offsets in points: to the right, left, above and below, then further out
    spots = [(x_sign * dx * distance, y_sign * dy * distance) for distance in (8, 16, 26, 38, 52, 68, 86, 106, 130)
             for dx, dy in ((1, 0.5), (0.3, 1), (0, 1)) for x_sign in ((1, -1) if dx else (1,)) for y_sign in (1, -1)]
    for code in CODES:
        for group in clusters([mark for mark in marks if mark[2] == code], ax):
            text = f"{short_name(code)} {range_text([mark[0] for mark in group])}".replace(" to ", "–")
            x, y = group[0][0], group[0][1]
            best = None
            for dx, dy in spots:
                label = ax.annotate(text, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=7.5, color=INK,
                                    ha="center" if dx == 0 else "left" if dx > 0 else "right",
                                    va="bottom" if dy > 0 else "top", zorder=6,
                                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85),
                                    arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6, shrinkA=0, shrinkB=4))
                # The text alone: the annotation's own extent takes in its leader line, which reaches the marker
                label.update_positions(renderer)
                box = Text.get_window_extent(label, renderer).expanded(1.06, 1.15)
                outside = not (inside.contains(box.x0, box.y0) and inside.contains(box.x1, box.y1))
                clashes = sum(box.overlaps(other) for other in boxes) + sum(box.contains(px, py) for px, py in taken)
                score = 1000 * outside + clashes
                if best is None or score < best[0]:
                    if best is not None:
                        best[1].remove()
                    best = (score, label, box)
                else:
                    label.remove()
                if score == 0:
                    break
            best[1].set_in_layout(False)
            boxes.append(best[2])


def plot(compared, state_curves, state_errors, points, gate_counts, gate_set, num_gates, bit, start_states, limits,
         path):
    # One panel per match-up: the error of each mapping in it against the number of gates, starting in |bit>, with a
    # marker where each code pays off against each no-correction qubit. state_curves: {(option, mapping): errors} from
    # that state; state_errors: {option: {mapping: error}}, the sweep's errors from it at num_gates; points: the pay-off
    # points from that state. Each option keeps its color; its 1st, 2nd, ... mapping in the match-up (ranked by the
    # average over the starting states) get the line styles of LINE_STYLES
    from matplotlib.lines import Line2D
    plt = pyplot()
    fig, axes = plt.subplots(2, 2, figsize=(15, 12), sharex=True, sharey=True)
    for panel, (ax, (matchup, plain_list, code_list)) in enumerate(zip(axes.flat, MATCHUPS)):
        for name, _, _, mapping, line_style in matchup_lines(compared, plain_list, code_list):
            ax.plot(gate_counts, state_curves[name, mapping], line_style, color=OPTION_COLORS[name], lw=2,
                    label=f"{mapping_text(mapping)} ({state_errors[name][mapping]:.3f})")
        legend_title = f"mapping (error at {num_gates} gates from |{bit}>)"
        error_panel(ax, matchup, gate_counts, limits, legend_title, *divmod(panel, 2))
    for ax in axes[0]:
        ax.tick_params(labelbottom=True)
    title = (f"Fez, {gate_set} gate set, starting in |{bit}>: error vs number of gates for the best and worst mappings "
             f"of each option\n(exact errors from the Fez noise simulator; the lists are ranked by the average over "
             f"{states_text(start_states)} at {num_gates} gates)")
    marker = Line2D([], [], ls="", marker="o", ms=7, color=MUTED, mec="white", mew=1.2)
    matchup_legend(fig, title, len(compared[OPTIONS[0]]["best"]),
                   [(marker, f"code pays off ({IN_A_ROW} wins in a row), at the gates written")], 0.945)
    # The markers and their labels go on once the panels are in their final places, so labels can be kept apart
    rect = (0, 0, 1, 0.93)
    fig.tight_layout(rect=rect)
    fig.canvas.draw()
    for ax, (matchup, *_) in zip(axes.flat, MATCHUPS):
        # (gates, the code's error there, code) for each point where a code pays off in this match-up
        marks = []
        for point in points:
            if point["matchup"] == matchup and point["pays_off_at"] is not None:
                error = state_curves[point["code"], point["placement"]][gate_counts.index(point["pays_off_at"])]
                marks.append((point["pays_off_at"], float(error), point["code"]))
        if marks:
            label_pay_offs(ax, marks)
        else:
            ax.text(0.98, 0.03, f"neither code pays off by {gate_counts[-1]} gates", transform=ax.transAxes, ha="right",
                    va="bottom", color=MUTED, fontsize=9)
    save_plot(fig, path, rect=rect)
    plt.close(fig)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(gate_set="y", num_gates=500, top=10, compare=3, max_gates=1000, seed=3, csv_dir=CSV_DIR, image_dir=IMAGE_DIR,
        report_dir=REPORT_DIR):
    # gate_set and num_gates pick the sweep (it must have been run with the same seed). top: how many best and worst
    # mappings to list. compare: how many of each list go into the match-ups (1 to 4). max_gates: where to stop
    # counting when a code hasn't paid off, and where the plots end
    gate_counts, step = gate_count_range(gate_set, max_gates)
    check_compare(compare, top)

    # 1. The mappings, picked from the sweep: each option's best and worst lists, and the top of each for the
    # match-ups. Then each one's error at every number of gates, checked against the sweep
    errors, start_states, sweep_by_state = load_sweep(gate_set, num_gates, csv_dir)
    picked = best_and_worst(ranked(errors), top)
    for name in OPTIONS:
        if len(errors[name]) < 2 * top:
            print(f"Note: {name} has only {len(errors[name])} mappings, so its best and worst lists overlap")
    backend = FakeFez()
    sim, readout = noise_simulator(backend)
    compared = top_of(picked, compare)
    mappings = in_matchups(compared)
    print(f"{gate_set} gate set: errors of {len(mappings)} mappings at 0 to {max_gates} gates in steps of {step}, "
          f"starting in {states_text(start_states)}\n")
    by_state = curves(mappings, gate_set, start_states, seed, gate_counts, backend, sim, readout)
    check_against_sweep(by_state, start_states, errors, gate_counts, num_gates)

    # 2. Where each code pays off against each no-correction qubit, in every match-up
    points = pay_off_points(compared, by_state, gate_counts)

    # 3. The CSV files, the report, and a plot for each starting state
    name = f"mapping_pay_off_{gate_set}_{num_gates}"
    images, links = state_plots(name, start_states, image_dir, report_dir)
    write_csv(os.path.join(csv_dir, f"{name}_ranks.csv"), RANK_COLUMNS, rank_rows(picked))
    write_csv(os.path.join(csv_dir, f"{name}_points.csv"), POINT_COLUMNS, point_rows(points))
    write_curves(os.path.join(csv_dir, f"{name}_curves.csv"), by_state, gate_counts)
    save_report(os.path.join(report_dir, f"{name}.md"),
                report(picked, compared, points, gate_set, num_gates, start_states, top, max_gates, step, links))
    # Both plots share one scale, so they can be compared
    every_curve = [curve for state_curves in by_state.values() for curve in state_curves.values()]
    limits = log_limits(np.concatenate(every_curve))
    for bit, path in images.items():
        state_points = [point for point in points if point["start"] == bit]
        plot(compared, by_state[bit], sweep_by_state[bit], state_points, gate_counts, gate_set, num_gates, bit,
             start_states, limits, path)


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    GATE_SET = "y"      # the sweep to use: csvs/mapping_sweep_<GATE_SET>_<NUM_GATES>.csv from mapping_sweep.py
    NUM_GATES = 500     # (the ranking is by each mapping's error at this many gates)
    TOP = 10            # how many best and worst mappings of each option to list
    COMPARE = 3         # how many of the best and worst of each option go into the match-ups (1 to 4)
    MAX_GATES = 1000    # stop counting here if a code still hasn't paid off, and where the plots end
    SEED = 3            # the transpiler seed: must be the one the sweep was run with

    run(GATE_SET, NUM_GATES, top=TOP, compare=COMPARE, max_gates=MAX_GATES, seed=SEED)
