"""Replay the native common-square comparison with exact public scalars."""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path

from experiments.execution_provenance import file_sha256, is_digest, require
from experiments.observe_b210_isolated_first_block import audit
from experiments.replay_b210_isolated_first_block import (
    BENCH, FIXTURES, ROOT, cipher_bytes, key_shape, load, packet_gates, wire,
)


ATTEMPT = BENCH / "batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6"
NATIVE = BENCH / "batch-215-common-rms-square-raw.json"
REJECTED = BENCH / "batch-215-common-rms-square-observation-rejected.json"
REJECTED_SHA256 = "a4acde8903c73d402424ca08480d7190f4d8d90463760fa3f687c780c05a91e0"
STOCK = {"mul_relin_q10": 4, "mul_relin_q9": 2, "mul_relin_q8": 1,
         "rescale_q10": 4, "rescale_q9": 2, "rescale_q8": 1}
SHARED = STOCK | {"mul_relin_q10": 1}


def nearest_128(value):
    """Exact rounding of a rational to the backend's 128-bit significand."""
    if not value:
        return Fraction(0)
    sign = -1 if value < 0 else 1
    mag = abs(value)
    e = mag.numerator.bit_length() - mag.denominator.bit_length()
    if mag < Fraction(2)**e:
        e -= 1
    unit = Fraction(2)**(e - 127)
    return sign * round(mag / unit) * unit


def scalar_word(value, scale):
    val = Fraction(value) * scale
    offset = Fraction(-1 if val < 0 else 1, 2)
    actual = int(nearest_128(nearest_128(val) + offset))
    require(actual == int(val + offset), "scalar codec crossed an exact rounding midpoint")
    return actual


def rooted_scales(q, kappa):
    energy = nearest_128(7 * nearest_128(Fraction(2**68, q[11])))
    root = nearest_128(energy / Fraction(kappa))
    product = nearest_128(root * root)
    corrected = nearest_128(product / q[10])
    quartic = nearest_128(nearest_128(corrected**2) / q[9])
    return root, product, corrected, quartic, nearest_128(nearest_128(quartic**2) / q[8])


def comparison(raw, name, level, scale):
    require(raw["bit_equal"] is True and "first_difference" not in raw and raw["stock"] == raw["shared"]
            and raw["level"] == level and math.isfinite(raw["log_scale"])
            and abs(raw["log_scale"] - math.log2(scale)) < 1e-12, f"{name} coefficient or metadata mismatch")
    wire(raw["shared"], name, cipher_bytes(level))


def boundary_examples(q, shifts):
    count = 0
    for prime in q[:11]:
        samples = (0, 1, prime // 2 - 1, prime // 2, prime // 2 + 1, prime - 2, prime - 1)
        for shift in shifts:
            for body in samples:
                for mask in samples:
                    for e0, e1 in ((0, 0), (prime - 1, prime // 2)):
                        b = (body + shift) % prime
                        old = ((b*b + e0) % prime, (2*b*mask + e1) % prime)
                        new = ((body*body + e0 + 2*shift*body + shift*shift) % prime,
                               (2*body*mask + e1 + 2*shift*mask) % prime)
                        require(old == new, "shifted square coefficient boundary")
                        count += 1
    return count


def discarded_observation(raw):
    require(file_sha256(REJECTED) == REJECTED_SHA256, "original rejected observation changed")
    old = load(REJECTED)
    for key in ("deployment_manifest_sha256", "b210_donor_sha256", "bank", "relinearization"):
        require(raw[key] == old[key], "observation correction changed the mathematical comparison")
    count = 0
    for first, repaired in zip(old["cases"], raw["cases"], strict=True):
        for key in ("energy", "shared_square", "upper_products", "suffix_vs_b210", "checks", "stock_shared_counts"):
            require(first.get(key) == repaired.get(key), "observation correction unexpectedly changed a witness")
        for a, b in zip(first["factors"], repaired["factors"], strict=True):
            stale = a["after_correction"]["stock"]["sha256"]
            require(stale == a["after_rescale"]["stock"]["sha256"]
                    and stale != b["after_correction"]["stock"]["sha256"]
                    and a | {"after_correction": b["after_correction"]} == b,
                    "rejected observation is not the same arithmetic with stale correction fingerprints")
            count += 1
    return count


def replay(raw):
    d = load(ATTEMPT / "campaign.json")
    require(audit(ATTEMPT)["eligible"] is True, "B210 donor provenance failed")
    arm = d["blocks"][0][1]
    path = ATTEMPT / "records/draw-0-scalar_p8-manifest.json"
    manifest = load(path)
    require(raw["schema"] == "mollu/batch-215/common-rms-square/v1" and raw["status"] == "exact_pass"
            and raw["b210_donor_sha256"] == file_sha256(ATTEMPT / "campaign.json")
            and raw["deployment_manifest_sha256"] == file_sha256(path) == arm["manifest_sha256"]
            and raw["fixture_sha256"] == d["bindings"] and raw["q"] == manifest["q"]
            and raw["p"] == manifest["p"] and raw["n"] == 32768 and raw["bank"] == manifest["bank"]
            and raw["relinearization"] == manifest["keys"][0] and is_digest(raw["binary_sha256"]),
            "same realized isolated worker bank and stages")
    sources = raw["source_sha256"]
    require("stories_b215_common_rms_square_test.go" in sources and d["sources"].items() <= sources.items(),
            "changed B210 compiled donor leaves")
    for name, sha in sources.items():
        require(Path(name).name == name and file_sha256(ROOT / "experiments/quantized" / name) == sha,
                f"native source changed: {name}")
    names = ["transparent_wrap", *[s["name"] for s in arm["worker"]["samples"]]]
    require([row["name"] for row in raw["cases"]] == names, "missing native differential case")

    q = raw["q"]
    factors = load(BENCH / FIXTURES["fixture"])["factors"]
    root, square, corrected, quartic, inverse = rooted_scales(q, factors["kappa"])
    require(tuple(Fraction(raw[k]) for k in ("root_scale", "product_scale", "correction_scale")) == (root, square, corrected),
            "wrong exact 128-bit realizing scales")
    expected = [(scalar_word(-a, root), scalar_word(b, corrected)) for a, b in factors["quadratics"][0]]
    max_error = max_guard = 0.
    for j, row in enumerate(raw["cases"]):
        require(row["stock_shared_counts"] == [STOCK, SHARED], "inverse cost changed")
        wire(row["shared_square"], "shared_square", cipher_bytes(10))
        for i, (branch, (shift, correction)) in enumerate(zip(row["factors"], expected, strict=True)):
            require(branch["shift_word"] == shift and branch["correction_word"] == correction
                    and branch["squared_shift_word"] == str(shift*shift) and branch["shift_mask_unchanged"] is True
                    and branch["correction_both_branches"] is True, "changed rounded shift, correction or mask")
            if correction:
                require(branch["after_correction"]["stock"]["sha256"] != branch["after_rescale"]["stock"]["sha256"],
                        "nonzero correction missing from the checkpoint")
            for stage, name, level, scale in (("before_rescale", "product", 10, square),
                                               ("after_rescale", "rescale", 9, corrected),
                                               ("after_correction", "corrected", 9, corrected)):
                comparison(branch[stage], f"quad_{i}_{name}", level, scale)
        for i, pair in enumerate(row["upper_products"]):
            comparison(pair, f"upper_{i}", 8 if i < 2 else 7, quartic if i < 2 else inverse)
        require(len(row["upper_products"]) == 3, "missing upper product comparison")
        if j == 0:
            wire(row["energy"], "transparent", cipher_bytes(10))
            require(row["suffix_vs_b210"] is None and "checks" not in row, "transparent scope changed")
            continue
        sample = arm["worker"]["samples"][j - 1]
        suffix = {"inverse": (7, inverse), "normalized": (6, 2**34), "affine_gate": (5, 2**34),
                  "ffn": (0, 2**34), "layer": (0, 2**34)}
        require(row["energy"] == sample["checkpoint_artifacts"]["energy_coordinate"]
                and set(row["suffix_vs_b210"]) == set(suffix), "wrong donor entering ciphertext or missing successor")
        for name, (level, scale) in suffix.items():
            measured = row["suffix_vs_b210"][name]
            comparison(measured, f"{row['name']}-{name}", level, scale)
            require(measured["shared"] == sample["checkpoint_artifacts"][name], "changed archived successor output")
        checks = row["checks"]
        require(checks == arm["trusted"][j - 1], "native trusted stage checks changed")
        metrics = packet_gates(checks, q, sample["input_levels"], True, factors["kappa"], sample)
        max_error = max(max_error, metrics["release_max_complex_error"])
        max_guard = max(max_guard, metrics["normalized_guard"])

    return {"decision": "bit_exact_same_worker_material", "masked_packets": 3, "transparent_packets": 1,
            "identical_inverse_checkpoints": 60, "identical_suffix_checkpoints": 15,
            "corrected_stale_fingerprints": discarded_observation(raw),
            "exact_boundary_examples": boundary_examples(q, [k for k, _ in expected]),
            "shift_words": [a for a, _ in expected], "correction_words": [b for _, b in expected],
            "max_release_complex_error": max_error, "max_normalized_guard": max_guard,
            "inverse_products_with_relinearization": [7, 4], "inverse_rescales": [7, 7],
            "candidate_two_component_integer_multiply_adds": 4, "candidate_integer_body_additions": 4,
            "modeled_omitted_active_key_coefficient_visits_bytes_per_packet": 3 * key_shape(10, False)[0],
            "unchanged_deployed_key_serialization_bytes": raw["bank"]["bytes"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=NATIVE)
    args = parser.parse_args()
    print(json.dumps(replay(load(args.raw)), indent=2, sort_keys=True, allow_nan=False))
