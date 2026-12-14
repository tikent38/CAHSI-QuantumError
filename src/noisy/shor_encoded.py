# shor_encoded.py
# Turn any 1-qubit circuit into its 9-qubit Shor-code version:
# encode, apply the circuit's gates, measure the syndromes, and correct one X and one Z error.
# The Shor code is the phase-flip code with each of its 3 qubits encoded again with the bit-flip code,
# giving 3 blocks of 3 qubits: q_0-q_2, q_3-q_5, q_6-q_8.
# See notes/error_codes.md for the theory, and code_parts.py for the steps the codes share

from qiskit import QuantumCircuit, QuantumRegister, ClassicalRegister

from code_parts import check_one_qubit, correct, gates_of, measure_out, parity_check

# Gates that work directly on the encoded state, without decoding:
#   logical X = Z on all 9 qubits: ZZZ turns each block's |000> + |111> into |000> - |111>
#               (|111> picks up (-1)^3 = -1), which swaps the encoded |0> and |1>
#   logical Z = X on all 9 qubits: XXX leaves each block's |000> + |111> alone and multiplies
#               |000> - |111> by -1, so the encoded |1> gets (-1)^3 = -1 and the encoded |0> is unchanged
#   logical Y = both (Y = iXZ, the i is only a global phase)
# Only these Pauli gates are allowed. Other gates (H, S, T, ...) have no version that works on
# the encoded state, so part of the code would have to be decoded around them. While decoded,
# a single error can become a logical error that the correction at the end can't fix
LOGICAL_GATES = {"id", "x", "y", "z"}
LOGICAL_X_QUBITS = range(9)
LOGICAL_Z_QUBITS = range(9)

BLOCKS = (0, 3, 6) # first qubit of each block


def shor_encoded(circuit, measure=True):
    # Returns the Shor-code version of a 1-qubit circuit (no measurements in it, Pauli gates only).
    # measure=True also decodes and measures the result into the "out" register;
    # measure=False leaves the corrected state encoded
    check_one_qubit(circuit)

    data = QuantumRegister(9, "q")   # the 9 qubits that together hold the 1 qubit being protected
    anc = QuantumRegister(8, "a")    # a_0-a_5: bit-flip checks (2 per block), a_6-a_7: phase-flip checks
    # one 2-bit bit-flip syndrome per block, and one 2-bit phase-flip syndrome
    bit_syndromes = [ClassicalRegister(2, f"b{block}") for block in range(3)]
    phase_syndrome = ClassicalRegister(2, "p")
    qc = QuantumCircuit(data, anc, *bit_syndromes, phase_syndrome)

    # 1. Create the encoded |0>. All qubits start at |0>, so this is the encoded |0> (a=1, b=0);
    #    the gates in step 2 are what set a and b
    encode(qc, data)
    qc.barrier()

    # 2. Apply every gate from the passed in circuit to the encoded qubit
    apply_gates(qc, data, circuit)
    qc.barrier()

    # 3. Bit-flip check: measure the pairwise parities inside each block, the same as bit_flip_encoded
    for block, first in enumerate(BLOCKS):
        a0, a1 = anc[2 * block], anc[2 * block + 1]
        parity_check(qc, data[first:first + 3], (a0, a1))
        qc.measure([a0, a1], bit_syndromes[block])

    # 4. Flip back the qubit each block's syndrome points to
    # 1 = 01 -> first qubit flipped,  3 = 11 -> middle qubit flipped,  2 = 10 -> last qubit flipped,
    # 0 = 00 -> no correction
    for block, first in enumerate(BLOCKS):
        correct(qc, bit_syndromes[block], qc.x, data[first:first + 3])

    # 5. Phase-flip check, the course's simplified version (the same as noiseless/shor_code.py):
    #    compare the signs of neighbouring blocks
    block_sign_check(qc, data, [anc[6], anc[7]])
    qc.measure([anc[6], anc[7]], phase_syndrome)

    # 6. Fix the sign of the block the phase syndrome points to. A Z on any one qubit of a block
    #    flips the sign of the whole block, so use the block's first qubit
    # 1 = 01 -> block 0,  3 = 11 -> block 1,  2 = 10 -> block 2,  0 = 00 -> no correction
    correct(qc, phase_syndrome, qc.z, [data[first] for first in BLOCKS])

    # 7. (optional) Decode back to q_0 and measure it
    if measure:
        qc.barrier()
        decode(qc, data)
        measure_out(qc, data[0])

    return qc


def apply_gates(qc, data, circuit):
    # Step 2: every gate from circuit (a 1-qubit circuit with no measurements, Pauli gates only), applied to the
    # encoded qubit on data as its logical version (see LOGICAL_GATES above). shor_toffoli.py uses this too, so the
    # two versions of the code only differ in how they correct
    for gate in gates_of(circuit):
        if gate.name not in LOGICAL_GATES:
            raise ValueError(f"the Shor code only supports Pauli gates ({', '.join(sorted(LOGICAL_GATES))}), "
                             f"got '{gate.name}' (see LOGICAL_GATES in shor_encoded.py)")

        if gate.name == "id":
            for q in data:
                qc.id(q)
        if gate.name in ("x", "y"):
            for q in LOGICAL_X_QUBITS:
                qc.z(data[q])
        if gate.name in ("z", "y"):
            for q in LOGICAL_Z_QUBITS:
                qc.x(data[q])


def block_sign_check(qc, data, ancillas):
    # The phase-flip check between blocks, the course's simplified version: whether blocks 0 and 1, and blocks 1 and
    # 2, have the same sign. The first ancilla controls a CNOT onto all 6 qubits of blocks 0 and 1, the second onto
    # all 6 of blocks 1 and 2, so each block's sign kicks back onto them (see sign_check in code_parts.py)
    qc.h(ancillas)
    for q in range(0, 6):
        qc.cx(ancillas[0], data[q])
    for q in range(3, 9):
        qc.cx(ancillas[1], data[q])
    qc.h(ancillas)


def encode(qc, data):
    # Outer code first, then the bit-flip code inside each block
    encode_outer(qc, data)
    for first in BLOCKS:
        encode_block(qc, data, first)


def decode(qc, data):
    # Undo encode in reverse order:  encoded state  ->  a|0> + b|1> on q_0
    for first in BLOCKS:
        decode_block(qc, data, first)
    decode_outer(qc, data)


def encode_outer(qc, data):
    # The outer code: the phase-flip code on q_0, q_3, q_6:  a|0> + b|1>  ->  a|+++> + b|--->
    qc.cx(data[0], data[3])
    qc.cx(data[0], data[6])
    qc.h([data[first] for first in BLOCKS])


def decode_outer(qc, data):
    # Undo encode_outer
    qc.h([data[first] for first in BLOCKS])
    qc.cx(data[0], data[6])
    qc.cx(data[0], data[3])


def encode_block(qc, data, first):
    # Bit-flip code inside one block:  |+> -> |000> + |111>,  |-> -> |000> - |111>
    qc.cx(data[first], data[first + 1])
    qc.cx(data[first], data[first + 2])


def decode_block(qc, data, first):
    # Undo encode_block
    qc.cx(data[first], data[first + 2])
    qc.cx(data[first], data[first + 1])
