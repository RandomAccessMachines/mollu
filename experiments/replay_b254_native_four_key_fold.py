"""Replay B254 shared-state CKKS precision, schedules and actual key objects."""

import argparse
import base64
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.replay_b247_direct_prepared_ckks import FIXTURE_SHA256, check, load, valid_hash
from experiments.replay_b249_ckks_rms_energy import B170_SHA, N, P, Q, SLOTS, SOURCE_SHA, audit_wire, check_stage, check_wire, references
from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
STEM = "batch-254-native-four-key-fold"
DRIVER = ROOT / "experiments/quantized/stories_b254_native_four_key_fold_test.go"
PINNED = ROOT / "experiments/quantized/stories_b249_ckks_rms_energy_test.go"
FRONTIER = BENCH / "batch-252-feature-fold-frontier.json"
FRONTIER_SHA = "6874eec38fff0499bc35bed456eff3b236ef1fd2a377e6e314a78db06355a24d"
DIRECT = (32, 64, 128, 256, 512, 1024)
COMPOSED = ((32,), (64,), (128,), (128, 128), (512,), (512, 512))
PRE_SCALE = Fraction(2**102, Q[1])
ENERGY_SCALE = 7*PRE_SCALE


def b254_exact_support():
    counts = [0]*SLOTS
    counts[0] = 1
    for shift, combined in zip(DIRECT, COMPOSED, strict=True):
        check(all((i+shift) % SLOTS == (i+sum(combined)) % SLOTS for i in range(SLOTS)),
              "one composed stage has the wrong physical permutation")
        counts = [x+counts[(i+shift) % SLOTS] for i, x in enumerate(counts)]
    wanted = {32*f for f in range(64)}
    support = [(-i) % SLOTS for i, v in enumerate(counts) if v == 1]
    check(sum(counts) == len(support) == 64 and set(support) == wanted, "four-key ideal fold multiplicity")
    for out in range(SLOTS):
        check({((out+i) % SLOTS) % 2048 for i in support} == {32*f+out%32 for f in range(64)},
              "wrong query or feature under full physical wrap")


def parse_hex(value):
    mantissa, exp = value.removeprefix("0x").split("p")
    positive, _, fractional = mantissa.partition(".")
    return Fraction(int(positive+fractional, 16), 16**len(fractional))*Fraction(2)**int(exp)


def verify_metadata(meta, level, scale):
    actual = parse_hex(meta["scale_hex"])
    check((meta["n"], meta["slots"], meta["level"], meta["degree"], meta["log_rows"], meta["log_cols"],
           meta["is_batched"], meta["is_ntt"], meta["is_montgomery"]) ==
          (N, SLOTS, level, 1, 0, 13, True, True, False), "complete B254 ciphertext metadata")
    check(abs(actual-scale) <= abs(scale)*Fraction(1, 2**126), "B254 exact/rational scale correspondence")


def residual_and_banks(draw, hashes, frontier):
    native = {"request": draw["request"], "residual_frame": draw["shared_residual"]["frame"],
              "energy_frame": draw["direct_energy"]["frame"], "evaluation_keys": draw["full_issued_keys"]}
    full = audit_wire(native, hashes)
    selected = draw["selected_keys"]
    wanted = {f"rotate_{k}" for k in (32, 64, 128, 512)}
    check(selected == [k for k in draw["full_issued_keys"] if k["q_level"] == 1 or k["seeded_wire"]["name"] in wanted],
          "not the compatible same-bank subset")
    signatures = draw["expanded_key_sha256"]
    check(set(signatures) == {k["seeded_wire"]["name"] for k in draw["full_issued_keys"]}
          and len(set(signatures.values())) == 10 and all(valid_hash(v) for v in signatures.values()), "actual expanded key identities")
    history = [draw["prefix_access"], draw["direct_fold_access"], draw["compact_fold_access"]]
    g = lambda k: pow(5, k, 2*N)
    check(history == [{"galois": [g(2048), g(4096), 2*N-1], "relinearizations": 2},
                      {"galois": [g(k) for k in DIRECT], "relinearizations": 0},
                      {"galois": [g(k) for group in COMPOSED for k in group], "relinearizations": 0}],
          "executed native key access schedule")
    check_wire(draw["compact_energy"]["frame"], "rms_energy_coordinate", 2, Q[:1], 318, set())
    compressed = sum(x["seeded_wire"]["native_bytes"] for x in selected)
    tight = sum(x["seeded_wire"]["tight_with_native_headers_bytes"] for x in selected)
    expanded = sum(x["expanded_coefficient_bytes"] for x in selected)
    check((compressed, tight, expanded) == (frontier["seeded_key_native_bytes"], frontier["seeded_key_tight_bytes_with_headers"],
                                            frontier["expanded_key_coefficient_bytes"]), "measured compact key geometry changed")
    recurrent = full["both_state_recurrent"]
    return {"full_seeded_bytes": full["seeded_keys"][0], "compact_seeded_bytes": compressed,
            "full_expanded_coefficients": full["expanded_key_coefficient_bytes"], "compact_expanded_coefficients": expanded,
            "recurrent_both_states_native": recurrent[0], "full_first_both_states_native": full["both_state_first"][0],
            "compact_first_both_states_native": recurrent[0]+compressed,
            "compact_first_both_states_tight": recurrent[1]+tight}


def paired_difference(a, b):
    words = (struct.iter_unpack("<dd", base64.b64decode(x["slot_components_le"], validate=True)) for x in (a, b))
    return max(math.hypot(x-u, y-v) for (x, y), (u, v) in zip(*words, strict=True))


def replay(path, binary=None):
    payload = path.read_bytes()
    raw = load(payload)
    digest = lambda p: sha256(p.read_bytes()).hexdigest()
    check((raw["schema"], raw["status"], raw["timing_class"], raw["q"], raw["p"], raw["ring_degree"], raw["slots"]) ==
          ("mollu/batch-254/native-four-key-fold/v1", "complete", "accuracy_only", Q, P, N, SLOTS)
          and raw["passed"] and valid_hash(raw["source_revision"], 40) and valid_hash(raw["binary_sha256"]),
          "incomplete or incompatible B254 run")
    if binary:
        check(digest(binary) == raw["binary_sha256"], "retained executable changed")
    check(digest(PINNED) == SOURCE_SHA == raw["b249_source_sha256"]
          and digest(FRONTIER) == FRONTIER_SHA == raw["frontier_sha256"]
          and digest(DRIVER) == raw["b254_source_sha256"], "native source or exact frontier binding")
    ref = load(FRONTIER.read_bytes())["frontier"][3]
    check(ref["distinct_feature_keys"] == 4 and ref["minimum_feature_switches"] == 8
          and ref["prior_composed_binary_additions"] == 6
          and tuple(tuple(x*32 for x in row) for row in ref["prior_primitive_steps_in_feature_units"]) == COMPOSED,
          "frozen four-key schedule changed")
    b254_exact_support()
    f, b170 = fixture_bytes(), (BENCH / "batch-170-residual-rms-fixture.json").read_bytes()
    check(sha256(f).hexdigest() == FIXTURE_SHA256 == raw["fixture_sha256"]
          and sha256(b170).hexdigest() == B170_SHA == raw["b170_sha256"], "actual prepared and reference fixture bindings")
    words, res, energy, _, _ = references(load(f), load(b170))
    check(words == raw["clear_f46_sha256"], "changed public dyadic feature references")
    check(len(raw["draws"]) == 2, "passing pilot and independent extra draw required")
    hashes, result = set(), []
    for index, draw in enumerate(raw["draws"]):
        check(draw["draw"] == index and draw["passed"] and draw["last_checkpoint"] == "complete", "native gate or stopping rule")
        prices = residual_and_banks(draw, hashes, ref["key_and_packet_costs"])
        verify_metadata(draw["prefold_metadata"], 0, PRE_SCALE)
        check(valid_hash(draw["prefold_sha256"]) and draw["prefold_branch_copy_sha256"] == [draw["prefold_sha256"]]*2,
              "both branches must use the exact same realized input")
        check(draw["stock_residual_sha256"] == draw["shared_residual"]["frame"]["sha256"]
              and draw["stock_energy_sha256"] == draw["direct_energy"]["frame"]["sha256"], "unchanged stock control failed bit check")
        qualified = {}
        for stage, level, scale, refs in (("shared_residual", 1, 2**51, res), ("direct_energy", 0, ENERGY_SCALE, energy),
                                          ("compact_energy", 0, ENERGY_SCALE, energy)):
            state = draw[stage]
            verify_metadata(state["metadata"], level, scale)
            passed, stats = check_stage(state["decoded"], refs, level == 0)
            check(passed, "B254 native frame missed the preserved complex gate")
            qualified[stage] = stats
        checkpoints = draw["fold_checkpoints"]
        check(len(checkpoints) == 6 and all(cp["binary_shift"] == k and valid_hash(cp["direct_sha256"])
                  and valid_hash(cp["compact_sha256"]) and math.isfinite(cp["max_absolute_complex_difference"])
                  and cp["max_absolute_complex_difference"] >= 0 for k, cp in zip(DIRECT, checkpoints, strict=True)),
              "native observation of every binary fold")
        difference = paired_difference(draw["direct_energy"]["decoded"], draw["compact_energy"]["decoded"])
        check(abs(difference-draw["max_final_absolute_complex_difference"]) <= 8e-15, "paired final complex difference differs")
        result.append({"draw": index, "paired_max_final_absolute_complex_difference": draw["max_final_absolute_complex_difference"],
                       "fold_maximum_complex_differences": [x["max_absolute_complex_difference"] for x in checkpoints],
                       "states": qualified, "actual_key_objects_and_forecast_first_packet": prices})
    return {"schema": "mollu/batch-254/native-four-key-fold-replay/v1", "raw_sha256": sha256(payload).hexdigest(),
            "passed": True, "compiled_source": raw["source_revision"], "verified_ideal_physical_slots": SLOTS,
            "direct_switches": 6, "compact_switches": 8, "feature_additions_per_arm": 6, "draws": result,
            "timing_class": "accuracy_only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCH/(STEM+"-raw.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(args.raw, args.binary), indent=2, sort_keys=True, allow_nan=False)+"\n"
    if args.verify:
        check(result == (BENCH/(STEM+"-replay.json")).read_text(), "deterministic B254 replay differs")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
