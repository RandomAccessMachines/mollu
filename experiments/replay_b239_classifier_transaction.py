"""Check the frozen classifier comparison and summarize independent key blocks."""

import argparse
import json
import math
from pathlib import Path
from statistics import median, quantiles

if __package__:
    from .execution_provenance import FRESH_CLASSIFIER, inspect_execution, is_digest, positive_int, require, strict_json
else:
    from execution_provenance import FRESH_CLASSIFIER, inspect_execution, is_digest, positive_int, require, strict_json


MODE = "classifier-transaction"
EARLY_BGV = "classifier-early-bgv"
MODEL = "ec17a8708505032fce8997bd49545f43a8a368ed646211d7a784197b653328ab"
FIXTURE = "b466a96d0d6c71b25a56dfe56b90324d768c94065c32c26b4320609d78a50da1"
ARMS = {
    "A": ("bgv-n4096-106-drop", [9007199254429697, 9007199254364161], 1356832),
    "B": ("std-n4096-two-drops", [288230376150876161, 8273921, 33538049], 296992),
    "C": ("ci-n4096-two-drops", [288230376150876161, 8273921, 33538049], 445472),
}
REQUEST_BYTES = 6946848
EARLY_REQUEST_BYTES = 6553632
B242_REPLAY = Path(__file__).resolve().parents[1] / "benchmarks/batch-242-fresh-client-plan-replay.json"
STAGES = ("encode", "request_pack", "request_open", "first", "second", "combine",
          "reply_pack", "reply_open", "release")


def finite_error(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def profile_contracts(mode):
    if mode in (EARLY_BGV, FRESH_CLASSIFIER):
        early_bgv = {"C": ("bgv-100-early-packed", [1125899906826241, 33538049, 33292289], 256032)}
        return ({"B": ARMS["B"]} if mode == FRESH_CLASSIFIER else ARMS) | early_bgv
    require(mode == MODE, "wrong classifier campaign")
    return ARMS


def request_size(mode, arm):
    return EARLY_REQUEST_BYTES if mode in (EARLY_BGV, FRESH_CLASSIFIER) and arm == "C" else REQUEST_BYTES


def stages_for(mode):
    return ("client_setup", *STAGES) if mode == FRESH_CLASSIFIER else STAGES


def validate_public_plans(plans, arms):
    expected = strict_json(B242_REPLAY.read_bytes())["profiles"]
    require(set(plans) == set(arms), "missing classifier public plan")
    for arm, row in plans.items():
        profile = arms[arm][0]
        reference = expected[profile]["prepared_material_sha256"]
        require(row["material_sha256_before"] == row["material_sha256_after"] == reference
                and row["server_workspace_count"] == 1 and positive_int(row["prepare_ns"])
                and positive_int(row["allocation_bytes"]), "changed or incompatible classifier public plan")


def validate_report(report, config, started, ended):
    mode = config["mode"]
    arms = profile_contracts(mode)
    fresh = mode == FRESH_CLASSIFIER
    schema = {MODE: "mollu/batch-239/classifier-transaction/v1", EARLY_BGV: "mollu/batch-241/classifier-early-bgv/v1",
              FRESH_CLASSIFIER: "mollu/batch-243/classifier-fresh-client/v1"}[mode]
    require(report["schema"] == schema
            and report["model_sha256"] == MODEL and report["fixture_sha256"] == FIXTURE,
            "classifier model, fixture or report schema mismatch")
    for key in ("mode", "gomaxprocs", "gomemlimit", "gogc"):
        require(report[key] == config[key], f"classifier configuration mismatch for {key}")
    blocks = report["blocks"]
    require(len(blocks) == config["draws"], "missing classifier key block")
    if fresh:
        validate_public_plans(report["public_plans"], arms)
    requests, replies = set(), set()
    ordinal = 0
    last_end, drawn, admitted = started, 0, True
    for index, block in enumerate(blocks):
        order = config["arm_order"][index]
        require(block["draw"] == index and block["order"] == order
                and [a["arm"] for a in block["arms"]] == list(order), "classifier arm order mismatch")
        for row in block["arms"]:
            name, q, reply_bytes = arms[row["arm"]]
            require(row["profile"] == name and row["q"] == q and row["p"] == [] and row["key_bytes"] == 0
                    and row["secret"] == {"Type": "Ternary", "P": 2 / 3}
                    and row["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}
                    and (fresh or positive_int(row["setup_ns"])), "incompatible classifier exposure or setup")
            samples = [row["warmup"], *row["samples"]]
            require([s["input"] for s in samples] == ["extrema", "confirmation0", "confirmation1"],
                    "missing or reordered classifier input")
            tolerance = 0 if name.startswith("bgv-") else 0.25
            for sample in samples:
                t0, t1 = sample["started_wall_ns"], sample["ended_wall_ns"]
                require(positive_int(t0) and positive_int(t1) and last_end <= t0 < t1 <= ended
                        and positive_int(sample["complete_ns"]) and positive_int(sample["process_cpu_ns"])
                        and abs(t1 - t0 - sample["complete_ns"]) <= 1_000_000,
                        "unbound classifier sample")
                stage_times = [sample[s + "_ns"] for s in stages_for(mode)]
                require(all(type(v) is int and v >= 0 for v in stage_times)
                        and sum(stage_times) == sample["complete_ns"]
                        and positive_int(sample["allocation_bytes"]) and type(sample["gc"]) is int
                        and sample["gc"] >= 0, "invalid timed classifier accounting")
                require(sample["query_count"] == config["query_count"]
                        and sample["request_bytes"] == request_size(mode, row["arm"])
                        and sample["reply_bytes"] == reply_bytes, "classifier wire or query scope mismatch")
                score = sample["score_gate"]
                require(finite_error(sample["hidden_error"]) and finite_error(score["max_absolute_error"])
                        and finite_error(score["max_paired_complex_error"])
                        and all(type(x) is bool for x in
                                (sample["passed"], sample["hidden_passed"], score["finite"], score["passed"]))
                        and type(score["wrong_rounded_scores"]) is int
                        and 0 <= score["wrong_rounded_scores"] <= 10 * config["query_count"],
                        "invalid classifier correctness evidence")
                if score["passed"]:
                    require(score["finite"] and score["wrong_rounded_scores"] == 0
                            and max(score["max_absolute_error"], score["max_paired_complex_error"]) <= tolerance,
                            "reported passing score gate exceeds contract")
                if sample["hidden_passed"]:
                    require(sample["hidden_error"] <= tolerance, "reported passing hidden gate exceeds contract")
                client_distinct = True
                if fresh:
                    client_distinct = sample["client_key_distinct"]
                    require(type(sample["client_ordinal"]) is int and sample["client_ordinal"] == ordinal
                            and type(client_distinct) is bool and positive_int(sample["client_setup_ns"]),
                            "missing fresh client setup or identity")
                    for field, frames in (("request_sha256", requests), ("reply_sha256", replies)):
                        stamp = sample[field]
                        require(is_digest(stamp) and stamp not in frames, "missing or reused classifier frame")
                        frames.add(stamp)
                    ordinal += 1
                require(sample["passed"] == (sample["hidden_passed"] and score["passed"] and client_distinct),
                        "classifier sample outcome mismatch")
                admitted = admitted and sample["passed"]
                last_end = t1
            drawn += len(row["samples"])
    if fresh:
        require(report["client_context_count"] == ordinal, "incomplete fresh-client accounting")
    require(report["execution_complete"] and report["accepted"] == admitted
            and report["numerical_status"] == ("pass" if admitted else "fail"), "campaign verdict mismatch")
    return drawn


def distribution(values):
    return {"min": min(values), "quartiles": quantiles(values, n=4, method="inclusive"), "max": max(values)}


def summarize(report, provenance):
    profiles, contrasts = {}, {}
    arms_by_block = [{a["arm"]: a for a in b["arms"]} for b in report["blocks"]]
    mode = report["mode"]
    for arm, (name, _, reply_bytes) in profile_contracts(mode).items():
        entries = [x[arm] for x in arms_by_block]
        samples = [s for x in entries for s in x["samples"]]
        checked = [s for x in entries for s in [x["warmup"], *x["samples"]]]
        profiles[arm] = {
            "profile": name, "complete_wire_bytes": request_size(mode, arm) + reply_bytes, "reply_bytes": reply_bytes,
            "wall_ns": distribution([s["complete_ns"] for s in samples]),
            "cpu_ns": distribution([s["process_cpu_ns"] for s in samples]),
            "stages_median_ns": {stage: median(s[stage + "_ns"] for s in samples) for stage in stages_for(mode)},
            "median_allocated_bytes": median(s["allocation_bytes"] for s in samples),
            "gc_cycles": sum(s["gc"] for s in samples), "passing_samples_including_warmup": sum(s["passed"] for s in checked),
            "max_hidden": max(s["hidden_error"] for s in checked),
            "max_score": max(s["score_gate"]["max_absolute_error"] for s in checked),
            "max_paired_complex": max(s["score_gate"]["max_paired_complex_error"] for s in checked),
        }
        if mode == FRESH_CLASSIFIER:
            profiles[arm]["public_preparation"] = report["public_plans"][arm]
            profiles[arm]["distinct_timed_clients"] = sum(s["client_key_distinct"] for s in samples)
        else:
            profiles[arm]["median_setup_ns"] = median(x["setup_ns"] for x in entries)
    same_scheme = ("C", "A") if mode == EARLY_BGV else ("A", "C")
    pairs = (("C", "B"),) if mode == FRESH_CLASSIFIER else (("A", "B"), same_scheme, ("C", "B"))
    for candidate, incumbent in pairs:
        rows = []
        for b, pair in zip(report["blocks"], arms_by_block, strict=True):
            row = {"draw": b["draw"], "order": b["order"], "first": min((candidate, incumbent), key=b["order"].index)}
            for label, key in (("wall", "complete_ns"), ("cpu", "process_cpu_ns")):
                first, second = (sum(s[key] for s in pair[a]["samples"]) for a in (candidate, incumbent))
                row[label + "_ratio"] = first / second
                row[label + "_difference_ns"] = first - second
            rows.append(row)
        wall = [r["wall_ratio"] for r in rows]
        eligible = provenance["eligibility"]["timing_eligibility"] == "eligible"
        speed_target = median(wall) <= 0.95 and all(r < 1 for r in wall)
        wire_delta = profiles[candidate]["complete_wire_bytes"] - profiles[incumbent]["complete_wire_bytes"]
        contrasts[candidate + "/" + incumbent] = {
            "wall_ratios": distribution(wall), "cpu_ratios": distribution([r["cpu_ratio"] for r in rows]),
            "wall_median_difference_ns": median(r["wall_difference_ns"] for r in rows),
            "cpu_median_difference_ns": median(r["cpu_difference_ns"] for r in rows),
            "order_wall_median_ratios": {x: median(r["wall_ratio"] for r in rows if r["first"] == x)
                                          for x in (candidate, incumbent)},
            "wire_delta_bytes": wire_delta, "speed_target": speed_target if eligible else None,
            "joint_target": speed_target and wire_delta < 0 if eligible else None, "blocks": rows,
        }
    summary = {"provenance": provenance, "profiles": profiles, "contrasts": contrasts}
    if mode == EARLY_BGV:
        cold_ratios, cold_deltas, break_even = [], [], []
        for pair in arms_by_block:
            baseline, early = pair["B"], pair["C"]
            baseline_time = sum(s["complete_ns"] for s in baseline["samples"])
            early_time = sum(s["complete_ns"] for s in early["samples"])
            extra_setup = early["setup_ns"] - baseline["setup_ns"]
            saving = baseline_time - early_time
            cold_ratios.append((early_time + early["setup_ns"]) / (baseline_time + baseline["setup_ns"]))
            cold_deltas.append(extra_setup - saving)
            break_even.append(max(1, (2 * extra_setup) // saving + 1) if saving > 0 else None)
        summary["exploratory_setup_account"] = {
            "C_over_B_setup_plus_two_ratios": distribution(cold_ratios),
            "C_minus_B_setup_plus_two_median_ns": median(cold_deltas),
            "key_blocks_C_faster_with_setup_plus_two": sum(x < 1 for x in cold_ratios),
            "minimum_reuse_uniform_at_observed_per_packet_rate_by_block": break_even,
        }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--verify-summary", action="store_true")
    args = parser.parse_args()
    path = args.bundle / "campaign.json"
    report = strict_json(path.read_bytes())
    profile_contracts(report["mode"])
    provenance = inspect_execution(args.bundle / "observer.json", path)
    summary = json.dumps(summarize(report, provenance), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify_summary:
        require((args.bundle / "summary.json").read_text() == summary, "classifier summary mismatch")
    else:
        print(summary, end="")


if __name__ == "__main__":
    main()
