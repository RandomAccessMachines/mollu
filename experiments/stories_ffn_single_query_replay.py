"""Check and summarize the post-fold single-token CKKS experiment."""

import argparse
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parent.parent
ARMS = ("diagonal", "repeated_slots", "coefficient_trace", "compact_slots", "compact_coefficients")
SLOT_CONTROLS = (ARMS[0], ARMS[1], ARMS[3])
MODELED_KEYS = (231735296, 135266304, 135266304, 134742016, 134742016)
PREPARED = (117047296, 93847552, 93847552, 51773440, 51773440)
Q = (140737488486401, 17179672577, 17180262401, 17179410433, 17180393473, 17181442049, 17183014913)
P = (4503599627763713,)
FIXTURE = "54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451"
SOURCES = ("stories_ffn_single_query_test.go", "stories_ffn_single_query_campaign_test.go",
           "stories_ffn_ckks_test.go", "stories_ffn_blocked_eight_test.go",
           "stories_ffn_real_ci_test.go", "circuit_ckks_test.go", "go.mod", "go.sum")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def rotated_order(i):
    rotated = ARMS[i // 2:] + ARMS[:i // 2]
    return rotated[::-1] if i % 2 else rotated


def check_run_header(run, mode):
    require(run["schema"] == "mollu/batch-069/stories260k-single-query/v1"
            and run["mode"] == mode and run["completed"] is True
            and run["fold_schedule"] == "fold-then-rescale", "invalid or incomplete execution")
    require(run["fixture_sha256"] == FIXTURE and run["ring_degree"] == 16384
            and tuple(run["q"]) == Q and tuple(run["p"]) == P and run["default_log_scale"] == 34
            and run["gomaxprocs"] == 1 and run["gogc"] == "100", "workload parameters changed")
    require(set(run["plans"]) == set(ARMS), "missing plan")
    for i, arm in enumerate(ARMS):
        plan = run["plans"][arm]
        expected_slots = 128 if i in (1, 2) else 256
        require(plan["coefficient_input"] is (i in (2, 4))
                and plan["paired_features"] is (i in (3, 4))
                and plan["logical_gate_slots"] == expected_slots
                and plan["projection_weights"] == (2 if i != 0 else 0)
                and plan["activation_shards"] == (2 if i in (1, 2) else 1)
                and plan["relinearization_level"] == 5
                and plan["modeled_key_coefficient_bytes"] == MODELED_KEYS[i]
                and plan["prepared_coefficient_bytes"] == PREPARED[i], "plan footprint changed")
        caps = plan["galois_key_levels"]
        require("1" not in caps and max(caps.values()) == 6, "unexpected key caps")
        if 1 <= i <= 4:
            order = sorted(caps.values())
            require(order.count(6) == 6
                    and caps[str(2*run["ring_degree"]-1)] == (6 if i >= 3 else 1), "wrong folded caps")


def check_sample(sample, arm, row):
    require(sample["arm"] == arm and sample["rows"] == [row], "sample identity or order mismatch")
    require(sample["output_degree"] == 1 and sample["output_level"] == 0
            and sample["output_slots"] == 256 and abs(sample["output_log2_scale"] - 34) <= 1e-6,
            "sample output metadata mismatch")
    require(0 <= sample["max_backend_error"] <= 5e-4
            and 0 <= sample["worst_row_error"] <= 0.15
            and math.isfinite(sample["squared_residual"]) and sample["squared_residual"] >= 0
            and math.isfinite(sample["expected_energy"]) and sample["expected_energy"] > 0, "accuracy gate failed")
    parts = ("encode_ns", "encrypt_ns", "request_codec_ns", "projections_ns", "activation_ns",
             "down_ns", "real_output_ns", "response_codec_ns", "decrypt_ns", "decode_ns")
    require(all(sample[x] > 0 for x in parts)
            and sum(sample[x] for x in parts) == sample["complete_ns"]
            and sum(sample[x] for x in parts[3:7]) == sample["online_ns"], "timing boundaries changed")
    require(sample["input_bytes"] > 0 and sample["output_bytes"] > 0, "missing codec size")


def process_check(run, observed, raw_hash):
    require(observed["schema"] == "mollu/batch-069/process/v1" and observed["reservation"] is False
            and observed["exit_code"] == 0 and observed["artifact_sha256"] == raw_hash, "unbound process record")
    require(observed["pid"] == run["pid"]
            and all(observed[k] == run[k] for k in ("execution_id", "source_sha256", "binary_sha256")),
            "process belongs to another execution")
    clock = [observed["preflight"], *observed["active"], observed["postflight"]]
    require(len(clock) >= 3 and all(a["monotonic_ns"] < b["monotonic_ns"] for a, b in zip(clock, clock[1:])),
            "missing ordered observations")
    require(datetime.fromisoformat(clock[0]["time"]) <= datetime.fromisoformat(run["started_utc"])
            < datetime.fromisoformat(run["ended_utc"]) <= datetime.fromisoformat(clock[-1]["time"]),
            "observer bracket misses execution")


def paired(target, base, rows, keys, wires):
    ratios = [Fraction(x["complete_ns"], y["complete_ns"])
              for x, y in zip(rows[target], rows[base], strict=True)]
    differences = [x["complete_ns"] - y["complete_ns"]
                   for x, y in zip(rows[target], rows[base], strict=True)]
    block_ratios = [median(ratios[i:i+2]) for i in range(0, len(ratios), 2)]
    favorable = sum(r < 1 for r in block_ratios)
    faster = median(ratios) <= Fraction(19, 20) and favorable >= 8
    save = keys[target] <= keys[base] and wires[target] <= wires[base] and (
        Fraction(keys[target], keys[base]) <= Fraction(19, 20)
        or Fraction(wires[target], wires[base]) <= Fraction(19, 20)
    )
    return dict(target=target, base=base, median_ratio=round(float(median(ratios)), 9),
                minimum_ratio=round(float(min(ratios)), 9), maximum_ratio=round(float(max(ratios)), 9),
                median_difference_ns=median(differences), favorable_key_blocks=favorable,
                individual_wins=sum(r < 1 for r in ratios), passes_speed=faster,
                passes_storage=save, joint_gate=faster and save)


def replay(qualification, timing, process, *, check_sources=False, binary=None):
    q_bytes, t_bytes = qualification.read_bytes(), timing.read_bytes()
    q, t, observed = json.loads(q_bytes), json.loads(t_bytes), json.loads(process.read_bytes())
    check_run_header(q, "qualification")
    check_run_header(t, "timing")
    process_check(t, observed, digest(t_bytes))
    require(t["qualification_sha256"] == digest(q_bytes) and q["execution_id"] != t["execution_id"]
            and all(q[k] == t[k] for k in ("binary_sha256", "source_sha256", "source_revision", "fixture_sha256")),
            "timing was not qualified with its executable and workload")
    if check_sources:
        src = ROOT / "experiments" / "quantized"
        require(digest(b"".join((src/file).read_bytes() for file in SOURCES)) == t["source_sha256"], "source digest mismatch")
    if binary:
        require(digest(binary.read_bytes()) == t["binary_sha256"], "wrong executable")
    require(len(t["blocks"]) == 10, "not the frozen block count")
    keys = {}
    for arm in ARMS:
        record = q["qualification"][arm]
        keys[arm] = record["key_bytes"]
        for split, start in (("calibration", 0), ("held_out", 256)):
            part = record[split]
            quality = part["quality"]
            require(part["rows"] == list(range(start, start+16)) and 0 <= part["max_projection_error"] <= 5e-4
                    and 0 <= quality["aggregate_error"] <= 0.05 and 0 <= quality["worst_row_error"] <= 0.15
                    and 0 <= quality["max_backend_error"] <= 5e-4, "qualification gate failed")
    rows = {arm: [] for arm in ARMS}
    keygen = {arm: [] for arm in ARMS}
    for i, block in enumerate(t["blocks"]):
        order = rotated_order(i)
        ids = [272+2*i, 273+2*i]
        require(block["block"] == i and block["inputs"] == ids and tuple(block["order"]) == order
                and len(block["warmup"]) == 5 and len(block["samples"]) == 10, "wrong block identity")
        for arm, sample in zip(order, block["warmup"], strict=True):
            check_sample(sample, arm, 16+i)
        for row, samples in zip(ids, (block["samples"][:5], block["samples"][5:]), strict=True):
            for arm, sample in zip(order, samples, strict=True):
                check_sample(sample, arm, row)
                rows[arm].append(sample)
        for arm in order:
            record = block["setup"][arm]
            require(record["key_bytes"] == keys[arm] and record["keygen_ns"] > 0, "wrong realized bank")
            keygen[arm].append(record["keygen_ns"])
    stats, wires = {}, {}
    for arm, samples in rows.items():
        errors = math.sqrt(sum(s["squared_residual"] for s in samples) / sum(s["expected_energy"] for s in samples))
        frames = {(s["input_bytes"], s["output_bytes"]) for s in samples}
        require(errors <= 0.05 and len(frames) == 1, "accuracy or codec no longer matches")
        input_bytes, output_bytes = frames.pop()
        wires[arm] = input_bytes+output_bytes
        fields = ("complete_ns", "online_ns", "encode_ns", "projections_ns", "activation_ns", "down_ns",
                  "real_output_ns", "allocated_bytes")
        stats[arm] = dict(
            medians={f: median(s[f] for s in samples) for f in fields},
            median_keygen_ns=median(keygen[arm]), key_bytes=keys[arm],
            modeled_key_coefficient_bytes=t["plans"][arm]["modeled_key_coefficient_bytes"],
            prepared_coefficient_bytes=t["plans"][arm]["prepared_coefficient_bytes"],
            input_bytes=input_bytes, output_bytes=output_bytes, aggregate_error=round(errors, 10),
            worst_row_error=max(s["worst_row_error"] for s in samples),
            max_backend_error=max(s["max_backend_error"] for s in samples),
        )
    best = min(SLOT_CONTROLS, key=lambda a: stats[a]["medians"]["complete_ns"])
    comparisons = [(ARMS[2], ARMS[1]), (ARMS[4], ARMS[3]), (ARMS[3], ARMS[0]), (ARMS[4], ARMS[0]),
                   (ARMS[2], best), (ARMS[4], best)]
    return dict(schema="mollu/batch-069/single-query-replay/v1", diagnostic=True,
                timing_sha256=digest(t_bytes), best_slot_control=best, arm_stats=stats,
                pairs=[paired(a, b, rows, keys, wires) for a, b in dict.fromkeys(comparisons)],
                peak_process_bytes=t["process_peak_rss_bytes"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--qualification", type=Path, default=ROOT / "benchmarks/batch-069-single-query-qualification.json")
    parser.add_argument("--timing", type=Path, default=ROOT / "benchmarks/batch-069-single-query-m1max.json")
    parser.add_argument("--process", type=Path, default=ROOT / "benchmarks/batch-069-single-query-process.json")
    parser.add_argument("--check-current-sources", action="store_true")
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    out = replay(args.qualification, args.timing, args.process, check_sources=args.check_current_sources, binary=args.binary)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
