"""Exact held-out calibration and prefix audit for the live classifier square."""

import argparse
from collections import Counter
from fractions import Fraction as F
from gzip import decompress
from hashlib import sha256
from math import prod
import json
from pathlib import Path
from zipfile import ZipFile

from experiments import replay_b319_ci_n8192 as b319
from experiments import replay_b321_bgv_native_sparse as b321
from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.stories_b301_full_occupancy_bgv import JOINT, MODEL, ROOT, T, centered, pinned, point_layer
from experiments.two_stage_digits import ARCHIVE_SHA256, DATASET, digest


SPEC = ROOT / "research/batches/336-live-score-calibration-spec.md"
RESULT = ROOT / "benchmarks/batch-336-live-score-calibration.json"
ARCHIVE = ROOT / ".check/b040/optdigits.zip"
SCORE_UNIT = 1 << 12
COEFFICIENT_UNIT = 1 << 12
N = 8192
RIDGE = (F(1, 4), F(1), F(4), F(16), F(64))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def read_split(archive, model):
    require(file_sha256(archive) == ARCHIVE_SHA256, "Optdigits archive SHA differs")
    with ZipFile(archive) as f:
        train, test = [[[int(x) for x in line.split(b",")] for line in f.read(DATASET[k]).splitlines()]
                       for k in ("train", "test")]
    fit, validation = [r for i, r in enumerate(train) if i % 5], train[::5]
    sets = (fit, validation, test)
    for k, rows in zip(("fit", "calibration", "test"), sets, strict=True):
        require(len(rows) == model["training"][k+"_rows"] and digest(rows) == model["training"][k+"_rows_sha256"]
                and all(len(r) == 65 and all(0 <= v <= 16 for v in r[:-1]) and 0 <= r[-1] < 10 for r in rows),
                f"wrong pinned {k} rows")
    return sets


def scored_cases(rows, model):
    result = []
    for case in rows:
        symbols = [(model["quantizer"]["alphabet_max"] * x + 8) // 16 for x in case[:-1]]
        hidden = point_layer(symbols, model["first"], "edge", model["first"]["centers"], True)
        result.append((hidden, point_layer(hidden, model["second"], "square", [0] * 10, False), case[-1]))
    return result


def features(scores, squared):
    return [1, *scores, (scores[0] - scores[1])**2] if squared else [1, *scores]


def normal_equations(cases, squared):
    size = 12 if squared else 11
    upper = [[0] * size for _ in range(size)]
    rhs = [[0] * 10 for _ in range(size)]
    for _, scores, y in cases:
        row = features(scores, squared)
        for j, x in enumerate(row):
            rhs[j][y] += x
            for k in range(j, size):
                upper[j][k] += x * row[k]
    gram = [[upper[min(j, k)][max(j, k)] for k in range(size)] for j in range(size)]
    return gram, rhs


def exact_fit(gram, rhs, ridge, denominators):
    width = len(gram)
    adjusted = [[F(a) + (ridge * denominators[j]**2 if i == j and j != 0 else 0)
                 for j, a in enumerate(row)] for i, row in enumerate(gram)]
    augmented = [a + list(map(F, b)) for a, b in zip(adjusted, rhs, strict=True)]
    for i in range(width):
        pivot = augmented[i][i]
        require(pivot > 0, "nonpositive pivot in ridge normal system")
        row = [v / pivot for v in augmented[i]]
        augmented[i] = row
        for j, target in enumerate(augmented):
            if j != i:
                value = target[i]
                augmented[j] = [x - value*y for x, y in zip(target, row, strict=True)]
    fitted = list(zip(*(row[width:] for row in augmented), strict=True))
    require(all(dot(a, c) == target for j, c in enumerate(fitted) for a, col in zip(adjusted, rhs, strict=True)
                for target in (col[j],)), "ridge solution differs from exact normal equations")
    return [[round(COEFFICIENT_UNIT * v * d) for v, d in zip(col, denominators, strict=True)] for col in fitted]


def plan(coefficients, denominators):
    unit = max(denominators)
    weights = [[w * (unit // d) for w, d in zip(row, denominators, strict=True)] for row in coefficients]
    return {"coefficients_f12": coefficients, "integer_affine_rows": weights, "target_denominator": unit * COEFFICIENT_UNIT}


def words(case, material):
    rows = material["integer_affine_rows"]
    return [dot(w, features(case[1], len(w) == 12)) for w in rows]


def measure(cases, material):
    unit = material["target_denominator"]
    peak, correct, outside, square = 0, 0, 0, 0
    for case in cases:
        out, label = words(case, material), case[-1]
        peak = max(peak, *map(abs, out))
        correct += max(range(10), key=out.__getitem__) == label
        outside += sum(x < 0 or x > unit for x in out)
        square += sum((v - unit * int(i == label)) ** 2 for i, v in enumerate(out))
    return {"count": len(cases), "top1": correct, "outside_0_1_scores": outside, "max_abs_numerator": peak,
            "sse_numerator": square, "loss_mean_sse": str(F(square, len(cases) * unit**2))}


def tune(splits, squared):
    fit, validation, test = splits
    denominators = [1] + [SCORE_UNIT] * 10 + ([SCORE_UNIT**2] if squared else [])
    gram, rhs = normal_equations(fit, squared)
    trials = []
    for ridge in RIDGE:
        material = plan(exact_fit(gram, rhs, ridge, denominators), denominators)
        trials.append((ridge, material, measure(validation, material)))
    ridge, selected, _ = min(trials, key=lambda row: (row[-1]["sse_numerator"], row[0]))
    selected["training_only_center_words"] = [(min(c)+max(c)) // 2 for c in
                                              zip(*(words(case, selected) for case in fit), strict=True)]
    return {"selected_ridge": str(ridge), "validation_trials": [{"ridge": str(r), **m} for r, _, m in trials],
            "held": measure(test, selected), **selected}


def quality(archive):
    metadata = pinned(MODEL)
    model = metadata["model"]
    require(model["second"]["score_scale"] == SCORE_UNIT, "incompatible original score unit")
    splits = [scored_cases(rows, model) for rows in read_split(archive, metadata)]
    require([(h, s, y) for h, s, y in splits[-1][:64]] ==
            [(x["hidden"], x["scores"], x["label"]) for x in metadata["fixture"]["held_out_cases"]],
            "archived held integer scores changed")
    baseline, joint = (tune(splits, squared) for squared in (False, True))
    original = sum(max(range(10), key=s.__getitem__) == y for _, s, y in splits[-1])
    require(original == metadata["test"]["quartic_correct"], "original held accuracy changed")
    improvement = 1 - F(joint["held"]["loss_mean_sse"]) / F(baseline["held"]["loss_mean_sse"])
    transitions = Counter()
    for case in splits[-1]:
        a, b = (max(range(10), key=words(case, arm).__getitem__) for arm in (baseline, joint))
        transitions["predictions_differ"] += a != b
        transitions["joint_fixes_score_only"] += a != case[-1] and b == case[-1]
        transitions["joint_breaks_score_only"] += a == case[-1] and b != case[-1]
    disposition = {"held_relative_loss_reduction": str(improvement), "held_original_top1": original,
                   "held_paired_top1_transitions": transitions,
                   "utility_gate": improvement >= F(1, 100) and joint["held"]["top1"] >= baseline["held"]["top1"]}
    return model, splits[-1], {"score_only": baseline, "score_and_square": joint, "utility": disposition}


def fused_heads(second, rows):
    result = {"bias": [], "linear": [], "square": []}
    for w in rows:
        taps = w[1:11]
        result["bias"].append(w[0] + dot(taps, second["bias"]))
        for k in ("linear", "square"):
            result[k].append([dot(taps, col) for col in zip(*second[k], strict=True)])
    return result


def check_centered_paths(model, held, material, bgv, ci):
    q_rows = material["integer_affine_rows"]
    frozen_joint = pinned(JOINT)
    bgv_centers = frozen_joint["envelope"]["centers"]
    ci_centers = ci["frame_binding"]["centers"]
    ci_energy_center = ci["frame_binding"]["square_center"]
    score_tag, square_tag = bgv["margin_tag"], bgv["square_tag"]
    require(score_tag**2 % T == square_tag, "BGV score and square tags disagree")
    fused = fused_heads(model["second"], q_rows + [[0, 1, -1] + [0] * 8])
    bgv_taps = [[x - w[10] for x in w[1:10]] + [w[10]] for w in q_rows]
    bgv_bias = [w[0] + dot(taps, bgv_centers) for w, taps in zip(q_rows, bgv_taps, strict=True)]
    squares = [w[11] if len(w) == 12 else 0 for w in q_rows]
    ci_bias = [w[0] + dot(w[1:11], ci_centers) + b * ci_energy_center for w, b in zip(q_rows, squares, strict=True)]
    retag = square_tag * pow(score_tag, -1, T) % T
    t_taps = [[centered(w * retag, T) for w in taps] for taps in bgv_taps]
    centers = material["training_only_center_words"]
    projections = [[] for _ in q_rows]
    align_error_peak = F(0)
    score_scale, square_scale = map(b319.parse_hex, ci["frame_binding"]["scale_hex"][-2:])
    alignment = square_scale / score_scale
    scale_factor_error = abs(F(round(alignment), 1) / alignment - 1)
    for query, case in enumerate(held):
        h, scores, _ = case
        margin = scores[0] - scores[1]
        sq = margin**2
        expected = words(case, material)
        v = point_layer(h, frozen_joint["head"], "square", bgv_centers, False)
        require([x+c for x, c in zip(v, bgv_centers, strict=True)] == [*scores[:9], sum(scores)],
                "original joint tenth head differs")
        ci_scores = [x-c for x, c in zip(scores, ci_centers, strict=True)]
        fused_values = point_layer(h, fused, "square", [0]*11, False)
        require(fused_values[-1] == margin, "fused CSE margin differs")
        for k, (w, x, b) in enumerate(zip(q_rows, expected, squares, strict=True)):
            lhs = bgv_bias[k] + dot(bgv_taps[k], v) + b * sq
            ci_plain = ci_bias[k] + dot(w[1:11], ci_scores) + b * (sq - ci_energy_center)
            require(lhs == ci_plain == fused_values[k] + b * sq == x, "joint centered or fused circuit differs")
            field = (square_tag * (bgv_bias[k] - centers[k] + b * sq) + dot(t_taps[k], (z * score_tag for z in v))) % T
            residue = field * pow(square_tag, -1, T) % T
            require(residue == (x-centers[k]) % T, "field retag has the wrong action")
            projections[k].append((query, x, residue))
            align_error_peak = max(align_error_peak, scale_factor_error * abs(dot(w[1:11], ci_scores)))
    domains = []
    for center, series in zip(centers, projections, strict=True):
        seen, collision, aliases = {}, None, 0
        counts = Counter(remainder for _, _, remainder in series)
        for row, x, remainder in series:
            if remainder in seen and seen[remainder][1] != x:
                aliases += 1
                if collision is None:
                    collision = {"first": seen[remainder], "second": [row, x], "centered_residue_mod_t": centered(remainder, T)}
            seen.setdefault(remainder, (row, x))
        low, high = min(x for _, x, _ in series), max(x for _, x, _ in series)
        domains.append({"integer_extrema": [low, high], "center_word": center,
                        "inclusive_span": high-low+1, "span_after_fixed_public_center": 2*max(abs(low-center), abs(high-center))+1,
                        "wrapped_words": sum(x != center + centered(remainder, T) for _, x, remainder in series),
                        "distinct_residues": len(counts), "different_word_repeats": aliases, "first_collision": collision})
    return {"held_queries": len(held), "exact_aligned_and_fused_words": len(held) * len(q_rows), "score_taps_after_joint_last_rewrite": bgv_taps,
            "square_weights": squares, "bgv_train_center_field_audit": domains,
            "ci_nearest_integer_factor_only_max_normalized_slot_error": str(align_error_peak / material["target_denominator"])}


def load_native(path, expected_hash):
    raw = decompress(path.read_bytes())
    require(sha256(raw).hexdigest() == expected_hash, "selected native archive hash differs")
    data = strict_json(raw)
    require(data["qualified"] is True and data["status"] == "complete" and data["p"] == []
            and data["evaluation_key_bytes"] == 0 and data["ring_degree"] == N, "native runtime contract differs")
    return data


def kept_word_audit(words, low_q):
    missed = [(j, word, centered(word, low_q)) for j, word in enumerate(words) if word != centered(word, low_q)]
    return {"changed": len(missed), "changed_even": sum(not j % 2 for j, _, _ in missed),
            "first_change": missed[0] if missed else None}


def prefix_audit(bgv, ci, square_weights):
    bgv_q, ci_q = tuple(bgv["q"]), tuple(ci["frame_binding"]["q"])
    require(bgv_q == b321.BASIS and ci_q == b319.Q and bgv["t"] == T, "wrong archived bases")
    ci_frame, score, square, _, _ = b319.profile(ci)
    require(F(ci["frame_binding"]["unrescaled_square_scale"]) == score**2,
            "ideal CI square scale differs from the recorded predecessor")
    ratio = square / score
    ci_result, bgv_result = [], []
    for draw in ci["draws"]:
        phase = b319.read_phase(draw, "square", n=N, active=prod(ci_q[:3]))
        require(len(phase) == N, "short archived CI square")
        same_prefix = [kept_word_audit([b*w for w in phase], prod(ci_q[:3])) for b in square_weights]
        ci_result.append({"fixture": draw["fixture"], "draw": draw["draw"],
                          "unscaled_project_to_serialized_score_prefix": kept_word_audit(phase, prod(ci_q[:2])),
                          "weighted_square_alone_at_common_prefix": same_prefix})
    for draw in bgv["draws"]:
        phase = b321.words(draw, "square_t_phase", prod(bgv_q[:2]))
        field = b321.FieldSlots(N//2, T, b321.SMALL_ROOT)
        exact = field.decode(phase[::2], bgv["square_tag"])
        require(b321.digest(exact) == draw["field_square_digest"], "original phase does not match archived square")
        projected = field.decode([centered(w, bgv_q[0]) for w in phase[::2]], bgv["square_tag"])
        bgv_result.append({"fixture": draw["fixture"], "changed_fields_on_unscaled_project": sum(
            a != b for a, b in zip(exact, projected, strict=True)),
            "unscaled_project_to_serialized_score_prefix": kept_word_audit(phase, bgv_q[0])})
    return {"bgv": {"ordered_q": bgv_q, "serialized_score_level": 0, "live_common_level": 1,
                    "tag_score_square": [bgv["margin_tag"], bgv["square_tag"]], "draws": bgv_result},
            "ci": {"ordered_q": ci_q, "serialized_score_level": 1, "live_common_level": 2,
                   "original_frame_receipts": ci_frame, "draws": ci_result, "score_scale": str(score),
                   "native_square_scale": str(square), "ideal_square_scale": str(score**2),
                   "native_relative_square_scale_rounding": str(square / score**2 - 1),
                   "nearest_integer_score_alignment_multiplier": round(ratio),
                   "exact_integer_match_multipliers": [ratio.numerator, ratio.denominator],
                   "exact_integer_match_scale": str(ratio.numerator * score)}}


def frame(nwords, degree, q):
    return 32 + nwords * (degree + 1) * N * sum((p - 1).bit_length() for p in q) // 8


def cost(path, archive):
    q = path["ordered_q"]
    low = q[:path["serialized_score_level"] + 1]
    live = q[:path["live_common_level"] + 1]
    full, old_scores, old_square = frame(64, 1, q), frame(10, 4, low), frame(1, 8, live)
    require(all([rec[k]["bytes"] for k in ("request", "original_reply", "square_reply")] ==
                [full, old_scores, old_square] for rec in archive["draws"]), "actual frame receipts differ")
    gadget_digits = (prod(live).bit_length() + 15) // 16
    one_poly = N * 8 * len(live)
    extra_width = 53
    return {"historical_request": full, "historical_separate_score_and_square_replies": old_scores+old_square,
            "keep_existing_live_scores_over_projected_coefficient_bytes": frame(10, 4, live)-old_scores,
            "keyless_joint_high_prefix_reply": frame(10, 8, live),
            "unscaled_low_prefix_joint_reply_geometry_only": frame(10, 8, low),
            "keyless_score_only_reply_geometry": old_scores,
            "shared_square_relinearized_to_degree_four_high_prefix_reply_geometry_only": frame(10, 4, live),
            "hypothetical_no_p_radix16_relinearization_of_shared_square": {
                "switched_secret_powers": [5, 6, 7, 8], "digit_rows_per_power": gadget_digits,
                "native_expanded_coefficient_bytes": 4 * gadget_digits * 2 * one_poly,
                "native_seeded_coefficient_bytes": 4 * gadget_digits * one_poly},
            "hypothetical_extra_limb_bits": extra_width,
            "extra_limb_tight_bytes_if_added_to_request_and_joint_reply": (64*2 + 10*9) * N * extra_width // 8}


def replay(archive):
    model, held, metrics = quality(archive)
    bgv, ci = load_native(b321.RAW, b321.RAW_SHA), load_native(b319.RAW, b319.RAW_SHA)
    contracts = {arm: check_centered_paths(model, held, metrics[arm], bgv, ci) for arm in ("score_only", "score_and_square")}
    provenances = prefix_audit(bgv, ci, contracts["score_and_square"]["square_weights"])
    return {"schema": "mollu/batch-336/live-score-calibration/v1", "spec_sha256": file_sha256(SPEC),
            "dataset_sha256": ARCHIVE_SHA256, "classifier_file_sha256": MODEL[1],
            "source_receipts_sha256": {"BGV": b321.RAW_SHA, "CI": b319.RAW_SHA}, "fit_and_held_quality": metrics,
            "exact_word_and_representative_checks": contracts, "archived_prefix_audit": provenances,
            "frame_and_key_forecasts": {arm: cost(provenances[arm], data) for arm, data in (("bgv", bgv), ("ci", ci))},
            "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(args.archive), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(rendered == RESULT.read_text(), "B336 exact replay differs")
        print(f"Verified {RESULT.relative_to(ROOT)}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
