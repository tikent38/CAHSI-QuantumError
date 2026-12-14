import os
import matplotlib.pyplot as plt
import pandas as pd


def plot_benchmark_results(
    csv_filename="csvs/benchmarking_experiments.csv",
    output_image="csvs/benchmark_plot.png",
):
    if not os.path.exists(csv_filename):
        print(f"Error: File '{csv_filename}' not found. Run benchmarking first.")
        return
    os.makedirs(os.path.dirname(output_image), exist_ok=True)

    # Load CSV data into a Pandas DataFrame
    df = pd.read_csv(csv_filename)

    # Convert numeric columns explicitly to numeric data types
    df["num_gates"] = pd.to_numeric(df["num_gates"])
    df["error_metric"] = pd.to_numeric(df["error_metric"])

    df["plot_label"] = df["circuit_type"].apply(
        lambda name: "unencoded (matched Fez qubit)" if name.startswith("no correction") else name
    )

    gate_sets = df["gate_set"].unique()
    titles = {
        "x": "Repeating X Gates",
        "repeat": "Repeating XYZ Gates",
        "xz": "Random X/Z Gates",
    }

    # Define markers and line styles for each circuit type
    styles = {
        "unencoded (matched Fez qubit)": {"color": "#e74c3c", "marker": "o", "ls": "--"},
        "bit-flip, if blocks": {"color": "#2ecc71", "marker": "s", "ls": "-"},
        "bit-flip, Toffoli": {"color": "#27ae60", "marker": "v", "ls": "-."},
        "phase-flip, if blocks": {"color": "#3498db", "marker": "^", "ls": "-"},
        "phase-flip, Toffoli": {"color": "#2980b9", "marker": "d", "ls": "-."},
    }

    fig, axes = plt.subplots(
        1, len(gate_sets), figsize=(6 * len(gate_sets), 5.5), dpi=300, sharey=True
    )
    if len(gate_sets) == 1:
        axes = [axes]

    gate_ticks = sorted(df["num_gates"].unique())

    for ax, g_set in zip(axes, gate_sets):
        sub_df = df[df["gate_set"] == g_set]
        aggregated = (
            sub_df.groupby(["plot_label", "num_gates"])["error_metric"]
            .agg(["mean", "std"])
            .reset_index()
        )

        for label in aggregated["plot_label"].unique():
            data = aggregated[aggregated["plot_label"] == label]
            style = styles.get(label, {"color": "#8e44ad", "marker": "D", "ls": "-"})

            ax.plot(
                data["num_gates"],
                data["mean"],
                label=label,
                color=style["color"],
                marker=style["marker"],
                linestyle=style["ls"],
                linewidth=2,
                markersize=6,
            )

            if data["std"].notnull().any():
                ax.fill_between(
                    data["num_gates"],
                    (data["mean"] - data["std"]).clip(lower=0),
                    data["mean"] + data["std"],
                    color=style["color"],
                    alpha=0.15,
                )

        ax.set_title(titles.get(g_set, f"Gate Set: {g_set}"), fontsize=12, pad=10)
        ax.set_xlabel("Number of Gates (Circuit Depth)", fontsize=11)
        ax.set_xscale("log")
        ax.set_xticks(gate_ticks)
        ax.set_xticklabels([str(g) for g in gate_ticks])
        ax.grid(True, which="both", linestyle=":", alpha=0.6)

    axes[0].set_ylabel("Error Metric |P(1)_observed - P(1)_ideal|", fontsize=11)
    axes[-1].legend(title="Circuit Type", loc="upper left", fontsize=8.5, frameon=True)

    fig.suptitle(
        "Quantum Error Metric vs. Circuit Length Across Gate Sequences (FakeFez)",
        fontsize=14,
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(output_image, dpi=300, bbox_inches="tight")
    print(f"Plot saved to '{output_image}'.")
    plt.show()


if __name__ == "__main__":
    plot_benchmark_results()