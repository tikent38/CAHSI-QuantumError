# probe_joint.py
# Do the probe's qubits flip independently? The probe's break-even (probe_model.py) takes a code's three chain qubits
# to flip independently, but the code fails when two or three of them flip in the same shot, and flips that come
# together (crosstalk, say, or a leaked qubit disturbing its neighbours) make that more likely than independent flips
# would. The probe reads every qubit in the same shot, so any three connected qubits in it are a repetition code read
# out and decoded by majority vote afterwards: its raw bits (probe_bits.npz) show how often a majority flipped, which
# the per-qubit counts can't.
#
# For every run with raw bits, each way the probe reads (z: bit flips, x: phase flips) and each length it ran at, and
# for every three connected qubits on the chip, the chance that 2 or 3 of them flipped (with the readout divided out,
# as probe_model.py does):
#   - from each qubit's own flips, taken as independent:    1/2 - (b1 + b2 + b3 - b1 b2 b3) / 4
#   - as measured, from the bias of the three's parity:     1/2 - (b1 + b2 + b3 - b123) / 4
# (b: a bias, 1 - 2 x a flip chance; see the top of probe_model.py), and the difference, the excess, with its shot
# noise: above 0, a majority flipped more often than independent flips explain. The calibration's code picks' chains
# are picked out, with the probe's break-even both ways next to the machine's; panel_analysis.py scores both against
# the machine.
#
# For the paper: this tests an assumption behind question 5. The probe's break-even is only right if a code's three
# qubits flip independently, and this measures how far they do on each machine. It is run after every panel run, like
# panel_analysis.py.
#
# It uses no QPU time and needs no IBM connection: it reads the panel folders under panel_runs/ (raw bits are saved by
# mapping_panel_hardware.py, or fetched for older runs with its FETCH_PROBE_BITS).
#
# The file is in three parts, each under a banner: 1. reading the runs (panel_analysis.py's load_runs does it), 2.
# working out the results (check_runs), 3. writing the results (the CSV file, the report and the plot). run(), at the
# bottom, does them in order.
import os

import numpy as np

from mapping_common import CSV_DIR, IMAGE_DIR, REPORT_DIR, mapping_text, md_table, short_name
from mapping_panel_hardware import PANEL_ROOT, break_even_text, model_backend
from output_tools import INK, MUTED, pyplot, save_plot, style, write_csv, write_text
from panel_analysis import MACHINE_COLORS, break_even_rows, load_runs, machine_folders, run_label
from probe_model import BASES, CODE_BASIS, probe_signs

COLUMNS = ["machine", "run_date", "job_id", "basis", "num_gates", "qa", "qb", "qc", "independent", "measured",
           "excess", "excess_sd", "code_pick"]
WAY_NAMES = dict(z="z (bit flips)", x="x (phase flips)")
# How many of the most correlated three-qubit sets the report lists, for each machine and way
TOP = 8
# A qubit that reads wrong more often than this with no gates is broken: dividing its readout out (by 1 - 2 x this,
# near 0) would blow up its noise, so every three it is in is left out (a code pick's chain is kept, marked)
BROKEN_READOUT = 0.25


# ==== 1. Reading the runs =============================================================================================
# panel_analysis.py's machine_folders and load_runs read them, so there is no code for it here. The raw bits are read
# run by run in check_runs, since they are too big to keep all at once


# ==== 2. Working out the results ======================================================================================
# How often a majority of every three connected qubits flipped, as measured and as independent flips would give

def connected_triples(machine, qubits):
    # Every three qubits of qubits that are connected in a line (a middle qubit wired to both others), on the machine's
    # wiring (its fake backend's, the same chip): [three qubits sorted]
    target = model_backend(machine).target
    neighbours = {}
    for a, b in target["cz"]:
        neighbours.setdefault(a, set()).add(b)
        neighbours.setdefault(b, set()).add(a)
    mine = set(int(q) for q in qubits)
    found = set()
    for middle, around in neighbours.items():
        around = sorted(q for q in around if q in mine)
        if middle not in mine:
            continue
        for i, a in enumerate(around):
            for b in around[i + 1:]:
                found.add(tuple(sorted((a, middle, b))))
    return sorted(found)


def majority_check(data, triples, basis):
    # For each length past 0 the probe read this way (basis), and each three qubits in triples: the chance a majority
    # flipped from each qubit's flips taken as independent, as measured, and the shot noise (one standard deviation) of
    # their difference. {num_gates: {independent, measured, sd: arrays over triples}}. The readout is divided out as in
    # probe_model.py (each bias over its value with no gates); the shot noise comes from the delta method, each starting
    # state's shots on their own, and leaves out the noise of the no-gates biases it is divided by
    index = {int(q): i for i, q in enumerate(data["qubits"])}
    columns = np.array([[index[q] for q in triple] for triple in triples])

    def parts(signs):
        # (starting states, shots, triples, 4): the three's parity, then each qubit, as +-1
        y = signs[:, :, columns].astype(float)
        return np.concatenate([y.prod(axis=-1, keepdims=True), y], axis=-1)

    base = parts(probe_signs(data, basis, 0)).mean(axis=(0, 1))   # with no gates, so what the readout alone does
    out = {}
    for n in sorted({int(n) for n in data["num_gates"][data["basis"] == basis]} - {0}):
        # Every bias after n gates with the readout divided out: b[:, 0] the three's parity, b[:, 1:] each qubit's
        z = parts(probe_signs(data, basis, n))
        b = z.mean(axis=(0, 1)) / base
        singles = b[:, 1:]
        independent = 0.5 - (singles.sum(axis=1) - singles.prod(axis=1)) / 4
        measured = 0.5 - (singles.sum(axis=1) - b[:, 0]) / 4
        # The excess, (b123 - b1 b2 b3) / 4, as a function of the four raw averages: its gradient
        grad = np.stack([1 / base[:, 0], -singles[:, 1] * singles[:, 2] / base[:, 1],
                         -singles[:, 0] * singles[:, 2] / base[:, 2], -singles[:, 0] * singles[:, 1] / base[:, 3]],
                        axis=1) / 4
        # Its variance from shot noise: that gradient, and how the four readings vary together from shot to shot
        variance = np.zeros(len(triples))
        for shots in z:
            centred = shots - shots.mean(axis=0)
            cov = np.einsum("stj,stk->tjk", centred, centred) / (len(shots) - 1)
            variance += np.einsum("tj,tjk,tk->t", grad, cov, grad) / len(shots)
        out[n] = dict(independent=independent, measured=measured, sd=np.sqrt(variance) / len(z))
    return out


def chain_of(entry, code, mapping):
    # The three qubits a code mapping's chain ran on in this run, sorted, or None
    run = next((run for run in entry["runs"] if run["option"] == code and tuple(run["mapping"]) == tuple(mapping)),
               None)
    return None if run is None else tuple(sorted(int(q) for q in run["chain_qubits"]))


def check_runs(machines):
    # majority_check for every run with raw bits, on every connected three without a broken qubit (BROKEN_READOUT) and
    # every calibration code pick's chain: [{machine, entry, basis, num_gates, triple, independent, measured, excess,
    # sd, pick}], pick naming the code whose chain it is (or ""), and {(machine, basis): the broken qubits seen}
    rows, broken = [], {}
    for machine, entries in machines.items():
        triples = None
        for entry in entries:
            path = entry["paths"]["probe_bits"]
            if not os.path.exists(path):
                print(f"Note: {run_label(entry)} has no raw probe bits (FETCH_PROBE_BITS in "
                      "mapping_panel_hardware.py); left out")
                continue
            with np.load(path) as saved:
                data = dict(saved)
            if triples is None:
                triples = connected_triples(machine, data["qubits"])
            probed = {int(q) for q in data["qubits"]}
            # The chains of the calibration's code picks, {(chain, the way its code is read): [codes]}
            picks = {}
            for row in entry["analysis"]["break_even"]:
                chain = chain_of(entry, row["code"], row["mapping"])
                if chain and all(q in probed for q in chain):
                    picks.setdefault((chain, CODE_BASIS[row["code"]]), []).append(short_name(row["code"]))
            for basis in BASES:
                # Leave out every three with a broken qubit (one that often reads wrong with no gates), but no chain
                readout = (1 - probe_signs(data, basis, 0).mean(axis=(0, 1))) / 2
                bad = {int(q) for q, error in zip(data["qubits"], readout) if error > BROKEN_READOUT}
                broken.setdefault((machine, basis), set()).update(bad)
                mine = sorted(set(t for t in triples if all(q in probed and q not in bad for q in t))
                              | {chain for chain, b in picks if b == basis})
                for n, found in majority_check(data, mine, basis).items():
                    for k, triple in enumerate(mine):
                        rows.append(dict(machine=machine, entry=entry, basis=basis, num_gates=n, triple=triple,
                                         independent=float(found["independent"][k]),
                                         measured=float(found["measured"][k]),
                                         excess=float(found["measured"][k] - found["independent"][k]),
                                         sd=float(found["sd"][k]),
                                         pick=" and ".join(dict.fromkeys(picks.get((triple, basis), [])))))
    return rows, broken


# ==== 3. Writing the results ==========================================================================================
# The report's tables and text, then the plot. The CSV file, a row for each three, way, length and run, is written in
# run()

def ratio_text(rows):
    # The median of measured over independent, over rows whose independent chance isn't ~0
    ratios = [row["measured"] / row["independent"] for row in rows if row["independent"] > 1e-4]
    return f"{np.median(ratios):.2f}x" if ratios else "-"


def share_text(part, whole):
    # e.g. "16 of 20 (80%)", or "-" of nothing
    return f"{part} of {whole} ({part / whole:.0%})" if whole else "-"


def summary_rows(rows, by_run):
    # The report's summary tables: each machine (or run) and way and length, over every connected three
    groups = {}
    for row in rows:
        name = run_label(row["entry"]) if by_run else row["machine"]
        groups.setdefault((name, row["basis"]), {}).setdefault(row["num_gates"], []).append(row)
    table = []
    for name, basis, n, mine in ((*key, n, by_length[n]) for key, by_length in groups.items()
                                 for n in sorted(by_length)):
        table.append([name, WAY_NAMES[basis], n, len(mine), f"{np.median([r['independent'] for r in mine]):.4f}",
                      f"{np.median([r['measured'] for r in mine]):.4f}", ratio_text(mine),
                      share_text(sum(r["excess"] > 2 * r["sd"] for r in mine), len(mine)),
                      share_text(sum(r["excess"] < -2 * r["sd"] for r in mine), len(mine))])
    return table


def top_rows(rows, machine, basis, n):
    # The TOP connected threes with the highest excess averaged over the runs, on one machine, way and length
    by_triple = {}
    for row in rows:
        if row["machine"] == machine and row["basis"] == basis and row["num_gates"] == n:
            by_triple.setdefault(row["triple"], []).append(row)
    ranked = sorted(by_triple.items(), key=lambda item: -np.mean([r["excess"] for r in item[1]]))[:TOP]
    table = []
    for triple, mine in ranked:
        excess = np.mean([r["excess"] for r in mine])
        sd = np.sqrt(sum(r["sd"] ** 2 for r in mine)) / len(mine)
        picks = sorted({f"{r['pick']} {run_label(r['entry']).split()[1]}" for r in mine if r["pick"]})
        table.append([machine, WAY_NAMES[basis], str(triple), len(mine),
                      f"{np.mean([r['independent'] for r in mine]):.4f}",
                      f"{np.mean([r['measured'] for r in mine]):.4f}",
                      f"{excess:+.4f} ± {sd:.4f}", ", ".join(picks) or "-"])
    return table


def pick_rows(machines, rows):
    # Each calibration code pick in each run with raw bits: its chain's majority check at the probe's longest length,
    # the probe's break-even both ways, and the machine's
    checked = {(row["entry"]["plan"]["job_id"], row["triple"], row["basis"], row["num_gates"]): row for row in rows}
    table = []
    for machine, entries in machines.items():
        by_job = {entry["plan"]["job_id"]: entry for entry in entries}
        for be in break_even_rows(entries):
            entry = by_job[be["job_id"]]
            chain, basis = chain_of(entry, be["code"], be["mapping"]), CODE_BASIS[be["code"]]
            # Its majority check at the longest length that run's probe has
            longest = max((n for (job, t, b, n) in checked if job == be["job_id"] and b == basis), default=None)
            row = checked.get((be["job_id"], chain, basis, longest))
            if row is None:
                continue
            table.append([be["label"], short_name(be["code"]), mapping_text(be["mapping"]), longest,
                          f"{row['independent']:.4f}", f"{row['measured']:.4f}",
                          f"{row['excess']:+.4f} ± {row['sd']:.4f}",
                          "-" if be["probe"] == "missing" else break_even_text(be["probe"]),
                          "-" if be["joint"] == "missing" else break_even_text(be["joint"]),
                          "-" if be["full"]["crossing"] is None else f"{be['full']['crossing']:.0f}",
                          "-" if be["full"]["pays_off"] is None else be["full"]["pays_off"]])
    return table


def report(machines, rows, broken, image):
    # The report as Markdown: how often a majority of three flipped against what independent flips give, over every
    # three (summary_rows), the most correlated ones (top_rows) and the code picks' chains (pick_rows). rows and broken
    # are from check_runs, and image is the plot's path from the report's folder
    longest = max(row["num_gates"] for row in rows)
    header = ["", "way", "gates", "threes", "independent (median)", "measured (median)", "measured / independent",
              "excess above 2 sd", "below -2 sd"]
    lines = ["# Do the probe's qubits flip independently?", "",
             "Every three connected qubits in the probe are a repetition code read out together: the chance that 2 or "
             "3 of them flipped in the same shot, as measured from the probe's raw bits, next to what each qubit's own "
             "flips give if they flip independently, with the readout divided out (see the top of probe_model.py). "
             "The excess is measured minus independent: above 0, a majority flipped more often than independent flips "
             "explain, which makes a code on those qubits fail more often than the probe's break-even assumes. Shot "
             "noise is one standard deviation.", "",
             f"Left out: every three with a qubit that read wrong more than {BROKEN_READOUT:.0%} of the time with no "
             "gates in some run (dividing out its readout would blow up the noise): "
             + "; ".join(f"{machine}, {basis}: {', '.join(map(str, sorted(qubits))) or 'none'}"
                         for (machine, basis), qubits in broken.items()) + ".", "",
             f"![majority flips, measured against independent]({image})", "",
             "## Every three connected qubits", "",
             "Over every run, machine by machine (each three counted once per run):", ""]
    lines += md_table(["machine", *header[1:]], summary_rows(rows, False), "<<>>>>>>>") + ["", "Run by run:", ""]
    lines += md_table(["run", *header[1:]], summary_rows(rows, True), "<<>>>>>>>") + [""]
    lines += [f"## The most correlated threes at {longest} gates", "",
              f"The {TOP} with the highest excess averaged over the runs, for each machine and way, and the code picks "
              "whose chain they were.", ""]
    table = [line for machine in machines for basis in BASES for line in top_rows(rows, machine, basis, longest)]
    lines += md_table(["machine", "way", "qubits", "runs", "independent", "measured", "excess", "a code pick's chain"],
                      table, "<<<>>>><") + [""]
    lines += ["## The calibration's code picks", "",
              f"Each pick's chain, read the way its code corrects (z for bit-flip, x for phase-flip) at {longest} "
              "gates, and the probe's break-even with the chain's flips taken as independent and counted together, "
              "next to where the machine's gains crossed 0 and from where they stayed above it (panel_analysis.py "
              "scores both).", ""]
    lines += md_table(["run", "code", "mapping", "gates", "independent", "measured", "excess", "the probe",
                       "the probe, joint bits", "machine: crosses 0 at", "machine: stays above from"],
                      pick_rows(machines, rows), "<<<>>>>>>>>") + [""]
    return "\n".join(lines) + "\n"


def plot(machines, rows, path):
    # At the probe's longest length, each connected three's measured majority flips against independent ones, a panel
    # for each machine, both ways together, with the code picks' chains in the machine's colour
    longest = max(row["num_gates"] for row in rows)
    plt = pyplot()
    fig, axes = plt.subplots(1, len(machines), figsize=(5.5 * len(machines), 5.2), sharex=True, sharey=True,
                             squeeze=False)
    mine = [row for row in rows if row["num_gates"] == longest]
    # Both axes the same, wide enough for every dot
    values = [v for row in mine for v in (row["independent"], row["measured"]) if v > 0]
    low, high = min(values) / 1.5, max(values) * 1.5
    for ax, machine in zip(axes[0], machines):
        color = next((c for name, c in MACHINE_COLORS.items() if name in machine), INK)
        here = [row for row in mine if row["machine"] == machine]
        rest = [row for row in here if not row["pick"]]
        picks = [row for row in here if row["pick"]]
        # Every three in gray, the code picks' chains over them, and the line where the flips are independent
        ax.scatter([r["independent"] for r in rest], [r["measured"] for r in rest], s=14, color="#adb5bd",
                   alpha=0.6, linewidths=0, label="every connected three")
        ax.scatter([r["independent"] for r in picks], [r["measured"] for r in picks], s=30, color=color,
                   edgecolors="white", linewidths=0.8, label="a code pick's chain")
        ax.plot([low, high], [low, high], "--", color=MUTED, lw=1)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(low, high)
        ax.set_ylim(low, high)
        ax.set_title(machine, color=INK, fontsize=11, loc="left")
        ax.set_xlabel(f"chance a majority flipped, independent flips ({longest} gates)", color=MUTED)
        ax.legend(frameon=False, fontsize=9, loc="upper left")
        style(ax)
    axes[0][0].set_ylabel("chance a majority flipped, measured", color=MUTED)
    fig.suptitle("Do the probe's qubits flip independently? Above the dashed line, a majority flipped more often than "
                 "independent flips give", color=INK, fontsize=11, x=0.01, ha="left")
    save_plot(fig, path)
    plt.close(fig)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(gate_set="y", num_gates=200, root=PANEL_ROOT, report_dir=REPORT_DIR, image_dir=IMAGE_DIR, csv_dir=CSV_DIR):
    # Reads every machine's runs of this test circuit, checks every three connected qubits in each run's raw probe bits,
    # and writes the plot, the CSV file and the report
    # 1. Every machine's runs with results
    folders = machine_folders(root, gate_set, num_gates)
    machines = {machine: load_runs(folder) for machine, folder in folders.items()}
    machines = {machine: entries for machine, entries in machines.items() if entries}

    # 2. How often a majority flipped, measured and independent
    rows, broken = check_runs(machines)
    if not rows:
        print(f"No panel runs with raw probe bits under {root} for {gate_set}, {num_gates} gates yet")
        return

    # 3. The plot, the CSV file and the report
    name = f"probe_joint_{gate_set}_{num_gates}"
    image = os.path.join(image_dir, f"{name}.png")
    plot(machines, rows, image)
    write_csv(os.path.join(csv_dir, f"{name}.csv"), COLUMNS,
              [[row["machine"], row["entry"]["plan"]["submitted"][:10], row["entry"]["plan"]["job_id"], row["basis"],
                row["num_gates"], *row["triple"], round(row["independent"], 6), round(row["measured"], 6),
                round(row["excess"], 6), round(row["sd"], 6), row["pick"]] for row in rows])
    text = report(machines, rows, broken, os.path.relpath(image, report_dir))
    write_text(os.path.join(report_dir, f"{name}.md"), text)
    print(text)


if __name__ == "__main__":
    # ---- Settings ----
    GATE_SET = "y"      # the panel's test circuit, as in mapping_panel_hardware.py
    NUM_GATES = 200

    run(GATE_SET, NUM_GATES)
