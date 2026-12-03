"""Check B210 numerical gates, serialized deployments, memory and paired work."""

import argparse
import json
import math
from pathlib import Path
from statistics import median, quantiles

from experiments.execution_provenance import (
    CLOCK_DRIFT_NS, file_sha256, is_digest, positive_int, require, strict_json,
)


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
ARMS = ("delayed_p15", "scalar_p8")
PACKETS = ("warmup", "holdout_b", "fresh")
REPORT = "mollu/batch-210/isolated-first-block/v1"
RELEASE = "B203 trained first-block head-zero release"
FIXTURES = {"fixture": "batch-203-consumer-rms-fixture.json", "attention": "batch-089-two-token-lut.json",
            "rms": "batch-170-residual-rms-fixture.json", "layer": "batch-174-paired-first-layer-fixture.json"}
CHECKPOINT = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"
MEMORY_STAGES = ("post_load_gc", "post_prepare", "through_completion")


def load(path):
    return strict_json(path.read_bytes())


def wire(record, name, size):
    require(record["name"] == name and record["bytes"] == size and is_digest(record["sha256"]),
            f"wire role, size or hash for {name}")


def cipher_bytes(level):
    return 524304 * (level + 1) + 302


def key_shape(cap, galois):
    rows, limbs = cap + 1, cap + 2
    # Each row owns two degree-32768 polynomials across Q and the one P limb.
    coefficient_bytes = rows * 16 * limbs * 32768
    serialized_bytes = 16 + rows * (48 + 16 * limbs * 32769) + (16 if galois else 0)
    return coefficient_bytes, serialized_bytes


def describe(values):
    result = {"min": min(values), "median": median(values), "max": max(values)}
    if len(values) > 1:
        result["q1"], _, result["q3"] = quantiles(values, method="inclusive")
    return result


def references():
    old = load(BENCH / "batch-177-delayed-first-layer-diagnostic-raw.json")
    delayed = next(a for a in old["runs"] if a["arm"] == "shared_weighted")
    scalar = load(BENCH / "batch-209-scalar-metadata-raw.json")
    factor_fixture = load(BENCH / FIXTURES["fixture"])["factors"]
    return {
        ARMS[0]: (old["q"][:-1], old["p"], delayed["galois_caps"], delayed["key_bank"]["bytes"],
                  [19, 19, 19, 14, 14, 12]),
        ARMS[1]: (scalar["q"], scalar["p"], scalar["galois_caps"], scalar["key_bank"]["bytes"],
                  [19, 19, 19, 12, 12, 11]),
    }, factor_fixture["kappa"], scalar["shared_mlp_coefficient_bytes"]


def expected_scales(q, r, compact, kappa):
    le = 68 + math.log2(7 / q[r])
    inverse = math.log2(q[7])
    if compact:
        gap = (1 + math.log2(q[r + 1])
               + sum((1 << (i - 3))*math.log2(q[r + i]) for i in range(3, 8))) / 32
        inverse = le - math.log2(kappa)
        for level in (10, 9, 8):
            inverse = 2 * inverse - math.log2(q[level])
    else:
        gap = (math.log2(q[r + 2]) - 12
               + sum((1 << (i - 3))*math.log2(q[r + i]) for i in range(3, 7))) / 16
    return {"gap": gap, "energy_coordinate": le, "inverse": inverse, "gamma": 34 + math.log2(q[7]) - inverse}


def packet_gates(packet, q, levels, compact, kappa, sample):
    name = packet["name"]
    r = levels[-1]
    stages = packet["checks"]
    shape = {
        "gap": (18, 16384), "projected": (r, 2048), "residual": (r, 2048), "energy_coordinate": (r - 1, 16384),
        "inverse": (7, 2048 if compact else 16384), "gamma": (r - 1, 2048), "normalized": (6, 2048),
        "model_norm": (6, 2048), "affine_gate": (5, 11008), "ffn": (0, 2048), "layer": (0, 2048),
    }
    scale = expected_scales(q, r, compact, kappa)
    require(not packet.get("failure") and set(stages) == set(shape), f"incomplete or failed trusted packet {name}")
    for key, (level, count) in shape.items():
        row = stages[key]
        require(row["level"] == level and row["checked_complex_slots"] == count
                and all(math.isfinite(v) for v in row.values())
                and abs(row["log_scale"] - scale.get(key, 34)) < 1e-12
                and row["min_real"] <= row["max_real"]
                and all(row[k] >= 0 for k in ("max_complex_error", "max_component_error",
                                             "max_unused_slot_magnitude", "max_absolute_imaginary")),
                f"{name} {key} metadata or nonfinite error")

    energy, inv, norm = (stages[k] for k in ("energy_coordinate", "inverse", "normalized"))
    leak = packet["leakage"]
    guard = leak["observed_post_gamma_guard"]
    require(all(math.isfinite(v) and v >= 0 for v in leak.values())
            and guard == stages["gamma"]["max_unused_slot_magnitude"] and guard <= 5e-4,
            f"{name} gamma guard")
    require(stages["gap"]["max_complex_error"] <= 1e-5
            and stages["projected"]["max_component_error"] <= 5e-4
            and all(s["max_complex_error"] <= 5e-4 for s in (stages["residual"], energy, inv, norm, stages["affine_gate"]))
            and -1 < energy["min_real"] <= energy["max_real"] < 1
            and inv["max_unused_slot_magnitude"] <= 8 and norm["max_unused_slot_magnitude"] <= 5e-4
            and stages["model_norm"]["max_component_error"] <= 2e-3
            and stages["layer"]["max_complex_error"] <= 2e-3, f"{name} B203 numerical contract")
    for metric in ("ffn_vs_model", "layer_vs_model"):
        model = packet[metric]
        require(all(math.isfinite(v) and v >= 0 for v in model.values())
                and model["aggregate"] <= .05 and model["worst_row"] <= .15, f"{name} trained reference contract")

    checkpoints = {k: v for k, (v, _) in shape.items() if k != "model_norm"} | {"adjoint": r}
    require(set(checkpoints) == set(sample["checkpoint_artifacts"]), "encrypted stage digest missing")
    for key, level in checkpoints.items():
        wire(sample["checkpoint_artifacts"][key], f"{name}-{key}", cipher_bytes(level))
    wire(packet["output"], "layer", cipher_bytes(0))
    require(len(packet["inputs"]) == 6 and len(sample["inputs"]) == 6
            and sample["output"] == sample["checkpoint_artifacts"]["layer"]
            and packet["output"] == sample["output"] | {"name": "layer"}, "encrypted release binding")
    for i, expected in enumerate(levels):
        record = sample["inputs"][i]
        wire(record, f"{name}-input_{i}", cipher_bytes(expected))
        require(packet["inputs"][i] == record | {"name": f"input_{i}"}, "trusted input digest mismatch")
    return {"gap_max_complex_error": stages["gap"]["max_complex_error"],
            "projected_max_component_error": stages["projected"]["max_component_error"],
            "normalized_max_complex_error": norm["max_complex_error"],
            "post_gamma_guard": guard, "normalized_guard": norm["max_unused_slot_magnitude"],
            "release_max_complex_error": stages["layer"]["max_complex_error"]}


def verify_memory(loaded, prepared, online, final, coefficient_bytes):
    rows = [loaded, prepared, *online, final]
    keys = {"heap_alloc_bytes", "heap_in_use_bytes", "peak_rss_bytes"}
    require(all(set(r) == keys and all(positive_int(x) for x in r.values())
                and r["heap_alloc_bytes"] <= r["heap_in_use_bytes"] for r in rows), "missing memory observations")
    peaks = [r["peak_rss_bytes"] for r in rows]
    require(peaks == sorted(peaks) and loaded["heap_alloc_bytes"] >= coefficient_bytes, "memory snapshot boundary")


def verify_bank(manifest, worker, arm, profile, draw, expected_bindings):
    q, p, old_caps, old_bytes, levels = profile
    caps = {key: cap for key, cap in old_caps.items() if key != "1"}
    require(manifest["schema"] == "mollu/batch-210/deployment/v1" and manifest["name"] == arm
            and manifest["draw"] == draw and manifest["bindings"] == expected_bindings
            and manifest["q"] == q and manifest["p"] == p and manifest["caps"] == caps, "ordered deployment or consumer caps")
    require([k["name"] for k in manifest["keys"]] == ["relinearization", *[f"galois_{k}" for k in sorted(caps, key=int)]],
            "resident material coverage or identity omission")
    payload = wire_bytes = 0
    shared = {}
    for key in manifest["keys"]:
        name = key["name"]
        galois = name != "relinearization"
        cap = caps[name[7:]] if galois else len(q) - 1
        coefficient, size = key_shape(cap, galois)
        payload += coefficient
        wire_bytes += size
        wire(key, name, size)
        if galois and cap <= 6:
            shared[name] = key["sha256"]
    bank = wire_bytes + 8 * len(caps) + 6
    require(bank == old_bytes - key_shape(6, True)[1] - 8 == worker["actual_loaded_bytes"],
            "loaded bank differs from minimal serialized closure")
    wire(manifest["bank"], "bank", bank)
    for i, gamma in enumerate(worker["gamma_fingerprints"]):
        wire(gamma, f"gamma_{i}", 262152 * (levels[-1] + 1) + 294)
    require(len(worker["gamma_fingerprints"]) == 2, "missing prepared gamma operands")
    return payload, bank, shared


def verify_worker(arm, manifest, qualification, profile, kappa, mlp_bytes, parent, execution):
    name, worker = arm["name"], arm["worker"]
    levels = profile[-1]
    r = levels[-1]
    start, finish = worker["started_wall_ns"], worker["ended_wall_ns"]
    require(worker["complete"] is True and worker["name"] == name and worker["pid"] == arm["worker_pid"]
            and worker["ppid"] == arm["worker_ppid"] == parent and worker["pid"] != parent
            and worker["binary_sha256"] == execution["binary_sha256"] and worker["run_uuid"] == execution["run_uuid"]
            and arm["launch_wall_ns"] <= start < finish <= arm["exit_wall_ns"]
            and abs(finish - start - worker["elapsed_ns"]) <= CLOCK_DRIFT_NS, "unbound isolated worker")
    require(all(positive_int(worker[k]) for k in ("key_load_ns", "loaded_bank_validation_ns", "prepare_ns"))
            and worker["public_prepared_coefficient_bytes"] == mlp_bytes + 2 * 32768 * 8 * (r + 1),
            "public preparation beyond the two charged gamma operands")
    require([p["name"] for p in manifest["requests"]] == [p["name"] for p in worker["samples"]]
            == [p["name"] for p in arm["trusted"]] == list(PACKETS), "reordered or missing packets")
    metrics = {}
    traces = []
    for i, (request, sample, packet) in enumerate(zip(manifest["requests"], worker["samples"], arm["trusted"], strict=True)):
        packet_name = request["name"]
        timed = not qualification and i != 0
        words = ("wall_ns", "cpu_ns", "start_wall_ns", "end_wall_ns", "start_offset_ns", "end_offset_ns")
        require(sample["timed"] is timed and not sample.get("failure") and sample["input_levels"] == request["input_levels"] == levels
                and sample["inputs"] == request["inputs"] and positive_int(sample["input_load_ns"]), f"{packet_name} request boundary")
        if timed:
            require(all(positive_int(sample[k]) for k in words) and positive_int(sample["allocation_bytes"])
                    and type(sample["gc_cycles"]) is int and sample["gc_cycles"] >= 0,
                    f"{packet_name} absent timed sample")
        else:
            require(all(sample[k] == 0 for k in (*words, "allocation_bytes", "gc_cycles")), f"{packet_name} timed in qualification or warmup")
        trace = sample["online_rescales"]
        require(len(trace) == (28 if name == ARMS[1] else 29)
                and all(0 <= e["after"] == e["before"] - 1 < 19 for e in trace)
                and trace[0] == {"before": 19, "after": 18} and trace[-1] == {"before": 1, "after": 0},
                f"{packet_name} actual backend rescale geometry")
        traces.append(trace)
        metrics[packet_name] = packet_gates(packet, profile[0], levels, name == ARMS[1], kappa, sample)
    require(all(trace == traces[0] for trace in traces), "rescale geometry changed across packets")
    return metrics, traces[0]


def summarize(report, records):
    qualification = report["qualification"]
    expected_order = [list(ARMS)] if qualification is True else [list(ARMS), list(reversed(ARMS))] * 2
    require(type(qualification) is bool and report["schema"] == REPORT and report["status"] == "complete"
            and report["gomaxprocs"] == 2 and report["gogc"] == "100" and report["gomemlimit"] == "4000MiB"
            and [[a["name"] for a in block] for block in report["blocks"]] == expected_order,
            "incomplete execution or wrong frozen worker order")
    fixtures = {key: file_sha256(BENCH / filename) for key, filename in FIXTURES.items()} | {"checkpoint": CHECKPOINT}
    execution = report["execution"]
    sources = report["sources"]
    require(is_digest(execution["binary_sha256"]) and report["bindings"] == fixtures and
            {"stories_b210_isolated_worker_test.go", "stories_b210_isolated_deployment_test.go"} <= set(sources), "executing source or fixture binding")
    for filename, digest in sources.items():
        require(Path(filename).name == filename and file_sha256(ROOT / "experiments/quantized" / filename) == digest,
                f"compiled leaf changed: {filename}")
    issuer = load(records / "issued.json")
    require(file_sha256(records / "issued.json") == report["issued_sha256"] and issuer["schema"] == "mollu/batch-210/issued/v1"
            and issuer["draws"] == len(expected_order) == len(issuer["blocks"])
            and issuer["bindings"] == fixtures and issuer["binary_sha256"] == execution["binary_sha256"], "issuer receipt binding")
    profiles, kappa, mlp_bytes = references()
    banks, trace_by_arm, summaries = {}, {}, []
    input_hashes, key_hashes, pids = set(), set(), {execution["pid"]}
    last_exit = execution["started_wall_ns"]
    for draw, (block, issued) in enumerate(zip(report["blocks"], issuer["blocks"], strict=True)):
        require([row["name"] for row in issued] == list(ARMS), "issuer bank omitted")
        shared = {}
        row = {"draw": draw, "order": expected_order[draw], "arms": {}}
        for arm in block:
            name, worker = arm["name"], arm["worker"]
            prefix = records / f"draw-{draw}-{name}"
            p_manifest = prefix.with_name(prefix.name + "-manifest.json")
            p_worker = prefix.with_name(prefix.name + "-worker.json")
            mint = next(a for a in issued if a["name"] == name)
            manifest = load(p_manifest)
            require(file_sha256(p_manifest) == arm["manifest_sha256"] == mint["manifest_sha256"] == worker["manifest_sha256"]
                    and file_sha256(p_worker) == arm["worker_sha256"] and load(p_worker) == worker
                    and worker["pid"] not in pids and last_exit <= arm["launch_wall_ns"] <= arm["exit_wall_ns"] <= execution["ended_wall_ns"]
                    and positive_int(mint["issuance_wall_ns"]), "worker archive not bound to issued material or serial process")
            pids.add(worker["pid"])
            last_exit = arm["exit_wall_ns"]
            payload, bank, shared[name] = verify_bank(manifest, worker, name, profiles[name], draw, fixtures)
            banks[name] = {"coefficient_bytes": payload, "serialized_bytes": bank}
            measurements, trace = verify_worker(arm, manifest, qualification, profiles[name], kappa, mlp_bytes, execution["pid"], execution)
            require(trace_by_arm.setdefault(name, trace) == trace, "backend rescale geometry changed across keys")
            verify_memory(worker["post_load_gc"], worker["post_prepare"], [s["through_online"] for s in worker["samples"]],
                          worker["through_completion"], payload)
            common = set(shared[name].values())
            material = {k["sha256"] for k in manifest["keys"]}
            require(len(material) == len(manifest["keys"]) and not ((material - common) & key_hashes), "accidental key reuse")
            key_hashes.update(material - common)
            for sample in worker["samples"]:
                for wire_record in sample["inputs"]:
                    digest = wire_record["sha256"]
                    require(digest not in input_hashes, "request randomness reused across samples")
                    input_hashes.add(digest)
            row["arms"][name] = {"issuance_wall_ns": mint["issuance_wall_ns"],
                                 **{k: worker[k] for k in (*MEMORY_STAGES, "key_load_ns", "prepare_ns", "elapsed_ns",
                                                          "public_prepared_coefficient_bytes")},
                                 "packets": {s["name"]: measurements[s["name"]] | {k: s[k] for k in (
                                     "input_load_ns", "through_online", "wall_ns", "cpu_ns", "allocation_bytes", "gc_cycles")}
                                     for s in worker["samples"]}}
        common = set(shared[ARMS[0]].values())
        require(shared[ARMS[0]] == shared[ARMS[1]] and len(common) == 5 and not (common & key_hashes),
                "compatible common low keys missing or reused across draws")
        key_hashes.update(common)
        summaries.append(row)

    result = {"scope": RELEASE, "execution_complete": True, "sampled_contract_pass": True,
              "qualification": qualification, "independent_key_draws": len(summaries), "checked_packets": len(summaries) * 6,
              "distinct_public_pairs": 65, "key_banks": banks, "individual_blocks": summaries,
              "candidate_serialized_saving_bytes": banks[ARMS[0]]["serialized_bytes"] - banks[ARMS[1]]["serialized_bytes"],
              "trace_rescales_per_packet": {name: len(trace) for name, trace in trace_by_arm.items()},
              "arm_memory": {name: {phase: {key: describe([b["arms"][name][phase][key] for b in summaries])
                                           for key in summaries[0]["arms"][name][phase]} for phase in MEMORY_STAGES} for name in ARMS}}
    if not qualification:
        for block in summaries:
            block["online_totals_ns"] = {name: {time: sum(block["arms"][name]["packets"][packet][time] for packet in PACKETS[1:])
                                                for time in ("wall_ns", "cpu_ns")} for name in ARMS}
        result["timing"] = {}
        for metric in ("wall_ns", "cpu_ns"):
            a, b = ([r["online_totals_ns"][arm][metric] for r in summaries] for arm in ARMS)
            paired = list(zip(a, b, strict=True))
            ratios = [y / x for x, y in paired]
            result["timing"][metric] = {"by_block_ratio": ratios, "ratio_distribution": describe(ratios),
                                         "paired_difference_ns": describe([y - x for x, y in paired]),
                                         "order_strata": {name: describe(ratios[i::2]) for i, name in enumerate(ARMS)},
                                         "winning_blocks": sum(r < 1 for r in ratios),
                                         "numeric_target_pass": median(ratios) <= .95 and all(r < 1 for r in ratios)}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    summary = summarize(load(args.receipt), args.receipt.parent / "records")
    print(json.dumps(summary, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
