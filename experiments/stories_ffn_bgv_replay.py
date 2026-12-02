"""Recheck the modulus, exactness and transport evidence from Batches 057–059."""

from hashlib import sha256
import json
import math
from pathlib import Path

from experiments.rns_joint import is_prime


BENCH = Path("benchmarks")
GO = Path("experiments/quantized")
WIDE = "stories_ffn_wide_bgv_test.go"
JET = "stories_ffn_field_jet_test.go"
DEGREE = 8192
RELEASE_ORDER = ("input", "gate", "up", "square", "fourth", "weighted_fourth", "gated", "down")
FILES = {
    "057": ("batch-057-stories-ffn-wide-bgv-m1max.json", (WIDE, JET)),
    "058": ("batch-058-wide-bgv-square-ablation-m1max.json", ("stories_ffn_wide_bgv_square_test.go", WIDE, JET)),
    "059": ("batch-059-stories-ffn-smaller-bgv-m1max.json", ("stories_ffn_smaller_bgv_test.go", WIDE, JET)),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(name):
    raw = (BENCH / name).read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def load(batch, fixture):
    name, dependencies = FILES[batch]
    record, digest = read(name)
    source = sha256(b"".join((GO / path).read_bytes() for path in dependencies)).hexdigest()
    require(record["schema"].startswith(f"mollu/batch-{batch}/") and
            record["fixture_sha256"] == fixture["fixture_sha256"] and record["source_sha256"] == source and
            record["lattigo_version"] == "v6.2.0" and record["gomaxprocs"] == 2 and
            (record["goos"], record["goarch"]) == ("darwin", "arm64") and
            len(bytes.fromhex(record["executable_sha256"])) == 32,
            f"{batch}: the recorded fixture, environment or evaluator changed")
    for profile in record["profiles"]:
        q, p, t = profile["q"], profile["p"], profile["plaintext_prime"]
        exposed = q + p
        require(len({*exposed, t}) == len(exposed) + 1 and q[0] > t and
                all(isinstance(v, int) and v % (2 * DEGREE) == 1 and is_prime(v) for v in exposed + [t]) and
                math.prod(exposed) < 2**214,
                f"{batch}: incompatible BGV modulus or screening budget")
    return record, digest


def check_stage(stage, q, t):
    level, scale = stage["level"], stage["scale_mod_t"]
    require(0 <= level < len(q) and 0 < scale < t and stage["checked_slots"] == DEGREE and
            0 <= stage["mismatches"] <= DEGREE and
            0 <= int(stage["max_centered_phase_difference"]) <= math.prod(q[:level + 1]) // 2,
            "invalid stage metadata or centered phase bound")
    if stage["mismatches"]:
        require(0 <= stage["first_mismatching_slot"] < DEGREE and
                stage.get("first_mismatching_got", 0) != stage.get("first_mismatching_want", 0),
                "missing or invalid first discrepancy")
    else:
        require("first_mismatching_slot" not in stage, "an exact stage reports a discrepancy")


def check_release(profiles, repetitions, expected_primes, exit_limbs):
    basis = profiles[0]["q"], profiles[0]["p"]
    q, p = basis
    require([lane["plaintext_prime"] for lane in profiles] == expected_primes, "unexpected plaintext basis")
    fmt_sizes = set()
    key_sizes = 0
    wraps = []
    first_failures = []
    for lane in profiles:
        require((lane["q"], lane["p"]) == basis and len(lane["key_draws"]) == repetitions and
                lane["relinearization_key_cap"] == len(q) - 1 and lane["prepared_diagonal_counts"] == [64, 64, 127] and
                lane["serialized_evaluation_bank_bytes"] > 0 and all(0 <= v < len(q) for v in lane["galois_key_caps"].values()),
                "a realized profile differs from the paired geometry")
        key_sizes += lane["serialized_evaluation_bank_bytes"]
        for expected_index, key in enumerate(lane["key_draws"]):
            require(key["index"] == expected_index and len(key["requests"]) == 1, "different key or request count")
            request = key["requests"][0]
            stage = request["stage_observations"]
            require(request["first_held_out_row"] == 0 and
                    tuple(s["stage"] for s in stage) == ("fresh_zero_level_zero", "fresh_input_level_zero", *RELEASE_ORDER),
                    "missing or reordered stage observations")
            for s in stage:
                check_stage(s, q, lane["plaintext_prime"])
            failures = [s["stage"] for s in stage[2:] if s["mismatches"]]
            require(failures and failures[0] == request["first_pipeline_residue_failure"] == "square" and
                    not request["whole_pipeline_exact"] and stage[-1]["level"] + 1 == exit_limbs,
                    "precision disposition does not match the archived first failure")
            first_failures.append(stage[5]["mismatches"])
            wraps.append(stage[0]["fresh_zero_wrapped_coefficients"])
            require((wraps[-1] > 0) == (stage[0]["mismatches"] > 0), "fresh-zero wrap and decode disagree")
            fmt_sizes.add((request["request_bytes"], request["unreduced_reply_bytes"]))
    require(len(fmt_sizes) == 1, "inconsistent native serialization across lanes")
    request_bytes, reply_bytes = fmt_sizes.pop()
    lanes = len(profiles)
    return {
        "q": q, "p": p, "qp_product": str(math.prod(q + p)),
        "plaintext_primes": expected_primes, "square_failures": first_failures, "fresh_zero_wraps": wraps,
        "evaluated_key_draws_per_lane": repetitions, "serialized_evaluation_bank_bytes_all_lanes": key_sizes,
        "request_bytes_all_lanes": lanes * request_bytes, "invalid_reply_bytes_all_lanes": lanes * reply_bytes,
        "native_wire_bytes_with_invalid_reply": lanes * (request_bytes + reply_bytes),
        "strict_coefficient_floor_by_exit_limbs": {
            limbs: lanes * (2 * DEGREE // 8) * sum(v.bit_length() for v in q + q[:limbs])
            for limbs in range(1, len(q) + 1)
        },
    }


def tensor_failure(profile, q, p, t):
    require((profile["q"], profile["p"], profile["plaintext_prime"]) == (q, p, t) and
            [arm["source"] for arm in profile["arms"]] == ["projected-gate", "fresh-gate-oracle"],
            "the tensor isolation differs from the wide-field profile")
    result = {}
    for arm, failed_power in zip(profile["arms"], ("square", "fourth"), strict=True):
        suffix = ("raw_tensor", "after_relinearization")
        if profile["profile"] == "four-rescales":
            suffix += ("after_rescale",)
        powers = ("square", "fourth") if failed_power == "fourth" else ("square",)
        stages = arm["stages"]
        names = ["input_gate"] + [f"{power}_{part}" for power in powers for part in suffix]
        require([s["stage"] for s in stages] == names, "unexpected square diagnostic order")
        for stage in stages:
            check_stage(stage, q, t)
            require(stage["degree"] == (2 if stage["stage"].endswith("raw_tensor") else 1),
                    "incorrect tensor degree in diagnostic")
        failures = [s for s in stages if s["mismatches"]]
        require(failures[0]["stage"] == f"{failed_power}_raw_tensor" and failures[0]["mismatches"] == DEGREE,
                "incorrect tensor failure location")
        result[arm["source"]] = {s["stage"]: s["mismatches"] for s in stages}
    return result


def three_primes_minimum(primes, width):
    order = 2 * DEGREE
    p = primes[-1] - order
    previous = []
    while len(previous) < 3:
        if is_prime(p):
            previous.append(p)
        p -= order
    require(previous[:2] == primes[-2::-1] and math.prod(previous) < width <= math.prod(primes),
            "the least-largest three-prime basis does not cover the same centered width")
    return {"three_prime_product": str(math.prod(primes)), "preceding_triple_product": str(math.prod(previous))}


def replay():
    fixture, fixture_receipt = read("batch-057-stories-ffn-wide-bgv-fixture.json")
    oracle, oracle_hash = read("batch-055-stories-ffn-exact-width.json")
    require(fixture["sources"]["batch_055_receipt_sha256"] == oracle_hash and fixture["held_out_fidelity"]["passes"],
            "the integer fixture does not match the archived approximation and range")
    expected = list(map(int, fixture["plaintext_primes"]))
    wide, wide_hash = load("057", fixture)
    square, square_hash = load("058", fixture)
    small, small_hash = load("059", fixture)
    require(len(wide["profiles"]) == len(square["profiles"]) == 4 and len(small["profiles"]) == 3,
            "incomplete profile catalog")
    standard = check_release(wide["profiles"][:2], 3, expected, 1)
    invariant = check_release(wide["profiles"][2:], 3, expected, 3)
    tensor = [tensor_failure(profile, lane["q"], lane["p"], lane["plaintext_prime"])
              for profile, lane in zip(square["profiles"], wide["profiles"], strict=True)]
    smaller_primes = [303198896129, 303198994433, 303199191041]
    smaller = check_release(small["profiles"], 1, smaller_primes, 3)
    require(small["exact_clear_crt_outputs"] == 2048 and not small["whole_encrypted_crt_exact"],
            "different three-field CRT result")
    width = int(oracle["arms"]["central_factorials"]["frozen_center_width_all"])
    smaller.update(three_primes_minimum(smaller_primes, width))
    ckks, ckks_hash = read("batch-056-stories-ffn-matched-blocked-comparison.json")
    fastest = ckks["arms"]["complex-step-real-blocked-eight"]
    ideal = oracle["matched_degree_eight_control"]["strict_bit_packed_coefficient_bytes"]
    capacity = {"native_wire_bytes": fastest["request_bytes"] + fastest["response_bytes"],
                "strict_coefficient_floor": ideal, "serialized_evaluation_bank_bytes": fastest["serialized_key_bank_bytes"]}
    return {"schema": "mollu/batches-057-059/bgv-replay/v1", "fixture_receipt_sha256": fixture_receipt,
            "wide_receipt_sha256": wide_hash, "square_receipt_sha256": square_hash, "smaller_receipt_sha256": small_hash,
            "ckks_receipt_sha256": ckks_hash, "ckks": capacity, "wide_standard": standard,
            "wide_scale_invariant": invariant, "isolated_tensor_slots_wrong": tensor, "smaller_scale_invariant": smaller,
            "eligible_timing": False}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, allow_nan=False))
