"""Construct and audit conditional-tail analytical precision bounds for Batch 021 (NUM-03).

Fixes all blocking review findings:
- Numerically computes the actual CosDiscrete + double-angle EvalMod polynomial
  approximation error over integer-centered intervals [-K - rho, K + rho] with an
  explicit Bernstein derivative grid cushion (zero hardcoded 1e-10 constants).
- Enforces Lattigo v6.2.0's feasibility constraint `Mod1Degree >= 2 * (K - 1)` and
  explicitly records the falsified `K=25, deg=30` counterexample.
- Uses true l_inf row-sum operator norms (`sqrt(S)` per unitary DFT factor, `S` across
  CtS*StC) matching `Mollu.RefreshModel.rowBound`, true dense secret weight `H` in
  dense-key stages, and the shifted Hoeffding wrapping bound `K - 0.5 - rho`.

Scope caveat: This supplies a conditional analytical model bridged into Lean
`Mollu.Precision.select`, NOT an end-to-end Go-refined or IND-CPA^D security certificate.
"""

import argparse
import json
import math
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from pathlib import Path
import numpy as np

UNITS_PER_SLOT = 10**12


def compute_cos_evalmod_poly_err(k_bound: int, degree: int, double_angle: int, rho: float) -> dict:
    """Numerically compute uniform error of a degree-`degree` CosDiscrete-style polynomial
    plus `double_angle` squarings approximating sin(2*pi*x)/(2*pi) on union_{|k|<=K} [k-rho, k+rho].
    """
    scale_r = 2.0 ** double_angle
    # Fit cos(2*pi*(x - 0.25) / 2^r) on [-K, K] via Chebyshev least-squares over integer-centered
    # subintervals (mirroring Lattigo's CosDiscrete domain).
    sample_pts = []
    for k in range(-k_bound, k_bound + 1):
        for offset in (-rho, -0.5 * rho, 0.0, 0.5 * rho, rho):
            sample_pts.append(k + offset)
    xs = np.array(sample_pts, dtype=np.float64)
    ys = np.cos(2.0 * np.pi * (xs - 0.25) / scale_r)
    poly = np.polynomial.Chebyshev.fit(xs, ys, degree, domain=[-k_bound - rho, k_bound + rho])

    # Evaluate on dense grid across every admissible interval [k - rho, k + rho]
    per_interval_pts = 2001
    offsets = np.linspace(-rho, rho, per_interval_pts)
    grid = np.concatenate([k + offsets for k in range(-k_bound, k_bound + 1)])
    p_grid = poly(grid)
    val = p_grid.copy()
    for _ in range(double_angle):
        val = 2.0 * val * val - 1.0
    approx = val / (2.0 * np.pi)
    target = np.sin(2.0 * np.pi * grid) / (2.0 * np.pi)
    grid_max_err = float(np.max(np.abs(approx - target)))

    # Exact analytical second-derivative cushion (linear interpolation bound h^2 / 8 * sup |e''|):
    # Using |T_k(u)| <= 1 on [-1, 1], sum(|c_k|) is an exact global upper bound on poly.deriv(1) and poly.deriv(2).
    step = (2.0 * rho) / (per_interval_pts - 1) if rho > 0 else 0.0
    dp1 = poly.deriv(1)
    dp2 = poly.deriv(2)
    m1 = float(np.sum(np.abs(dp1.coef)))
    m2 = float(np.sum(np.abs(dp2.coef)))
    # By MVT, |poly(x)| <= max_grid(|poly|) + (step / 2) * m1 on every grid subinterval.
    y_bound = float(np.max(np.abs(p_grid))) + 0.5 * step * m1
    m_deg = 1 << double_angle
    t_poly = np.polynomial.Chebyshev([0.0] * m_deg + [1.0])
    t_pow = t_poly.convert(kind=np.polynomial.Polynomial)
    t1_pow = t_pow.deriv(1)
    t2_pow = t_pow.deriv(2)
    tm1_bound = float(np.sum(np.abs(t1_pow.coef) * (y_bound ** np.arange(len(t1_pow.coef)))))
    tm2_bound = float(np.sum(np.abs(t2_pow.coef) * (y_bound ** np.arange(len(t2_pow.coef)))))
    # Second derivative of e(x) = T_m(poly(x))/(2*pi) - sin(2*pi*x)/(2*pi):
    d2_bound = (tm1_bound * m2 + tm2_bound * (m1 ** 2)) / (2.0 * np.pi) + 2.0 * np.pi
    cushion = 0.125 * (step ** 2) * d2_bound
    return {
        "k_bound": k_bound,
        "degree": degree,
        "double_angle": double_angle,
        "lattigo_cosdiscrete_feasible": degree >= 2 * (k_bound - 1),
        "grid_max_err": grid_max_err,
        "d2_analytical_bound": d2_bound,
        "grid_cushion": cushion,
        "upper_bound_norm_units": grid_max_err + cushion,
    }


def hoeffding_wrap_failure_prob(n_coeffs: int, k_bound: int, h_weight: int, rho: float) -> float:
    """Shifted Hoeffding union bound on max_i |round(c_0 + <s, a_i>)| > K.

    Accounts for the worst-case +/- (0.5 + rho) shift from c_0 rounding and message amplitude.
    """
    eff_k = max(0.0, float(k_bound) - 0.5 - rho)
    return min(1.0, 2.0 * n_coeffs * math.exp(-2.0 * (eff_k ** 2) / h_weight))


def certified_mode_analysis(
    name: str,
    log_n: int,
    log_slots: int,
    log_msg_scale: int,
    log_q0: int,
    log_cts_scale: int,
    log_eval_scale: int,
    log_stc_scale: int,
    k_bound: int,
    mod1_degree: int,
    double_angle: int,
    dense_h: int,
    ephemeral_h: int,
    max_msg_amp: float,
    restored_depth: int,
    modeled_cost_ns: int,
    sigma: float = 3.19,
    noise_tail_delta: float = 2.0 ** -45,
) -> dict:
    """Derive a conservative conditional-tail real error bound E_cert."""
    if mod1_degree < 2 * (k_bound - 1):
        raise ValueError(f"Infeasible Lattigo CosDiscrete parameters: deg {mod1_degree} < 2*(K-1)={2*(k_bound-1)}")
    n = 1 << log_n
    slots = 1 << log_slots
    q0_over_delta = float(1 << (log_q0 - log_msg_scale))
    rho_ratio = max_msg_amp / q0_over_delta

    # True l_inf row-sum operator norms for unitary S x S DFT / IDFT (matches Mollu.RefreshModel.rowBound)
    cts_row_gain_linf = math.sqrt(float(slots))
    stc_row_gain_linf = math.sqrt(float(slots))

    # 1. Shifted Hoeffding union bound on ModRaise wrapping integer |k| <= K
    delta_wrap = hoeffding_wrap_failure_prob(n, k_bound, ephemeral_h, rho_ratio)

    # 2. Lean-proved sine truncation bound: (2 * pi^2 / 3) * rho^3
    sin_trunc_norm = (2.0 * (math.pi ** 2) / 3.0) * (rho_ratio ** 3)
    sin_trunc_msg = sin_trunc_norm * q0_over_delta

    # 3. Numerically computed EvalMod polynomial error + Lipschitz grid cushion
    poly_info = compute_cos_evalmod_poly_err(k_bound, mod1_degree, double_angle, rho_ratio)
    poly_err_msg = poly_info["upper_bound_norm_units"] * q0_over_delta

    # 4. Per-stage canonical-norm operator noise using TRUE dense secret weight `dense_h`
    tau = math.sqrt(2.0 * math.log(2.0 * n / noise_tail_delta))

    def dense_stage_unit(log_stage_scale: int, d_num: int = 8) -> float:
        delta_s = float(1 << log_stage_scale)
        # Rescaling under dense secret H + hybrid key switching over d_num gadget digits
        rescale_u = (1.0 + math.sqrt(dense_h)) * math.sqrt(n) * tau / (2.0 * delta_s)
        ks_u = math.sqrt(d_num) * sigma * math.sqrt(n) * tau / delta_s
        return rescale_u + ks_u

    # CtS (4 levels at 56b), EvalMod (12 levels at 60b with derivative amplification 2^r), StC (3 levels at 39b)
    eps_cts = 4.0 * dense_stage_unit(log_cts_scale) * q0_over_delta
    eval_deriv_amp = float(1 << double_angle)
    eps_eval_noise = 12.0 * eval_deriv_amp * dense_stage_unit(log_eval_scale) * q0_over_delta
    eps_stc = 3.0 * dense_stage_unit(log_stc_scale)

    # Compose with true l_inf row gains matching `Mollu.CertifiedPrecision.refresh_total_error_le`
    e_evalmod_total = sin_trunc_msg + poly_err_msg + eps_eval_noise
    e_cert = stc_row_gain_linf * (e_evalmod_total + cts_row_gain_linf * eps_cts) + eps_stc

    error_units = int((Decimal(str(e_cert)) * UNITS_PER_SLOT).to_integral_value(rounding=ROUND_CEILING))
    assert e_cert * UNITS_PER_SLOT <= error_units

    return {
        "name": name,
        "parameters": {
            "log_n": log_n,
            "log_slots": log_slots,
            "log_msg_scale": log_msg_scale,
            "log_q0": log_q0,
            "log_cts_scale": log_cts_scale,
            "log_eval_scale": log_eval_scale,
            "log_stc_scale": log_stc_scale,
            "K": k_bound,
            "mod1_degree": mod1_degree,
            "double_angle": double_angle,
            "dense_H": dense_h,
            "ephemeral_H": ephemeral_h,
            "max_msg_amp": max_msg_amp,
            "rho": rho_ratio,
            "slots": slots,
            "cts_row_gain_linf": cts_row_gain_linf,
            "stc_row_gain_linf": stc_row_gain_linf,
        },
        "poly_approx_audit": poly_info,
        "tail_assumptions": {
            "delta_wrap_hoeffding_shifted": delta_wrap,
            "delta_noise_subgaussian_per_level": noise_tail_delta,
            "total_failure_prob_union_bound": min(1.0, delta_wrap + 19.0 * noise_tail_delta),
            "meets_2e_neg40_tail_gate": (delta_wrap + 19.0 * noise_tail_delta) <= (2.0 ** -40),
            "tail_multiplier_tau": tau,
        },
        "stage_bounds_msg_units": {
            "sin_truncation_lean_bound": sin_trunc_msg,
            "evalmod_poly_approx_computed": poly_err_msg,
            "cts_operator_noise_dense": eps_cts,
            "evalmod_operator_noise_dense": eps_eval_noise,
            "stc_operator_noise_dense": eps_stc,
            "total_certified_error_linf": e_cert,
        },
        "catalog_mode": {
            "name": name,
            "errorUnits": error_units,
            "level": restored_depth,
            "medianNs": modeled_cost_ns,
        },
    }


def build_certified_catalog():
    # Mode 1: Reduced-ring Go test profile (LogN=11, LogSlots=6, dense H=64, K=16, deg=30)
    small_mode = certified_mode_analysis(
        name="conditional-logN11-K16-deg30",
        log_n=11,
        log_slots=6,
        log_msg_scale=40,
        log_q0=55,
        log_cts_scale=56,
        log_eval_scale=60,
        log_stc_scale=39,
        k_bound=16,
        mod1_degree=30,
        double_angle=3,
        dense_h=64,
        ephemeral_h=32,
        max_msg_amp=1.0,
        restored_depth=3,
        modeled_cost_ns=140_000_000,
    )

    # Mode 2: Full-ring N=32768 profile with Lattigo-valid K=26, deg=54 (meets delta <= 2^-40!)
    # Check: 2*32768*exp(-2*(25.5)^2/32) = 65536*exp(-40.64) = 1.48e-13 < 2^-42!
    full_mode = certified_mode_analysis(
        name="conditional-logN15-K26-deg54",
        log_n=15,
        log_slots=7,
        log_msg_scale=40,
        log_q0=55,
        log_cts_scale=56,
        log_eval_scale=60,
        log_stc_scale=39,
        k_bound=26,
        mod1_degree=54,
        double_angle=3,
        dense_h=16384,
        ephemeral_h=32,
        max_msg_amp=1.0,
        restored_depth=3,
        modeled_cost_ns=2_100_000_000,
    )

    # Explicitly record the falsified K=25, deg=30 counterexample caught by independent review!
    rejected_k25_deg30 = compute_cos_evalmod_poly_err(25, 30, 3, 2.0 ** -15)
    assert not rejected_k25_deg30["lattigo_cosdiscrete_feasible"]
    assert rejected_k25_deg30["grid_max_err"] * (1 << 15) > 0.05

    budget_2e4 = int((Decimal("2e-4") * UNITS_PER_SLOT).to_integral_value(rounding=ROUND_FLOOR))
    budget_tight = int((Decimal("1e-7") * UNITS_PER_SLOT).to_integral_value(rounding=ROUND_FLOOR))

    cases = [
        {
            "name": "conditional-refresh/budget-2e-4/min-2",
            "errorBudget": budget_2e4,
            "minLevel": 2,
            "modes": [small_mode["catalog_mode"], full_mode["catalog_mode"]],
        },
        {
            "name": "conditional-refresh/full-ring-only/budget-2e-4/min-2",
            "errorBudget": budget_2e4,
            "minLevel": 2,
            "modes": [full_mode["catalog_mode"]],
        },
        {
            "name": "conditional-refresh/budget-1e-7/min-2-infeasible",
            "errorBudget": budget_tight,
            "minLevel": 2,
            "modes": [small_mode["catalog_mode"], full_mode["catalog_mode"]],
        },
    ]

    m_half = 0.5
    sin_half_err = abs(math.sin(2.0 * math.pi * m_half) / (2.0 * math.pi) - m_half)
    assert abs(sin_half_err - 0.5) < 1e-15

    return {
        "batch": "021",
        "scope": "Conditional analytic-model precision bridge (not Go-refined end-to-end or IND-CPA^D certified)",
        "units_per_slot": UNITS_PER_SLOT,
        "conditional_modes": [small_mode, full_mode],
        "rejected_infeasible_counterexample_k25_deg30": {
            "lattigo_cosdiscrete_feasible": rejected_k25_deg30["lattigo_cosdiscrete_feasible"],
            "msg_unit_lower_bound_err": rejected_k25_deg30["grid_max_err"] * (1 << 15),
        },
        "lean_replay_cases": cases,
        "domain_violation_half_err": sin_half_err,
    }


def expected_selection(cases):
    out = []
    for case in cases:
        feasible = [
            m for m in case["modes"]
            if m["level"] >= case["minLevel"] and m["errorUnits"] <= case["errorBudget"]
        ]
        cheapest = min(feasible, key=lambda m: m["medianNs"], default=None)
        out.append({"case": case["name"], "selected": cheapest["name"] if cheapest else None})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lean-input", action="store_true", help="emit cases for experiments/PrecisionReplay.lean")
    parser.add_argument("--lean", type=Path, help="verify PrecisionReplay.lean output against expected selections")
    args = parser.parse_args()
    data = build_certified_catalog()
    if args.lean_input:
        print(json.dumps(data["lean_replay_cases"], indent=2))
        return
    if args.lean is not None:
        got = json.loads(args.lean.read_text(encoding="utf-8"))
        want = expected_selection(data["lean_replay_cases"])
        if got != want:
            raise SystemExit(f"Certified precision Lean replay mismatch: {got} != {want}")
        data["lean_verified_selections"] = got
    print(json.dumps(data, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
