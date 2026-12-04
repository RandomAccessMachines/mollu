"""Check and summarize the bound N8192 classifier transactions."""

import argparse
from fractions import Fraction
from functools import cache
from itertools import permutations
import json
from pathlib import Path
from statistics import median
from typing import NamedTuple

from experiments.execution_provenance import inspect_execution, is_digest, positive_int, require, strict_json
from experiments.replay_b239_classifier_transaction import distribution
from experiments.replay_b304_dense_fresh_client import (
    FIXTURE_HASH, JOINT, MODEL_HASH, N as SLOTS, fixtures, pinned, validate_errors, validate_trial_boundary,
)
from experiments.replay_b313_live_square import (
    BGV_Q as OLD_BGV_Q, BGV_SCALES, CI_CENTERS, CI_SQUARE_CENTER, ERROR, SAMPLER, SQUARE_LIMIT, STAGES,
    square_references,
)
from experiments.replay_b316_bgv_sized_keep import CANDIDATE_KEEP, DRAW_ORDER as BGV_DRAWS, SOURCE as B316_SOURCE
from experiments.replay_b319_ci_n8192 import DRAW_ORDER as CI_DRAWS, Q as CI_Q, SOURCE as B319_SOURCE, public_guards
from experiments.replay_b321_bgv_native_sparse import SOURCE as B321_SOURCE
from experiments.stories_b301_full_occupancy_bgv import T, centered


MODE = "classifier-n8192-live-square"
SCHEMA = "mollu/batch-322/classifier-n8192-live-square/v1"
ARMS = ("bgv_repeated", "bgv_sparse", "ci")
ARM_ORDERS = tuple(permutations(ARMS)) * 2
CONTRASTS = ("bgv_sparse/ci", "bgv_repeated/ci", "bgv_sparse/bgv_repeated")
RING_DEGREE = 2 * SLOTS
BGV_Q = (OLD_BGV_Q[0], CANDIDATE_KEEP, *OLD_BGV_Q[2:])
CI_SCALES = ("0x1.bp+41", "0x1.00021b682bb25cfabc49c329079c6a3ap+50",
             "0x1.000436b4c75db57dbd7928d849a90448p+56", "0x1.00086d7b501269ada67b54b2444a184ap+112")
KEY_METHOD = "hmac-sha256/private-campaign-key"
FRAME_FIELDS = ("request", "score", "square")
FRAME_DIGESTS = ("request_sha256", "reply_sha256", "square_reply_sha256")
GATE_FIELDS = ("hidden_by_group", "release_by_group", "contrast_by_group", "square_by_group")
PROJECTED_WORDS = 10 * 5 * 2 * RING_DEGREE
DUPLICATE_COLUMNS = 23


class Profile(NamedTuple):
    name: str
    ring: str
    q: tuple[int, ...]
    scales: tuple[str, ...]
    score_q: tuple[int, ...]
    square_q: tuple[int, ...]
    ntt_order: int
    message_slots: int


PROFILES = {
    "bgv_repeated": Profile("b316-repeated-bgv-n8192", "Standard", BGV_Q, BGV_SCALES,
                            BGV_Q[:1], BGV_Q[:2], 2 * RING_DEGREE, RING_DEGREE),
    "bgv_sparse": Profile("b321-sparse-bgv-n8192", "Standard", BGV_Q, BGV_SCALES,
                          BGV_Q[:1], BGV_Q[:2], 2 * RING_DEGREE, SLOTS),
    "ci": Profile("b319-sized-ci-n8192", "ConjugateInvariant", CI_Q, CI_SCALES,
                  CI_Q[:2], CI_Q[:3], 4 * RING_DEGREE, SLOTS),
}


def packet_sizes(arm):
    p = PROFILES[arm]

    def size(columns, degree, primes):
        return 32 + RING_DEGREE // 8 * columns * (degree + 1) * sum((q - 1).bit_length() for q in primes)

    return size(64, 1, p.q), size(10, 4, p.score_q), size(1, 8, p.square_q)


def profile_centers(arm):
    if arm == "ci":
        return list(CI_CENTERS), CI_SQUARE_CENTER
    return pinned(JOINT)["envelope"]["centers"], 0


def validate_native_qualification(kind, receipt):
    """Check the essential scope of a pinned B316, B319 or B321 native receipt."""
    p = PROFILES[kind]
    ci = kind == "ci"
    require(receipt["status"] == "complete" and receipt["qualified"] is True and is_digest(receipt["binary_sha256"])
            and receipt["fixture_sha256"] == FIXTURE_HASH and receipt["mixed_sha256"] == fixtures()["holdout"][0]
            and (receipt["ring"], receipt["ring_degree"], receipt["ntt_order"], receipt["p"], receipt["evaluation_key_bytes"])
            == (p.ring, RING_DEGREE, p.ntt_order, [], 0)
            and receipt["secret"] == SAMPLER and receipt["error"] == ERROR,
            f"B322 {kind} qualification differs in sampling, exposure, or physical ring")
    rows = receipt["draws"]
    if ci:
        binding = receipt["frame_binding"]
        require(receipt["schema"] == "mollu/b319-ci-n8192-native/v1" and receipt["source_revision"] == B319_SOURCE
                and receipt["admitted"] is True and receipt["slots"] == SLOTS and receipt["original_gate"] == 0.25
                and receipt["strict_square_gate"] == 0.5 and receipt["warmup_sha256"] == fixtures()["calibration"][0]
                and binding["model_sha256"] == MODEL_HASH and binding["q"] == list(p.q)
                and binding["scale_hex"] == list(p.scales)
                and (binding["centers"], binding["square_center"]) == profile_centers(kind)
                and tuple((row["fixture"], row["draw"], row["masked"]) for row in rows) == CI_DRAWS
                and all(row["distinct_secret"] is True and row["query_count"] == SLOTS
                        and row["projected_coefficients_checked"] == PROJECTED_WORDS and row["first_failure"] == ""
                        for row in rows), "B322 B319 qualification changed the chart, scales or draw roster")
        public_guards(receipt)
        gates = {name: 0.25 for name in ("hidden", "live_scores", "original_scores", "contrast")} | {"square": SQUARE_LIMIT}
    else:
        sparse = kind == "bgv_sparse"
        schema, source = (("mollu/b321-bgv-native-sparse/v1", B321_SOURCE) if sparse else
                          ("mollu/b316-bgv-sized-keep/v1", B316_SOURCE))
        draws = (("transparent_mixed", *BGV_DRAWS) if sparse else BGV_DRAWS)
        require(receipt["schema"] == schema and receipt["source_revision"] == source
                and receipt["model_sha256"] == MODEL_HASH and receipt["q"] == list(p.q)
                and receipt["synthetic_sha256"] == fixtures()["calibration"][0] and receipt["t"] == T
                and receipt["t_order"] == 2 * p.message_slots and receipt.get("message_degree", RING_DEGREE) == p.message_slots
                and tuple(row["fixture"] for row in rows) == draws
                and all(row["physical_slots"] == RING_DEGREE and row["unique_queries"] == SLOTS
                        and row.get("checked_slots", RING_DEGREE) == p.message_slots
                        and row["zero_mask"] is (sparse and index == 0) for index, row in enumerate(rows)),
                f"B322 {kind} qualification changed the field chart or draw roster")
        gates = dict.fromkeys(("hidden", "scores", "contrast", "field_square", "integer_square"), 0)

    sizes = zip(("request", "original_reply", "square_reply"), packet_sizes(kind), strict=True)
    for frame, size in sizes:
        require(all(row[frame]["bytes"] == size and is_digest(row[frame]["sha256"]) for row in rows)
                and len({row[frame]["sha256"] for row in rows}) == len(rows), "B322 qualification frames changed")
    require(all(row["qualified"] is True for row in rows), "B322 qualification contains a refused draw")
    for stage, gate in gates.items():
        require(all(type(row[stage]["max_complex_error"]) in (int, float)
                    and 0 <= row[stage]["max_complex_error"] <= gate
                    and not any(row[stage][key] for key in ("nonfinite", "outside_gate", "wrong_rounded"))
                    for row in rows), f"B322 qualification did not meet the {stage} gate")


@cache
def duplicate_references(name):
    return [(tuple(hidden) + tuple(scores) + (contrast[0], centered(square[0], T), square[0]),)
            for hidden, scores, contrast, square in square_references(name)]


def validate_trial(row, arm, name, window, ordinal, seen_frames, seen_keys, config):
    ended, _, bounds = validate_trial_boundary(row, name, window, ordinal, config, STAGES)
    require((row["request_bytes"], row["reply_bytes"], row["square_reply_bytes"]) == packet_sizes(arm),
            "B322 actual frame width differs from the qualified physical ring")
    for field in FRAME_DIGESTS:
        value = row[field]
        require(is_digest(value) and value not in seen_frames, "B322 missing or repeated frame receipt")
        seen_frames.add(value)
    key = row["key_sha256"]
    require(is_digest(key) and type(row["client_key_distinct"]) is bool
            and row["client_key_distinct"] == (key not in seen_keys), "B322 inconsistent fresh-key receipt")
    seen_keys.add(key)

    refs = square_references(name)
    tol, square_tol = (0.25, SQUARE_LIMIT) if arm == "ci" else (0, 0)
    group_gates = tuple(validate_errors(row[field], refs, bounds, end, limit, columns=columns)
                        for end, (field, limit, columns) in enumerate(zip(GATE_FIELDS, (tol, tol, tol, square_tol),
                                                                        (10, 10, 1, 1), strict=True)))
    if arm == "ci":
        require(row["projected_coefficients_checked"] == PROJECTED_WORDS, "B322 missing exact CI projected words")
        live_scores = validate_errors(row["live_scores_by_group"], refs, bounds, 1, tol)
    else:
        require("live_scores_by_group" not in row and "projected_coefficients_checked" not in row,
                "B322 CI-only checks are attributed to a BGV trial")
        live_scores = True
    if arm == "bgv_repeated":
        duplicate = row["duplicate_gate"]
        require(duplicate["checked_values"] == DUPLICATE_COLUMNS * SLOTS, "B322 incomplete duplicate BGV row check")
        second_row = validate_errors([duplicate["gate"]], duplicate_references(name), (0, SLOTS),
                                     0, 0, columns=DUPLICATE_COLUMNS)
    else:
        require("duplicate_gate" not in row, "B322 duplicate-row diagnostics are attributed to the wrong profile")
        second_row = True

    counters = tuple(row[k] for k in ("incorrect_delivered_scores", "incorrect_delivered_squares", "incorrect_field_squares"))
    require(all(type(x) is int and 0 <= x <= n for x, n in zip(counters, (10 * SLOTS, SLOTS, SLOTS), strict=True))
            and (arm != "ci" or counters[-1] == 0), "B322 delivered integer or field error counters are invalid")
    passed = row["client_key_distinct"] and all(group_gates) and live_scores and second_row and not any(counters)
    require(row["passed"] is passed, "B322 trial verdict differs from its numerical or fresh-key gate")
    return ended, passed


def validate_arm(row, index, known_headers):
    arm = row["arm"]
    p = PROFILES[arm]
    require(type(row["position"]) is int and row["position"] == index
            and (row["profile"], row["ring"], row["q"], row["scales_hex"], row["score_frame_q"], row["square_frame_q"])
            == (p.name, p.ring, list(p.q), list(p.scales), list(p.score_q), list(p.square_q))
            and row["release_decoder_q"] == row["square_decoder_q"] == list(p.square_q)
            and (row["ring_degree"], row["ntt_order"], row["logical_queries"], row["message_slots"])
            == (RING_DEGREE, p.ntt_order, SLOTS, p.message_slots)
            and (row.get("t") is None if arm == "ci" else row["t"] == T)
            and row["p"] == [] and row["evaluation_key_bytes"] == 0
            and row["secret"] == SAMPLER and row["error"] == ERROR
            and (row["centers"], row["square_center"]) == profile_centers(arm),
            "B322 arm order, geometry, realized scale, outputs or sampling differed")
    headers = tuple(row[field + "_frame_header_sha256"] for field in FRAME_FIELDS)
    require(all(map(is_digest, headers)) and len(set(headers)) == len(headers), "B322 frame header identity is invalid")
    if arm in known_headers:
        require(known_headers[arm] == headers, "B322 frame header changed between blocks")
    else:
        require(all(set(headers).isdisjoint(other) for other in known_headers.values()), "B322 frame header reused across arms")
        known_headers[arm] = headers


def validate_public_plans(plans):
    require(set(plans) == set(ARMS), "B322 missing a prepared public plan")
    unchanged = True
    for row in plans.values():
        before, after = row["material_sha256_before"], row["material_sha256_after"]
        require(is_digest(before) and is_digest(after) and positive_int(row["prepare_ns"])
                and positive_int(row["allocation_bytes"]) and row["server_workspace_count"] == 1,
                "B322 public material or prepared serial workspace is missing")
        unchanged = unchanged and before == after
    require(len({row["material_sha256_before"] for row in plans.values()}) == len(ARMS),
            "B322 distinct message charts share a public descriptor digest")
    return unchanged


def validate_report(report, config, started, ended):
    require(report["schema"] == SCHEMA and config["mode"] == MODE and report["model_sha256"] == MODEL_HASH
            and report["fixture_sha256"] == FIXTURE_HASH and report["key_receipt_method"] == KEY_METHOD,
            "B322 schema, model, fixture, or fresh-key receipt method differs")
    require(config["arm_order"] == [list(order) for order in ARM_ORDERS] and config["draws"] == len(ARM_ORDERS)
            and config["timed_inputs"] == config["warmups"] == 1 and config["query_count"] == SLOTS
            and (config["gomaxprocs"], config["gogc"], config["gomemlimit"]) == (1, "100", "3000MiB"),
            "B322 configuration changes the frozen campaign design")
    for key in ("mode", "gomaxprocs", "gomemlimit", "gogc", "spec_sha256", "holdout_sha256", "calibration_sha256",
                "qualifications"):
        require(report[key] == config[key], f"B322 manifest mismatch for {key}")
    failed_guard = report.get("first_failure") == "ci_public_guard"
    public_guards({"public": report["ci_public_guard"], "admitted": not failed_guard})
    same_material = validate_public_plans(report["public_plans"])

    blocks = report["blocks"]
    if failed_guard:
        require(blocks == [] and report["client_context_count"] == 0 and report["execution_complete"] is False
                and report["accepted"] is False and report["numerical_status"] == "fail",
                "B322 continued after the CI public guard refused admission")
        return 0
    require(isinstance(blocks, list) and 1 <= len(blocks) <= len(ARM_ORDERS), "invalid B322 block count")
    seen_keys, frame_digests, known_headers = set(), set(), {}
    ordinal, timed, last_end, passed = 0, 0, started, True
    for index, block in enumerate(blocks):
        order = list(ARM_ORDERS[index])
        arms = block["arms"]
        require(passed and type(block["draw"]) is int and block["draw"] == index and block["order"] == order
                and isinstance(arms, list) and 1 <= len(arms) <= len(ARMS)
                and [row["arm"] for row in arms] == order[:len(arms)],
                "B322 execution order changed or continued after a numerical refusal")
        for position, row in enumerate(arms):
            require(passed, "B322 collected another arm after a numerical refusal")
            arm = row["arm"]
            validate_arm(row, position, known_headers)
            last_end, passed = validate_trial(row["warmup"], arm, "calibration", (last_end, ended),
                                              ordinal, frame_digests, seen_keys, config)
            ordinal += 1
            require(("sample" in row) == passed, "B322 missing timed request or timed a failed warmup")
            if passed:
                last_end, passed = validate_trial(row["sample"], arm, "holdout", (last_end, ended),
                                                  ordinal, frame_digests, seen_keys, config)
                ordinal += 1
                timed += 1
        require(len(arms) == len(ARMS) or not passed, "B322 truncated a block without a numerical refusal")
    complete = timed == len(ARM_ORDERS) * len(ARMS) and ordinal == 2 * timed
    require(complete or not passed, "incomplete B322 campaign without a recorded numerical refusal")
    accepted = complete and passed and same_material
    require(report["client_context_count"] == ordinal and report["execution_complete"] is complete
            and report["accepted"] is accepted and report["numerical_status"] == ("pass" if accepted else "fail"),
            "B322 campaign verdict differs from its receipts")
    return timed


def paired_contrast(blocks, samples, lhs, rhs, eligible):
    rows, ratios = [], []
    for block, sample in zip(blocks, samples, strict=True):
        a, b = sample[lhs], sample[rhs]
        wall = Fraction(a["complete_ns"], b["complete_ns"])
        ratios.append(wall)
        rows.append({"draw": block["draw"], "order": block["order"],
                     "relative_order": "numerator_first" if block["order"].index(lhs) < block["order"].index(rhs)
                     else "denominator_first",
                     "wall_ratio": float(wall), "wall_difference_ns": a["complete_ns"] - b["complete_ns"],
                     "cpu_ratio": a["process_cpu_ns"] / b["process_cpu_ns"],
                     "cpu_difference_ns": a["process_cpu_ns"] - b["process_cpu_ns"]})
    wall_values, cpu_values = [row["wall_ratio"] for row in rows], [row["cpu_ratio"] for row in rows]
    relative = {}
    for order in ("numerator_first", "denominator_first"):
        group = [row for row in rows if row["relative_order"] == order]
        relative[order] = {"blocks": len(group), "wall_median_ratio": median(r["wall_ratio"] for r in group),
                           "cpu_median_ratio": median(r["cpu_ratio"] for r in group)}
    wire_delta = sum(packet_sizes(lhs)) - sum(packet_sizes(rhs))
    speed_target = median(ratios) <= Fraction(19, 20) and max(ratios) < 1
    return {"wall_ratios": distribution(wall_values), "cpu_ratios": distribution(cpu_values),
            "wall_median_ratio": float(median(ratios)), "cpu_median_ratio": median(cpu_values),
            "wall_median_difference_ns": median(r["wall_difference_ns"] for r in rows),
            "cpu_median_difference_ns": median(r["cpu_difference_ns"] for r in rows),
            "relative_order": relative, "blocks_a_faster": sum(r < 1 for r in ratios), "wire_delta_bytes": wire_delta,
            "speed_target": speed_target if eligible else None,
            "joint_target": speed_target and wire_delta < 0 if eligible else None, "blocks": rows}


def error_maxima(samples, gate_fields):
    return {field: [max(sample[field][i]["max_complex_error"] for sample in samples)
                    for i in range(len(samples[0][field]))] for field in gate_fields}


def summarize(report, provenance):
    blocks = report["blocks"]
    paired = [{row["arm"]: row["sample"] for row in block["arms"] if "sample" in row} for block in blocks]
    result = {"provenance": provenance, "completed_blocks": sum(set(row) == set(ARMS) for row in paired),
              "profiles": {}, "contrasts": None, "primary_contrast": CONTRASTS[0],
              "ci_public_guard": report["ci_public_guard"]}
    if report["numerical_status"] != "pass":
        for block in blocks:
            for arm in block["arms"]:
                for phase in ("warmup", "sample"):
                    trial = arm.get(phase)
                    if trial is not None and trial["passed"] is False:
                        result["first_refusal"] = {"draw": block["draw"], "arm": arm["arm"], "input": trial["input"],
                                                   "observation": trial}
                        return result
        result["refusal_reason"] = report.get("first_failure") or "public plan material changed"
        return result

    for arm in ARMS:
        samples = [pair[arm] for pair in paired]
        warmups = [row["warmup"] for block in blocks for row in block["arms"] if row["arm"] == arm]
        gates = (*GATE_FIELDS, "live_scores_by_group") if arm == "ci" else GATE_FIELDS
        request, score, square = packet_sizes(arm)
        result["profiles"][arm] = {
            "profile": PROFILES[arm].name, "request_bytes": request, "reply_bytes": score, "square_reply_bytes": square,
            "total_frame_bytes": request + score + square, "evaluation_key_bytes": 0,
            "samples": len(samples), "warmups": len(warmups), "wall_ns": distribution([s["complete_ns"] for s in samples]),
            "cpu_ns": distribution([s["process_cpu_ns"] for s in samples]),
            "stage_median_ns": {stage: median(s["stages_ns"][stage] for s in samples) for stage in STAGES},
            "allocated_bytes": distribution([s["allocation_bytes"] for s in samples]),
            "gc_cycles": sum(s["gc"] for s in samples), "holdout_maxima": error_maxima(samples, gates),
            "warmup_maxima": error_maxima(warmups, gates), "public_preparation": report["public_plans"][arm],
        }
    eligible = provenance["eligibility"]["timing_eligibility"] == "eligible"
    result["contrasts"] = {name: paired_contrast(blocks, paired, *name.split("/"), eligible) for name in CONTRASTS}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--verify-summary", action="store_true")
    parser.add_argument("--require-eligible", action="store_true")
    args = parser.parse_args()
    path = args.bundle / "campaign.json"
    report = strict_json(path.read_bytes())
    require(report["mode"] == MODE, "unsupported B322 protocol")
    provenance = inspect_execution(args.bundle / "observer.json", path)
    if args.require_eligible:
        require(provenance["eligibility"]["timing_eligibility"] == "eligible", provenance["eligibility_failure"])
    rendered = json.dumps(summarize(report, provenance), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify_summary:
        require((args.bundle / "summary.json").read_text() == rendered, "B322 archived summary changed")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
