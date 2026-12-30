# model_check.py
# Every number the Fez simulator's noise is built from (T1, T2, readout and gate errors, CZ errors), next to the same
# number from a real ibm_fez calibration file, for every qubit. Writes CSV files, a plot with the qubits that are far
# off labelled, and good_qubits.md: the qubits where the simulator matches the real machine
#
# For the paper: already run. It is the background to research question 3: how far IBM's own noise model of Fez has
# drifted from the machine, which is why the daily runs build a simulator from each day's calibration.
#
# The file is in three parts, each under a banner: 1. collecting the data (simulator_model, simulator_cz, and
# noise_common.py's load_calibration), 2. working out the results (compare_models, compare_cz, good_qubit_lists), 3.
# writing the results (printing, the CSV files, good_qubits.md and the plot). run(), at the bottom, does them in order.
import math
import os
import statistics
from typing import NamedTuple

from qiskit_aer.noise.device import basic_device_readout_errors
from qiskit_ibm_runtime.fake_provider import FakeFez

from noise_common import CSV_DIR, DEFAULT_CALIBRATION_FILE, FAIL_COLOR, IMAGE_DIR, load_calibration, ratio
from output_tools import COLORS, INK, MUTED, print_wrapped, pyplot, save_plot, style, write_csv, write_text

# Output folder for good_qubits.md, next to this file
REPORT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")

PASS_COLOR = COLORS[0]   # points within DIFFERENCE_FACTOR

# The simulator and the real machine "differ" on a number if one is more than this many times the other
DIFFERENCE_FACTOR = 2

# Numbers compared, and the label printed for each
MODEL_QUANTITIES = {
    "t1_us": "T1 (µs)",
    "t2_us": "T2 (µs)",
    "p1_given_0": "readout P(1 | prepared 0)",
    "p0_given_1": "readout P(0 | prepared 1)",
    "readout_error": "readout error (average)",
    "sx_error": "sx gate error",
    "x_error": "X gate error",
    "gate_length_ns": "single-qubit gate length (ns)",
    "readout_length_ns": "readout length (ns)",
}

MODEL_PLOT_PANELS = ["p1_given_0", "p0_given_1", "t1_us", "t2_us", "sx_error"]   # the numbers in the plot

# The six areas of the plot, and the label used for each in the good qubit lists
AREAS = {"p1_given_0": "readout P(1|0)", "p0_given_1": "readout P(0|1)", "t1_us": "T1", "t2_us": "T2",
         "sx_error": "sx error", "cz": "CZ"}
FIVE_AREAS = ["p1_given_0", "p0_given_1", "t1_us", "sx_error", "cz"]   # every area except T2


class Comparison(NamedTuple):
    # One number for one qubit, from the simulator and from the real machine
    sim: float            # the simulator's value (FakeFez)
    real: float | None    # the calibration file's value, None if the file doesn't have it
    ratio: float | None   # real / sim, None if either is missing (see noise_common.py's ratio)


class Points(NamedTuple):
    # One group of points in a scatter plot, all drawn the same way
    label: str            # its legend entry (the number of points is added to it)
    color: str
    sims: list            # each point's simulator value (x)
    reals: list           # each point's real value (y)
    names: list | None    # each point's name (a qubit, or a CZ pair) to label the furthest off; None labels none


# ==== 1. Collecting the data ==========================================================================================
# The numbers the Fez simulator builds its noise from. noise_common.py's load_calibration reads the same numbers
# from the real calibration file. Nothing is simulated here

def simulator_model(backend, qubits):
    # The numbers FakeFez lists for each qubit, which the simulator builds its noise from
    target = backend.target
    readout = {q[0]: error.probabilities for q, error in basic_device_readout_errors(target=target)}
    return {q: dict(t1_us=target.qubit_properties[q].t1 * 1e6, t2_us=target.qubit_properties[q].t2 * 1e6,
                    p1_given_0=readout[q][0][1], p0_given_1=readout[q][1][0],
                    readout_error=target["measure"][(q,)].error, sx_error=target["sx"][(q,)].error,
                    x_error=target["x"][(q,)].error, gate_length_ns=target["sx"][(q,)].duration * 1e9,
                    readout_length_ns=target["measure"][(q,)].duration * 1e9)
            for q in qubits}


def simulator_cz(backend):
    # CZ error for every connected pair of qubits, keyed (smaller qubit, larger qubit). Fez lists both directions
    # with the same error, so one is kept
    return {tuple(sorted(pair)): props.error for pair, props in backend.target["cz"].items()}


# ==== 2. Working out the results ======================================================================================
# Comparing the two: which numbers differ and by how much, and which qubits match in every area

def differs(real_over_sim):
    # True if real / simulator is more than DIFFERENCE_FACTOR either way
    return real_over_sim is not None and (real_over_sim > DIFFERENCE_FACTOR or real_over_sim < 1 / DIFFERENCE_FACTOR)


def compare_models(sim, real, qubits):
    # For every qubit and number, a Comparison of the simulator's value with the real one: {qubit: {key: Comparison}}
    model = {}
    for q in qubits:
        model[q] = {}
        for key in MODEL_QUANTITIES:
            real_value = real.get(q, {}).get(key)
            model[q][key] = Comparison(sim[q][key], real_value, ratio(real_value, sim[q][key]))
    return model


def compare_cz(sim_cz, real_cz, qubits):
    # Every CZ connection between the qubits checked, on either side. A simulator error of 0.5 or more means the
    # connection is broken in the simulator (FakeFez lists broken ones with an error of 1.0); a connection missing
    # from the calibration file isn't available on the real machine today
    rows = []
    for pair in sorted(set(sim_cz) | set(real_cz)):
        if pair[0] not in qubits or pair[1] not in qubits:
            continue
        sim_error, real_error = sim_cz.get(pair), real_cz.get(pair)
        if sim_error is not None and sim_error >= 0.5:
            status = "broken in simulator" + ("" if real_error is None else ", works on real machine")
        elif sim_error is None:
            status = "only on real machine"
        elif real_error is None:
            status = "missing on real machine"
        else:
            status = "both"
        rows.append(dict(pair=pair, sim=sim_error, real=real_error,
                         ratio=ratio(real_error, sim_error) if status == "both" else None, status=status))
    return rows


def biggest_differences(qubits, model, key, limit=None):
    # The qubits whose real value is more than DIFFERENCE_FACTOR from the simulator's, furthest first, as
    # [(qubit, Comparison)]. limit=None keeps all of them
    far_off = [(q, model[q][key]) for q in qubits if differs(model[q][key].ratio)]
    return sorted(far_off, key=lambda pair: -abs(math.log(pair[1].ratio)))[:limit]


def far_off_cz(cz):
    # CZ connections on both sides that are more than DIFFERENCE_FACTOR apart, furthest first
    return sorted((row for row in cz if row["status"] == "both" and differs(row["ratio"])),
                  key=lambda row: -abs(math.log(row["ratio"])))


def area_matches(qubits, model, cz, real):
    # For every qubit: which areas the simulator matches the real machine in (within DIFFERENCE_FACTOR). CZ matches if
    # every CZ connection the qubit has on both sides does. A missing number, or no CZ connection to compare, counts
    # as not matching. Qubits IBM marks as not operational are left out completely
    connections = {}
    for row in cz:
        if row["status"] == "both":
            for q in row["pair"]:
                connections.setdefault(q, []).append(row)
    matches = {}
    for q in qubits:
        if real.get(q, {}).get("operational") is False:
            continue
        matches[q] = {key: model[q][key].ratio is not None and not differs(model[q][key].ratio)
                      for key in MODEL_PLOT_PANELS}
        matches[q]["cz"] = bool(connections.get(q)) and not any(differs(row["ratio"]) for row in connections[q])
    return matches


def good_qubit_lists(matches):
    # The three lists in the good qubit file: all six areas match; all five areas except T2 match; and exactly four
    # of those five match, with the one that doesn't
    all_six = [q for q, matched in matches.items() if all(matched.values())]
    all_five = [q for q, matched in matches.items() if all(matched[key] for key in FIVE_AREAS)]
    four_of_five = [(q, next(key for key in FIVE_AREAS if not matched[key])) for q, matched in matches.items()
                    if sum(matched[key] for key in FIVE_AREAS) == len(FIVE_AREAS) - 1]
    return all_six, all_five, four_of_five


def median(values):
    # The median of the values that aren't None (None if there are none)
    values = [value for value in values if value is not None]
    return statistics.median(values) if values else None


# ==== 3. Writing the results ==========================================================================================
# The printed summary, the CSV files, good_qubits.md and the plot

# ---- Printing ----

def number_text(value, digits=4):
    # A number for printing: None becomes "—", everything else 4 significant figures
    return "—" if value is None else f"{value:.{digits}g}"


def far_off_list(far_off):
    # "103 (146x), 141 (43x), ..." from biggest_differences
    return ", ".join(f"{q} ({comparison.ratio:.2g}x)" for q, comparison in far_off)


def cz_off_list(rows):
    # CZ connections as text, e.g. "86–87 (3.1x)": the two qubits and real / simulator
    return ", ".join(f"{row['pair'][0]}–{row['pair'][1]} ({row['ratio']:.2g}x)" for row in rows)


def print_medians(qubits, model, cz):
    # For every number: the median simulator and real values, the median ratio, and how many qubits differ
    print(f"Simulator model vs real calibration (differs = more than {DIFFERENCE_FACTOR}x apart)")
    print(f"  {'number':<32}{'median sim':>12}{'median real':>13}{'median real/sim':>17}{'differs':>9}")
    for key, label in MODEL_QUANTITIES.items():
        comparisons = [model[q][key] for q in qubits]
        ratios = [comparison.ratio for comparison in comparisons]
        print(f"  {label:<32}{number_text(median(comparison.sim for comparison in comparisons)):>12}"
              f"{number_text(median(comparison.real for comparison in comparisons)):>13}"
              f"{number_text(median(ratios), 3):>17}{sum(differs(value) for value in ratios):>9}")
    both = [row for row in cz if row["status"] == "both"]
    print(f"  {'CZ error (per connection)':<32}{number_text(median(row['sim'] for row in both)):>12}"
          f"{number_text(median(row['real'] for row in both)):>13}"
          f"{number_text(median(row['ratio'] for row in both), 3):>17}"
          f"{sum(differs(row['ratio']) for row in both):>9}")


def print_far_off(qubits, model, cz):
    # Every qubit (and CZ connection) more than DIFFERENCE_FACTOR off in the plot, furthest first
    print(f"\n  Qubits more than {DIFFERENCE_FACTOR}x off in the plot, furthest first (real / sim):")
    for key in MODEL_PLOT_PANELS:
        far_off = biggest_differences(qubits, model, key)
        print_wrapped(f"{MODEL_QUANTITIES[key]} ({len(far_off)}): {far_off_list(far_off) or 'none'}", "  - ")
    cz_off = far_off_cz(cz)
    print_wrapped(f"CZ error ({len(cz_off)} connections): {cz_off_list(cz_off) or 'none'}", "  - ")


def print_good_lists(good_lists):
    # The same three lists as good_qubits.md
    all_six, all_five, four_of_five = good_lists
    print()
    for title, text in ((f"Within {DIFFERENCE_FACTOR}x in all six areas ({len(all_six)} qubits)",
                         ", ".join(map(str, all_six))),
                        (f"Within {DIFFERENCE_FACTOR}x in all five areas except T2 ({len(all_five)} qubits)",
                         ", ".join(map(str, all_five))),
                        (f"Within {DIFFERENCE_FACTOR}x in four of those five ({len(four_of_five)} qubits, area off "
                         f"in brackets)", ", ".join(f"{q} ({AREAS[key]})" for q, key in four_of_five))):
        print_wrapped(f"{title}: {text or 'none'}", "  ")
    print()


# ---- The CSV files and good_qubits.md ----

def write_model_csv(qubits, model, real, path):
    # One row per qubit: for every number, the simulator's value, the real value, real / simulator, and whether
    # they differ by more than DIFFERENCE_FACTOR
    header = ["qubit", "operational_on_real_machine", "real_init_error"]
    header += [f"{key}_{field}" for key in MODEL_QUANTITIES for field in ("simulator", "real", "real_over_sim",
                                                                          "differs")]
    rows = []
    for q in qubits:
        row = [q, real.get(q, {}).get("operational"), real.get(q, {}).get("init_error")]
        for key in MODEL_QUANTITIES:
            comparison = model[q][key]
            row += [comparison.sim, comparison.real, comparison.ratio, differs(comparison.ratio)]
        rows.append(row)
    write_csv(path, header, rows)


def write_cz_csv(cz, path):
    # One row per CZ connection: its error on the simulator and on the real machine, and how far apart they are
    write_csv(path, ["qubit_a", "qubit_b", "simulator_cz_error", "real_cz_error", "real_over_sim", "differs",
                      "status"],
               [[row["pair"][0], row["pair"][1], row["sim"], row["real"], row["ratio"], differs(row["ratio"]),
                 row["status"]] for row in cz])


def escape_markdown(text):
    # Text for the good qubits Markdown file: | would otherwise be read as a table
    return text.replace("|", "\\|")


def write_good_qubits(path, lists, qubits, sim_date, calibration_file):
    # The good qubit lists, rewritten every run
    all_six, all_five, four_of_five = lists
    five_names = ", ".join(escape_markdown(AREAS[key]) for key in FIVE_AREAS)
    lines = ["# Qubits where the simulator matches the real ibm_fez", "",
             f"- Simulator: FakeFez, calibrated {sim_date}",
             f"- Real machine: `{os.path.basename(calibration_file)}`",
             f"- \"Matches\" means within {DIFFERENCE_FACTOR}x. CZ matches if every CZ connection the qubit has does",
             f"- {len(qubits)} qubits checked", "",
             f"## All six areas ({len(all_six)} qubits)", "",
             f"{', '.join(escape_markdown(AREAS[key]) for key in AREAS)}", ""]
    lines += [f"- {q}" for q in all_six] or ["- none"]
    lines += ["", f"## All five areas except T2 ({len(all_five)} qubits)", "", five_names, ""]
    lines += [f"- {q}" for q in all_five] or ["- none"]
    lines += ["", f"## Four of those five ({len(four_of_five)} qubits)", "",
              "Matches in every area but the one shown. Qubits matching all five are in the list above", ""]
    lines += [f"- {q} (off: {escape_markdown(AREAS[key])})" for q, key in four_of_five] or ["- none"]
    write_text(path, "\n".join(lines) + "\n")


# ---- The plot: six scatter plots in one image ----
# Each plot is real calibration (y) vs the simulator (x). Points more than DIFFERENCE_FACTOR apart are red diamonds,
# and the label_limit furthest off are labelled

def plot_model_check(qubits, model, cz, path, label_limit=8):
    # All six plots in one image, in a 2 x 3 grid: the numbers in MODEL_PLOT_PANELS in order, then CZ last
    plt = pyplot()
    fig, axes = plt.subplots(2, 3, figsize=(18, 11.6))
    for ax, key in zip(axes.flat, MODEL_PLOT_PANELS):
        plot_number(ax, qubits, model, key, label_limit)
    plot_cz(axes[1][2], cz, label_limit)
    fig.suptitle(f"Model check: Fez simulator (FakeFez) vs real ibm_fez calibration "
                 f"(the {label_limit} furthest off in each plot are labelled)", color=INK)
    save_plot(fig, path)


def plot_number(ax, qubits, model, key, label_limit):
    # One of the per-qubit numbers in MODEL_PLOT_PANELS, one point per qubit
    unit = " (µs)" if key in ("t1_us", "t2_us") else ""
    points = split_points([model[q][key].sim for q in qubits], [model[q][key].real for q in qubits], qubits)
    scatter_panel(ax, MODEL_QUANTITIES[key], f"simulator{unit}", f"real ibm_fez{unit}", points,
                  band=DIFFERENCE_FACTOR, label_limit=label_limit)


def plot_cz(ax, cz, label_limit):
    # One point per CZ connection the simulator and the real machine both have, labelled with the pair
    connections = [row for row in cz if row["status"] == "both"]
    points = split_points([row["sim"] for row in connections], [row["real"] for row in connections],
                          [f"{row['pair'][0]}–{row['pair'][1]}" for row in connections])
    scatter_panel(ax, "CZ error (per connection)", "simulator", "real ibm_fez", points,
                  band=DIFFERENCE_FACTOR, label_limit=label_limit)


def scatter_panel(ax, title, xlabel, ylabel, groups, band=None, label_limit=8):
    # One log-log scatter plot on ax, with a dashed y = x line: points on the line agree. groups: the Points to draw.
    # band: also draw dotted lines at y = band * x and y = x / band. In a group with names, the label_limit points
    # furthest from y = x are labelled with their name
    from matplotlib.ticker import NullFormatter

    values = []
    for group in groups:
        if not group.sims:
            continue
        # Points that are far off are bigger diamonds, so they stand out by shape as well as color
        far_off = group.color == FAIL_COLOR
        marker, size = ("D", 7) if far_off else ("o", 5)
        ax.errorbar(group.sims, group.reals, yerr=None, fmt=marker, color=group.color, ms=size, mec="white", mew=0.8,
                    elinewidth=0.8, label=f"{group.label} ({len(group.sims)})", zorder=3 if far_off else 2)
        values += [value for value in group.sims + group.reals if value > 0]
        if group.names:
            # Furthest from y = x first: the biggest |log(real / sim)|
            furthest = sorted(zip(group.names, group.sims, group.reals),
                              key=lambda point: -abs(math.log(point[2] / point[1])))
            for name, x, y in furthest[:label_limit]:
                ax.annotate(str(name), (x, y), xytext=(5, 2), textcoords="offset points", color=INK, fontsize=7)
    low, high = min(values) / 1.3, max(values) * 1.3
    ax.plot([low, high], [low, high], "--", color=MUTED, lw=1, label="y = x")
    if band:
        ax.plot([low, high], [low * band, high * band], ":", color=MUTED, lw=1, label=f"{band}x off")
        ax.plot([low, high], [low / band, high / band], ":", color=MUTED, lw=1)
    ax.set_xscale("log")
    ax.set_yscale("log")
    # Only label the powers of 10: the in-between labels overlap on short axes
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(low, high)
    ax.set_ylim(low, high)
    ax.set_title(title, color=INK, fontsize=10)
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    # Legend below the plot, so it never covers points
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2)
    style(ax)


def split_points(sims, reals, names):
    # The points for scatter_panel, from matching lists of simulator values, real values and names, in two groups:
    # the ones within DIFFERENCE_FACTOR of y = x, then the ones further off, which are the only ones labelled. A
    # point missing either value (None or 0) is left out
    kept = [(sim, real, name) for sim, real, name in zip(sims, reals, names) if real and sim]
    groups = []
    for far_off in (False, True):
        mine = [(sim, real, name) for sim, real, name in kept if differs(real / sim) == far_off]
        groups.append(Points(label=f"more than {DIFFERENCE_FACTOR}x off" if far_off else f"within {DIFFERENCE_FACTOR}x",
                             color=FAIL_COLOR if far_off else PASS_COLOR,
                             sims=[sim for sim, _, _ in mine], reals=[real for _, real, _ in mine],
                             names=[name for _, _, name in mine] if far_off else None))
    return groups


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(qubits=None, calibration_file=None, model_csv_file=None, cz_csv_file=None, good_qubits_file=None,
        plot_file=None):
    # Compares the simulator's noise numbers with the calibration file's for every qubit in qubits (None = all of
    # Fez's) and prints the differences. Each *_file that is given is written: the per-qubit and per-connection CSV
    # files, the good qubit lists, and the plot
    backend = FakeFez()
    if qubits is None:
        qubits = list(range(backend.num_qubits))

    # 1. The numbers: the simulator's, and the real calibration file's
    sim_date = backend.properties().last_update_date
    sim, sim_cz = simulator_model(backend, qubits), simulator_cz(backend)
    real, real_cz = load_calibration(calibration_file, qubits)

    # 2. Compare them
    model = compare_models(sim, real, qubits)
    cz = compare_cz(sim_cz, real_cz, qubits)
    good_lists = good_qubit_lists(area_matches(qubits, model, cz, real))

    # 3. Print the summary, and write each file that was asked for
    print(f"Simulator: FakeFez, calibrated {sim_date}")
    print(f"Real:      {os.path.basename(calibration_file)}\n")
    print_medians(qubits, model, cz)
    print_far_off(qubits, model, cz)
    print_good_lists(good_lists)

    if model_csv_file:
        write_model_csv(qubits, model, real, model_csv_file)
    if cz_csv_file:
        write_cz_csv(cz, cz_csv_file)
    if plot_file:
        plot_model_check(qubits, model, cz, plot_file)
    if good_qubits_file:
        write_good_qubits(good_qubits_file, good_lists, qubits, sim_date, calibration_file)


if __name__ == "__main__":
    # ---- Settings: change these to run a different comparison ----
    QUBITS = None              # list of Fez qubits to check, e.g. [0, 1, 2]; None checks all 156
    # Real calibration file downloaded from IBM Quantum. The default is set in noise_common.py, for every script here
    CALIBRATION_FILE = DEFAULT_CALIBRATION_FILE
    # Output files; None skips any of them
    MODEL_CSV_FILE = os.path.join(CSV_DIR, "model_check.csv")          # simulator vs real, per qubit
    CZ_CSV_FILE = os.path.join(CSV_DIR, "model_check_cz.csv")          # simulator vs real, per CZ connection
    GOOD_QUBITS_FILE = os.path.join(REPORT_DIR, "good_qubits.md")      # qubits where the simulator matches
    PLOT_FILE = os.path.join(IMAGE_DIR, "model_check.png")

    run(qubits=QUBITS, calibration_file=CALIBRATION_FILE, model_csv_file=MODEL_CSV_FILE, cz_csv_file=CZ_CSV_FILE,
        good_qubits_file=GOOD_QUBITS_FILE, plot_file=PLOT_FILE)
