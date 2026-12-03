"""Replay the recorded paired first-layer pilot and its upstream gate failure."""

from fractions import Fraction
import json
import math

from experiments.replay_attention_successor import key_shape, require
from experiments.stories_projection_ingress import BENCH, ROOT, digest


STAGES = {
    "gap": (19, 16384), "projected": (12, 2048), "residual": (12, 2048),
    "energy_coordinate": (11, 16384), "inverse": (7, 16384), "normalized": (6, 2048),
    "model_norm": (6, 2048), "affine_gate": (5, 11008), "ffn": (0, 2048), "layer": (0, 2048),
}
GAP_ROTATIONS = {"31745", "61441", "63489"}


def packet_summary(packet, q, shared, expect_pass):
    stages = packet["checks"]
    require(set(stages) == set(STAGES), "missing encrypted stages")
    for name, (level, slots) in STAGES.items():
        s = stages[name]
        require(s["level"] == level - int(shared and name == "gap") and s["checked_complex_slots"] == slots,
                f"{name} geometry")
        require(all(math.isfinite(x) for x in s.values()), f"{name} nonfinite")
        if name not in {"gap", "energy_coordinate", "inverse"}:
            require(s["log_scale"] == 34, f"{name} output scale")
    energy, inverse, norm = (stages[k] for k in ("energy_coordinate", "inverse", "normalized"))
    require(abs(energy["log_scale"] - (68 + math.log2(7/q[12]))) < 1e-11
            and abs(inverse["log_scale"] - math.log2(q[7])) < 1e-11, "RMS scales")
    require(stages["projected"]["max_component_error"] <= 5e-4
            and all(stages[k]["max_complex_error"] <= 5e-4 for k in
                    ("residual", "energy_coordinate", "inverse", "normalized", "affine_gate"))
            and -1 < energy["min_real"] <= energy["max_real"] < 1
            and norm["max_unused_slot_magnitude"] <= 5e-4
            and stages["model_norm"]["max_component_error"] <= 2e-3
            and stages["layer"]["max_complex_error"] <= 2e-3, "successor accuracy contract")
    for name in ("ffn_vs_model", "layer_vs_model"):
        error = packet[name]
        require(all(math.isfinite(v) and v >= 0 for v in error.values())
                and error["aggregate"] <= 0.05 and error["worst_row"] <= 0.15, name)
    levels = [20-int(shared)]*3 + [13+int(shared)]*2 + [12]
    require([v["bytes"] for v in packet["inputs"]] == [524304*(level+1)+302 for level in levels]
            and packet["output"]["bytes"] == 524606 and packet["output"]["name"] == "layer", "wire shape")
    timing = [packet[f"{stage}_cpu_ns"] for stage in ("projection", "residual_rms", "mlp_and_final_residual")]
    require(all(v > 0 for v in timing) and sum(timing) == packet["online_cpu_ns"], "pilot time boundary")
    gap = stages["gap"]["max_complex_error"]
    require(packet["pass"] == expect_pass == (gap <= 1e-5)
            and packet.get("failure") == (None if expect_pass else "gap"), "frozen gap disposition")
    return {"gap_max_complex": gap, "affine_max_complex": stages["affine_gate"]["max_complex_error"],
            "layer_max_complex": stages["layer"]["max_complex_error"],
            "model_ffn": packet["ffn_vs_model"], "model_layer": packet["layer_vs_model"],
            "pass": packet["pass"]}


def replay():
    fixture = BENCH / "batch-174-paired-first-layer-fixture.json"
    raw = BENCH / "batch-174-paired-first-layer-pilot-raw.json"
    source = json.loads(raw.read_bytes(), parse_constant=lambda c: require(False, c))
    f = json.loads(fixture.read_bytes(), parse_constant=lambda c: require(False, c))
    q = json.loads((BENCH / "batch-170-projected-residual-rms-replay.json").read_bytes())["tuned_q"]
    archive = json.loads((BENCH / "batch-089-two-token-lut.json").read_bytes())
    q[1:1] = archive["counterfactual_raw_cap_comparison"]["hypothetical_q_for_native"][6:12]
    require(source["schema"] == "mollu/batch-174/paired-first-layer/v1"
            and source["q"] == q and source["p"] == [4503599627763713]
            and source["log_n"] == 15 and source["slots"] == 16384
            and source["mode"] == "pilot" and source["timing_eligibility"] == "diagnostic"
            and source["unchanged_during_execution"] and source["gomaxprocs"] == 2
            and source["gogc"] == "100" and source["gomemlimit"] == "4000MiB", "pilot configuration")
    require(source["fixture_sha256"] == digest(fixture)
            and source["checkpoint_sha256"] == f["checkpoint_sha256"]
            and source["weight_blocks_sha256"] == f["weight_blocks_sha256"] and f["plain_screen"]["passes"]
            and f["source_sha256"] == digest(ROOT / "experiments/stories_pair_layer.py"), "public fixture binding")
    sources = source["source_sha256"]
    require({"stories_pair_layer_test.go", "stories_attention_successor_test.go", "go.mod", "go.sum"} <= sources.keys(),
            "missing compiled leaf bindings")
    for name, sha in sources.items():
        path = ROOT / "experiments/quantized" / name
        historical = path.parent / "testdata/b174" / (path.name + ".txt")
        require(digest(historical if historical.is_file() else path) == sha, f"changed B174 compiled leaf {name}")

    control, candidate = source["runs"]
    require(source["order"] == [["composed", "shared_weighted"]]
            and [r["arm"] for r in source["runs"]] == source["order"][0], "paired arm order")
    high, low = control["galois_caps"], candidate["galois_caps"]
    require(GAP_ROTATIONS <= high.keys() and low == {k: v - int(k in GAP_ROTATIONS) for k, v in high.items()},
            "different caps outside the dot fold")
    for kind in ("warmup", "packet"):
        require(control[kind]["inputs"][-1] == candidate[kind]["inputs"][-1], f"{kind} shared skip")
    summaries = {}
    common = {f"galois_{k}" for k in high if high[k] == low[k]}
    by_arm = [{key["name"]: key for key in run["key_material"]} for run in source["runs"]]
    require(all(by_arm[0][k] == by_arm[1][k] for k in common), "mismatched shared key realization")
    for i, run in enumerate(source["runs"]):
        require(run["relin_cap"] == 20-i, "relinearization cap")
        inventory = {f"galois_{k}": key_shape(32768, cap, True) for k, cap in run["galois_caps"].items()}
        inventory["relinearization"] = key_shape(32768, run["relin_cap"], False)
        bank = 6 + 8*len(run["galois_caps"]) + sum(value[1] for value in inventory.values())
        require({k: v["bytes"] for k, v in by_arm[i].items()} == {k: v[1] for k, v in inventory.items()}
                and run["key_bank"]["bytes"] == bank, "one-P key serialization geometry")
        summaries[run["arm"]] = {"serialized_key_bytes": bank,
                                 **{k: packet_summary(run[k], q, bool(i), not i) for k in ("warmup", "packet")}}
    return {"schema": "mollu/batch-174/pilot-replay/v1", "source_sha256": digest(raw),
            "prepared_plaintext_bytes": source["prepared_plaintext_bytes"], "arms": summaries,
            "timing": "unqualified diagnostic pilot",
            "storage_ratio": str(Fraction(candidate["key_bank"]["bytes"], control["key_bank"]["bytes"])),
            "advance_to_timing": False}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False))
