"""Validate the diagnostic paired CPU comparison of the restored CKKS layer."""

import argparse
from datetime import datetime
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_ffn_inherited_replay import read_receipt
from experiments.stories_ffn_single_query_replay import P, ROOT, require
from experiments.stories_first_layer_basis_replay import DEGREE, GATE, RESPONSE_BYTES, finite_nonnegative
from experiments.stories_first_layer_replay import FIXTURE
from experiments.stories_restored_commuted_replay import ARMS, BOOSTED_Q, check_plans, replay as qualify


TIMED = ((17, 111, 239), (19, 117, 241), (23, 127, 251), (29, 131, 257))
WARMUPS = (301, 302, 303, 305)
SCHEMA = "mollu/batch-090/restored-commuted-cpu/v1"
COMMAND = [".check/b090/quantized.test", "-test.v", "-test.run", "^TestBatch090RestoredCommutedCPU$"]
TIMING = ("server_wall_ns", "server_user_ns", "server_system_ns", "server_allocated_bytes", "server_allocations")


def inspect_pair(pair, order, token, shapes, seen, *, timed):
    require(len(pair) == 2, "missing paired observation")
    failures = []
    for arm, sample in zip(order, pair, strict=True):
        require((sample["arm"], sample["token"]) == (arm, token), "unexpected token or arm order")
        key = bytes.fromhex(sample["input_sha256"])
        require(len(sample["input_sha256"]) == 64 and len(key) == 32 and key not in seen,
                "missing distinct encrypted input identity")
        seen.add(key)
        require((sample["request_bytes"], sample["response_bytes"]) == (shapes[arm]["request_bytes"], RESPONSE_BYTES),
                "native wire bytes differ from qualification")
        peak, squared, energy, relative = (sample[k] for k in (
            "maximum_complex_error", "original_squared_error", "original_energy", "original_relative"))
        require(all(map(finite_nonnegative, (peak, squared, energy, relative))) and energy > 0
                and math.isclose(relative, math.sqrt(squared/energy), rel_tol=1e-12), "invalid timed numerical comparison")
        passed = peak <= GATE and relative <= .15
        require(sample["pass"] is passed, "recorded sample status differs from the accuracy gate")
        if not passed:
            failures.append(dict(arm=arm, token=token, timed=timed, maximum_complex_error=peak,
                                 original_relative=relative))
        gc = sample["server_gc_count"]
        require(type(gc) is int and gc >= 0, "missing GC count")
        if timed:
            # Zero system CPU is serialized without a field.
            for field in TIMING:
                value = sample.get(field, 0)
                require(type(value) is int and value >= 0, "invalid server timer or allocator counter")
            require(all(sample.get(k, 0) > 0 for k in TIMING if k != "server_system_ns"),
                    "missing wall, user CPU or allocator observation")
        else:
            require(gc == 0 and all(field not in sample for field in TIMING), "warmup is expected to be untimed")
    return failures


def endpoints(pairs, metric):
    measurements = [(p["arms"]["sequential"][metric], p["arms"]["commuted"][metric]) for p in pairs]
    ratios = [Fraction(candidate, control) for control, candidate in measurements]
    by_draw = [median(ratios[i:i+3]) for i in range(0, len(ratios), 3)]
    order = {a: [r for r, p in zip(ratios, pairs, strict=True) if p["first"] == a] for a in ARMS}
    require(all(len(group) == 6 for group in order.values()), "missing balanced first-arm strata")
    report = dict(paired_median_ratio=float(median(ratios)), minimum_paired_ratio=float(min(ratios)),
                  maximum_paired_ratio=float(max(ratios)), draw_median_ratios=list(map(float, by_draw)),
                  paired_median_difference_ns=median(b-a for a, b in measurements),
                  favorable_draws=sum(r < 1 for r in by_draw), candidate_wins=sum(r < 1 for r in ratios),
                  first_arm={a: dict(pairs=len(rs), median_ratio=float(median(rs))) for a, rs in order.items()})
    return report, median(ratios)


def replay(qualification, qual_process, timing, process, *, failed=False, check_source=False, binary=None):
    qcheck = qualify(qualification, qual_process, check_source=check_source, binary=binary)
    q = json.loads(qualification.read_bytes())
    run, run_hash, others, observations = read_receipt(timing, process, "timing", "090", fixture=FIXTURE,
                                                     degree=DEGREE, primes=BOOSTED_Q, special=P, completed=not failed)
    require(json.loads(process.read_bytes())["command"] == COMMAND, "unexpected timed executable")
    require(run["qualification_sha256"] == qcheck["qualification_sha256"] and run["execution_id"] != q["execution_id"]
            and all(run[k] == q[k] for k in ("source_revision", "source_sha256", "binary_sha256", "go_version", "platform"))
            and datetime.fromisoformat(q["ended_utc"]) <= datetime.fromisoformat(run["started_utc"]),
            "timing differs from its completed qualification")
    shapes = check_plans(run, schema=SCHEMA)
    deployments = {a: {k: v for k, v in s.items() if k not in ("inventory", "checkpoints")} for a, s in shapes.items()}
    require(deployments == qcheck["deployments"], "timed plan differs from qualification")
    peak_rss = run["process_peak_rss_bytes"]
    require(type(peak_rss) is int and peak_rss > 0, "missing whole-process peak RSS")
    require(len(run["blocks"]) == len(TIMED), "missing four independent timing draws")
    seen = {bytes.fromhex(s["input_sha256"]) for b in q["blocks"] for s in b["samples"]}
    failures, pairs, rows = [], [], {a: [] for a in ARMS}
    for draw, (block, tokens, warmup) in enumerate(zip(run["blocks"], TIMED, WARMUPS, strict=True)):
        require(block["draw"] == draw and len(block["samples"]) == 2*len(tokens), "wrong draw or sample count")
        require(block["key_bytes"] == {a: shapes[a]["serialized_key_bytes"] for a in ARMS}
                and block["inventory"] == {a: shapes[a]["inventory"] for a in ARMS}
                and set(block["issue_ns"]) == set(ARMS) and all(n > 0 for n in block["issue_ns"].values()),
                "wrong realized key closure or issuance record")
        order = ARMS if draw % 2 == 0 else ARMS[::-1]
        failures.extend(dict(draw=draw, **f) for f in inspect_pair(block["warmup"], order, warmup, shapes, seen, timed=False))
        for i, token in enumerate(tokens):
            order = ARMS if (draw+i) % 2 == 0 else ARMS[::-1]
            pair = block["samples"][2*i:2*i+2]
            failures.extend(dict(draw=draw, **f) for f in inspect_pair(pair, order, token, shapes, seen, timed=True))
            measures = {}
            for s in pair:
                arm = s["arm"]
                counters = {k: s.get(k, 0) for k in (*TIMING, "server_gc_count")}
                counters["server_cpu_ns"] = counters["server_user_ns"] + counters["server_system_ns"]
                rows[arm].append(dict(**s, server_cpu_ns=counters["server_cpu_ns"]))
                measures[arm] = counters
            pairs.append(dict(draw=draw, token=token, first=order[0], arms=measures,
                              cpu_ratio=measures["commuted"]["server_cpu_ns"]/measures["sequential"]["server_cpu_ns"],
                              wall_ratio=measures["commuted"]["server_wall_ns"]/measures["sequential"]["server_wall_ns"]))
    results = {}
    for arm, samples in rows.items():
        aggregate = math.sqrt(math.fsum(s["original_squared_error"] for s in samples)
                              / math.fsum(s["original_energy"] for s in samples))
        if aggregate > .05:
            failures.append(dict(arm=arm, aggregate_original_relative=aggregate))
        results[arm] = dict(aggregate_original_relative=aggregate, worst_original_relative=max(s["original_relative"] for s in samples),
                            maximum_complex_error=max(s["maximum_complex_error"] for s in samples),
                            medians={k: median(s.get(k, 0) for s in samples) for k in (*TIMING, "server_cpu_ns", "server_gc_count")},
                            median_issue_ns=median(b["issue_ns"][arm] for b in run["blocks"]))
    require(bool(failures) == failed, "completion differs from the frozen accuracy gates")
    cpu, cpu_ratio = endpoints(pairs, "server_cpu_ns")
    wall, wall_ratio = endpoints(pairs, "server_wall_ns")
    control, candidate = (deployments[a] for a in ARMS)
    keys = Fraction(candidate["serialized_key_bytes"], control["serialized_key_bytes"])
    wire = Fraction(candidate["roundtrip_bytes"], control["roundtrip_bytes"])
    cpu_target = cpu_ratio <= Fraction(19, 20) and cpu["favorable_draws"] >= 3
    wall_target = wall_ratio <= 1
    storage_target = max(keys, wire) <= 1 and min(keys, wire) <= Fraction(19, 20)
    return dict(schema="mollu/batch-090/restored-commuted-cpu-replay/v1", timing_sha256=run_hash,
                qualification_sha256=qcheck["qualification_sha256"], timing_eligible=False, reservation=False,
                diagnostic=True, qualification_passed=True, sampled_accuracy_passed=not failed,
                accuracy_violations=failures, key_draws=len(TIMED), timed_pairs=len(pairs), warmup_pairs=len(WARMUPS),
                process_observations=observations, other_processes=others, combined_process_peak_rss_bytes=peak_rss,
                deployments=deployments, arms=results, pairs=pairs, cpu=cpu, wall=wall,
                key_ratio=float(keys), wire_ratio=float(wire), cpu_target=cpu_target, wall_target=wall_target,
                storage_target=storage_target, diagnostic_target_met=not failed and cpu_target and wall_target and storage_target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stem = ROOT / "benchmarks/batch-090-restored-commuted-cpu"
    qual_stem = ROOT / "benchmarks/batch-088-restored-commuted"
    parser.add_argument("--qualification", type=Path, default=Path(f"{qual_stem}-qualification.json"))
    parser.add_argument("--qual-process", type=Path, default=Path(f"{qual_stem}-qual-process.json"))
    parser.add_argument("--timing", type=Path, default=Path(f"{stem}-timing.json"))
    parser.add_argument("--process", type=Path, default=Path(f"{stem}-process.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--failure", action="store_true")
    parser.add_argument("--check-current-sources", action="store_true")
    args = parser.parse_args()
    result = replay(args.qualification, args.qual_process, args.timing, args.process, failed=args.failure,
                    check_source=args.check_current_sources, binary=args.binary)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
