"""Analyze the realized scalar EvalMod profile and gate precision requests.

The polynomial enclosure covers ideal real arithmetic with the exported binary
constants. CKKS operation noise and the joint wrap/stage failure law are separate
premises. The operational certified catalog stays empty.
"""

import argparse
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import json
from math import factorial
from pathlib import Path

from experiments.execution_provenance import digest_json, is_digest, sha256, strict_json


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "benchmarks/batch-021-realized-profile.json"
AMD64_MANIFEST_PATH = ROOT / "benchmarks/batch-021-realized-profile-linux-amd64.json"
ARCHIVE_PATH = ROOT / "benchmarks/batch-021-certified-precision.json"
AUDIT_BASELINE = "32726dc24c1d9084375489f883c11f2131a2688b"
SCHEMA = "mollu-ckks-precision-profile/v1"
PROFILE_ID = "batch-021-logn11-ratio8"
# The reviewed Go-path profile digest is an independent input to admission.
PROFILE_DIGEST = "9a0a4a665a71e930fef8e00a46efe42dbc50a187dd8ac53d406e6ec4308565d9"
PINNED_PROFILE_DIGESTS = {
    MANIFEST_PATH: PROFILE_DIGEST,
    AMD64_MANIFEST_PATH: "c933043e936ca93d741681c904680eb46929d1d0a9a5259c9ceca93dd0519095",
}
PROFILE_SOURCES = frozenset({"certified_precision_test.go", "certified_precision_profile_test.go", "go.mod", "go.sum"})
UNITS_PER_COORDINATE = 10**12
FIXED_BITS = 160
FIXED_UNIT = 1 << FIXED_BITS
GRID_CELLS = 128
TAIL_BUDGET = Fraction(1, 1 << 40)
REAL_DOMAIN = "ideal real wrapped coefficients"
COMPLEX_DOMAIN = "complex CKKS slots"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    """Read canonical, exact RatString values from the backend."""
    require(isinstance(value, str), "expected an exact rational string")
    number = Fraction(value)
    require(str(number) == value, "noncanonical rational")
    return number


def ceil(value):
    return -(-value.numerator // value.denominator)


def round_positive(value):
    return (value + Fraction(1, 2)) // 1


def profile_digest(document, expected_digest):
    require(document["schema"] == SCHEMA, "unsupported precision manifest schema")
    require(document["source_revision"] == AUDIT_BASELINE, "unexpected profile audit baseline")
    digest = digest_json(document["body"])
    require(document["body_sha256"] == digest, "precision manifest content hash mismatch")
    require(digest == expected_digest, "stale or unreviewed precision manifest")
    return digest


def check_profile_sources(document):
    sources = document["source_files_sha256"]
    require(set(sources) == PROFILE_SOURCES, "incomplete precision manifest source inventory")
    for name, digest in sources.items():
        source = ROOT / "experiments/ckks" / name
        require(is_digest(digest) and sha256(source.read_bytes()) == digest,
                f"stale precision profile source {name}")


def check_profile(body):
    """Cross-check the level-zero CosDiscrete convention of this experiment."""
    require(body["backend"] == "lattigo/v6.2.0" and body["profile_id"] == PROFILE_ID,
            "incompatible precision backend profile")
    log_n, log_slots = body["log_n"], body["log_slots"]
    require(type(log_n) is int and type(log_slots) is int and 0 <= log_slots < log_n <= 16,
            "incompatible ring and slots")
    require(body["input_level"] == 0, "unsupported input level")
    for prefix in ("residual", "bootstrap"):
        moduli = body[f"{prefix}_q"] + body[f"{prefix}_p"]
        require(body[f"{prefix}_q"] and body[f"{prefix}_p"] and
                all(type(p) is int and p > 2 and p % (2 << log_n) == 1 for p in moduli)
                and len(set(moduli)) == len(moduli), f"incompatible {prefix} RNS basis")
    residual = body["residual_q"]
    require(body["bootstrap_q"][:len(residual)] == residual, "incorrect residual Q prefix")

    evm = body["evalmod"]
    require(type(evm["log_message_ratio"]) is int and evm["log_message_ratio"] == 8,
            "unexpected LogMessageRatio")
    require(evm["basis"] == "chebyshev" and evm["inverse_degree"] == 0,
            "unsupported EvalMod circuit")
    ratio = 1 << evm["log_message_ratio"]
    k_bound = evm["k"]
    double_angle = evm["double_angle"]
    require(type(k_bound) is int and 1 <= k_bound <= 32 and
            type(double_angle) is int and 0 <= double_angle <= 6, "unsupported scalar shape")
    require(list(map(rational, evm["interval"])) ==
            [-Fraction(k_bound, 1 << double_angle), Fraction(k_bound, 1 << double_angle)],
            "incorrect Chebyshev interval")
    offset = rational(evm["chebyshev_offset"])
    require(offset == -Fraction(1, 4 * k_bound), "incorrect EvalMod argument offset")
    coefficients = tuple(map(rational, evm["coefficients_real"]))
    imag = tuple(map(rational, evm["coefficients_imag"]))
    require(2 * (k_bound - 1) <= len(coefficients) - 1 == evm["executed_degree"] <= evm["declared_degree"] <= 64
            and len(imag) == len(coefficients) and not any(imag) and not any(coefficients[1::2]),
            "unsupported executed coefficient structure")

    q0 = residual[0]
    input_scale = rational(body["input_scale"])
    scaled = rational(body["scale_down_scale"])
    raise_scale = rational(body["mod_raise_scale"])
    mod1_scale = rational(evm["input_scale_for_mod1"])
    output_scale = rational(body["output_scale"])
    require(min(input_scale, scaled, raise_scale, mod1_scale, output_scale) > 0,
            "nonpositive realized scale")
    require(rational(body["input_q0_over_scale"]) == q0 / input_scale,
            "incorrect pre-ScaleDown modulus-to-scale ratio")
    require(scaled == input_scale * round_positive(Fraction(q0, ratio) / input_scale),
            "ScaleDown scale differs from the explicit message ratio")
    scalar = body["mod_raise_scalar"]
    require(type(scalar) is int and scalar > 0 and
            scalar == max(1, round_positive(mod1_scale / (ratio * scaled))),
            "incorrect ModRaise scale multiplier")
    require(raise_scale == max(scaled, mod1_scale / ratio), "incorrect ModRaise scale")
    require(0 <= body["output_level"] < len(residual), "invalid residual output level")

    # A pinned binary64 constant is read as the exact rational it represents.
    # These checks establish relationships between the constants, not accuracy
    # of the arithmetic which implements the CKKS stages.
    q_diff, q_div = rational(evm["q_diff"]), rational(evm["q_div"])
    q_rounded = int(float(q0))
    log2_floor = q_rounded.bit_length() - 1
    nearest_q = 1 << (log2_floor + (q_rounded**2 >= 1 << (2 * log2_floor + 1)))
    require(q_diff == Fraction(q_rounded, nearest_q)
            and q_div == min(1, mod1_scale / nearest_q), "incorrect QDiff or qDiv")
    cts_multiplier = rational(body["cts_multiplier"])
    stc_multiplier = rational(body["stc_multiplier"])
    require(cts_multiplier == Fraction(float(q_div) / (k_bound * float(q_diff))),
            "incorrect CtS normalization multiplier")
    require(stc_multiplier == output_scale * ratio / mod1_scale, "incorrect StC restoration multiplier")
    stages = body["stages"]
    dft = body["dft"]
    cts_level = dft["cts"]["level_q"] - len(dft["cts"]["factorization_levels"])
    eval_level = cts_level - evm["executed_degree"].bit_length() - double_angle
    stc_level = dft["stc"]["level_q"] - len(dft["stc"]["factorization_levels"])
    require(dft["cts"]["level_q"] == len(body["bootstrap_q"]) - 1 and dft["stc"]["level_q"] == eval_level
            and stc_level == body["output_level"] and body["repacked_decode_log_slots"] == log_slots + 1
            and rational(dft["cts"]["scaling"]) == cts_multiplier
            and rational(dft["stc"]["scaling"]) == stc_multiplier, "incorrect DFT or EvalMod stage parameters")
    for stage, level, scale in (
        ("scale_down", 0, scaled), ("mod_raise", len(body["bootstrap_q"]) - 1, raise_scale),
        ("coeffs_to_slots", cts_level, rational(body["cts_scale"])), ("eval_mod", eval_level, output_scale),
        ("slots_to_coeffs", stc_level, output_scale), ("bootstrap", body["output_level"], output_scale),
    ):
        require(stages[stage] == {"level": level, "log_slots": log_slots, "scale": str(scale)},
                f"incorrect observed {stage} stage contract")

    contract = body["input_contract"]
    require(contract["coordinate_system"] == COMPLEX_DOMAIN, "unexpected input coordinate system")
    slot_max = rational(contract["max_complex_slot_magnitude"])
    coefficient_max = rational(contract["ideal_coefficient_magnitude_bound"])
    require(slot_max > 0 and coefficient_max >= slot_max, "unsupported ideal input domain")
    message_factor = rational(body["coefficient_message_factor"])
    wrap_factor = rational(body["coefficient_wrap_factor"])
    lift = scalar * k_bound * cts_multiplier / mod1_scale
    require(message_factor == scaled * lift and wrap_factor == q0 * lift,
            "incorrect normalized coefficient factors")
    rho = coefficient_max * abs(message_factor) + k_bound * abs(wrap_factor - 1)
    require(0 < rho < Fraction(1, 2), "input is outside the declared analytic wrap domain")

    constants = tuple(map(rational, evm["double_angle_constants"]))
    require(len(constants) == double_angle, "incorrect double-angle constant count")
    last = rational(evm["sqrt_2pi"])
    require(last > 0, "nonpositive double-angle root")
    for constant in constants:
        require(constant == Fraction(float(last) * float(last)), "changed double-angle recurrence")
        last = constant
    return rho, coefficients, constants, k_bound, offset, q_diff


def load_manifest(path=MANIFEST_PATH, expected_digest=None):
    pinned = PINNED_PROFILE_DIGESTS.get(path.resolve())
    if expected_digest is None:
        expected_digest = pinned or PROFILE_DIGEST
    require(is_digest(expected_digest), "invalid expected precision profile digest")
    require(pinned is None or expected_digest == pinned,
            "the reviewed precision manifest requires its pinned digest")
    raw = path.read_bytes()
    document = strict_json(raw)
    digest = profile_digest(document, expected_digest)
    check_profile_sources(document)
    check_profile(document["body"])
    return document, {"body_sha256": digest, "file_sha256": sha256(raw),
                      "source_revision": document["source_revision"], "schema": document["schema"],
                      "source_files_sha256": document["source_files_sha256"]}


# Fixed-point intervals. Pair entries are integer multiples of 2^-FIXED_BITS,
# and every inexact result rounds its endpoints in the outward directions.
def interval(value):
    scaled = Fraction(value) * FIXED_UNIT
    return scaled // 1, ceil(scaled)


def add(left, right):
    return left[0] + right[0], left[1] + right[1]


def neg(arg):
    return -arg[1], -arg[0]


def sub(left, right):
    return add(left, neg(right))


def mul(left, right):
    ends = [a * b for a in left for b in right]
    return min(ends) // FIXED_UNIT, -(-max(ends) // FIXED_UNIT)


def div_int(arg, denominator):
    return arg[0] // denominator, -(-arg[1] // denominator)


def magnitude(arg):
    return Fraction(max(abs(arg[0]), abs(arg[1])), FIXED_UNIT)


def min_magnitude(arg):
    return Fraction(max(0, arg[0], -arg[1]), FIXED_UNIT)


def round_up(value):
    return Fraction(interval(value)[1], FIXED_UNIT)


@lru_cache(maxsize=1)
def pi_enclosure():
    def atan_inverse(q):
        partial = sum((Fraction((-1)**j, (2*j+1) * q**(2*j+1)) for j in range(40)), Fraction(0))
        next_term = Fraction(1, 81 * q**81)
        return partial, partial + next_term

    lo5, hi5 = atan_inverse(5)
    lo239, hi239 = atan_inverse(239)
    # Machin's formula and alternating-series remainder.
    return 16 * lo5 - 4 * hi239, 16 * hi5 - 4 * lo239


def chebyshev(coefficients, x):
    previous, current = interval(1), x
    total = coefficients[0]
    doubled = add(x, x)
    for coefficient in coefficients[1:]:
        total = add(total, mul(coefficient, current))
        previous, current = current, sub(mul(doubled, current), previous)
    return total


def chebyshev_derivative(coefficients):
    derivative = [Fraction(0)] * (len(coefficients) - 1)
    # T_n'(x)=n U_(n-1)(x); U_j is twice the sum of matching positive
    # Chebyshev indices plus one copy of T_0 for even j.
    for index, value in enumerate(coefficients[1:], 1):
        for term in range(index - 1, -1, -2):
            derivative[term] += index * value * (2 if term else 1)
    return derivative


def derivative_bounds(coefficients, arg_max, k_bound):
    farthest = max(Fraction(1), arg_max)
    previous, current = Fraction(1), farthest
    sup_t = [previous]
    for _ in coefficients[1:]:
        sup_t.append(current)
        previous, current = current, 2 * farthest * current - previous

    def bound(derived, order):
        weighted = sum((c * t for c, t in zip(map(abs, derived), sup_t)), Fraction(0))
        return round_up(weighted / k_bound**order)

    first = chebyshev_derivative(coefficients)
    return bound(first, 1), bound(chebyshev_derivative(first), 2)


def sine_target(m, tau, inv_tau, remainder):
    """Outward interval for sin(2 pi m)/(2 pi) from 18 Taylor terms."""
    angle = mul(tau, interval(m))
    even = mul(angle, angle)
    term = total = angle
    for k in range(1, 18):
        term = neg(div_int(mul(term, even), (2*k) * (2*k+1)))
        total = add(total, term)
    return mul(add(total, (-remainder, remainder)), inv_tau)


def enclose_backend_polynomial(body):
    """Bound the ideal scalar recurrence on the union of wrapped intervals."""
    rho, coefficients, constants, k_bound, offset, q_diff = check_profile(body)
    step = 2 * rho / GRID_CELLS
    pi_lo, pi_hi = pi_enclosure()
    tau = interval(2 * pi_lo)[0], interval(2 * pi_hi)[1]
    inv_tau = interval(1 / (2 * pi_hi))[0], interval(1 / (2 * pi_lo))[1]
    # Include the zero even-degree term before applying Taylor's theorem.
    remainder = interval((2 * pi_hi * rho)**37 / factorial(37))[1]
    inverse_q_diff = interval(1 / q_diff)
    fixed_coefficients = tuple(map(interval, coefficients))
    fixed_constants = tuple(map(interval, constants))

    grid_max = Fraction(0)
    witness_lower = Fraction(0)
    witness_wrap = None
    witness_m = None
    grid_levels = [Fraction(0)] * (len(constants) + 1)
    offsets = tuple(-rho + i * step for i in range(GRID_CELLS + 1))
    targets = tuple(sine_target(m, tau, inv_tau, remainder) for m in offsets)
    for wrap in range(-k_bound, k_bound + 1):
        for m, target in zip(offsets, targets, strict=True):
            arg = interval((wrap + m) / k_bound + offset)
            y = chebyshev(fixed_coefficients, arg)
            grid_levels[0] = max(grid_levels[0], magnitude(y))
            for index, constant in enumerate(fixed_constants, 1):
                square = mul(y, y)
                y = sub(add(square, square), constant)
                grid_levels[index] = max(grid_levels[index], magnitude(y))
            residual = sub(mul(y, inverse_q_diff), target)
            grid_max = max(grid_max, magnitude(residual))
            lower = min_magnitude(residual)
            if lower > witness_lower:
                witness_lower, witness_wrap, witness_m = lower, wrap, m

    # The outside-[-1,1] part of the Chebyshev input uses T_j(arg_max)
    # growth bounds. Between nodes, max-grid + (step/2)*sup|y'| bounds y.
    arg_max = (k_bound + rho) / k_bound + abs(offset)
    d1, d2 = derivative_bounds(coefficients, arg_max, k_bound)
    composition_derivatives = []
    for index, grid_level in enumerate(grid_levels):
        amp = round_up(grid_level + step * d1 / 2)
        composition_derivatives.append({"amplitude_upper": str(amp), "d1_upper": str(d1), "d2_upper": str(d2)})
        if index < len(constants):
            d1, d2 = round_up(4 * amp * d1), round_up(4 * (amp * d2 + d1**2))
    residual_d2 = round_up(d2 / q_diff + 2 * pi_hi)
    cushion = round_up(step**2 * residual_d2 / 8)
    polynomial_error = grid_max + cushion
    truncation = round_up(2 * pi_hi**2 * rho**3 / 3)
    return {
        "coordinates": REAL_DOMAIN,
        "scope": "ideal real scalar; exact exported coefficients and constants; conditioned on the wrap domain",
        "wrap_indices_inclusive": [-k_bound, k_bound],
        "rho_rational": str(rho),
        "cells_per_wrap_interval": GRID_CELLS,
        "fixed_point_bits": FIXED_BITS,
        "grid_residual_upper_rational": str(grid_max),
        "grid_residual_witness": {"wrap": witness_wrap, "fractional_coordinate": str(witness_m),
                                  "lower_rational": str(witness_lower)},
        "composition_derivatives": composition_derivatives,
        "residual_d2_upper_rational": str(residual_d2),
        "interpolation_cushion_upper_rational": str(cushion),
        "polynomial_vs_sine_upper_rational": str(polynomial_error),
        "polynomial_vs_sine_upper_units": ceil(polynomial_error * UNITS_PER_COORDINATE),
        "sine_truncation_upper_rational": str(truncation),
        "ideal_vs_fractional_coordinate_upper_units": ceil((polynomial_error + truncation) * UNITS_PER_COORDINATE),
    }


@dataclass(frozen=True)
class Mode:
    name: str
    ring: str
    log_n: int
    log_slots: int
    coordinate_system: str
    max_input_magnitude: Fraction
    output_level: int
    output_scale: Fraction
    error_units: int | None
    failure_probability_upper: Fraction | None
    failure_scope: str
    evidence_class: str
    mode_cost: int


@dataclass(frozen=True)
class Request:
    name: str
    ring: str
    log_n: int
    log_slots: int
    coordinate_system: str
    max_input_magnitude: Fraction
    minimum_output_level: int
    output_scale: Fraction
    error_budget_units: int
    failure_budget: Fraction
    failure_scope: str
    evidence_class: str


def rejection_reasons(request, mode):
    reasons = []
    if (mode.ring, mode.log_n, mode.log_slots) != (request.ring, request.log_n, request.log_slots):
        reasons.append("geometry")
    if (mode.coordinate_system != request.coordinate_system
            or not 0 <= request.max_input_magnitude <= mode.max_input_magnitude):
        reasons.append("input_domain")
    if mode.output_level < request.minimum_output_level or mode.output_scale != request.output_scale:
        reasons.append("output_contract")
    if mode.error_units is None or not 0 <= mode.error_units <= request.error_budget_units:
        reasons.append("error_bound")
    if (mode.failure_scope != request.failure_scope or mode.failure_probability_upper is None
            or not 0 <= mode.failure_probability_upper <= request.failure_budget <= 1):
        reasons.append("failure_budget")
    if mode.evidence_class != request.evidence_class:
        reasons.append("evidence_class")
    if type(mode.mode_cost) is not int or mode.mode_cost < 0:
        reasons.append("cost_model")
    return reasons


def gated_case(request, modes):
    admitted = []
    rejected = {}
    for mode in modes:
        reasons = rejection_reasons(request, mode)
        if reasons:
            rejected[mode.name] = reasons
        else:
            admitted.append({"name": mode.name, "errorUnits": mode.error_units,
                             "level": mode.output_level, "medianNs": mode.mode_cost})
    return {
        "name": request.name,
        "errorBudget": request.error_budget_units,
        "minLevel": request.minimum_output_level,
        "modes": admitted,
    }, rejected


def expected_selection(cases):
    result = []
    for case in cases:
        feasible = [
            mode for mode in case["modes"]
            if mode["level"] >= case["minLevel"] and mode["errorUnits"] <= case["errorBudget"]
        ]
        chosen = min(feasible, key=lambda mode: mode["medianNs"], default=None)
        result.append({"case": case["name"], "selected": chosen["name"] if chosen else None})
    return result


def build_certified_catalog(manifest_path=MANIFEST_PATH, expected_digest=None):
    document, identity = load_manifest(manifest_path, expected_digest)
    body = document["body"]
    exact_audit = enclose_backend_polynomial(body)
    archived_bytes = ARCHIVE_PATH.read_bytes()
    archived = strict_json(archived_bytes)
    old_mode = archived["conditional_modes"][0]
    old_tail = Fraction(str(old_mode["tail_assumptions"]["total_failure_prob_union_bound"]))
    old_params = old_mode["parameters"]
    old_catalog = old_mode["catalog_mode"]
    # These archived numbers are declarations in a surrogate model. A
    # permissive replay of them does not admit a backend precision mode.
    archived_scope = "archived single modeled refresh; wrap plus 19 assumed per-level events"
    legacy = Mode(old_mode["name"], "standard", old_params["log_n"], old_params["log_slots"],
                  "archived model slot units", Fraction(str(old_params["max_msg_amp"])),
                  old_catalog["level"], Fraction(1 << old_params["log_msg_scale"]),
                  old_catalog["errorUnits"], old_tail, archived_scope,
                  "archived_diagnostic", old_catalog["medianNs"])
    realized = Mode(body["profile_id"], "standard", body["log_n"], body["log_slots"], COMPLEX_DOMAIN,
                    rational(body["input_contract"]["max_complex_slot_magnitude"]), body["output_level"],
                    rational(body["output_scale"]), None, None, "unestablished",
                    "conditional_scalar_enclosure", 0)
    strict = Request("realized/strict-per-refresh", "standard", body["log_n"], body["log_slots"],
                     COMPLEX_DOMAIN, Fraction(1), 2, rational(body["output_scale"]),
                     200_000_000, TAIL_BUDGET, "whole single backend refresh", "certified")
    archived_strict = Request("archive/diagnostic-tail-rejection", legacy.ring, legacy.log_n, legacy.log_slots,
                              legacy.coordinate_system, legacy.max_input_magnitude, 2, legacy.output_scale,
                              200_000_000, TAIL_BUDGET, archived_scope, "archived_diagnostic")
    archived_relaxed = Request("archive/relaxed-diagnostic-only", legacy.ring, legacy.log_n, legacy.log_slots,
                               legacy.coordinate_system, legacy.max_input_magnitude, 2, legacy.output_scale,
                               200_000_000, Fraction(1, 100), archived_scope, "archived_diagnostic")
    requests = [(strict, [realized, legacy]), (archived_strict, [legacy]), (archived_relaxed, [legacy])]
    cases = []
    rejections = {}
    for request, modes in requests:
        case, rejected = gated_case(request, modes)
        cases.append(case)
        rejections[request.name] = rejected
    return {
        "schema": "mollu-evalmod-audit/v1",
        "profile_identity": identity,
        "numerics": {"arithmetic": "Python standard-library exact rationals and outward dyadic intervals",
                     "external_numerical_library": None},
        "units_per_coordinate": UNITS_PER_COORDINATE,
        "realized_log_message_ratio": body["evalmod"]["log_message_ratio"],
        "scalar_polynomial_enclosure": exact_audit,
        "archived_diagnostic": {
            "sha256": sha256(archived_bytes),
            "original_model_rho": str(Fraction(str(old_params["rho"]))),
            "original_tail_value_rational": str(old_tail),
            "failure_scope": archived_scope,
            "fails_2e_neg40": old_tail > TAIL_BUDGET,
            "assumptions": "conditional wrap summands plus 19 unverified per-level event bounds",
            "status": "unsupported as a bound for the realized pipeline",
        },
        "unresolved": ["coefficient/noise support of the realized wrap domain",
                       "joint wrap and CKKS stage failure probability",
                       "uniform complex CKKS output error including operator/rounding errors"],
        "certified_backend_modes": [],
        "admission_rejections": rejections,
        "lean_replay_cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST_PATH)
    parser.add_argument("--expect-profile-digest",
                        help="independent SHA-256 for a fresh Go export at a separate path")
    parser.add_argument("--lean-input", action="store_true", help="emit gated cases for experiments/PrecisionReplay.lean")
    parser.add_argument("--lean", type=Path, help="verify PrecisionReplay.lean output against admitted modes")
    args = parser.parse_args()
    data = build_certified_catalog(args.manifest, args.expect_profile_digest)
    if args.lean_input:
        print(json.dumps(data["lean_replay_cases"], indent=2))
        return
    if args.lean is not None:
        actual = json.loads(args.lean.read_text(encoding="utf-8"))
        expected = expected_selection(data["lean_replay_cases"])
        if actual != expected:
            raise SystemExit(f"Precision Lean replay mismatch: {actual} != {expected}")
        data["lean_verified_selections"] = actual
    print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
