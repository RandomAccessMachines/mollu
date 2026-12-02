"""Recheck the frozen Batch 065 stage campaign and summarize matched timings."""

import argparse
from datetime import datetime
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parent.parent
Q = (4503599627124737, 562949952847873, 562949952798721)
TARGETS = ((1152921504606830593,), (2305843009213317121, 2305843009213120513, 2305843009212694529))
PATHS = ("stock", "fused_float", "reciprocal_pair", "shift_refine_pair", "mixed_radix")
SOURCES = ("adaptive_extension_test.go", "adaptive_extension_timing_test.go", "reciprocal_crt_test.go",
           "stories_ffn_rebalanced_bgv_test.go", "go.mod", "go.sum")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def order(block):
    cut = block // 2
    rotated = PATHS[cut:] + PATHS[:cut]
    return rotated[::-1] if block % 2 else rotated


def check_block(block, index, base, seed_index, n, targets):
    fixture, samples = block["corpus"], block["samples"]
    require(tuple(s["path"] for s in samples) == order(index), "execution order")
    require(fixture["seed"] == [base, seed_index], "frozen fixture seed")
    require(0 <= fixture["pair_recoveries"] <= fixture["shift_refinements"] <= n, "invalid recovery counts")
    if base == 65023:
        require(fixture["shift_refinements"] == 0, "unexpected uniform fixture recovery")
    for s in samples:
        require(s["wall_ns"] > 0 and s["process_cpu_ns"] > 0, "missing timing")
        require(0 <= s["mismatched_coefficients"] <= n * targets, "invalid mismatch count")
        require(min(s["allocated_bytes"], s["allocations"], s["gc_cycles"]) >= 0, "invalid allocation count")
        if s["path"] in PATHS[2:]:
            require(s["mismatched_coefficients"] == 0 and s["output_sha256"] == fixture["reference_sha256"],
                    "exact path disagrees with independent reference")
    by_path = {s["path"]: s for s in samples}
    stock, control = by_path["stock"], by_path["fused_float"]
    require(stock["mismatched_coefficients"] == control["mismatched_coefficients"]
            and stock["output_sha256"] == control["output_sha256"], "fused control changed stock output")
    if base == 65023:
        require(stock["mismatched_coefficients"] == 0 and stock["output_sha256"] == fixture["reference_sha256"],
                "stock fails the uniform accuracy contract")
    return by_path


def summarize_case(case, repeats, n, verified_inputs):
    cohort = case["cohort"]
    base = 65023 if cohort == "uniform" else 65041
    targets = len(case["target"])
    require((len(case["warmups"]), len(case["blocks"])) == (2, 10), "sample budget changed")
    require(case["coefficient_input_bytes"] == 3 * n * 8
            and case["coefficient_output_bytes"] == targets * n * 8, "coefficient footprint changed")
    fixtures = [b["corpus"]["input_sha256"] for b in case["warmups"] + case["blocks"]]
    require(len(set(fixtures)) == len(fixtures), "reused warmup or timed input")
    require(verified_inputs.setdefault(cohort, fixtures) == fixtures, "different operands across target bases")
    for i, block in enumerate(case["warmups"]):
        check_block(block, i, base, 100 + i, n, targets)
    # Timing rotates independently and skips the two warmup seeds.
    rows = [check_block(block, i, base, 102 + i, n, targets) for i, block in enumerate(case["blocks"])]
    methods = {}
    for path in PATHS:
        paths = [r[path] for r in rows]
        ratios = sorted(Fraction(r[path]["wall_ns"], r["stock"]["wall_ns"]) for r in rows)
        gain = median(ratios) <= Fraction(19, 20) and sum(r < 1 for r in ratios) >= 8

        def per_call(field):
            return round(float(median(Fraction(s[field], repeats) for s in paths)), 6)

        methods[path] = dict(
            median_wall_ns=per_call("wall_ns"), median_cpu_ns=per_call("process_cpu_ns"),
            median_allocated_bytes=per_call("allocated_bytes"), median_allocations=per_call("allocations"),
            paired_ratio=round(float(median(ratios)), 9), paired_ratio_min=round(float(ratios[0]), 9),
            paired_ratio_max=round(float(ratios[-1]), 9), wins=sum(r < 1 for r in ratios),
            mismatched_coefficients=sum(s["mismatched_coefficients"] for s in paths),
            gc_cycles=sum(s["gc_cycles"] for s in paths), clears_timing_gate=gain and path in PATHS[2:]
            and cohort == "uniform",
        )
    winner = min(PATHS[2:], key=lambda p: methods[p]["median_wall_ns"])
    return dict(
        cohort=cohort, target=case["target"], fastest_exact=winner, methods=methods,
        refine_count=sum(b["corpus"]["shift_refinements"] for b in case["blocks"]),
        pair_recovery_count=sum(b["corpus"]["pair_recoveries"] for b in case["blocks"]),
        coefficient_input_bytes=case["coefficient_input_bytes"], coefficient_output_bytes=case["coefficient_output_bytes"],
    )


def replay(raw_path, process_path, check_sources, binary):
    raw_bytes = raw_path.read_bytes()
    raw, observation = json.loads(raw_bytes), json.loads(process_path.read_bytes())
    require(raw["schema"] == "mollu/batch-065/adaptive-extension/v1", "unknown timing schema")
    require(observation["schema"] == "mollu/batch-065/process-samples/v1", "unknown observation schema")
    for k in ("execution_id", "source_sha256", "binary_sha256"):
        require(raw["identity"][k] == observation[k], f"observation binding mismatch {k}")
    require(observation["process_id"] == raw["process_id"] and observation["timing_sha256"] == digest(raw_bytes)
            and observation["exit_code"] == 0, "process identity, exit, or artifact hash mismatch")
    require(observation["cooperative_reservation"] is False, "expected diagnostic evidence")
    if check_sources:
        src = ROOT / "experiments" / "quantized"
        require(digest(b"".join((src / p).read_bytes() for p in SOURCES)) == raw["identity"]["source_sha256"],
                "source files differ from bound candidate")
    if binary:
        require(digest(binary.read_bytes()) == raw["identity"]["binary_sha256"], "different executable")
    times = [observation["preflight"], *observation["active"], observation["postflight"]]
    require(len(times) >= 3 and all(a["monotonic_ns"] < b["monotonic_ns"] for a, b in zip(times, times[1:])),
            "incomplete process bracket")
    require(datetime.fromisoformat(times[0]["utc"]) <= datetime.fromisoformat(raw["start_utc"])
            < datetime.fromisoformat(raw["end_utc"]) <= datetime.fromisoformat(times[-1]["utc"]),
            "process observations outside timing envelope")
    require(raw["gomaxprocs"] == 1 and raw["gogc"] == "100" and raw["lattigo_version"] == "v6.2.0",
            "unexpected worker configuration")
    n, repeats = raw["ring_degree"], raw["repeated_calls_per_sample"]
    require(n == 8192 and repeats == 96 and tuple(raw["q"]) == Q, "unexpected workload")
    expected = [(p, c) for p in TARGETS for c in ("uniform", "midpoint")]
    require([(tuple(c["target"]), c["cohort"]) for c in raw["cases"]] == expected, "missing case or basis mismatch")
    inputs = {}
    cases = [summarize_case(c, repeats, n, inputs) for c in raw["cases"]]
    advance = any(v["clears_timing_gate"] for c in cases for v in c["methods"].values())
    return dict(
        schema="mollu/batch-065/adaptive-extension-replay/v1", execution_id=raw["identity"]["execution_id"],
        timing_sha256=digest(raw_bytes), diagnostic=True, ring_degree=n, calls_per_sample=repeats,
        process_peak_rss_bytes=raw["process_peak_rss_bytes"], cases=cases,
        advance_stage=advance,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "benchmarks/batch-065-adaptive-extension-m1max.json")
    parser.add_argument("--process", type=Path, default=ROOT / "benchmarks/batch-065-adaptive-extension-process.json")
    parser.add_argument("--check-current-sources", action="store_true")
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.raw, args.process, args.check_current_sources, args.binary), indent=2))


if __name__ == "__main__":
    main()
