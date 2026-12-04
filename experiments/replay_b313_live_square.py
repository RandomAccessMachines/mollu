"""Check the bound classifier transactions through the live square and report paired costs."""

import argparse
from fractions import Fraction
from functools import cache
import json
from math import nextafter
from pathlib import Path
from statistics import median

from experiments.execution_provenance import LIVE_SQUARE_CLASSIFIER, inspect_execution, is_digest, require, strict_json
from experiments.replay_b239_classifier_transaction import distribution
from experiments.replay_b304_dense_fresh_client import (
    FIXTURE_HASH, JOINT, MODEL_HASH, N, STAGES as ORIGINAL_STAGES, fixtures, paired_contrasts, pinned,
    validate_errors, validate_public_plans, validate_trial_boundary,
)


SCHEMA = "mollu/batch-313/classifier-live-square/v1"
STAGES = (*ORIGINAL_STAGES[:6], "successor", *ORIGINAL_STAGES[6:])
SQUARE_LIMIT = nextafter(0.5, 0)
SAMPLER = {"Type": "Ternary", "P": 2 / 3}
ERROR = {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}
BGV_Q = (1125899906826241, 194723964682241, 33538049, 33292289)
CI_Q = (288230376150876161, 557057, 709314416096919553, 17592185438209, 17592186028033)
BGV_SCALES = ("0x1p+00", "0x1.182cp+14", "0x1.ce1fp+16", "0x1.a8p+13")
CI_SCALES = ("0x1p+47", "0x1.00000003fff0000fff80013ffd000dp+50",
             "0x1.0000009bffd05a5fd9344663e03b537ap+56", "0x1.00000137ffa113cf7856ba76b42285aep+112")
CI_CENTERS = (518, 312, 259, 203, 1209, 201, 322, 410, 352, 589)
CI_SQUARE_CENTER = 5069736
PROFILES = {
    "A": ("bgv-retained-live-square", "Standard", BGV_Q, BGV_SCALES, BGV_Q[:1], BGV_Q[:2]),
    "B": ("ci-h47-retained-live-square", "ConjugateInvariant", CI_Q, CI_SCALES, CI_Q[:2], CI_Q[:3]),
}


def packet_sizes(arm):
    _, _, q, _, score_q, square_q = PROFILES[arm]

    def frame(columns, degree, primes):
        return 32 + N // 8 * columns * (degree + 1) * sum((p - 1).bit_length() for p in primes)

    return frame(64, 1, q), frame(10, 4, score_q), frame(1, 8, square_q)


def validate_native_qualification(kind, receipt):
    require(receipt["status"] == "complete" and receipt["qualified"] is True and receipt["ring_degree"] == N
            and receipt["evaluation_key_bytes"] == 0 and receipt["p"] == []
            and receipt["secret"] == SAMPLER and receipt["error"] == ERROR
            and receipt["fixture_sha256"] == FIXTURE_HASH and is_digest(receipt["binary_sha256"]),
            "B313 requires a qualified native arm with the frozen sampling and ring size")
    holdout, calibration = fixtures()["holdout"][0], fixtures()["calibration"][0]
    rows = receipt["draws"]
    if kind == "bgv":
        require(receipt["schema"] == "mollu/b309-retained-bgv-square/v1"
                and receipt["source_revision"] == "6da556d688994e7309ad1fbebf4fce0c7e7d69d3"
                and receipt["quantized_digest"] == holdout and receipt["t"] == 147457
                and receipt["model_sha256"] == MODEL_HASH and receipt["contrast_columns"] == [0, 1]
                and receipt["dropped_primes"] == list(reversed(BGV_Q[2:]))
                and receipt["ring"] == "Standard" and receipt["q"] == list(BGV_Q),
                "B313 BGV qualification is for a different model, geometry or workload")
        require([r["draw"] for r in rows] == list(range(4)) and all(
            r["qualified"] is True and r["distinct_secret"] is True and r["query_count"] == N
            and (r["request_bytes"], r["original_reply_bytes"], r["square_reply_bytes"]) == packet_sizes("A")
            and not any(r[k] for k in ("wrong_contrast_slots", "wrong_square_field_slots", "wrong_trusted_root_squares"))
            for r in rows), "B313 BGV qualification has a missing or failing draw")
        return

    require(kind == "ci" and receipt["schema"] == "mollu/b312-native-h47/v1"
            and receipt["source_revision"] == "abfb97c36fa2ebdf6f6dbad56164f35dee98bb7d"
            and receipt["mixed_sha256"] == holdout and receipt["warmup_sha256"] == calibration
            and receipt["ring"] == "ConjugateInvariant" and receipt["slots"] == N
            and receipt["dropped_primes"] == list(reversed(CI_Q[3:]))
            and receipt["original_gate"] == 0.25 and receipt["strict_square_gate"] == 0.5,
            "B313 CI qualification is for a different model, geometry or workload")
    binding = receipt["frame_binding"]
    require(binding["model_sha256"] == MODEL_HASH and binding["q"] == list(CI_Q)
            and binding["centers"] == list(CI_CENTERS) and binding["square_center"] == CI_SQUARE_CENTER
            and binding["scale_hex"] == list(CI_SCALES), "B313 CI frame binding differs from native H47")
    required = [(name, i) for name, count in (("b303_synthetic_warmup", 2), ("b301_mixed", 4)) for i in range(count)]
    require([(r["fixture"], r["draw"]) for r in rows] == required and all(
        r["qualified"] is True and r["distinct_secret"] is True and r["query_count"] == N
        and tuple(r[k]["bytes"] for k in ("request", "original_reply", "square_reply")) == packet_sizes("B")
        for r in rows), "B313 CI qualification has a missing or failing draw")


@cache
def square_references(name):
    _, references, _ = fixtures()[name]
    return [(h, y, (y[0] - y[1],), ((y[0] - y[1]) ** 2,)) for h, y in references]


def validate_trial(row, arm, name, limit_window, ordinal, frame_digests, config):
    end, _, bounds = validate_trial_boundary(row, name, limit_window, ordinal, config, STAGES)
    require((row["request_bytes"], row["reply_bytes"], row["square_reply_bytes"]) == packet_sizes(arm),
            "B313 request, score or square frame width differs from qualification")
    for field in ("request_sha256", "reply_sha256", "square_reply_sha256"):
        dig = row[field]
        require(is_digest(dig) and dig not in frame_digests, "B313 missing or repeated frame identity")
        frame_digests.add(dig)
    refs = square_references(name)
    tolerance = 0 if arm == "A" else 0.25
    hidden = validate_errors(row["hidden_by_group"], refs, bounds, 0, tolerance)
    scores = validate_errors(row["release_by_group"], refs, bounds, 1, tolerance)
    contrast = validate_errors(row["contrast_by_group"], refs, bounds, 2, tolerance, columns=1)
    squares = validate_errors(row["square_by_group"], refs, bounds, 3, 0 if arm == "A" else SQUARE_LIMIT, columns=1)
    counters = (row["incorrect_delivered_scores"], row["incorrect_delivered_squares"], row["incorrect_field_squares"])
    require(all(type(x) is int and 0 <= x <= n for x, n in zip(counters, (10 * N, N, N), strict=True))
            and (arm == "A" or counters[-1] == 0), "B313 delivered or field error counters are invalid")
    require(type(row["client_key_distinct"]) is bool and type(row["passed"]) is bool
            and row["passed"] == (row["client_key_distinct"] and hidden and scores and contrast and squares and not any(counters)),
            "B313 status disagrees with the score, contrast or square gates")
    return end, row["passed"]


def validate_arm(row):
    arm = row["arm"]
    name, ring, q, scales, score_q, square_q = PROFILES[arm]
    require((row["profile"], row["ring"], row["q"], row["scales_hex"], row["score_frame_q"], row["square_frame_q"]) ==
            (name, ring, list(q), list(scales), list(score_q), list(square_q))
            and row["release_decoder_q"] == row["square_decoder_q"] == list(square_q)
            and row["p"] == [] and row["evaluation_key_bytes"] == 0
            and row["secret"] == SAMPLER and row["error"] == ERROR,
            "B313 realized basis, output representation or sampler differs from qualification")
    centers, square_center = ((pinned(JOINT)["envelope"]["centers"], 0) if arm == "A" else (list(CI_CENTERS), CI_SQUARE_CENTER))
    require(row["centers"] == centers and row["square_center"] == square_center,
            "B313 score or square centers differ from qualification")


def validate_report(report, config, started, ended):
    require(report["schema"] == SCHEMA and report["model_sha256"] == MODEL_HASH
            and report["fixture_sha256"] == FIXTURE_HASH, "B313 report or trained model differs")
    fields = ("mode", "gomaxprocs", "gomemlimit", "gogc", "spec_sha256", "holdout_sha256", "calibration_sha256", "qualifications")
    for key in fields:
        require(report[key] == config[key], f"B313 manifest mismatch for {key}")
    same_material = validate_public_plans(report["public_plans"], PROFILES)
    blocks = report["blocks"]
    require(isinstance(blocks, list) and 1 <= len(blocks) <= config["draws"], "invalid B313 pair count")
    used_frames = set()
    ordinal, timed, last_end, passed = 0, 0, started, True
    for index, block in enumerate(blocks):
        order = config["arm_order"][index]
        arms = block["arms"]
        require(passed and block["draw"] == index and block["order"] == order and 1 <= len(arms) <= 2
                and [row["arm"] for row in arms] == list(order[:len(arms)]),
                "B313 execution order changed or continued after a numerical refusal")
        for row in arms:
            require(passed, "B313 collected another arm after a numerical refusal")
            validate_arm(row)
            last_end, passed = validate_trial(row["warmup"], row["arm"], "calibration",
                                              (last_end, ended), ordinal, used_frames, config)
            ordinal += 1
            require(("sample" in row) == passed, "B313 missing timed request or timed a failed warmup")
            if passed:
                last_end, passed = validate_trial(row["sample"], row["arm"], "holdout",
                                                  (last_end, ended), ordinal, used_frames, config)
                ordinal += 1
                timed += 1
        require(len(arms) == 2 or not passed, "B313 truncated a block without a numerical refusal")
    complete = timed == 2 * config["draws"] and ordinal == 4 * config["draws"]
    require(complete or not passed, "incomplete B313 campaign without recorded numerical refusal")
    accepted = complete and passed and same_material
    require(report["client_context_count"] == ordinal and report["execution_complete"] is complete
            and report["accepted"] is accepted and report["numerical_status"] == ("pass" if accepted else "fail"),
            "B313 campaign verdict disagrees with the samples")
    return timed


def summarize(report, provenance):
    paired = [{row["arm"]: row["sample"] for row in block["arms"] if "sample" in row} for block in report["blocks"]]
    result = {"provenance": provenance, "completed_pairs": sum(set(row) == set(PROFILES) for row in paired),
              "profiles": {}, "contrast": None}
    if report["numerical_status"] != "pass":
        for block in report["blocks"]:
            for arm in block["arms"]:
                for name in ("warmup", "sample"):
                    trial = arm.get(name)
                    if trial is not None and not trial["passed"]:
                        result["first_refusal"] = {"draw": block["draw"], "arm": arm["arm"], "input": trial["input"],
                                                   "contrast_by_group": trial["contrast_by_group"],
                                                   "square_by_group": trial["square_by_group"],
                                                   "incorrect_field_squares": trial["incorrect_field_squares"],
                                                   "incorrect_delivered_squares": trial["incorrect_delivered_squares"]}
                        return result
        result["refusal_reason"] = "public plan material changed"
        return result

    for arm, profile in PROFILES.items():
        samples = [p[arm] for p in paired]
        request, score, square = packet_sizes(arm)
        result["profiles"][arm] = {
            "profile": profile[0], "request_bytes": request, "reply_bytes": score, "square_reply_bytes": square,
            "total_frame_bytes": request + score + square, "evaluation_key_bytes": 0,
            "samples": len(samples), "wall_ns": distribution([s["complete_ns"] for s in samples]),
            "cpu_ns": distribution([s["process_cpu_ns"] for s in samples]),
            "stage_median_ns": {stage: median(s["stages_ns"][stage] for s in samples) for stage in STAGES},
            "allocated_bytes_median": median(s["allocation_bytes"] for s in samples),
            "gc_cycles": sum(s["gc"] for s in samples),
            "holdout_maxima": {key: [max(s[key][i]["max_complex_error"] for s in samples) for i in range(3)]
                               for key in ("hidden_by_group", "release_by_group", "contrast_by_group", "square_by_group")},
            "public_preparation": report["public_plans"][arm],
        }
    delta = sum(packet_sizes("A")) - sum(packet_sizes("B"))
    eligible = provenance["eligibility"]["timing_eligibility"] == "eligible"
    contrast = paired_contrasts(report, paired, delta, eligible)
    exact_ratios = [Fraction(pair["A"]["complete_ns"], pair["B"]["complete_ns"]) for pair in paired]
    speed_target = median(exact_ratios) <= Fraction(19, 20) and max(exact_ratios) < 1
    contrast.update(speed_target=speed_target if eligible else None,
                    joint_target=speed_target and delta < 0 if eligible else None,
                    order_cpu_median_ratios={order: median(r["cpu_ratio"] for r in contrast["blocks"] if r["order"] == order)
                                             for order in ("AB", "BA")})
    result["contrast"] = contrast
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--verify-summary", action="store_true")
    parser.add_argument("--require-eligible", action="store_true")
    args = parser.parse_args()
    path = args.bundle / "campaign.json"
    report = strict_json(path.read_bytes())
    require(report["mode"] == LIVE_SQUARE_CLASSIFIER, "unsupported live-square protocol")
    provenance = inspect_execution(args.bundle / "observer.json", path)
    if args.require_eligible:
        require(provenance["eligibility"]["timing_eligibility"] == "eligible", provenance["eligibility_failure"])
    rendered = json.dumps(summarize(report, provenance), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify_summary:
        require((args.bundle / "summary.json").read_text() == rendered, "B313 archived summary changed")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
