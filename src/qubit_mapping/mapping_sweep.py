# mapping_sweep.py
# Which changes a circuit's logical error more: the Fez qubits it runs on (its mapping), or whether it uses an
# error-correction code (its option)? Runs one test circuit on the Fez noise simulator with no correction on every Fez
# qubit, and with the bit-flip and phase-flip Toffoli codes on every placement: every way of putting q_0, q_1 and q_2
# on 3 connected Fez qubits. Every run's error is exact (no shots), averaged over the starting states.
# Writes every run and every placement to CSV files, a report that splits the spread of the errors into the part that
# comes from the mapping and the part that comes from the option, and a plot of every mapping's error.
# mapping_pay_off.py and mapping_hardware.py build on this sweep. Change the experiment in the settings block at the
# bottom of the file
#
# For the paper: already run. Its report is where research question 1 comes from: on IBM's model of Fez, the placement
# made far more of the difference than the code did. The daily runs check that on the real machines, and use this file's
# lines, placements and split of the spread.
#
# The file is in three parts, each under a banner: 1. running the experiment (sweep), 2. working out the results
# (summarize), 3. writing the results (the CSV files, the report and the plot). run(), at the bottom, does them in
# order.
import os
import time
from itertools import combinations, permutations

import numpy as np
from qiskit_ibm_runtime.fake_provider import FakeFez
from scipy.stats import spearmanr

# The code the mapping scripts share (importing it also puts src/noisy and src/output_tools on the import path)
from mapping_common import (CHUNK, CODES, CSV_DIR, IMAGE_DIR, OPTION_COLORS, OPTIONS, REPORT_DIR, check_test, log_axis,
                            log_limits, mapping_cells, mapping_text, md_table, noise_simulator, placed, run_batch,
                            save_report, short_name, states_text, test_versions)
from fez_common import DEFAULT_DATA_QUBITS, working_coupling_map
from output_tools import INK, MUTED, pyplot, save_plot, style, write_csv

# The 4 parts the spread of the errors is split into (see spread_parts): a short name and the label
PARTS = [
    ("qubits", "which 3 Fez qubits"),
    ("roles", "which qubit plays which role"),
    ("option", "which option"),
    ("rest", "the option gap changing by placement"),
]
MAPPING_PARTS = ("qubits", "roles")
RUN_COLUMNS = ["gate_set", "num_gates", "start", "option", "q0", "q1", "q2", "line", "q0_in_middle", "measured_on",
               "qubits_used", "gates", "two_qubit_gates", "depth", "exact_p1", "p_read_1", "error",
               "no_correction_error", "beats_no_correction"]
PLACEMENT_COLUMNS = ["line", "q0", "q1", "q2", "q0_in_middle", "measured_on", "no_correction_error", "bit_flip_error",
                     "phase_flip_error", "lowest"]


# ==== 1. Running the experiment =======================================================================================
# No correction on every Fez qubit, then both codes on every placement, on the Fez noise simulator

# ---- The mappings ----

def connected_lines(backend, max_lines=None):
    # Every 3 connected Fez qubits, as (middle, end, end), over Fez's working connections (see fez_common.py).
    # max_lines keeps only the first that many, for a quick trial run
    wiring = working_coupling_map(backend)
    found = [(middle, end_a, end_b) for middle in sorted(wiring.physical_qubits)
             for end_a, end_b in combinations(sorted(set(wiring.neighbors(middle))), 2)]
    return found[:max_lines]


def placements(line):
    # The 6 placements on one line, as (Fez qubit for q_0, q_1, q_2): every choice of which qubit plays which role, the
    # 2 with q_0 in the middle first
    return list(permutations(line))


# ---- Running them ----

def sweep(gate_set, num_gates, seed, start_states, max_lines, backend, sim, readout):
    # No correction on every Fez qubit, then both codes on every placement, from every starting state. Returns one row
    # per run
    versions = test_versions(gate_set, num_gates, seed, start_states)
    test = dict(gate_set=gate_set, num_gates=num_gates)
    start = time.time()
    # No correction on each qubit
    batch = []
    for q in range(backend.num_qubits):
        for bit, (exact_p1, plain, encoded) in versions.items():
            qc = placed([OPTIONS[0]], (q,), plain, encoded, backend, seed)[OPTIONS[0]]
            batch.append((test | dict(start=bit, option=OPTIONS[0], line=None, placement=(q,), exact_p1=exact_p1), qc))
    plain_rows = run_batch(batch, sim, readout)
    print(f"No correction on all {backend.num_qubits} Fez qubits: {len(plain_rows)} runs done "
          f"({(time.time() - start) / 60:.1f} min)", flush=True)

    # Both codes on each placement, about CHUNK circuits at a time so they fit in memory, saying how long is left
    todo = [(line, placement) for line in connected_lines(backend, max_lines) for placement in placements(line)]
    per_chunk = max(1, CHUNK // (len(CODES) * len(start_states)))
    total = len(CODES) * len(start_states) * len(todo)
    rows, start = [], time.time()
    for i in range(0, len(todo), per_chunk):
        batch = []
        for line, placement in todo[i:i + per_chunk]:
            for bit, (exact_p1, plain, encoded) in versions.items():
                circuits = placed(CODES, placement, plain, encoded, backend, seed)
                batch += [(test | dict(start=bit, option=name, line=line, placement=placement, exact_p1=exact_p1),
                           circuits[name]) for name in CODES]
        rows += run_batch(batch, sim, readout)
        elapsed = time.time() - start
        left = elapsed / len(rows) * (total - len(rows))
        print(f"Codes: {len(rows)} of {total} runs done ({elapsed / 60:.1f} min, about {left / 60:.1f} min left)",
              flush=True)
    return plain_rows + rows


# ==== 2. Working out the results ======================================================================================
# Each mapping's error averaged over the starting states, each option over all its mappings, the options head
# to head on each placement, and how much of the spread of the errors comes from the mapping

def add_no_correction_errors(rows):
    # Gives each code's row no correction's error on the Fez qubit that code was measured on, from the same starting
    # state, so the code can be compared with no correction read out by the same qubit
    on_qubit = {(row["start"], row["measured_on"]): row["error"] for row in rows if row["option"] == OPTIONS[0]}
    for row in rows:
        if row["option"] in CODES:
            row["no_correction_error"] = on_qubit[row["start"], row["measured_on"]]


def averaged(rows):
    # The runs averaged over the starting states: {(option, placement): error}, with placement (q,) for no correction
    # and (q_0, q_1, q_2) for the codes. Also {(code, placement): no correction's error on the Fez qubit that code was
    # measured on}, and {placement: the Fez qubits the codes were measured on}
    errors, beside, measured = {}, {}, {}
    for row in rows:
        key = (row["option"], row["placement"])
        errors.setdefault(key, []).append(row["error"])
        if row["option"] in CODES:
            beside.setdefault(key, []).append(row["no_correction_error"])
            measured.setdefault(row["placement"], set()).add(row["measured_on"])
    return ({key: float(np.mean(values)) for key, values in errors.items()},
            {key: float(np.mean(values)) for key, values in beside.items()}, measured)


def spread_parts(errors):
    # Splits the spread of errors[t, o, c] (option c on placement o of line t, see summarize), its summed squared
    # distance from its average, into the parts of PARTS: the lines' averages around the overall average, each
    # placement's average around its line's, each option's average around the overall average, and what's left, which
    # is the gaps between the options changing from placement to placement. Every line has the same number of
    # placements and every placement all three options, so the parts don't overlap and add up to the whole spread
    # exactly. Returns each part's share of the whole, {short name: share}
    mean = errors.mean()
    qubits = errors.mean(axis=(1, 2), keepdims=True) - mean
    roles = errors.mean(axis=2, keepdims=True) - mean - qubits
    option = errors.mean(axis=(0, 1), keepdims=True) - mean
    rest = errors - mean - qubits - roles - option
    total = ((errors - mean) ** 2).sum()
    return {key: float((np.broadcast_to(part, errors.shape) ** 2).sum() / total)
            for (key, _), part in zip(PARTS, (qubits, roles, option, rest))}


def mapping_share(shares):
    # How much of the spread comes from the mapping: the parts in MAPPING_PARTS together
    return sum(shares[key] for key in MAPPING_PARTS)


def option_summary(name, average, default_on, rows, start_states):
    # One option over all its mappings: every mapping's error, the best, median and worst (and the mappings they are
    # on), its error on the Fez default mapping default_on (None if that wasn't run) and the share of mappings that is
    # lower than, and its median error from each starting state on its own
    mine = {mapping: error for (option, mapping), error in average.items() if option == name}
    mappings, errors = list(mine), np.array(list(mine.values()))
    default = mine.get(default_on)
    return dict(errors=errors, count=len(errors), best=float(errors.min()), best_on=mappings[int(errors.argmin())],
                median=float(np.median(errors)), worst=float(errors.max()), worst_on=mappings[int(errors.argmax())],
                default=default, default_on=default_on,
                default_beats=None if default is None else float((errors > default).mean()),
                median_from={bit: float(np.median([row["error"] for row in rows
                                                   if row["start"] == bit and row["option"] == name]))
                             for bit in start_states})


def summarize(rows, gate_set, num_gates, start_states):
    # Everything the report and the plot show
    average, plain_beside, measured = averaged(rows)
    lines_run = list(dict.fromkeys(row["line"] for row in rows if row["option"] in CODES))
    all_placements = [(line, placement) for line in lines_run for placement in placements(line)]
    # errors[t, o, c]: option c's error on placement o of line t, with no correction on the Fez qubit the codes were
    # measured on (the two codes' qubits averaged, should routing ever end them on different qubits)
    errors = np.array([[np.mean([plain_beside[code, placement] for code in CODES])]
                       + [average[code, placement] for code in CODES]
                       for _, placement in all_placements]).reshape(len(lines_run), -1, len(OPTIONS))
    by_placement = errors.reshape(-1, len(OPTIONS))   # the same, one row per placement, one column per option
    q0_in_middle = np.array([placement[0] == line[0] for line, placement in all_placements]).reshape(len(lines_run), -1)

    # Each option over all its mappings. No correction's Fez default is the qubit the codes are measured on in the
    # default placement, as in compare_fez.py
    on_default = sorted(measured.get(DEFAULT_DATA_QUBITS, []))
    defaults = {OPTIONS[0]: tuple(on_default[:1]) or None} | {name: DEFAULT_DATA_QUBITS for name in CODES}
    options = {name: option_summary(name, average, defaults[name], rows, start_states) for name in OPTIONS}

    # The options head to head on each placement
    lowest = by_placement.argmin(axis=1)                  # which option has the lowest error there
    gap = by_placement[:, 2] - by_placement[:, 1]         # phase-flip minus bit-flip there
    return dict(
        gate_set=gate_set, num_gates=num_gates, start_states=start_states, lines=len(lines_run),
        placements=len(all_placements), placed=all_placements,
        measured=[measured[placement] for _, placement in all_placements], errors=errors, options=options,
        wins={name: int((lowest == i).sum()) for i, name in enumerate(OPTIONS)},
        beats={name: sum(average[name, placement] < plain_beside[name, placement] for _, placement in all_placements)
               for name in CODES},
        gap=dict(median=float(np.median(gap)), low=float(np.percentile(gap, 25)), high=float(np.percentile(gap, 75)),
                 bit_flip_lower=int((gap > 0).sum())),
        # The median, over placements, of the gap between the best and worst option there
        switch=float(np.median(by_placement.max(axis=1) - by_placement.min(axis=1))),
        # How alike each two options' orders of the placements are
        rank={(first, second): float(spearmanr(by_placement[:, i], by_placement[:, j]).statistic)
              for (i, first), (j, second) in combinations(enumerate(OPTIONS), 2)},
        shares=spread_parts(errors),
        # The same split over only the placements with q_0 in the middle, the ones a person would pick by hand
        middle_shares=spread_parts(errors[q0_in_middle].reshape(len(lines_run), -1, len(OPTIONS))),
        split=sum(len(qubits) > 1 for qubits in measured.values()),
        detours=sum(row["qubits_used"] > 3 for row in rows if row["option"] in CODES),
    )


# ==== 3. Writing the results ==========================================================================================
# The two CSV files, the report and the plot

# ---- The CSV files ----

def sweep_name(gate_set, num_gates):
    # The sweep's files are named after it (mapping_pay_off.py reads its runs CSV file)
    return f"mapping_sweep_{gate_set}_{num_gates}"


def line_text(line):
    # A line's qubits in wiring order, end-middle-end
    return f"{line[1]}-{line[0]}-{line[2]}"


def run_row(row):
    # One run as a line of the runs CSV file
    coded = row["option"] in CODES
    return [row["gate_set"], row["num_gates"], row["start"], row["option"], *mapping_cells(row["placement"]),
            line_text(row["line"]) if coded else "", row["placement"][0] == row["line"][0] if coded else "",
            row["measured_on"], row["qubits_used"], row["gates"], row["two_qubit_gates"], row["depth"],
            round(row["exact_p1"], 6), round(row["p_read_1"], 6), round(row["error"], 6),
            round(row["no_correction_error"], 6) if coded else "",
            row["error"] < row["no_correction_error"] if coded else ""]


def placement_rows(summary):
    # One line of the placements CSV file per placement: the three options' errors side by side, averaged over the
    # starting states, and which is lowest
    return [[line_text(line), *placement, placement[0] == line[0], "/".join(map(str, sorted(qubits))),
             *(round(float(error), 6) for error in errors), OPTIONS[int(errors.argmin())]]
            for (line, placement), qubits, errors in zip(summary["placed"], summary["measured"],
                                                 summary["errors"].reshape(-1, len(OPTIONS)))]


# ---- The report ----
# report() puts the sections below together, in order

def intro_section(summary, plot_path):
    # The title, what ran, and the plot
    return [f"# Qubit mapping sweep on Fez: {summary['gate_set']} gate set, {summary['num_gates']} gates", "",
            "From the Fez noise simulator, as the exact chance of reading the wrong answer (no shots). Each error is "
            f"averaged over starting in {states_text(summary['start_states'])}.", "",
            f"- **no correction** on each of Fez's {summary['options'][OPTIONS[0]]['count']} qubits",
            f"- **the bit-flip and phase-flip Toffoli codes** on {summary['placements']} placements: every way of "
            f"putting q_0, q_1 and q_2 on 3 connected Fez qubits ({summary['lines']} lines x 6 choices of roles)", "",
            f"![every mapping's logical error]({plot_path})", ""]


def options_section(summary):
    # Each option over all its mappings: its best, median and worst errors and the mappings they are on, its error on
    # the Fez default mapping, and its median error from each starting state
    options, rows = summary["options"], []
    for name, option in options.items():
        default = ("not in this run" if option["default"] is None else
                   f"{option['default']:.4f} on {mapping_text(option['default_on'])}, lower than "
                   f"{option['default_beats']:.0%} of mappings")
        rows.append([name, option["count"], f"{option['best']:.4f}", f"{option['median']:.4f}",
                     f"{option['worst']:.4f}", mapping_text(option["best_on"]), mapping_text(option["worst_on"]),
                     default])
    medians = [[bit] + [f"{options[name]['median_from'][bit]:.4f}" for name in OPTIONS]
               for bit in summary["start_states"]]
    return (["## Each option over all its mappings", ""]
            + md_table(["option", "mappings", "best", "median", "worst", "best on", "worst on", "Fez default"], rows,
                       "<>>>><<<")
            + ["", "Median error over all mappings, by starting state:", ""]
            + md_table(["starting state"] + [short_name(name) for name in OPTIONS], medians, "<" + ">" * len(OPTIONS))
            + [""])


def head_to_head_section(summary):
    # The three options on the same placement: which is lowest where, how much switching the option changes the error,
    # and whether the options put the placements in the same order
    num_placements, gap = summary["placements"], summary["gap"]
    wins = [[name, f"{summary['wins'][name]} of {num_placements} placements",
             f"{summary['beats'][name]} of {num_placements}" if name in CODES else "-"] for name in OPTIONS]
    moves = ", ".join(f"{short_name(name)} {option['median'] - option['best']:.4f}"
                      for name, option in summary["options"].items())
    ranks = ", ".join(f"{short_name(first)} vs {short_name(second)} {rho:.2f}"
                      for (first, second), rho in summary["rank"].items())
    lines = (["## Head to head on the same placement", "",
              "No correction is the run on the Fez qubit each code is measured on, as in compare_fez.py, so all three "
              "are read out by the same qubit.", ""]
             + md_table(["option", "lowest of the three on", "beats no correction on"], wins, "<>>")
             + ["",
                f"- Bit-flip is lower than phase-flip on {gap['bit_flip_lower']} of {num_placements} placements. "
                f"Phase-flip minus bit-flip: median {gap['median']:+.4f}, middle half {gap['low']:+.4f} to "
                f"{gap['high']:+.4f}",
                "- Typical change from switching the option on one placement (the median gap between its best and "
                f"worst option): {summary['switch']:.4f}",
                f"- Change from moving each option from its median mapping to its best: {moves}",
                f"- Do the options put the placements in the same order? Rank correlation {ranks} (1 = the same "
                "order, 0 = unrelated)"])
    if summary["split"]:
        lines.append(f"- Note: on {summary['split']} placements the two codes ended up measured on different Fez "
                     "qubits; no correction's error there is the average over the two")
    if summary["detours"]:
        lines.append(f"- Note: {summary['detours']} code runs were routed through a 4th Fez qubit (see qubits_used "
                     "in the runs CSV file)")
    return lines + [""]


def spread_section(summary):
    # Which matters more, the mapping or the option: the spread of the errors split into the parts of PARTS, over all
    # placements and over only those with q_0 in the middle
    mapping, option = mapping_share(summary["shares"]), summary["shares"]["option"]
    both = [("all placements", summary["shares"]), ("q_0 in the middle only", summary["middle_shares"])]
    rows = [[label] + [f"{shares[key]:.1%}" for _, shares in both] for key, label in PARTS]
    rows.append(["the mapping (the first two together)"] + [f"{mapping_share(shares):.1%}" for _, shares in both])
    return (["## Which matters more: the mapping or the option", "",
             "The spread of the errors of all three options on every placement (their summed squared distance from "
             "their average), split into 4 parts that add up to it. The second column leaves out the placements that "
             "need SWAPs to encode.", ""]
            + md_table(["part of the spread"] + [name for name, _ in both], rows, "<>>")
            + ["", f"**{'The mapping' if mapping > option else 'The option'} matters more here:** the mapping "
                   f"accounts for {mapping:.0%} of the spread and the option for {option:.0%}."])


def report(summary, plot_path):
    # The results as Markdown, section by section: each option over all its mappings, the options head to head on
    # each placement, and where the spread of the errors comes from. plot_path is the plot's path from the report's
    # folder
    sections = (intro_section(summary, plot_path), options_section(summary), head_to_head_section(summary),
                spread_section(summary))
    return "\n".join(line for section in sections for line in section) + "\n"


# ---- The plot ----

def strip_panel(ax, summary, limits):
    # Every mapping's error, one row per option and one dot per mapping (a Fez qubit for no correction, a placement for
    # the codes), spread up and down a little so they don't hide each other. Rows wider than the gaps between them mean
    # the mapping matters more than the option. The black tick is each option's median, the ring the Fez default
    rng = np.random.default_rng(0)   # the same spread every run
    for i, name in enumerate(OPTIONS):
        option, y = summary["options"][name], len(OPTIONS) - 1 - i   # the first option on top
        ax.scatter(option["errors"], y + rng.uniform(-0.28, 0.28, option["count"]), s=10, color=OPTION_COLORS[name],
                   alpha=0.45, edgecolors="white", linewidths=0.3, zorder=2)
        ax.plot([option["median"]] * 2, [y - 0.36, y + 0.36], color=INK, lw=2, zorder=3)
        ax.annotate(f"median {option['median']:.3f}", (option["median"], y + 0.36), xytext=(0, 2),
                    textcoords="offset points", ha="center", va="bottom", color=INK, fontsize=8)
        if option["default"] is not None:
            ax.scatter([option["default"]], [y], s=80, facecolors="none", edgecolors=INK, linewidths=1.6, zorder=4)
    ax.set_yticks(range(len(OPTIONS)))
    ax.set_yticklabels([f"{name}\n{summary['options'][name]['count']} "
                        f"{'Fez qubits' if name == OPTIONS[0] else 'placements'}" for name in OPTIONS][::-1], color=INK)
    ax.set_ylim(-0.6, len(OPTIONS) - 0.4)
    ax.set_xscale("log")
    ax.set_xlim(*limits)
    log_axis(ax.xaxis)
    ax.set_xlabel("logical error", color=MUTED)
    style(ax, grid_axis="x")


def top_matter(fig, title, handles, labels):
    # The figure's title and its legend above the panels. Returns the share of the figure's height they take, for
    # save_plot to keep free. Both are left out of save_plot's layout, which would otherwise leave room for the title a
    # second time
    height = fig.get_figheight()
    below_title = 0.15 + 0.24 * (title.count("\n") + 1)   # inches from the top of the figure to under the title
    title = fig.suptitle(title, color=INK, y=1 - 0.1 / height, va="top")
    legend = fig.legend(handles, labels, loc="upper center", ncol=len(labels), frameon=False, fontsize=9,
                        bbox_to_anchor=(0.5, 1 - below_title / height))
    for item in (title, legend):
        item.set_in_layout(False)
    return (below_title + 0.42) / height


def plot(summary, path):
    # Every mapping's error, one row of dots per option (see strip_panel)
    from matplotlib.lines import Line2D
    plt = pyplot()
    fig, ax = plt.subplots(figsize=(11, 6.5))
    every_error = np.concatenate([option["errors"] for option in summary["options"].values()])
    strip_panel(ax, summary, log_limits(every_error))
    handles = [Line2D([], [], ls="", marker="o", ms=7, color=OPTION_COLORS[name]) for name in OPTIONS]
    handles += [Line2D([], [], ls="", marker="|", ms=12, mew=2, color=INK),
                Line2D([], [], ls="", marker="o", ms=9, mfc="none", mec=INK, mew=1.6)]
    labels = list(OPTIONS) + ["median", f"Fez default {DEFAULT_DATA_QUBITS}"]
    title = (f"Fez, {summary['gate_set']} gate set, {summary['num_gates']} gates: every mapping of no correction and "
             f"of the bit-flip and phase-flip Toffoli codes\n(errors from the Fez noise simulator, averaged over "
             f"starting in {states_text(summary['start_states'])})")
    top = top_matter(fig, title, handles, labels)
    save_plot(fig, path, rect=(0, 0, 1, 1 - top))
    plt.close(fig)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(gate_set="y", num_gates=500, start_states=(0, 1), seed=3, max_lines=None, csv_dir=CSV_DIR,
        image_dir=IMAGE_DIR, report_dir=REPORT_DIR):
    # Runs the sweep, then writes its two CSV files, the report and the plot. max_lines: run only the first that many
    # lines of 3 qubits, for a quick trial run (None runs them all)
    start_states = check_test(gate_set, start_states)

    # 1. No correction on every Fez qubit, then both codes on every placement, on the Fez noise simulator
    backend = FakeFez()
    sim, readout = noise_simulator(backend)
    found = connected_lines(backend, max_lines)
    print(f"{gate_set} gate set, {num_gates} gates, starting in {states_text(start_states)}: no correction on all "
          f"{backend.num_qubits} Fez qubits, and both Toffoli codes on {6 * len(found)} placements ({len(found)} lines "
          f"of 3 connected Fez qubits)\n")
    start = time.time()
    rows = sweep(gate_set, num_gates, seed, start_states, max_lines, backend, sim, readout)
    print(f"All {len(rows)} runs done in {(time.time() - start) / 60:.1f} min\n")

    # 2. Each code next to no correction on the same qubit, and everything the report and the plot show
    add_no_correction_errors(rows)
    summary = summarize(rows, gate_set, num_gates, start_states)

    # 3. The two CSV files, the report and the plot
    name = sweep_name(gate_set, num_gates)
    image = os.path.join(image_dir, f"{name}.png")
    write_csv(os.path.join(csv_dir, f"{name}.csv"), RUN_COLUMNS, [run_row(row) for row in rows])
    write_csv(os.path.join(csv_dir, f"{name}_placements.csv"), PLACEMENT_COLUMNS, placement_rows(summary))
    save_report(os.path.join(report_dir, f"{name}.md"), report(summary, os.path.relpath(image, report_dir)))
    plot(summary, image)


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    GATE_SET = "y"          # the test circuit (a key of compare_fez.py's GATE_SETS): "y" = only Y gates
    NUM_GATES = 500         # gates in the test circuit
    START_STATES = [0, 1]   # the states each run starts in; a mapping's error is the average over them
    SEED = 3                # the transpiler seed, as in compare_fez.py (3 puts the defaults' result on Fez 86, as in
                            # the hardware runs). It only changes the test circuit itself for the random gate sets
    MAX_LINES = None        # None runs every line of 3 qubits (226); a number runs only the first that many, for a
                            # quick trial run before the full one

    run(GATE_SET, NUM_GATES, start_states=START_STATES, seed=SEED, max_lines=MAX_LINES)
