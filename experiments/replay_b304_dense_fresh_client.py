"""Check and summarize the bound same-occupancy fresh-client comparison."""

import argparse
from functools import cache
from hashlib import sha256
import json
from math import hypot, isfinite, ulp
from pathlib import Path
from statistics import median

from experiments.execution_provenance import (
    B306_SCALES, DENSE_CLASSIFIER, RECENTERED_CLASSIFIER, inspect_execution, is_digest, positive_int, require, strict_json,
)
from experiments.replay_b239_classifier_transaction import distribution
from experiments.stories_b301_full_occupancy_bgv import CKKS_Q, COHORTS, JOINT, MODEL, N, Q, cohort_inputs, digest, pinned, point_layer


PROFILES = {
    "A": ("bgv-100-early-packed", "Standard", Q, ("0x1p+00", "0x1.182cp+14", "0x1.ce1fp+16")),
    "B": ("ci-n4096-two-drops", "ConjugateInvariant", CKKS_Q,
          ("0x1.8p+28", "0x1.202403f06c0b893b219f9661fc745d8ep+32", "0x1.48cfe2f6ced5db3845f96daa66e5c88cp+41")),
}
SCHEMAS = {
    DENSE_CLASSIFIER: "mollu/batch-304/classifier-dense-fresh-client/v1",
    RECENTERED_CLASSIFIER: "mollu/batch-306/classifier-recentered-dense-client/v1",
}
STAGES = ("client_setup", "encode", "request_pack", "request_open", "first", "second", "reply_pack", "reply_open", "release")
MODEL_HASH, FIXTURE_HASH = MODEL[1], COHORTS[1]


def profile_contracts(mode):
    require(mode in SCHEMAS, "unsupported dense classifier protocol")
    if mode == RECENTERED_CLASSIFIER:
        return PROFILES | {"B": (*PROFILES["B"][:3], B306_SCALES)}
    return PROFILES


@cache
def fixtures():
    model = pinned(MODEL)["model"]
    rows, targets, archived = cohort_inputs(model, pinned(JOINT))
    require(archived == 1536, "wrong B304 archive scope")
    warm, warm_targets = [], []
    for i in range(N):
        material = sha256(b"mollu/b303/public-calibration/v1" + i.to_bytes(8, "little")).digest()[:16]
        row = [(byte >> shift) & 3 for byte in material for shift in (0, 2, 4, 6)]
        warm.append(row)
        first, second = model["first"], model["second"]
        hidden = point_layer(row, first, "edge", first["centers"], True)
        warm_targets.append((hidden, point_layer(hidden, second, "square", [0] * 10, False)))
    return {
        "calibration": (digest(warm), warm_targets, [0, N]),
        "holdout": (digest(rows), [(hidden, scores) for hidden, _, scores in targets], [0, 1024, 1536, N]),
    }


def packet_sizes(q):
    widths = [(prime - 1).bit_length() for prime in q]
    return 32 + N // 8 * 64 * 2 * sum(widths), 32 + N // 8 * 10 * 5 * widths[0]


def validate_errors(groups, references, bounds, endpoint, tolerance, *, columns=10):
    require(len(groups) == len(bounds) - 1, "missing B304 cohort gate")
    passed = True
    for i, row in enumerate(groups):
        low, high = bounds[i:i+2]
        counters = [row[k] for k in ("outside_gate", "nonfinite", "wrong_rounded")]
        require(all(type(n) is int and 0 <= n <= columns * (high - low) for n in counters), "invalid B304 error counts")
        peak = row["max_complex_error"]
        require(type(peak) in (int, float) and 0 <= peak and isfinite(peak)
                and (peak > tolerance) == bool(row["outside_gate"]), "invalid B304 complex peak or gate count")
        observed = row["worst_observed_complex"]
        require(len(observed) == 2 and all(type(x) in (int, float) and isfinite(x) for x in observed),
                "invalid B304 peak witness")
        if peak:
            slot, column = row["worst_slot"], row["worst_column"]
            require(type(slot) is int and type(column) is int and low <= slot < high and 0 <= column < columns,
                    "B304 peak witness lies outside its cohort")
            expected = references[slot][endpoint][column]
            error = hypot(observed[0] - expected, observed[1])
            require(row["worst_expected"] == expected and abs(error - peak) <= 2 * ulp(peak),
                    "B304 complex error witness disagrees with the original scores")
        passed = passed and not any(counters)
    return passed


def validate_trial_boundary(row, name, limit_window, ordinal, config, stages_expected=STAGES):
    t0, t1 = row["started_wall_ns"], row["ended_wall_ns"]
    lo, hi = limit_window
    require(type(t0) is int and type(t1) is int and lo <= t0 < t1 <= hi
            and positive_int(row["complete_ns"]) and positive_int(row["process_cpu_ns"])
            and abs(t1 - t0 - row["complete_ns"]) <= 1_000_000,
            "B304 transaction clock is invalid or outside the execution")
    stages = row["stages_ns"]
    require(set(stages) == set(stages_expected) and all(positive_int(duration) for duration in stages.values())
            and sum(stages.values()) == row["complete_ns"] and positive_int(row["allocation_bytes"])
            and type(row["gc"]) is int and row["gc"] >= 0, "B304 stage, allocation or GC ledger is invalid")
    expected, reference, bounds = fixtures()[name]
    require(row["input"] == name and row["input_sha256"] == expected == config[name + "_sha256"]
            and row["query_count"] == N and type(row["client_ordinal"]) is int and row["client_ordinal"] == ordinal,
            "B304 client order or fixture does not match the bound protocol")
    return t1, reference, bounds


def validate_trial(row, name, q, tolerance, limit_window, ordinal, frame_digests, config):
    t1, reference, bounds = validate_trial_boundary(row, name, limit_window, ordinal, config)
    require((row["request_bytes"], row["reply_bytes"]) == packet_sizes(q), "B304 packet sizes differ")
    for field, hashes in zip(("request_sha256", "reply_sha256"), frame_digests, strict=True):
        actual = row[field]
        require(is_digest(actual) and actual not in hashes, "B304 missing or repeated frame identity")
        hashes.add(actual)
    hidden = validate_errors(row["hidden_by_group"], reference, bounds, 0, tolerance)
    scores = validate_errors(row["release_by_group"], reference, bounds, 1, tolerance)
    wrong = row["incorrect_delivered_scores"]
    require(type(wrong) is int and 0 <= wrong <= 10 * N and type(row["client_key_distinct"]) is bool
            and type(row["passed"]) is bool and row["passed"] == (row["client_key_distinct"] and hidden and scores and wrong == 0),
            "B304 observed gates disagree with its verdict")
    return t1, row["passed"]


def validate_public_plans(plans, profiles):
    require(set(plans) == set(profiles), "dense classifier does not contain both public plans")
    same_material = True
    for row in plans.values():
        before, after = row["material_sha256_before"], row["material_sha256_after"]
        require(is_digest(before) and is_digest(after) and positive_int(row["prepare_ns"])
                and positive_int(row["allocation_bytes"]) and row["server_workspace_count"] == 1,
                "B304 does not report one serial workspace per public plan")
        same_material = same_material and before == after
    require(plans["A"]["material_sha256_before"] != plans["B"]["material_sha256_before"],
            "B304 two incompatible profile descriptions have the same digest")
    return same_material


def validate_report(report, config, started, ended):
    profiles = profile_contracts(config["mode"])
    recentered = config["mode"] == RECENTERED_CLASSIFIER
    require(report["schema"] == SCHEMAS[config["mode"]]
            and report["model_sha256"] == MODEL_HASH and report["fixture_sha256"] == FIXTURE_HASH,
            "B304 report or trained data differs")
    for key in ("mode", "gomaxprocs", "gomemlimit", "gogc", "spec_sha256", "holdout_sha256", "calibration_sha256"):
        require(report[key] == config[key], f"B304 manifest mismatch for {key}")
    require(report.get("qualification_sha256") == config.get("qualification_sha256"),
            "quantized numerical qualification does not match the bound workload")
    same_material = validate_public_plans(report["public_plans"], profiles)

    blocks = report["blocks"]
    require(isinstance(blocks, list) and 1 <= len(blocks) <= config["draws"], "invalid B304 pair count")
    frame_digests = (set(), set())
    ordinal, timed, last_end, passed = 0, 0, started, True
    for index, block in enumerate(blocks):
        order = config["arm_order"][index]
        arms = block["arms"]
        require(passed and block["draw"] == index and block["order"] == order and 1 <= len(arms) <= 2
                and [row["arm"] for row in arms] == list(order[:len(arms)]),
                "incorrect order or continued collection after a numerical refusal")
        for row in arms:
            require(passed, "B304 collected a new arm after the failed transaction")
            arm = row["arm"]
            name, ring, q, scales = profiles[arm]
            require((row["profile"], row["ring"], row["q"], row["scales_hex"]) ==
                    (name, ring, list(q), list(scales))
                    and row["p"] == [] and row["evaluation_key_bytes"] == 0 and row["release_decoder_q"] == [q[0]]
                    and row["secret"] == {"Type": "Ternary", "P": 2 / 3}
                    and row["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2},
                    "dense classifier realized profile or exposed material differs")
            if recentered:
                if arm == "B":
                    expected_centers, expected_frame = config["ci_centers"], config["ci_frame_contract_sha256"]
                else:
                    expected_centers, expected_frame = pinned(JOINT)["envelope"]["centers"], MODEL_HASH
                require(row["centers"] == expected_centers and row["frame_contract_sha256"] == expected_frame,
                        "dense classifier score centers or frame binding differs")
            tolerance = 0 if arm == "A" else 0.25
            last_end, passed = validate_trial(row["warmup"], "calibration", q, tolerance,
                                              (last_end, ended), ordinal, frame_digests, config)
            ordinal += 1
            require(("sample" in row) == passed, "B304 missing timed request or failed warmup continued into timing")
            if passed:
                last_end, passed = validate_trial(row["sample"], "holdout", q, tolerance,
                                                  (last_end, ended), ordinal, frame_digests, config)
                ordinal += 1
                timed += 1
        require(len(arms) == 2 or not passed, "B304 truncated a block without a recorded refusal")

    complete = timed == 2 * config["draws"] and ordinal == 4 * config["draws"]
    require(complete or not passed, "incomplete B304 campaign without recorded numerical refusal")
    accepted = complete and passed and same_material
    require(report["client_context_count"] == ordinal and report["execution_complete"] is complete
            and report["accepted"] is accepted and report["numerical_status"] == ("pass" if accepted else "fail"),
            "B304 campaign outcome disagrees with its samples")
    return timed


def summarize(report, provenance):
    profiles = profile_contracts(report["mode"])
    paired = [{row["arm"]: row["sample"] for row in block["arms"] if "sample" in row}
              for block in report["blocks"]]
    summary = {"provenance": provenance, "completed_pairs": sum(set(pair) == set(profiles) for pair in paired),
               "profiles": {}, "contrast": None}
    if report["numerical_status"] != "pass":
        for block in report["blocks"]:
            for row in block["arms"]:
                for phase in ("warmup", "sample"):
                    if phase in row and not row[phase]["passed"]:
                        summary["first_refusal"] = {"draw": block["draw"], "arm": row["arm"],
                                                     "input": row[phase]["input"]}
                        return summary
        summary["refusal_reason"] = "public plan material changed"
        return summary

    for arm, (name, _, q, _) in profiles.items():
        samples = [pair[arm] for pair in paired]
        request, reply = packet_sizes(q)
        summary["profiles"][arm] = {
            "profile": name, "request_bytes": request, "reply_bytes": reply,
            "evaluation_key_bytes": 0, "samples": len(samples),
            "wall_ns": distribution([s["complete_ns"] for s in samples]),
            "cpu_ns": distribution([s["process_cpu_ns"] for s in samples]),
            "stage_median_ns": {stage: median(s["stages_ns"][stage] for s in samples) for stage in STAGES},
            "allocated_bytes_median": median(s["allocation_bytes"] for s in samples),
            "gc_cycles": sum(s["gc"] for s in samples),
            "holdout_maxima": {key: [max(s[key][i]["max_complex_error"] for s in samples) for i in range(3)]
                               for key in ("hidden_by_group", "release_by_group")},
            "public_preparation": report["public_plans"][arm],
        }
    delta = sum(packet_sizes(Q)) - sum(packet_sizes(CKKS_Q))
    eligible = provenance["eligibility"]["timing_eligibility"] == "eligible"
    summary["contrast"] = paired_contrasts(report, paired, delta, eligible)
    return summary


def paired_contrasts(report, paired, wire_delta, eligible):
    blocks = []
    for row, pair in zip(report["blocks"], paired, strict=True):
        blocks.append({"draw": row["draw"], "order": row["order"],
                       "wall_ratio": pair["A"]["complete_ns"] / pair["B"]["complete_ns"],
                       "wall_difference_ns": pair["A"]["complete_ns"] - pair["B"]["complete_ns"],
                       "cpu_ratio": pair["A"]["process_cpu_ns"] / pair["B"]["process_cpu_ns"],
                       "cpu_difference_ns": pair["A"]["process_cpu_ns"] - pair["B"]["process_cpu_ns"]})
    wall = [row["wall_ratio"] for row in blocks]
    speed_target = median(wall) <= 0.95 and max(wall) < 1
    return {
        "wall_ratios": distribution(wall), "cpu_ratios": distribution([r["cpu_ratio"] for r in blocks]),
        "wall_median_ratio": median(wall), "wall_median_difference_ns": median(r["wall_difference_ns"] for r in blocks),
        "cpu_median_difference_ns": median(r["cpu_difference_ns"] for r in blocks),
        "order_wall_median_ratios": {order: median(r["wall_ratio"] for r in blocks if r["order"] == order)
                                     for order in ("AB", "BA")},
        "key_blocks_a_faster": sum(r < 1 for r in wall), "wire_delta_bytes": wire_delta,
        "speed_target": speed_target if eligible else None,
        "joint_target": speed_target and wire_delta < 0 if eligible else None, "blocks": blocks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--verify-summary", action="store_true")
    parser.add_argument("--require-eligible", action="store_true")
    args = parser.parse_args()
    path = args.bundle / "campaign.json"
    report = strict_json(path.read_bytes())
    profile_contracts(report["mode"])
    provenance = inspect_execution(args.bundle / "observer.json", path)
    if args.require_eligible:
        require(provenance["eligibility"]["timing_eligibility"] == "eligible", provenance["eligibility_failure"])
    rendered = json.dumps(summarize(report, provenance), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify_summary:
        require((args.bundle / "summary.json").read_text() == rendered, "B304 archived summary changed")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
