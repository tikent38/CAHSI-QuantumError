# error_test.py
# Runs each noiseless code (bit_flip_code.py, phase_flip_code.py, shor_code.py) with no error and with an error on
# each qubit, and prints the circuit, the measured syndrome, and the correction it calls for.
# Choose which codes to test at the bottom of the file
#
# The file is in three parts, each under a banner: 1. running the experiment (run_code, run_shor), 2. working out the
# results (each run's syndromes and P(out=1)), 3. writing the results (printing). The tests at the bottom go through
# them in order for each case.
from qiskit import QuantumCircuit
from qiskit_aer import AerSimulator

from bit_flip_code import bit_flip_code
from bit_flip_code import print_correction as print_bit_flip_correction
from phase_flip_code import phase_flip_code
from phase_flip_code import print_correction as print_phase_flip_correction
from shor_code import shor_code
from shor_code import print_correction as print_shor_correction

SHOTS = 4000
simulator = AerSimulator()


# ==== 1. Running the experiment =======================================================================================
# Each code's circuit with errors placed by hand, run on a perfect simulator

def run_code(code, error_qubit=None):
    # A 3-qubit code's circuit with an error on error_qubit (None = no error), and the counts it gives on the simulator
    errors = None if error_qubit is None else [error_qubit]
    qc = code(QuantumCircuit(1), errors)
    return qc, simulator.run(qc, shots=SHOTS).result().get_counts()


def run_shor(x_errors=None, z_errors=None):
    # The Shor code's circuit with the given errors, and the counts it gives on the simulator
    qc = shor_code(QuantumCircuit(1), x_errors, z_errors)
    return qc, simulator.run(qc, shots=SHOTS).result().get_counts()


# ==== 2. Working out the results ======================================================================================
# The syndromes each run measured, and P(out=1) once the out bit is corrected

def correct_out_bit(counts):
    # None of the noiseless codes correct inside the circuit, so fix the results here. Every count key starts with the
    # out bit, then the syndrome that decides whether it needs fixing: "out s" for bit_flip_code and phase_flip_code,
    # "out p b2 b1 b0" for shor_code (p = the phase syndrome, then the three bit syndromes). After decoding, only
    # syndrome 01 changes the out bit: a flip on q_0 for the 3-qubit codes, a sign flip in block 0 for the Shor code.
    # (In the Shor code a bit flip on q_0, q_3 or q_6 only flips the sign of the result, which measuring out can't see)
    corrected = {}
    for key, count in counts.items():   # count: how many shots gave this key
        out, syndrome, *rest = key.split()
        if syndrome == "01":   # flip the out bit back
            out = "1" if out == "0" else "0"
        new_key = " ".join([out, syndrome, *rest])
        corrected[new_key] = corrected.get(new_key, 0) + count
    return corrected


def three_qubit_result(counts):
    # The syndromes a 3-qubit code measured, and P(out=1). Neither 3-qubit code corrects inside the circuit. After
    # decoding, both leave an error on q_0 as a flipped out bit, so the same fix works for both
    counts = correct_out_bit(counts)
    # Count keys look like "out s", e.g. "1 11" -> out=1, syndrome a_1 a_0 = 11
    syndromes = {key.split()[1] for key in counts}
    ones = sum(count for key, count in counts.items() if key.split()[0] == "1")
    return syndromes, ones / SHOTS


def shor_result(counts):
    # The syndromes the Shor code measured, and P(out=1), once its out bit is corrected
    counts = correct_out_bit(counts)
    # Count keys look like "out p b2 b1 b0", e.g. "0 11 00 00 00" -> out=0, phase syndrome a_7 a_6 = 11
    syndromes = {tuple(key.split()[1:]) for key in counts}
    ones = sum(count for key, count in counts.items() if key.split()[0] == "1")
    return syndromes, ones / SHOTS


# ==== 3. Writing the results ==========================================================================================
# Printing each case. The correction a syndrome calls for is printed by each code's own print_correction

def print_title(title):
    # A test's title between two lines of =
    print("=" * 60)
    print(f"  {title}   (input: |0>)")
    print("=" * 60)


def print_result(syndromes, p1):
    # The syndromes a run measured, and how often it read 1
    print(f"\n  {'syndrome (a_1 a_0):':20} {', '.join(sorted(syndromes))}")
    print(f"  {'P(out=1):':20} {p1:.3f}\n")


# ==== Start to finish =================================================================================================
# One test per code: each case goes through parts 1, 2 and 3 in turn

def test_three_qubit_code(title, code, error_gate, print_correction):
    # Runs a 3-qubit code with no error, then with an error_gate ("X" or "Z") error on q_0, q_1 and q_2 in turn, and
    # prints each one's circuit, its syndromes and P(out=1), and the correction each syndrome calls for
    print_title(title)
    for error in [None, 0, 1, 2]:
        label = "no error" if error is None else f"{error_gate} on q{error}"
        print(f"\n--- {label} ---\n")
        qc, counts = run_code(code, error)
        syndromes, p1 = three_qubit_result(counts)
        # Comment out the line below to stop the circuit diagram printing to the terminal.
        # fold=-1 keeps the whole circuit on one line instead of splitting it into pieces
        print(qc.draw(fold=-1))
        print_result(syndromes, p1)
        for syndrome in sorted(syndromes):
            print_correction(syndrome)


def test_bit_flip():
    # The bit-flip code with no error, then an X error on each qubit in turn
    test_three_qubit_code("BIT FLIP CODE", bit_flip_code, "X", print_bit_flip_correction)


def test_phase_flip():
    # The phase-flip code with no error, then a Z error on each qubit in turn
    test_three_qubit_code("PHASE FLIP CODE", phase_flip_code, "Z", print_phase_flip_correction)


def test_shor(show_diagrams=False):
    # The Shor code with no error, single X and Z errors, a Y error, and an X and a Z on different qubits.
    # show_diagrams=True also opens every circuit as a picture once all the cases have run
    print_title("SHOR CODE")
    # (label, x_errors, z_errors). X and Z on the same qubit is a Y error
    cases = [("no error", None, None)]
    cases += [(f"X on q{q}", [q], None) for q in (0, 4, 8)]
    cases += [(f"Z on q{q}", None, [q]) for q in (0, 4, 8)]
    cases += [("Y on q4", [4], [4]), ("X on q2 and Z on q7", [2], [7])]
    for label, x_errors, z_errors in cases:
        print(f"\n--- {label} ---\n")
        qc, counts = run_shor(x_errors, z_errors)
        syndromes, p1 = shor_result(counts)
        if show_diagrams:
            # Draw the circuit as a matplotlib figure; they all open together at the end
            fig = qc.draw(output="mpl", fold=-1)
            fig.suptitle(f"Shor code: {label}")
        print(f"\n  {'P(out=1):':20} {p1:.3f}\n")
        for p, b2, b1, b0 in sorted(syndromes):
            print_shor_correction([b0, b1, b2], p)
    if show_diagrams:
        import matplotlib.pyplot as plt
        plt.show()


if __name__ == "__main__":
    # ---- Settings: which codes to test ----
    CODES_TO_TEST = ["phase_flip"]   # any of "bit_flip", "phase_flip" and "shor", run in this order
    SHOW_DIAGRAMS = False            # Shor code only: True also opens every circuit as a picture at the end

    tests = {"bit_flip": test_bit_flip, "phase_flip": test_phase_flip,
             "shor": lambda: test_shor(show_diagrams=SHOW_DIAGRAMS)}
    for name in CODES_TO_TEST:
        tests[name]()
