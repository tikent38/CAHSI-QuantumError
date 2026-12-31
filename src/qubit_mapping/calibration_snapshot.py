# calibration_snapshot.py
# Saves an IBM machine's calibration (the numbers IBM measured when it last calibrated the machine: each qubit's T1,
# T2, readout errors and gate errors, and each connection's CZ error) as a CSV file in the same form as the files
# downloaded from the machine's page on IBM Quantum, so every script that reads those can read it too
# (mapping_hardware.py's read_calibration, and noise_common.py's load_calibration). IBM's numbers as they came are kept
# next to it, as a JSON file. It only asks IBM for the numbers: no job runs, so it uses no QPU time.
#
# mapping_panel_hardware.py saves one just before each job it submits. Running this script once a day (it saves every
# machine in BACKEND_NAMES) builds up a record of how the machines drift, so a run's results can later be predicted
# from calibrations taken 1, 3 or 7 days before it, to see how quickly an old calibration stops predicting well. With
# WHEN set, it asks for the calibration that was in force at that time instead (IBM keeps them; not yet tried on this
# account).
#
# For the paper: run it every day, whether or not anything runs on the machines. How fast the calibration data simulator
# goes stale (research question 3) can only be worked out from calibrations saved on the days before each run, and
# probe_check.py tests the probe on them.
#
# Each file is named after the time IBM last updated the numbers, so saving twice between two calibrations gives the
# same file. The file is in three parts, each under a banner: 1. collecting the data (fetch_properties), 2. working out
# the results (calibration_rows), 3. writing the results (the CSV and JSON files). save_calibration(), at the bottom,
# does them in order.
import json
import os
from datetime import datetime, timezone

# Importing mapping_common puts the folders of src/ that the imports below come from on the import path
from mapping_common import CSV_DIR
from hardware_common import get_backend
from output_tools import write_csv, write_text

CALIBRATION_DIR = os.path.join(CSV_DIR, "calibrations")
# The columns of a calibration file downloaded from IBM Quantum, in its order
COLUMNS = ["Qubit", "T1 (us)", "T2 (us)", "Readout assignment error", "Init error", "Prob meas0 prep1",
           "Prob meas1 prep0", "Readout length (ns)", "ID error", "Single-qubit gate length (ns)", "RX error",
           "Z-axis rotation (rz) error", "√x (sx) error", "Pauli-X error", "XSLOW error", "CZ error",
           "Gate length (ns)", "RZZ error", "MEASURE error", "MEASURE_2 error", "Operational"]
# How many of the file's units (us for T1 and T2, ns for lengths) one of IBM's units is
IN_US = {"s": 1e6, "ms": 1e3, "us": 1.0, "µs": 1.0, "ns": 1e-3}
IN_NS = {"s": 1e9, "ms": 1e6, "us": 1e3, "µs": 1e3, "ns": 1.0}


# ==== 1. Collecting the data ==========================================================================================
# Asking IBM for the numbers

def fetch_properties(machine, when=None):
    # The machine's calibration as IBM sends it (its "properties"), as a dict: the latest one, or with when (a datetime
    # in UTC) the one that was in force then. A fake backend gives the numbers it was saved with
    if machine.name.startswith("fake_"):
        properties = machine.properties()
    elif when is None:
        properties = machine.properties(refresh=True)
    else:
        properties = machine.properties(datetime=when)
    if properties is None:
        raise RuntimeError(f"IBM sent no calibration for {machine.name}")
    return properties.to_dict()


# ==== 2. Working out the results ======================================================================================
# IBM's numbers rearranged into the downloaded file's columns

def in_units(entry, units):
    # One of IBM's numbers ({"value", "unit"}) in the file's units (IN_US or IN_NS); None if it has no value
    if entry is None or entry.get("value") is None:
        return None
    unit = entry.get("unit") or ""
    if unit not in units:
        raise ValueError(f"unexpected unit '{unit}' for {entry.get('name')}")
    return float(entry["value"]) * units[unit]


def plain(entry):
    # One of IBM's numbers that has no unit (an error or a probability); None if it has no value
    return None if entry is None or entry.get("value") is None else float(entry["value"])


def gate_numbers(properties):
    # Every gate's numbers, {(gate, qubits): {"gate_error"/"gate_length"/"operational": entry}}
    return {(gate["gate"], tuple(gate["qubits"])): {entry["name"]: entry for entry in gate.get("parameters", [])}
            for gate in properties["gates"]}


def pairs_text(values):
    # Per-connection values as the downloaded file writes them: "neighbour:value;neighbour:value"
    return ";".join(f"{neighbour}:{value:g}" if isinstance(value, float) and value.is_integer() else
                    f"{neighbour}:{value}" for neighbour, value in sorted(values.items()))


def cell(value):
    # A number as a CSV cell: blank when IBM didn't measure it
    return "" if value is None else value


def connection_numbers(gates):
    # Each connection's CZ error, CZ length and RZZ error, on both its qubits: {"cz"/"cz_length"/"rzz": {qubit:
    # {neighbour: value}}}. gates: from gate_numbers. IBM lists each CZ connection both ways, and the downloaded file
    # writes it on both qubits' rows, so each qubit gets every connection it is in
    pairs = {name: {} for name in ("cz", "cz_length", "rzz")}
    for (gate, qubits), entry in gates.items():
        if len(qubits) != 2:
            continue
        for a, b in (qubits, qubits[::-1]):
            if gate in ("cz", "rzz") and plain(entry.get("gate_error")) is not None:
                pairs[gate].setdefault(a, {})[b] = plain(entry["gate_error"])
            if gate == "cz" and in_units(entry.get("gate_length"), IN_NS) is not None:
                pairs["cz_length"].setdefault(a, {})[b] = in_units(entry["gate_length"], IN_NS)
    return pairs


def calibration_rows(properties):
    # One row per qubit, in COLUMNS' order. A column IBM sends no number for is left blank
    gates = gate_numbers(properties)
    pairs = connection_numbers(gates)
    rows = []
    for q, entries in enumerate(properties["qubits"]):
        # This qubit's own numbers, and the error of each gate that acts on it alone
        qubit = {entry["name"]: entry for entry in entries}
        one = {name: gates.get((name, (q,)), {}) for name in ("id", "rx", "rz", "sx", "x", "measure")}
        error = {name: plain(numbers.get("gate_error")) for name, numbers in one.items()}
        readout = plain(qubit.get("readout_error"))
        operational = qubit.get("operational")
        row = {"Qubit": q,
               "T1 (us)": in_units(qubit.get("T1"), IN_US),
               "T2 (us)": in_units(qubit.get("T2"), IN_US),
               "Readout assignment error": readout,
               "Prob meas0 prep1": plain(qubit.get("prob_meas0_prep1")),   # reads 0 after being prepared in 1
               "Prob meas1 prep0": plain(qubit.get("prob_meas1_prep0")),
               "Readout length (ns)": in_units(qubit.get("readout_length"), IN_NS),
               "ID error": error["id"],
               "Single-qubit gate length (ns)": in_units(one["sx"].get("gate_length") or one["x"].get("gate_length"),
                                                         IN_NS),
               "RX error": error["rx"],
               "Z-axis rotation (rz) error": error["rz"],
               "√x (sx) error": error["sx"],
               "Pauli-X error": error["x"],
               "CZ error": pairs_text(pairs["cz"].get(q, {})),
               "Gate length (ns)": pairs_text(pairs["cz_length"].get(q, {})),   # the CZ's, for each neighbour
               "RZZ error": pairs_text(pairs["rzz"].get(q, {})),
               "MEASURE error": readout if error["measure"] is None else error["measure"],
               "Operational": "No" if operational is not None and not operational.get("value") else "Yes"}
        rows.append([cell(row.get(column)) for column in COLUMNS])
    return rows


def taken_time(properties):
    # When IBM last updated the numbers, in UTC
    taken = properties["last_update_date"]
    if isinstance(taken, str):
        taken = datetime.fromisoformat(taken)
    return taken.astimezone(timezone.utc)


# ==== 3. Writing the results ==========================================================================================
# The CSV file, and IBM's numbers as they came as a JSON file, for one machine or for several in turn

def file_stem(backend_name, taken):
    # The files' name without its ending, as IBM names the downloaded file: the machine and the time, e.g.
    # ibm_fez_calibrations_2026-11-21T02_37_28Z (mapping_hardware.py's read_calibration reads the time from it)
    return f"{backend_name}_calibrations_{taken:%Y-%m-%dT%H_%M_%SZ}"


def save_calibration(machine, folder=CALIBRATION_DIR, when=None):
    # Saves the machine's calibration (the latest, or the one in force at when) as a CSV file in the downloaded file's
    # form, with IBM's numbers as they came next to it as JSON. Returns the CSV file's path
    properties = fetch_properties(machine, when)
    rows = calibration_rows(properties)
    stem = os.path.join(folder, file_stem(machine.name, taken_time(properties)))
    write_csv(stem + ".csv", COLUMNS, rows)
    write_text(stem + ".json", json.dumps(properties, indent=1, default=str))
    return stem + ".csv"


def save_calibrations(backend_names, account=None, when=None, folder=CALIBRATION_DIR):
    # save_calibration for each machine in turn. A machine that fails (offline, say) is reported and skipped, so the
    # others are still saved. Returns the names of the machines that failed
    failed = []
    for name in backend_names:
        try:
            machine, _ = get_backend(name, account)
            save_calibration(machine, folder, when)
        except Exception as error:
            print(f"Couldn't save {name}'s calibration: {error}")
            failed.append(name)
    return failed


if __name__ == "__main__":
    # ---- Settings ----
    BACKEND_NAMES = ["ibm_fez", "ibm_kingston"]   # the machines; "fake_fez", "fake_kingston" try it with no account
    WHEN = None                # None: the latest calibration. A time in UTC, like "2026-12-01T12:00": the one in force
                               # then
    ACCOUNT = None             # only used if .env has no API key: name of a saved IBM account; None = default one

    when = None if WHEN is None else datetime.fromisoformat(WHEN).replace(tzinfo=timezone.utc)
    if save_calibrations(BACKEND_NAMES, ACCOUNT, when):
        raise SystemExit(1)
