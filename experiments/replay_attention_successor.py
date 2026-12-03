"""Replay gate, ciphertext lineage accounting and basis data for B170."""

from collections import Counter
from hashlib import sha256
import json
import math
from statistics import median

from experiments.replay_projection_ingress import require
from experiments.stories_projection_ingress import BENCH, ROOT, digest


PREFIX = "batch-170-"
SOURCE = "stories_attention_successor_test.go"
CAPS = {"32": 6, "64": 6, "128": 6, "256": 13, "512": 13, "1024": 13,
        "2048": 5, "4096": 5, "-1": 6}
STAGES = {"gap": (13, 8192), "projected": (6, 1024), "residual": (6, 1024),
          "energy_coordinate": (5, 8192), "inverse": (1, 8192),
          "normalized": (0, 1024), "model": (0, 1024)}


def load(name):
    return json.loads((BENCH / (PREFIX + name)).read_bytes(), parse_constant=lambda c: require(False, c))


def key_shape(degree, cap, galois):
    limbs, rows = cap + 2, cap + 1  # Fixed one-P singleton decomposition.
    coefficient_bytes = 16*degree*rows*limbs
    serialized = 16 + rows*(48+16*limbs*(degree+1)) + (16 if galois else 0)
    return coefficient_bytes, serialized


def original_source_digest(path):
    original = path.read_bytes()
    for before, after in (
        (b"\tsuccessorSquareQ = 120259674113\n", b""),
        (b"\tq = append(q, archive.Moduli.Q[1:successorLevel]...)\n\tq = append(q, successorSquareQ)\n",
         b"\tq = append(q, archive.Moduli.Q[1:successorLevel+1]...)\n"),
    ):
        require(original.count(before) == 1, "ambiguous historical Q6 repair")
        original = original.replace(before, after)
    return sha256(original).hexdigest()


def check_packet(packet, q, weighted=False):
    require(packet["pass"] and packet["inputs_unchanged"] and not packet.get("failure"), "packet gate")
    require(set(packet["checks"]) == STAGES.keys(), "missing stage")
    levels = [14-int(weighted)]*3 + [7+int(weighted)]*2 + [6]
    require([v["bytes"] for v in packet["inputs"]] == [262160*(level+1)+302 for level in levels]
            and [v["name"] for v in packet["inputs"]] == ["query", "previous_key", "current_key", "previous_value", "current_value", "skip"]
            and packet["output"]["bytes"] == 262462 and packet["output"]["name"] == "normalized", "request or reply shape")
    stages = packet["checks"]
    for name, (level, slots) in STAGES.items():
        if weighted and name == "gap":
            level -= 1
        stage = stages[name]
        require(stage["level"] == level and stage["checked_complex_slots"] == slots, f"{name} stage shape")
        if name in {"projected", "residual", "normalized", "model"}:
            require(stage["log_scale"] == 34, f"{name} stage scale")
    energy, inverse, norm = (stages[k] for k in ("energy_coordinate", "inverse", "normalized"))
    require(abs(energy["log_scale"] - (68 + math.log2(7/q[6]))) < 1e-11 and
            abs(inverse["log_scale"] - math.log2(q[1])) < 1e-11, "RMS input and inverse scales")
    require(stages["gap"]["max_complex_error"] <= 1e-5 and
            stages["projected"]["max_component_error"] <= 5e-4 and
            all(m["max_complex_error"] <= 5e-4 for m in (stages["residual"], energy, inverse, norm)) and
            -1 < energy["min_real"] <= energy["max_real"] < 1 and norm["max_unused_slot_magnitude"] <= 5e-4 and
            stages["model"]["max_component_error"] <= 2e-3, "stage numerical contract")
    counts = Counter(s["method"] for s in packet["operations"])
    require(counts["conjugate"] == 1 and all(counts[f"rotate_{r}"] == n for r, n in
            ((32, 1), (64, 1), (128, 1), (256, 2), (512, 2), (1024, 2), (2048, 1), (4096, 1))), "rotation trace")
    require(0 < packet["projection_cpu_ns"] < packet["online_cpu_ns"] and
            packet["projection_cpu_ns"] + packet["residual_rms_cpu_ns"] == packet["online_cpu_ns"], "time boundary")
    return {"checked_complex_slots": norm["checked_complex_slots"], "projection_cpu_ns": packet["projection_cpu_ns"],
            "successor_cpu_ns": packet["residual_rms_cpu_ns"], "online_cpu_ns": packet["online_cpu_ns"],
            "request_bytes": sum(v["bytes"] for v in packet["inputs"]), "output_bytes": packet["output"]["bytes"],
            "max_projection_component_error": stages["projected"]["max_component_error"],
            "max_fitted_rms_complex_error": norm["max_complex_error"],
            "max_model_rms_component_error": stages["model"]["max_component_error"],
            "max_guard_magnitude": norm["max_unused_slot_magnitude"],
            "energy_coordinate_range": [energy["min_real"], energy["max_real"]],
            "operations": dict(counts)}


def replay():
    raw, pilot, rejected = (load(f) for f in ("profile-raw.json", "scale-repaired-pilot-raw.json", "untuned-scale-pilot-raw.json"))
    fixture = load("residual-rms-fixture.json")
    archive_q = json.loads((BENCH / "batch-089-two-token-lut.json").read_bytes())["counterfactual_raw_cap_comparison"]["hypothetical_q_for_native"]
    q = [archive_q[12], *archive_q[1:6], 120259674113, *archive_q[13:21]]
    for run, mode, count in ((raw, "profile", 3), (pilot, "pilot", 1), (rejected, "pilot", 1)):
        wanted = list(q)
        if run is rejected:
            wanted[6] = archive_q[6]
        require(run["q"] == wanted and run["p"] == [4503599627763713] and run["log_n"] == 14 and run["slots"] == 8192
                and run["fixture_sha256"] == digest(BENCH / (PREFIX + "residual-rms-fixture.json"))
                and run["mode"] == mode and len(run["runs"]) == count and run["timing_eligibility"] == "diagnostic", "frozen profile")
        for name, sha in run["source_sha256"].items():
            path = ROOT / "experiments/quantized" / name
            historical = path.parent / "testdata/b170/stories_attention_successor_test.go.txt"
            if name == SOURCE and historical.is_file():
                path = historical
            actual = original_source_digest(path) if run is rejected and name == SOURCE else digest(path)
            require(actual == sha, f"changed compiled leaf {name}")
    require(raw["binary_sha256"] == pilot["binary_sha256"] != rejected["binary_sha256"], "repair binary identity")
    require(pilot["source_sha256"][SOURCE] != rejected["source_sha256"][SOURCE], "missing changed scale source")
    require(fixture["original_model_pairs"] == 512**2 and all(
        1/32 < lo <= hi < 1/4 for lo, hi in fixture["original_energy_ranges"]), "finite guard domain")
    for packet in (rejected["runs"][0]["packet"], rejected["runs"][0]["warmup"]):
        require(not packet["pass"] and packet["failure"].startswith("inverse polynomial: cannot EvaluateBabyStep")
                and "op0.Scale > opOut.Scale" in packet["failure"], "preserved numerical failure")
    key_sizes = {"relinearization": key_shape(16384, 14, False),
                 **{f"rotation_{shift}": key_shape(16384, cap, True) for shift, cap in CAPS.items()}}
    deployed = 6 + 8*len(CAPS) + sum(v[1] for v in key_sizes.values())
    draws = []
    for run in [*raw["runs"], *pilot["runs"]]:
        require(run["rotation_caps"] == CAPS and run["key_bank"]["bytes"] == deployed
                and {k["name"]: k["bytes"] for k in run["key_material"]} == {k: v[1] for k, v in key_sizes.items()}, "key caps and geometry")
        check_packet(run["warmup"], q)
        draws.append(check_packet(run["packet"], q))
    require(len({run["key_bank"]["sha256"] for run in [*raw["runs"], *pilot["runs"]]}) == 4, "fresh key draws")
    return {"schema": "mollu/batch-170/projected-residual-rms-replay/v1", "timing": "unpaired diagnostic",
            "tuned_q": q, "untuned_q6": archive_q[6], "serialized_key_bytes": deployed,
            "key_coefficient_bytes": sum(v[0] for v in key_sizes.values()),
            "median_online_cpu_ns": median(d["online_cpu_ns"] for d in draws[:3]), "packets": draws[:3]}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False))
