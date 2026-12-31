# probe_model.py
# The probe (research question 5): can a short, cheap run on the machine predict where a code breaks even, better than
# the calibration data simulator can?
#
# The probe runs the test circuit's gates on every qubit at once, with no code, read out two ways:
#   - "z": prepared and read out as usual, so it counts bit flips: what no correction suffers, and what the bit-flip
#     code corrects
#   - "x": with an H before and after, so it counts phase flips: what the phase-flip code corrects
# at a few lengths (PROBE_LENGTHS in mapping_panel_hardware.py). From the errors it fits, for each qubit and way, two
# numbers: a, the error with no gates (mostly readout), and r, the chance one gate flips the qubit (fit_rates).
#
# The model then gives each side's error after n gates:
#   - a qubit's chance of having flipped after n gates: p(n) = (1 - (1 - 2r)^n) / 2   (flips that cancel in pairs count)
#   - no correction on qubit q: e(n) = a_q + (1 - 2 a_q) p_q(n)
#   - a code whose three qubits hold the chain: it fails when 2 or 3 of them flipped,
#     F(n) = p1 p2 + p1 p3 + p2 p3 - 2 p1 p2 p3, and e(n) = c + (1 - 2c) F(n), where c is the code's fixed cost (its
#     encoding, decoding and readout), worked out from its own error at a short length (code_cost)
# and the break-even is where the code's error first drops below no correction's (break_even). Roughly, the code
# breaks even after (c - a) / r gates: no correction loses r a gate, and the code starts c - a behind.
#
# F(n) above takes the three qubits to flip independently. Written with biases instead (a qubit's bias is 1 - 2p, so
# b_i(n) = (1 - 2 r_i)^n), the chance that 2 or 3 of them flipped is exactly
#     F(n) = 1/2 - (b1 + b2 + b3 - b123) / 4
# whatever the flips do together (it is the majority vote's Fourier expansion), where b123 is the bias of the three
# qubits' parity: the average of the product of their +-1 readings. Flipping independently, b123 = b1 b2 b3, which
# gives the F(n) above; flips that come together (two qubits at once, from crosstalk say) leave b123 higher than that,
# and the code fails more often. The probe reads every qubit in the same shot, so its raw bits (probe_bits.npz) give
# b123 for any three qubits: triple_decays fits its per-gate decay, the one number past each qubit's own rate the code
# depends on, and passing it (triple_decay) counts the chain's flips together instead of independently.
#
# The probe drives every qubit at once, so each qubit's rates come with its neighbours driven too; no correction drives
# one qubit alone. The probe can also run on half the chip at a time (the heavy-hex wiring splits in two halves with no
# connection inside either), so that no qubit has a driven neighbour: those rates, passed as readout_fits, are the ones
# no correction gets, and the all-at-once rates stay with the code, whose chain qubits are driven side by side.
#
# For the paper: this is the method question 5 tests. It isn't run on its own: panel_analysis.py uses it to turn each
# run's probe into break-evens, and scores them against the machine's.
#
# Everything here is arithmetic on numbers; the circuits are built and run in mapping_panel_hardware.py (on the machine)
# and probe_check.py (on the calibration data simulator, to test the method before trusting it).
import numpy as np

BASES = ("z", "x")   # the two ways the probe is read out: "z" sees bit flips, "x" phase flips
# Each code's chain qubits are counted in this way: the bit-flip code corrects bit flips, the phase-flip code phase
# flips. No correction is always read out in "z"
CODE_BASIS = {"bit-flip, Toffoli": "z", "phase-flip, Toffoli": "x"}
# The numbers of gates the model's curves are compared at, to find where they cross
MODEL_GRID = np.arange(0, 1001)


# ---- From the probe's errors to a break-even ----

def flip_chance(r, n):
    # A qubit's chance of having flipped after n gates that each flip it with chance r (pairs of flips cancel)
    return (1 - (1 - 2 * r) ** np.asarray(n, dtype=float)) / 2


def fit_rates(errors):
    # a and r for one qubit and one way of reading it, from {number of gates: error} (the error averaged over the
    # starting states): a is the error with no gates (the smallest length, or 0 if 0 isn't there, and then r takes up
    # the rest), and r the per-gate flip chance that fits the longer lengths best (least squares on -log(1 - 2 x),
    # where x is the share of the error past a, which grows by -log(1 - 2r) a gate). Returns (a, r), r >= 0
    lengths = sorted(errors)
    a = errors[0] if 0 in errors else 0.0
    a = min(max(a, 0.0), 0.49)
    # At each length past 0, the share of the error the gates made, on a scale where it grows by the same amount a gate
    xs, ys = [], []
    for n in lengths:
        if n == 0:
            continue
        share = (errors[n] - a) / (1 - 2 * a)
        share = min(max(share, 0.0), 0.499)   # shot noise can put it just outside 0 to 0.5, where the log has no value
        xs.append(n)
        ys.append(-np.log(1 - 2 * share))
    if not xs:
        return a, 0.0
    xs, ys = np.array(xs, dtype=float), np.array(ys)
    slope = float(xs @ ys / (xs @ xs))   # the best line through 0, so no gates means no error past a
    return a, (1 - np.exp(-slope)) / 2


def code_failure(rates, n, triple_decay=None):
    # The chance that 2 or 3 of a code's chain qubits flipped after n gates, from each qubit's per-gate flip chance:
    # flipping independently, or, given triple_decay (the per-gate decay of their parity's bias, from triple_decays),
    # with the flips that come together counted too (see the top of the file)
    if triple_decay is None:
        p1, p2, p3 = (flip_chance(r, n) for r in rates)
        return p1 * p2 + p1 * p3 + p2 * p3 - 2 * p1 * p2 * p3
    n = np.asarray(n, dtype=float)
    return 0.5 - (sum((1 - 2 * r) ** n for r in rates) - triple_decay ** n) / 4


def bare_error(a, r, n):
    # No correction's error after n gates on a qubit with readout error a and per-gate flip chance r
    return a + (1 - 2 * a) * flip_chance(r, n)


def code_error(c, rates, n, triple_decay=None):
    # A code's error after n gates, with fixed cost c and its chain qubits' per-gate flip chances
    return c + (1 - 2 * c) * code_failure(rates, n, triple_decay)


def code_cost(measured, rates, n, triple_decay=None):
    # A code's fixed cost c from its measured error after n gates: what's left once the chain's share is taken out
    failure = float(code_failure(rates, n, triple_decay))
    return min(max((measured - failure) / (1 - 2 * failure), 0.0), 0.49)


def crossing(grid, gains):
    # Where gains (no correction's error minus the code's, at each number of gates in grid) first rise above 0, read off
    # the straight line between the numbers of gates either side: 0 if the code is lower from the start, None if it
    # isn't lower by the end of grid. (Past the crossing the gain can shrink again, as both errors head for 0.5)
    if gains[0] > 0:
        return 0.0
    for i in range(1, len(grid)):
        if gains[i] > 0:
            return float(grid[i - 1] + (grid[i] - grid[i - 1]) * -gains[i - 1] / (gains[i] - gains[i - 1]))
    return None


def break_even(a, r, c, rates, grid=MODEL_GRID, triple_decay=None):
    # Where the model says a code (fixed cost c, chain qubits' flip chances rates) first beats no correction on its
    # readout qubit (a, r): a number of gates, 0 if from the start, None if not by the end of grid
    return crossing(grid, bare_error(a, r, grid) - code_error(c, rates, grid, triple_decay))


def predict_break_even(fits, code, chain_qubits, readout_qubit, code_measured, code_length, grid=MODEL_GRID,
                       decays=None, readout_fits=None):
    # The probe's break-even for one code mapping: fits, {(qubit, basis): (a, r)} from fit_rates; chain_qubits, the
    # three qubits the code's chain ran on; readout_qubit, where it (and no correction beside it) is read out;
    # code_measured, the code's measured error after code_length gates (for its fixed cost). decays, from
    # triple_decays, counts the chain's flips together instead of independently. readout_fits, if given, is where no
    # correction's a and r come from instead of fits (the probe run on half the chip at a time, whose qubits' neighbours
    # sit idle, as no correction's do). Returns (break-even or None, c), or None if the probe missed one of the qubits
    # (or, with decays, the chain's parity)
    basis = CODE_BASIS[code]
    readout = fits if readout_fits is None else readout_fits
    if (readout_qubit, "z") not in readout or any((q, basis) not in fits for q in chain_qubits):
        return None
    triple_decay = None
    if decays is not None:
        triple_decay = decays.get((tuple(sorted(chain_qubits)), basis))
        if triple_decay is None:
            return None
    a, r = readout[readout_qubit, "z"]
    rates = [fits[q, basis][1] for q in chain_qubits]
    c = code_cost(code_measured, rates, code_length, triple_decay)
    return break_even(a, r, c, rates, grid, triple_decay), c


# ---- The probe's raw bits ----

def probe_signs(data, basis, num_gates):
    # Every shot of the probe circuits read this way (basis) at this length, as +1 where a qubit read what it should
    # have and -1 where it flipped: (starting states, shots, qubits), the qubits in data["qubits"]' order. data: the
    # probe's raw bits, np.load of probe_bits.npz (mapping_panel_hardware.py's save_probe_bits)
    pick = (data["basis"] == basis) & (data["num_gates"] == num_gates)
    ideal = np.rint(data["exact_p1"][pick]).astype(np.uint8)
    return 1 - 2 * (data["bits"][pick] != ideal[:, None, None]).astype(np.int8)


def fit_decay(biases):
    # A per-gate decay d from {number of gates: bias} (n > 0, the readout already divided out), the bias taken to fall
    # as d^n: least squares on -log(bias) through 0, as fit_rates does for one qubit's flips (a bias of 1 - 2x there)
    xs = np.array(sorted(biases), dtype=float)
    ys = np.array([-np.log(min(max(biases[n], 0.002), 1.0)) for n in sorted(biases)])
    return float(np.exp(-(xs @ ys) / (xs @ xs)))


def triple_decays(data, wanted, use_lengths=None):
    # For each (three qubits, basis) in wanted, the per-gate decay of their parity's bias (the top of the file), from
    # the probe's raw bits (data, as in probe_signs): at each length the average over both starting states of the
    # product of their +-1 readings, divided by its value with no gates (which takes out the readout, as fit_rates
    # does), fit with fit_decay. {(the three qubits sorted, basis): decay}; a set of qubits the probe missed, or a way
    # it didn't also read with no gates, is left out. use_lengths: the only lengths to use (None = every one it ran at)
    index = {int(q): i for i, q in enumerate(data["qubits"])}
    out = {}
    for basis in sorted({basis for _, basis in wanted}):
        lengths = sorted({int(n) for n in data["num_gates"][data["basis"] == basis]
                          if use_lengths is None or n in use_lengths})
        mine = [tuple(sorted(int(q) for q in triple)) for triple, b in wanted if b == basis]
        mine = sorted({triple for triple in mine if all(q in index for q in triple)})
        if 0 not in lengths or len(lengths) < 2 or not mine:
            continue
        columns = np.array([[index[q] for q in triple] for triple in mine])
        parity = {}   # each three's parity bias at each length, {length: one number for each three in mine}
        for n in lengths:
            signs = probe_signs(data, basis, n)
            parity[n] = np.prod(signs[:, :, columns], axis=-1).mean(axis=(0, 1))
        for k, triple in enumerate(mine):
            if parity[0][k] > 0:
                out[triple, basis] = fit_decay({n: parity[n][k] / parity[0][k] for n in lengths if n})
    return out
