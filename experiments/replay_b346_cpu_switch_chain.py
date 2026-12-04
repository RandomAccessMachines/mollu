"""Validate B346 execution and replay the fixed switch-chain storage model."""

import argparse
import math
from pathlib import Path
from statistics import median

from .execution_provenance import CLOCK_DRIFT_NS, audit_execution, is_digest, positive_int, require, strict_json

DECK = [[1, 64], [1, 64], [3, 64], [3, 64], [1, 49], [3, 49],
        [1, 33], [1, 33], [3, 20], [3, 20], [1, 17], [1, 15]]
ORDER = [["native", "protected"], ["protected", "native"]] * 2
B346_CONFIG = {"mode": "cpu-switch-chain", "log_n": 10, "log_slots": 9, "draws": 4,
               "timed_inputs": 2, "warmups": 1, "chain": DECK, "arm_order": ORDER,
               "gomaxprocs": 1, "gomemlimit": "1200MiB", "gogc": "100",
               "basis_sha256": "decc8970e7184f52e27329536683a9b263a525edcb5b322a8219d24f23a236f0",
               "spec_sha256": "e6617722c7af4b294cf80ec7514b90c55642659acaf891b4e428787d1e1c9705",
               "fixture_namespace": "b346-chain/0"}
SLAB_BYTES = 2 * 1024 * 8
ARENA_BYTES = 192 * SLAB_BYTES
SOURCE_BYTES = 2 * 4 * (64 + 16) * SLAB_BYTES
STATE_BYTES = 2 * 64 * SLAB_BYTES
SCRATCH_BYTES = 6 * (64 + 16) * 1024 * 8 + 64 * SLAB_BYTES
NATIVE_WORK = {"lowerings": len(DECK), "arena_hits": 0, "arena_misses": 0,
               "hit_batches": 0, "miss_batches": 0, "staged_key_bytes": 0,
               "peak_populated_slots": 0, "evictions": 0, "promotions": 0, "final_persistent_slots": 0}


def reference_work():
    """Simulate key-family, row, basis-plane and prime-ordinal identities."""
    decks = [
        [(shift, row, plane, limb) for row in range((width + 15) // 16)
         for plane, size in enumerate([width, 16]) for limb in range(size)]
        for shift, width in DECK
    ]
    ordinal = {key: index for index, key in enumerate(dict.fromkeys(key for deck in decks for key in deck))}
    work = NATIVE_WORK.copy()
    held = set()
    for j, deck in enumerate(decks):
        hits = held & set(deck)
        misses = [key for key in deck if key not in held]
        work["arena_hits"] += len(hits)
        work["arena_misses"] += len(misses)
        work["hit_batches"] += (len(hits) + 31) // 32
        work["miss_batches"] += (len(misses) + 31) // 32
        work["peak_populated_slots"] = max(work["peak_populated_slots"], len(held))
        next_use = {key: i for i in range(len(decks) - 1, j, -1) for key in decks[i]}
        selected = set(sorted(held | set(misses), key=lambda key: (next_use.get(key, len(decks)), ordinal[key]))[:160])
        work["evictions"] += len(held - selected)
        held &= selected
        for start in range(0, len(misses), 32):
            batch = misses[start:start+32]
            work["peak_populated_slots"] = max(work["peak_populated_slots"], len(held) + len(batch))
            promoted = selected.intersection(batch)
            work["promotions"] += len(promoted)
            held.update(promoted)
        require(held == selected, "abstract promotion differs from selected exit")
    work["staged_key_bytes"] = work["arena_misses"] * SLAB_BYTES
    work["final_persistent_slots"] = len(held)
    return work


def validate_report(report, config, started, ended):
    require(report["configuration"] == config == B346_CONFIG, "B346 report configuration mismatch")
    require(positive_int(report["common_process_peak_rss_bytes"]), "B346 missing process high-water RSS")
    require(report["execution_complete"] is True and report["accepted"] is True and report["numerical_status"] == "pass",
            "B346 preserved failure or incomplete execution")
    require(not report.get("first_failure"), "B346 accepted receipt records a failure")
    blocks = report["key_blocks"]
    require(len(blocks) == config["draws"], "B346 missing key blocks")
    expected_work = reference_work()
    seen_keys, seen_inputs = set(), set()
    previous_end, count = started, 0

    for draw, block in enumerate(blocks):
        require(block["independent_draw"] == draw and positive_int(block["key_generation_ns"]), "B346 invalid key block")
        require(len(block["common_key_sha256"]) == 2, "B346 missing common key digests")
        for digest in block["common_key_sha256"]:
            require(is_digest(digest) and digest not in seen_keys, "B346 duplicate or malformed key digest")
            seen_keys.add(digest)
        qualified = block["qualified"]
        require(len(qualified) == 3, "B346 missing qualification or disjoint warmup")
        for i, fixture in enumerate(qualified):
            require(fixture["fixture_id"] == 3 * draw + i and is_digest(fixture["input_sha256"])
                    and fixture["input_sha256"] not in seen_inputs, "B346 inconsistent distinct ciphertext fixture")
            seen_inputs.add(fixture["input_sha256"])
            require(len(fixture["identical_checkpoint_sha256"]) == len(DECK)
                    and all(is_digest(h) for h in fixture["identical_checkpoint_sha256"]),
                    "B346 missing checkpoints")
            errors = fixture["checkpoint_max_complex_error"]
            require(len(errors) == len(DECK) and all(type(x) in (float, int) and math.isfinite(x) and 0 <= x <= 1e-5 for x in errors),
                    "B346 missing or invalid complex errors")
            require(fixture["protected_work"] == expected_work, "B346 qualified schedule differs from reference")
        arms = block["timed_in_execution_order"]
        require([arm["name"] for arm in arms] == ORDER[draw], "B346 arm order differs from frozen order")
        for arm in arms:
            protected = arm["name"] == "protected"
            plan_ns = arm["public_plan_ns"]
            require(positive_int(arm["prepare_ns"]) and 0 <= plan_ns <= arm["prepare_ns"]
                    and (plan_ns > 0) == protected, "B346 plan or preparation boundary differs")
            memory = arm["named_backing"]
            require(memory["common_expanded_source_bytes"] == SOURCE_BYTES
                    and memory["arena_coefficients_bytes"] == (ARENA_BYTES if protected else 0)
                    and memory["owned_coefficient_scratch_bytes"] == (SCRATCH_BYTES if protected else 0)
                    and memory["chain_coefficient_buffers_bytes"] == STATE_BYTES, "B346 memory shape differs")
            require(all(type(memory[name]) is int and (memory[name] > 0 if protected else memory[name] == 0)
                        for name in ("request_slice_backing_bytes", "descriptor_backing_bytes", "plan_selected_ids")),
                    "B346 unaccounted plan or descriptor storage")
            require(arm["disjoint_warmup_sha256"] == qualified[0]["identical_checkpoint_sha256"][-1],
                    "B346 warmup differs from qualified ciphertext")
            samples = arm["samples"]
            require(len(samples) == config["timed_inputs"], "B346 missing timed chain")
            for i, sample in enumerate(samples, 1):
                fixture = qualified[i]
                require(sample["fixture_id"] == fixture["fixture_id"]
                        and sample["input_sha256"] == fixture["input_sha256"]
                        and sample["output_sha256"] == fixture["identical_checkpoint_sha256"][-1],
                        "B346 timed input or result is not paired to qualification")
                exec_info = sample["execution"]
                first, last = exec_info["started_wall_ns"], exec_info["ended_wall_ns"]
                require(exec_info["run_uuid"] == report["execution"]["run_uuid"]
                        and positive_int(first) and positive_int(last) and previous_end <= first < last <= ended,
                        "B346 unbound or disordered sample interval")
                elapsed = sample["whole_chain_ns"]
                require(positive_int(elapsed) and abs(last - first - elapsed) <= CLOCK_DRIFT_NS,
                        "B346 invalid whole-chain interval")
                require(sample["work"] == (expected_work if protected else NATIVE_WORK),
                        "B346 timed work differs from reference")
                require(all(type(sample[k]) is int and sample[k] >= 0
                            for k in ("online_mallocs_delta", "online_total_alloc_delta", "online_gc_delta")),
                        "B346 missing allocation or GC counters")
                previous_end = last
                count += 1
    return count


def summarize(report):
    blocks = []
    for block in report["key_blocks"]:
        arms = {arm["name"]: arm for arm in block["timed_in_execution_order"]}
        a, b = (arms[name]["samples"] for name in ("native", "protected"))
        pairs = [{"ratio": y["whole_chain_ns"] / x["whole_chain_ns"],
                  "difference_ns": y["whole_chain_ns"] - x["whole_chain_ns"],
                  "native_ns": x["whole_chain_ns"], "protected_ns": y["whole_chain_ns"]}
                 for x, y in zip(a, b, strict=True)]
        blocks.append({"draw": block["independent_draw"], "first": block["timed_in_execution_order"][0]["name"],
                       "pairs": pairs, "median_ratio": median(pair["ratio"] for pair in pairs)})
    ratios = [pair["ratio"] for block in blocks for pair in block["pairs"]]
    med = median(ratios)
    return {"independent_key_draws": len(blocks), "within_key_pairs": len(ratios), "individual_blocks": blocks,
            "median_ratio": med, "range": [min(ratios), max(ratios)],
            "median_paired_difference_ns": median(pair["difference_ns"] for block in blocks for pair in block["pairs"]),
            "order_median_ratios": {arm: median(pair["ratio"] for block in blocks if block["first"] == arm
                                               for pair in block["pairs"]) for arm in ("native", "protected")},
            "target_met": med <= .95 and all(block["median_ratio"] < 1 for block in blocks),
            "common_process_peak_rss_bytes": report["common_process_peak_rss_bytes"]}


def main():
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attempt", nargs="?", type=Path)
    args = parser.parse_args()
    if args.attempt is None:
        result = reference_work()
    else:
        campaign = args.attempt / "campaign.json"
        attestation = audit_execution(args.attempt / "observer.json", campaign)
        result = {"attestation": attestation, "summary": summarize(strict_json(campaign.read_bytes()))}
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
