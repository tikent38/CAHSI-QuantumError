# y_sweep_hardware.py
# Runs the bit-flip and phase-flip codes on real hardware at several numbers of Y gates (one job per code per
# gate count) and prints whether each code paid off compared with no correction, and how much bigger the code's
# transpiled circuit is (gates, two-qubit gates, depth)
#
# The file is in three parts, each under a banner: 1. running the experiment (run_sweep), 2. working out the results
# (summary_rows), 3. writing the results (print_summary). run(), at the bottom, does them in order.
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "noisy"))
sys.path.insert(0, os.path.join(HERE, "..", "output_tools"))
from bit_flip_toffoli import bit_flip_toffoli
from phase_flip_toffoli import phase_flip_toffoli
from hardware_common import CSV_DIR, IMAGE_DIR, get_backend, run_experiment
from output_tools import print_table_header, read_csv

# Every code the sweep can run: key used in file names and RUN_CODES, label printed, and the code. To add a code,
# add it here
CODES = {
    "bit_flip": ("bit-flip, Toffoli", bit_flip_toffoli),
    "phase_flip": ("phase-flip, Toffoli", phase_flip_toffoli),
}


# ==== 1. Running the experiment =======================================================================================
# One hardware run per code and number of Y gates (hardware_common.py's run_experiment), each saving its own
# CSV file

def run_sweep(gate_counts, run_codes, shots, backend_name, account, seed, layout, start_states,
              compare_with_simulator, skip_done):
    # Runs every code in run_codes at every number of Y gates in gate_counts, all starting on the same qubits
    # (layout), so only the number of Y gates changes. Each run saves its results in a CSV file of its own. Returns
    # the backend's name and every run's CSV file, [(Y gates, code, CSV file)]
    backend, _ = get_backend(backend_name, account)
    done = []
    for num_gates in gate_counts:
        for key in run_codes:
            code_name, code = CODES[key]
            csv_file, image_file = sweep_files(key, num_gates, start_states)
            if skip_done and os.path.exists(csv_file):
                print(f"\nSkipping {code_name} at {num_gates} Y gates, {csv_file} already exists")
            else:
                print(f"\n===== {code_name}: {num_gates} Y gates =====")
                run_experiment(code_name, code, num_gates=num_gates, shots=shots, backend_name=backend_name,
                               account=account, seed=seed, layout=layout, start_states=start_states,
                               compare_with_simulator=compare_with_simulator, csv_file=csv_file,
                               image_file=image_file)
            done.append((num_gates, code_name, csv_file))
    return backend.name, done


# ==== 2. Working out the results ======================================================================================
# Each run's failure rates (the machine's, averaged over the starting states) and circuit sizes, read back from
# its CSV file

def failure_rates(csv_file, code_name):
    # Failure rates on the real machine (not the simulator) from a CSV written by run_experiment(),
    # averaged over the starting states: (no correction, code)
    rows = [row for row in read_csv(csv_file) if row["source"] == row["backend"]]
    rate = {}
    for name in ("no correction", code_name):
        mine = [float(row["failure_rate"]) for row in rows if row["run"] == name]
        rate[name] = sum(mine) / len(mine)
    return rate["no correction"], rate[code_name]


def circuit_sizes(csv_file, code_name):
    # (gates, two-qubit gates, depth) of the transpiled no correction and code circuits from a CSV written by
    # run_experiment(); None for CSVs from before these were saved
    rows = read_csv(csv_file)
    if not rows[0].get("gates"):
        return None, None
    first = {name: next(row for row in rows if row["run"] == name) for name in ("no correction", code_name)}
    return tuple(tuple(int(first[name][column]) for column in ("gates", "two_qubit_gates", "depth"))
                 for name in ("no correction", code_name))


def summary_rows(done):
    # One summary row per run of the sweep, from its CSV file: (Y gates, code, no correction's failure rate, the code's,
    # no correction's circuit size, the code's). done: run_sweep's [(Y gates, code, CSV file)]
    return [(num_gates, code_name, *failure_rates(csv_file, code_name), *circuit_sizes(csv_file, code_name))
            for num_gates, code_name, csv_file in done]


# ==== 3. Writing the results ==========================================================================================
# Where each run's files go, and the printed summary

def sweep_files(key, num_gates, start_states):
    # Where one run's CSV and plot go: csvs/sweep/<code>/start_<states>/ and images/sweep/<code>/start_<states>/,
    # e.g. csvs/sweep/bit_flip/start_0/. Runs that start in |1> (or both) also get "_start1" (or "_start01") in their
    # file names, so they don't skip or overwrite the |0> ones
    states = "".join(map(str, start_states))
    name = f"{key}_sweep_{num_gates}_gates" + ("" if list(start_states) == [0] else f"_start{states}")
    return (os.path.join(CSV_DIR, "sweep", key, f"start_{states}", f"{name}.csv"),
            os.path.join(IMAGE_DIR, "sweep", key, f"start_{states}", f"{name}.png"))


def print_summary(backend_name, summary):
    # One line per run of the sweep: the failure rates with no correction and with the code, whether the code paid
    # off, and how much bigger its transpiled circuit is
    print(f"\nSummary on {backend_name} (failure rate = how often the result was not the exact answer):")
    print("Circuit sizes are the transpiled circuits, no correction -> with code")
    print_table_header(f"{'Y gates':>8}  {'code':<22}{'no correction':>15}{'with code':>12}  {'paid off?':<11}"
                       f"{'gates':>14}{'two-qubit':>11}{'depth':>14}")
    for num_gates, code_name, plain, coded, plain_size, code_size in summary:
        if plain_size:
            gates, two_qubit, depth = (f"{before} -> {after}" for before, after in zip(plain_size, code_size))
            sizes = f"{gates:>14}{two_qubit:>11}{depth:>14}"
        else:
            sizes = f"{'(not in this CSV)':>39}"
        print(f"{num_gates:>8}  {code_name:<22}{plain:>15.4f}{coded:>12.4f}  {'yes' if coded < plain else 'no':<11}"
              f"{sizes}")


# ==== Start to finish =================================================================================================
# run() does parts 1, 2 and 3 in order

def run(gate_counts, run_codes, shots, backend_name, account, seed, layout, start_states, compare_with_simulator,
        skip_done):
    # The whole sweep (see the settings below for what each argument does)

    # 1. Every code at every number of Y gates, each run saving its own CSV file. ran_on: the machine's name
    ran_on, done = run_sweep(gate_counts, run_codes, shots, backend_name, account, seed, layout, start_states,
                             compare_with_simulator, skip_done)

    # 2. Each run's failure rates and circuit sizes, from its CSV file
    summary = summary_rows(done)

    # 3. The summary
    print_summary(ran_on, summary)


if __name__ == "__main__":
    # ---- Settings: change these to run a different experiment ----
    GATE_COUNTS = [0, 200, 250]       # one job per code for each of these numbers of Y gates
    RUN_CODES = ["bit_flip", "phase_flip"]   # which codes to run (keys of CODES)
    SHOTS = 10000                     # shots per circuit (no correction and the code, for each starting state)
    BACKEND_NAME = "ibm_fez"          # a real machine, "least_busy" (shortest queue), or "fake_fez" to test locally
    ACCOUNT = None                    # only used if .env has no API key: a saved IBM account's name; None = default one
    SEED = 3                          # sets the transpiler's choices and the comparison simulator's randomness
    LAYOUT = None                     # starting qubits for q_0, q_1, q_2 of every code, e.g. [87, 88, 86];
                                      # None = fez_common.py's DEFAULT_DATA_QUBITS
    START_STATES = [0, 1]             # [0] starts every circuit in |0>, [1] in |1>, [0, 1] runs both (one circuit each)
    COMPARE_WITH_SIMULATOR = True     # also run the same circuits on a simulator using the machine's noise model
    SKIP_DONE = False                 # skip gate counts whose CSV already exists, so a stopped sweep can be restarted

    run(GATE_COUNTS, RUN_CODES, SHOTS, BACKEND_NAME, ACCOUNT, SEED, LAYOUT, START_STATES, COMPARE_WITH_SIMULATOR,
        SKIP_DONE)
