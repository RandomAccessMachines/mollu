"""Validate and summarize the paired inherited-input FFN receipts."""

import argparse
from datetime import datetime
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median
from uuid import UUID

from experiments.stories_ffn_single_query_replay import FIXTURE, P, Q, ROOT, digest, require


ARMS = ("diagonal", "striped")
SOURCES = ("stories_ffn_inherited_test.go", "stories_ffn_inherited_campaign_test.go",
           "stories_ffn_single_query_test.go", "stories_ffn_ckks_test.go",
           "stories_ffn_blocked_eight_test.go", "stories_ffn_real_ci_test.go",
           "circuit_ckks_test.go", "go.mod", "go.sum")
ODD_SOURCES = ("stories_ffn_odd_stride_test.go", "stories_ffn_odd_stride_campaign_test.go", *SOURCES)
LAYER_SOURCES = ("stories_first_layer_campaign_test.go", "stories_first_layer_prefix_test.go", *ODD_SOURCES)
ADJUSTED_LAYER_SOURCES = ("stories_first_layer_adjusted_test.go", "stories_first_layer_square_primes_test.go",
                          "stories_first_layer_wide_p_test.go", *LAYER_SOURCES)
BASIS_LAYER_SOURCES = ("stories_first_layer_basis_test.go", "stories_quotient_down_test.go", *ADJUSTED_LAYER_SOURCES)
COMMUTED_LAYER_SOURCES = ("stories_commuted_layer_campaign_test.go", "stories_commuted_rms_test.go", *BASIS_LAYER_SOURCES)
ATTRIBUTION_LAYER_SOURCES = ("stories_layer_attribution_test.go", *BASIS_LAYER_SOURCES)
LADDER_LAYER_SOURCES = ("stories_activation_ladder_test.go", "stories_commuted_layer_campaign_test.go",
                        "stories_layer_attribution_test.go", "stories_commuted_rms_test.go", *BASIS_LAYER_SOURCES)
RESTORED_LAYER_SOURCES = ("stories_restored_commuted_layer_test.go", "stories_restored_commuted_rms_test.go",
                          "stories_restored_cpu_test.go", *LADDER_LAYER_SOURCES)
PROJECTED_LAYER_SOURCES = ("stories_projected_commuted_test.go", *RESTORED_LAYER_SOURCES)
PARTS = ("projections_ns", "activation_ns", "down_ns", "real_output_ns",
         "response_codec_ns", "decrypt_ns", "decode_ns")


def source_digest(names):
    source = ROOT / "experiments/quantized"
    return digest(b"".join((source / n).read_bytes() for n in names))


def read_receipt(path, observer_path, mode, batch, *, fixture=FIXTURE, degree=16_384, primes=Q, special=P, completed=True):
    raw = path.read_bytes()
    run, observed = json.loads(raw), json.loads(observer_path.read_bytes())
    fields = ("pid", "execution_id", "source_sha256", "binary_sha256")
    require(run["mode"] == mode and run["completed"] is completed
            and observed["schema"] == f"mollu/batch-{batch}/process/v1"
            and (observed["exit_code"] == 0 if completed else observed["exit_code"] != 0)
            and observed["reservation"] is False
            and observed["artifact_sha256"] == digest(raw)
            and all(run[k] == observed[k] for k in fields), "incomplete or unbound execution")
    require(str(UUID(run["execution_id"])) == run["execution_id"]
            and run["fixture_sha256"] == fixture and run["ring_degree"] == degree
            and tuple(run["q"]) == primes and tuple(run["p"]) == special and run["default_log_scale"] == 34
            and run["gomaxprocs"] == 1 and run["gogc"] == "100", "experiment contract changed")
    clock = [observed["preflight"], observed["launch"], *observed["active"],
             observed["finish"], observed["postflight"]]
    parse = datetime.fromisoformat
    require(len(clock) > 4 and all(a["monotonic_ns"] < b["monotonic_ns"] for a, b in zip(clock, clock[1:]))
            and parse(clock[1]["time"]) <= parse(run["started_utc"]) < parse(run["ended_utc"])
            <= parse(clock[-2]["time"]), "observer misses run interval")
    processes = sorted({task["command"] for shot in observed["active"] for task in shot["tasks"]
                        if task["pid"] != run["pid"]})
    return run, digest(raw), processes, len(observed["active"])


def level_histogram(plan):
    caps = plan["galois_key_levels"]
    require("1" not in caps and set(caps.values()) <= {0, 1, 6}
            and plan["relinearization_level"] == 5, "unexpected Galois or relin level")
    levels = [list(caps.values()).count(l) for l in (6, 1, 0)]
    payload = 16 * 16_384 * sum((l + 1)*(l + 2) for l in [5, *caps.values()])
    require(plan["modeled_key_coefficient_bytes"] == payload, "key geometry no longer matches")
    return levels


def inspect_pair(samples, arms, row, slots, *, qualification):
    hashes = set()
    for arm, sample in zip(arms, samples, strict=True):
        hashes.add(bytes.fromhex(sample["input_sha256"]))
        require(sample["arm"] == arm and sample["rows"] == [row]
                and sample["output_slots"] == slots[arm] and sample["output_level"] == 0
                and sample["output_degree"] == 1 and abs(sample["output_log2_scale"]-34) <= 1e-6,
                "wrong sample, order or output metadata")
        require(0 <= sample["max_backend_error"] <= 5e-4 and 0 <= sample["worst_row_error"] <= 0.15
                and 0 <= sample["squared_residual"] < math.inf
                and 0 < sample["expected_energy"] < math.inf, "invalid encrypted output")
        require(all(sample[k] > 0 for k in PARTS) and sum(sample[k] for k in PARTS) == sample["complete_ns"]
                and sum(sample[k] for k in PARTS[:4]) == sample["online_ns"]
                and all(sample[k] == 0 for k in ("encode_ns", "encrypt_ns", "request_codec_ns")),
                "timing boundaries changed")
        if qualification:
            require(0 <= sample["max_projection_error"] <= 5e-4
                    and 0 <= sample["garbage_magnitude"] < math.inf, "projection was not qualified")
    require(len(hashes) == 1 and len(next(iter(hashes))) == 32, "paired input did not match")
    return hashes.pop()


def aggregate(samples):
    rel = math.sqrt(sum(s["squared_residual"] for s in samples) / sum(s["expected_energy"] for s in samples))
    require(rel <= 0.05, "original-model aggregate gate failed")
    return round(rel, 10)


def compare(rows, base, candidate, field):
    pairs = list(zip(rows[candidate], rows[base], strict=True))
    ratios = [Fraction(a[field], b[field]) for a, b in pairs]
    by_block = [median(ratios[i:i+2]) for i in range(0, len(ratios), 2)]
    favorable = sum(x < 1 for x in by_block)
    fmt = lambda x: round(float(x), 9)
    return dict(median_ratio=fmt(median(ratios)), minimum_ratio=fmt(min(ratios)),
                maximum_ratio=fmt(max(ratios)), block_ratios=list(map(fmt, by_block)),
                candidate_first_median_ratio=fmt(median(ratios[2::4]+ratios[3::4])),
                candidate_second_median_ratio=fmt(median(ratios[0::4]+ratios[1::4])),
                median_difference_ns=median(a[field]-b[field] for a, b in pairs),
                favorable_key_blocks=favorable, individual_wins=sum(r < 1 for r in ratios),
                speed_gate=median(ratios) <= Fraction(19, 20) and favorable >= 8)


def check_odd_plan(plan):
    babies = [33*r for r in range(16)]
    giants = [33*16*q for q in range(-4, 4)]
    folds = [1 << i for i in range(6, 13)]
    require(plan["output_stride"] == 1 and plan["logical_slots"] == 256
            and plan["anchor_stride"] == 33 and plan["bs_width"] == 16
            and plan["baby_steps"] == babies and plan["giant_steps"] == giants
            and plan["folds"] == folds, "odd-stride geometry changed")
    caps = {"32767": 1}
    for level, steps in ((6, (1, 2, 4, 8, 16, 32)), (1, babies[1:] + [g for g in giants if g]), (0, folds)):
        for k in steps:
            label = str(pow(5, k % 8192, 32768))
            caps[label] = max(caps.get(label, -1), level)
    require(plan["galois_key_levels"] == caps, "odd-stride key union differs from the layout")


def replay(qualification, qual_process, timing, process, *, check_sources=False, batch="070"):
    q, q_hash, _, _ = read_receipt(qualification, qual_process, "qualification", batch)
    t, t_hash, others, observations = read_receipt(timing, process, "timing", batch)
    if batch == "070":
        arms, schema, sources = ARMS, "stories260k-inherited", SOURCES
        slots = dict(zip(arms, (256, 8192), strict=True))
        expected_levels = ((14, 9, 2), (6, 22, 2))
    elif batch == "072":
        arms, schema, sources = ("diagonal", "odd_stride"), "stories260k-odd-stride", ODD_SOURCES
        slots = dict.fromkeys(arms, 256)
        expected_levels = ((14, 9, 2), (6, 23, 7))
    else:
        raise ValueError("invalid inherited-FFN batch")
    expected_prepared = (117047296, 51773440)
    require(q["execution_id"] != t["execution_id"] and t["qualification_sha256"] == q_hash
            and all(q[k] == t[k] for k in ("source_sha256", "source_revision", "binary_sha256")),
            "wrong qualification for timing")
    if check_sources:
        require(t["source_sha256"] == source_digest(sources), "source changed since recorded execution")
    for run in q, t:
        require(run["schema"] == f"mollu/batch-{batch}/{schema}/v1" and set(run["plans"]) == set(arms),
                "wrong runner or planned arms")
        for a, levels, prepared in zip(arms, expected_levels, expected_prepared, strict=True):
            plan = run["plans"][a]
            require(tuple(level_histogram(plan)) == levels and plan["prepared_coefficient_bytes"] == prepared,
                    "key inventory or prepared data changed")
        if batch == "072":
            check_odd_plan(run["plans"]["odd_stride"])
    keys = q["qualification"]["key_bytes"]
    require(all(keys[a] > q["plans"][a]["modeled_key_coefficient_bytes"] for a in arms),
            "serialized keys must include their coefficient payload")
    accuracy = {}
    input_ids = set()
    for cohort, start in (("calibration", 0), ("held_out", 256)):
        observations_q = q["qualification"][cohort]
        require(len(observations_q) == 32, "wrong qualification count")
        for i, row in enumerate(range(start, start+16)):
            input_ids.add(inspect_pair(observations_q[2*i:2*i+2], arms, row, slots, qualification=True))
        accuracy[cohort] = {a: dict(
            aggregate_error=aggregate(observations_q[i::2]),
            max_backend_error=max(s["max_backend_error"] for s in observations_q[i::2]),
            max_projection_error=max(s["max_projection_error"] for s in observations_q[i::2]),
            max_garbage_magnitude=max(s["garbage_magnitude"] for s in observations_q[i::2]),
        ) for i, a in enumerate(arms)}
    rows = {a: [] for a in arms}
    require(len(t["blocks"]) == 10, "wrong number of key blocks")
    for i, b in enumerate(t["blocks"]):
        order = arms if i % 2 == 0 else arms[::-1]
        require(b["block"] == i and tuple(b["order"]) == order and len(b["samples"]) == 4,
                "unbalanced key-block order or missing sample")
        input_ids.add(inspect_pair(b["warmup"], order, 16+i, slots, qualification=False))
        for j in range(2):
            pair = b["samples"][2*j:2*j+2]
            input_ids.add(inspect_pair(pair, order, 272+2*i+j, slots, qualification=False))
            for s in pair:
                rows[s["arm"]].append(s)
        require(all(b["setup"][a]["key_bytes"] == keys[a] and b["setup"][a]["keygen_ns"] > 0 for a in arms),
                "realized key payload varied during timing")

    require(len(input_ids) == 62, "an initial ciphertext was reused across rows or runs")
    stats = {}
    for a, samples in rows.items():
        frames = {(s["input_bytes"], s["output_bytes"]) for s in samples}
        require(len(frames) == 1 and min(next(iter(frames))) > 0, "ciphertext transport size changed")
        stats[a] = dict(
            medians={k: median(s[k] for s in samples) for k in
                     ("online_ns", "complete_ns", *PARTS, "allocated_bytes", "allocations", "gc_cycles")},
            key_bytes=keys[a], wire_bytes=sum(frames.pop()),
            modeled_key_coefficient_bytes=t["plans"][a]["modeled_key_coefficient_bytes"],
            prepared_coefficient_bytes=t["plans"][a]["prepared_coefficient_bytes"],
            median_keygen_ns=median(b["setup"][a]["keygen_ns"] for b in t["blocks"]),
            aggregate_error=aggregate(samples), max_backend_error=max(s["max_backend_error"] for s in samples),
        )
    baseline, candidate = (stats[a] for a in arms)
    storage_gate = candidate["wire_bytes"] <= baseline["wire_bytes"] and candidate["key_bytes"] <= baseline["key_bytes"] and (
        Fraction(candidate["wire_bytes"], baseline["wire_bytes"]) <= Fraction(19, 20)
        or Fraction(candidate["key_bytes"], baseline["key_bytes"]) <= Fraction(19, 20))
    online = compare(rows, *arms, "online_ns")
    return dict(schema=f"mollu/batch-{batch}/inherited-ffn-replay/v1", diagnostic=True,
                timing_sha256=t_hash, process_observations=observations, other_processes=others,
                process_peak_rss_bytes=t["process_peak_rss_bytes"], qualification=accuracy,
                arm_stats=stats, online=online, through_release=compare(rows, *arms, "complete_ns"),
                storage_gate=storage_gate, diagnostic_joint_gate=online["speed_gate"] and storage_gate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", choices=("070", "072"), default="070")
    parser.add_argument("--qualification", type=Path)
    parser.add_argument("--qual-process", type=Path)
    parser.add_argument("--timing", type=Path)
    parser.add_argument("--process", type=Path)
    parser.add_argument("--check-current-sources", action="store_true")
    a = parser.parse_args()
    prefix = ROOT / ("benchmarks/batch-070-inherited-ffn" if a.batch == "070" else "benchmarks/batch-072-odd-stride-ffn")
    inputs = [path or Path(f"{prefix}-{suffix}.json") for path, suffix in zip(
        (a.qualification, a.qual_process, a.timing, a.process), ("qualification", "qual-process", "m1max", "process"), strict=True)]
    print(json.dumps(replay(*inputs, batch=a.batch, check_sources=a.check_current_sources), indent=2))


if __name__ == "__main__":
    main()
