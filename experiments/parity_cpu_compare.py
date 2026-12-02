"""Replay the scheduled parity projection CPU pilot without timing anything."""

from fractions import Fraction
from pathlib import Path
from statistics import median
import json

from experiments.execution_provenance import require, sha256, strict_json


ROOT = Path(__file__).resolve().parents[1]
NAMES = ("ckks_one_rescale", "bgv_three_drops")


def replay():
    benchmarks = ROOT / "benchmarks"
    raw = (benchmarks / "batch-033-parity-cpu-macos-arm64.json").read_bytes()
    observed = strict_json((benchmarks / "batch-033-host-observer-macos-arm64.json").read_bytes())
    reservation = (benchmarks / "batch-033-reservation-ack.txt").read_bytes()
    require(observed["receipt_sha256"] == sha256(raw), "observer does not bind the pilot")
    require(observed["reservation_sha256"] == sha256(reservation), "changed reservation")
    require(observed["status"] == 0 and observed["within_reservation"], "incomplete reserved pilot")
    receipt = strict_json(raw)
    require(receipt["completed"] and receipt["gomaxprocs"] == 1, "invalid pilot execution")
    require((receipt["protocol"], receipt["n"], receipt["features"], receipt["outputs"]) ==
            ("batch-033", 8192, 8, 512), "different projection")
    records = receipt["records"]
    require(len(records) == 64, "wrong observation count")
    arm_times = {name: [] for name in NAMES}
    wire = {name: set() for name in NAMES}
    block_ratios, ratios = [], []
    for block in range(4):
        group = []
        for pair in range(8):
            offset = 2*(block*8+pair)
            first = (pair + pair//2 + block) % 2
            ordered = records[offset:offset+2]
            require([r["arm"] for r in ordered] == [NAMES[first], NAMES[1-first]], "changed order")
            require(all((r["block"], r["pair"]) == (block, pair) and r["checked"] is True
                        and r["nanoseconds"] > 0 for r in ordered), "invalid checked pair")
            times = {r["arm"]: r["nanoseconds"] for r in ordered}
            group.append(Fraction(times[NAMES[1]], times[NAMES[0]]))
            for row in ordered:
                name = row["arm"]
                arm_times[name].append(row["nanoseconds"])
                lengths = tuple(row[key] for key in ("key_bytes", "input_bytes", "output_bytes"))
                require(all(isinstance(n, int) and n > 0 for n in lengths), "invalid wire length")
                require(row["output_level"] == (2 if name == NAMES[0] else 0), "changed output prefix")
                wire[name].add(lengths)
        ratios.extend(group)
        block_ratios.append(median(group))
    require(all(len(bank) == 1 for bank in wire.values()), "unexpected wire size variation")
    totals = {name: sum(next(iter(bank))) for name, bank in wire.items()}
    ratio = median(ratios)
    interfering = sum(bool(sample["competing_ge_15_percent"]) for sample in observed["snapshots"])
    require(observed["snapshots"], "missing process observations")
    return {
        "paired_observations": len(ratios),
        "median_ns": {name: str(median(map(Fraction, times))) for name, times in arm_times.items()},
        "range_ns": {name: [min(times), max(times)] for name, times in arm_times.items()},
        "median_bgv_over_ckks": str(ratio),
        "per_block_median_bgv_over_ckks": list(map(str, block_ratios)),
        "wire_bytes": {
            name: dict(zip(("keys", "input", "output"), next(iter(wire[name])), strict=True))
            for name in NAMES
        },
        "bgv_wire_fraction_saved": str(Fraction(totals[NAMES[0]]-totals[NAMES[1]], totals[NAMES[0]])),
        "latency_screen": ratio <= Fraction(95, 100) and all(r < 1 for r in block_ratios),
        "wire_screen": totals[NAMES[1]] < totals[NAMES[0]],
        "interfering_process_samples": interfering,
        "classification": "diagnostic CPU timing with observed competing activity" if interfering
        else "cooperative CPU pilot with no sampled competing activity",
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
