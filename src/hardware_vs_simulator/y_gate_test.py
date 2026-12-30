# y_gate_test.py
# A circuit of Y gates on every Fez qubit. Runs the three ways of working out its error and compares them:
#   - simulator predicted (simulator_predicted.py): calculated exactly from the simulator's own noise model, no shots
#   - simulator measured (simulator_measured.py): actually running the circuit on the simulator
#   - calibration predicted (calibration_predicted.py): calculated exactly the same way, but with noise built from a
#     real ibm_fez calibration file
# Predicted vs measured on the simulator checks that the simulator does what its model says. Simulator vs calibration
# predicted shows how different the real machine should be today
#
# The file is in three parts, each under a banner: 1. running the experiment (the three files above), 2. working out the
# results (compare_three), 3. writing the results (printing, the CSV file and the plot). run(), at the bottom, does them
# in order.
import os
import statistics

from qiskit_ibm_runtime.fake_provider import FakeFez

from calibration_predicted import calibration_predicted, check_gate_channel
from noise_common import CSV_DIR, DEFAULT_CALIBRATION_FILE, FAIL_COLOR, IMAGE_DIR, ratio
from fez_common import ideal_result   # in src/noisy, which importing noise_common puts on the path
from output_tools import COLORS, INK, MUTED, pyplot, qubit_axis, save_plot, style, write_csv
from simulator_measured import simulator_measured
from simulator_predicted import simulator_predicted

# Simulator measured "agrees" with simulator predicted if it is within this many standard errors (shot noise) of it.
TOLERANCE_SIGMAS = 3


# ==== 1. Running the experiment =======================================================================================
# The Y gate circuit's error on every qubit, three ways: predicted from the simulator's noise model
# (simulator_predicted.py), measured by running it on the simulator (simulator_measured.py), and predicted from
# the real calibration file (calibration_predicted.py). Those three files do this part; run() calls them


# ==== 2. Working out the results ======================================================================================
# The three errors side by side, and whether the simulator's measured error agrees with its prediction

def agrees(measured, sigma, expected):
    # True if the measurement is within TOLERANCE_SIGMAS standard errors of the expected value, None if it couldn't
    # be measured
    if measured is None or sigma is None or expected is None:
        return None
    return bool(abs(measured - expected) <= TOLERANCE_SIGMAS * sigma)


def compare_three(qubits, predicted, measured, cal):
    # Each qubit's three errors side by side, {qubit: {...}}, and whether the error measured on the simulator agrees
    # with the simulator's prediction. measured: {qubit: (error, shot noise)}
    return {q: dict(sim_predicted=predicted[q], sim_measured=measured[q][0], shot_noise=measured[q][1],
                    agrees=agrees(measured[q][0], measured[q][1], predicted[q]), cal_predicted=cal[q])
            for q in qubits}


# ==== 3. Writing the results ==========================================================================================
# The printed summary, the CSV file and the plot

def print_setup(backend, calibration_file, num_gates, start_bit, shots):
    # What is compared, before the results
    print(f"Simulator: FakeFez, calibrated {backend.properties().last_update_date}")
    print(f"Real:      {os.path.basename(calibration_file)}\n")
    print(f"{num_gates} Y gates starting in |{start_bit}> on every qubit, {shots} shots")


def print_summary(results, channel_check):
    # How many qubits' measured errors agree with the prediction, each way's mean error, and how closely the
    # calibration noise is built the way Aer builds the simulator's (channel_check: the largest difference)
    checked = [result["agrees"] for result in results.values() if result["agrees"] is not None]
    mean = {key: statistics.mean(result[key] for result in results.values() if result[key] is not None)
            for key in ("sim_predicted", "sim_measured", "cal_predicted")}
    print(f"  simulator measured vs simulator predicted: {sum(checked)}/{len(checked)} agree within "
          f"{TOLERANCE_SIGMAS} standard errors")
    print(f"  mean error: simulator predicted {mean['sim_predicted']:.4f}, simulator measured "
          f"{mean['sim_measured']:.4f}, calibration predicted {mean['cal_predicted']:.4f}")
    print(f"  calibration noise built the same way as Aer's (largest difference on FakeFez's numbers: "
          f"{channel_check:.1e})\n")


def write_y_csv(qubits, results, num_gates, start_bit, shots, path):
    # One row per qubit: its error predicted by the simulator, measured on the simulator, and predicted from the
    # calibration file, with whether the simulator's two agree
    write_csv(path, ["qubit", "y_gates", "start_bit", "no_noise_result", "shots", "simulator_predicted_error",
                      "simulator_measured_error", "shot_noise", "measured_agrees_with_predicted",
                      "calibration_predicted_error", "calibration_over_simulator"],
               [[q, num_gates, start_bit, ideal_result(num_gates, start_bit), shots, results[q]["sim_predicted"],
                 results[q]["sim_measured"], results[q]["shot_noise"], results[q]["agrees"],
                 results[q]["cal_predicted"], ratio(results[q]["cal_predicted"], results[q]["sim_predicted"])]
                for q in qubits])


def plot_y_test(qubits, results, num_gates, start_bit, shots, path):
    # Top: simulator predicted vs measured, for every qubit (checks the simulator). Bottom: simulator predicted vs
    # calibration predicted (shows how the real machine differs). Log scale: the errors span a wide range
    plt = pyplot()
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(16, 9), sharex=True)
    # The simulator's prediction is in both, to compare the other two with
    predicted = [results[q]["sim_predicted"] for q in qubits]
    for ax in (top, bottom):
        ax.plot(qubits, predicted, "-", color=COLORS[0], lw=1.5, label="simulator predicted (from its model)")

    agreeing = [q for q in qubits if results[q]["agrees"]]
    disagreeing = [q for q in qubits if results[q]["agrees"] is False]
    # Agreeing points in dark gray, the rest as bigger red diamonds, so they stand out by shape as well as color
    for group, color, marker, size, label in ((agreeing, MUTED, "o", 4, "simulator measured (agrees)"),
                                           (disagreeing, FAIL_COLOR, "D", 7,
                                            f"simulator measured (off by > {TOLERANCE_SIGMAS}σ)")):
        if group:
            top.errorbar(group, [results[q]["sim_measured"] for q in group],
                         yerr=[results[q]["shot_noise"] for q in group], fmt=marker, color=color, ms=size,
                         mec="white", mew=0.6, elinewidth=0.8, label=f"{label} ({len(group)})", zorder=3)
    top.set_title(f"Simulator check: {num_gates} Y gates starting in |{start_bit}>, predicted vs measured "
                  f"({shots} shots, bars = ± shot noise)", color=INK, fontsize=10, loc="left")

    # The real machine's side: only the qubits the calibration file has numbers for
    cal = [q for q in qubits if results[q]["cal_predicted"] is not None]
    bottom.plot(cal, [results[q]["cal_predicted"] for q in cal], "o", color=COLORS[2], ms=4, mec="white", mew=0.6,
                label="calibration predicted (real machine today)")
    bottom.set_title("Real machine check: what the simulator predicts vs what today's calibration predicts",
                     color=INK, fontsize=10, loc="left")
    qubit_axis(bottom, qubits)
    for ax in (top, bottom):
        ax.set_yscale("log")
        ax.set_ylabel("error (chance of a wrong result)", color=MUTED)
        ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=3)
        style(ax)
    save_plot(fig, path)


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(qubits=None, num_gates=150, start_bit=0, shots=10000, seed=3, calibration_file=None, csv_file=None,
        plot_file=None):
    # The Y gate test on every qubit in qubits (None = all of Fez's): its error predicted by the simulator's model,
    # measured by running it on the simulator, and predicted from the real calibration file. Prints a summary, and
    # writes the CSV file and the plot if they are given
    backend = FakeFez()
    if qubits is None:
        qubits = list(range(backend.num_qubits))
    print_setup(backend, calibration_file, num_gates, start_bit, shots)

    # 1. Each qubit's error, three ways
    predicted = simulator_predicted(backend, qubits, num_gates, start_bit)
    measured = simulator_measured(backend, qubits, num_gates, start_bit, shots, seed)
    cal = calibration_predicted(calibration_file, qubits, num_gates, start_bit)

    # 2. The three side by side, and a check that the calibration noise is built the way Aer builds the simulator's
    results = compare_three(qubits, predicted, measured, cal)
    channel_check = check_gate_channel(backend, qubits)

    # 3. The summary, the CSV file and the plot
    print_summary(results, channel_check)
    if csv_file:
        write_y_csv(qubits, results, num_gates, start_bit, shots, csv_file)
    if plot_file:
        plot_y_test(qubits, results, num_gates, start_bit, shots, plot_file)


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    QUBITS = None              # list of Fez qubits to test, e.g. [0, 1, 2]; None tests all 156
    NUM_GATES = 1000           # how many Y gates in a row on each qubit
    START_BIT = 0              # start each qubit in |0> or |1>
    SHOTS = 10000              # shots per qubit
    SEED = 3                   # sets the simulator's randomness (same SEED = same results)
    # Real calibration file downloaded from IBM Quantum. The default is set in noise_common.py, for every script here
    CALIBRATION_FILE = DEFAULT_CALIBRATION_FILE
    # Output files; None skips any of them
    CSV_FILE = os.path.join(CSV_DIR, f"y_gate_test_{NUM_GATES}.csv")
    PLOT_FILE = os.path.join(IMAGE_DIR, f"y_gate_test_{NUM_GATES}.png")

    run(qubits=QUBITS, num_gates=NUM_GATES, start_bit=START_BIT, shots=SHOTS, seed=SEED,
        calibration_file=CALIBRATION_FILE, csv_file=CSV_FILE, plot_file=PLOT_FILE)
