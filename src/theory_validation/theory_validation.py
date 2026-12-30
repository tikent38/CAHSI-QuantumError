# theory_validation.py
# Theoretical validation: run the three-qubit codes with X or Z errors of a chosen probability p, and compare the
# logical error rate with what theory says. Writes every result to a CSV file and plots theory vs simulation.
#
# What is tested, and what theory says (each qubit has the error with probability p):
#   no correction, X or Z error:          wrong if the one qubit has it            P = p
#   bit-flip code, X errors:              wrong if 2 or 3 of the 3 qubits do       P_L = 3p^2(1 - p) + p^3 = 3p^2 - 2p^3
#   phase-flip code, Z errors:            the same, in the |+>, |-> basis          P_L = 3p^2 - 2p^3
#   bit-flip code, Z errors (not fixed):  any odd number of Z's is a logical Z     P = 3p(1 - p)^2 + p^3
#   phase-flip code, X errors (not fixed): any odd number of X's is a logical Z    P = 3p(1 - p)^2 + p^3
#
# Which states: an error only shows up in the result if it changes the state being measured.
#   X errors flip |0> and |1>, so those runs start in |0> or |1> and measure normally.
#   Z errors don't change |0> or |1> (only their sign), so the no-correction and bit-flip-code runs
#   with Z errors start in |+> or |-> (H after preparing |0> or |1>) and put H before the measurement.
#   The phase-flip code already stores |0> as |+++>, so Z errors flip it and it uses |0> and |1>.
#   The same reasoning gives |+> and |-> for the phase-flip code with X errors.
# Every run is done for both starting states, and the failure rate is over both together (their average).
#
# For the paper: already run. It shows the codes do what theory says, so when a code does badly on a machine, the
# circuits aren't the reason.
#
# The file is in three parts, each under a banner: 1. running the experiment (simulate), 2. working out the results
# (result_rows), 3. writing the results (printing, the CSV file and the plot). run(), at the bottom, does them in order.
import os
import random
import sys

from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator
from qiskit_aer.noise import NoiseModel, pauli_error

# The circuits and helpers live in src/noisy, and the code for printing, CSV files and plots in src/output_tools
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "noisy"))
sys.path.insert(0, os.path.join(HERE, "..", "output_tools"))
from bit_flip_encoded import bit_flip_encoded
from bit_flip_toffoli import bit_flip_toffoli
from fez_common import prob_one
from output_tools import COLORS, INK, MUTED, print_table_header, pyplot, save_plot, style, write_csv
from phase_flip_encoded import phase_flip_encoded
from phase_flip_toffoli import phase_flip_toffoli

# Output folders next to this file, so the results land in the same place from any working directory
CSV_DIR = os.path.join(HERE, "csvs")
IMAGE_DIR = os.path.join(HERE, "images")

# Every run that can be tested: the code (None for no correction) and the error it corrects. A code's color in the
# plots follows its place here (see code_color). To add a code, add it here
CODES = {
    "no correction": (None, None),
    "bit-flip, Toffoli": (bit_flip_toffoli, "X"),
    "phase-flip, Toffoli": (phase_flip_toffoli, "Z"),
    "bit-flip, if blocks": (bit_flip_encoded, "X"),
    "phase-flip, if blocks": (phase_flip_encoded, "Z"),
}
DEFAULT_CODES = ("no correction", "bit-flip, Toffoli", "phase-flip, Toffoli")   # run() runs these unless told otherwise


# ==== 1. Running the experiment =======================================================================================
# Each code's circuits from both starting states, an X or Z error of chance p on every qubit, and running them

def which_case(name, error_type):
    # Which formula applies (see FORMULAS, in part 2), and whether the run starts in |+>/|-> (True) or |0>/|1> (False)
    corrects = CODES[name][1]
    if corrects is None:
        return "unprotected", error_type == "Z"
    if corrects == error_type:
        return "corrected", False
    return "not corrected", True


def logical_circuit(bit, plus_minus):
    # Prepare |bit> (or |+>/|-> if plus_minus), then one id gate: the place where the injected error happens.
    # With plus_minus, H at the end turns |+>/|-> back into 0/1 for the measurement
    qc = QuantumCircuit(1)
    if bit:
        qc.x(0)
    if plus_minus:
        qc.h(0)
    qc.id(0)
    if plus_minus:
        qc.h(0)
    return qc


def build_circuits(name, plus_minus):
    # circuits[bit]: the run for this code, starting in state number bit
    circuits = {}
    for bit in (0, 1):
        qc = logical_circuit(bit, plus_minus)
        if name == "no correction":
            qc.measure_all()
        else:
            qc = CODES[name][0](qc)
        circuits[bit] = qc
    return circuits


def error_noise(error_type, p):
    # An X or Z error with probability p on every id gate, on every qubit. Nothing else is noisy
    noise = NoiseModel(basis_gates=["id"])
    if p > 0:
        noise.add_all_qubit_quantum_error(pauli_error([(error_type, p), ("I", 1 - p)]), "id")
    return noise


def failure_rate(sim, circuits, shots, rng):
    # Fraction of shots where the measured result was wrong
    wrong = 0
    for bit, circuit in circuits.items():
        counts = sim.run(circuit, shots=shots, seed_simulator=rng.randrange(2**31)).result().get_counts()
        ones, zeros = prob_one(counts)
        wrong += zeros if bit else ones
    return wrong / (shots * len(circuits))


def simulate(p_values, codes, error_types, shots, seed):
    # Every code with each error type at every p: {(code, error type, p): failure rate over both starting states}
    rng = random.Random(seed)
    failure_rates = {}
    for error_type in error_types:
        sims = {p: AerSimulator(noise_model=error_noise(error_type, p)) for p in p_values}
        for name in codes:
            _, plus_minus = which_case(name, error_type)
            circuits = build_circuits(name, plus_minus)
            for p in p_values:
                failure_rates[name, error_type, p] = failure_rate(sims[p], circuits, shots, rng)
            print(f"done: {name}, {error_type} errors", flush=True)
    return failure_rates


# ==== 2. Working out the results ======================================================================================
# What theory says for each run, next to what the simulation gave

# Each kind of run: the formula as printed, and the formula itself
FORMULAS = {
    "unprotected": ("p", lambda p: p),
    "corrected": ("3p^2 - 2p^3", lambda p: 3 * p**2 - 2 * p**3),
    "not corrected": ("3p(1-p)^2 + p^3", lambda p: 3 * p * (1 - p) ** 2 + p**3),
}


def result_rows(failure_rates, shots):
    # One row per code, error type and p: the simulated logical error rate next to what theory says (FORMULAS), and
    # how far apart they are
    rows = []
    for (name, error_type, p), simulated in failure_rates.items():
        kind, plus_minus = which_case(name, error_type)
        formula, theory = FORMULAS[kind]
        expected = theory(p)
        total = 2 * shots
        rows.append({
            "code": name,
            "error": error_type,
            "case": kind,
            "states": "|+>,|->" if plus_minus else "|0>,|1>",
            "p": p,
            "shots": total,
            "failures": round(simulated * total),
            "simulated": round(simulated, 6),
            "theory": round(expected, 6),
            "formula": formula,
            "difference": round(simulated - expected, 6),
        })
    return rows


# ==== 3. Writing the results ==========================================================================================
# The printed summary and the plot of theory against simulation (run() writes the CSV file itself)

def print_summary(rows, codes, error_types):
    # The largest gap between simulation and theory for each code and error
    print()
    print_table_header(f"{'code':<24}{'error':>6}{'formula':>18}{'largest |difference|':>22}")
    for name in codes:
        for error_type in error_types:
            mine = [row for row in rows if row["code"] == name and row["error"] == error_type]
            worst = max(mine, key=lambda row: abs(row["difference"]))
            print(f"{name:<24}{error_type:>6}{mine[0]['formula']:>18}{abs(worst['difference']):>22.4f}")


def code_color(name):
    # A code's color follows its place in CODES, in this file's plot and in noise_sweep.py's
    return COLORS[list(CODES).index(name) % len(COLORS)]


def draw_derivation(ax):
    # Where the three formulas come from, written onto ax (which is left without axes)
    ax.axis("off")
    lines = [
        ("No correction:", r"one qubit, wrong if it has the error, so  $P = p$"),
        ("Code fixes this error\n(bit-flip + X, phase-flip + Z):",
         r"majority vote fixes 1 error but not 2 or 3:  "
         r"$P_L = \binom{3}{2}p^2(1-p) + \binom{3}{3}p^3 = 3p^2 - 2p^3$"),
        ("", r"it helps when $P_L < p$:  $p - 3p^2 + 2p^3 = p(1-p)(1-2p) > 0$,  so for every $0 < p < 1/2$"),
        ("Code can't see this error\n(bit-flip + Z, phase-flip + X):",
         r"each error flips the whole encoded qubit's sign "
         r"(e.g. Z: $|000\rangle + |111\rangle \to |000\rangle - |111\rangle$) and two cancel,"),
        ("", r"so it is wrong after an odd number:  $P = \binom{3}{1}p(1-p)^2 + \binom{3}{3}p^3 = 3p(1-p)^2 + p^3$"
             r"  (worse than $p$ for $0 < p < 1/2$)"),
    ]
    y = 0.97
    for label, body in lines:
        ax.text(0, y, label, color=INK, fontsize=10, weight="bold", va="top", transform=ax.transAxes)
        ax.text(0.2, y, body, color=MUTED, fontsize=10.5, va="top", transform=ax.transAxes)
        y -= 0.15 if label == "" or "\n" not in label else 0.13


def plot(rows, path):
    # One panel per error type: theory (lines) vs simulation (dots) for every code,
    # with a short derivation of the formulas underneath
    plt = pyplot()
    error_types = list(dict.fromkeys(row["error"] for row in rows))
    codes = list(dict.fromkeys(row["code"] for row in rows))
    colors = {name: code_color(name) for name in codes}
    p_max = max(row["p"] for row in rows)
    fine = [p_max * i / 200 for i in range(201)]   # enough points for the theory lines to look smooth

    # The panels side by side, with the derivation across the whole width under them
    fig = plt.figure(figsize=(max(12, 6 * len(error_types)), 9))
    layout = fig.add_gridspec(2, len(error_types), height_ratios=[3, 1.5])
    axes = [fig.add_subplot(layout[0, i]) for i in range(len(error_types))]
    for ax, error_type in zip(axes, error_types):
        for name in codes:
            mine = [row for row in rows if row["code"] == name and row["error"] == error_type]
            if not mine:
                continue
            theory = FORMULAS[mine[0]["case"]][1]
            label = f"{name}  ({mine[0]['formula']})"
            ax.plot(fine, [theory(p) for p in fine], "-", color=colors[name], lw=2, alpha=0.55)
            ax.plot([row["p"] for row in mine], [row["simulated"] for row in mine], "o", color=colors[name], ms=6,
                    markeredgecolor="white", markeredgewidth=1, label=label)

        ax.set_title(f"{error_type} errors: theory (lines) vs simulation (dots)", color=INK)
        ax.set_ylabel("logical error rate", color=MUTED)
        ax.set_xlabel(f"{error_type}-error probability p on each qubit", color=MUTED)
        ax.legend(frameon=False, fontsize=9, loc="upper left")
        style(ax)
    draw_derivation(fig.add_subplot(layout[1, :]))
    save_plot(fig, path)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(p_values, codes=DEFAULT_CODES, error_types=("X", "Z"), shots=10000, seed=3, csv_file="theory_validation.csv",
        plot_file=None):
    # Simulates every code in codes with each error type at every p in p_values, compares it with theory, and writes
    # the CSV file and (if given) the plot

    # 1. Every code with each error type at every p
    failure_rates = simulate(p_values, codes, error_types, shots, seed)

    # 2. Next to what theory says
    rows = result_rows(failure_rates, shots)

    # 3. The CSV file, the summary and the plot
    write_csv(csv_file, list(rows[0]), [list(row.values()) for row in rows])
    print_summary(rows, codes, error_types)
    if plot_file:
        plot(rows, plot_file)


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    P_VALUES = [0, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5]   # error probability per qubit
    ERROR_TYPES = ("X", "Z")   # which error types to inject
    # Which runs to test (keys of CODES); add "bit-flip, if blocks" or "phase-flip, if blocks" for the if-block codes
    CODES_TO_RUN = ["no correction", "bit-flip, Toffoli", "phase-flip, Toffoli"]
    SHOTS = 10000         # shots per starting state, for every p and every run
    SEED = 3              # sets the simulator's randomness (same SEED = same results)
    CSV_FILE = os.path.join(CSV_DIR, "theory_validation.csv")     # where to write the results (csvs/)
    PLOT_FILE = os.path.join(IMAGE_DIR, "theory_validation.png")  # where to save the plot (images/); None skips it

    run(P_VALUES, codes=CODES_TO_RUN, error_types=ERROR_TYPES, shots=SHOTS, seed=SEED, csv_file=CSV_FILE,
        plot_file=PLOT_FILE)
