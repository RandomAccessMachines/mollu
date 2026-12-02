"""Replay the frozen composed CKKS qualification and paired timing records."""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_ffn_inherited_replay import ADJUSTED_LAYER_SOURCES, LAYER_SOURCES, read_receipt, source_digest
from experiments.stories_ffn_single_query_replay import Q, ROOT, require


FIXTURE = "67427f431c78100025a4362d87bffb6bb10a0ec124e60185774e8ab297acf735"
LAYER_Q = (*Q, 17176854529, 17183408129, 17183932417, 17175674881, 17174691841,
           17185570817, 17173774337, 17186357249, 17186947073, 17172791297,
           17172594689, 17187667969, 17188126721)
ADJUSTED_Q = (*LAYER_Q[:12], 87961108481, *LAYER_Q[13:19], 71468187649)
ARMS = ("diagonal", "odd_stride")
QUALIFICATION = (1, 304, 340, 0, 64, 128, 256, 511)
WARMUP = (11, 65, 129, 257)
TIMED = ((7, 53), (79, 137), (193, 247), (313, 449))
STAGES = {"attention_energy_coordinate", "attention_normalized", "attention_residual",
          "ffn_energy_coordinate", "ffn_normalized", "ffn", "ffn_residual"}


def validate_plan(run, batch):
    require(run["schema"] == f"mollu/batch-{batch}/encrypted-first-layer/v1"
            and run["normalization_scale_factor"] == (1 if batch == "075" else 64), "profile changed")
    plans = run["plans"]
    prefix = plans["predecessor"]
    require(prefix["output_level"] == 6 and prefix["prepared_coefficient_bytes"] > 0, "prefix budget changed")
    payloads = {}
    for a in ARMS:
        plan = plans[a]
        common, suffix = prefix["cap"], plan["suffix_cap"]
        union = {k: max(common.get(k, 0), suffix.get(k, 0)) for k in common.keys() | suffix.keys()}
        require(plan["union_cap"] == union and plan["relin_level"] == 19 and "1" not in union,
                "key cap does not match actual stage union")
        payloads[a] = 16 * 32768 * sum((cap+1)*(cap+2) for cap in (*union.values(), 19))
    return payloads


def row_groups(block, field, ids, inspect, payloads):
    i = block["block"]
    order = ARMS if i % 2 == 0 else ARMS[::-1]
    require(tuple(block["order"]) == order and len(block[field]) == 2*len(ids), "sample count or order changed")
    violations = []
    for j, token in enumerate(ids):
        pair = block[field][2*j:2*j+2]
        require(pair[0]["input_sha256"] == pair[1]["input_sha256"]
                and len(bytes.fromhex(pair[0]["input_sha256"])) == 32, "encrypted inputs differ")
        for a, sample in zip(order, pair, strict=True):
            require(sample["arm"] == a and sample["token"] == token, "wrong block row")
            require(sample["output_degree"] == 1 and sample["output_level"] == 0 and sample["output_slots"] == 256
                    and sample["output_log_scale"] == 34, "wrong ciphertext result representation")
            peak = sample["output_max_error"]
            relative = sample["original_relative"]
            require(0 <= peak < math.inf and 0 <= relative < math.inf and 0 < sample["expected_energy"] < math.inf
                    and 0 <= sample["squared_residual"] < math.inf, "invalid error record")
            require(sample["evaluation_key_bytes"] > payloads[a]
                    and sample["request_bytes"] > 0 and sample["response_bytes"] > 0, "missing ABI size")
            if peak > 5e-4:
                violations.append([a, token, "output_max_error", peak])
            if relative > 0.15:
                violations.append([a, token, "original_relative", relative])
            timing_parts = tuple(sample[k] for k in ("predecessor_ns", "ffn_ns", "residual_ns"))
            require(min(timing_parts) > 0 and sum(timing_parts) == sample["online_ns"]
                    and sample["through_release_ns"] > sample["online_ns"], "missing or inconsistent timing span")
            stages = sample.get("stage_max_error", {})
            require(stages.keys() == (STAGES if inspect else set()), "wrong qualification instrumentation")
            for name, error in stages.items():
                require(0 <= error < math.inf, "invalid stage error")
                if error > 5e-4:
                    violations.append([a, token, name, error])
    return violations


def sample_stats(samples):
    require(len({(s["evaluation_key_bytes"], s["request_bytes"], s["response_bytes"]) for s in samples}) == 1,
            "deployment footprint varies by key block")
    fields = ("predecessor_ns", "ffn_ns", "residual_ns", "online_ns", "through_release_ns",
              "allocated_bytes", "allocations", "gc_cycles")
    return {"medians": {k: median(s[k] for s in samples) for k in fields},
            "key_bytes": samples[0]["evaluation_key_bytes"],
            "wire_bytes": samples[0]["request_bytes"]+samples[0]["response_bytes"],
            "aggregate_original_relative": round(math.sqrt(sum(s["squared_residual"] for s in samples)
                / sum(s["expected_energy"] for s in samples)), 10),
            "max_original_relative": max(s["original_relative"] for s in samples),
            "max_backend_error": max(s["output_max_error"] for s in samples)}


def replay(batch, qual, qual_process, timing=None, process=None, *, failed=False, check_source=False):
    contract = dict(fixture=FIXTURE, degree=32768, primes=ADJUSTED_Q if batch == "081" else LAYER_Q)
    q, qid, _, _ = read_receipt(qual, qual_process, "qualification", batch, completed=not failed, **contract)
    payloads = validate_plan(q, batch)
    if check_source:
        require(q["source_sha256"] == source_digest(ADJUSTED_LAYER_SOURCES if batch == "081" else LAYER_SOURCES),
                "qualification source does not match")
    require(len(q["blocks"]) == 1 and q["blocks"][0]["block"] == 0 and not q["blocks"][0].get("warmup"), "wrong qualification shape")
    block = q["blocks"][0]
    attempted = len(block["samples"])//2
    require(0 < attempted <= len(QUALIFICATION) and (failed or attempted == len(QUALIFICATION)), "missing qualification rows")
    breaches = row_groups(block, "samples", QUALIFICATION[:attempted], True, payloads)
    require(bool(breaches) == failed, "completion status differs from observed gate")
    key_fields = ("evaluation_key_bytes", "request_bytes", "response_bytes")
    known_sizes = {s["arm"]: tuple(s[f] for f in key_fields) for s in block["samples"]}
    require(all(tuple(s[f] for f in key_fields) == known_sizes[s["arm"]] for s in block["samples"]),
            "qualification bank or wire size varied")
    if not failed:
        for a in ARMS:
            own = [s for s in block["samples"] if s["arm"] == a]
            require(sum(s["squared_residual"] for s in own) <= .05**2 * sum(s["expected_energy"] for s in own),
                    "qualification aggregate gate failed")
    staged = {a: {stage: max(s["stage_max_error"][stage] for s in block["samples"] if s["arm"] == a)
                  for stage in sorted(STAGES)} for a in ARMS}
    out = {"schema": f"mollu/batch-{batch}/first-layer-replay/v1", "qualification_sha256": qid,
           "qualification_passed": not failed, "tokens": list(QUALIFICATION[:attempted]),
           "qualification_violations": breaches, "qualification_stages": staged,
           "key_payloads": payloads, "sizes": known_sizes}
    if timing is None:
        require(process is None, "missing timing payload")
        return out
    require(not failed and process is not None, "timing requires successful qualification and an observer")
    t, tid, processes, observations = read_receipt(timing, process, "timing", batch, **contract)
    require(t["qualification_sha256"] == qid and t["execution_id"] != q["execution_id"]
            and all(t[k] == q[k] for k in ("source_sha256", "source_revision", "binary_sha256")),
            "timing was not run with its qualified executable")
    require(validate_plan(t, batch) == payloads, "timed program cap differs")
    require(len(t["blocks"]) == 4, "wrong timed key block count")
    rows = {a: [] for a in ARMS}
    hashes = set()
    for i, block in enumerate(t["blocks"]):
        require(block["block"] == i, "missing fresh block")
        require(not row_groups(block, "warmup", [WARMUP[i]], False, payloads)
                and not row_groups(block, "samples", TIMED[i], False, payloads), "timed output violated the gate")
        for s in (*block["warmup"], *block["samples"]):
            require(tuple(s[f] for f in key_fields) == known_sizes[s["arm"]], "wire or bank bytes changed")
            hashes.add(s["input_sha256"])
        for sample in block["samples"]:
            rows[sample["arm"]].append(sample)
    require(len(hashes) == 12, "one initial ciphertext was reused across paired trials")
    stats = {a: sample_stats(s) for a, s in rows.items()}
    require(all(a["aggregate_original_relative"] <= .05 for a in stats.values()), "timed aggregate gate failed")
    baseline, alternate = (stats[a] for a in ARMS)
    keys = Fraction(alternate["key_bytes"], baseline["key_bytes"])
    wire = Fraction(alternate["wire_bytes"], baseline["wire_bytes"])
    storage = max(keys, wire) <= 1 and min(keys, wire) <= Fraction(19, 20)
    pairs = list(zip(rows["diagonal"], rows["odd_stride"], strict=True))
    endpoints = {}
    for measure in ("online_ns", "through_release_ns", "ffn_ns", "predecessor_ns"):
        ratios = [Fraction(b[measure], a[measure]) for a, b in pairs]
        blocks = [median(ratios[i:i+2]) for i in range(0, len(ratios), 2)]
        favorable = sum(x < 1 for x in blocks)
        endpoints[measure] = {"paired_median": round(float(median(ratios)), 9),
                              "paired_minimum": round(float(min(ratios)), 9),
                              "paired_maximum": round(float(max(ratios)), 9),
                              "block_medians": [round(float(x), 9) for x in blocks],
                              "wins": sum(x < 1 for x in ratios), "favorable_blocks": favorable,
                              "time_gate": favorable >= 3 and median(ratios) <= Fraction(19, 20)}
    out.update(diagnostic_timing=True, timing_sha256=tid, other_processes=processes, process_observations=observations,
               combined_process_peak_rss_bytes=t["process_peak_rss_bytes"], timed=stats, paired=endpoints,
               key_ratio=round(float(keys), 9), wire_ratio=round(float(wire), 9), storage_gate=storage,
               joint_diagnostic_gate=storage and endpoints["online_ns"]["time_gate"])
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch", choices=("075", "076", "081"))
    p.add_argument("--qualification", type=Path)
    p.add_argument("--qual-process", type=Path)
    p.add_argument("--timing", type=Path)
    p.add_argument("--process", type=Path)
    p.add_argument("--failure", action="store_true")
    p.add_argument("--check-current-sources", action="store_true")
    a = p.parse_args()
    stem = ROOT / f"benchmarks/batch-{a.batch}-first-layer"
    qual = a.qualification or Path(f"{stem}-qualification.json")
    qual_process = a.qual_process or Path(f"{stem}-qual-process.json")
    result = replay(a.batch, qual, qual_process, a.timing, a.process, failed=a.failure,
                    check_source=a.check_current_sources)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
