"""Create the held-out cubic roster and replay all three rounding modes."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

import numpy as np

from experiments.replay_stories_cubic import B097, evaluate_at
from experiments.stories_cubic_joint_noise import FEATURE_GATE, MAX_DISPLACEMENT
from experiments.stories_masked_multivalue import (
    B089, B094, CHECKPOINT_HASH, GAP_SCALE, ROOT, boundary_probes, centered_sigmoid, digest, emit, exact_logit, model,
)


B102 = B097.parent / "batch-102-categorical-cubic"
B099 = B097.parent / "batch-099-cubic-joint-noise.json"
B100 = B097.parent / "batch-100-cubic-fresh-masks-raw.json"
SOURCES = (
    "stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum",
)
MODES = ("nearest", "mean", "adaptive")
TORUS = 1 << 64


def archived(base):
    return Path(str(base)+"-fixture.json")


def roster(old):
    excluded = {tuple(p["tokens"]) for p in old["model_pairs"]}
    pairs = [(259, 421)]
    random = np.random.default_rng(0xB099)
    while len(pairs) < 9:
        pair = tuple(map(int, random.integers(0, 512, size=2)))
        if pair not in excluded and pair not in pairs:
            pairs.append(pair)
    return pairs


def make_fixture(checkpoint):
    evidence = json.loads(B089.read_bytes())
    previous = json.loads(archived(B097).read_bytes())
    old = json.loads(archived(B094).read_bytes())
    if digest(checkpoint) != CHECKPOINT_HASH:
        raise ValueError("unexpected checkpoint")
    content = checkpoint.read_bytes()
    _, wo, values, _, gaps = model(content)
    q0 = evidence["counterfactual_raw_cap_comparison"]["hypothetical_q_for_native"][0]
    exact, reference = exact_logit(content, gaps, q0)
    if reference["word_sha256_i64le"] != evidence["exact_logit"]["word_sha256_i64le"]:
        raise ValueError("wrong fixed-point inputs")
    projected = np.einsum("huc,whc->huw", values, wo.reshape(64, 8, 8))
    pairs, probes = [], []
    for u, v in roster(old):
        labels = [f"model:{u}:{v}:{h}" for h in range(8)]
        probes.extend({"label": label, "gap_word": int(exact[h, u, v]*GAP_SCALE)} for h, label in enumerate(labels))
        pairs.append({"tokens": [u, v], "probes": labels, "target": centered_sigmoid(gaps[:, u, v]).tolist(),
                      "head_weights": (projected[:, u, :]-projected[:, v, :]).tolist()})
    probes.extend({k: p[k] for k in ("label", "gap_word")} for p in boundary_probes())
    fields = ("signed_origin", "table", "torus_shifts", "coefficient_scale")
    return {"schema": "mollu/batch-102/fixture/v1", "b099_sha256": digest(B099), "b097_fixture_sha256": digest(archived(B097)),
            "checkpoint_sha256": CHECKPOINT_HASH, "model_pairs": pairs, "probes": probes, **{k: previous[k] for k in fields}}


def folded_words(fixture):
    fold = {}
    for j, words in enumerate(fixture["table"], fixture["signed_origin"]):
        quotient, residue = divmod(j, 128)
        signed = [(-1 if quotient % 2 else 1)*w for w in words]
        if fold.setdefault(residue, signed) != signed:
            raise ValueError("invalid signed fold")
    if len(fold) != 128:
        raise ValueError("incomplete signed fold")
    return fold


def confirm_fixture(fixture):
    previous = json.loads(archived(B097).read_bytes())
    old = json.loads(archived(B094).read_bytes())
    fields = ("signed_origin", "table", "torus_shifts", "coefficient_scale")
    if (fixture["schema"] != "mollu/batch-102/fixture/v1" or fixture["checkpoint_sha256"] != CHECKPOINT_HASH
            or fixture["b099_sha256"] != digest(B099) or fixture["b097_fixture_sha256"] != digest(archived(B097))
            or any(fixture[key] != previous[key] for key in fields)):
        raise ValueError("detached ciphertext fixture or table")
    labels = [p for pair in fixture["model_pairs"] for p in pair["probes"]]
    if (len(set(labels)) != 72 or [tuple(p["tokens"]) for p in fixture["model_pairs"]] != roster(old)
            or [p["label"] for p in fixture["probes"][:72]] != labels
            or fixture["probes"][72:] != [{k: p[k] for k in ("label", "gap_word")} for p in boundary_probes()]):
        raise ValueError("unexpected held-out roster or boundary probes")


def check_draw(draw, fixture, caps, mode, fold, mode_count=3):
    displacements, phases, carries, round_ns, cpu_ns, wall_ns, alloc_bytes = [], [], [], [], [], [], []
    values = {}
    large_carry_labels = set()
    for i, (probe, packet) in enumerate(zip(fixture["probes"], draw["probes"], strict=True)):
        if (probe["label"] != packet["label"] or packet["first_mode"] != (draw["draw"]+i) % mode_count
                or len(packet["modes"]) != mode_count or len(packet["input_sha256"]) != 64):
            raise ValueError("unpaired probes or changed order")
        reading = packet["modes"][mode]
        address = reading["coarse_address"]
        q, cell = divmod(address//8, 128)
        expected = [(-1 if q % 2 else 1)*w for w in fold[cell]]
        if (not -1024 <= address < 1024 or expected != reading["table_words"]
                or not 0 < reading["rounding_ns"] < reading["online_wall_ns"] or reading["online_process_cpu_ns"] <= 0):
            raise ValueError("signed table or timing mismatch")
        gap = Fraction(probe["gap_word"], GAP_SCALE)
        if abs(gap) > 19:
            raise ValueError("out-of-range probe")
        displacements.append(address-(probe["gap_word"] >> 35))
        lane_values, lane_errors = [], []
        for k, (word, phase, carry, shift) in enumerate(zip(
                expected, reading["sample_phases"], reading["lift_carries"], fixture["torus_shifts"], strict=True)):
            if not -TORUS//2 <= phase < TORUS//2 or abs(carry) > (draw["source_key_weight"]+2)//2:
                raise ValueError("impossible signed lift")
            if abs(carry) >= 16:
                large_carry_labels.add(probe["label"])
            lane_errors.append(abs(phase-(word << shift)))
            lane_values.append(Fraction(phase, fixture["coefficient_scale"] << shift))
        phases.append(lane_errors)
        carries.extend(reading["lift_carries"])
        values[probe["label"]] = evaluate_at(lane_values, gap)
        round_ns.append(reading["rounding_ns"])
        cpu_ns.append(reading["online_process_cpu_ns"])
        wall_ns.append(reading["online_wall_ns"])
        alloc_bytes.append(reading["online_allocated_bytes"])

    exact_feature_max = Fraction(0)
    for pair in fixture["model_pairs"]:
        errors = [values[label]-Fraction(target) for label, target in zip(pair["probes"], pair["target"], strict=True)]
        for feature in zip(*pair["head_weights"], strict=True):
            exact_feature_max = max(exact_feature_max, abs(sum(
                Fraction(w)*error for w, error in zip(feature, errors, strict=True))))
    max_lanes = list(map(max, zip(*phases, strict=True)))
    address_misses = [p["label"] for p, delta in zip(fixture["probes"], displacements, strict=True)
                      if abs(delta) > MAX_DISPLACEMENT]
    lane_errors = [sum(row[k] > caps[k] for row in phases) for k in range(4)]
    peak = max(map(abs, carries))
    return {
        "address_misses": address_misses, "max_address": max(map(abs, displacements)),
        "address_squared_sum": sum(x*x for x in displacements), "max_lane_errors": max_lanes,
        "lane_cap_exceedances": lane_errors, "feature_error_max": float(exact_feature_max),
        "gate_passes": not address_misses and not any(lane_errors) and exact_feature_max <= FEATURE_GATE,
        "median_rounding_ns": median(round_ns), "median_online_cpu_ns": median(cpu_ns),
        "median_online_wall_ns": median(wall_ns), "max_allocated_bytes": max(alloc_bytes),
        "lift_carry_min": min(carries), "lift_carry_max": max(carries), "lift_carry_abs_max": peak,
        "lift_carry_squared_sum": sum(x*x for x in carries),
        "lift_carry_abs_ge_16": sum(abs(x) >= 16 for x in carries),
        "lift_carry_abs_ge_16_labels": sorted(large_carry_labels),
    }


def replay(fixture_path, raw_path, binary=None):
    fixture = json.loads(fixture_path.read_bytes())
    confirm_fixture(fixture)
    raw = json.loads(raw_path.read_bytes())
    if (raw["schema"] != "mollu/batch-102/categorical-cubic/v1" or raw["fixture_sha256"] != digest(fixture_path)
            or raw["sources_sha256"] != {s: digest(ROOT/"experiments/quantized"/s) for s in SOURCES}
            or (binary is not None and raw["binary_sha256"] != digest(binary))
            or (raw["degree"], raw["base_bits"], raw["digits"], raw["gomaxprocs"], raw["gogc"], raw["gomemlimit"])
            != (1024, 15, 2, 2, "100", "2000MiB") or raw["modes"] != list(MODES)):
        raise ValueError("detached executable, source or profile")
    previous = [json.loads(Path(str(B097)+"-raw.json").read_bytes()), json.loads(B100.read_bytes())]
    old_keys = {a["key_sha256"] for receipt in previous for a in receipt["arms"]}
    old_packets = {o["input_sha256"] for receipt in previous for a in receipt["arms"] for o in a["observations"]}
    hashes, keys = set(old_packets), set(old_keys)
    if [draw["draw"] for draw in raw["draws"]] != list(range(4)):
        raise ValueError("expected four fresh draws in order")
    caps = json.loads(B099.read_bytes())["lane_caps_torus_words"]["future_1024-2"]
    fold = folded_words(fixture)
    modes = {m: [] for m in MODES}
    for draw in raw["draws"]:
        old = len(hashes)
        hashes.update(p["input_sha256"] for p in draw["probes"])
        if (len(hashes)-old != 94 or len(draw["probes"]) != 94 or draw["key_sha256"] in keys
                or len(draw["key_sha256"]) != 64 or draw["serialized_key_bytes"] != 4*820*2*1024*8+40
                or not 0 <= draw["source_key_weight"] <= 205+204):
            raise ValueError("reused or malformed realized input/key cohort")
        keys.add(draw["key_sha256"])
        for i, mode in enumerate(MODES):
            modes[mode].append(check_draw(draw, fixture, caps, i, fold))
    return {
        "schema": "mollu/batch-102/paired-replay/v1", "fixture_sha256": digest(fixture_path), "raw_sha256": digest(raw_path),
        "mode_gates": {m: all(d["gate_passes"] for d in draws) for m, draws in modes.items()}, "draws_by_mode": modes,
        "source_key_weights": [d["source_key_weight"] for d in raw["draws"]], "frozen_lane_caps": caps,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("fixture")
    make.add_argument("checkpoint", type=Path)
    check = sub.add_parser("replay")
    check.add_argument("--fixture", type=Path, default=archived(B102))
    check.add_argument("--raw", type=Path, default=Path(str(B102)+"-raw.json"))
    check.add_argument("--binary", type=Path)
    args = parser.parse_args()
    emit(make_fixture(args.checkpoint) if args.command == "fixture" else replay(args.fixture, args.raw, args.binary))


if __name__ == "__main__":
    main()
