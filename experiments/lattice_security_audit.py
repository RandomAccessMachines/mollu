"""Batch 022 ordinary-LWE screening, pinned to the released key manifests."""

import argparse
import json
import math
from pathlib import Path
from typing import Callable

from experiments.security_exposure import exact_basis, load_inventory, read_receipt, screening_exposure


BETA_LIMIT = 3000
CALIBRATION_TABLE_5_2 = ((4096, 106), (8192, 214), (16384, 430), (32768, 868))
DEFAULT_RECEIPT = Path("benchmarks/batch-022-lattice-security-corrected.json")


def delta0(beta: int) -> float:
    """Root Hermite factor for BKZ blocksize beta >= 2 (Chen 2013 for beta >= 50, LLL/interp below)."""
    if beta <= 2:
        return 1.0219
    if beta < 50:
        # Linear interpolation in log(delta0) between LLL (beta=2, 1.0219) and Chen (beta=50)
        d50 = ((50.0 / (2.0 * math.pi * math.e)) * (math.pi * 50.0) ** (1.0 / 50.0)) ** (1.0 / 98.0)
        t = (beta - 2.0) / 48.0
        return math.exp((1.0 - t) * math.log(1.0219) + t * math.log(d50))
    return ((beta / (2.0 * math.pi * math.e)) * (math.pi * beta) ** (1.0 / beta)) ** (
        1.0 / (2.0 * (beta - 1.0))
    )


def bkz_bdgl16_bits(beta: int, d: int) -> float:
    """BDGL16 classical gate cost (returns poly-time ~log2(d^3) for LLL beta <= 2)."""
    if beta <= 2:
        return round(3.0 * math.log2(max(2, d)), 2)
    return 0.292 * beta + 16.4 + math.log2(8.0 * max(2, d))


def beta_solution(evaluate: Callable[[int], tuple[bool, int]]) -> tuple[int, int] | None:
    """Find a successful modeled blocksize using the original bounded search."""
    lo, hi = 2, BETA_LIMIT
    ok, d = evaluate(lo)
    if ok and lo <= d:
        return lo, d
    ok, _ = evaluate(hi)
    if not ok:
        return None
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        ok, _ = evaluate(mid)
        if ok:
            hi = mid
        else:
            lo = mid
    ok, d = evaluate(hi)
    return (hi, d) if ok and hi <= d else None


def primal_usvp(n: int, log2_q: float, sigma_e: float, sigma_s: float, max_m: int | None = None) -> dict:
    """Primal uSVP BKZ blocksize beta in [2, 3000] and BDGL16 / core-SVP costs."""
    zeta = max(1.0, sigma_e / sigma_s)
    log2_zeta = math.log2(zeta)
    log2_se = math.log2(sigma_e)
    if max_m is None:
        max_m = 2 * n

    def eval_beta(beta: int) -> tuple[bool, int]:
        log2_d0 = math.log2(delta0(beta))
        num = (n + 1) * log2_q - n * log2_zeta - log2_se
        if num <= 0:
            return True, n + 2
        d_opt = int(round(math.sqrt(num / log2_d0)))
        d = max(n + 2, min(n + max_m + 1, d_opt))
        m = d - n - 1
        lhs = log2_se + 0.5 * math.log2(beta)
        rhs = (2 * beta - d - 1) * log2_d0 + (m * log2_q + n * log2_zeta + log2_se) / d
        return lhs <= rhs, d

    solution = beta_solution(eval_beta)
    if solution is None:
        return {"status": "unavailable_within_search", "beta_limit": BETA_LIMIT}
    beta, d = solution

    bdgl16 = bkz_bdgl16_bits(beta, d)
    return {
        "status": "modeled_success",
        "beta": beta,
        "lattice_dim_d": d,
        "bdgl16_classical_bits": round(bdgl16, 2),
        "core_svp_classical_bits": round(0.292 * beta, 2),
        "core_svp_quantum_bits": round(0.265 * beta, 2),
    }


def dual_attack(n: int, log2_q: float, sigma_e: float, sigma_s: float, max_m: int | None = None) -> dict:
    """Standard dual BKZ distinguishing attack (finding short scaled dual vector with adv >= 1/2)."""
    zeta = max(1.0, sigma_e / sigma_s)
    log2_zeta = math.log2(zeta)
    log2_se = math.log2(sigma_e)
    # Distinguishing threshold: sigma_e * ||v|| / q <= sqrt(ln(2) / (2 pi^2)) => log2(thresh) ~ -2.419
    log2_thresh = 0.5 * math.log2(math.log(2.0) / (2.0 * math.pi * math.pi))
    if max_m is None:
        max_m = 2 * n

    def eval_beta(beta: int) -> tuple[bool, int]:
        log2_d0 = math.log2(delta0(beta))
        # Scaled dual lattice has dim d = m + n, det = q^n / zeta^n => log2(det^(1/d)) = n*(log2_q - log2_zeta)/d
        num = n * (log2_q - log2_zeta)
        if num <= 0:
            return True, n + 1
        d_opt = int(round(math.sqrt(num / log2_d0)))
        d = max(n + 1, min(n + max_m, d_opt))
        # Shortest vector norm ~ delta0(beta)^d * (q / zeta)^(n / d)
        log2_v = d * log2_d0 + (n * (log2_q - log2_zeta)) / d
        return (log2_se + log2_v - log2_q) <= log2_thresh, d

    solution = beta_solution(eval_beta)
    if solution is None:
        return {"status": "unavailable_within_search", "beta_limit": BETA_LIMIT}
    beta, d = solution

    bdgl16 = bkz_bdgl16_bits(beta, d)
    return {
        "status": "modeled_success",
        "beta": beta,
        "lattice_dim_d": d,
        "bdgl16_classical_bits": round(bdgl16, 2),
    }


def log2_comb(n: int, k: int) -> float:
    if k < 0 or k > n:
        return float("-inf")
    return (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)) / math.log(2.0)


def mitm_hybrid_sparse(n: int, log2_q: float, sigma_e: float, h: int, max_m: int | None = None) -> dict:
    """MITM-hybrid sparse-secret attack: split k guessed coordinates carrying w nonzeros (0 <= w <= h).

    Eliminates the zero-drop-only overestimate by allowing weight w > 0 in the MITM half while
    solving the remaining (n - k)-dim LWE instance (weight h - w) by primal uSVP.
    """
    best = None
    total_space_log2 = log2_comb(n, h)
    fracs = sorted(
        set([i / 20.0 for i in range(0, 20)] + [0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98])
    )
    for frac in fracs:
        k = int(round(frac * n))
        n_rem = n - k
        if n_rem < 64:
            continue
        # Sweep guessed weight w in [0, min(h, k)] (step 1 for small h <= 64)
        w_max = min(h, k)
        w_vals = range(0, w_max + 1) if h <= 64 else sorted(set(int(round(w_max * j / 24.0)) for j in range(25)))
        for w in w_vals:
            h_rem = h - w
            if h_rem > n_rem:
                continue
            # Probability a random split has exactly w nonzeros in the k guessed coords
            log2_p = log2_comb(k, w) + log2_comb(n_rem, h_rem) - total_space_log2
            # Square-root MITM cost to search weight-w ternary vectors in dim k
            mitm_bits = 0.5 * (log2_comb(k, w) + w) if w > 0 else 0.0
            # Remaining LWE instance of dim n_rem with weight h_rem
            if h_rem == 0:
                bkz_bits = 0.0
                beta = 2
            else:
                sigma_s = math.sqrt(h_rem / n_rem)
                usvp = primal_usvp(n_rem, log2_q, sigma_e, sigma_s, max_m=max_m)
                if usvp["status"] != "modeled_success":
                    continue
                bkz_bits = usvp["bdgl16_classical_bits"]
                beta = usvp["beta"]
            # Expected total cost across 1/p_split rerandomizations: log2((2^bkz + 2^mitm) / p_split)
            step_bits = max(bkz_bits, mitm_bits) + math.log2(1.0 + 2.0 ** (-abs(bkz_bits - mitm_bits)))
            total_bits = step_bits - log2_p
            cand = {
                "status": "modeled_success",
                "bdgl16_mitm_hybrid_bits": round(total_bits, 2),
                "guessed_coords_k": k,
                "guessed_weight_w": w,
                "remaining_dim": n_rem,
                "remaining_weight": h_rem,
                "beta": beta,
                "bkz_bits": round(bkz_bits, 2),
                "mitm_bits": round(mitm_bits, 2),
                "split_penalty_bits": round(-log2_p, 2),
            }
            if best is None or cand["bdgl16_mitm_hybrid_bits"] < best["bdgl16_mitm_hybrid_bits"]:
                best = cand
    return best if best is not None else {"status": "unavailable_within_search", "beta_limit": BETA_LIMIT}


def odlyzko_mitm_bits(n: int, h: int) -> float:
    """Pure square-root Odlyzko MITM estimate: 0.5 * log2(C(n, h) * 2^h)."""
    return round(0.5 * (log2_comb(n, h) + h), 2)


def is_dag(edges: list[list[str]]) -> bool:
    """Exact Kahn topological sort check matching Mollu.KeyGraphSecurity.IsTopoOrder."""
    nodes = set()
    for u, v in edges:
        nodes.add(u)
        nodes.add(v)
    indeg = {u: 0 for u in nodes}
    adj = {u: [] for u in nodes}
    for u, v in edges:
        adj[u].append(v)
        indeg[v] += 1
    queue = [u for u, d in indeg.items() if d == 0]
    visited = 0
    while queue:
        u = queue.pop()
        visited += 1
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)
    return visited == len(nodes)


def decision_exposures(inventory):
    """Realized ordinary-LWE inputs for the external check."""
    confirmation = inventory["confirmation"]
    return {
        "B011-018-native-one56-dense": screening_exposure(confirmation, "native", "dense"),
        "B016-018-asymmetric-grouped-mixed-dense": screening_exposure(confirmation, "grouped", "dense"),
        "B016-018-asymmetric-mixed-one-p-return-dense": screening_exposure(
            inventory["mixed-one-p"], "one-p-return-mixed-trace", "dense"),
        "B011-018-sparse-bridge-Q0P0": screening_exposure(confirmation, "grouped", "sparse"),
    }


def modeled_costs(primal, dual, hybrid=None, odlyzko=None):
    """Unavailable attacks never participate in the minimum."""
    costs = {}
    for name, estimate, field in [
        ("primal_usvp", primal, "bdgl16_classical_bits"),
        ("dual", dual, "bdgl16_classical_bits"),
        ("mitm_hybrid", hybrid, "bdgl16_mitm_hybrid_bits"),
    ]:
        if estimate and estimate["status"] == "modeled_success":
            costs[name] = estimate[field]
    if odlyzko is not None:
        costs["odlyzko_mitm"] = odlyzko
    return costs


def run_audit() -> dict:
    # Preserve the audited nominal-error model for comparison with 32726dc.
    # Receipt error parameters and aggregate convolution are recorded separately.
    sigma_e = 3.19
    inventory = load_inventory()
    decisions = decision_exposures(inventory)

    # Table 5.2 reports maximal modulus sizes for Category 128. The
    # difference from 128 is a local offset, not an observed attack-cost bias.
    calibration = []
    offsets = {}
    for n, lq in CALIBRATION_TABLE_5_2:
        label = f"Bossuat24 Table 5.2 N={n} Q={lq}"
        est_p = primal_usvp(n, lq, sigma_e, math.sqrt(2.0 / 3.0))
        est_d = dual_attack(n, lq, sigma_e, math.sqrt(2.0 / 3.0))
        best_est = min(modeled_costs(est_p, est_d).values())
        delta = round(best_est - 128.0, 2)
        offsets[n] = max(0.0, delta)
        calibration.append({
            "reference": label,
            "ring_degree": n,
            "log2_q": lq,
            "target_bits": 128.0,
            "primal_bdgl16_bits": est_p["bdgl16_classical_bits"],
            "dual_bdgl16_bits": est_d["bdgl16_classical_bits"],
            "best_bdgl16_bits": best_est,
            "delta_from_128": delta,
        })

    native = decisions["B011-018-native-one56-dense"]
    grouped = decisions["B016-018-asymmetric-grouped-mixed-dense"]
    sparse = decisions["B011-018-sparse-bridge-Q0P0"]
    historical = inventory["historical-two35"]
    b002, s002 = read_receipt("benchmarks/batch-002-refresh-m1-max.json")
    b004, s004 = read_receipt("benchmarks/batch-004-refresh-aux-42x42.json")
    b011, s011 = read_receipt("benchmarks/batch-011-asymmetric-refresh.json")
    p28 = next(profile["p"] for profile in b011["profiles"] if profile["basis_name"] == "p56-p28")
    dense_h = native["secret"]["hamming_weight"]
    sparse_h = sparse["secret"]["hamming_weight"]
    require_weights = (
        b002["secret_distribution"] == b004["secret_distribution"] == f"ring.Ternary{{P:0, H:{dense_h}}}"
        and b002["bootstrap_declared_default_secret_unused"] == "ring.Ternary{P:0, H:192}"
        and b011["dense_weight"] == grouped["secret"]["hamming_weight"] == dense_h
        and b011["sparse_weight"] == sparse_h
    )
    if not require_weights:
        raise ValueError("legacy and later target-secret descriptions disagree")
    # Keep the legacy model comparisons, but label the unused default
    # and illustrative nominal toy profiles as counterfactual.
    profile_specs = [
        {
            "id": "B002-refresh-two56-dense-H16384",
            "batch_scope": "Batches 002-006 timed refresh (dense fixed-weight H=16384)",
            "n": b002["ring_degree"],
            "basis": exact_basis(b002["bootstrap_q"], b002["bootstrap_p"]),
            "source": s002,
            "secret_h": dense_h,
            "cyclic_kdm": True,
            "note": "Exceeds Bossuat et al. 868-bit guideline by +26 bits",
        },
        {
            "id": "B002-refresh-two56-lattigo-H192",
            "batch_scope": "Counterfactual: substitute Batch 002's unused Lattigo default H=192",
            "n": b002["ring_degree"],
            "basis": exact_basis(b002["bootstrap_q"], b002["bootstrap_p"]),
            "source": s002,
            "secret_h": 192,
            "cyclic_kdm": True,
            "note": "Below 128 bits even under plain primal uSVP; sparser than uniform ternary",
        },
        {
            "id": "B004-refresh-two42-dense",
            "batch_scope": "Batch 004/007 two-42 auxiliary profile (realized prime sum)",
            "n": b004["ring_degree"],
            "basis": exact_basis(b004["bootstrap_q"], b004["bootstrap_p"]),
            "source": s004,
            "secret_h": dense_h,
            "cyclic_kdm": True,
            "note": "Borderline at 866 bits; requires external Sage MATZOV verification",
        },
        {
            "id": "B011-018-native-one56-dense",
            "batch_scope": "Native one-P, bound to the realized B016 confirmation manifest",
            "n": native["dimension"],
            "basis": native["basis"],
            "source": native["source"],
            "secret_h": dense_h,
            "cyclic_kdm": True,
            "note": "Above the local ordinary-LWE screening band. Joint KDM remains open.",
        },
        {
            "id": "B010-grouped-two35-dense",
            "batch_scope": "B010 switching-only two35 common key bank",
            "n": historical["dimension"],
            "basis": historical["basis"],
            "source": historical["source"],
            "secret_h": historical["secret"]["hamming_weight"],
            "cyclic_kdm": False,
            "note": "Historical two35 fixture bank with separate source and target streams, separate from later asymmetric refresh",
        },
        {
            "id": "B016-018-asymmetric-grouped-mixed-dense",
            "batch_scope": "Later grouped and mixed Trace, bound to realized full P0/P1 basis",
            "n": grouped["dimension"],
            "basis": grouped["basis"],
            "source": grouped["source"],
            "secret_h": dense_h,
            "cyclic_kdm": True,
            "note": "The grouped and mixed arms expose other banks recorded in the joint inventory",
        },
        {
            "id": "B011-p56-p28-dense",
            "batch_scope": "Batch 011 p56-p28 auxiliary profile",
            "n": b011["ring_degree"],
            "basis": exact_basis(b011["q"], p28),
            "source": s011,
            "secret_h": dense_h,
            "cyclic_kdm": True,
            "note": "Borderline in the local ordinary-LWE model",
        },
        {
            "id": "B011-018-sparse-bridge-Q0P0",
            "batch_scope": "Dense-to-sparse low bridge, bound to the realized B016 confirmation manifest",
            "n": sparse["dimension"],
            "basis": sparse["basis"],
            "source": sparse["source"],
            "secret_h": sparse_h,
            "max_m": sparse["dimension"],
            "cyclic_kdm": True,
            "note": "MITM-hybrid selects the local minimum. The two direct searches fail within their budgets.",
        },
        {
            "id": "COUNTEREXAMPLE-sparse-H32-at-full-QP",
            "batch_scope": "Falsifier: publishing sparse-target H=32 rows at full QP=838",
            "n": native["dimension"],
            "basis": native["basis"],
            "source": native["source"],
            "secret_h": sparse_h,
            "cyclic_kdm": True,
            "note": "Catastrophic sparse-secret MITM-hybrid collapse if encapsulation target modulus is raised",
        },
        {
            "id": "DEV-toy-LogN11-unit-test",
            "batch_scope": "Illustrative N=2048 toy model with nominal modulus",
            "n": 2048,
            "log2_qp": 850.0,
            "secret_h": 64,
            "max_m": 4096,
            "cyclic_kdm": True,
            "note": "Poly-time LLL-broken toy test profile; correctness-only",
        },
        {
            "id": "DEV-toy-LogN8-N256",
            "batch_scope": "Illustrative N=256 toy model with nominal modulus",
            "n": 256,
            "log2_qp": 200.0,
            "secret_h": 32,
            "max_m": 512,
            "cyclic_kdm": True,
            "note": "Poly-time LLL-broken toy test fixture; correctness-only",
        },
    ]

    audited_profiles = []
    for spec in profile_specs:
        n = spec["n"]
        basis = spec.get("basis")
        log2_qp = math.log2(int(basis["qp_decimal"])) if basis else spec["log2_qp"]
        max_m = spec.get("max_m", 2 * n)
        sigma_s = math.sqrt(spec["secret_h"] / n)
        usvp = primal_usvp(n, log2_qp, sigma_e, sigma_s, max_m=max_m)
        dual = dual_attack(n, log2_qp, sigma_e, sigma_s, max_m=max_m)
        if spec["secret_h"] <= 256:
            mitm_hyb = mitm_hybrid_sparse(n, log2_qp, sigma_e, spec["secret_h"], max_m=max_m)
            mitm = odlyzko_mitm_bits(n, spec["secret_h"])
        else:
            mitm_hyb = None
            mitm = None
        costs = modeled_costs(usvp, dual, mitm_hyb, mitm)
        selected = min(costs, key=costs.get) if costs else None
        best_raw = costs[selected] if selected is not None else None

        bias = offsets.get(n, 0.0)
        bias_adjusted = round(best_raw - bias, 2) if best_raw is not None else None
        if bias_adjusted is None:
            verdict = "unavailable_within_search"
        elif bias_adjusted >= 130.0:
            verdict = "clears_128_ordinary_lwe"
        elif bias_adjusted >= 127.0:
            verdict = "borderline_requires_sage_matzov"
        else:
            verdict = "fails_128_ordinary_lwe"

        audited_profiles.append({
            "id": spec["id"],
            "batch_scope": spec["batch_scope"],
            "ring_degree": spec["n"],
            "log2_qp": round(log2_qp, 12),
            "basis": basis,
            "basis_source": spec.get("source"),
            "sample_budget": max_m,
            "secret_weight_h": spec["secret_h"],
            "primal_usvp": usvp,
            "dual_attack": dual,
            "mitm_hybrid_sparse": mitm_hyb,
            "odlyzko_mitm_bits": mitm,
            "best_raw_bdgl16_bits": best_raw,
            "selected_attack": selected,
            "calibration_bias_adjusted_bits": bias_adjusted,
            "ordinary_lwe_verdict": verdict,
            "cyclic_kdm_exposure_modeled": spec["cyclic_kdm"],
            "note": spec["note"],
        })

    # 3. Key-switching graph acyclicity audit (mirroring Mollu/KeyGraphSecurity.lean + Batch 019 CI cycle)
    graphs = {
        "mollu_refresh_pipeline": {
            "edges": [["dense", "dense"], ["dense", "sparse"], ["sparse", "dense"]],
            "is_acyclic": is_dag([["dense", "dense"], ["dense", "sparse"], ["sparse", "dense"]]),
            "reduction_status": "Strict forward peeling is blocked. Joint circular/KDM exposure is unresolved.",
        },
        "ci_ckks_domain_switcher": {
            "edges": [["s_CI", "s_CI"], ["s_CI", "s_Std"], ["s_Std", "s_CI"], ["s_Std", "s_Std"]],
            "is_acyclic": is_dag([["s_CI", "s_CI"], ["s_CI", "s_Std"], ["s_Std", "s_CI"], ["s_Std", "s_Std"]]),
            "reduction_status": "Strict forward peeling is blocked. Joint circular/KDM exposure is unresolved.",
        },
        "forward_only_bridge": {
            "edges": [["dense", "sparse"]],
            "is_acyclic": is_dag([["dense", "sparse"]]),
            "reduction_status": "Admits a topological order. Telescoping requires assumed step bounds.",
        },
    }
    assert graphs["mollu_refresh_pipeline"]["is_acyclic"] is False
    assert graphs["ci_ckks_domain_switcher"]["is_acyclic"] is False
    assert graphs["forward_only_bridge"]["is_acyclic"] is True

    return {
        "batch": "022",
        "schema": "mollu-ordinary-lwe-screen/v2",
        "model": {
            "nominal_error_sigma": sigma_e,
            "scope": "Ordinary LWE triage under independent-sample assumptions; joint exposure, "
                     "aggregate error laws, ring correlations and KDM remain outside this cost model.",
            "offset_scope": "Difference from the Category 128 reference table is a heuristic offset, "
                            "not an observed exact attack cost, error bar, or conservative guarantee.",
            "calibration_reference": "https://cic.iacr.org/p/1/4/26/pdf#page=12",
        },
        "realized_inventories": inventory,
        "external_check_inputs": decisions,
        "calibration_bossuat2024_table52": calibration,
        "key_graph_acyclicity": graphs,
        "audited_profiles": audited_profiles,
    }


def check_replay(recorded, current, path=()):
    """Array/identity checks are exact. Computed bit columns use numerical regression."""
    if type(recorded) is not type(current):
        raise ValueError(f"type changed at {path}")
    if isinstance(recorded, dict):
        if recorded.keys() != current.keys():
            raise ValueError(f"fields changed at {path}")
        for key in recorded:
            check_replay(recorded[key], current[key], (*path, key))
    elif isinstance(recorded, list):
        if len(recorded) != len(current):
            raise ValueError(f"list size changed at {path}")
        for i, (left, right) in enumerate(zip(recorded, current, strict=True)):
            check_replay(left, right, (*path, i))
    elif isinstance(recorded, float):
        field = path[-1]
        # Costs are reported in hundredths of a bit. Half a reported
        # unit preserves the reported value without treating it as exact.
        tol = 0.005 if field.endswith("_bits") or field == "delta_from_128" else 0.0
        if field == "log2_qp":
            # The modulus is checked as an exact integer separately.
            tol = 2e-12
        if not math.isfinite(recorded) or not math.isfinite(current) or abs(recorded - current) > tol:
            raise ValueError(f"numeric regression at {path}: {recorded} vs {current}")
    elif recorded != current:
        raise ValueError(f"exact regression at {path}: {recorded} vs {current}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, nargs="?", const=DEFAULT_RECEIPT,
                        help="compare with the corrected receipt")
    args = parser.parse_args()
    result = run_audit()
    if args.check is not None:
        check_replay(json.loads(args.check.read_text()), result)
        print(f"verified exact exposure geometry and numeric regression against {args.check}")
    else:
        print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
