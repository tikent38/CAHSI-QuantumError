# bit_flip_code.py
# 3-qubit bit-flip code: protects one qubit from a single X (bit-flip) error.
# The noiseless version, for checking the code by hand: errors are placed on chosen qubits, and the correction is
# worked out from the measured syndrome afterwards instead of inside the circuit (see error_test.py).
# See notes/error_codes.md for the theory and syndrome table.
import os
import sys

from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister

# The steps are the same as in the noisy version, src/noisy/bit_flip_encoded.py, so they come from there: its
# encode and decode, and the parity check and syndrome table the codes share (src/noisy/code_parts.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "noisy"))
from bit_flip_encoded import decode, encode
from code_parts import SYNDROME_TO_QUBIT, check_one_qubit, copy_onto, measure_out, parity_check


def bit_flip_code(state_prep, error_qubits=None):
    # The bit-flip code protecting the 1-qubit state that state_prep makes, with an X error on each qubit in
    # error_qubits (e.g. [0]), then the syndrome measured and the qubit decoded and measured into "out"
    check_one_qubit(state_prep)

    data = QuantumRegister(3, "q")         # the 3 qubits that together hold the 1 qubit being protected
    anc = QuantumRegister(2, "a")
    syndrome = ClassicalRegister(2, "s")   # which qubit (if any) needs to be flipped back
    qc = QuantumCircuit(data, anc, syndrome)

    # 1. Prepare the state we want to protect on q_0
    copy_onto(qc, state_prep, data[0])

    # 2. Encode: a|0> + b|1>  ->  a|000> + b|111>
    encode(qc, data)
    qc.barrier()

    # Optional: apply X errors to the chosen qubits
    if error_qubits is not None:
        for qbit in error_qubits:
            qc.x(data[qbit])
        qc.barrier()

    # 3. Encode pairwise parities into the ancillas
    parity_check(qc, data, anc)
    qc.barrier()

    qc.measure(anc, syndrome)

    # 4. No correction gate in the circuit. The syndrome is only known after the circuit
    # runs, so print_correction() below reports which X gate would fix the error, and the
    # measured out bit gets fixed afterwards in Python (see error_test.py)

    # 5. Decode back to q_0 and measure it
    qc.barrier()
    decode(qc, data)
    measure_out(qc, data[0])

    return qc


def print_correction(syndrome, gate="X"):
    # syndrome is the measured "a_1 a_0" string, e.g. "01". gate is the gate that undoes the error: X here.
    # phase_flip_code.py uses this too, with Z: its syndrome points to a qubit the same way (SYNDROME_TO_QUBIT)
    qbit = SYNDROME_TO_QUBIT[syndrome]
    if qbit is None:
        print(f"  syndrome is {syndrome} so no correction is needed")
    else:
        print(f"  syndrome is {syndrome} so apply {gate} gate to qubit q{qbit} to correct error")
