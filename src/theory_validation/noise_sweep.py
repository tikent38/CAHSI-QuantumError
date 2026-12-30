# noise_sweep.py
# Runs the three-qubit codes next to no correction under noise whose strength is set by hand, to see under which noise
# a code lowers the error: one kind of noise at a time, then both together. theory_validation.py does the same for X or
# Z errors alone. Writes every result to CSV files and plots them.
#
# Every run starts in |0> and |1>, and in |+> and |->. Each code fixes one kind of flip and makes the other worse, and
# each kind of state only shows one of them, so the failure rate is reported for each kind of state and their average.
#
# The experiments, and what theory says:
#   depolarizing: depolarizing noise with parameter p on one id gate on every qubit. Gates and measurements are perfect.
#     Each qubit gets X, Y or Z with chance p/4 each: a bit flip (X or Y) with chance f = p/2, and a phase flip (Z or Y)
#     with the same chance f.
#       no correction:                wrong if the qubit has the flip that shows                P = f
#       code, |0> and |1>:            wrong if 2 or 3 of the 3 qubits have the flip it fixes    P_L = 3f^2 - 2f^3
#       code, |+> and |->:            wrong after an odd number of the flip it can't fix        P = 3f(1 - f)^2 + f^3
#     Averaged over both kinds of state, a code is worse than no correction by f(1 - f)(1/2 - f), for every 0 < f < 1/2.
#   measurement: every measurement reads the wrong bit with chance q. Gates are perfect.
#       no correction, Toffoli codes: they only measure the result, after correcting            P = q
#       if-block codes, |0> and |1>:  they read a syndrome first. Misreading only a_0 (chance q(1 - q)) "fixes" a
#                                     healthy q_0, which flips the result. Then the result can be misread too
#                                                                                               P = 2q - 3q^2 + 2q^3
#       if-block codes, |+> and |->:  the same wrong fix doesn't change these states            P = q
#   both: depolarizing noise on every gate (p on 1-qubit gates, ratio * p on 2-qubit gates, none on rz, which is done in
#     software), and every measurement misread with chance q. Sweeps p and the number of id gates. The code's own gates
#     are noisy here, so this is the one where what a code costs counts against it. Only no correction has a formula
#     (see plain_theory), which checks the noise model. Each code is compared with it.
#
# For the paper: background. On the simplest noise, it shows why a break-even exists at all: starting in |0> or |1>, a
# code only pays off once the circuit is long enough for the errors it fixes to outweigh the ones its own gates add. Its
# results aren't saved in the repo, so run it again before using one of its numbers or plots.
#
# The file is in three parts, each under a banner: 1. running the experiment (simulate_single, simulate_both), 2.
# working out the results (single_rows, both_rows), 3. writing the results (printing, the CSV files and the plots).
# run_single() and run_both(), at the bottom, do them in order.
import math
import os
import random
import sys

from qiskit import ClassicalRegister, QuantumCircuit, transpile
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, ReadoutError, depolarizing_error

from theory_validation import CODES, FORMULAS, code_color, failure_rate

# The circuits and helpers live in src/noisy, and the code for printing, CSV files and plots in src/output_tools
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "noisy"))
sys.path.insert(0, os.path.join(HERE, "..", "output_tools"))
from bit_flip_encoded import decode as bit_flip_decode
from compare_fez import repeating_circuit
from fez_common import FEZ_BASIS_GATES, standard_error
from output_tools import COLORS, INK, MUTED, print_table_header, pyplot, save_plot, style, write_csv
from phase_flip_encoded import decode as phase_flip_decode

# Output folders next to this file, so the results land in the same place from any working directory
CSV_DIR = os.path.join(HERE, "csvs")
IMAGE_DIR = os.path.join(HERE, "images")

# The two kinds of state: the label in the results, and whether it starts in |+>/|-> (True) or |0>/|1> (False)
STATES = {"|0>,|1>": False, "|+>,|->": True}
AVERAGE = "average"   # the label for the average of the two kinds of state
# With measure=False the Toffoli codes leave the corrected state decoded, and the if-block codes leave it encoded
DECODE = {"bit-flip, if blocks": bit_flip_decode, "phase-flip, if blocks": phase_flip_decode}
# The "both" experiment's circuits are built from Fez's gates (FEZ_BASIS_GATES), which is what the machine really runs.
# These are the 1-qubit ones that get noise: rz is done in software, so it takes no time and has no error
NOISY_1Q_GATES = ["id", "sx", "x"]
# q_0 wired to q_1 and q_2 but those two not to each other, like Fez's qubits 87, 88 and 86, so the Toffoli needs a SWAP
FEZ_WIRING = [[0, 1], [1, 0], [0, 2], [2, 0]]
# A code only wins or loses if its error is further than this many standard errors (shot noise) from no correction's
TOLERANCE_SIGMAS = 3
MARKERS = ["o", "s", "^", "D", "v"]   # each code's marker, in the order of CODES, so overlapping codes can be seen
# The colors of the "both" plots: lower error than no correction, about the same, and higher error
WIN_COLOR, TIE_COLOR, LOSE_COLOR = COLORS[0], "#f0efec", COLORS[7]


# ==== 1. Running the experiment =======================================================================================
# Each code's circuits, the noise, and running them: one kind of noise at a time, then both together

# ---- The circuits ----

def build_circuits(name, plus_minus, num_gates):
    # circuits[bit]: prepare |bit> (|+>/|-> if plus_minus) on q_0, encode it, num_gates id gates on every qubit,
    # correct, decode, and measure, with an H first if plus_minus to turn |+>/|-> back into 0/1.
    # Unlike theory_validation.py, the state is prepared before encoding and the last H comes after the correction.
    # The code's own H (decode, H, encode) would add noisy gates that only the |+>/|-> runs pay for, and it would run
    # the correction on 0/1 instead of on |+>/|->, which would change what a wrong correction does to them
    circuits = {}
    for bit in (0, 1):
        state = QuantumCircuit(1)
        if bit:
            state.x(0)
        if plus_minus:
            state.h(0)
        gates = repeating_circuit(num_gates, ("id",))
        if name == "no correction":
            qc = state.compose(gates)
        else:
            qc = CODES[name][0](gates, measure=False).compose(state, qubits=[0], front=True)
            if name in DECODE:
                DECODE[name](qc, qc.qregs[0])
        if plus_minus:
            qc.h(0)
        out = ClassicalRegister(1, "out")
        qc.add_register(out)
        qc.measure(0, out[0])
        circuits[bit] = qc
    return circuits


def to_fez_gates(circuit, wiring, seed):
    # The circuit in Fez's gates, with every gate kept (see compare_fez.py's on_fez). The noise is the same on every
    # qubit, so it doesn't matter which qubit runs what. wiring=None lets every qubit talk to every other, with no SWAPs
    return transpile(circuit, basis_gates=FEZ_BASIS_GATES, coupling_map=wiring, optimization_level=0,
                     routing_method="sabre", seed_transpiler=seed, initial_layout=list(range(circuit.num_qubits)))


# ---- The noise ----

def depolarizing_noise(p):
    # Depolarizing noise with parameter p on every id gate, on every qubit. Nothing else is noisy
    noise = NoiseModel(basis_gates=["id"])
    if p > 0:
        noise.add_all_qubit_quantum_error(depolarizing_error(p, 1), "id")
    return noise


def add_readout_error(noise, readout):
    # Every measurement reads the wrong bit with chance readout, the same for 0 -> 1 and 1 -> 0
    if readout > 0:
        noise.add_all_qubit_readout_error(ReadoutError([[1 - readout, readout], [readout, 1 - readout]]))
    return noise


def measurement_noise(readout):
    # Measurement error only. Nothing else is noisy
    return add_readout_error(NoiseModel(basis_gates=["id"]), readout)


def all_gates_noise(p, readout, ratio):
    # Depolarizing noise with parameter p on every noisy 1-qubit gate, ratio * p on every 2-qubit gate (it can't go past
    # 1), and measurement error readout
    noise = NoiseModel(basis_gates=FEZ_BASIS_GATES)
    if p > 0:
        noise.add_all_qubit_quantum_error(depolarizing_error(p, 1), NOISY_1Q_GATES)
        noise.add_all_qubit_quantum_error(depolarizing_error(min(ratio * p, 1), 2), "cz")
    return add_readout_error(noise, readout)


# Each experiment with one kind of noise: its CSV column, its axis label, and the noise
SINGLE_NOISE = {
    "depolarizing": ("p", "depolarizing parameter p on each qubit (f = p/2)", depolarizing_noise),
    "measurement": ("q", "chance q that a measurement reads the wrong bit", measurement_noise),
}


# ---- Running them ----

def simulate_single(experiment, values, codes, shots, seed):
    # Every code with one kind of noise at every strength in values: {(code, kind of state, strength): failure rate}
    _, _, build_noise = SINGLE_NOISE[experiment]
    rng = random.Random(seed)
    sims = {strength: AerSimulator(noise_model=build_noise(strength)) for strength in values}
    failure_rates = {}
    for name in codes:
        circuits = {states: build_circuits(name, plus_minus, 1) for states, plus_minus in STATES.items()}
        for strength in values:
            for states in STATES:
                failure_rates[name, states, strength] = failure_rate(sims[strength], circuits[states], shots, rng)
        print(f"done: {experiment}, {name}", flush=True)
    return failure_rates


def simulate_both(p_values, readouts, gate_counts, codes, ratio, wiring, shots, seed):
    # Every code and kind of state with noise on every gate, at every number of gates, p and measurement error:
    # {(number of gates, p, measurement error, code, kind of state): failure rate}. Also each number of gates'
    # no-correction circuits, {number of gates: {kind of state: circuits}}, which its formula is worked out from.
    # method="density_matrix" works out the exact probabilities and samples every shot from them, which is far faster
    # here than running each shot on its own
    rng = random.Random(seed)
    sims = {(p, readout): AerSimulator(noise_model=all_gates_noise(p, readout, ratio), method="density_matrix")
            for p in p_values for readout in readouts}
    failure_rates, plain_circuits = {}, {}
    for num_gates in gate_counts:
        circuits = {(name, states): {bit: to_fez_gates(qc, wiring, seed)
                                     for bit, qc in build_circuits(name, plus_minus, num_gates).items()}
                    for name in codes for states, plus_minus in STATES.items()}
        plain_circuits[num_gates] = {states: circuits["no correction", states] for states in STATES}
        for (p, readout), sim in sims.items():
            for (name, states), run_circuits in circuits.items():
                failure_rates[num_gates, p, readout, name, states] = failure_rate(sim, run_circuits, shots, rng)
        print(f"done: both, {num_gates} gates", flush=True)
    return failure_rates, plain_circuits


# ==== 2. Working out the results ======================================================================================
# What theory says for each run, and where each code beats no correction

# ---- What theory says ----

def depolarizing_theory(name, plus_minus):
    # The formula as printed, and the formula itself, as a function of p. Both codes behave the same way: a phase flip
    # does to the phase-flip code in |0>, |1> what a bit flip does to the bit-flip code (see the top of the file)
    kind = "unprotected" if name == "no correction" else "not corrected" if plus_minus else "corrected"
    formula, theory = FORMULAS[kind]
    return formula.replace("p", "f"), lambda p: theory(p / 2)


def measurement_theory(name, plus_minus):
    # The formula as printed, and the formula itself, as a function of q (see the top of the file)
    if name in DECODE and not plus_minus:
        return "2q - 3q^2 + 2q^3", lambda q: 2 * q - 3 * q**2 + 2 * q**3
    return "q", lambda q: q


def theory_for(theory, name, states):
    # The formula for one kind of state, or the average of both
    if states != AVERAGE:
        return theory(name, STATES[states])
    formulas = [theory(name, plus_minus)[1] for plus_minus in STATES.values()]
    return "average of the two", lambda x: sum(formula(x) for formula in formulas) / len(formulas)


def plain_theory(circuits, p, readout):
    # Exact failure rate of no correction in the "both" experiment, over its starting states. Each noisy gate shrinks
    # the qubit's state towards a 50/50 mix by (1 - p), so after k of them the chance of the wrong answer is
    # e = (1 - (1 - p)^k) / 2, and then the measurement is wrong with chance e(1 - q) + (1 - e)q, with q the
    # readout error
    errors = []
    for circuit in circuits.values():
        noisy = sum(count for gate, count in circuit.count_ops().items() if gate in NOISY_1Q_GATES)
        error = (1 - (1 - p) ** noisy) / 2
        errors.append(error + readout - 2 * error * readout)
    return sum(errors) / len(errors)


# What theory says for each experiment with one kind of noise
SINGLE_THEORY = {"depolarizing": depolarizing_theory, "measurement": measurement_theory}


# ---- Each run next to theory, and next to no correction ----

def single_rows(experiment, failure_rates, codes, values, shots):
    # One row per code, kind of state (and their average) and strength of the noise: the simulated failure rate next
    # to what theory says, and how far apart they are
    column, theory = SINGLE_NOISE[experiment][0], SINGLE_THEORY[experiment]
    rows = []
    for name in codes:
        for strength in values:
            simulated = {states: failure_rates[name, states, strength] for states in STATES}
            simulated[AVERAGE] = sum(simulated.values()) / len(STATES)
            for states, value in simulated.items():
                formula, expected = theory_for(theory, name, states)
                total = 2 * shots * (len(STATES) if states == AVERAGE else 1)
                rows.append({
                    "code": name,
                    "states": states,
                    column: strength,
                    "shots": total,
                    "failures": round(value * total),
                    "simulated": round(value, 6),
                    "theory": round(expected(strength), 6),
                    "formula": formula,
                    "difference": round(value - expected(strength), 6),
                })
    return rows


def verdict(code, plain, shots):
    # "wins" or "loses" if the code's failure rate is further from no correction's than shot noise explains
    sigma = math.sqrt((code * (1 - code) + plain * (1 - plain)) / shots)
    if abs(code - plain) <= TOLERANCE_SIGMAS * sigma:
        return "tie"
    return "wins" if code < plain else "loses"


def both_rows(failure_rates, plain_circuits, p_values, readouts, codes, shots):
    # One row per number of gates, measurement error, p, code and kind of state (and their average): the simulated
    # failure rate, no correction's exact formula (plain_theory), and how the row compares with no correction
    # (no_correction, and result: see verdict)
    rows = []
    for num_gates, plain in plain_circuits.items():
        for p in p_values:
            for readout in readouts:
                simulated = {(name, states): failure_rates[num_gates, p, readout, name, states]
                             for name in codes for states in STATES}
                formula = {states: plain_theory(plain[states], p, readout) for states in STATES}
                formula[AVERAGE] = sum(formula.values()) / len(STATES)
                for name in codes:
                    simulated[name, AVERAGE] = sum(simulated[name, states] for states in STATES) / len(STATES)
                for (name, states), value in simulated.items():
                    total = 2 * shots * (len(STATES) if states == AVERAGE else 1)
                    plain_rate = simulated["no correction", states]
                    rows.append({
                        "gates": num_gates,
                        "readout": readout,
                        "p": p,
                        "code": name,
                        "states": states,
                        "shots": total,
                        "failures": round(value * total),
                        "simulated": round(value, 6),
                        "theory": round(formula[states], 6) if name == "no correction" else "",
                        "no_correction": round(plain_rate, 6),
                        "result": "" if name == "no correction" else verdict(value, plain_rate, total),
                    })
    return rows


def advantage(row):
    # How many times lower (below 0) or higher (above 0) a code's error is than no correction's, as a power of 10 from
    # -1 to 1. 0 when they're too close to call, whatever the ratio
    if row["result"] == "tie":
        return 0
    if row["simulated"] == 0:
        return -1
    if row["no_correction"] == 0:
        return 1
    return max(-1, min(1, math.log10(row["simulated"] / row["no_correction"])))


# ==== 3. Writing the results ==========================================================================================
# The printed summaries and the plots (run_single and run_both write the CSV files)

# ---- Printing ----

def print_single_summary(rows, experiment):
    # The largest gap between simulation and theory for each code and kind of state, and how many points are further
    # from theory than shot noise explains
    print(f"\n{experiment}:")
    print_table_header(f"{'code':<24}{'states':>10}{'formula':>20}{'largest |difference|':>22}"
                       f"{f'over {TOLERANCE_SIGMAS} std errors':>18}")
    for name, states in dict.fromkeys((row["code"], row["states"]) for row in rows):
        mine = [row for row in rows if row["code"] == name and row["states"] == states]
        far = sum(abs(row["difference"]) > TOLERANCE_SIGMAS * standard_error(row["theory"], row["shots"])
                  for row in mine)
        print(f"{name:<24}{states:>10}{mine[0]['formula']:>20}{max(abs(row['difference']) for row in mine):>22.4f}"
              f"{f'{far} of {len(mine)}':>18}")


def print_sizes(codes, wiring, seed):
    # Each code's 2-qubit gates, which is what stays the same however many id gates there are
    for name in codes:
        size = to_fez_gates(build_circuits(name, False, 0)[0], wiring, seed).num_nonlocal_gates()
        print(f"{name}: {size} 2-qubit gates")


def print_both_summary(rows, p_values, readouts, gate_counts, codes):
    # How close no correction is to its exact formula, then where each code beats it: one line per number of gates
    plain = [row for row in rows if row["code"] == "no correction"]
    gaps = [abs(row["simulated"] - row["theory"]) for row in plain]
    far = sum(gap > TOLERANCE_SIGMAS * standard_error(row["theory"], row["shots"]) for gap, row in zip(gaps, plain))
    print(f"\nNo correction vs its formula: largest |difference| {max(gaps):.4f}, {far} of {len(plain)} points over "
          f"{TOLERANCE_SIGMAS} std errors")
    marks = {"wins": "+", "loses": "-", "tie": "."}
    lookup = {(row["readout"], row["code"], row["states"], row["gates"], row["p"]): row["result"] for row in rows}
    for readout in readouts:
        print(f"\nWhere each code beats no correction, measurement error {readout:g} "
              "(+ wins, - loses, . too close to call):")
        for name in codes:
            if name == "no correction":
                continue
            for states in (*STATES, AVERAGE):
                print_table_header(f"{name + ', ' + states:<34}" + "".join(f"{p:>8g}" for p in p_values))
                for num_gates in gate_counts:
                    results = [lookup[readout, name, states, num_gates, p] for p in p_values]
                    print(f"{f'{num_gates} gates':<34}" + "".join(f"{marks[result]:>8}" for result in results))
                print()


# ---- Plots ----
# Each code's color is theory_validation.py's code_color, so the two scripts' plots match

def plot_single(rows, experiment, path):
    # One panel per kind of state and their average: theory (lines) vs simulation (open markers) for every code
    column, label, _ = SINGLE_NOISE[experiment]
    theory = SINGLE_THEORY[experiment]
    plt = pyplot()
    codes = list(dict.fromkeys(row["code"] for row in rows))
    x_max = max(row[column] for row in rows)
    fine = [x_max * i / 200 for i in range(201)]

    fig, axes = plt.subplots(1, len(STATES) + 1, figsize=(17, 5.5), sharey=True)
    for ax, states in zip(axes, (*STATES, AVERAGE)):
        for name in codes:
            mine = [row for row in rows if row["code"] == name and row["states"] == states]
            formula, expected = theory_for(theory, name, states)
            ax.plot(fine, [expected(x) for x in fine], "-", color=MUTED, lw=1.5, alpha=0.6)
            ax.plot([row[column] for row in mine], [row["simulated"] for row in mine], MARKERS[list(CODES).index(name)],
                    color=code_color(name), ms=7, markerfacecolor="none", markeredgewidth=1.5,
                    label=name if states == AVERAGE else f"{name}  ({formula})")
        ax.set_title(f"{states}: theory (lines) vs simulation (markers)", color=INK)
        ax.set_xlabel(label, color=MUTED)
        ax.legend(frameon=False, fontsize=8, loc="upper left")
        style(ax)
    axes[0].set_ylabel("logical error rate", color=MUTED)
    axes[0].set_ylim(-0.02, 0.72)   # room for the legends above the data, which stops at 0.5
    fig.suptitle(f"{experiment.capitalize()} noise only, on three-qubit codes and no correction", color=INK)
    save_plot(fig, path)


def plot_wins(rows, readout, ratio, path):
    # One panel per code and kind of state: where the code beats no correction, for every p and number of gates. The
    # number in a winning cell is the code's error divided by no correction's
    plt = pyplot()
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import Patch

    mine = [row for row in rows if row["readout"] == readout and row["code"] != "no correction"]
    codes = list(dict.fromkeys(row["code"] for row in mine))
    all_states = list(dict.fromkeys(row["states"] for row in mine))
    p_values, gate_counts = sorted({row["p"] for row in mine}), sorted({row["gates"] for row in mine})
    lookup = {(row["code"], row["states"], row["gates"], row["p"]): row for row in mine}
    # From the code far ahead (-1) through a tie to no correction far ahead (1), as advantage() scores a cell
    cmap = LinearSegmentedColormap.from_list("wins", [WIN_COLOR, TIE_COLOR, LOSE_COLOR])

    fig, axes = plt.subplots(len(codes), len(all_states), figsize=(5.8 * len(all_states), 3.9 * len(codes) + 1),
                             squeeze=False, sharex=True, sharey=True)
    for row_of_axes, name in zip(axes, codes):
        for ax, states in zip(row_of_axes, all_states):
            # A grid of cells, a row for each number of gates and a column for each p, coloured by who wins
            cells = [[lookup[name, states, num_gates, p] for p in p_values] for num_gates in gate_counts]
            ax.pcolormesh([[advantage(cell) for cell in line] for line in cells], cmap=cmap, vmin=-1, vmax=1,
                          edgecolors="white", linewidth=2)
            for y, line in enumerate(cells):
                for x, cell in enumerate(line):
                    if cell["result"] == "wins" and cell["no_correction"] > 0:
                        text = f"{cell['simulated'] / cell['no_correction']:.2f}"
                        ax.text(x + 0.5, y + 0.5, text, ha="center", va="center", fontsize=7, color=INK)
            ax.set_title(f"{name}, {states}", color=INK, fontsize=10)
            ax.set_xticks([i + 0.5 for i in range(len(p_values))], [f"{p:g}" for p in p_values], fontsize=8)
            ax.set_yticks([i + 0.5 for i in range(len(gate_counts))], [str(num_gates) for num_gates in gate_counts],
                          fontsize=8)
            ax.tick_params(colors=MUTED, length=0)
            for side in ax.spines.values():
                side.set_visible(False)
    for ax in axes[-1]:
        ax.set_xlabel("depolarizing parameter p on each 1-qubit gate", color=MUTED)
    for row_of_axes in axes:
        row_of_axes[0].set_ylabel("id gates", color=MUTED)
    fig.suptitle(f"Where each code beats no correction: noise on every gate ({ratio:g}p on 2-qubit gates), "
                 f"measurement error {readout:g}", color=INK)
    # The colour scale as a legend, five steps of it
    levels = [(-1, "10x lower error"), (-0.5, "3x lower"), (0, "too close to call"), (0.5, "3x higher"),
              (1, "10x higher error")]
    fig.legend(handles=[Patch(color=cmap((level + 1) / 2), label=label) for level, label in levels], frameon=False,
               fontsize=9, loc="lower center", ncol=len(levels))
    save_plot(fig, path, rect=(0, 0.05, 1, 1))


def plot_lines(rows, readout, ratio, gate_counts, path):
    # Logical error vs p, the usual way to show where a code starts to help: one panel per number of gates and kind of
    # state, with no correction and each code. Failure rates of exactly 0 can't be drawn on a log axis, so they are gaps
    plt = pyplot()
    mine = [row for row in rows if row["readout"] == readout]
    codes = list(dict.fromkeys(row["code"] for row in mine))
    all_states = list(dict.fromkeys(row["states"] for row in mine))

    fig, axes = plt.subplots(len(all_states), len(gate_counts), squeeze=False, sharex=True, sharey=True,
                             figsize=(3.9 * len(gate_counts), 3.3 * len(all_states) + 0.8))
    for row_of_axes, states in zip(axes, all_states):
        for ax, num_gates in zip(row_of_axes, gate_counts):
            # One line for no correction and one for each code, over p
            for name in codes:
                line = sorted((row for row in mine
                               if row["code"] == name and row["states"] == states and row["gates"] == num_gates),
                              key=lambda row: row["p"])
                ax.plot([row["p"] for row in line], [row["simulated"] for row in line], "-o", color=code_color(name),
                        lw=2, ms=5, markeredgecolor="white", markeredgewidth=0.8, label=name)
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_title(f"{states}, {num_gates} gates", color=INK, fontsize=10)
            style(ax)
    for ax in axes[-1]:
        ax.set_xlabel("depolarizing parameter p", color=MUTED)
    for row_of_axes in axes:
        row_of_axes[0].set_ylabel("logical error rate", color=MUTED)
    handles, labels = axes[0][0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=9, loc="lower center", ncol=len(labels))
    fig.suptitle(f"Logical error with noise on every gate ({ratio:g}p on 2-qubit gates), measurement error {readout:g}",
                 color=INK)
    save_plot(fig, path, rect=(0, 0.04, 1, 1))


# ==== Start to finish =================================================================================================
# run_single() and run_both() each do parts 1, 2 and 3 in order

def run_single(experiment, values, codes, shots=20000, seed=3, csv_file=None, plot_file=None):
    # One kind of noise on its own, at every strength in values

    # 1. Every code at every strength
    failure_rates = simulate_single(experiment, values, codes, shots, seed)

    # 2. Next to what theory says
    rows = single_rows(experiment, failure_rates, codes, values, shots)

    # 3. The summary, the CSV file and the plot
    print_single_summary(rows, experiment)
    if csv_file:
        write_csv(csv_file, list(rows[0]), [list(row.values()) for row in rows])
    if plot_file:
        plot_single(rows, experiment, plot_file)


def run_both(p_values, readouts, gate_counts, codes, ratio=10, wired_like_fez=True, shots=100000, seed=3, csv_file=None,
             image_dir=None, line_plot_gates=()):
    # Both kinds of noise together, for every p, measurement error and number of gates. codes must include no
    # correction, which the others are compared with, and only the Toffoli codes fit: the if-block codes' ancillas
    # aren't in the wiring.
    # image_dir: gets one plot of where each code wins for each measurement error, and one of logical error vs p for the
    # numbers of gates in line_plot_gates
    wiring = FEZ_WIRING if wired_like_fez else None
    print_sizes(codes, wiring, seed)

    # 1. Every code at every number of gates, p and measurement error
    failure_rates, plain_circuits = simulate_both(p_values, readouts, gate_counts, codes, ratio, wiring, shots, seed)

    # 2. No correction next to its formula, and where each code beats it
    rows = both_rows(failure_rates, plain_circuits, p_values, readouts, codes, shots)

    # 3. The summary, the CSV file and the plots
    print_both_summary(rows, p_values, readouts, gate_counts, codes)
    if csv_file:
        write_csv(csv_file, list(rows[0]), [list(row.values()) for row in rows])
    if image_dir:
        for readout in readouts:
            plot_wins(rows, readout, ratio, os.path.join(image_dir, f"noise_sweep_both_wins_readout_{readout:g}.png"))
            if line_plot_gates:
                plot_lines(rows, readout, ratio, line_plot_gates,
                           os.path.join(image_dir, f"noise_sweep_both_lines_readout_{readout:g}.png"))


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    EXPERIMENTS_TO_RUN = ["depolarizing", "measurement", "both"]
    SEED = 3               # sets the transpiler and the simulator's randomness (same SEED = same results)

    # Depolarizing and measurement experiments
    SINGLE_VALUES = {      # the strengths of each kind of noise, up to where the result is a coin flip
        "depolarizing": [0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1],
        "measurement": [0, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5],
    }
    SINGLE_CODES = list(CODES)   # which runs to test (keys of theory_validation.py's CODES)
    SINGLE_SHOTS = 20000         # shots per starting state, for every strength and every run

    # Both together
    P_VALUES = [1e-5, 3e-5, 1e-4, 3e-4, 1e-3, 3e-3, 1e-2, 3e-2]   # depolarizing parameter on each 1-qubit gate
    READOUT_ERRORS = [0, 0.01]   # chance a measurement reads the wrong bit. Each gets its own plots
    GATE_COUNTS = [0, 20, 50, 100, 200, 500, 1000, 2000]          # numbers of id gates on every qubit
    TWO_QUBIT_RATIO = 10         # how many times noisier a 2-qubit gate is than a 1-qubit gate
    WIRED_LIKE_FEZ = True        # True = q_0 wired to q_1 and q_2 only (13 2-qubit gates), False = no SWAP needed (10)
    # Which runs to test. No correction is what the others are compared with, and only the Toffoli codes fit the wiring
    BOTH_CODES = ["no correction", "bit-flip, Toffoli", "phase-flip, Toffoli"]
    BOTH_SHOTS = 100000          # shots per starting state
    LINE_PLOT_GATES = [50, 200, 500, 2000]   # which numbers of gates get a panel in the logical error vs p plots

    for experiment_name in EXPERIMENTS_TO_RUN:
        if experiment_name == "both":
            run_both(P_VALUES, READOUT_ERRORS, GATE_COUNTS, BOTH_CODES, ratio=TWO_QUBIT_RATIO,
                     wired_like_fez=WIRED_LIKE_FEZ, shots=BOTH_SHOTS, seed=SEED,
                     csv_file=os.path.join(CSV_DIR, "noise_sweep_both.csv"), image_dir=IMAGE_DIR,
                     line_plot_gates=LINE_PLOT_GATES)
        else:
            run_single(experiment_name, SINGLE_VALUES[experiment_name], SINGLE_CODES, shots=SINGLE_SHOTS, seed=SEED,
                       csv_file=os.path.join(CSV_DIR, f"noise_sweep_{experiment_name}.csv"),
                       plot_file=os.path.join(IMAGE_DIR, f"noise_sweep_{experiment_name}.png"))
