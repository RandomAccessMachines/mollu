"""Replay the B167 paired output, parameter, operation and storage receipts."""

from fractions import Fraction
import json
from statistics import median

from experiments.replay_projection_ingress import F20, require
from experiments.stories_projection_ingress import BENCH, ROOT, digest


def load(name, *, archived_source_leaves=None):
    raw = json.loads((BENCH / name).read_bytes(), parse_constant=lambda word: require(False, word))
    require(raw["archive_sha256"] == digest(BENCH / "batch-089-two-token-lut.json")
            and raw["roster_sha256"] == digest(BENCH / "batch-132-terminal-packed-attention-fixture.json")
            and raw["fixture_sha256"] == digest(F20) and raw["unchanged_during_execution"] and raw["output_gate"]
            and raw["timing_eligibility"] == "diagnostic" and raw["accuracy_gate"] == 1/2000
            and raw["output_level"] == 0 and raw["output_log_scale"] == 34 and raw["slots"] == 8192
            and raw["log_n"] == 14 and raw["gomaxprocs"] == 2 and raw["gogc"] == "100"
            and raw["gomemlimit"] == "2000MiB", "weighted experiment binding")
    require("stories_weighted_projection_test.go" in raw["source_sha256"], "missing native source binding")
    sources = ROOT / "experiments/quantized"
    for name, sha in raw["source_sha256"].items():
        leaf = (archived_source_leaves or {}).get(name, sources / name)
        require(digest(leaf) == sha, f"changed source {name}")
    return raw


def check_arm(arm, q):
    weighted = arm["arm"] == "weighted_split"
    drop = int(weighted)
    request_caps = [8-drop]*3 + [1+drop]*2
    switch_caps = [8-drop, 0, 0, 0, *([7-drop]*3)]
    require(arm["q"] == q[:9-drop] and arm["input_caps"] == request_caps and arm["switch_caps"] == switch_caps
            and arm["key_coefficient_bytes"] == [262144*(x+1)*(x+2) for x in switch_caps], "prime or cap geometry")
    for name in ("warmup", "packet"):
        row = arm[name]
        require(row["output_gate"] and row["input_unchanged"] and row["checked_output_scalars"] == 2048
                and row["declared_head_coordinate"] == 0 and 0 <= row["max_component_error"] <= 1/2000
                and len(row["request"]) == 5 and len(row["reply"]) == 1, "output agreement")
        reply = row["reply"][0]
        require(reply["level"] == 0 and reply["degree"] == 1 and reply["log2_scale"] == 34
                and reply["slots_checked"] == 1024 and reply["wire"]["bytes"] == 262462, "usable reply")
    row = arm["packet"]
    products = sum(item["method"] in ("mul_relin", "mul_raw") and "right_level" in item for item in row["operations"])
    rescales = sum(item["method"] == "rescale" for item in row["operations"])
    require((products, rescales) == ((21, 22) if weighted else (15, 16)), "native operation count")
    return {"cpu_ns": row["online_process_cpu_ns"], "dot_ns": row["dot_process_cpu_ns"], "tail_ns": row["tail_process_cpu_ns"],
            "requests_bytes": sum(req["bytes"] for req in row["request"]), "keys_bytes": arm["key_bank"]["bytes"],
            "ciphertext_products": products, "rescales": rescales, "max_error": row["max_component_error"]}


def main():
    tested = load("batch-167-weighted-comparison-raw.json")
    pilot = load("batch-167-weighted-pilot-raw.json")
    orders = [["composed", "weighted_split"], ["weighted_split", "composed"]] * 2
    q = json.loads((BENCH / "batch-154-projection-diagnostic-raw.json").read_bytes())["q"]
    require(tested["order"] == orders and len(tested["draws"]) == 4 and tested["mode"] == "diagnostic"
            and pilot["mode"] == "pilot" and pilot["order"] == [["weighted_split"]]
            and tested["binary_sha256"] == pilot["binary_sha256"], "paired execution roster")
    check_arm(pilot["draws"][0][0], q)
    paired = []
    for block, order in zip(tested["draws"], orders, strict=True):
        require([arm["arm"] for arm in block] == order and block[0]["galois_keys"][:3] == block[1]["galois_keys"][:3],
                "AB/BA order or common terminal keys")
        paired.append({arm["arm"]: check_arm(arm, q) for arm in block})
    ratios = [Fraction(d["weighted_split"]["cpu_ns"], d["composed"]["cpu_ns"]) for d in paired]
    require(all(r > 1 for r in ratios) and all(d["weighted_split"]["keys_bytes"] < d["composed"]["keys_bytes"] for d in paired),
            "latency or storage disposition")
    print(json.dumps({"schema": "mollu/batch-167/weighted-projection-replay/v1", "timing": "paired diagnostic",
                      "weighted_over_composed_ratio": str(median(ratios)), "paired": paired},
                     sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
