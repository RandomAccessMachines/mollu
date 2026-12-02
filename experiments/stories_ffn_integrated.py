"""Fit and replay the separated and complex-step Stories260K FFN."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import platform

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments import capture_stories_ffn as capture
from experiments import stories_ffn_screen as screen


PROMPTS = capture.ROOT / "research/fixtures/stories260k-ffn-051-prompts.json"
PROMPTS_HASH = "57392865a69390b958073dc58e3ea3373534eb3b2efd155dd319da80e2df8e5c"
GATE_SCALE = 5
UP_BOUND = 8
DEGREES = (4, 6, 8, 10, 12)
RESERVE = (0.04, 0.12)
STEP_DRIFT = (0.006, 0.02)
POLICIES = ("unweighted", "relative", "reweighted")
NCAL = capture.SPLITS.count("calibration") * capture.POSITIONS


def metrics(estimate, reference, limits, compare=None):
    residual = estimate - (reference if compare is None else compare)
    row_error = np.linalg.norm(residual, axis=1) / np.maximum(
        np.linalg.norm(reference, axis=1), 2**-20)
    aggregate = float(np.linalg.norm(residual) / np.linalg.norm(reference))
    worst = float(np.max(row_error))
    if not math.isfinite(aggregate) or not math.isfinite(worst):
        raise ValueError("nonfinite FFN error")
    return {"aggregate": aggregate, "worst_row": worst, "worst_row_index": int(np.argmax(row_error)),
            "passes": aggregate <= limits[0] and worst <= limits[1]}


def score_ratio(result, limits):
    return max(result["aggregate"] / limits[0], result["worst_row"] / limits[1])


def solve(features, base, expected, weights):
    weighted = features * weights[:, None, None]
    response = ((expected - base) * weights[:, None]).ravel()
    coeff, _, rank, _ = np.linalg.lstsq(weighted.reshape(-1, features.shape[-1]),
                                        response, rcond=None)
    if rank != features.shape[-1]:
        raise ValueError("rank-deficient calibration projection")
    return coeff, base + np.sum(features * coeff, axis=2)


def fit_calibration(t, u, down, expected):
    base = (u * ((GATE_SCALE / 2) * t)) @ down.T
    features = np.stack([(u * cheb.chebval(t, [0] * k + [1])) @ down.T
                         for k in range(0, max(DEGREES) + 1, 2)], axis=2)
    relative = 1 / np.maximum(np.linalg.norm(expected, axis=1), 2**-20)
    results, passing = [], []
    for degree in DEGREES:
        start = len(results)
        x = features[:, :, :degree // 2 + 1]
        for policy in POLICIES:
            weight = np.ones(t.shape[0]) if policy == "unweighted" else relative
            c, predicted = solve(x, base, expected, weight)
            if policy == "reweighted":
                importance = np.ones(t.shape[0])
                for _ in range(12):
                    row_error = np.linalg.norm(predicted - expected, axis=1) * relative
                    importance *= np.sqrt(np.maximum(row_error, 2**-20))
                    importance = np.maximum(importance / np.max(importance), 2**-20)
                    c, predicted = solve(x, base, expected, relative * np.sqrt(importance))
            coefficients = np.zeros(degree + 1)
            coefficients[1] = GATE_SCALE / 2
            coefficients[::2] = c
            results.append({"degree": degree, "policy": policy,
                            "calibration": metrics(predicted, expected, RESERVE),
                            "chebyshev": coefficients.tolist()})
        passing.extend(result for result in results[start:] if result["calibration"]["passes"])
    if not passing:
        return None, results
    chosen = min(passing, key=lambda record: (
        record["degree"], score_ratio(record["calibration"], RESERVE),
        POLICIES.index(record["policy"])))
    return chosen, results


def export_integral(coefficients):
    primitive = cheb.chebint(coefficients)
    if (np.max(np.abs(cheb.chebder(primitive) - coefficients)) > 2e-14
            or abs(cheb.chebval(0.0, primitive)) > 2e-14):
        raise ValueError("exported antiderivative differs from its contract")
    return primitive.tolist()


def polynomial_output(t, u, down, coefficients):
    return (u * cheb.chebval(t, coefficients)) @ down.T


def step_output(t, u, down, primitive, epsilon):
    return (cheb.chebval(t + (1j * epsilon) * u, primitive) @ down.T).imag / epsilon


def choose_step(t, u, down, expected, coefficients, primitive):
    baseline = polynomial_output(t, u, down, coefficients)
    if not metrics(baseline, expected, RESERVE)["passes"]:
        raise ValueError("exported fit does not reproduce calibration gate")
    traces = []
    for n in range(2, 9):
        epsilon = 2.0**-n
        candidate = step_output(t, u, down, primitive, epsilon)
        traces.append({
            "epsilon": epsilon, "fidelity": metrics(candidate, expected, RESERVE),
            "drift": metrics(candidate, expected, STEP_DRIFT, compare=baseline),
        })
    selected = next((trace["epsilon"] for trace in traces
                     if trace["fidelity"]["passes"] and trace["drift"]["passes"]), None)
    return selected, traces


def power_coefficients(values):
    powers = [Fraction(0) for _ in values]
    powers[0] = Fraction.from_float(values[0])
    previous, current = [1], [0, 1]
    for value in values[1:]:
        coefficient = Fraction.from_float(value)
        for k, item in enumerate(current):
            powers[k] += coefficient * item
        next_power = [0] + [2 * item for item in current]
        for k, item in enumerate(previous):
            next_power[k] -= item
        current, previous = next_power, current
    return powers


def box_bound(coefficients, primitive, epsilon, down):
    p = power_coefficients(coefficients)
    f = power_coefficients(primitive)
    epsilon = Fraction.from_float(epsilon)
    export = UP_BOUND * sum(abs(i * f[i] - p[i - 1]) for i in range(1, len(f)))
    tail = sum(abs(a) * math.comb(k, j) * epsilon**(j - 1) * UP_BOUND**j
               for k, a in enumerate(f) for j in range(3, k + 1, 2))
    down_norm = max(sum(abs(Fraction.from_float(float(x))) for x in row) for row in down)
    upper = (export + tail) * down_norm
    return {"gate_normalized_max": 1, "up_abs_max": UP_BOUND,
            "gate_export_and_step_absolute_bound": str(export + tail),
            "output_absolute_bound": str(upper), "output_bound_display": float(upper)}


def dyadic_integers(values):
    ratios = [float(x).as_integer_ratio() for x in values.flat]
    denominator = max(d for _, d in ratios)
    integers = [n * (denominator // d) for n, d in ratios]
    return np.array(integers, dtype=object).reshape(values.shape), denominator


def horner_integers(coefficients, real_input, imag_input, input_denominator):
    coefficient_denominator = math.lcm(*(c.denominator for c in coefficients))
    integers = [int(c * coefficient_denominator) for c in coefficients]
    real, imag = integers[-1], 0
    extent = 1
    for coefficient in reversed(integers[:-1]):
        extent *= input_denominator
        real, imag = (real * real_input - imag * imag_input + coefficient * extent,
                      real * imag_input + imag * real_input)
    return real, imag, coefficient_denominator * extent


def exact_step_difference(inputs, weights, coefficients, primitive, epsilon):
    """Exact dyadic FP32 matrix and rational polynomial path comparison."""
    x, x_den = dyadic_integers(inputs)
    w1, w1_den = dyadic_integers(weights["w1"])
    w3, w3_den = dyadic_integers(weights["w3"])
    down, down_den = dyadic_integers(weights["w2"])
    t, t_den = x @ w1.T, x_den * w1_den * GATE_SCALE
    up, up_den = x @ w3.T, x_den * w3_den
    e_num, e_den = epsilon.as_integer_ratio()
    complex_den = math.lcm(t_den, up_den * e_den)
    re = t * (complex_den // t_den)
    im = up * (complex_den // (up_den * e_den)) * e_num
    real_gate, _, gate_den = horner_integers(power_coefficients(coefficients), t, 0, t_den)
    _, integrated, integrated_den = horner_integers(power_coefficients(primitive), re, im, complex_den)
    separated_den = gate_den * up_den
    step_den = integrated_den * e_num
    common = math.lcm(separated_den, step_den)
    delta = (integrated * (e_den * (common // step_den))
             - real_gate * up * (common // separated_den)) @ down.T
    common *= down_den
    maximum = int(np.argmax(np.abs(delta)))
    row, col = divmod(maximum, delta.shape[1])
    witness = Fraction(delta[row, col], common)
    return {
        "rows": int(delta.shape[0]), "max_difference_row": row, "max_difference_coordinate": col,
        "signed_exact_difference": str(witness), "max_absolute_display": float(abs(witness)),
    }


def profile_digest(value):
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(canonical.encode()).hexdigest()


def calibrate(path):
    manifest, manifest_hash, tensors, weights = screen.read_capture(path)
    g, u, _, y, _ = screen.reference({key: rows[:NCAL] for key, rows in tensors.items()}, weights)
    t = g / GATE_SCALE
    if np.max(np.abs(t)) > 1:
        raise ValueError("calibration gate falls outside the declared interval")
    chosen, fits = fit_calibration(t, u, weights["w2"], y)
    step, primitive, step_traces, bound = None, None, [], None
    if chosen is not None:
        coefficients = chosen["chebyshev"]
        primitive = export_integral(coefficients)
        step, step_traces = choose_step(t, u, weights["w2"], y, coefficients, primitive)
        if step is not None:
            bound = box_bound(coefficients, primitive, step, weights["w2"])
    profile = {
        "schema": "mollu/batch-051/stories260k-ffn-profile/v1",
        "calibration_manifest_sha256": manifest_hash,
        "trace_sha256": manifest["trace"]["sha256"], "weights_sha256": manifest["weights"]["sha256"],
        "gate_scale": GATE_SCALE, "chosen": chosen, "fits": fits,
        "complex_step": step, "antiderivative": primitive, "steps": step_traces,
        "exact_box_bound": bound,
    }
    return {**profile, "profile_sha256": profile_digest(profile)}


def evaluate(previous, fresh, profile_path, go_fixture, *,
             prompts=PROMPTS, prompts_hash=PROMPTS_HASH, additional_development=None,
             prior_captures=(), batch=None):
    profile = json.loads(profile_path.read_text())
    content = {key: value for key, value in profile.items() if key != "profile_sha256"}
    if (profile_digest(content) != profile["profile_sha256"]
            or profile["calibration_manifest_sha256"] != sha256(previous.read_bytes()).hexdigest()):
        raise ValueError("profile is detached from the frozen calibration capture")
    old_manifest, _, old, _ = screen.read_capture(previous)
    manifest, manifest_hash, tensors, weights = screen.read_capture(fresh, prompts, prompts_hash)
    if (old_manifest["weights"]["sha256"] != manifest["weights"]["sha256"]
            or profile["weights_sha256"] != manifest["weights"]["sha256"]
            or not all(np.array_equal(old[key][:NCAL], tensors[key][:NCAL]) for key in old)):
        raise ValueError("calibration tensors or public weights changed")
    if profile["chosen"] is None or profile["complex_step"] is None:
        raise ValueError("no calibrated encrypted candidate")
    coefficients = profile["chosen"]["chebyshev"]
    primitive, epsilon = profile["antiderivative"], profile["complex_step"]
    if export_integral(coefficients) != primitive or profile["gate_scale"] != GATE_SCALE:
        raise ValueError("stale polynomial or gate normalization")
    g, u, _, y, capture_errors = screen.reference(tensors, weights)
    t = g / GATE_SCALE
    baseline = polynomial_output(t, u, weights["w2"], coefficients)
    candidate = step_output(t, u, weights["w2"], primitive, epsilon)
    prior_features = {row.tobytes() for row in old["x"]}
    if additional_development is not None:
        extra_manifest, extra_hash, extra, _ = screen.read_capture(
            additional_development, PROMPTS, PROMPTS_HASH)
        if (extra_hash != profile["additional_manifest_sha256"]
                or extra_manifest["weights"]["sha256"] != profile["weights_sha256"]):
            raise ValueError("additional development cohort differs from fit")
        prior_features.update(row.tobytes() for row in extra["x"])
    for path, fixture, fixture_hash, expected_manifest_hash in prior_captures:
        earlier_manifest, earlier_hash, earlier, _ = screen.read_capture(path, fixture, fixture_hash)
        if (earlier_hash != expected_manifest_hash
                or earlier_manifest["weights"]["sha256"] != profile["weights_sha256"]):
            raise ValueError("prior capture differs from the frozen profile")
        prior_features.update(row.tobytes() for row in earlier["x"])
    if batch is None:
        batch = "052" if additional_development is not None else "051"
    fresh_features = {row.tobytes() for row in tensors["x"][NCAL:]}
    clean = [i for i in range(NCAL, y.shape[0]) if tensors["x"][i].tobytes() not in prior_features]
    samples = {"calibration": slice(None, NCAL), "held_out": slice(NCAL, None),
               "fresh_feature_subset": clean}
    thresholds = (screen.AGGREGATE_LIMIT, screen.ROW_LIMIT)
    observed = {label: {
        "rows": len(y[rows]),
        "separated": metrics(baseline[rows], y[rows], thresholds),
        "holomorphic": metrics(candidate[rows], y[rows], thresholds),
        "stepping_drift": metrics(candidate[rows], y[rows], STEP_DRIFT, compare=baseline[rows]),
        "within_exact_box": bool(np.max(np.abs(t[rows])) <= 1 and np.max(np.abs(u[rows])) <= UP_BOUND),
    } for label, rows in samples.items()}
    admitted = all(record[arm]["passes"] for record in observed.values()
                   for arm in ("separated", "holomorphic"))
    factored = "real_factors" in profile
    if factored:
        admitted = admitted and all(record["within_exact_box"] for record in observed.values())
    exact = exact_step_difference(tensors["x"][NCAL:], weights, coefficients, primitive, epsilon)
    observed_abs = float(np.max(np.abs(candidate[NCAL:] - baseline[NCAL:])))
    if not math.isclose(exact["max_absolute_display"], observed_abs, abs_tol=2e-11, rel_tol=1e-9):
        raise ValueError("exact and FP64 complex-step paths disagree")
    fixture = None
    if admitted:
        warmup = [i for i in range(NCAL) if tensors["x"][i].tobytes() not in fresh_features][:32]
        if len(warmup) != 32:
            raise ValueError("cannot supply disjoint 32-row warmup")
        fixture = {
            "profile_sha256": profile["profile_sha256"], "held_out_trace_sha256": manifest["trace"]["sha256"],
            "w1": weights["w1"].tolist(), "w3": weights["w3"].tolist(), "w2": weights["w2"].tolist(),
            "gate_scale": GATE_SCALE, "chebyshev": coefficients, "antiderivative": primitive,
            "complex_step": epsilon, "inputs": tensors["x"].tolist(), "expected": y.tolist(),
            "warmup_indices": warmup, "splits": ["calibration"] * NCAL + ["held_out"] * NCAL,
        }
        if factored:
            fixture.update({"real_factors": profile["real_factors"], "real_leading": profile["real_leading"]})
        if go_fixture is not None:
            go_fixture.write_text(json.dumps(fixture, separators=(",", ":"), allow_nan=False) + "\n")
    return {
        "schema": f"mollu/batch-{batch}/stories260k-ffn-transfer/v1",
        "platform": platform.platform(), "python": platform.python_version(), "numpy": np.__version__,
        "profile": profile, "new_manifest_sha256": manifest_hash, "new_capture": manifest,
        "fp64_source_absolute_residuals": capture_errors, "samples": observed,
        "exact_held_out_step_difference": exact,
        "max_abs_normalized_gate": float(np.max(np.abs(t))), "max_abs_up": float(np.max(np.abs(u))),
        "admitted_for_encryption": admitted, "go_fixture_content_sha256": profile_digest(fixture),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    fit = actions.add_parser("calibrate")
    fit.add_argument("previous", type=Path)
    replay = actions.add_parser("evaluate")
    replay.add_argument("previous", type=Path)
    replay.add_argument("fresh", type=Path)
    replay.add_argument("profile", type=Path)
    replay.add_argument("--go-fixture", type=Path)
    args = parser.parse_args()
    if args.action == "calibrate":
        result = calibrate(args.previous)
    else:
        result = evaluate(args.previous, args.fresh, args.profile, args.go_fixture)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
