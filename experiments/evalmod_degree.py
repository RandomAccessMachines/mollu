"""Replay the Batch 024 fixed-wrap CosDiscrete comparison."""

from fractions import Fraction
from math import prod
from pathlib import Path
import json

from experiments.certified_precision import (
    UNITS_PER_COORDINATE,
    check_profile_sources,
    enclose_backend_polynomial,
    load_manifest,
    profile_digest,
    require,
)
from experiments.execution_provenance import sha256, strict_json


ROOT = Path(__file__).resolve().parents[1]
TARGET = Fraction(1, 5000)
DEGREE32_SHA256 = "2370d503486dd1f0753d4a039f8f0404129a113eba65c0c8eedbe1f23334d64c"


def without(data, fields):
    return {name: value for name, value in data.items() if name not in fields}


def summarize(document):
    profile = document["body"]
    enclosure = enclose_backend_polynomial(profile)
    lower = max(Fraction(0), Fraction(enclosure["grid_residual_witness"]["lower_rational"])
                - Fraction(enclosure["sine_truncation_upper_rational"]))
    upper_units = enclosure["ideal_vs_fractional_coordinate_upper_units"]
    upper = Fraction(upper_units, UNITS_PER_COORDINATE)
    disposition = "passed" if upper <= TARGET else "refuted" if lower > TARGET else "inconclusive"
    stages = profile["stages"]
    return {
        "profile_sha256": document["body_sha256"],
        "degree": profile["evalmod"]["executed_degree"],
        "evalmod_levels": stages["coeffs_to_slots"]["level"] - stages["eval_mod"]["level"],
        "raised_q_prime_count": len(profile["bootstrap_q"]),
        "raised_q_product_bit_length": prod(profile["bootstrap_q"]).bit_length(),
        "output_level_and_scale": stages["bootstrap"],
        "error_lower_at_enclosure_witness": str(lower),
        "error_upper_units": upper_units,
        "disposition": disposition,
        "enclosure": enclosure,
    }


def replay():
    baseline, _ = load_manifest()
    receipt_path = ROOT / "benchmarks/batch-024-evalmod-degree32-darwin-arm64.json"
    receipt_bytes = receipt_path.read_bytes()
    receipt = strict_json(receipt_bytes)
    variant = receipt["profile"]
    profile_digest(variant, DEGREE32_SHA256)
    check_profile_sources(variant)
    for field, name in [
        ("source_sha256", "experiments/ckks/evalmod_degree_test.go"),
        ("protocol_sha256", "research/batches/024-evalmod-degree.md"),
    ]:
        require(receipt[field] == sha256((ROOT / name).read_bytes()), f"changed degree protocol input {name}")

    b, v = baseline["body"], variant["body"]
    dynamic = {"bootstrap_q", "dft", "evalmod", "keys", "stages"}
    require(without(b, dynamic) == without(v, dynamic), "changed public workload or scale")
    poly_fields = {"declared_degree", "executed_degree", "coefficients_real", "coefficients_imag"}
    require(without(b["evalmod"], poly_fields) == without(v["evalmod"], poly_fields),
            "changed scalar normalization")
    require((b["evalmod"]["executed_degree"], v["evalmod"]["executed_degree"]) == (30, 32),
            "incorrect executed degrees")
    new_q = set(v["bootstrap_q"]) - set(b["bootstrap_q"])
    require(len(new_q) == 1 and [q for q in v["bootstrap_q"] if q not in new_q] == b["bootstrap_q"],
            "unexpected bootstrap prime changes")
    require(b["dft"]["stc"] == v["dft"]["stc"] and
            without(b["dft"]["cts"], {"level_q"}) == without(v["dft"]["cts"], {"level_q"}),
            "changed slot transforms")

    stages = receipt["stage_receipt"]
    require(stages["profile_sha256"] == variant["body_sha256"] and stages["stages"] == v["stages"],
            "stage receipt does not match profile")
    require([sample["fixture"] for sample in stages["samples"]] ==
            ["constant", "unit_complex_domain_extreme", "waveform"], "wrong encrypted fixture set")
    observed = {sample["fixture"]: sample["output_complex_linf_message_units"] for sample in stages["samples"]}
    require(all(0 <= error <= float(TARGET) for error in observed.values()), "encrypted error gate")

    base_result, variant_result = summarize(baseline), summarize(variant)
    for field in ("rho_rational", "wrap_indices_inclusive"):
        require(base_result["enclosure"][field] == variant_result["enclosure"][field], "scalar domain changed")
    return {
        "scalar_target": str(TARGET),
        "units_per_coordinate": UNITS_PER_COORDINATE,
        "variant_receipt_sha256": sha256(receipt_bytes),
        "added_refresh_prime": new_q.pop(),
        "profiles": [base_result, variant_result],
        "degree32_sampled_complex_errors": observed,
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False))
