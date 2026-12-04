"""Validate and summarize B265's prepared residual-and-energy packets."""

import argparse
import base64
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median, quantiles
import struct

from experiments.execution_provenance import (
    CLOCK_DRIFT_NS, PAIRED_RMS, configuration, file_sha256, inspect_execution, is_digest,
    positive_int, require, strict_json,
)
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b263_paired_head import exact_fixture
from experiments.replay_b264_paired_chunk import N, P, Q, SLOTS, wire
from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "experiments/quantized/stories_b265_paired_transport_test.go"
ARMS = "ABC"
SCHEMA = "mollu-batch265-paired-transport/v1"
F46_SHA = "75ec025613aaf18e4a97b2d95d82a3b34ad5ce52c48c3dd2ec057b21d1551b78"
INITIAL_PILOT = ("60449bcdfe3dd95f3c4c2dc754a6fcbc2d8b5487",
                 "ca7ffe19f8d9b02e6701fa838e2b02f7c03607f4b7e3a75c5e9abe7327e22109")


def bank_bytes(block, seen):
    def g(shift):
        return pow(5, shift, 2*N)

    inventory = [("relinearize", 0, 1, 160), ("conjugate", 2*N-1, 1, 176)]
    inventory += [(f"rotate_{s}", g(s), 1, 176) for s in (1024, 2048)]
    inventory += [(f"rotate_{s}", g(s), 0, 112) for s in (16, 32, 64, 128, 256, 512)]
    bank = block["union_keys"]
    require(block["key_sha256"] == bank[0]["seeded_wire"]["sha256"], "wrong shared B265 key identity")
    seeded, expanded = 0, 0
    for key, (name, element, cap, header) in zip(bank, inventory, strict=True):
        rows = cap+1
        require((key["q_level"], key["p_level"], key["rows"], key["galois_element"]) == (cap, 0, rows, element),
                "B265 key closure changed")
        size = wire(key["seeded_wire"], name, Q[:rows]+(P,), rows, header, seen)
        require(key["expanded_coefficient_bytes"] == 2*(size-header), "wrong B265 expanded coefficient bytes")
        seeded += size
        expanded += key["expanded_coefficient_bytes"]
    return seeded, expanded


def metadata(sample):
    for field, level in (("residual_metadata", 1), ("energy_metadata", 0)):
        meta = sample[field]
        scale = Fraction(2**51) if level else Fraction(7*2**102, Q[1])
        require((meta["n"], meta["slots"], meta["level"], meta["degree"], meta["log_rows"], meta["log_cols"],
                 meta["is_batched"], meta["is_ntt"], meta["is_montgomery"]) ==
                (N, SLOTS, level, 1, 0, 12, True, True, False) and
                abs(parse_hex(meta["scale_hex"])-scale) <= scale*Fraction(1, 2**126), "bad B265 output metadata")


def sample_gate(sample, seen):
    metadata(sample)
    require(sample["request_bytes"] == [2*N*2*8+334]*5 and
            sample["response_bytes"] == [2*N*2*8+334, 2*N*8+318], "wrong B265 native packet")
    hashes = sample["output_sha256"]
    require(len(hashes) == len(set(hashes)) == 2 and all(is_digest(h) and h not in seen for h in hashes),
            "lost or reused B265 output identity")
    seen.update(hashes)
    errors = sample["model_max"] + sample["prepared_max"]
    require(len(sample["model_max"]) == len(sample["prepared_max"]) == len(sample["failures"]) == 2 and
            all(type(e) in (float, int) and math.isfinite(e) and e >= 0 for e in errors), "nonfinite B265 error data")
    expected = max(errors) <= 0.0005 and sample["failures"] == ["", ""]
    require(sample["gate_passed"] is expected, "B265 error gate disagrees with recorded observations")
    return expected


def check_roster(report, config, timed):
    require((report["schema"], report["log_n"], report["slots"], report["q"], report["p"], report["timing_class"]) ==
            (SCHEMA, config["log_n"], SLOTS, list(Q), [P], "bound_cpu_candidate" if timed else "accuracy_only"),
            "wrong B265 source profile")
    initial_pilot = not timed and (report["compiled_source_revision"], report["driver_sha256"]) == INITIAL_PILOT
    require(report["fixture_sha256"] == config["fixture_sha256"] and report["b170_sha256"] == config["b170_sha256"]
            and report["clear_f46_sha256"] == F46_SHA and is_digest(report["compiled_source_revision"], 40)
            and (report["driver_sha256"] == file_sha256(DRIVER) or initial_pilot), "B265 public material mismatch")
    draws, inputs = (config["draws"], config["timed_inputs"]) if timed else (2, 1)
    require(len(report["blocks"]) == draws, "missing B265 block")
    seen = set()
    gates = []
    for draw, block in enumerate(report["blocks"]):
        order = config["arm_order"][draw]
        require((block["draw"], block["order"]) == (draw, order), "wrong B265 key order")
        require(bank_bytes(block, seen) == (2360656, 4718592), "wrong B265 union size")
        if initial_pilot:
            require(block["warmup_order"] == [], "old B265 pilot reports a warmup")
        warmups = [] if initial_pilot else block["warmups"]
        warmup_order = [(s["arm"], s["input"]) for s in warmups]
        require(warmup_order == ([(a, -1) for a in order] if timed else []), "wrong B265 warmup order")
        gates.extend(sample_gate(s, seen) for s in warmups)
        require([(s["arm"], s["input"]) for s in block["samples"]] == [(a, j) for a in order for j in range(inputs)],
                "missing or reordered B265 samples")
        gates.extend(sample_gate(s, seen) for s in block["samples"])
    require(report["execution_complete"] is True and isinstance(report["accepted"], bool) and report["accepted"] ==
            (report["numerical_status"] == "pass") == all(gates), "wrong B265 gate outcome")


def validate_report(report, config, start, end):
    check_roster(report, config, timed=True)
    run_uuid = report["execution"]["run_uuid"]
    count, previous = 0, start
    for block in report["blocks"]:
        for sample in block["samples"]:
            execution = sample["execution"]
            a, b = (execution[field] for field in ("started_wall_ns", "ended_wall_ns"))
            duration = sample["wall_ns"]
            stages = sample["stages_ns"]
            require(execution["run_uuid"] == run_uuid and positive_int(a) and positive_int(b) and previous <= a < b <= end and
                    positive_int(duration) and abs((b-a)-duration) <= CLOCK_DRIFT_NS, "unbound B265 sample interval")
            require(len(stages) == 4 and all(positive_int(x) for x in stages) and sum(stages) == duration and
                    all(positive_int(sample[field]) for field in ("process_cpu_ns", "allocated_bytes")) and
                    type(sample["gc_cycles"]) is int and sample["gc_cycles"] >= 0, "bad B265 timing or allocation record")
            previous = b
            count += 1
    return count


def pilot(path, binary=None):
    report = strict_json(path.read_bytes())
    check_roster(report, configuration(PAIRED_RMS), timed=False)
    require(report["accepted"], "B265 pilot failed its acceptance gate")
    if binary:
        require(report["execution"]["executable_sha256"] == file_sha256(binary), "wrong B265 pilot executable")
    b170 = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
    _, *targets = exact_fixture(strict_json(fixture_bytes()), strict_json(b170.read_bytes()))
    checked = 0
    for block in report["blocks"]:
        for sample in block["samples"]:
            paired = sample["arm"] != "B"
            stride = 16 if paired else 32
            require(len(sample["decoded_le"]) == len(targets), "missing B265 pilot encrypted state")
            for j, encoded in enumerate(sample["decoded_le"]):
                words = base64.b64decode(encoded, validate=True)
                require(len(words) == 16*SLOTS, "incomplete B265 pilot decode")
                worst = [Fraction(0), Fraction(0)]
                for i, (x, y) in enumerate(struct.iter_unpack("<dd", words)):
                    require(math.isfinite(x) and math.isfinite(y) and
                            (not j or (-1 < x < 1 and (not paired or -1 < y < 1))), "wrong B265 complex chart")
                    query, feature = i % stride, i // stride % 64
                    k = query if j else query*64+feature
                    other = k + (16 if j else 16*64)
                    for ref, target in enumerate(targets[j]):
                        iy = target[other] if paired else 0
                        error = (Fraction(x)-target[k])**2 + (Fraction(y)-iy)**2
                        worst[ref] = max(worst[ref], error)
                require(all(w <= Fraction(1, 2000)**2 for w in worst) and
                        all(abs(math.sqrt(w)-sample[field][j]) <= 8e-15 for w, field in
                            zip(worst, ("prepared_max", "model_max"), strict=True)), "wrong B265 pilot complex error")
                checked += SLOTS
    require(checked == 2*len(ARMS)*len(targets)*SLOTS, "incomplete B265 physical sample coverage")
    return {"validated_slots": checked, "campaign_sha256": file_sha256(path),
            "compiled_source_revision": report["compiled_source_revision"], "arms": arm_metrics(report, timed=False)}


def arm_metrics(report, timed):
    output = {}
    for arm in ARMS:
        samples = [s for block in report["blocks"] for s in block["samples"] if s["arm"] == arm]
        result = {f"maximum_{field}_{state}": max(s[field][i] for s in samples)
                  for field in ("model_max", "prepared_max") for i, state in enumerate(("residual", "energy"))}
        result["count"] = len(samples)
        result["request_and_reply_bytes"] = sum(samples[0]["request_bytes"]) + sum(samples[0]["response_bytes"])
        if timed:
            for key in ("wall_ns", "process_cpu_ns", "allocated_bytes"):
                result[f"median_{key}"] = median(s[key] for s in samples)
            result["median_stages_ns"] = [median(s["stages_ns"][j] for s in samples) for j in range(4)]
            result["total_gc_cycles"] = sum(s["gc_cycles"] for s in samples)
        output[arm] = result
    return output


def contrasts(report):
    values = {}
    for num, den in (("B", "A"), ("B", "C"), ("C", "A")):
        rows = []
        for block in report["blocks"]:
            n, d = [sum(s["wall_ns"] for s in block["samples"] if s["arm"] == arm) for arm in (num, den)]
            rows.append({"draw": block["draw"], "order": block["order"], "ratio": n/d, "difference_ns": n-d})
        ratios = [d["ratio"] for d in rows]
        strata = {letter: median(d["ratio"] for d in rows if d["order"].index(letter) <
                                 d["order"].index(den if letter == num else num)) for letter in (num, den)}
        values[f"{num}/{den}"] = {"blocks": rows, "median_wall_ratio": median(ratios),
                                   "range": [min(ratios), max(ratios)],
                                   "quartiles": quantiles(ratios, n=4, method="inclusive"),
                                   "faster_blocks": sum(q < 1 for q in ratios), "first_arm_strata": strata,
                                   "median_difference_ns_for_two_requests": median(d["difference_ns"] for d in rows)}
    return values


def campaign(directory, require_eligible=False):
    path = directory / "campaign.json"
    evidence = inspect_execution(directory / "observer.json", path)
    status = evidence["eligibility"]
    eligible = status["timing_eligibility"] == "eligible"
    require(not require_eligible or eligible, "B265 timing evidence did not qualify")
    if status["provenance_validation"] != "pass":
        return {"evidence": evidence}
    report = strict_json(path.read_bytes())
    comparison = contrasts(report)
    target = all(comparison[k]["median_wall_ratio"] <= 0.95 and comparison[k]["faster_blocks"] == 12
                 for k in ("B/A", "B/C"))
    return {"evidence": evidence, "arms": arm_metrics(report, timed=True), "contrasts": comparison,
            "practical_latency_target": ("pass" if target else "miss") if eligible else "ineligible"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", nargs="?", type=Path)
    parser.add_argument("--pilot", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--require-eligible", action="store_true")
    args = parser.parse_args()
    if bool(args.campaign) == bool(args.pilot) or (args.binary and not args.pilot) or (args.require_eligible and args.pilot):
        parser.error("supply one campaign directory or a pilot receipt (optionally with its binary)")
    result = pilot(args.pilot, args.binary) if args.pilot else campaign(args.campaign, args.require_eligible)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
