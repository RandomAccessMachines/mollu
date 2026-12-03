"""Replay the packed gate comparisons and the two rejected BGV pilots."""

from collections import Counter
from fractions import Fraction
import json
import math
from pathlib import Path
import re
from statistics import median

from experiments.stories_terminal_packed_attention import (
    B089,
    ROOT,
    SOURCE,
    digest,
    load,
    verify_fixture,
)


BENCH = ROOT / "benchmarks"
FIXTURE = BENCH / "batch-132-terminal-packed-attention-fixture.json"
GATE = 1 / 2000
PLANS = {
    "standard": (15, "standard", 32, 64),
    "split_queries": (14, "standard", 16, 64),
    "split_features": (14, "standard", 32, 32),
    "native_real": (14, "conjugate_invariant", 32, 64),
    "paired_complex": (14, "standard", 32, 32),
}
TIMERS = ("preparation_process_cpu_ns", "preparation_wall_ns",
          "online_process_cpu_ns", "online_wall_ns", "online_allocated_bytes")


def need(condition, label):
    if not condition:
        raise ValueError(label)


def hex_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)


def run_header(raw, schema, hashes):
    need(raw["schema"] == schema and raw["archive_sha256"] == digest(B089)
         and raw["fixture_sha256"] == digest(FIXTURE)
         and hex_digest(raw["binary_sha256"])
         and (raw["gomaxprocs"], raw["gogc"], raw["gomemlimit"]) == (2, "100", "2000MiB"),
         "type, fixture, binary digest or environment mismatch")
    need(hashes and all(Path(k).name == k and digest(SOURCE / k) == v for k, v in hashes.items()),
         "mismatched benchmark source")


def wire(entry, label, degree, level, seen):
    bound = degree * 16 * (level + 1) if level is not None else 0
    need(entry["name"] == label and entry["bytes"] > bound and hex_digest(entry["sha256"])
         and entry["sha256"] not in seen, "invalid or duplicated serialized artifact")
    seen.add(entry["sha256"])
    return entry["bytes"]


def close_value(x, y):
    return math.isclose(x, y, rel_tol=5e-12, abs_tol=5e-15)


def ckks_packet(block, kind, rows, seen):
    plan, r = block["plan"], block[kind]
    n, ring, lanes, panel = PLANS[plan["name"]]
    complex_pair = plan["name"] == "paired_complex"
    degree, stride = 1 << n, lanes * panel
    slots = degree if ring == "conjugate_invariant" else degree // 2
    rows = rows if kind == "packet" else rows[:1]
    groups = 32 // lanes
    plates = 1 if complex_pair else 64 // panel
    need(all(r[k] > 0 for k in TIMERS) and r["online_gc_cycles"] >= 0 and r["output_gate"],
         "missing measurement or failed CKKS packet")
    wire_plan = ([('gap', 7)] + [('difference', 1), ('mean', 0)] * plates) * groups
    request = sum(wire(x, label, degree, level, seen)
                  for x, (label, level) in zip(r["request"], wire_plan, strict=True))
    reply, peak = 0, 0.0
    positions = [(q, f) for q in range(0, 32, lanes) for f in range(0, plates * panel, panel)]
    for y, (query, feature) in zip(r["reply"], positions, strict=True):
        need((y["first_query"], y["first_feature"]) == (query, feature)
             and (y["level"], y["degree"], y["slots_checked"]) == (0, 1, slots)
             and close_value(y["log2_scale"], 34), "invalid projected panel metadata")
        reply += wire(y["wire"], "paired_panel" if complex_pair else "panel", degree, 0, seen)
        w = y["worst_slot"]
        i = w["slot"]
        need(0 <= i < slots, "invalid witness coordinate")
        target = rows[(query + i % lanes) % len(rows)]["real_target"]
        f = feature + i % stride // lanes
        ideal = complex(target[f], target[f + 32] if complex_pair else 0)
        d = abs(complex(*w["decoded"]) - ideal)
        need(close_value(d, w["complex_error"]) and close_value(d, y["max_complex_error"]),
             "detached witness error")
        peak = max(peak, y["max_complex_error"])
    if complex_pair:
        comp = block[f"{kind}_components"]
        need(comp["checked_scalars"] == 16384 and close_value(comp["max_joint_complex_error"], peak),
             "incomplete paired-complex report")
        maxima = []
        for label, offset in (("real", 0), ("imaginary", 32)):
            w = comp[label]
            i = w["worst_slot"]
            f = offset + i % stride // lanes
            target = rows[i % lanes % len(rows)]["real_target"][f]
            need(w["feature_offset"] == offset and 0 <= i < slots and w["worst_feature"] == f
                 and target == w["expected"] and close_value(abs(w["decoded"] - target), w["max_absolute_error"]),
                 "detached component target")
            maxima.append(w["max_absolute_error"])
        peak = max(maxima)
        need(close_value(peak, comp["max_component_error"]), "inconsistent component peak")
    need(0 <= peak <= GATE, "CKKS accuracy gate")
    methods = Counter(x["method"] for x in r["operations"])
    ct_products = sum(x["method"].startswith("mul_") and "right_level" in x for x in r["operations"])
    relins = methods["mul_relin"] + methods["relin"]
    folds = groups * plates
    need((ct_products, relins, methods["rescale"], methods["rotate"])
         == (13 * groups + folds, 11 * groups + folds, 14 * groups + folds, 3 * folds),
         "unexpected polynomial or head-fold schedule")
    return {"online_ns": r["online_process_cpu_ns"], "prep_ns": r["preparation_process_cpu_ns"],
            "request_bytes": request, "reply_bytes": reply, "peak_error": peak,
            "alloc_bytes": r["online_allocated_bytes"], "wall_ns": r["online_wall_ns"]}


def ckks_comparison(path, archive, fixture, paired):
    r = load(path)
    hashes = r["package_source_sha256"] if paired else r["source_sha256"]
    slug = "137/complex-panel-control" if paired else "135/feature-panels"
    run_header(r, f"mollu/batch-{slug}/v1", hashes)
    moduli = archive["counterfactual_raw_cap_comparison"]
    need(r["q"] == moduli["hypothetical_q_for_native"][12:20] and r["p"] == [moduli["ordinary_one_p"]]
         and r["output_gate"], "incorrect realized CKKS moduli or rejected run")
    a, b, c, d, e = PLANS
    orders = [(d, e), (e, d), (d, e), (e, d)] if paired else [(a, b, d, c), (b, c, a, d), (c, d, b, a), (d, a, c, b)]
    if paired:
        need(r["unchanged_during_execution"] and r["feature_offsets"] == [0, 32]
             and r["order"] == [list(order) for order in orders], "incorrect B137 assertion")
    series = {name: [] for name in orders[0]}
    seen = set()
    for draw, order in zip(r["draws"], orders, strict=True):
        for block, name in zip(draw, order, strict=True):
            plan = block["plan"]
            n, ring, lanes, panel = PLANS[name]
            need((plan["name"], plan["log_n"], plan["ring"], plan["lanes"], plan["features_per_panel"])
                 == (name, n, ring, lanes, panel), "unbalanced order or changed plan")
            root = 1 << (n + (2 if ring == "conjugate_invariant" else 1))
            need(block["galois_elements"] == [pow(5, k * lanes * panel, root) for k in (1, 2, 4)]
                 and block["key_generation_process_cpu_ns"] > 0, "incorrect key identities")
            keys = wire(block["key_bank"], "relin_and_three_galois", 1 << n, None, seen)
            ckks_packet(block, "warmup", [fixture["warmup"]], seen)
            series[name].append({**ckks_packet(block, "packet", fixture["pairs"], seen), "key_bytes": keys})
    control, candidate = d, e if paired else c
    left, right = series[control], series[candidate]
    ratios = [Fraction(y["online_ns"], x["online_ns"]) for x, y in zip(left, right, strict=True)]
    return {"artifact_sha256": digest(path), "series": series, "control": control, "candidate": candidate,
            "online_ratios": [str(x) for x in ratios], "online_median_ratio": str(median(ratios)),
            "online_median_difference_ns": median([y["online_ns"] - x["online_ns"] for x, y in zip(left, right, strict=True)]),
            "practical_online_threshold": median(ratios) <= Fraction(19, 20) and max(ratios) < 1,
            "candidate_bank_and_packet_bytes_delta": right[0]["key_bytes"] + right[0]["request_bytes"] + right[0]["reply_bytes"]
            - left[0]["key_bytes"] - left[0]["request_bytes"] - left[0]["reply_bytes"]}


def bgv_pilot(path, expected, first_failure, widen):
    r = load(path)
    run_header(r, "mollu/batch-136/nibble-table-fold-native/v1", r["source_sha256"])
    p = expected["profile"]
    q = [p["q"][0], 576460752304439297, 576460752304832513] if widen else p["q"]
    need((r["q"], r["p"], r["t"], r["n"]) == (q, p["p"], p["plaintext_prime"], p["ring_degree"])
         and r["table_sha256"] == expected["sources_sha256"]["batch-102-categorical-cubic-fixture.json"]
         and r["mode"] == "pilot" and r["order"] == [["nibble_bgv"]] and not r["ckks"] and not r["output_gate"],
         "unexpected native BGV pilot profile or gate")
    (arm,) = r["bgv"]
    material = {x["galois_element"]: x["level"] for x in arm["galois_material"]}
    expected_caps = {2 * r["n"] - 1 if d == "row_swap" else pow(5, d, 2 * r["n"]): l
                     for l, keys in enumerate(p["rotation_keys_by_max_q_level"]) for d in keys}
    need(material == expected_caps and len(material) == len(arm["galois_material"])
         and arm["prepared_public_coefficient_bytes"] == (16 * 4 + 1) * 8 * r["n"],
         "mismatched BGV key or public operand accounting")
    seen = set()
    keys = wire(arm["key_bank"], "relin_and_galois", r["n"], None, seen)
    outcomes = {}
    for kind, exact in (("warmup", "repeated_warmup"), ("packet", "full_packet")):
        h = arm[kind]
        stages = h["stage_observations"]
        names = [x["stage"] for x in stages]
        need(names == ["low_map", "selected_before_rescale", "selected", "coefficients", "weighted_raw", "weighted_after_relin",
                       "weighted", "head_with_mean", "head_local", "head_masked", "both_rows", "output"]
             and all(x["checked_slots"] == r["n"] for x in stages) and h["online_process_cpu_ns"] == 0
             and not h["gate"] and h["first_failure"] == first_failure and h["max_abs_feature_error"] > GATE
             and hex_digest(h["output_residue_sha256_le_u32"])
             and h["output_residue_sha256_le_u32"] != expected[exact]["output_residue_sha256_le_u32"],
             "BGV rejected output no longer matches its evidence")
        mismatch = next(x for x in stages if x["mismatches"])
        need(mismatch["stage"] == first_failure and mismatch["mismatches"] == r["n"], "unexpected first failure")
        basis = math.prod(q[:mismatch["level"] + 1])
        residual = int(mismatch["max_centered_phase_difference"])
        need(2 * (r["t"] * residual - r["t"]) > basis, "no necessary wrap at reported residual")
        labels = ["low", "high", "weight_0", "weight_1", "weight_2", "weight_3", "mean"]
        request = sum(wire(entry, label, r["n"], level, seen)
                      for entry, label, level in zip(h["request"], labels, [2, 2, 1, 1, 1, 1, 0], strict=True))
        reply = wire(h["reply"], "folded_features", r["n"], 0, seen)
        outcomes[kind] = {"first_mismatch": mismatch, "measured_over_half_modulus": str(Fraction(2 * r["t"] * residual, basis)),
                          "request_bytes": request, "reply_bytes": reply, "key_bytes": keys,
                          "last_exact": stages[names.index(first_failure) - 1]}
    return {"artifact_sha256": digest(path), "q": q, "diagnostics": outcomes}


def main():
    archive, _ = verify_fixture(FIXTURE)
    fixture = load(FIXTURE)
    oracle = load(BENCH / "batch-136-nibble-table-fold-exact.json")
    results = {
        "schema": "mollu/batches-135-137/packed-gate-replay/v1",
        "feature_panels": ckks_comparison(BENCH / "batch-135-feature-panels-raw.json", archive, fixture, False),
        "nibble_pilot": bgv_pilot(BENCH / "batch-136-nibble-table-fold-pilot.json", oracle, "weighted_raw", False),
        "nibble_wider_pilot": bgv_pilot(BENCH / "batch-136-nibble-table-fold-wider-pilot.json", oracle, "head_local", True),
        "paired_complex": ckks_comparison(BENCH / "batch-137-complex-panel-control-raw.json", archive, fixture, True),
    }
    print(json.dumps(results, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
