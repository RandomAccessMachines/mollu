"""Replay the paired full and guarded even-output cubic experiment."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from experiments.stories_categorical_cubic import B102, ROOT, archived, emit, folded_words
from experiments.stories_digit_lookup import SOURCES, TORUS, digest
from experiments.stories_prepared_cubic import ADDITIONAL_SOURCES, BITS, check_power_issuance, check_selected, row_at_address


B117 = ROOT / "benchmarks/batch-117-guarded-cubic"
PROBES = ("witness:5:113:0", "model:259:421:2", "model:169:160:0", "model:416:457:1", "edge:-1024:1", "limit:4864")
PROFILES = (((6, 6), 11, (9, 15, 20)), ((5, 4), 8, (8, 12, 17)))
KEY_BYTES = 123863080


def noiseless_even_bound(fold, powers):
    digit_sums = [sum(map(abs, row["balanced_digits"])) for row in powers]
    base = 1 << BITS
    numerator = 0
    for a0, a1, a2, a3 in fold.values():
        low = (abs(a0) << 27) + digit_sums[0]*(abs(a1) << 18)
        high = digit_sums[1]*(abs(a2) << 9) + digit_sums[2]*abs(a3)
        numerator = max(numerator, low+base*high)
    return numerator


def replay(raw_path, binary=None):
    fixture_path = archived(B102)
    fixture, raw = (json.loads(path.read_bytes()) for path in (fixture_path, raw_path))
    if (raw["schema"] != "mollu/batch-117/guarded-cubic/v1" or raw["source_profile"] != "b106/d3"
            or raw["source_degree"] != 2048 or raw["target_modulus_bits"] != 59 or raw["base_bits"] != BITS
            or raw["gomaxprocs"] != 2 or raw["gogc"] != "100" or raw["gomemlimit"] != "2000MiB"
            or raw["fixture_sha256"] != digest(fixture_path)
            or raw["sources_sha256"] != {name: digest(ROOT/"experiments/quantized"/name)
                                          for name in SOURCES+ADDITIONAL_SOURCES+("stories_guarded_cubic_test.go",)}
            or (binary is not None and raw["binary_sha256"] != digest(binary))):
        raise ValueError("wrong or detached guarded cubic fixture")
    draws = raw["draws"]
    if [d["draw"] for d in draws] != [0, 1] or len({d["key_sha256"] for d in draws}) != 2:
        raise ValueError("expected two fresh distinct lookup banks")
    rows = [row for draw in draws for row in draw["probes"]]
    if len(rows) != 12 or len({row["input_sha256"] for row in rows}) != len(rows):
        raise ValueError("missing independent lookup tickets")
    wanted = {p["label"]: p["gap_word"] for p in fixture["probes"]}
    wanted["witness:5:113:0"] = 126909080447
    table = folded_words(fixture)
    hashes, observations, bound, issue_costs = set(), [[], []], 0, []
    for draw in draws:
        if draw["serialized_key_bytes"] != KEY_BYTES or tuple(p["label"] for p in draw["probes"]) != PROBES:
            raise ValueError("wrong lookup key or probe roster")
        for i, row in enumerate(draw["probes"]):
            word, address = wanted[row["label"]], row["coarse_address"]
            gap = round(Fraction(word, 1 << 31))
            books = row["prepared_powers"]
            check_power_issuance(books, gap, hashes)
            issue_costs.append(sum(book["issue_process_cpu_ns"] for book in books))
            bound = max(bound, noiseless_even_bound(table, books))
            a0, a1, a2, a3 = row_at_address(table, address)
            target = (a0 << 27)+(a1 << 18)*gap+(a2 << 9)*gap**2+a3*gap**3
            if (row["gap_word"] != word or row["gap_integer"] != gap or not -1024 <= address < 1024
                    or row["address_displacement"] != address-(word >> 35) or row["first_arm"] != (i+draw["draw"]) % 2):
                raise ValueError("wrong paired source observation")
            for k, ((cuts, rotations, counts), out) in enumerate(zip(PROFILES, row["arms"], strict=True)):
                if (tuple(out["plane_cutoffs"]) != cuts or out["lookup_rotations"] != rotations
                        or tuple(out["external_products"]) != counts or min(out["lookup_process_cpu_ns"], out["product_process_cpu_ns"]) <= 0):
                    raise ValueError("wrong planned rotation or external-product count")
                result = check_selected(out["output"], target)
                residual = out["output"]["lift_residual"]
                observations[k].append({"address_pass": abs(row["address_displacement"]) <= 10, **result,
                                        "ring_peak_cell_numerator": int(residual["peak_cell_numerator"]),
                                        "lookup_cpu_ns": out["lookup_process_cpu_ns"],
                                        "product_cpu_ns": out["product_process_cpu_ns"],
                                        "total_cpu_ns": out["lookup_process_cpu_ns"]+out["product_process_cpu_ns"],
                                        "lookup_allocated_bytes": out["lookup_allocated_bytes"],
                                        "product_allocated_bytes": out["product_allocated_bytes"]})
    profiles = []
    for (cuts, rotations, counts), samples in zip(PROFILES, observations):
        profiles.append({"plane_cutoffs": cuts, "lookup_rotations": rotations, "external_products": sum(counts),
                         "even_output_and_address_passes": sum(r["address_pass"] and r["even_mismatches"] == 0 for r in samples),
                         "entire_ring_passes": sum(r["ring_mismatches"] == 0 for r in samples),
                         "total_even_mismatches": sum(r["even_mismatches"] for r in samples),
                         "total_odd_mismatches": sum(r["ring_mismatches"]-r["even_mismatches"] for r in samples),
                         "peak_zero_cell_numerator": str(max(int(r["zero_peak_cell_numerator"]) for r in samples)),
                         "peak_ring_cell_numerator": str(max(r["ring_peak_cell_numerator"] for r in samples)),
                         **{f"median_{metric}": median(r[metric] for r in samples) for metric in (
                             "lookup_cpu_ns", "product_cpu_ns", "total_cpu_ns", "lookup_allocated_bytes", "product_allocated_bytes")}})
    return {"schema": "mollu/batch-117/guarded-cubic-replay/v1", "raw_sha256": digest(raw_path), "profiles": profiles,
            "probes": len(rows), "max_address_displacement": max(abs(row["address_displacement"]) for row in rows),
            "median_guarded_over_full_cpu_ratio": median(b["total_cpu_ns"]/a["total_cpu_ns"] for a, b in zip(*observations)),
            "median_prepared_power_issue_cpu_ns": median(issue_costs), "prepared_power_serialized_bytes": 1966400,
            "key_serialized_bytes": KEY_BYTES, "error_denominator": str(TORUS), "noiseless_even_tail_bound_numerator": str(bound),
            "noiseless_even_tail_bound_denominator": str(1 << (BITS*5))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path(str(B117)+"-raw.json"))
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    emit(replay(args.raw, args.binary))


if __name__ == "__main__":
    main()
