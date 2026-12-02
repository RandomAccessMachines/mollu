"""Replay the batch 061 slot, footprint and paired timing checks."""

import argparse
from datetime import datetime, timedelta
import json
from math import isfinite, sqrt
from pathlib import Path
from statistics import median, quantiles

from experiments.stories_ffn_compare import ROOT, digest, formatted, read, require


A, B = "complex-step-real-blocked-eight", "ci-real-half-packed"
ORDER = ((A, B), (B, A), (B, A), (A, B))
Q = [140737488486401, 17179672577, 17180262401, 17179410433,
     17180393473, 17181442049, 17183014913]
P = [4503599627763713]
SOURCE_FILES = ("stories_ffn_real_ci_timing_test.go", "stories_ffn_real_ci_test.go",
                "stories_ffn_ckks_test.go", "stories_ffn_factored_test.go",
                "stories_ffn_blocked_eight_test.go")
STAGES = ("encode_ns", "encrypt_ns", "request_codec_ns", "projections_ns",
          "activation_ns", "down_ns", "response_codec_ns", "decrypt_ns", "decode_ns")
BENCHMARKS = ROOT / "benchmarks"
FIXTURE_SHA = "54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451"


def parse_snapshot(snapshot):
    header, processes = {}, []
    for line in snapshot.splitlines():
        if line.startswith("cpu_percent="):
            cpu, rss, process = line.split(" ", maxsplit=2)
            cpupct, rss_kib = float(cpu.split("=")[1]), int(rss.split("=")[1])
            require(cpupct >= 10 and rss_kib >= 0 and process.startswith("process="),
                    "invalid snapshot process record")
            processes.append({"cpu_percent": cpupct, "rss_kib": rss_kib,
                              "process": process.removeprefix("process=").strip()})
        else:
            name, value = line.split("=", maxsplit=1)
            require(name not in header, "duplicate snapshot header")
            header[name] = value
    return header, processes


def snapshots(raw, raw_hash, window):
    preflight, before = parse_snapshot(window["preflight"])
    postflight, after = parse_snapshot(window["postflight"])
    pre_hash = digest(window["preflight"].encode())
    require(window["schema"] == "mollu/batch-061/process-snapshots/v1"
            and all(record["execution_id"] == raw["execution_id"]
                    for record in (window, preflight, postflight))
            and preflight["source_sha256"] == raw["source_sha256"]
            and preflight["executable_sha256"] == raw["executable_sha256"]
            and pre_hash == raw["preflight_sha256"] == postflight["preflight_sha256"]
            and postflight["timing_sha256"] == raw_hash and postflight["exit_code"] == "0",
            "snapshot metadata or timing digest differs")
    pre, start, finish, post = (
        datetime.fromisoformat(value) for value in (
            preflight["wall_utc"], raw["started_at"], raw["finished_at"], postflight["wall_utc"]))
    require(pre <= start <= finish < post + timedelta(seconds=1),
            "snapshot timestamps do not bracket the execution")
    return {"before": before, "after": after}


def validate_sample(sample, rows, arm):
    slots = 8192 if arm == A else 16384
    require(sample["rows"] == rows and sample["output_slots"] == slots
            and sample["output_level"] == 0 and sample["output_degree"] == 1
            and abs(sample["output_log2_scale"] - 34) <= 1e-6
            and sample["input_bytes"] == 1835422 and sample["output_bytes"] == 262462,
            "unpaired rows, release metadata or wire footprint")
    require(all(type(sample[stage]) is int and sample[stage] > 0 for stage in STAGES)
            and sample["complete_ns"] == sum(sample[stage] for stage in STAGES)
            and sample["online_ns"] == sum(sample[stage] for stage in STAGES[3:6])
            and 0 <= sample["alignment_ns"] <= sample["activation_ns"]
            and 0 <= sample["real_output_ns"] <= sample["down_ns"]
            and bool(sample["alignment_ns"]) == (arm == B)
            and bool(sample["real_output_ns"]) == (arm == A),
            "timing boundaries or stage durations disagree")
    require(0 <= sample["worst_row_error"] <= 0.15 and 0 <= sample["max_backend_error"] <= 5e-4
            and isfinite(sample["max_difference_to_real_gate"])
            and 0 <= sample["squared_residual"] < float("inf")
            and 0 < sample["expected_energy"] < float("inf")
            and abs(sqrt(sample["squared_residual"] / sample["expected_energy"])
                    - sample["aggregate_error"]) < 1e-12,
            "precision or error metadata fails")


def describe(values):
    return {"median": formatted(median(values)),
            "iqr": [formatted(v) for v in quantiles(values, n=4, method="inclusive")[::2]],
            "range": [formatted(min(values)), formatted(max(values))]}


def replay(raw_path, snapshots_path, *, fixture=None, binary=None, check_sources=False):
    raw, raw_hash = read(raw_path)
    window, window_hash = read(snapshots_path)
    require(raw["schema"] == "mollu/batch-061/stories260k-real-ci-timing/v1"
            and raw["completed"] is True and raw["timing_eligibility"] == "diagnostic_unreserved"
            and raw["gomaxprocs"] == 1 and raw["gogc"] == "100"
            and raw["n"] == 16384 and raw["queries"] == 32
            and raw["steps"] == 2 and raw["key_blocks"] == len(ORDER)
            and raw["fixture_sha256"] == FIXTURE_SHA and tuple(map(tuple, raw["arm_order"])) == ORDER,
            "wrong or incomplete diagnostic campaign")
    if check_sources:
        src = ROOT / "experiments/quantized"
        require(digest(b"".join((src / name).read_bytes() for name in SOURCE_FILES)) == raw["source_sha256"],
                "current Go files differ from compiled source")
    if binary is not None:
        require(digest(binary.read_bytes()) == raw["executable_sha256"], "execution binary differs")
    observed = snapshots(raw, raw_hash, window)
    warmup = raw["warmup_rows"]
    require(len(set(warmup)) == 32 and all(type(i) is int and 0 <= i < 256 for i in warmup),
            "warmup rows overlap the paired cohort")
    if fixture is not None:
        f, fixture_hash = read(fixture)
        require(fixture_hash == FIXTURE_SHA and f["warmup_indices"] == warmup
                and f["splits"] == ["calibration"] * 256 + ["held_out"] * 256,
                "fixture timing rows differ")
    banks = {A: 246437750, B: 248010758}
    for arm, kind in [(A, "Standard"), (B, "ConjugateInvariant")]:
        plan = raw["profile_setup"][arm]
        require(plan["q"] == Q and plan["p"] == P and plan["ring_type"] == kind
                and plan["public_diagonal_coefficient_bytes"] == 117047296
                and plan["input_diagonals"] == [64] and plan["down_diagonals"] == 127
                and len(plan["galois_key_levels"]) == 26,
                "compiled deployment differs from qualification")

    by_arm, by_order, pairs, key_medians = {A: [], B: []}, {A: [], B: []}, [], []
    require(len(raw["blocks"]) == 8, "missing key-block observations")
    for key, order in enumerate(ORDER):
        arms = {}
        for position, arm in enumerate(order):
            block = raw["blocks"][key*2 + position]
            require((block["key_block"], block["position"], block["arm"]) == (key, position, arm)
                    and block["serialized_key_bank_bytes"] == banks[arm] and len(block["samples"]) == 2,
                    "arm execution order, bank footprint or sample count changed")
            validate_sample(block["warmup"], warmup, arm)
            require(block["warmup"]["aggregate_error"] <= 0.05, "warmup model error fails")
            for step, sample in enumerate(block["samples"]):
                start = 256 + 64*key + 32*step
                validate_sample(sample, list(range(start, start+32)), arm)
            arms[arm] = block
            by_arm[arm].append(block)
        block_ratios = []
        for left, right in zip(arms[A]["samples"], arms[B]["samples"], strict=True):
            ratio = right["complete_ns"] / left["complete_ns"]
            block_ratios.append(ratio)
            pairs.append({"key_block": key, "first_row": left["rows"][0], "first_arm": order[0],
                          "ci_over_standard": ratio,
                          "ci_minus_standard_ms": (right["complete_ns"] - left["complete_ns"]) / 1e6})
        key_medians.append(median(block_ratios))
        by_order[order[0]].extend(block_ratios)

    measured = {}
    for arm, blocks in by_arm.items():
        samples = [sample for block in blocks for sample in block["samples"]]
        aggregate = sqrt(sum(s["squared_residual"] for s in samples) / sum(s["expected_energy"] for s in samples))
        require(aggregate <= 0.05, "full timed cohort model error fails")
        metrics = (*STAGES, "alignment_ns", "real_output_ns", "online_ns", "complete_ns")
        measured[arm] = {
            "median_ms": {k: formatted(median(s[k] for s in samples) / 1e6) for k in metrics},
            "aggregate_error": formatted(aggregate),
            "worst_row_error": formatted(max(s["worst_row_error"] for s in samples)),
            "max_backend_error": formatted(max(s["max_backend_error"] for s in samples)),
            "max_difference_to_real_gate": formatted(max(s["max_difference_to_real_gate"] for s in samples)),
            "request_plus_reply_bytes": 2097884,
            "serialized_key_bank_bytes": banks[arm],
            "public_prepared_coefficient_bytes": 117047296,
            "median_allocated_bytes": median(s["allocated_bytes"] for s in samples),
            "median_allocations": median(s["allocations"] for s in samples),
            "timed_gc_cycles": sum(s["gc_cycles"] for s in samples),
            "preparation_ms": formatted(raw["profile_setup"][arm]["preparation_ns"] / 1e6),
            "median_keygen_ms": formatted(median(b["arm_keygen_ns"] for b in blocks) / 1e6),
            "median_context_ms": formatted(median(b["context_ns"] for b in blocks) / 1e6),
        }
    ratios, deltas = ([pair[k] for pair in pairs] for k in ("ci_over_standard", "ci_minus_standard_ms"))
    return {
        "schema": "mollu/batch-061/stories260k-real-ci-timing-replay/v1",
        "raw_sha256": raw_hash, "process_snapshot_sha256": window_hash,
        "timing_eligibility": raw["timing_eligibility"], "observed_processes": observed,
        "arms": measured, "paired_samples": pairs, "independent_key_blocks": len(ORDER),
        "paired_latency_ratio": describe(ratios), "paired_latency_delta_ms": describe(deltas),
        "median_ratio_by_key_block": [formatted(v) for v in key_medians],
        "median_ratio_by_first_arm": {arm: formatted(median(values)) for arm, values in by_order.items()},
        "passes_practical_latency_target": median(ratios) <= 0.95 and max(key_medians) < 1,
        "combined_process_peak_rss_bytes": raw["process_peak_rss_bytes"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCHMARKS / "batch-061-stories-ffn-ci-timing-m1max.json")
    parser.add_argument("--snapshots", type=Path, default=BENCHMARKS / "batch-061-stories-ffn-ci-process-snapshots.json")
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--check-current-sources", action="store_true")
    args = parser.parse_args()
    result = replay(args.raw, args.snapshots, fixture=args.fixture, binary=args.binary,
                    check_sources=args.check_current_sources)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
