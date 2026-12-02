"""Select and replay an interval-controlled activation on fresh Stories260K contexts."""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments import capture_stories_ffn as capture
from experiments import stories_ffn_integrated as integrated
from experiments import stories_ffn_screen as screen


PROMPTS = capture.ROOT / "research/fixtures/stories260k-ffn-052-prompts.json"
PROMPTS_HASH = "6ef4ba902117f6b51cab2ccfb8f5248bef678d9fcd24a7dce912c9dab6a102eb"
DEGREES = (6, 8, 10, 12, 14, 16)
RESERVE = (0.03, 0.08)
EVEN_MESH_TOLERANCE = 0.003


def even_silu(t):
    x = integrated.GATE_SCALE * t
    return (x / 2) * np.tanh(x / 2)


def balanced_factors(coefficients):
    power = integrated.power_coefficients(coefficients)
    leading = float(power[-1])
    roots = np.roots([float(p / power[-1]) for p in reversed(power)])
    real = sorted(float(root.real) for root in roots if root.imag == 0)
    positive = sorted((root for root in roots if root.imag > 0), key=lambda r: (r.real, r.imag))
    pairs = [(-2 * float(root.real), float(root.real**2 + root.imag**2)) for root in positive]
    if len(real) + 2 * len(positive) != len(roots) or len(real) % 2:
        raise ValueError("root list lacks real quadratic pairs")
    pairs.extend((-(a + b), a * b) for a, b in zip(real[::2], real[1::2], strict=True))
    rebuilt = [Fraction.from_float(leading)]
    for b, c in pairs:
        expanded = [Fraction(0)] * (len(rebuilt) + 2)
        for k, value in enumerate(rebuilt):
            expanded[k] += value * Fraction.from_float(c)
            expanded[k + 1] += value * Fraction.from_float(b)
            expanded[k + 2] += value
        rebuilt = expanded
    bound = sum(abs(a - b) for a, b in zip(power, rebuilt, strict=True))
    if bound > Fraction(1, 10**8):
        raise ValueError("balanced factor control fails exact coefficient reconstruction gate")
    return leading, pairs, str(bound)


def calibrate(previous, additional):
    manifest, previous_hash, old, weights = screen.read_capture(previous)
    extra_manifest, extra_hash, extra, _ = screen.read_capture(
        additional, integrated.PROMPTS, integrated.PROMPTS_HASH)
    if (manifest["weights"]["sha256"] != extra_manifest["weights"]["sha256"]
            or not all(np.array_equal(old[k][:integrated.NCAL], extra[k][:integrated.NCAL]) for k in old)):
        raise ValueError("incompatible development traces")
    down = weights["w2"]
    count = integrated.NCAL
    development = {}
    for data, rows, label in ((old, slice(None, count), "calibration_050"),
                              (old, slice(count, None), "held_out_050"),
                              (extra, slice(count, None), "held_out_051")):
        g, u, _, y, _ = screen.reference({k: tensor[rows] for k, tensor in data.items()}, weights)
        t = g / integrated.GATE_SCALE
        if np.max(np.abs(t)) > 1 or np.max(np.abs(u)) > integrated.UP_BOUND:
            raise ValueError("development trace falls outside the public approximation box")
        development[label] = t, u, y

    mesh = np.linspace(-1, 1, 4097)
    chosen, fits = None, []
    for degree in DEGREES:
        coeff = cheb.chebinterpolate(even_silu, degree)
        coeff[1::2] = 0
        mesh_error = float(np.max(np.abs(cheb.chebval(mesh, coeff) - even_silu(mesh))))
        coeff[1] = integrated.GATE_SCALE / 2
        fidelity = {label: integrated.metrics(integrated.polynomial_output(t, u, down, coeff), y, RESERVE)
                    for label, (t, u, y) in development.items()}
        record = {"degree": degree, "even_mesh_error": mesh_error,
                  "development": fidelity, "chebyshev": coeff.tolist()}
        fits.append(record)
        if (chosen is None and mesh_error <= EVEN_MESH_TOLERANCE
                and all(stats["passes"] for stats in fidelity.values())):
            chosen = record
    if chosen is None:
        raise ValueError("no fixed-degree activation qualifies on development")
    coefficients = chosen["chebyshev"]
    primitive = integrated.export_integral(coefficients)
    separated = {label: integrated.polynomial_output(t, u, down, coefficients)
                 for label, (t, u, _) in development.items()}
    steps, selected = [], None
    for k in range(2, 9):
        epsilon = 2.0**-k
        result = {}
        for label, (t, u, y) in development.items():
            candidate = integrated.step_output(t, u, down, primitive, epsilon)
            result[label] = {"fidelity": integrated.metrics(candidate, y, RESERVE),
                             "drift": integrated.metrics(candidate, y, integrated.STEP_DRIFT,
                                                        compare=separated[label])}
        steps.append({"epsilon": epsilon, "development": result})
        if selected is None and all(r["drift"]["passes"] and r["fidelity"]["passes"]
                                    for r in result.values()):
            selected = epsilon
    if selected is None or not math.isfinite(selected):
        raise ValueError("no fixed dyadic step qualifies on development")
    leading, factors, factor_error = balanced_factors(coefficients)
    profile = {
        "schema": "mollu/batch-052/stories260k-interval-profile/v1",
        "calibration_manifest_sha256": previous_hash, "additional_manifest_sha256": extra_hash,
        "weights_sha256": manifest["weights"]["sha256"], "gate_scale": integrated.GATE_SCALE,
        "chosen": chosen, "fits": fits, "complex_step": selected, "antiderivative": primitive,
        "steps": steps, "real_factors": factors, "real_leading": leading,
        "real_factor_rational_error_bound_on_unit_interval": factor_error,
        "exact_box_bound": integrated.box_bound(coefficients, primitive, selected, down),
    }
    return {**profile, "profile_sha256": integrated.profile_digest(profile)}


def compare_lower_degrees(transfer_path, fresh):
    transfer = json.loads(transfer_path.read_text())
    _, manifest_hash, tensors, weights = screen.read_capture(fresh, PROMPTS, PROMPTS_HASH)
    if transfer["new_manifest_sha256"] != manifest_hash:
        raise ValueError("lower-degree diagnostic uses a different fresh capture")
    rows = slice(integrated.NCAL, None)
    gate, up, _, exact, _ = screen.reference({k: tensor[rows] for k, tensor in tensors.items()}, weights)
    z, down = gate / integrated.GATE_SCALE, weights["w2"]
    profile = transfer["profile"]
    content = {key: item for key, item in profile.items() if key != "profile_sha256"}
    if integrated.profile_digest(content) != profile["profile_sha256"]:
        raise ValueError("lower-degree diagnostic uses an altered profile")
    epsilon = profile["complex_step"]
    gates = (screen.AGGREGATE_LIMIT, screen.ROW_LIMIT)
    tested = []
    for fit in profile["fits"]:
        if fit["degree"] >= profile["chosen"]["degree"]:
            break
        c = fit["chebyshev"]
        separated = integrated.polynomial_output(z, up, down, c)
        candidate = integrated.step_output(z, up, down, integrated.export_integral(c), epsilon)
        tested.append({
            "degree": fit["degree"], "mesh_error": fit["even_mesh_error"],
            "separated": integrated.metrics(separated, exact, gates),
            "holomorphic": integrated.metrics(candidate, exact, gates),
        })
    return {
        "schema": "mollu/batch-053/gate-only-diagnostic/v1", "profile_sha256": profile["profile_sha256"],
        "fresh_trace_sha256": transfer["new_capture"]["trace"]["sha256"],
        "rows": len(z), "complex_step": epsilon, "tested": tested,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    fit = actions.add_parser("calibrate")
    fit.add_argument("previous", type=Path)
    fit.add_argument("additional_development", type=Path)
    replay = actions.add_parser("evaluate")
    replay.add_argument("previous", type=Path)
    replay.add_argument("additional_development", type=Path)
    replay.add_argument("fresh", type=Path)
    replay.add_argument("profile", type=Path)
    replay.add_argument("--go-fixture", type=Path)
    lower = actions.add_parser("gate-only")
    lower.add_argument("transfer", type=Path)
    lower.add_argument("fresh", type=Path)
    args = parser.parse_args()
    if args.action == "calibrate":
        result = calibrate(args.previous, args.additional_development)
    elif args.action == "evaluate":
        result = integrated.evaluate(args.previous, args.fresh, args.profile, args.go_fixture,
                                     prompts=PROMPTS, prompts_hash=PROMPTS_HASH,
                                     additional_development=args.additional_development)
    else:
        result = compare_lower_degrees(args.transfer, args.fresh)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
