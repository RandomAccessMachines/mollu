"""Qualify the archived B177 pilot and summarize the paired diagnostic blocks."""

from fractions import Fraction
import json
from statistics import median

from experiments.replay_pair_layer import packet_summary, require
from experiments.stories_projection_ingress import BENCH, ROOT, digest

CONTROL, CANDIDATE = "composed", "shared_weighted"
ORDERS = [[CONTROL, CANDIDATE], [CANDIDATE, CONTROL]] * 2


def load(kind):
    path = BENCH / f"batch-177-delayed-first-layer-{kind}-raw.json"
    return json.loads(path.read_bytes(), parse_constant=lambda c: require(False, c))


def campaign(raw, controls, expected, mode):
    require(raw["schema"] == "mollu/batch-177/paired-first-layer/v1"
            and raw["mode"] == mode and raw["order"] == expected and len(raw["runs"]) == 2*len(expected)
            and raw["timing_eligibility"] == "diagnostic" and raw["unchanged_during_execution"], "campaign shape")
    for field in ("q", "p", "fixture_sha256", "checkpoint_sha256", "weight_blocks_sha256",
                  "log_n", "slots", "gomaxprocs", "gogc", "gomemlimit", "prepared_plaintext_bytes"):
        require(raw[field] == controls[field], f"changed frozen {field}")
    for name, sha in raw["source_sha256"].items():
        require(digest(ROOT / "experiments/quantized" / name) == sha, f"changed compiled leaf {name}")
    require(len({r["key_bank"]["sha256"] for r in raw["runs"]}) == 2*len(expected), "fresh banks")
    blocks = []
    for i, order in enumerate(expected):
        pair = raw["runs"][2*i:2*i+2]
        require([r["arm"] for r in pair] == order, "actual pair order")
        keys = [{k["name"]: k for k in r["key_material"] if k["name"] != "relinearization"} for r in pair]
        require(keys[0] == keys[1] and len(keys[0]) == len(controls["runs"][0]["galois_caps"]),
                "same realized Galois inventory")
        for kind in ("warmup", "packet"):
            left, right = [r[kind]["inputs"] for r in pair]
            require(left[-1] == right[-1] and all(a["sha256"] != b["sha256"] for a,b in zip(left[:-1],right[:-1],strict=True)),
                    "shared skip and distinct basis-specific ingress")
        stats = {}
        for run in pair:
            shared = run["arm"] == CANDIDATE
            bank = run["key_bank"]["bytes"]
            sizes = {k["name"]: k["bytes"] for k in run["key_material"]}
            require(run["galois_caps"] == controls["runs"][0]["galois_caps"]
                    and run["relin_cap"] == 20-int(shared)
                    and bank == sum(sizes.values()) + 8*len(run["galois_caps"]) + 6, "restored cap inventory")
            ref = controls["runs"][int(shared)]
            old_sizes = {k["name"]: k["bytes"] for k in ref["key_material"]}
            require(sizes["relinearization"] == old_sizes["relinearization"]
                    and all(sizes[f"galois_{k}"] == v["bytes"] for k, v in
                            ((k, keys[0][f"galois_{k}"]) for k in run["galois_caps"])), "serialized prefix shape")
            warmup, packet = (packet_summary(run[k], raw["q"], shared, True) for k in ("warmup", "packet"))
            stats[run["arm"]] = {"key_bytes": bank, "warmup": warmup, "packet": packet,
                                 **{k: v for k, v in run["packet"].items() if k.endswith("_ns") or k == "online_allocated_bytes"},
                                 "request_bytes": sum(k["bytes"] for k in run["packet"]["inputs"]),
                                 "reply_bytes": run["packet"]["output"]["bytes"]}
        blocks.append(stats)
    return blocks


def replay():
    controls = json.loads((BENCH / "batch-174-paired-first-layer-pilot-raw.json").read_bytes())
    pilot, raw = load("pilot"), load("diagnostic")
    campaign(pilot, controls, ORDERS[:1], "pilot")
    require(raw["binary_sha256"] == pilot["binary_sha256"] and raw["source_sha256"] == pilot["source_sha256"],
            "pilot and diagnostic binary mismatch")
    pairs = campaign(raw, controls, ORDERS, "diagnostic")
    fields = ("online_cpu_ns", "projection_cpu_ns", "residual_rms_cpu_ns", "mlp_and_final_residual_cpu_ns",
              "online_allocated_bytes", "key_bytes", "request_bytes")
    diffs = {k: [r[CANDIDATE][k]-r[CONTROL][k] for r in pairs] for k in fields}
    ratios = [Fraction(r[CANDIDATE]["online_cpu_ns"], r[CONTROL]["online_cpu_ns"]) for r in pairs]
    return {"schema": "mollu/batch-177/delayed-first-layer-replay/v1", "order": ORDERS,
            "timing": "four paired diagnostic key draws", "pairs": pairs, "ratios": [str(r) for r in ratios],
            "median_ratio": str(median(ratios)), "median_differences": {k: median(v) for k, v in diffs.items()},
            "passes_diagnostic_target": all(r < 1 for r in ratios) and median(ratios) <= Fraction(19, 20)}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False))
