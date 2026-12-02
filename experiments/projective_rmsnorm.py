"""Sampled plaintext comparisons for the Batch 020 RMSNorm models."""

import argparse
import json
import math
from pathlib import Path
import platform

import numpy as np


def rms_norm(x, eps):
    mean_sq = sum(v * v for v in x) / len(x)
    denom = math.sqrt(mean_sq + eps)
    return [v / denom for v in x]


def proj_rms_norm(n, d, eps):
    mean_sq = sum(v * v for v in n) / len(n)
    denom = math.sqrt(mean_sq + eps * d * d)
    return [v / denom for v in n]


def perturbation_bound_estimate(B, d_min, d_max, eps, eta_n, eta_d):
    """Floating-point evaluation of the public perturbation bound proved in Lean."""
    s_min = eps * (d_min - eta_d) ** 2
    delta_s = (2 * B * eta_n + eta_n ** 2) + eps * (2 * d_max * eta_d + eta_d ** 2)
    return eta_n / math.sqrt(s_min) + B * delta_s / (2 * s_min * math.sqrt(s_min))


def chebyshev_grid_fit(fn, a, b, tol=1e-4, max_deg=127):
    """Return the first tested degree passing the selected 4097-point grid."""
    grid = np.linspace(a, b, 4097)
    target = fn(grid)
    for deg in [3, 7, 13, 15, 23, 31, 47, 63, 95, 127]:
        if deg > max_deg:
            break
        # Chebyshev nodes of the first kind mapped to [a, b]
        k = np.arange(deg + 1)
        nodes_u = np.cos((2 * k + 1) * np.pi / (2 * (deg + 1)))
        nodes_x = 0.5 * (a + b) + 0.5 * (b - a) * nodes_u
        poly = np.polynomial.Chebyshev.fit(nodes_x, fn(nodes_x), deg, domain=[a, b])
        err = float(np.max(np.abs(poly(grid) - target)))
        if err <= tol:
            mult_depth = int(math.ceil(math.log2(deg + 1)))
            return {"degree": deg, "mult_depth": mult_depth, "max_err": err}
    return {"degree": None, "mult_depth": None, "max_err": None}


def run_reference():
    eps = 0.05
    n = [0.45, -0.30, 0.60, -0.15, 0.25, -0.50, 0.35, -0.20]
    d_pos = 1.25
    d_neg = -1.25

    # 1. Exact cancellation for d > 0
    x_pos = [v / d_pos for v in n]
    y_std = rms_norm(x_pos, eps)
    y_proj = proj_rms_norm(n, d_pos, eps)
    cancel_err = max(abs(a - b) for a, b in zip(y_std, y_proj))
    assert cancel_err < 1e-15

    # 2. Sign-reversal obstruction for d < 0
    x_neg = [v / d_neg for v in n]
    y_neg_std = rms_norm(x_neg, eps)
    y_neg_proj = proj_rms_norm(n, d_neg, eps)
    sign_sum_err = max(abs(a + b) for a, b in zip(y_neg_std, y_neg_proj))
    sign_wrong_err = max(abs(a - b) for a, b in zip(y_neg_std, y_neg_proj))
    assert sign_sum_err < 1e-15
    assert sign_wrong_err > 1.0

    # 3. Public-only certified perturbation bound (using d_max = 2.0, no secret d)
    B = max(abs(v) for v in n)
    d_min, d_max = 0.5, 2.0
    eta_n, eta_d = 1e-3, 1e-3
    dn = [eta_n if v >= 0 else -eta_n for v in n]
    dd = -eta_d
    y_pert = proj_rms_norm([a + b for a, b in zip(n, dn)], d_pos + dd, eps)
    emp_pert_err = max(abs(a - b) for a, b in zip(y_pert, y_proj))
    bound = perturbation_bound_estimate(B, d_min, d_max, eps, eta_n, eta_d)
    assert emp_pert_err <= bound

    # 4. Worst-case Chebyshev BSGS counter-baseline across d_max / d_min ratios (|x_i| <= 1.0)
    # Explicit path: inv(d) on [d_min, d_max] + 1 mul + meanSq(2) + invSqrt on [eps, 1+eps] + 1 mul
    # Projective path: meanSq(2) + invSqrt on [eps*d_min^2, (1+eps)*d_max^2] + 1 mul
    cheb_comparison = []
    for dmin_c, dmax_c in [(0.75, 1.5), (0.5, 2.0), (0.25, 4.0)]:
        inv_d = chebyshev_grid_fit(lambda u: 1.0 / u, dmin_c, dmax_c, tol=1e-4)
        inv_sqrt_base = chebyshev_grid_fit(lambda s: 1.0 / np.sqrt(s), eps, 1.0 + eps, tol=1e-4)
        inv_sqrt_proj = chebyshev_grid_fit(
            lambda s: 1.0 / np.sqrt(s), eps * (dmin_c ** 2), (1.0 + eps) * (dmax_c ** 2), tol=1e-4
        )
        base_total = (
            inv_d["mult_depth"] + 1 + 2 + inv_sqrt_base["mult_depth"] + 1
            if inv_d["mult_depth"] is not None and inv_sqrt_base["mult_depth"] is not None
            else None
        )
        proj_total = (
            2 + inv_sqrt_proj["mult_depth"] + 1
            if inv_sqrt_proj["mult_depth"] is not None
            else None
        )
        cheb_comparison.append({
            "d_range": [dmin_c, dmax_c],
            "ratio_dmax_dmin": dmax_c / dmin_c,
            "s_proj_condition_number": round(((1.0 + eps) * dmax_c ** 2) / (eps * dmin_c ** 2), 2),
            "cheb_inv_d": inv_d,
            "cheb_inv_sqrt_base": inv_sqrt_base,
            "cheb_inv_sqrt_proj": inv_sqrt_proj,
            "base_total_levels": base_total,
            "proj_total_levels": proj_total,
            "net_levels_saved": (base_total - proj_total) if (base_total and proj_total) else None,
        })

    # 5. Residual cross-multiplication obstruction (denominator degree & magnitude growth)
    d_val = 1.5
    merges = []
    for k in range(5):
        merges.append({
            "merges_k": k,
            "balanced_denom_degree": 2 ** k,
            "balanced_denom_depth": k,
            "balanced_denom_magnitude": round(d_val ** (2 ** k), 6),
            "linear_denom_degree": k + 1,
            "linear_denom_depth": k,
            "linear_denom_magnitude": round(d_val ** (k + 1), 6),
        })

    return {
        "batch": "020",
        "vector_dim": len(n),
        "eps": eps,
        "positive_d": d_pos,
        "exact_cancellation_max_err": cancel_err,
        "negative_d": d_neg,
        "negative_sign_flip_err": sign_wrong_err,
        "negative_opposite_verified": sign_sum_err < 1e-15,
        "perturbation_empirical_err": emp_pert_err,
        "perturbation_public_bound_estimate": bound,
        "perturbation_slack_ratio": bound / emp_pert_err,
        "chebyshev_worst_case_comparison": cheb_comparison,
        "residual_merge_growth": merges,
    }


def receipt():
    return {
        "scope": "finite plaintext grid and modeled depth",
        "numeric_environment": {"python": platform.python_version(), "numpy": np.__version__},
        "results": run_reference(),
    }


def check_regression(reference, current):
    if reference["scope"] != current["scope"]:
        raise ValueError("RMSNorm evidence scope changed")
    # These tolerances check sampled numerical regressions, while degree
    # choices, levels and the entire merge recurrence remain exact.
    absolute_tolerance = {
        "max_err": 1e-10,
        "exact_cancellation_max_err": 1e-14,
        "negative_sign_flip_err": 1e-11,
        "perturbation_empirical_err": 1e-11,
        "perturbation_public_bound_estimate": 1e-11,
        "perturbation_slack_ratio": 1e-8,
    }

    def compare(expected, observed, path):
        if isinstance(expected, dict) and isinstance(observed, dict) and expected.keys() == observed.keys():
            for key in expected:
                compare(expected[key], observed[key], (*path, key))
        elif isinstance(expected, list) and isinstance(observed, list) and len(expected) == len(observed):
            for i, (a, b) in enumerate(zip(expected, observed, strict=True)):
                compare(a, b, (*path, i))
        elif isinstance(expected, float) and path[-1] in absolute_tolerance:
            if not isinstance(observed, float) or not math.isclose(
                    expected, observed, rel_tol=0, abs_tol=absolute_tolerance[path[-1]]):
                raise ValueError(f"numerical regression at {path}: {expected!r} vs {observed!r}")
            if not math.isfinite(expected) or not math.isfinite(observed):
                raise ValueError(f"nonfinite numerical comparison at {path}")
        elif type(expected) is not type(observed) or expected != observed:
            raise ValueError(f"exact field changed at {path}")

    compare(reference["results"], current["results"], ("results",))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, help="replay against a saved numerical receipt")
    args = parser.parse_args()
    data = receipt()
    if args.check:
        check_regression(json.loads(args.check.read_text()), data)
    print(json.dumps(data, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
