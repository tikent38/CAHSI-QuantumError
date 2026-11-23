import warnings

# Silence Qiskit transpiler UserWarnings and general warnings
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=DeprecationWarning)

import csv
import os
from qiskit_aer import AerSimulator
from qiskit_ibm_runtime.fake_provider import FakeFez
# Import Tim's compare_fez
import compare_fez

MIRROR = False

def run_configuration(gate_set, codes_to_run, num_gates, shots, seed, backend, ideal_sim, layouts):
    base_qc = compare_fez.test_circuit(
        gate_set=gate_set, num_gates=num_gates, seed=seed, mirror=MIRROR
    )

    plain = base_qc.copy()
    plain.measure_all()

    encoded = {code: compare_fez.CODES[code](base_qc) for code in codes_to_run}

    circuits, plain_for = compare_fez.on_fez(plain, encoded, backend, layouts, seed)

    # 1. Ideal run
    ideal_counts = (
        ideal_sim.run(plain, shots=shots, seed_simulator=seed)
        .result()
        .get_counts()
    )
    ones_ideal, _ = compare_fez.prob_one(ideal_counts)
    ideal_p1 = ones_ideal / shots
    ideal_p0 = 1.0 - ideal_p1

    # 2. Noisy run
    noisy_sim = AerSimulator.from_backend(backend)
    rows = []

    for run_name, t_noisy in circuits.items():
        noisy_counts = (
            noisy_sim.run(t_noisy, shots=shots, seed_simulator=seed)
            .result()
            .get_counts()
        )

    ones_noisy, _ = compare_fez.prob_one(noisy_counts)
    observed_p1 = ones_noisy / shots
    observed_p0 = 1.0 - observed_p1
    error_metric = abs(observed_p1 - ideal_p1)

    baseline_label = plain_for.get(run_name, "self (physical readout baseline)")

    rows.append({
        "gate_set": gate_set,
        "circuit_type": run_name,
        "compared_with": baseline_label,
        "num_gates": num_gates,
        "shots": shots,
        "random_seed": seed,
        "noise_model": "FakeFez",
        "ideal_p0": f"{ideal_p0:.4f}",
        "ideal_p1": f"{ideal_p1:.4f}",
        "observed_p0": f"{observed_p0:.4f}",
        "observed_p1": f"{observed_p1:.4f}",
        "error_metric": f"{error_metric:.4f}",
    })
    return rows


def main():
    csv_filename = "csvs/benchmarking_experiments.csv"
    headers = [
        "gate_set",
        "circuit_type",
        "compared_with",
        "num_gates",
        "shots",
        "random_seed",
        "noise_model",
        "ideal_p0",
        "ideal_p1",
        "observed_p0",
        "observed_p1",
        "error_metric",
    ]

    os.makedirs(os.path.dirname(csv_filename), exist_ok=True)
    backend = FakeFez()
    ideal_sim = AerSimulator()
    layouts = compare_fez.set_layout(backend)

    gate_sets = ["x", "repeat", "xz"]

    codes_to_run = [
        "bit-flip, if blocks",
        "bit-flip, Toffoli",
        "phase-flip, if blocks",
        "phase-flip, Toffoli",
    ]

    gate_counts = [10, 50, 100, 500]  # different circuit lengths
    shot_counts = [10000]  # 10,000 simulations
    seeds = [3, 50, 100]  # (At least 3 seeds)

    with open(csv_filename, mode="w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=headers)
        writer.writeheader()

        for g_set in gate_sets:
            for gates in gate_counts:
                for shots in shot_counts:
                    for seed in seeds:
                        results = run_configuration(
                            g_set, codes_to_run, gates, shots, seed, backend, ideal_sim, layouts
                        )
                        for res in results:
                            writer.writerow(res)
                            print(
                                f"Recorded: [{res['gate_set']:<6}] {res['circuit_type']:<26} | "
                                f"Baseline: {res['compared_with']:<26} | "
                                f"Gates: {res['num_gates']:<3} | Seed: {res['random_seed']:<3} | "
                                f"Error: {res['error_metric']}"
                            )

    print(f"\n Benchmark completed. All results saved to '{csv_filename}'.")


if __name__ == "__main__":
    main()