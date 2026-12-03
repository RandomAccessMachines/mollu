"""Freeze and replay the full-mask two-token lookup test."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median

import numpy as np

from experiments.stories_mvb_mask_rank import pinned_table
from experiments.stories_two_token_lut import (
    CHECKPOINT_HASH,
    centered_sigmoid,
    exact_logit,
)
from experiments.stories_two_token_rank import model


ROOT = Path(__file__).resolve().parents[1]
B089 = ROOT / "benchmarks/batch-089-two-token-lut.json"
B094 = ROOT / "benchmarks/batch-094-masked-multivalue"
SOURCE = ROOT / "experiments/quantized/stories_masked_multivalue_test.go"
GO_SUM = SOURCE.with_name("go.sum")
MODULUS = 1 << 64
GAP_SCALE = 1 << 40
WORD_STEP = 1 << 47
COST_MIB = 1 << 20
ANCHORS = (-4864, -3072, -1024, -272, -16, 0, 16, 272, 1024, 3072, 4864)
DIRECT_PROBES = (0, 4, 8, 11, 15, 21)
PROFILES = ((22, 1), (15, 2), (8, 6))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def emit(document):
    print(json.dumps(document, indent=2, sort_keys=True, allow_nan=False))


def boundary_probes():
    probes = []
    for address in ANCHORS:
        for offset in (-1, 1):
            word = (address << 32) + offset*(1 << 30)
            if abs(word) <= 19*GAP_SCALE:
                probes.append((f"edge:{address}:{offset}", word))
    probes += [(f"limit:{address}", address << 32) for address in (ANCHORS[0], ANCHORS[-1])]
    return [
        {"label": label, "gap_word": word, "direct_control": i in DIRECT_PROBES}
        for i, (label, word) in enumerate(probes)
    ]


def make_fixture(checkpoint, evidence):
    raw = checkpoint.read_bytes()
    if sha256(raw).hexdigest() != CHECKPOINT_HASH:
        raise ValueError("checkpoint hash differs from B089")
    _, wo, values, _, gaps = model(raw)
    q0 = evidence["counterfactual_raw_cap_comparison"]["hypothetical_q_for_native"][0]
    words, reference = exact_logit(raw, gaps, q0)
    if reference["word_sha256_i64le"] != evidence["exact_logit"]["word_sha256_i64le"]:
        raise ValueError("exact gaps differ from B089")
    _, u, v = np.unravel_index(np.argmax(np.abs(gaps)), gaps.shape)
    roster = [tuple(evidence["selected_table"]["neighbor_envelope"]["coordinate"][:2]), (int(u), int(v))]
    if len(set(roster)) != 2:
        raise ValueError("frozen token pairs must be distinct")
    prng = np.random.default_rng(0xB094)
    while len(roster) < 4:
        pair = tuple(map(int, prng.integers(0, gaps.shape[1], size=2)))
        if pair not in roster:
            roster.append(pair)
    projected = np.einsum("huc,whc->huw", values, wo.reshape(-1, 8, 8))
    pairs, probes = [], []
    for u, v in roster:
        labels = [f"model:{u}:{v}:{h}" for h in range(8)]
        probes.extend(
            {"label": label, "gap_word": int(round(words[h, u, v]*GAP_SCALE)), "direct_control": False}
            for h, label in enumerate(labels)
        )
        pairs.append({"tokens": [u, v], "probes": labels,
                      "target": centered_sigmoid(gaps[:, u, v]).tolist(),
                      "head_weights": (projected[:, u, :] - projected[:, v, :]).tolist()})
    selected = evidence["selected_table"]
    return {"schema": "mollu/batch-094/fixture/v1", "checkpoint_sha256": CHECKPOINT_HASH,
            "b089_sha256": digest(B089), "signed_origin": selected["signed_origin"],
            "table": pinned_table(selected), "model_pairs": pairs, "probes": probes + boundary_probes()}


def switched(word):
    return ((word % MODULUS + (1 << 49)) >> 50) % 16384


def signed(address):
    return (address + 8192) % 16384 - 8192


def validate_fixture(fixture, evidence):
    if (fixture["schema"] != "mollu/batch-094/fixture/v1" or fixture["checkpoint_sha256"] != CHECKPOINT_HASH
            or fixture["b089_sha256"] != digest(B089)):
        raise ValueError("public fixture identity is incompatible")
    selected = evidence["selected_table"]
    if (fixture["table"] != pinned_table(selected) or fixture["signed_origin"] != selected["signed_origin"]
            or fixture["probes"][32:] != boundary_probes() or len(fixture["model_pairs"]) != 4):
        raise ValueError("public fixture no longer matches the frozen table and probes")
    labels = [name for row in fixture["model_pairs"] for name in row["probes"]]
    if labels != [p["label"] for p in fixture["probes"][:32]] or len(set(labels)) != 32:
        raise ValueError("inconsistent paired roster")


def affine_error(gap, words):
    return float(Fraction(words[0] + gap*words[1], 1 << 63))


def decoded_residual(expected_words, circular_residual):
    exact = [x*WORD_STEP for x in expected_words]
    return [(word+residual+(1 << 63)) % MODULUS - (1 << 63) - word
            for word, residual in zip(exact, circular_residual, strict=True)]


def check_arm(arm, fixture, evidence):
    observations = arm["observations"]
    table, origin = fixture["table"], fixture["signed_origin"]
    if (len(observations) != len(fixture["probes"]) or len(arm["key_sha256"]) != 64
            or arm["raw_key_bytes"] != 205*COST_MIB*arm["digits"]
            or arm["serialized_key_bytes"] != arm["raw_key_bytes"] + 40):
        raise ValueError("unexpected observation count or key geometry")
    details = {}
    direct_ratios, direct_errors, direct_shared = [], [], []
    decoded_wraps = 0
    coefficient_target = 7.77932e-11
    for probe, observed in zip(fixture["probes"], observations, strict=True):
        if (probe["label"] != observed["label"] or observed["masked_coefficient_count"] != 820
                or not 0 <= observed["accumulator_rms_residual"] <= observed["accumulator_max_residual"]
                or observed["rotation_wall_ns"] <= 0 or observed["extraction_wall_ns"] <= 0
                or observed["shared_process_cpu_ns"] <= 0):
            raise ValueError("masked probe or timing counters are incomplete")
        word = probe["gap_word"]
        torus = (word << 18) - (1 << 49)
        if signed(switched(torus)) != (word >> 32) or signed(switched(torus + observed["input_noise"])) != observed["phase_address"]:
            raise ValueError("bad nominal or noisy phase address")
        if observed["native_rounding_differences"] == 0 and observed["native_address"] != observed["integer_address"]:
            raise ValueError("inconsistent exact and binary64 address sums")
        index = observed["native_address"] // 16
        if not 0 <= index-origin < len(table) or observed["table_words"] != table[index-origin]:
            raise ValueError("actual rotation left or disagrees with the signed table")
        if observed["native_residual"] != observed["convolved_residual"]:
            raise ValueError("exact phase convolution differs from extraction")
        gap = Fraction(word, GAP_SCALE)
        nominal = table[(word >> 36)-origin]
        actual = observed["table_words"]
        nominal_predict = float((nominal[0] + gap*nominal[1])/(1 << 16))
        rounded_predict = float((actual[0] + gap*actual[1])/(1 << 16))
        decoded = decoded_residual(actual, observed["native_residual"])
        decoded_wraps += int(decoded != observed["native_residual"])
        error = affine_error(gap, decoded)
        detail = {"probe": probe["label"], "noise": error, "nominal_value": nominal_predict,
                  "index_change": rounded_predict-nominal_predict,
                  "displacement": signed(observed["native_address"]-(word >> 32)),
                  "index_ok": ((word-(1 << 35)) >> 36) <= index <= ((word+(1 << 35)) >> 36)}
        details[probe["label"]] = detail
        direct_present = "two_rotation_residual" in observed
        if direct_present != probe["direct_control"]:
            raise ValueError("separate controls disagree with the frozen roster")
        if direct_present:
            direct_errors.append(abs(affine_error(gap, decoded_residual(actual, observed["two_rotation_residual"]))))
            direct_shared.append(abs(error))
            direct_ratios.append((observed["rotation_wall_ns"]+observed["extraction_wall_ns"])/observed["two_rotation_wall_ns"])
    pair_errors = []
    for pair in fixture["model_pairs"]:
        recorded = [details[label] for label in pair["probes"]]
        weights = pair["head_weights"]
        nominal = [detail["nominal_value"]-target for detail, target in zip(recorded, pair["target"], strict=True)]
        index_only = [detail["index_change"] for detail in recorded]
        noise = [detail["noise"] for detail in recorded]

        def peak(deltas):
            return max(abs(math.fsum(w*d for w, d in zip(column, deltas, strict=True))) for column in zip(*weights, strict=True))

        pair_errors.append({"tokens": pair["tokens"], "nominal_error": peak(nominal), "index_added_error": peak(index_only),
                            "rotation_added_error": peak(noise), "final_error": peak([a+b+c for a, b, c in zip(nominal, index_only, noise, strict=True)])})
    max_noise = max(abs(detail["noise"]) for detail in details.values())
    max_coeff = max(o["accumulator_max_residual"] for o in observations)/MODULUS
    invalid = [label for label, d in details.items() if not d["index_ok"]]
    margin = 5e-4 - evidence["selected_table"]["neighbor_envelope"]["maximum_abs"]
    sensitivity = evidence["max_sum_abs_output_head_sensitivity"]
    return {
        "draw": arm["draw"], "base_bits": arm["base_bits"], "digits": arm["digits"], "probes": len(details),
        "deviation_max_address_steps": max(abs(d["displacement"]) for d in details.values()),
        "native_rounded_words_differing_from_exact": sum(o["native_rounding_differences"] for o in observations),
        "decoded_output_wraps": decoded_wraps,
        "out_of_envelope_labels": invalid, "address_envelope_pass": not invalid,
        "maximum_accumulator_torus_error": max_coeff,
        "median_accumulator_torus_rms": median(o["accumulator_rms_residual"]/MODULUS for o in observations),
        "sampled_coefficient_sufficient_gate_pass": max_coeff <= coefficient_target,
        "maximum_shared_affine_error": max_noise,
        "projected_noise_proxy": sensitivity*max_noise, "remaining_feature_margin": margin,
        "realized_noise_margin_pass": sensitivity*max_noise <= margin,
        "all_sampled_features_pass": all(row["final_error"] <= 5e-4 for row in pair_errors),
        "pair_errors": pair_errors,
        "max_direct_affine_error": max(direct_errors), "max_shared_affine_error_on_direct_probes": max(direct_shared),
        "median_shared_to_direct_wall_ratio": median(direct_ratios),
        "median_rotation_wall_ns": median(o["rotation_wall_ns"] for o in observations),
        "median_extraction_wall_ns": median(o["extraction_wall_ns"] for o in observations),
        "median_shared_cpu_ns": median(o["shared_process_cpu_ns"] for o in observations),
        "maximum_shared_allocated_bytes": max(o["shared_allocated_bytes"] for o in observations),
        "keygen_wall_ns": arm["keygen_wall_ns"],
        "serialized_key_bytes": arm["serialized_key_bytes"],
        "raw_bridge_budget_remaining_bytes": 365*COST_MIB - arm["raw_key_bytes"],
    }


def replay(fixture_path, receipt_path, evidence, binary=None):
    receipt = json.loads(receipt_path.read_bytes())
    fixture = json.loads(fixture_path.read_bytes())
    validate_fixture(fixture, evidence)
    if (receipt["schema"] != "mollu/batch-094/full-mask/v1" or receipt["fixture_sha256"] != digest(fixture_path)
            or receipt["source_sha256"] != digest(SOURCE) or receipt["go_sum_sha256"] != digest(GO_SUM)
            or (binary is not None and receipt["binary_sha256"] != digest(binary))):
        raise ValueError("encrypted receipt is detached from its source, backend or input")
    if (receipt["input_lwe_dimension"], receipt["degree"], receipt["block_size"], receipt["glwe_rank"],
            receipt["gomaxprocs"], receipt["gogc"]) != (820, 8192, 4, 1, 2, "100"):
        raise ValueError("wrong frozen runtime or encryption profile")
    arm_identities = [(a["draw"], a["base_bits"], a["digits"]) for a in receipt["arms"]]
    if arm_identities != [(draw, *profile) for draw in range(2) for profile in PROFILES]:
        raise ValueError("missing or reordered draws or arms")
    if len({a["key_sha256"] for a in receipt["arms"]}) != len(arm_identities):
        raise ValueError("evaluation bank repeated across arms")
    seen = set()
    for start in (0, 3):
        arms = receipt["arms"][start:start+3]

        def inputs(arm):
            return [(o["input_sha256"], o["input_noise"], o["native_address"]) for o in arm["observations"]]

        ref = inputs(arms[0])
        for a in arms[1:]:
            if inputs(a) != ref:
                raise ValueError("unpaired mask or switched phase")
        hashes = {h for h, _, _ in ref}
        if len(hashes) != len(ref) or hashes & seen:
            raise ValueError("input mask repeated across probes or draws")
        seen.update(hashes)
    return {"schema": "mollu/batch-094/replay/v1", "fixture_sha256": digest(fixture_path),
            "receipt_sha256": digest(receipt_path), "arms": [check_arm(a, fixture, evidence) for a in receipt["arms"]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("fixture")
    make.add_argument("checkpoint", type=Path)
    check = commands.add_parser("replay")
    check.add_argument("--fixture", type=Path, default=Path(str(B094)+"-fixture.json"))
    check.add_argument("--receipt", type=Path, default=Path(str(B094)+"-raw.json"))
    check.add_argument("--binary", type=Path)
    args = parser.parse_args()
    evidence = json.loads(B089.read_bytes())
    if args.command == "fixture":
        emit(make_fixture(args.checkpoint, evidence))
    else:
        emit(replay(args.fixture, args.receipt, evidence, args.binary))


if __name__ == "__main__":
    main()
