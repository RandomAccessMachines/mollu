"""Exact one-row N8192 CI screen with the B312 public headroom contract."""

import argparse
from fractions import Fraction as F
from gzip import decompress
import json
from math import isqrt, prod

from experiments.execution_provenance import file_sha256, require, sha256, strict_json
from experiments.replay_b303_ci_scale import scale_round
from experiments.stories_b312_ci_precision_headroom import (
    B310_SHA, CENTERS, DROP1, JOINT, MODEL, N, ROOT, WARMUP, cohort_inputs, digest, panel, pinned,
    scale_schedule, synthetic, upper2,
)
from experiments.stories_b314_security_fairness import nearest_prime, ordinary_ceiling, packet, root_witness


SPEC = ROOT / "research/batches/317-ci-preserved-scales-spec.md"
REPORT = ROOT / "benchmarks/batch-317-ci-preserved-scales-scout.json"
B312 = ROOT / "benchmarks/batch-312-ci-precision-headroom-scout.json"
B312_SHA = "cf8d1da20c3da7b18b6bc0f2980baa7a626c5bcdeb316c06ecff2c6075c34581"
B314 = ROOT / "benchmarks/batch-314-security-fairness-scout.json"
B314_SHA = "741a864f5e913d83cde644fdae2e2c4d45b20cf2ac05434f552b9d91ddf7eb24"
B310 = ROOT / "benchmarks/batch-310-retuned-ci-square-raw.json.gz"
LARGE_N = 2*N
ROOT_ORDER = 4*LARGE_N
ENTRY = F(27 * 2**37)
TARGET_HIDDEN = 2**50


def public_panels():
    raw = decompress(B310.read_bytes())
    require(sha256(raw) == B310_SHA, "B310 centers or cohort provenance changed")
    old = strict_json(raw)
    model = pinned(MODEL)["model"]
    require(old["model_sha256"] == MODEL[1] and tuple(old["centers"]) == CENTERS,
            "B310 old score configuration differs from B312")
    rows = {}
    for i, domain in enumerate(old["public_domains"]):
        features, targets = synthetic(domain, model)
        require(digest(features) == old["public_hashes"][i], "public panel changed")
        rows[f"public_{i}"] = panel(features, targets, model)
    features, targets, archived = cohort_inputs(model, pinned(JOINT))
    require(digest(features) == old["mixed_sha256"] and archived == 1536, "B301 mixed panel changed")
    rows["b301_mixed"] = panel(features, targets, model)
    features, targets = synthetic(WARMUP, model)
    require(digest(features) == old["warmup_sha256"], "B303 warmup panel changed")
    rows["b303_warmup"] = panel(features, targets, model)
    return rows, old["square_center"]


def ci_chart():
    small_roots = {pow(5, j, 4*N): j for j in range(N)}
    matched = [small_roots[pow(5, j, ROOT_ORDER) % (4*N)] for j in range(LARGE_N)]
    require(len(small_roots) == N and matched == list(range(N))*2,
            "the CI larger-ring root sequence does not repeat the logical ordering")
    return {"logical_slots": N, "ring_degree": LARGE_N, "log_slot_columns": 12,
            "embedding_gap": LARGE_N // N, "root_fiber_size": 2, "dense_masks": True}


def schedule(entry, first_drop, second_drop):
    h_raw = scale_round(entry**2)
    h = scale_round(h_raw / first_drop)
    s_raw = scale_round(h**2)
    s = scale_round(s_raw / second_drop)
    return entry, h_raw, h, s_raw, s, scale_round(s**2)


def placements(x, square_center, scales, q):
    e, hr, h, sr, s, sq = scales
    return {
        "input": (x["inputs"], (0,)*64, e, prod(q)),
        "hidden_before_drop": (x["hidden"], (0,)*10, max(e**2, hr), prod(q)),
        "hidden_after_drop": (x["hidden"], (0,)*10, h, prod(q[:4])),
        "scores_before_drop": (x["scores"], CENTERS, max(h**2, sr), prod(q[:4])),
        "scores_projected_reply": (x["scores"], CENTERS, s, prod(q[:2])),
        "restored_margin": (x["margin"], (0,), s, prod(q[:3])),
        "unrescaled_centered_square": (x["square"], (square_center,), max(s**2, sq), prod(q[:3])),
    }


def ratio_interval(x):
    denominator = 10**15
    units = x.numerator * denominator**2
    lower = isqrt(units // x.denominator)
    upper = lower + int(lower**2 * x.denominator < units)
    return {"lower": lower, "upper": upper, "denominator": denominator}


def compare_bounds(panels, center, scales, q):
    result = {}
    for name, x in panels.items():
        result[name] = {}
        for stage, (moments, centers, scale, modulus) in placements(x, center, scales, q).items():
            ratio2 = upper2(moments, centers) * (scale/modulus)**2
            dc2 = max((dc - bias)**2 for (dc, _), bias in zip(moments, centers, strict=True))
            result[name][stage] = {
                "analytical_envelope": "dc" if dc2 == upper2(moments, centers) else "nonconstant_variance",
                "bound_ratio_squared": str(ratio2), "directed_bound_ratio_interval": ratio_interval(ratio2),
                "at_most_three_eighths": ratio2 <= F(9, 64), "within_centered_half_interval": ratio2 < F(1, 4),
            }
    return result


def failed_guards(bounds):
    return [[panel_name, stage] for panel_name, row in bounds.items() for stage, record in row.items()
            if not record["at_most_three_eighths"]]


def replay():
    require(file_sha256(B312) == B312_SHA and file_sha256(B314) == B314_SHA, "frozen source receipt changed")
    b312 = strict_json(B312.read_bytes())
    b314 = strict_json(B314.read_bytes())
    retained = next(row["q"][:3] for row in b314["profiles"]["B"]["larger_candidates"] if row["n"] == LARGE_N)
    second_drop = nearest_prime(DROP1, ROOT_ORDER, set(retained))
    ideal_first_drop = ENTRY**2 / TARGET_HIDDEN
    require(ideal_first_drop.denominator == 1, "frozen divisor target must be an integer")
    first_drop = nearest_prime(int(ideal_first_drop), ROOT_ORDER, set([*retained, second_drop]))
    q = [*retained, second_drop, first_drop]
    new_scales = schedule(ENTRY, first_drop, second_drop)
    panels, center = public_panels()
    old = b312["profiles"][0]
    baseline_q = old["q"]
    baseline_scales = scale_schedule(47)
    require(center == b312["square_center"] and tuple(b312["score_centers"]) == CENTERS,
            "B312 centering contract differs")
    baseline = compare_bounds(panels, center, baseline_scales, baseline_q)
    for name, row in baseline.items():
        for stage, bound in row.items():
            require(bound["bound_ratio_squared"] == old["panel_bounds"][name][stage]["bound_over_active_modulus_squared"],
                    "independent scale and placement replay differs from B312")
    new = compare_bounds(panels, center, new_scales, q)
    failed = failed_guards(new)
    table = ordinary_ceiling(q, LARGE_N)
    return {
        "schema": "mollu/b317-ci-preserved-scales-scout/v1", "spec_sha256": file_sha256(SPEC),
        "origins_sha256": {"b310_decompressed": B310_SHA, "b312": B312_SHA, "b314": B314_SHA},
        "ring": "ConjugateInvariant", "chart": ci_chart(), "q": q, "p": [], "evaluation_key_bytes": 0,
        "primitive_root_witnesses": [root_witness(prime, ROOT_ORDER) for prime in q],
        "first_layer_drop_target": int(ideal_first_drop), "first_layer_drop_delta": first_drop - ideal_first_drop.numerator,
        "physical_drops_in_order": [first_drop, second_drop], "score_center": list(CENTERS), "square_center": center,
        "scale_tags": list(map(str, new_scales)), "squared_physical_scale": str(new_scales[4]**2),
        "tag_ratios_vs_b312": [str(a/b) for a, b in zip(new_scales, baseline_scales, strict=True)],
        "fixed_absolute_input_error_ratio": str(baseline_scales[0]/new_scales[0]),
        "ordinary_table_screen": table, "projected_packet_bytes": packet(LARGE_N, q, 2, 3),
        "wire_prime_widths": [(prime-1).bit_length() for prime in q],
        "baseline_packet_bytes": packet(N, baseline_q, 2, 3), "stage_limb_tensor_products": [360, 240, 45],
        "guard_rows": new, "failed_guards": failed,
        "strict_ideal_admission": table["within_table_ceiling"] and not failed,
        "native_execution": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(REPORT.read_text() == rendered, "archived B317 scout changed")
        print(f"Verified {REPORT.relative_to(ROOT)}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
