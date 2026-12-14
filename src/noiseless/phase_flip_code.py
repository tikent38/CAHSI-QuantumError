# phase_flip_code.py
# 3-qubit phase-flip code: protects one qubit from a single Z (phase-flip) error.
# Encodes in the |+>/|-> basis, where a phase flip acts like a bit flip.
# The noiseless version, for checking the code by hand: errors are placed on chosen qubits, and the correction is
# worked out from the measured syndrome afterwards instead of inside the circuit (see error_test.py).
# See notes/error_codes.md for the theory and syndrome table.
import os
import sys

from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister

# The syndrome points to a qubit the same way as in the bit-flip code, so reuse its printing
from bit_flip_code import print_correction as print_bit_flip_correction

# The steps are the same as in the noisy version, src/noisy/phase_flip_encoded.py, so they come from there: its
# encode and decode, and the sign check the codes share (src/noisy/code_parts.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "noisy"))
from code_parts import check_one_qubit, copy_onto, measure_out, sign_check
from phase_flip_encoded import decode, encode


def phase_flip_code(state_prep, error_qubits=None):
    # The phase-flip code protecting the 1-qubit state that state_prep makes, with a Z error on each qubit in
    # error_qubits (e.g. [0]), then the syndrome measured and the qubit decoded and measured into "out"
    check_one_qubit(state_prep)

    data = QuantumRegister(3, "q")         # the 3 qubits that together hold the 1 qubit being protected
    anc = QuantumRegister(2, "a")
    syndrome = ClassicalRegister(2, "s")   # which qubit (if any) had its sign flipped
    qc = QuantumCircuit(data, anc, syndrome)

    # 1. Prepare the state we want to protect on q_0
    copy_onto(qc, state_prep, data[0])

    # 2. Encode: a|0> + b|1>  ->  a|000> + b|111>  ->  a|+++> + b|--->
    encode(qc, data)
    qc.barrier()

    # Optional: apply Z errors to the chosen qubits
    if error_qubits is not None:
        for qbit in error_qubits:
            qc.z(data[qbit])
        qc.barrier()

    # 3. Encode pairwise parities (in the +/- basis) into the ancillas:
    #    ancillas start in |+> and control CNOTs onto the data qubits, so each
    #    data qubit's phase kicks back onto the ancilla. H then turns |+>/|-> into 0/1
    sign_check(qc, data, anc)
    qc.barrier()

    qc.measure(anc, syndrome)

    # 4. Decode back to q_0 (undo the H gates, then the CNOTs) and measure it
    # No correction is done in the circuit. The H gates turn a phase flip back into
    # a bit flip, so just like the bit-flip code, a flip on q_1 or q_2 doesn't reach q_0
    # but a flip on q_0 (syndrome 01) flips the output. That gets fixed afterwards in
    # Python (see error_test.py)
    qc.barrier()
    decode(qc, data)
    measure_out(qc, data[0])

    return qc


def print_correction(syndrome):
    # syndrome is the measured "a_1 a_0" string, e.g. "01". It says which data qubit had its sign flipped the same way
    # the bit-flip code's says which one flipped (SYNDROME_TO_QUBIT in src/noisy/code_parts.py), and the gate that
    # undoes it is Z instead of X
    print_bit_flip_correction(syndrome, gate="Z")
