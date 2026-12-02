"""Replay exact resource and local correction bounds on the frozen BGV squares."""

from fractions import Fraction
from hashlib import sha256
from math import gcd, prod
import json
from pathlib import Path

from experiments.rns_joint import is_prime


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "benchmarks/batch-060-rebalanced-squares-m1max.json"
CKKS = ROOT / "benchmarks/batches-057-059-bgv-replay.json"
SOURCE_FILES = (
    "stories_ffn_rebalanced_bgv_test.go",
    "stories_ffn_smaller_bgv_test.go",
    "stories_ffn_wide_bgv_square_test.go",
    "stories_ffn_wide_bgv_test.go",
    "stories_ffn_field_jet_test.go",
)
LIMBS = (4503599627124737, 562949952847873, 562949952798721)
AUXILIARY = (1152921504606830593,)
FIELDS = (303198896129, 303198994433, 303199191041)
N = 8192


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def rounded(numerator, modulus):
    return (numerator + modulus // 2) // modulus


def check_quantizer_identity():
    checked = 0
    for q in range(3, 48, 2):
        for t in range(3, 24, 2):
            for coefficient in range(-5 * q, 5 * q + 1):
                coarse = rounded(coefficient, q)
                remainder = coefficient - q * coarse
                change = rounded(t * remainder, q)
                require(2 * abs(remainder) < q and 2 * abs(change) < t,
                        "centered division exceeded its strict bound")
                require(t * coarse + change == rounded(t * coefficient, q),
                        "the alternate rounding order differs from the exact correction")
                checked += 1
    return checked


def check_arm(arm, t, q, scale):
    expected = ["input_gate", "square_raw_tensor", "square_after_relinearization",
                "fourth_raw_tensor", "fourth_after_relinearization"]
    stages = arm["stages"]
    require([stage["stage"] for stage in stages] == expected, "unrecognized stage sequence")
    for stage, degree in zip(stages, (1, 2, 1, 2, 1), strict=True):
        require(stage["degree"] == degree and stage["checked_slots"] == N and
                stage["level"] == 2 and stage["scale_mod_t"] == scale and 0 < scale < t and
                0 <= 2 * int(stage["max_centered_phase_difference"]) < q,
                "unexpected stage shape or non-centered residual")
    mismatches = [stage["mismatches"] for stage in stages]
    target = [0, 0, 0, N, N] if arm["source"] == "projected-gate" else [0] * len(stages)
    require(mismatches == target, "archived square outcome changed")
    return mismatches


def replay():
    raw = RECEIPT.read_bytes()
    run = json.loads(raw)
    source = b"".join((ROOT / "experiments/quantized" / name).read_bytes() for name in SOURCE_FILES)
    require(run["schema"] == "mollu/batch-060/rebalanced-bgv-squares/v1" and
            run["source_sha256"] == sha256(source).hexdigest() and
            len(bytes.fromhex(run["executable_sha256"])) == 32 and
            run["fixture_sha256"] == "35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f" and
            (run["goos"], run["goarch"], run["gomaxprocs"], run["lattigo_version"]) == ("darwin", "arm64", 2, "v6.2.0"),
            "source, fixture or runtime identity changed")
    require(run["ring_degree"] == N and run["queries_per_request"] == 32 and run["first_held_out_row"] == 0 and
            tuple(run["q"]) == LIMBS and tuple(run["p"]) == AUXILIARY and
            not run["projected_two_square_gate"] and not run["admissible_one_limb_release"] and
            run["full_application_followup"] is None, "unexpected run shape or release")
    moduli = LIMBS + AUXILIARY + FIELDS
    require(len(set(moduli)) == len(moduli) and all(q % (2 * N) == 1 and is_prime(q) for q in moduli),
            "nonprime or incompatible RNS basis")
    q0, q1, q2 = LIMBS
    q = prod(LIMBS)
    qp = q * prod(AUXILIARY)
    require(qp < 2**214, "ordinary-LWE screening budget exceeded")
    wire = len(FIELDS) * N * 2 * (sum(limb.bit_length() for limb in LIMBS) + q0.bit_length()) // 8
    ckks = json.loads(CKKS.read_bytes())["ckks"]["strict_coefficient_floor"]
    require(wire == run["modeled_tight_wire_bytes"] and wire < ckks, "wire geometry changed")

    terminal = Fraction(q - max(FIELDS) * (1 + N) * (q1 * q2 - 1), 2 * q)
    require(terminal > Fraction(22420, 100000), "the advertised two-drop threshold does not fit")
    integer_max = (terminal.numerator * q - 1) // terminal.denominator
    capacity = []
    require(tuple(lane["plaintext_prime"] for lane in run["fields"]) == FIELDS,
            "unexpected plaintext field set")
    for lane in run["fields"]:
        t = lane["plaintext_prime"]
        scale = -q % t
        require(gcd(q, t) == 1 and lane["retained_scale_mod_t"] == scale and
                lane["projection_rotation_keys"] > 0, "field scale or key geometry changed")
        projected, oracle = lane["arms"]
        require((projected["source"], oracle["source"]) == ("projected-gate", "fresh-gate-oracle"),
                "unexpected choice of input origins")
        d = int(projected["stages"][3]["max_centered_phase_difference"])
        correction = ((t - 1) // 2) * (1 + N + N**2)
        strict_gap = 2 * t * d - q - 2 * t * (correction + 1)
        require(strict_gap > 0, "rounding order might repair the measured raw tensor")
        capacity.append({"plaintext_prime": t,
                         "projected_mismatches": check_arm(projected, t, q, scale),
                         "oracle_mismatches": check_arm(oracle, t, q, scale),
                         "raw_fourth_residual_max": str(d),
                         "absolute_phase_correction_cap": str(correction),
                         "scaled_strict_repair_gap": str(strict_gap)})
    return {"schema": "mollu/batches-060-063/rebalanced-bgv-replay/v1",
            "batch_060_sha256": sha256(raw).hexdigest(), "modulus_product": str(q), "qp_product": str(qp),
            "wire_bits_per_lane_coefficient": sum(limb.bit_length() for limb in LIMBS) + q0.bit_length(),
            "modeled_tight_wire_bytes": wire, "ckks_tight_coefficient_floor": ckks,
            "strict_two_drop_ratio": str(terminal), "max_integer_phase_for_two_drops": str(integer_max),
            "signed_quantizer_checks": check_quantizer_identity(), "fields": capacity}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, allow_nan=False))
