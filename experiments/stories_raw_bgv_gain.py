"""Exact approximate-image bounds on the audited F40 attention waveform."""

import argparse
from bisect import bisect_left, bisect_right
from fractions import Fraction
from functools import reduce
from hashlib import sha256
import json
from math import ceil, factorial, floor, gcd
from pathlib import Path
import platform
from statistics import median
from struct import pack

from experiments.stories_nibble_table_fold import prime64
from experiments.stories_projection_ingress import ROOT, integer_dot, preparation


BENCH = ROOT / "benchmarks"
CHECKPOINT = ROOT.parent / "prune-fhe/build/session-v2/assets/stories260K.bin"
SPEC = ROOT / "research/batches/169-raw-bgv-gain.md"
PREVIEW_SPEC = Path(__file__).with_name("freeze.md")
RECEIPT = BENCH / "batch-169-raw-bgv-gain.json"
T = 70368744570881
F40 = 1 << 40
EPS = Fraction(9, 100_000)
OUTPUT_GATE = Fraction(1, 2_000)
FEATURE_SCALE = 1 << 13
H = 1 << 35
BITS = (14, 17, 20, 23, 26, 29, 31)
CUTOFFS = range(1, 19)


def artifact(path):
    raw = (BENCH / path).read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def freeze_sha():
    path = SPEC if SPEC.is_file() else PREVIEW_SPEC
    spec = path.read_bytes().split(b"\n## Decision\n", 1)[0]
    return sha256(spec.rstrip() + b"\n").hexdigest()


def tail_bounds(k):
    exp_lower = sum(Fraction(k**i, factorial(i)) for i in range(81))
    lo = Fraction(1, 2) - 1 / (1 + exp_lower) - EPS
    hi = Fraction(1, 2) + EPS
    assert lo > EPS
    return lo, hi


TAILS = {k: tail_bounds(k) for k in CUTOFFS}


def case_record(words, diffs_gcd, search):
    low, high = int(words[0]), int(words[-1])
    assert -T // 2 < low < 0 < high < T // 2
    witness_nodes = [low]
    for raw in words:
        current = int(raw)
        if current - witness_nodes[-1] >= H:
            witness_nodes.append(current)
            if len(witness_nodes) == 256:
                break
    assert gcd(diffs_gcd, T) == 1
    tails = {k: {"positive": len(words) - search(F40 * k, "left"),
                 "negative": search(-F40 * k, "right")} for k in CUTOFFS}
    assert tails[1]["positive"] and tails[1]["negative"]
    return {"range": [low, high], "distinct": len(words), "gcd_of_raw_differences": diffs_gcd,
            "spaced_actual_nodes": witness_nodes, "distinct_tail_counts": tails}


def small_case(rows):
    words = sorted(set(rows))
    differences = (b - a for a, b in zip(words, words[1:]))
    def search(boundary, side):
        return (bisect_left if side == "left" else bisect_right)(words, boundary)
    return case_record(words, reduce(gcd, differences), search)


def prepare_case(np, rows):
    words = np.unique(rows.reshape(-1))
    differences = np.diff(words)
    assert int(differences.sum(dtype=np.int64)) == int(words[-1]) - int(words[0])
    def search(boundary, side):
        return int(np.searchsorted(words, boundary, side=side))
    return case_record(words, int(np.gcd.reduce(differences)), search)


def tail_image_bound(case, scale, contiguous, upper_scale=False):
    options = []
    for k, (lo, hi) in TAILS.items():
        start, end = ceil(scale * lo), floor(scale * hi)
        width = floor(scale * (hi - lo)) + 1 if upper_scale else end - start + 1
        assert 0 < start <= end <= T // 2
        assert start > floor(scale * EPS)
        mn, mx = case["range"]
        for direction, side in ((1, "positive"), (-1, "negative")):
            extent = mx if direction == 1 else -mn
            n = max(0, extent - k * F40 + 1) if contiguous else case["distinct_tail_counts"][k][side]
            if n:
                d = (n + width - 1) // width
                codes = [start, end] if direction == 1 else [-end, -start]
                proof = {"degree_lower_bound": d, "multiplicative_depth_lower_bound": (d - 1).bit_length(),
                         "direction": side, "integer_cutoff": k, "distinct_tail_inputs": n,
                         "allowed_output_code_count_upper": width,
                         "opposite_sign_reference_word": mn if direction == 1 else mx}
                if not upper_scale:
                    proof["output_codes"] = codes
                options.append(proof)
    return max(options, key=lambda x: (x["degree_lower_bound"], x["distinct_tail_inputs"]))


def minimum_scale_for_depth(case, depth, contiguous):
    bounds = []
    for k, (lo, hi) in TAILS.items():
        mn, mx = case["range"]
        if contiguous:
            n = max(0, max(mx, -mn) - k * F40 + 1)
        else:
            n = max(case["distinct_tail_counts"][k].values())
        degree = 1 << depth
        w = (n + degree - 1) // degree
        need = ceil((w - 1) / (hi - lo)) if w else 0
        bounds.append((need, k, n, w))
    scale, cutoff, n, widths = max(bounds)
    return {"maximum_depth": depth, "minimum_scale_needed": scale, "cutoff": cutoff,
            "distinct_tail_words": n, "necessary_output_code_count": widths}


def attach_bounds(case, max_scale):
    for key, contiguous in (("actual", False), ("complete_interval", True)):
        case[key] = {str(bits): tail_image_bound(case, 1 << bits, contiguous) for bits in BITS}
        case[key]["even_at_upper_scale"] = tail_image_bound(case, max_scale, contiguous)
        case[key]["any_scale_up_to_ceiling"] = tail_image_bound(case, max_scale, contiguous, upper_scale=True)
        case[key]["needed_scale_for_depth"] = [minimum_scale_for_depth(case, depth, contiguous)
                                                for depth in (5, 6, 7, 8, 9, 10, 12)]
    return case


def native_key_budget(gain_depth):
    # Declared evaluate-gain-then-value rescale schedule. One dot, gain
    # layers, then the value product at Q0. Actual noise may change this.
    level = gain_depth + 2
    rows = level + 1
    n = 16384
    coeff = 2 * n * 8 * rows * (rows + 1)
    def key_wire(cap):
        nrows = cap + 1
        return 32 + nrows * (16 + 2 * (16 + (nrows + 1) * (n * 8 + 8)))
    wire = key_wire(level)
    return {"gain_depth_lower_bound": gain_depth, "top_level": level,
            "one_full_prefix_one_p_relin_coefficient_bytes": coeff,
            "one_full_prefix_one_p_relin_serialized_bytes_model": wire,
            "with_one_post_dot_rotation_serialized_bytes_model": wire + key_wire(level - 1)}


def fold_scale_limit(b158):
    witnesses = b158["records"][0]["range_witnesses"]
    witness = max(witnesses, key=lambda row: abs(float.fromhex(row["target_binary64"])))
    abs_target = abs(Fraction(float.fromhex(witness["target_binary64"])))
    max_scale = floor(Fraction(T // 2, FEATURE_SCALE) / (abs_target - OUTPUT_GATE))
    assert Fraction(T // 2, FEATURE_SCALE * (max_scale + 1)) < abs_target - OUTPUT_GATE
    return {"upper_scale": max_scale, "target_binary64": witness["target_binary64"],
            "witness_coordinate": witness["coordinate"]}


def no_wrap_witnesses(fixture, max_scale):
    bound = 2 * max_scale * (Fraction(1, 2) + EPS)
    witnesses = []
    for head in range(8):
        negative, positive = [], []
        for lane, row in enumerate(fixture["pairs"]):
            gap = row["new_gap_f40"][head]
            if gap <= -F40:
                negative.append((gap, lane))
            if gap >= F40:
                positive.append((gap, lane))
        lo, hi = min(negative), max(positive)
        difference = hi[0] - lo[0]
        assert difference > bound
        prime_witness = next(((a, b) for a in sorted(negative) for b in sorted(positive, reverse=True)
                              if prime64(b[0] - a[0])), None)
        proof = {"head": head, "lanes": [lo[1], hi[1]], "words": [lo[0], hi[0]], "difference": difference}
        if prime_witness is not None:
            (a, i), (b, j) = prime_witness
            assert b - a > bound
            proof["prime_difference_witness"] = {"lanes": [i, j], "words": [a, b], "prime": b - a}
        witnesses.append(proof)
    assert any("prime_difference_witness" in row for row in witnesses)
    return {"maximum_allowed_numerator_difference": str(bound), "minimal_pair_checks": witnesses}


def modular_p47(source, archive, archive_sha):
    selected = archive["selected_ckks"]
    coefficients = selected["coefficients"]
    radii = selected["radii"]
    assert radii == source["radii"] and all(type(r) is int for r in radii)
    layout = b"".join(pack("<d", v) for poly in coefficients for v in poly)
    assert selected["degree"] == 47 and sha256(layout).hexdigest() == selected["coefficients_sha256_f64le"]
    def as_residue(value):
        r = Fraction(value)
        return r.numerator * pow(r.denominator, -1, T) % T
    residues = [[as_residue(c) for c in row] for row in coefficients]
    normalized = [pow(F40 * r, -1, T) for r in radii]
    outputs = []
    for lane, data in enumerate(source["pairs"]):
        for head, raw in enumerate(data["new_gap_f40"]):
            x = raw * normalized[head] % T
            c = residues[head]
            total = (c[0] + c[1] * x) % T
            before, current = 1, x
            for j in range(2, 48):
                before, current = current, (2 * x * current - before) % T
                total = (total + c[j] * current) % T
            outputs.append((lane, head, raw, total))
    scales = []
    for bits in (17, 30):
        scale = 1 << bits
        cap = floor(scale * (Fraction(1, 2) + EPS))
        bad = []
        for lane, head, raw, total in outputs:
            y = ((scale * total + T // 2) % T) - T // 2
            if abs(y) > cap:
                bad.append((lane, head, raw, y))
        assert bad
        lane, head, raw, y = max(bad, key=lambda v: abs(v[-1]))
        scales.append({"scale_bits": bits, "gain_outputs": len(outputs), "outside_range": len(bad),
                       "max_accepted_absolute_code": cap,
                       "worst_witness": {"lane": lane, "head": head, "input_word": raw, "centered_code": y}})
    return {"archive_sha256": archive_sha, "coefficients_sha256_f64le": selected["coefficients_sha256_f64le"],
            "scales": scales}


def load_archives():
    source, source_sha = artifact("batch-154-projection-fixture.json")
    b158, b158_sha = artifact("batch-158-direct-gain-envelope.json")
    b154, b154_sha = artifact("batch-154-projection-diagnostic-raw.json")
    b167, b167_sha = artifact("batch-167-weighted-comparison-raw.json")
    bridge, bridge_sha = artifact("batches-165-166-slot-transport-replay.json")
    archive, archive_sha = artifact("batch-089-two-token-lut.json")
    assert archive_sha == b154["archive_sha256"] == source["b089_sha256"] == b167["archive_sha256"]
    assert T % 32768 == 1 and prime64(T)
    assert len(source["pairs"]) == 32
    fingerprints = {"B089_polynomial": archive_sha, "B154_fixture": source_sha, "B154_trial": b154_sha,
                    "B158_forecast": b158_sha, "B167_trial": b167_sha, "B166_replay": bridge_sha,
                    "checkpoint": b158["checkpoint_sha256"], "actual_words": b158["wide_f40_sha256_le_i64"],
                    "replay_script": sha256(Path(__file__).read_bytes()).hexdigest()}
    ceiling = fold_scale_limit(b158)
    roster_words = list(zip(*(data["new_gap_f40"] for data in source["pairs"]), strict=True))
    measured = {"shared": attach_bounds(small_case(m for row in roster_words for m in row), ceiling["upper_scale"]),
                "heads": [attach_bounds(small_case(row), ceiling["upper_scale"]) for row in roster_words]}
    q154 = [a["packet"]["online_process_cpu_ns"] for b in b154["draws"] for a in b["arms"] if "composed" in a["arm"]]
    weighted = [a for block in b167["draws"] for a in block if "weighted" in a["arm"]]
    assert len(q154) == len(weighted) == 4
    bank167 = [x["key_bank"]["bytes"] for x in weighted]
    assert len(set(bank167)) == 1
    assert median(q154) == bridge["ckks_complete_cpu_ns"]
    projection = bridge["projected_consumer_caps"]
    incumbents = {"B154": {"median_diagnostic_cpu_ns": median(q154), "serialized_key_bank": bridge["ckks_complete_keys"]},
                  "B167_weighted": {"median_diagnostic_cpu_ns": median(x["packet"]["online_process_cpu_ns"] for x in weighted),
                                    "serialized_key_bank": bank167[0]},
                  "B166_short_transport_only": {"median_diagnostic_cpu_ns": median(
                      x["online_process_cpu_ns"] for x in projection["observations"]),
                      "serialized_key_bank": projection["active_key_bytes"]}}
    return source, b158, measured, ceiling, fingerprints, incumbents, modular_p47(source, archive, archive_sha)


def native_models(full):
    finite_head = max(x["actual"]["17"]["multiplicative_depth_lower_bound"] for x in full["heads"])
    interval_at_ceiling = max(x["complete_interval"]["any_scale_up_to_ceiling"]["multiplicative_depth_lower_bound"]
                              for x in full["heads"])
    return {"ordinary_f17_per_head": native_key_budget(finite_head),
            "ordinary_interval_per_head_at_max_scale": native_key_budget(interval_at_ceiling)}


def validate_json(evidence):
    source, b158, measured, ceiling, fingerprints, incumbents, modular = load_archives()
    assert evidence["field"] == T and evidence["epsilon"] == str(EPS)
    assert evidence["bound_inputs"] == fingerprints and evidence["frozen_spec_sha256"] == freeze_sha()
    assert evidence["final_f13_scale_ceiling"] == ceiling and evidence["incumbents"] == incumbents
    assert evidence["modular_p47"] == modular and evidence["rows"] == json.loads(json.dumps(measured))
    full = evidence["full_waveform"]
    heads = full["heads"]
    assert len(heads) == 8 and full["shared"]["range"] == b158["wide_f40_range"]
    for case in [full["shared"], *heads]:
        recalculated = dict(case)
        recalculated["distinct_tail_counts"] = {int(k): v for k, v in case["distinct_tail_counts"].items()}
        assert json.loads(json.dumps(attach_bounds(recalculated, ceiling["upper_scale"]))) == case
        assert all(a + H <= b for a, b in zip(case["spaced_actual_nodes"], case["spaced_actual_nodes"][1:]))
        for side in ("positive", "negative"):
            counts = [case["distinct_tail_counts"][str(k)][side] for k in CUTOFFS]
            assert all(0 <= b <= a <= case["distinct"] for a, b in zip(counts, counts[1:]))
    for k in CUTOFFS:
        for side in ("positive", "negative"):
            per_head = [row["distinct_tail_counts"][str(k)][side] for row in heads]
            shared = full["shared"]["distinct_tail_counts"][str(k)][side]
            assert max(per_head) <= shared <= sum(per_head)
    assert evidence["models"] == native_models(full)
    no_wrap = evidence["no_wrap"]
    assert no_wrap["two_word_all_degrees"] == no_wrap_witnesses(source, ceiling["upper_scale"])
    leading_bound = (2 * ceiling["upper_scale"] * (Fraction(1, 2) + EPS)) / H
    assert no_wrap["minimum_spacing_F40_words"] == H
    assert no_wrap["max_allowed_num_leading_coeff_bound"] == str(leading_bound) and leading_bound < 1
    assert no_wrap["qualifying_degrees_by_actual_head"] == [len(x["spaced_actual_nodes"]) - 1 for x in heads]
    width = evidence["finite_f13_fold_width"]
    assert width["scale"] == 1 << 30
    assert width["integer_magnitude_bound"] == ceil((1 + 2 * EPS) * width["max_per_feature_sum_of_head_caps"] * width["scale"])
    assert width["integer_magnitude_bound"] < T // 2


def scan(checkpoint):
    source, _, measured, ceiling, fingerprints, incumbents, modular = load_archives()
    np, arrays, projected, _, _, _ = preparation(checkpoint)
    _, words = integer_dot(np, arrays, 20)
    digest = sha256(words.astype("<i8").tobytes()).hexdigest()
    assert words.shape == (8, 512, 512) and digest == fingerprints["actual_words"]
    assert sha256(checkpoint.read_bytes()).hexdigest() == fingerprints["checkpoint"]
    fixture_words = np.asarray([data["new_gap_f40"] for data in source["pairs"]], dtype=np.int64).T
    expected_words = np.stack([words[:, *data["tokens"]] for data in source["pairs"]], axis=1)
    assert np.array_equal(expected_words, fixture_words)
    max_scale = ceiling["upper_scale"]
    leading_coefficient_max = (2 * max_scale * (Fraction(1, 2) + EPS)) / H
    assert leading_coefficient_max < 1
    full = {"shared": prepare_case(np, words), "heads": [prepare_case(np, row) for row in words]}
    attach_bounds(full["shared"], max_scale)
    for row in full["heads"]:
        attach_bounds(row, max_scale)
    unary = np.rint(np.ldexp(projected, 13)).astype(np.int64)
    per_feature = np.abs(unary).max(axis=1).sum(axis=0)
    cap = int(per_feature.max())
    per_feature_bound = ceil((1 + 2 * EPS) * cap * (1 << 30))
    assert per_feature_bound < T // 2
    return {"schema": "mollu/batch-169/raw-bgv-gain/v1", "frozen_base": "ef19cce",
            "frozen_spec_sha256": freeze_sha(), "bound_inputs": fingerprints,
            "python": platform.python_version(), "numpy": np.__version__, "field": T,
            "epsilon": str(EPS), "rows": measured, "full_waveform": full,
            "final_f13_scale_ceiling": ceiling,
            "no_wrap": {"minimum_spacing_F40_words": H, "max_allowed_num_leading_coeff_bound": str(leading_coefficient_max),
                        "qualifying_degrees_by_actual_head": [len(x["spaced_actual_nodes"]) - 1 for x in full["heads"]],
                        "two_word_all_degrees": no_wrap_witnesses(source, max_scale)},
            "finite_f13_fold_width": {"scale": 1 << 30, "max_per_feature_sum_of_head_caps": cap,
                                       "witness_feature": int(per_feature.argmax()),
                                       "integer_magnitude_bound": per_feature_bound},
            "modular_p47": modular, "models": native_models(full), "incumbents": incumbents}


def main():
    if not __debug__:
        raise RuntimeError("B169 requires enabled assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, nargs="?", const=RECEIPT,
                        help="replay exact arithmetic from an archived receipt, without rescanning the checkpoint")
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.verify is not None:
        validate_json(json.loads(args.verify.read_bytes()))
        print("B169 archived arithmetic and tracked roster verified; full checkpoint scan is separate")
        return
    evidence = json.dumps(scan(args.checkpoint), sort_keys=True, indent=2) + "\n"
    validate_json(json.loads(evidence))
    if args.output is not None:
        args.output.write_text(evidence)
    else:
        print(evidence, end="")


if __name__ == "__main__":
    main()
