"""Audit the frozen common-basis and tuned-prefix Stories260K receipts."""

import argparse
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
from statistics import median, quantiles


ROOT = Path(__file__).resolve().parents[1]
COMPILED_SOURCES = "ae1e792dbcf0fe5de76e7ca9458f77a25e51926a83fdb590dd4d775ab30ac692"
A, B, C, D, E = "standard", "packed-split", "packed-factored", "complex-step", "complex-step-real"
ARMS = (A, B, C, D, E)
ORDER = ((A, B, E, C, D), (D, C, E, B, A), (C, D, B, E, A), (A, E, B, D, C))
Q = [140737488486401, 17179967489, 17179672577, 17180262401,
     17180295169, 17180393473, 17179410433, 17180557313]
P = [4503599627763713]
SERVER = ("projections_ns", "activation_ns", "down_ns", "real_output_ns")
STAGES = ("encode_ns", "encrypt_ns", "request_codec_ns", *SERVER,
          "response_codec_ns", "decrypt_ns", "decode_ns")


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(raw), digest(raw)


def require(condition, why):
    if not condition:
        raise ValueError(why)


def formatted(value):
    return round(value, 9)


def validate_sample(sample, rows):
    require(sample["rows"] == rows, "sample input rows differ from protocol")
    require(sample["output_degree"] == 1 and sample["output_slots"] == 8192
            and sample["output_level"] == 0
            and math.isclose(sample["output_log2_scale"], 34, rel_tol=0, abs_tol=1e-6),
            "sample output representation differs from protocol")
    require(all(type(sample[name]) is int and sample[name] >= 0 for name in STAGES),
            "invalid recorded clock span")
    require(sum(sample[name] for name in STAGES) == sample["complete_ns"]
            and sum(sample[name] for name in SERVER) == sample["online_ns"]
            and sample["complete_ns"] > 0, "timing boundaries do not reconcile")
    require(sample["input_bytes"] > 0 and sample["output_bytes"] > 0, "no wire receipt")
    energy, squared = sample["expected_energy"], sample["squared_residual"]
    require(math.isfinite(energy) and math.isfinite(squared) and energy > 0 and squared >= 0,
            "invalid squared error or energy")
    require(math.isclose(math.sqrt(squared / energy), sample["aggregate_error"], rel_tol=1e-12),
            "sample aggregate does not replay")
    require(0 <= sample["worst_row_error"] <= 0.15 and 0 <= sample["max_backend_error"] <= 5e-4,
            "sample accuracy failure")


def summarize_arm(blocks, setup):
    samples = [sample for block in blocks for sample in block["samples"]]
    aggregate = math.sqrt(sum(s["squared_residual"] for s in samples)
                          / sum(s["expected_energy"] for s in samples))
    require(aggregate <= 0.05, "aggregate holdout gate fails")
    key_bytes = {block["serialized_key_bank_bytes"] for block in blocks}
    request = {sample["input_bytes"] for sample in samples}
    response = {sample["output_bytes"] for sample in samples}
    require(len(key_bytes) == len(request) == len(response) == 1, "inconsistent deployment shape")
    return {
        "q_primes": len(setup["q"]), "serialized_key_bank_bytes": next(iter(key_bytes)),
        "request_bytes": next(iter(request)), "response_bytes": next(iter(response)),
        "public_prepared_coefficient_bytes": setup["public_diagonal_coefficient_bytes"],
        "requests": len(samples), "aggregate_relative_error": formatted(aggregate),
        "worst_row_relative_error": formatted(max(s["worst_row_error"] for s in samples)),
        "max_backend_error": formatted(max(s["max_backend_error"] for s in samples)),
        "median_complete_ms": formatted(median(s["complete_ns"] for s in samples) / 1e6),
        "median_server_ms": formatted(median(s["online_ns"] for s in samples) / 1e6),
        "median_stage_ms": {k: formatted(median(s[k] for s in samples) / 1e6) for k in STAGES},
        "public_preparation_ms": formatted(setup["preparation_ns"] / 1e6),
        "median_arm_keygen_ms": formatted(median(b["arm_keygen_ns"] for b in blocks) / 1e6),
        "median_context_ms": formatted(median(b["context_ns"] for b in blocks) / 1e6),
        "median_allocated_bytes": median(s["allocated_bytes"] for s in samples),
        "median_cpu_ms": formatted(median(s["user_cpu_ns"] + s["system_cpu_ns"] for s in samples) / 1e6),
        "online_gc_cycles": sum(s["gc_cycles"] for s in samples),
    }


def pair(candidate, reference, blocks, summaries, setups, common_keygen):
    ratio, difference, block_ratio, groups, since_setup = [], [], [], [[], []], []
    for cand, ctrl, secret in zip(blocks[candidate], blocks[reference], common_keygen, strict=True):
        pairs = list(zip(cand["samples"], ctrl["samples"], strict=True))
        times = [x["complete_ns"] / y["complete_ns"] for x, y in pairs]
        group = int(cand["position"] > ctrl["position"])
        groups[group].extend(times)
        ratio.extend(times)
        difference.extend(x["complete_ns"] - y["complete_ns"] for x, y in pairs)
        block_ratio.append(median(times))
        elapsed = []
        for arm, block in ((candidate, cand), (reference, ctrl)):
            elapsed.append(secret + setups[arm]["preparation_ns"] + block["arm_keygen_ns"]
                           + block["context_ns"] + sum(s["complete_ns"] for s in block["samples"]))
        since_setup.append(elapsed[0] / elapsed[1])
    require(all(len(x) == 4 for x in groups), "relative order is not balanced")
    x, y = summaries[candidate], summaries[reference]
    keys = x["serialized_key_bank_bytes"] - y["serialized_key_bank_bytes"]
    wire = x["request_bytes"] + x["response_bytes"] - y["request_bytes"] - y["response_bytes"]
    prep = x["public_prepared_coefficient_bytes"] - y["public_prepared_coefficient_bytes"]
    alloc = x["median_allocated_bytes"] - y["median_allocated_bytes"]
    material = keys <= 0 and wire <= 0 and min(keys, wire, prep, alloc) < 0
    return {
        "candidate": candidate, "control": reference, "pairs": len(ratio), "independent_keys": len(block_ratio),
        "paired_median_ratio": formatted(median(ratio)),
        "paired_ratio_range": [formatted(min(ratio)), formatted(max(ratio))],
        "paired_ratio_quartiles": [formatted(q) for q in quantiles(ratio, method="inclusive")],
        "paired_median_difference_ms": formatted(median(difference) / 1e6),
        "paired_key_block_median_ratios": list(map(formatted, block_ratio)),
        "paired_order_medians_candidate_first_and_second": [formatted(median(g)) for g in groups],
        "paired_median_ratio_charging_setup_and_two_requests": formatted(median(since_setup)),
        "serialized_key_bank_delta_bytes": keys, "wire_delta_bytes": wire,
        "public_prepared_coefficient_delta_bytes": prep, "allocated_delta_bytes": alloc,
        "latency_target_met_in_diagnostic": median(ratio) <= 0.95 and all(v < 1 for v in block_ratio),
        "material_target_met_in_diagnostic": material,
    }


def audit(raw, source_hash, transfer, *, arms=ARMS, order=ORDER, controls=(A, B, C),
          candidates=(D, E), ablations=()):
    require(raw["schema"] == "mollu/stories-ffn-ckks-comparison/v1" and raw["completed"] is True,
            "incomplete or incompatible timing receipt")
    common = raw["comparison_policy"] == "common-ordered-basis"
    require(common or raw["comparison_policy"] == "arm-specific-prefix", "unknown basis contract")
    require(raw["declared_source_sha256"] == source_hash
            and raw["profile_sha256"] == transfer["profile"]["profile_sha256"]
            and raw["holdout_sha256"] == transfer["new_capture"]["trace"]["sha256"],
            "timing source or bound data changed")
    require(raw["n"] == 16384 and raw["queries"] == 32 and raw["slots"] == 8192
            and raw["gomaxprocs"] == 1 and raw["gogc_environment"] == "100"
            and raw["key_blocks"] == 4 and raw["steps"] == 2
            and raw["gate_scale"] == 5 and raw["complex_step"] == 1 / 64,
            "configuration is outside the frozen profile")
    require(tuple(map(tuple, raw["arm_order"])) == order
            and len(raw["blocks"]) == len(order) * len(arms),
            "missing or misordered key blocks")
    require(len(raw["warmup_rows"]) == len(set(raw["warmup_rows"])) == 32
            and all(0 <= row < 256 for row in raw["warmup_rows"]), "invalid warmup rows")
    setups = raw["profile_setup"]
    blocks = {arm: [] for arm in arms}
    block_records = iter(raw["blocks"])
    sample_energies = {}
    for block_id, block_order in enumerate(order):
        for position, arm in enumerate(block_order):
            block = next(block_records)
            require((block["key_block"], block["position"], block["arm"]) == (block_id, position, arm),
                    "declared arm order differs from measured order")
            require(len(block["samples"]) == 2, "missing timed sample")
            validate_sample(block["warmup"], raw["warmup_rows"])
            require(block["warmup"]["aggregate_error"] <= 0.05, "warmup accuracy failure")
            for step, sample in enumerate(block["samples"]):
                start = 256 + 32 * (2 * block_id + step)
                validate_sample(sample, list(range(start, start + 32)))
                energy = sample_energies.setdefault(start, sample["expected_energy"])
                require(sample["expected_energy"] == energy, "paired inputs differ in reference energy")
            expected_q = Q if common or arm in (A, B) else Q[:-1]
            require(setups[arm]["q"] == expected_q and setups[arm]["p"] == P,
                    "incompatible ordered modulus basis")
            blocks[arm].append(block)
    summaries = {arm: summarize_arm(blocks[arm], setups[arm]) for arm in arms}
    control = min(controls, key=lambda arm: summaries[arm]["median_complete_ms"])
    contrasts = []
    for candidate, reference in itertools.chain(itertools.product(candidates, controls), ablations):
        contrasts.append(pair(candidate, reference, blocks, summaries, setups,
                              raw["per_block_shared_secret_keygen_ns"]))
    return {
        "comparison_policy": raw["comparison_policy"], "timing_eligibility": "diagnostic-shared-host",
        "peak_process_rss_bytes_for_all_arms": raw["process_peak_rss_bytes"],
        "fastest_passing_real_control": control, "arms": summaries, "contrasts": contrasts,
    }


def comparison(common_path, prefix_path, transfer_path, check_current_sources=False):
    transfer, transfer_hash = read(transfer_path)
    common, common_hash = read(common_path)
    prefix, prefix_hash = read(prefix_path)
    require(common["comparison_policy"] == "common-ordered-basis"
            and prefix["comparison_policy"] == "arm-specific-prefix", "campaign policies are misordered")
    profile = dict(transfer["profile"])
    profile_hash = profile.pop("profile_sha256")
    public_model = json.dumps(profile, sort_keys=True, separators=(",", ":"), allow_nan=False)
    require(profile_hash == digest(public_model.encode()), "transfer profile hash is inconsistent")
    for label in ("executable_sha256", "declared_source_sha256", "fixture_sha256"):
        require(common[label] == prefix[label] and len(common[label]) == 64, "campaign identities differ")
    if check_current_sources:
        sources = ROOT / "experiments/quantized"
        source_hash = digest((sources / "stories_ffn_ckks_test.go").read_bytes()
                             + (sources / "stories_ffn_factored_test.go").read_bytes())
        require(source_hash == COMPILED_SOURCES, "current evaluator differs from measurement sources")
    return {
        "schema": "mollu/stories-ffn-timing-replay/v1", "transfer_sha256": transfer_hash,
        "common_receipt_sha256": common_hash, "prefix_receipt_sha256": prefix_hash,
        "batch_052": audit(common, COMPILED_SOURCES, transfer),
        "batch_053": audit(prefix, COMPILED_SOURCES, transfer),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--common", type=Path, default=ROOT / "benchmarks/batch-052-stories-ffn-cpu-m1max.json")
    parser.add_argument("--prefix", type=Path, default=ROOT / "benchmarks/batch-053-stories-ffn-prefix-m1max.json")
    parser.add_argument("--transfer", type=Path, default=ROOT / "benchmarks/batch-052-stories-ffn-transfer.json")
    parser.add_argument("--check-current-sources", action="store_true")
    args = parser.parse_args()
    print(json.dumps(comparison(args.common, args.prefix, args.transfer, args.check_current_sources),
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
