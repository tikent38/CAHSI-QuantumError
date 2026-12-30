# compare_fez.py
# Runs one 1-qubit test circuit on the Fez noise simulator with no correction and with each error-correction code,
# and prints how far each result is from the exact answer and how big each circuit is once it is on Fez.
# compare_backends.py runs the same experiment on any fake backend, and reuses everything here that doesn't depend on
# the backend: the test circuits, the codes, and the steps that transpile, run and print the circuits.
# Change the experiment in the settings block at the bottom of the file
#
# For the paper: the daily runs build the test circuit and the codes with this file's test_circuit and encode_all.
#
# The file is in three parts, each under a banner: 1. running the experiment (test_circuit, prepare, on_fez, run_all),
# 2. working out the results (run_errors), 3. writing the results (printing). compare(), at the bottom, does them in
# order.
import os
import random
import sys

from qiskit import QuantumCircuit, transpile
from qiskit.quantum_info import Statevector
from qiskit.transpiler import TranspilerError
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeFez

from bit_flip_encoded import bit_flip_encoded
from bit_flip_toffoli import bit_flip_toffoli
from fez_common import (DEFAULT_ANCILLA_QUBITS, DEFAULT_DATA_QUBITS, DEFAULT_SHOR_ANCILLA_QUBITS,
                        DEFAULT_SHOR_DATA_QUBITS, machine_gates, physical_qubits, prob_one,
                        working_coupling_map)
from phase_flip_encoded import phase_flip_encoded
from phase_flip_toffoli import phase_flip_toffoli
from shor_encoded import shor_encoded
from shor_toffoli import shor_toffoli

# The code for printing tables lives in src/output_tools
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "output_tools"))
from output_tools import print_table_header

ALL_GATES = ("x", "y", "z", "s", "t", "id")
XZ_GATES = ("x", "z")
REPEAT_GATES = ("x", "y", "z")

# Every error-correction code compare() can run, and the label printed for each. To add a code, add it here
CODES = {
    "bit-flip, if blocks": bit_flip_encoded,
    "bit-flip, Toffoli": bit_flip_toffoli,
    "phase-flip, if blocks": phase_flip_encoded,
    "phase-flip, Toffoli": phase_flip_toffoli,
    "Shor, if blocks": shor_encoded,
    "Shor, Toffoli": shor_toffoli,
}
# The codes compare() runs when it isn't told which. The Shor codes are left out: with 17 and 9 qubits they take most
# of the run time
DEFAULT_CODES = ("bit-flip, if blocks", "bit-flip, Toffoli", "phase-flip, if blocks", "phase-flip, Toffoli")


# ==== 1. Running the experiment =======================================================================================
# The test circuit, each code's version of it, every circuit placed on Fez's qubits, and running them on the
# Fez noise simulator. compare_backends.py and src/pay_off reuse these steps

# ---- The test circuit ----

def random_circuit(num_gates, seed, gates):
    # num_gates gates picked at random from gates. The same seed always gives the same circuit
    rng = random.Random(seed)
    qc = QuantumCircuit(1)
    for _ in range(num_gates):
        getattr(qc, rng.choice(gates))(0)
    return qc


def repeating_circuit(num_gates, gates):
    # Not random: the gates in order, over and over, until there are num_gates of them (e.g. X, Y, Z, X, Y, Z, ...)
    qc = QuantumCircuit(1)
    for i in range(num_gates):
        getattr(qc, gates[i % len(gates)])(0)
    return qc


# Each gate_set option: whether its gates are picked at random or repeat in order, and the gates. To add a gate set,
# add it here
GATE_SETS = {
    "all": ("random", ALL_GATES),
    "xz": ("random", XZ_GATES),   # every code applies X and Z without decoding, so the qubit stays protected
    "repeat": ("repeating", REPEAT_GATES),
    "x": ("repeating", ("x",)),
    "y": ("repeating", ("y",)),
    "z": ("repeating", ("z",)),
    # Only waiting: id does nothing, but each one gets the backend's noise
    "id": ("repeating", ("id",)),
}


def test_circuit(gate_set, num_gates, seed, mirror):
    # The circuit compare() runs, before any code is applied. The seed also sets the transpiler and simulator seeds,
    # so it matters even for the gate sets that aren't random
    kind, gates = GATE_SETS[gate_set]
    circuit = random_circuit(num_gates, seed, gates) if kind == "random" else repeating_circuit(num_gates, gates)
    if mirror:
        circuit = mirrored(circuit)
    check_no_h(circuit)
    return circuit


def mirrored(circuit):
    # The circuit followed by its inverse, so the exact answer is always 0
    return circuit.compose(circuit.inverse())


def check_no_h(circuit):
    # H has no protected version in any of the codes (all would have to decode around it),
    # so circuits passed to compare() must not contain any
    if "h" in circuit.count_ops():
        raise ValueError(f"circuit contains {circuit.count_ops()['h']} H gate(s); compare() only supports circuits "
                         "without H")


# ---- Each code's version of it ----

def encode_all(circuit, codes):
    # Each code's version of the circuit. A code that can't run this circuit raises ValueError (the Shor codes only
    # allow Pauli gates, so they can't run gate_set="all"); it is left out, and the reason kept to print
    encoded, skipped = {}, {}
    for name in codes:
        try:
            encoded[name] = CODES[name](circuit)
        except ValueError as err:
            skipped[name] = err
    return encoded, skipped


def prepare(circuit, codes):
    # What every run needs from the test circuit, before anything is put on a backend: the exact chance of reading 1,
    # straight from the state (no shots or noise), the circuit with no correction (measured: the codes add their own
    # measurement), and each code's version (see encode_all). compare_backends.py and src/pay_off use it too
    exact_p1 = Statevector(circuit).probabilities()[1]
    plain = circuit.copy()
    plain.measure_all()
    encoded, skipped = encode_all(circuit, codes)
    return exact_p1, plain, encoded, skipped


# ---- Placing the circuits on Fez's qubits ----

def code_layout(backend, data, ancillas, num_data, num_ancillas, code, label="Fez"):
    # One code's layout, data + ancillas, after checking it has the right number of qubits, uses each qubit once, and
    # only uses qubits the backend has. label is the backend's name in the error messages.
    # compare_backends.py can come up short of qubits on a small backend: the layout is None when there are no data
    # qubits for it, and only the data qubits when there are no ancillas (then only the Toffoli codes, which need no
    # ancillas, can run)
    if data is None:
        return None
    layout = list(data) + list(ancillas or ())
    if len(data) != num_data or (ancillas is not None and len(ancillas) != num_ancillas):
        raise ValueError(f"{code} codes need {num_data} data qubits and {num_ancillas} ancillas, "
                         f"got {len(data)} and {len(ancillas or ())}")
    if len(set(layout)) != len(layout):
        raise ValueError(f"{code} codes can only use each {label} qubit once, got {layout}")
    bad = [q for q in layout if not 0 <= q < backend.num_qubits]
    if bad:
        raise ValueError(f"{label} only has qubits 0-{backend.num_qubits - 1}, got {bad}")
    return layout


def set_layout(backend, data=DEFAULT_DATA_QUBITS, ancillas=DEFAULT_ANCILLA_QUBITS,
               shor_data=DEFAULT_SHOR_DATA_QUBITS, shor_ancillas=DEFAULT_SHOR_ANCILLA_QUBITS):
    # Pick by hand which of Fez's physical qubits each circuit qubit runs on (fez_common.py's DEFAULT_ qubits by
    # default). data = (Fez qubit for q_0, q_1, q_2), ancillas = (Fez qubit for a_0, a_1) of the bit-flip and
    # phase-flip codes. shor_data = (Fez qubit for q_0, ..., q_8), shor_ancillas = (Fez qubit for a_0, ..., a_7) of
    # the Shor codes. Every code puts its data qubits first and its ancillas after, so each layout is data + ancillas:
    # the Toffoli codes use only the data qubits.
    # The two layouts can share Fez qubits, since every code runs on its own
    return {"bit/phase-flip": code_layout(backend, data, ancillas, 3, 2, "bit-flip and phase-flip"),
            "Shor": code_layout(backend, shor_data, shor_ancillas, 9, 8, "Shor")}


def layout_for(name, layouts):
    # The layout a code starts on: the Shor codes have their own, and the bit-flip and phase-flip codes share one
    return layouts["Shor" if name.startswith("Shor") else "bit/phase-flip"]


def transpile_all(plain, encoded, layouts, options, label, spare_qubit, skipped=None):
    # The part of on_fez that compare_backends.py's on_backend shares: every code's circuit transpiled with options,
    # starting on its qubits in layouts, then the circuit with no correction once for each qubit a code ended up
    # measured on (on spare_qubit when there are no codes). label is the backend's name in the names of the runs.
    # skipped: when given, a code the transpiler can't put on the backend is moved into it with the reason, instead
    # of stopping the run.
    # Returns the circuits, {run: circuit}, and the no-correction run each code is compared with, {code: run}
    code_circuits = {}
    for name, qc in list(encoded.items()):
        try:
            code_circuits[name] = transpile(qc, initial_layout=layout_for(name, layouts)[:qc.num_qubits], **options)
        except TranspilerError as err:
            if skipped is None:
                raise
            reason = str(err).strip("'")   # Qiskit's error text comes with quotes around it
            skipped[name] = f"the transpiler can't put it on {label}: {reason}"
            del encoded[name]
    measured_on = {name: physical_qubits(qc)[1] for name, qc in code_circuits.items()}
    compared_with = {name: f"no correction ({label} {q})" for name, q in measured_on.items()}
    circuits = {f"no correction ({label} {q})": transpile(plain, initial_layout=[q], **options)
                for q in dict.fromkeys(measured_on.values()) or [spare_qubit]}
    circuits.update(code_circuits)
    return circuits, compared_with


def on_fez(plain, encoded, backend, layouts, seed):
    # Every circuit converted to Fez's gates (cz, rz, sx, x) and placed on Fez's qubits.
    # optimization_level=0 keeps every gate: otherwise the transpiler would merge the test gates into one or two.
    # Fez's gates and wiring are passed in directly, instead of the backend, so the wiring can leave out Fez's broken
    # connections (see working_coupling_map). Every code starts on the same Fez qubits (layouts), so differences
    # between the codes don't come from landing on better or worse qubits.
    # Routing moves a code's qubits around with SWAPs, so its result is often measured on a different Fez qubit than
    # the one q_0 started on. As in the hardware runs, no correction runs on the qubit each code is measured on, so both
    # are read out on the same physical qubit (with no codes, it runs on q_0's qubit).
    # Returns the circuits, {run: circuit}, and the no-correction run each code is compared with, {code: run}
    options = dict(optimization_level=0, routing_method="sabre", seed_transpiler=seed,
                   basis_gates=machine_gates(backend), coupling_map=working_coupling_map(backend))
    return transpile_all(plain, encoded, layouts, options, "Fez", layouts["bit/phase-flip"][0])


# ---- Running them ----

def run_all(plain, circuits, backend, shots, seed, label="Fez", **simulator_options):
    # [(name, counts)]: the test circuit on a perfect simulator, then every transpiled circuit on the backend's noise
    # simulator. label is the backend's name in the names of the runs. simulator_options go to the noise simulator:
    # with none, as here, Aer picks the simulation method itself, and compare_backends.py sets one
    runs = [("no noise", AerSimulator().run(plain, shots=shots).result().get_counts())]
    noisy_sim = AerSimulator.from_backend(backend, **simulator_options)
    for name, circuit in circuits.items():
        counts = noisy_sim.run(circuit, shots=shots, seed_simulator=seed).result().get_counts()
        runs.append((f"{label} noise, {name}", counts))
    return runs


# ==== 2. Working out the results ======================================================================================
# How far each run's result is from the exact answer

def run_errors(runs, shots, exact_p1):
    # Each run's error, {run: |P(1) - exact P(1)|}, from run_all's [(name, counts)]
    return {name: abs(prob_one(counts)[0] / shots - exact_p1) for name, counts in runs}


# ==== 3. Writing the results ==========================================================================================
# Printing what ran, each run's result, and each circuit's size on Fez. print_setup is this file's own:
# compare_backends.py puts its own together from the same three parts

def print_circuit(gate_set, num_gates, seed, mirror, shots, given=None):
    # The test circuit and the shots. given: the test circuit compare_backends.py's compare() was handed, if it wasn't
    # made from gate_set
    if given is not None:
        counts = ", ".join(f"{gate}:{count}" for gate, count in given.count_ops().items())
        print(f"Given circuit: {given.size()} gates ({counts})")
    else:
        kind, gates = GATE_SETS[gate_set]
        print(f"{kind.capitalize()} circuit: {num_gates} gates from {', '.join(gates)}  (seed {seed}"
              f"{', mirrored' if mirror else ''})")
    print(f"Shots per run: {shots}")


def print_qubits(layouts, label="Fez"):
    # The qubits each code starts on, or "none" for codes compare_backends.py found no qubits for
    small, shor = layouts["bit/phase-flip"], layouts["Shor"]
    print(f"{label + ' qubits:':<15}bit/phase-flip " + (f"data {small[:3]}, ancillas {small[3:]}" if small else "none"))
    print(" " * 15 + "Shor " + (f"data {shor[:9]}, ancillas {shor[9:]}" if shor else "none"))


def print_compared_with(compared_with, exact_p1, skipped):
    # The no-correction run each code is compared with, the exact answer, and the codes left out, with the reason
    print("Compared with:  " + ",  ".join(f"{name} -> {run}" for name, run in compared_with.items())
          + "  (no correction runs on the qubit each code is measured on)")
    print(f"Exact answer:  P(0) = {1 - exact_p1:.4f}   P(1) = {exact_p1:.4f}")
    for name, err in skipped.items():
        print(f"Skipped {name}: {err}")
    print()


def print_setup(gate_set, num_gates, seed, mirror, shots, layouts, exact_p1, skipped, compared_with):
    # Everything about a comparison before its results: the test circuit, the qubits each code runs on, and what the
    # results are compared with
    print_circuit(gate_set, num_gates, seed, mirror, shots)
    print_qubits(layouts)
    print_compared_with(compared_with, exact_p1, skipped)


def print_results(runs, shots, exact_p1):
    # Column widths grow to fit the longest run name
    run_width = max(28, max(len(name) for name, _ in runs) + 2)
    print(f"{'run':<{run_width}}{'0':>7}{'1':>7}{'P(1)':>10}{'off from exact':>17}")
    print("-" * (run_width + 41))
    for name, counts in runs:
        ones, zeros = prob_one(counts)
        p1 = ones / shots
        print(f"{name:<{run_width}}{zeros:>7}{ones:>7}{p1:>10.4f}{abs(p1 - exact_p1):>17.4f}")


def print_sizes(circuits, exact_p1, label="Fez"):
    # Each transpiled circuit's size: gates (barriers left out, measurements counted), two-qubit gates, depth, and how
    # many of each gate. label is the backend's name in the heading
    print(f"\nTranspiled circuits on {label}:")
    size_width = max(22, max(len(name) for name in circuits) + 2)
    print_table_header(f"  {'run':<{size_width}}{'gates':>8}{'2-qubit':>9}{'depth':>8}   gate counts")
    for name, circuit in circuits.items():
        counts = " ".join(f"{gate}:{count}" for gate, count in circuit.count_ops().items() if gate != "barrier")
        print(f"  {name:<{size_width}}{circuit.size():>8}{circuit.num_nonlocal_gates():>9}{circuit.depth():>8}"
              f"   {counts}")
    if 0.35 < exact_p1 < 0.65:
        print("\nNote: the exact answer is close to 50/50, and noise tends to push results toward 50/50,")
        print("so noise is hard to see here. Try another SEED or set MIRROR = True (exact answer is then always 0).")


# ==== Start to finish =================================================================================================
# compare() does parts 1, 2 and 3 in order

def compare(num_gates=1000, shots=1000, seed=None, gate_set="all", mirror=False, codes=DEFAULT_CODES,
            data_qubits=DEFAULT_DATA_QUBITS, ancilla_qubits=DEFAULT_ANCILLA_QUBITS,
            shor_data_qubits=DEFAULT_SHOR_DATA_QUBITS, shor_ancilla_qubits=DEFAULT_SHOR_ANCILLA_QUBITS, show=True):
    # gate_set: which test circuit (a key of GATE_SETS). codes: which codes to compare (keys of CODES).
    # data_qubits / ancilla_qubits: Fez qubits for the bit-flip and phase-flip codes' q_0-q_2 / a_0-a_1
    # shor_data_qubits / shor_ancilla_qubits: Fez qubits for the Shor codes' q_0-q_8 / a_0-a_7 (see set_layout)
    # show=False skips the printing. Returns each run's error, {run: |P(1) - exact P(1)|}, e.g. for
    # "Fez noise, no correction (Fez 86)" and "Fez noise, bit-flip, Toffoli", and the no-correction run each code is
    # compared with, e.g. {"bit-flip, Toffoli": "no correction (Fez 86)"}

    # 1. The test circuit and each code's version of it, placed on Fez's qubits and run on its noise simulator
    if seed is None:
        seed = random.randrange(10**6)
    exact_p1, plain, encoded, skipped = prepare(test_circuit(gate_set, num_gates, seed, mirror), codes)
    backend = FakeFez()
    layouts = set_layout(backend, data_qubits, ancilla_qubits, shor_data_qubits, shor_ancilla_qubits)
    circuits, compared_with = on_fez(plain, encoded, backend, layouts, seed)
    runs = run_all(plain, circuits, backend, shots, seed)

    # 2. Each run's error from the exact answer
    errors = run_errors(runs, shots, exact_p1)

    # 3. What ran, each run's result, and each circuit's size
    if show:
        print_setup(gate_set, num_gates, seed, mirror, shots, layouts, exact_p1, skipped, compared_with)
        print_results(runs, shots, exact_p1)
        print_sizes(circuits, exact_p1)
    return errors, compared_with


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    NUM_GATES = 100    # how many gates in the circuit
    SHOTS = 1000       # how many times each version of the circuit is run
    SEED = None        # a number (e.g. 3) gives the same circuit every time; None picks a new random one
    GATE_SET = "x"     # "all" = random X, Y, Z, S, T, id     "xz" = random X and Z     "repeat" = X, Y, Z in order,
                       # over and over     "x", "y", "z", "id" = only that gate (Z is done in software, so it adds no
                       # noise; id is only waiting)
    MIRROR = False     # True adds the circuit's inverse, so the exact answer is always 0
    # Which codes to compare (keys of CODES). Add "Shor, if blocks" and "Shor, Toffoli" to include the Shor codes,
    # which are much slower and only run Pauli gates (not GATE_SET = "all")
    CODES_TO_RUN = ["bit-flip, if blocks", "bit-flip, Toffoli", "phase-flip, if blocks", "phase-flip, Toffoli"]

    # Which Fez qubits to run on (see set_layout). The defaults are in fez_common.py
    DATA_QUBITS = DEFAULT_DATA_QUBITS                  # bit/phase-flip data q_0, q_1, q_2
    ANCILLA_QUBITS = DEFAULT_ANCILLA_QUBITS            # bit/phase-flip ancillas a_0, a_1 (if-block codes only)
    SHOR_DATA_QUBITS = DEFAULT_SHOR_DATA_QUBITS        # Shor data q_0, ..., q_8
    SHOR_ANCILLA_QUBITS = DEFAULT_SHOR_ANCILLA_QUBITS  # Shor ancilla a_0, ..., a_7 (only "Shor, if blocks" uses these)

    compare(num_gates=NUM_GATES, shots=SHOTS, seed=SEED, gate_set=GATE_SET, mirror=MIRROR, codes=CODES_TO_RUN,
            data_qubits=DATA_QUBITS, ancilla_qubits=ANCILLA_QUBITS,
            shor_data_qubits=SHOR_DATA_QUBITS, shor_ancilla_qubits=SHOR_ANCILLA_QUBITS)
