"""Independently verify paired Horner geometry and a sampled digit error bound."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from experiments.stories_categorical_cubic import B102, ROOT, archived, emit, folded_words
from experiments.stories_digit_lookup import DEGREE, HALF, MODULUS_BITS, TORUS, centered, digest


B115 = ROOT / "benchmarks/batch-115-paired-horner"
SOURCES = (
    "stories_paired_horner_test.go", "stories_asymmetric_digit_product_test.go", "stories_digit_lookup_test.go",
    "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go",
    "stories_masked_multivalue_test.go", "go.sum",
)
PROBES = ("witness:5:113:0", "model:273:426:5", "edge:272:-1", "limit:-4864")
PROFILES = ((4, "separate"), (4, "paired"), (6, "separate"), (6, "paired"))
BASE_BITS = 10
BASE = 1 << BASE_BITS
LINEAR_SCALE = 512
DEPTH = (MODULUS_BITS+BASE_BITS-1)//BASE_BITS
KEY_BYTES = 123863080
PREPARED_BYTES = 393280


def clear_outputs(fold, address, gap):
    rows = []
    for i in range(DEGREE//2):
        addr = (address+i) % 2048
        sign = -1 if addr >= 1024 else 1
        rows.append([value*sign for value in fold[(addr % 1024)//8][2:]])
    separate, paired = [], []
    for i, (a2, a3) in enumerate(rows):
        even = LINEAR_SCALE*a2+gap*a3
        following = rows[i+1][0] if i+1 < len(rows) else -rows[0][0]
        separate.extend((even, 0))
        paired.extend((even, LINEAR_SCALE*a3+gap*following))
    return rows[0], separate, paired


def propagated_bound(obs, gap):
    high, remainder = divmod(gap+BASE//2, BASE)
    low = remainder-BASE//2
    if low+BASE*high != gap:
        raise ValueError("wrong balanced gap decomposition")
    errors = [int(row["peak_cell_numerator"]) for row in obs["input_lifts"]]
    injection = obs["peak_native_torus_equation_errors"]
    lifted = max((BASE if j < DEPTH-1 else BASE//2)*x+(injection[j-1] if j else 0)
                 for j, x in enumerate(injection))
    return LINEAR_SCALE*errors[0]+(abs(low)+abs(high))*errors[-1]+lifted


def audit(row, obs, keep, layout, a2, a3, separate, paired):
    output_planes = min(DEPTH, keep+1)
    out = obs["output_lift"]
    target = separate if layout == "separate" else paired
    expected_odd = sum(value != 0 for value in target[1::2])
    expected_inputs = [a2, a3] if layout == "separate" else [a2]
    native_peaks = obs["peak_native_torus_equation_errors"]
    native_zeros = obs["coefficient_zero_torus_equation_errors"]
    if ((obs["layout"], obs["active_planes"]) != (layout, keep) or obs["output_planes"] != output_planes
            or obs["lookup_rotations"] != keep*(2 if layout == "separate" else 1)
            or obs["monomial_moves"] != (0 if layout == "separate" else output_planes)
            or obs["external_products"] != keep+output_planes-1 or obs["expected_odd_nonzero"] != expected_odd
            or len(obs["input_lifts"]) != len(expected_inputs) or len(native_peaks) != output_planes
            or len(native_zeros) != output_planes or not all(abs(x) <= y <= HALF for x, y in zip(native_zeros, native_peaks))
            or out["planes"] != output_planes):
        raise ValueError("wrong paired Horner layout or cost")
    for inp, word in zip(obs["input_lifts"], expected_inputs):
        if inp["planes"] != keep:
            raise ValueError("unpaired input window")
        if int(inp["peak_cell_numerator"]) < HALF and (inp["wrong_ring_coefficients"] or inp["decoded_word_at_zero"] != word):
            raise ValueError("decoded input contradicts its cell bound")
    propagated = propagated_bound(obs, row["gap_integer"])
    exact = out["decoded_word_at_zero"] == centered(target[0], 1 << MODULUS_BITS)
    all_correct = out["wrong_ring_coefficients"] == 0 and obs["output_even_misses"] == 0 and exact
    if propagated < HALF and (not all_correct or obs["output_odd_nonzero"] != expected_odd):
        raise ValueError("decoded result contradicts the independent propagation bound")
    return {"zero_exact": exact, "all_even_exact": obs["output_even_misses"] == 0, "all_ring_exact": all_correct,
            "propagated_error_numerator": propagated, "peak_cell_numerator": int(out["peak_cell_numerator"]),
            "odd_nonzero": obs["output_odd_nonzero"], "lookup_cpu_ns": obs["lookup_process_cpu_ns"],
            "product_cpu_ns": obs["product_process_cpu_ns"],
            "total_cpu_ns": obs["lookup_process_cpu_ns"]+obs["product_process_cpu_ns"]}


def replay(path, binary=None):
    fixture_path = archived(B102)
    fixture, raw = [json.loads(f.read_bytes()) for f in (fixture_path, path)]
    if (raw["schema"] != "mollu/batch-115/paired-horner/v1" or raw["source_profile"] != "b106/d3"
            or raw["source_degree"] != DEGREE or raw["target_modulus_bits"] != MODULUS_BITS or raw["base_bits"] != BASE_BITS
            or raw["gomaxprocs"] != 2 or raw["gogc"] != "100" or raw["gomemlimit"] != "2000MiB"
            or raw["fixture_sha256"] != digest(fixture_path)
            or raw["sources_sha256"] != {name: digest(ROOT/"experiments/quantized"/name) for name in SOURCES}
            or (binary is not None and raw["binary_sha256"] != digest(binary))):
        raise ValueError("wrong or detached paired Horner fixture")
    draws = raw["draws"]
    if [d["draw"] for d in draws] != [0, 1] or len({d["key_sha256"] for d in draws}) != 2:
        raise ValueError("expected two distinct lookup banks")
    rows = [probe for draw in draws for probe in draw["probes"]]
    if not all(len({row[k] for row in rows}) == len(rows) == 8 for k in ("input_sha256", "prepared_gap_sha256")):
        raise ValueError("missing independent lookup packets or prepared gaps")
    wanted = {r["label"]: r["gap_word"] for r in fixture["probes"]}
    wanted["witness:5:113:0"] = 126909080447
    table = folded_words(fixture)
    audits = [[] for _ in PROFILES]
    for draw in draws:
        if draw["serialized_key_bytes"] != KEY_BYTES or tuple(probe["label"] for probe in draw["probes"]) != PROBES:
            raise ValueError("wrong lookup key footprint or probe roster")
        for i, row in enumerate(draw["probes"]):
            gap_word, address = wanted[row["label"]], row["coarse_address"]
            gap = round(Fraction(gap_word, 1 << 31))
            pair, separate, paired = clear_outputs(table, address, gap)
            if (row["gap_word"] != gap_word or row["gap_integer"] != gap or not -1024 <= address < 1024
                    or row["address_displacement"] != address-(gap_word >> 35) or row["target_at_zero"] != separate[0]
                    or [row["coefficient_a2"], row["coefficient_a3"]] != pair
                    or row["first_arm"] != (draw["draw"]+i) % 4 or row["prepared_gap_serialized_bytes"] != PREPARED_BYTES):
                raise ValueError("recorded paired Horner fixture does not match the exact roster")
            for j, ((keep, layout), obs) in enumerate(zip(PROFILES, row["observations"], strict=True)):
                audits[j].append(audit(row, obs, keep, layout, *pair, separate, paired))
    summaries = []
    for (keep, layout), observations in zip(PROFILES, audits):
        summaries.append({"active_planes": keep, "layout": layout,
                          "exact_zero_outputs": sum(r["zero_exact"] for r in observations),
                          "exact_even_outputs": sum(r["all_even_exact"] for r in observations),
                          "exact_ring_outputs": sum(r["all_ring_exact"] for r in observations),
                          "actual_odd_nonzero_coefficients": sum(r["odd_nonzero"] for r in observations),
                          "peak_cell_numerator": str(max(r["peak_cell_numerator"] for r in observations)),
                          "propagated_error_numerator_bound": str(max(r["propagated_error_numerator"] for r in observations)),
                          "median_lookup_cpu_ns": median(r["lookup_cpu_ns"] for r in observations),
                          "median_product_cpu_ns": median(r["product_cpu_ns"] for r in observations),
                          "median_total_cpu_ns": median(r["total_cpu_ns"] for r in observations)})
    ratios = {str(PROFILES[j][0]): median(b["total_cpu_ns"]/a["total_cpu_ns"] for a, b in zip(audits[j], audits[j+1]))
              for j in (0, 2)}
    return {"schema": "mollu/batch-115/paired-horner-replay/v1", "raw_sha256": digest(path), "probes": len(rows),
            "max_address_displacement": max(abs(row["address_displacement"]) for row in rows),
            "serialized_bank_bytes": KEY_BYTES, "prepared_gap_serialized_bytes": PREPARED_BYTES,
            "median_gap_issue_cpu_ns": median(row["prepared_gap_issue_cpu_ns"] for row in rows),
            "profiles": summaries, "median_paired_over_separate_cpu_ratio": ratios, "error_denominator": str(TORUS)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path(str(B115)+"-raw.json"))
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    emit(replay(args.raw, args.binary))


if __name__ == "__main__":
    main()
