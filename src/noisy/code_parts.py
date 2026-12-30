# code_parts.py
# The steps the error-correction codes are built from, written once and shared by the codes in this folder
# (bit_flip_encoded.py, bit_flip_toffoli.py, phase_flip_encoded.py, phase_flip_toffoli.py, shor_encoded.py,
# shor_toffoli.py) and by their noiseless versions in src/noiseless. Each code's own file still lists its steps in
# order; the pieces here are the ones that appear in more than one code:
#   SYNDROME_TO_QUBIT   which qubit a 2-bit syndrome points to
#   check_one_qubit     every code protects exactly one qubit
#   gates_of            the gates of the circuit a code protects
#   copy_onto           a 1-qubit circuit's gates, put on one qubit of a bigger circuit
#   parity_check        the bit-flip check: does each pair of neighbouring qubits agree?
#   sign_check          the phase-flip check: does each pair of neighbouring qubits have the same sign?
#   correct             undo the error a measured syndrome points to (what the if-block codes are named after)
#   measure_out         measure the protected qubit into the "out" register every script reads
# See notes/error_codes.md for the theory behind each step.
# For the paper: both codes it runs (bit_flip_toffoli.py and phase_flip_toffoli.py) are built from these
from qiskit import ClassicalRegister

# Which of 3 qubits a 2-bit syndrome "s_1 s_0" says has the error. The two checks compare q_0 with q_1 (s_0) and q_1
# with q_2 (s_1): only the first fails -> q_0, both fail -> q_1, only the second fails -> q_2, neither -> no error.
# The same table works for every 3-way check here: the bit-flip and phase-flip codes, each Shor block, and the Shor
# code's three blocks
SYNDROME_TO_QUBIT = {"00": None, "01": 0, "11": 1, "10": 2}


def check_one_qubit(circuit):
    # Every code here protects exactly one qubit, so the circuit it is handed must have exactly one
    if circuit.num_qubits != 1:
        raise ValueError(f"expected a 1-qubit circuit, got {circuit.num_qubits} qubits")


def gates_of(circuit):
    # The gates of the 1-qubit circuit a code protects, in order, leaving out barriers. A measurement stops the code
    # being built: the code measures the result itself (measure=True)
    for inst in circuit.data:
        gate = inst.operation
        if gate.name == "barrier":
            continue
        if gate.name == "measure":
            raise ValueError("leave measurements out of the circuit; use measure=True instead")
        yield gate


def copy_onto(qc, circuit, qubit):
    # Every gate of a 1-qubit circuit, put on qubit of qc. The noiseless codes prepare the state to protect this way
    for inst in circuit.data:
        qc.append(inst.operation, [qubit])


def parity_check(qc, qubits, ancillas):
    # The bit-flip check: CNOTs copy the parity of qubits 0 and 1 onto the first ancilla, and of qubits 1 and 2 onto
    # the second, so an ancilla ends in 1 if its two qubits differ. The ancillas start in |0>
    qc.cx(qubits[0], ancillas[0])
    qc.cx(qubits[1], ancillas[0])
    qc.cx(qubits[1], ancillas[1])
    qc.cx(qubits[2], ancillas[1])


def sign_check(qc, qubits, ancillas):
    # The phase-flip check (IBM Foundations of QEC, "Repetition codes"): whether qubits 0 and 1, and qubits 1 and 2,
    # have the same sign. The ancillas start in |+> and act as CNOT controls onto the qubits, so each qubit's sign
    # kicks back onto the ancilla (phase kickback), and H then turns |+>/|-> into 0/1. The same result as putting H on
    # the qubits around parity_check, with fewer gates
    qc.h(ancillas)
    qc.cx(ancillas[0], qubits[0])
    qc.cx(ancillas[0], qubits[1])
    qc.cx(ancillas[1], qubits[1])
    qc.cx(ancillas[1], qubits[2])
    qc.h(ancillas)


def correct(qc, syndrome, gate, qubits):
    # Undo the error a measured syndrome (a 2-bit classical register) points to: gate (qc.x for a bit flip, qc.z for a
    # sign flip) on the one of qubits that SYNDROME_TO_QUBIT names. It is a switch on the syndrome's value, decided
    # while the circuit runs: the "if blocks" in the if-block codes' names
    with qc.switch(syndrome) as case:
        for bits, i in SYNDROME_TO_QUBIT.items():
            if i is not None:
                with case(int(bits, 2)):
                    gate(qubits[i])


def measure_out(qc, qubit):
    # Measure the protected qubit into a new 1-bit register named "out", which every script reads the result from
    out = ClassicalRegister(1, "out")
    qc.add_register(out)
    qc.measure(qubit, out[0])
