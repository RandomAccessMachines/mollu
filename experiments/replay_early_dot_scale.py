"""Validate the B179 stage-only CKKS receipt against its frozen controls."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path

from experiments.replay_projection_ingress import require

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
RAW = BENCH / "batch-179-early-dot-scale-raw.json"
FIXTURES = {
    "B089": "batch-089-two-token-lut.json",
    "B132": "batch-132-terminal-packed-attention-fixture.json",
    "B154": "batch-154-projection-fixture.json",
    "B177": "batch-177-delayed-first-layer-diagnostic-raw.json",
}
NAMES = ("query", "previous_key", "current_key", "previous_value", "current_value")
HEAD = (32, 64, 128)
DOT = (256, 512, 1024)
ARMS = ("composed", "early", "late")
BRANCHES = {"difference", "restored_mean", "t16", "t32", "high", "weighted_high", "low"}
BASE = 12
B177_SHA = "1e45a03910c10b75b62ff6af6232b341e7314e829ace4a73c6e14bb41eba3f5e"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def invalid_constant(value):
    raise ValueError(f"nonfinite JSON {value}")


def read(path):
    return json.loads(path.read_bytes(), parse_constant=invalid_constant)


def close(a, b):
    return math.isfinite(a) and abs(a-b) <= 1e-9


def valid_wire(wire):
    return isinstance(wire["bytes"], int) and wire["bytes"] > 0 and len(bytes.fromhex(wire["sha256"])) == 32


def validate_stage(stage, level, scale, n):
    require(stage["level"] == level and close(stage["log_scale"], scale)
            and stage["checked_complex_slots"] == n, "stage level, scale or occupied count")
    for field in ("max_complex_error", "max_component_error", "max_absolute_imaginary", "max_unused_slot_magnitude"):
        require(math.isfinite(stage[field]) and stage[field] >= 0, f"invalid {field}")
    require(math.isfinite(stage["min_real"]) and math.isfinite(stage["max_real"])
            and stage["min_real"] <= stage["max_real"], "invalid real range")
    return stage["max_complex_error"], stage["max_component_error"]


def verify(path=RAW, binary=None):
    raw = read(path)
    require(raw["schema"] == "mollu/batch-179/early-dot-scale/v1" and raw["complete"] is True
            and raw["timing_eligibility"] == "correctness-only shared lease", "wrong or incomplete B179 receipt")
    require([raw[key] for key in ("log_n", "slots", "gomaxprocs", "gogc", "gomemlimit")] ==
            [15, 16384, 2, "100", "4000MiB"], "incorrect execution profile")
    require([raw["value_scale_log2"], raw["t16_integer_lift"], raw["mean_integer_lift"]] == [29, 16, 16],
            "changed scale schedule")
    require(raw["fixture_sha256"] == {name: digest(BENCH / leaf) for name, leaf in FIXTURES.items()}
            and raw["fixture_sha256"]["B177"] == B177_SHA, "fixture or native parameter hashes")
    require("stories_early_dot_scale_test.go" in raw["source_sha256"], "missing source leaf")
    for name, code_hash in raw["source_sha256"].items():
        require(Path(name).name == name
                and digest(ROOT / "experiments" / "quantized" / name) == code_hash, "source differs from build")
    require(len(bytes.fromhex(raw["binary_sha256"])) == 32, "missing executable identity")
    if binary is not None:
        require(digest(binary) == raw["binary_sha256"], "wrong native executable")
    b177 = read(BENCH / FIXTURES["B177"])
    require(raw["q"] == b177["q"] and raw["p"] == b177["p"] and len(raw["q"]) == 21, "native Q/P order")
    logs = [math.log2(q) for q in raw["q"]]
    s16 = logs[14] - 8
    gap = (s16 + sum(2**(j-15)*logs[j] for j in range(15, 19)))/16
    first = b177["runs"][0]["packet"]["checks"]["gap"]["log_scale"]
    require(close(gap, 33.500171502738155), "unexpected derived gap scale")

    codec = {}
    require(set(raw["codec"]) == {"b177_scale", "transfer"}, "codec roster")
    for name, result in raw["codec"].items():
        require(result["codec_gate"] and all(
            0 <= result[f"{sample}_max_scalar_codec_delta"] <= 5e-5 and
            0 <= result[f"{sample}_max_scalar_error_to_model"] <= 5e-4
            for sample in ("warmup", "packet")
        ), "codec gate")
        require(len(result["baby_coefficient_log2_scales"]) == 6 and all(
            len(row) == 4 and all(map(math.isfinite, row)) for row in result["baby_coefficient_log2_scales"]
        ), "missing codec scales")
        codec[name] = {k: result[k] for k in ("warmup_max_scalar_codec_delta", "packet_max_scalar_codec_delta",
                                               "packet_max_scalar_error_to_model")}
    require({(r["shift"], r["q_cap"]) for r in raw["rotations"]} ==
            {(s, 12) for s in HEAD} | {(s, l) for s in DOT for l in (18, 19)}
            and len(raw["rotations"]) == 9, "incorrect rotation caps")
    keys = {(r["shift"], r["q_cap"]): r for r in raw["rotations"]}
    for (shift, cap), r in keys.items():
        require(r["p_cap"] == 0 and r["galois"] == pow(5, shift, 65536) and valid_wire(r["wire"]), "native rotation key")
        n = cap + 1
        require(r["wire"]["bytes"] == 524288*n*(n+1)+16*n*n+64*n+32, "singleton serialized row shape")
        if cap == 18:
            require(r["parent_sha256"] == keys[(shift, 19)]["wire"]["sha256"] != r["wire"]["sha256"], "rotation lineage")
        else:
            require("parent_sha256" not in r, "unexpected parent")
    require(all(valid_wire(wire) for wire in raw["relinearization"].values()), "relin bytes/hash")
    common = sum(keys[(s, 12)]["wire"]["bytes"] for s in HEAD)
    high, low = (sum(keys[(s, cap)]["wire"]["bytes"] for s in DOT) for cap in (19, 18))
    key_bytes = {
        "composed": common+high+raw["relinearization"]["composed"]["bytes"],
        "late": common+high+raw["relinearization"]["weighted"]["bytes"],
        "early": common+low+raw["relinearization"]["weighted"]["bytes"],
    }
    old_bank = next(run["key_bank"]["bytes"] for run in b177["runs"] if run["arm"] == "shared_weighted")
    require(raw["active_arm_serialized_key_bytes"] == key_bytes and raw["realized_cap_saving_bytes"] == high-low == 62916624
            and raw["full_candidate_bank_forecast_bytes"] == old_bank-(high-low) == 1539366526, "active bank versus forecast")

    require([p["name"] for p in raw["packets"]] == ["warmup", "packet"], "sample budget")
    out = {}
    branch_refs = {"difference": (14, 29), "restored_mean": (12, 34), "t16": (14, s16),
                   "t32": (13, s16), "high": (14, 34+logs[13]+logs[14]-29-s16),
                   "weighted_high": (13, 34+logs[13]-s16), "low": (13, 34+logs[13]-29)}
    dot_order = [f"fold_{s}" for s in DOT]
    observation_hashes = set()
    for packet in raw["packets"]:
        observed = {}
        require(packet["immutable_inputs_and_product"] is True, "mutated inputs or matched product")
        require(set(packet["inputs"]) == set(packet["products"]) == {"composed", "shared_early_and_late"}, "paired input roster")
        for inputs in packet["inputs"].values():
            require(tuple(w["name"] for w in inputs) == NAMES and all(map(valid_wire, inputs)), "actual Q/K/V input wire")
            require(len({w["sha256"] for w in inputs}) == len(inputs)
                    and not {w["sha256"] for w in inputs} & observation_hashes, "shared or repeated input")
            observation_hashes.update(w["sha256"] for w in inputs)
        require(all(map(valid_wire, packet["products"].values()))
                and packet["products"]["composed"] != packet["products"]["shared_early_and_late"], "composed vs matched product")
        for name in ARMS:
            scale, dot_cap = (first, 20) if name == "composed" else (gap, 19)
            order = ["mul_relin", *dot_order, "rescale"] if name == "late" else ["mul_relin", "rescale", *dot_order]
            stages = packet["dot"][name]
            require([s["operation"] for s in stages] == order, "dot operation order")
            cap = dot_cap
            checkpoints = {}
            for step in stages:
                if step["operation"] == "rescale":
                    cap -= 1
                z, _ = validate_stage(step["against_partial_reference"], cap, scale+(logs[cap] if cap == dot_cap else 0), 16384)
                residual = step["local_complex_residual"]
                require(math.isfinite(residual) and residual >= 0, "invalid local rounding residual")
                checkpoints[step["operation"]] = {"error": z, "local": residual}
            result = validate_stage(packet["projection"][name], 12, 34, 2048)
            require(valid_wire(packet["outputs"][name]), "projection wire")
            failure = "gap" if z > 1e-5 else "projection" if result[1] > 5e-4 else None
            require(packet["pass"].get(name, False) == (failure is None) and packet.get("first_failed_gate", {}).get(name) == failure,
                    "native verdict differs from unchanged gates")
            observed[name] = {"first_failed_gate": failure, "gap_error": z, "projection_complex_error": result[0],
                              "projection_component_error": result[1], "dot": checkpoints}
            if name == "composed":
                continue
            branch = packet["branches"][name]
            require(set(branch) == BRANCHES, "missing weighted branch checkpoint")
            observed[name]["branch_complex_errors"] = {
                n: validate_stage(r, *branch_refs[n], 16384)[0] for n, r in branch.items()
            }
            ops = packet["weighted_tail_operations"][name]
            counts = Counter(op["method"] for op in ops)
            products = sum(op["method"] in ("mul_raw", "mul_relin") and "right_level" in op for op in ops)
            require(products == 15 and counts["rescale"] == 14 and counts["relin"] == 4
                    and counts["coefficient_mul_then_add"] == 24
                    and all(counts[f"rotate_{s}"] == 1 for s in HEAD), "explicit weighted schedule")
            observed[name]["tail_operations"] = dict(counts)
        out[packet["name"]] = observed
    pass_all = all(row["first_failed_gate"] is None for packet in out.values() for row in packet.values())
    require(raw["admit"] == pass_all, "stop rule")
    controls_pass = all(packet[a]["first_failed_gate"] is None for packet in out.values() for a in ("composed", "late"))
    return {"schema": "mollu/batch-179/replay/v1", "raw_sha256": digest(path), "active_key_bytes": key_bytes,
            "realized_cap_saving_bytes": high-low, "full_candidate_bank_forecast_bytes": old_bank-(high-low),
            "codec": codec, "packets": out, "controls_pass": controls_pass, "admit": pass_all}


def verify_full(path, stage, binary=None):
    from experiments.replay_attention_successor import key_shape
    from experiments.replay_pair_layer import GAP_ROTATIONS, STAGES

    raw, pilot = read(path), read(stage)
    require(raw["schema"] == "mollu/batch-179/early-dot-first-layer/v1" and pilot["admit"] is True
            and raw["stage_pilot_sha256"] == digest(stage)
            and raw["timing_eligibility"] == "correctness-only shared lease", "first-layer receipt or pilot")
    b177 = read(BENCH / FIXTURES["B177"])
    for field in ("q", "p", "log_n", "slots", "gomaxprocs", "gogc", "gomemlimit"):
        require(raw[field] == pilot[field], f"changed first-layer parameter {field}")
    for field in ("checkpoint_sha256", "weight_blocks_sha256", "prepared_plaintext_bytes"):
        require(raw[field] == b177[field], f"changed first-layer fixture {field}")
    fixture = dict(FIXTURES)
    del fixture["B177"]
    fixture.update(B170="batch-170-residual-rms-fixture.json", B174="batch-174-paired-first-layer-fixture.json")
    require(raw["fixture_sha256"] == {k: digest(BENCH / v) for k, v in fixture.items()}, "first-layer fixture hashes")
    require("stories_early_dot_scale_successor_test.go" in raw["source_sha256"], "missing successor source")
    for name, code_hash in raw["source_sha256"].items():
        require(Path(name).name == name and digest(ROOT / "experiments" / "quantized" / name) == code_hash,
                f"first-layer compiled leaf {name}")
    if binary is not None:
        require(digest(binary) == raw["binary_sha256"], "wrong first-layer executable")

    require([r["name"] for r in raw["runs"]] == ["composed", "early"], "full-block arm roster")
    stock, early = raw["runs"]
    high, low = stock["rotation_caps"], early["rotation_caps"]
    require(high == b177["runs"][0]["galois_caps"] and
            low == {gal: cap - int(gal in GAP_ROTATIONS) for gal, cap in high.items()}, "full-block consumer inventory")
    keys = [{k["name"]: k for k in arm["keys"]} for arm in (stock, early)]
    parents = {}
    for gal in high:
        name = f"galois_{gal}"
        if gal in GAP_ROTATIONS:
            parents[keys[1][name]["sha256"]] = keys[0][name]["sha256"]
        else:
            require(keys[0][name] == keys[1][name], "unchanged material not shared")
    require(parents == raw["cap_parent_sha256"] and len(parents) == 3, "incorrect cap lineage")
    for arm, cap_map, bank in [(stock, high, b177["runs"][0]["key_bank"]["bytes"]),
                               (early, low, pilot["full_candidate_bank_forecast_bytes"])]:
        cap = 20-int(arm is early)
        sizes = {"relinearization": key_shape(32768, cap, False)[1]}
        sizes.update({f"galois_{gal}": key_shape(32768, cap, True)[1] for gal, cap in cap_map.items()})
        require(len(arm["keys"]) == len(sizes) and all(map(valid_wire, arm["keys"]))
                and {k["name"]: k["bytes"] for k in arm["keys"]} == sizes and
                valid_wire(arm["bank"]) and arm["bank"]["bytes"] == bank == 6+8*len(cap_map)+sum(sizes.values()),
                "full-block serialized bank")

    out = {}
    q = raw["q"]
    for arm in (stock, early):
        which = arm["name"]
        require([r["name"] for r in arm["packets"]] == ["warmup", "packet"], "full-block sample budget")
        out[which] = {"key_bytes": arm["bank"]["bytes"], "packets": {}}
        is_early = arm is early
        gap_scale = pilot["packets"][0]["dot"][which][-1]["against_partial_reference"]["log_scale"]
        for sample in arm["packets"]:
            vals = sample["checks"]
            require(vals.keys() == STAGES.keys(), "full-block stage roster")
            for name, (level, seen) in STAGES.items():
                scale = {"gap": gap_scale, "energy_coordinate": 68+math.log2(7/q[12]),
                         "inverse": math.log2(q[7])}.get(name, 34)
                validate_stage(vals[name], level-int(is_early and name == "gap"), scale, seen)
            energy, norm = vals["energy_coordinate"], vals["normalized"]
            candidate_gates = (
                ("gap", vals["gap"]["max_complex_error"] <= 1e-5),
                ("projected", vals["projected"]["max_component_error"] <= 5e-4),
                ("residual", vals["residual"]["max_complex_error"] <= 5e-4),
                ("energy_coordinate", -1 < energy["min_real"] <= energy["max_real"] < 1 and energy["max_complex_error"] <= 5e-4),
                ("inverse", vals["inverse"]["max_complex_error"] <= 5e-4),
                ("normalized", norm["max_complex_error"] <= 5e-4 and norm["max_unused_slot_magnitude"] <= 5e-4),
                ("model_norm", vals["model_norm"]["max_component_error"] <= 2e-3),
                ("affine_gate", vals["affine_gate"]["max_complex_error"] <= 5e-4),
                ("layer", vals["layer"]["max_complex_error"] <= 2e-3),
            )
            checks = dict(candidate_gates)
            for key, limit in (("ffn", 0.05), ("layer", 0.05)):
                err = sample[f"{key}_vs_model"]
                require(all(math.isfinite(v) and v >= 0 for v in err.values()), f"{key} model deviation")
                checks[f"original_model_{key}"] = err["aggregate"] <= limit and err["worst_row"] <= 0.15
            failure = next((k for k, ok in checks.items() if not ok), None)
            require(sample["pass"] == (failure is None) and sample.get("first_failed_gate") == failure,
                    "composed or candidate full-block verdict")
            levels = [20-int(is_early)]*3 + [13+int(is_early)]*2 + [12]
            require(all(map(valid_wire, sample["inputs"])) and
                    [v["bytes"] for v in sample["inputs"]] == [524304*(l+1)+302 for l in levels]
                    and sample["reply"]["bytes"] == 524606 and valid_wire(sample["reply"]), "full-block request/reply shape")
            out[which]["packets"][sample["name"]] = {
                "first_failed_gate": failure, "gap_error": vals["gap"]["max_complex_error"],
                "projection_error": vals["projected"]["max_component_error"], "layer_error": vals["layer"]["max_complex_error"],
                "layer_model_error": sample["layer_vs_model"], "request_bytes": sum(v["bytes"] for v in sample["inputs"]),
                "reply_bytes": sample["reply"]["bytes"],
            }
    for a, b in zip(stock["packets"], early["packets"], strict=True):
        require(a["inputs"][-1] == b["inputs"][-1] and all(
            l["sha256"] != r["sha256"] for l, r in zip(a["inputs"][:-1], b["inputs"][:-1], strict=True)
        ), "shared encrypted skip and fresh distinct scale-specific Q/K/V")
    admitted = all(p["first_failed_gate"] is None for arm in out.values() for p in arm["packets"].values())
    require(raw["admit"] == admitted, "full-block disposition")
    return {"raw_sha256": digest(path), "arms": out, "admit": admitted}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--full", type=Path, default=BENCH / "batch-179-early-dot-first-layer-raw.json")
    parser.add_argument("--full-binary", type=Path)
    parser.add_argument("--stage-only", action="store_true")
    args = parser.parse_args()
    report = verify(args.raw, args.binary)
    if not args.stage_only:
        report["full_block"] = verify_full(args.full, args.raw, args.full_binary)
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
