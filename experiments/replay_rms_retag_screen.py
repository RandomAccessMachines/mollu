"""Check the B175 retag arithmetic and exact rejected scalar witness."""

from fractions import Fraction
import json

from experiments.replay_rms_refresh_continuation import BENCH, ROOT, Q0, QHAT, SCALE, digest, priced, require
from experiments.replay_shared_rms import rms_source_path


def at_integer(carry, coefficients, base):
    x = (carry - Fraction(1, 4)) / 18
    previous, current = Fraction(1), x
    value = coefficients[0]
    for coefficient in coefficients[1:]:
        value += coefficient * current
        previous, current = current, 2 * x * current - previous
    for _ in range(2):
        base *= base
        value = 2 * value * value - base
    return value


def main():
    path = BENCH / "batch-175-rms-retag-screen.json"
    native = json.loads(path.read_bytes(), parse_constant=lambda word: require(False, word))
    require(native["fixture_sha256"] == digest(BENCH / "batch-170-residual-rms-fixture.json")
            and native["protocol_sha256"] == digest(ROOT / "research/batches/175-retag-rms-screen.md")
            and not native["passed"], "frozen scope and outcome")
    for name, sha in native["source_sha256"].items():
        require(digest(rms_source_path(name)) == sha, f"changed source {name}")

    tag, evaluation = 1 << native["retag_log_scale"], 1 << native["log_evalmod_scale"]
    ratio = 1 << native["log_message_ratio"]
    factor = (Q0+ratio*tag//2)//(ratio*tag)
    multiplier = evaluation//(ratio*tag)
    require(factor == native["integer_scale_down"] == 1 and multiplier == native["integer_mod_up_scale"] == 128
            and multiplier*ratio*tag == evaluation and ratio*tag == QHAT, "retag scale-down and raise")
    require(SCALE/tag == 64 and Fraction(ratio*SCALE, QHAT)*Fraction(native["stc_public_factor"]) == 1
            and native["cts_public_factor"] == 1
            and native["retag_ciphertext_coefficients_equal"] and native["retag_decode_max_error_against_64x"] == 0,
            "unit restoration and bit identity of coefficients")
    for name in ("warmup", "packet"):
        local = native[name]
        require(local["conditional_principal_radius"] < Fraction(1, ratio)
                and local["ideal_sine_conditional_slot_error_estimate"] < 5e-4
                and local["endpoint_summed_slot_error_estimate"] > 5e-4 and not local["passes"], "finite screen criterion")

    require(native["warmup"]["cos_exact_dyadic"] == native["packet"]["cos_exact_dyadic"], "one frozen polynomial")
    coefficients = tuple(map(Fraction, native["packet"]["cos_exact_dyadic"]))
    base = Fraction(native["sqrt_two_pi"])
    residuals = {k: at_integer(k, coefficients, base) for k in range(-17, 18)}
    require(max(residuals, key=lambda k: abs(residuals[k])) == -17
            and abs(residuals[-17]) > Fraction(5, 100000)
            and abs(residuals[-16]) > Fraction(1, 10000000), "exact fixed-polynomial zero-residue witnesses")

    # The native pre-return centered body allows -(q+1)/2 at
    # its special midpoint. The mask and the canonical remainder
    # each use size at most (q-1)/2.
    bound = (Q0+1)//2 + (32+1)*((Q0-1)//2)
    require(bound == 17*Q0-16 and bound//Q0 == 16, "pre-return carry bound")
    print(json.dumps({"schema": "mollu/batch-175/rms-retag-replay/v1", "accepted_for_native": False,
        "screen_sha256": digest(path), "retag_phase_identity": True,
        "price": [priced(p) for p in native["modeled_prices"]],
        "zero_residue_scalar": {k: float(residuals[k]) for k in (-17, -16, 0, 16, 17)},
        "max_pre_return_carry": bound//Q0}, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
