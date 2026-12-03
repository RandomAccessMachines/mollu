"""Verify paired direct cubic receipts and recompute decoded errors."""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_masked_multivalue import B094, COST_MIB, GAP_SCALE, ROOT, digest, emit


B097 = ROOT / "benchmarks/batch-097-interleaved-cubic"
SOURCES = ("stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum")


def evaluate_at(coefficients, point):
    value = Fraction(0)
    for coefficient in reversed(coefficients):
        value = value*point + coefficient
    return value


def expected_identities():
    for draw in range(2):
        for profile, (base_bits, digits) in enumerate(((15, 2), (12, 3))):
            for i in range(2):
                degree = (1024, 4096)[(draw+profile+i) % 2]
                yield draw, degree, base_bits, digits


def summarize(arm, fixture):
    degree, digits = arm["degree"], arm["digits"]
    raw_bytes = 4*820*digits*degree*8
    if (arm["rotations_per_head"] != 4096//degree or arm["serialized_key_bytes"] != raw_bytes + 40
            or arm["keygen_wall_ns"] <= 0 or len(arm["key_sha256"]) != 64):
        raise ValueError("key geometry or rotation count differs")
    scale = fixture["coefficient_scale"]
    table, origin = fixture["table"], fixture["signed_origin"]
    safe_error = fixture["torus_noise"]["remaining_feature_margin"]
    sensitivity = float(Fraction(fixture["clear_error_bound"]["exact"]["b089_head_sensitivity"]))
    shifts = fixture["torus_shifts"]
    details = {}
    peaks, wraps, outside = [], 0, []
    for probe, o in zip(fixture["probes"], arm["observations"], strict=True):
        word, address = probe["gap_word"], o["coarse_address"]
        expected_unnoised = (((word << 18)-(1 << 52)+(1 << 52)) >> 53)
        if (expected_unnoised != word >> 35 or o["label"] != probe["label"]
                or not -1024 <= address < 1024 or o["online_wall_ns"] <= 0 or o["online_process_cpu_ns"] <= 0):
            raise ValueError("input or timing profile mismatch")
        index = address // 8
        if not 0 <= index-origin < len(table) or o["table_words"] != table[index-origin]:
            raise ValueError("wrong signed table entry")
        if not ((word-(1 << 38)) >> 38) <= index <= ((word+(1 << 38)) >> 38):
            outside.append(probe["label"])
        gap = Fraction(word, GAP_SCALE)
        actual = []
        circle = []
        for f, phase, shift in zip(o["table_words"], o["sample_phases"], shifts, strict=True):
            if not -(1 << 63) <= phase < (1 << 63):
                raise ValueError("invalid centered output phase")
            actual.append(Fraction(phase, (1 << shift)*scale))
            residual = phase - (f << shift)
            circle.append((residual+(1 << 63)) % (1 << 64) - (1 << 63))
            wraps += int(residual != circle[-1])
        peaks.append(max(map(abs, circle))/(1 << 64))
        value = evaluate_at(actual, gap)
        expected = evaluate_at([Fraction(f, scale) for f in o["table_words"]], gap)
        details[o["label"]] = (value, value-expected, address-(word >> 35))
    pair_errors = []
    for pair in fixture["model_pairs"]:
        heads = [details[label] for label in pair["probes"]]
        total = [float(value-Fraction(z)) for (value, _, _), z in zip(heads, pair["target"], strict=True)]
        noise = [float(error) for _, error, _ in heads]

        def peak(values):
            return max(abs(math.fsum(w*v for w, v in zip(column, values, strict=True)))
                       for column in zip(*pair["head_weights"], strict=True))

        pair_errors.append({"tokens": pair["tokens"], "combined_feature_error": peak(total), "added_feature_error": peak(noise)})
    max_evaluation_error = max(float(abs(error)) for _, error, _ in details.values())
    return {
        "draw": arm["draw"], "degree": degree, "digits": digits, "base_bits": arm["base_bits"],
        "serialized_key_bytes": arm["serialized_key_bytes"], "probes": len(details),
        "raw_key_mib": raw_bytes/COST_MIB, "returned_mask_words_per_head": 4*degree,
        "eight_head_gadget_word_proxy": 8*arm["rotations_per_head"]*4*820*digits*degree,
        "median_online_cpu_ns": median(o["online_process_cpu_ns"] for o in arm["observations"]),
        "median_online_wall_ns": median(o["online_wall_ns"] for o in arm["observations"]),
        "maximum_allocated_bytes": max(o["online_allocated_bytes"] for o in arm["observations"]),
        "keygen_wall_ns": arm["keygen_wall_ns"], "decoded_output_wraps": wraps,
        "max_displacement_in_coarse_addresses": max(abs(move) for _, _, move in details.values()),
        "out_of_envelope_labels": outside, "address_envelope_pass": not outside,
        "maximum_extracted_torus_error": max(peaks),
        "maximum_decoded_cubic_error": max_evaluation_error,
        "projected_noise_proxy": sensitivity*max_evaluation_error, "remaining_feature_margin": safe_error,
        "realized_noise_margin_pass": sensitivity*max_evaluation_error <= safe_error,
        "sampled_model_pairs_pass": all(p["combined_feature_error"] <= 5e-4 for p in pair_errors),
        "model_pair_errors": pair_errors,
    }


def replay(fixture_path, receipt_path, b094_path, binary=None):
    fixture, receipt = (json.loads(p.read_bytes()) for p in (fixture_path, receipt_path))
    if (fixture["schema"] != "mollu/batch-097/fixture/v1" or fixture["b094_fixture_sha256"] != digest(b094_path)
            or len(fixture["probes"]) != 54 or len(fixture["torus_shifts"]) != 4
            or fixture["coarse_exponents_per_cell"] != 8 or fixture["folded_cells"] != 128
            or fixture["coefficient_scale"] != 1 << 17):
        raise ValueError("incorrect public cubic fixture")
    if (receipt["schema"] != "mollu/batch-097/direct-cubic/v1"
            or receipt["fixture_sha256"] != digest(fixture_path)
            or receipt["sources_sha256"] != {s: digest(ROOT/"experiments/quantized"/s) for s in SOURCES}
            or (binary is not None and digest(binary) != receipt["binary_sha256"])):
        raise ValueError("receipt lacks its bound fixture or executable source")
    if (receipt["gomaxprocs"], receipt["gogc"], receipt["gomemlimit"]) != (2, "100", "2500MiB"):
        raise ValueError("incorrect declared runtime")
    arms = receipt["arms"]
    ids = [(a["draw"], a["degree"], a["base_bits"], a["digits"]) for a in arms]
    if ids != list(expected_identities()) or len({a["key_sha256"] for a in arms}) != 8:
        raise ValueError("unpaired or repeated arms")

    def inputs(a):
        return [(o["input_sha256"], o["input_noise"], o["coarse_address"]) for o in a["observations"]]

    seen = set()
    for draw in range(2):
        block = arms[draw*4:draw*4+4]
        initial = inputs(block[0])
        if any(inputs(a) != initial for a in block[1:]):
            raise ValueError("unpaired encrypted input or coarse addresses")
        hashes = {digest for digest, _, _ in initial}
        if len(hashes) != 54 or hashes & seen:
            raise ValueError("repeated input packets")
        seen.update(hashes)
    ratios = []
    for small, large in zip(arms[::2], arms[1::2], strict=True):
        if small["degree"] > large["degree"]:
            small, large = large, small
        if small["draw"] != large["draw"] or small["digits"] != large["digits"]:
            raise ValueError("unexpected rotation comparison")
        ratios.append({
            "draw": small["draw"], "digits": small["digits"],
            "paired_small_over_interleaved_cpu_ratio": median(
                a["online_process_cpu_ns"]/b["online_process_cpu_ns"]
                for a, b in zip(small["observations"], large["observations"], strict=True)),
            "paired_small_over_interleaved_wall_ratio": median(
                a["online_wall_ns"]/b["online_wall_ns"]
                for a, b in zip(small["observations"], large["observations"], strict=True)),
        })
    return {"schema": "mollu/batch-097/replay/v1", "fixture_sha256": digest(fixture_path),
            "receipt_sha256": digest(receipt_path), "arms": [summarize(a, fixture) for a in arms],
            "cost_comparisons": ratios}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=Path(str(B097)+"-fixture.json"))
    parser.add_argument("--receipt", type=Path, default=Path(str(B097)+"-raw.json"))
    parser.add_argument("--b094", type=Path, default=Path(str(B094)+"-fixture.json"))
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    emit(replay(args.fixture, args.receipt, args.b094, args.binary))


if __name__ == "__main__":
    main()
