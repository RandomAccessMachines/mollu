"""Check the one-convolution geometry and rounded projection on Stories260K."""

import argparse
from hashlib import sha256
from itertools import permutations, product
import json
from math import isclose, isfinite
from pathlib import Path
import struct


CHECKPOINT_WEIGHTS = "c266b296ab25327db55c088bc9ce93411e606786c74499e2170cee2e6e70c9aa"
BASELINE_PATH = Path("benchmarks/batch-061-stories-ffn-ci-comparison.json")
BASELINE_HASH = "853dfaa3d85e1451e4dc46285ba28f8fc9a5024ed4001cf896b1cfbe38680254"
DEGREE, BATCH, INPUTS, HIDDEN = 16384, 32, 64, 172
SCALES = (4, 8, 16, 32, 64, 128, 256)
RESERVE = (0.04, 0.12)
ERROR_REGRESSION_ABS_TOL = 2e-10


def digest(raw):
    return sha256(raw).hexdigest()


def fp32_classes(raw, gate_offset, up_offset, count):
    gate = struct.unpack_from(f"<{count}I", raw, 4 * gate_offset)
    up = struct.unpack_from(f"<{count}I", raw, 4 * up_offset)
    sign = 1 << 31
    magnitude = sign - 1
    pairs = set()
    for g, u in zip(gate, up, strict=True):
        g_abs, u_abs = g & magnitude, u & magnitude
        if g_abs >= 0x7F800000 or u_abs >= 0x7F800000:
            raise ValueError("nonfinite weight")
        if g_abs or u_abs:
            flip = (g if g_abs else u) & sign
            pairs.add((g ^ flip if g_abs else 0, u ^ flip if u_abs else 0))
    return {
        "gate_real_classes": len({word & magnitude for word in gate if word & magnitude}),
        "up_real_classes": len({word & magnitude for word in up if word & magnitude}),
        "combined_real_classes": len({word & magnitude for word in gate + up if word & magnitude}),
        "fused_pair_classes": len(pairs),
        "sorted_pair_code_sha256": digest(b"".join(struct.pack("<II", *pair) for pair in sorted(pairs))),
    }


def assigned_polynomial(n, source, target, shifts, weights, *, allow_independent_signs=False):
    coefficients = {}
    for (b, u), (c, v) in product(enumerate(shifts), repeat=2):
        for j, y in enumerate(target):
            for i, x in enumerate(source):
                out, inp = (y + u) % n, (x + v) % n
                coefficient = (out - inp) % n
                weight = weights[j][i] if b == c else 0
                if allow_independent_signs:
                    # Relax all edge signs. An inconsistency now excludes every monomial sign assignment.
                    required = abs(weight)
                else:
                    required = -weight if out < inp else weight
                if coefficients.setdefault(coefficient, required) != required:
                    return None
    return [coefficients.get(i, 0) for i in range(n)]


def small_witness():
    weights = ((1, 2), (3, 4))
    examined = 0
    for shift in range(1, 7):
        offsets = [pair for pair in permutations(range(7), 2)
                   if len(set(pair) | {(x + shift) % 7 for x in pair}) == 4]
        for source, target in product(offsets, repeat=2):
            examined += 1
            if assigned_polynomial(7, source, target, (0, shift), weights,
                                   allow_independent_signs=True) is not None:
                raise ValueError("found a degree-seven layout for four signed weight classes")
    source, target, shifts = (1, 0), (1, 3), (0, 4)
    polynomial = assigned_polynomial(8, source, target, shifts, weights)
    if polynomial != [1, 2, 3, 4, 0, 0, 0, 0]:
        raise ValueError("degree-eight witness incorrect")
    return {"degree_seven_layouts_tested": examined, "degree_seven_solutions_even_with_relaxed_signs": 0,
            "degree_eight": {"source": source, "target": target,
                             "shifts": shifts, "polynomial": polynomial}}


def exact(path):
    manifest_raw = path.read_bytes()
    manifest = json.loads(manifest_raw)
    record = manifest["weights"]
    raw = (path.parent / record["file"]).read_bytes()
    if (record["sha256"] != CHECKPOINT_WEIGHTS or digest(raw) != CHECKPOINT_WEIGHTS
            or record["dtype"] != "<f4"
            or record["fields"]["w1"] != {"offset": 64, "shape": [HIDDEN, INPUTS]}
            or record["fields"]["w3"] != {"offset": 11072, "shape": [HIDDEN, INPUTS]}):
        raise ValueError("incorrect pinned Stories260K weights or layout")
    counts = fp32_classes(raw, 64, 11072, HIDDEN * INPUTS)
    needed = BATCH * counts["fused_pair_classes"]
    dyadic = 1 << (needed - 1).bit_length()
    native_floor = 2 * dyadic * 8
    min_bits = (2 * dyadic + 1).bit_length()
    baseline = BASELINE_PATH.read_bytes()
    if digest(baseline) != BASELINE_HASH:
        raise ValueError("changed comparison receipt")
    measured = json.loads(baseline)["arms"]["complex-step-real-blocked-eight"]
    return {
        "manifest_sha256": digest(manifest_raw), "weights_sha256": CHECKPOINT_WEIGHTS,
        "queries": BATCH, "inputs": INPUTS, "hidden_pairs": HIDDEN, **counts,
        "necessary_degree": needed, "minimum_dyadic_degree": dyadic,
        "one_limb_request_native_coefficient_floor_bytes": native_floor,
        "one_limb_request_tight_ntt_coefficient_floor_bytes": 2 * dyadic * min_bits // 8,
        "comparator_degree": DEGREE, "classes_at_comparator_degree": DEGREE // BATCH,
        "comparator_complete_request_reply_bytes": measured["request_plus_reply_bytes"],
        "comparator_receipt_sha256": BASELINE_HASH, "small_witness": small_witness(),
    }


def rounded_classes(gate, up):
    classes = set()
    for g, u in zip(gate.ravel(), up.ravel(), strict=True):
        if g or u:
            classes.add((-int(g), -int(u)) if (g < 0 or (g == 0 and u < 0)) else (int(g), int(u)))
    return len(classes)


def screen(calibration, heldout, geometry):
    import numpy as np

    from experiments.stories_ffn_degree_eight import PROMPTS, PROMPTS_HASH
    from experiments.stories_ffn_screen import errors, read_capture, reference

    old, old_sha, cal, weights = read_capture(calibration)
    _, _, _, cal_expected, _ = reference(cal, weights)
    cal_x, cal_y = cal["x"][:256], cal_expected[:256]
    gates = {scale: np.rint(weights["w1"] * scale).astype(np.int64) for scale in SCALES}
    ups = {scale: np.rint(weights["w3"] * scale).astype(np.int64) for scale in SCALES}
    cal_g = {scale: cal_x @ (w / scale).T for scale, w in gates.items()}
    cal_u = {scale: cal_x @ (w / scale).T for scale, w in ups.items()}

    def score(g, u, expected):
        estimate = (g * u / (1 + np.exp(-g))) @ weights["w2"].T
        return errors(estimate, expected)

    cells = []
    for sg, su in product(SCALES, repeat=2):
        classes = rounded_classes(gates[sg], ups[su])
        metrics = score(cal_g[sg], cal_u[su], cal_y)
        cells.append({"gate_scale": sg, "up_scale": su, "classes": classes,
                      "calibration": metrics,
                      "calibration_reserve_passes": (metrics["aggregate"] <= RESERVE[0]
                                                     and metrics["worst_row"] <= RESERVE[1])})

    def risk(cell):
        metrics = cell["calibration"]
        return (max(metrics["aggregate"] / RESERVE[0], metrics["worst_row"] / RESERVE[1]),
                cell["gate_scale"], cell["up_scale"])

    in_cap = [cell for cell in cells if 0 < cell["classes"] <= geometry["classes_at_comparator_degree"]]
    passing = [cell for cell in cells if cell["calibration_reserve_passes"]]
    locked = {"best_in_capacity": min(in_cap, key=risk),
              "fewest_classes_among_reserve_passes": min(passing, key=lambda row: (row["classes"], *risk(row)))}
    new, new_sha, test, consistent_weights = read_capture(heldout, PROMPTS, PROMPTS_HASH)
    if old["weights"]["sha256"] != new["weights"]["sha256"] or old_sha != geometry["manifest_sha256"]:
        raise ValueError("capture lineage differs")
    _, _, _, test_expected, _ = reference(test, consistent_weights)
    held_x, held_y = test["x"][256:], test_expected[256:]
    for result in locked.values():
        sg, su = result["gate_scale"], result["up_scale"]
        result["heldout"] = score(held_x @ (gates[sg] / sg).T, held_x @ (ups[su] / su).T, held_y)
    return {"calibration_trace_sha256": old["trace"]["sha256"],
            "heldout_manifest_sha256": new_sha, "heldout_trace_sha256": new["trace"]["sha256"],
            "rows_per_split": len(held_x), "cells": cells,
            "in_capacity": len(in_cap), "in_capacity_reserve_passes": sum(
                row["calibration_reserve_passes"] for row in in_cap),
            "selected": {key: [row["gate_scale"], row["up_scale"]] for key, row in locked.items()}}


def compare(new, old, key=None):
    if isinstance(new, dict) and isinstance(old, dict) and new.keys() == old.keys():
        for child, value in new.items():
            compare(value, old[child], child)
    elif isinstance(new, list) and isinstance(old, list) and len(new) == len(old):
        for value, expected in zip(new, old, strict=True):
            compare(value, expected, key)
    elif (key in ("aggregate", "worst_row") and isinstance(new, float) and isinstance(old, float)
          and isfinite(new) and isfinite(old)
          and isclose(new, old, abs_tol=ERROR_REGRESSION_ABS_TOL, rel_tol=0)):
        return
    elif new != old or (key in ("aggregate", "worst_row") and not isfinite(new)):
        raise ValueError(f"replay differs at {key}: {new!r} versus {old!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    sub.add_parser("self-test")
    for mode in ("exact", "replay"):
        command = sub.add_parser(mode)
        command.add_argument("calibration", type=Path)
        command.add_argument("--check", type=Path)
        if mode == "replay":
            command.add_argument("heldout", type=Path)
    args = parser.parse_args()
    if args.mode == "self-test":
        raw = struct.pack("<8f", 1, -1, -0.0, 0, -2, 2, -3, 3)
        if fp32_classes(raw, 0, 4, 4)["fused_pair_classes"] != 2:
            raise ValueError("signed pair canonicalization failed")
        small_witness()
        return
    geometry = exact(args.calibration)
    if args.mode == "exact":
        record = {"exact": geometry}
    else:
        record = {"schema": "mollu/batch-066/stories-ffn-convolution-footprint/v1",
                  "exact": geometry, "quantized": screen(args.calibration, args.heldout, geometry)}
    # Normalize tuples to JSON arrays before comparing the recorded shape.
    encoded = json.dumps(record, indent=2, allow_nan=False) + "\n"
    if args.check:
        expected = json.loads(args.check.read_text())
        compare(json.loads(encoded), {"exact": expected["exact"]} if args.mode == "exact" else expected)
    print(encoded, end="")


if __name__ == "__main__":
    main()
