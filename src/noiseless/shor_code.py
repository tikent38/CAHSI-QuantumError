# shor_code.py
# 9-qubit Shor code: protects one qubit from any single-qubit error (X, Z, or Y = both at once).
# It is the phase-flip code with each of its 3 qubits encoded again with the bit-flip code,
# giving 3 blocks of 3 qubits: q_0-q_2, q_3-q_5, q_6-q_8.
# Follows the course's steps: check each block for bit flips, then check for phase flips with the
# course's simplified Z error detection.
# The noiseless version, for checking the code by hand: errors are placed on chosen qubits, and the corrections are
# worked out from the measured syndromes afterwards instead of inside the circuit (see error_test.py)
import os
import sys

from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister

# The steps are the same as in the noisy version, src/noisy/shor_encoded.py, so they come from there: its encoding
# and decoding and its check between blocks, and the parity check and syndrome table the codes share
# (src/noisy/code_parts.py)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "noisy"))
from code_parts import SYNDROME_TO_QUBIT, check_one_qubit, copy_onto, measure_out, parity_check
from shor_encoded import BLOCKS, block_sign_check, decode, encode_block, encode_outer


def shor_code(state_prep, x_errors=None, z_errors=None):
    # The Shor code protecting the 1-qubit state that state_prep makes, with an X error on each qubit in x_errors and
    # a Z error on each qubit in z_errors, then the syndromes measured and the qubit decoded and measured into "out"
    check_one_qubit(state_prep)

    data = QuantumRegister(9, "q")   # the 9 qubits that together hold the 1 qubit being protected
    anc = QuantumRegister(8, "a")    # a_0-a_5: bit-flip checks (2 per block), a_6-a_7: phase-flip checks
    # one 2-bit bit-flip syndrome per block, and one 2-bit phase-flip syndrome
    bit_syndromes = [ClassicalRegister(2, f"b{block}") for block in range(3)]
    phase_syndrome = ClassicalRegister(2, "p")
    qc = QuantumCircuit(data, anc, *bit_syndromes, phase_syndrome)

    # 1. Prepare the state we want to protect on q_0
    copy_onto(qc, state_prep, data[0])

    # 2. Encode, outer code first: the phase-flip code on q_0, q_3, q_6
    #    a|0> + b|1>  ->  a|+++> + b|--->
    encode_outer(qc, data)
    qc.barrier()
    #    then the bit-flip code inside each block
    for first in BLOCKS:
        encode_block(qc, data, first)
    qc.barrier()

    # Optional: apply X and Z errors to the chosen qubits (X and Z on the same qubit is a Y error)
    if x_errors is not None or z_errors is not None:
        for qbit in x_errors or []:
            qc.x(data[qbit])
        for qbit in z_errors or []:
            qc.z(data[qbit])
        qc.barrier()

    # 3. Bit-flip check: the bit-flip code's pairwise parities, done separately in each block
    for block, first in enumerate(BLOCKS):
        a0, a1 = anc[2 * block], anc[2 * block + 1]
        parity_check(qc, data[first:first + 3], (a0, a1))
        qc.measure([a0, a1], bit_syndromes[block])
        qc.barrier()

    # 4. Phase-flip check, the course's simplified version
    block_sign_check(qc, data, [anc[6], anc[7]])
    qc.barrier()
    qc.measure([anc[6], anc[7]], phase_syndrome)
    qc.barrier()

    # 5. No correction gates in the circuit. The syndromes are only known after the circuit
    # runs, so print_correction() below reports which X and Z gates would fix the error, and the
    # measured out bit gets fixed afterwards in Python (see error_test.py)

    # 6. Decode back to q_0 (undo step 2 in reverse order) and measure it.
    qc.barrier()
    decode(qc, data)
    measure_out(qc, data[0])

    return qc


def print_correction(bit_syndromes, phase_syndrome):
    # bit_syndromes is the 3 measured bit-flip syndromes [b0, b1, b2], e.g. ["00", "11", "00"]
    # phase_syndrome is the measured "a_7 a_6" string, e.g. "01"
    # The same table (SYNDROME_TO_QUBIT in src/noisy/code_parts.py) says which qubit in a block a bit-flip syndrome
    # points to, and which block the phase-flip syndrome points to
    corrections = []
    for block, syndrome in enumerate(bit_syndromes):
        qbit = SYNDROME_TO_QUBIT[syndrome]
        if qbit is not None:
            corrections.append(f"X gate to qubit q{3 * block + qbit}")
    block = SYNDROME_TO_QUBIT[phase_syndrome]
    if block is not None:
        # Any qubit in the block works: a Z on any of them flips the sign of the whole block
        corrections.append(f"Z gate to any qubit in block {block} (q{3 * block}-q{3 * block + 2})")

    syndromes = f"bit syndromes (b2 b1 b0) {' '.join(reversed(bit_syndromes))}, phase syndrome {phase_syndrome}"
    if not corrections:
        print(f"  {syndromes} so no correction is needed")
    else:
        print(f"  {syndromes} so apply {' and '.join(corrections)} to correct error")
