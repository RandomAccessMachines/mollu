"""Calibrated lattice-security audit and key-graph analysis for Batch 022 (SEC-01/05/06/07/08).

Addresses all independent review & cryptanalysis findings:
- Implements primal uSVP, dual BKZ distinguisher, sparse-secret MITM-hybrid (splitting weight w
  across k guessed coordinates, eliminating the >50-bit zero-drop overestimate), and Odlyzko MITM.
- Removes the fake `lo = 50` beta clamp so poly-time broken toy profiles report `beta = 2`.
- Calibrates against Bossuat et al. (ePrint 2024/463) Table 5.2 and explicitly reports BOTH raw
  BDGL16 gate-cost bits AND calibration-bias-adjusted bits (`-2.30` at N=32768).
- Audits all realized Mollu profiles from Batches 001–021 (including B002 H=192, two-42,
  native-one56, grouped-two35, p56-p28, sparse Q0*P0=96, full-QP sparse counterexample,
  toy N=256/2048/4096) and models the CI-CKKS `s_CI <-> s_Std` KDM 2-cycle.

Scope caveat: Does not replace full Sage `lattice-estimator` MATZOV dual-hybrid or Hou–Jiang
(ePrint 2026/366) ring-aware hybrid decoding on sparse secrets, and ordinary LWE bit-security
is strictly separate from circular/KDM assumptions.
"""

import json
import math
from pathlib import Path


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

    lo, hi = 2, 3000
    ok, d = eval_beta(lo)
    if ok:
        beta = lo
    else:
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            ok_mid, _ = eval_beta(mid)
            if ok_mid:
                hi = mid
            else:
                lo = mid
        beta = hi
        _, d = eval_beta(beta)

    bdgl16 = bkz_bdgl16_bits(beta, d)
    return {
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

    lo, hi = 2, 3000
    ok, d = eval_beta(lo)
    if ok:
        beta = lo
    else:
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            ok_mid, _ = eval_beta(mid)
            if ok_mid:
                hi = mid
            else:
                lo = mid
        beta = hi
        _, d = eval_beta(beta)

    bdgl16 = bkz_bdgl16_bits(beta, d)
    return {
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
                bkz_bits = usvp["bdgl16_classical_bits"]
                beta = usvp["beta"]
            # Expected total cost across 1/p_split rerandomizations: log2((2^bkz + 2^mitm) / p_split)
            step_bits = max(bkz_bits, mitm_bits) + math.log2(1.0 + 2.0 ** (-abs(bkz_bits - mitm_bits)))
            total_bits = step_bits - log2_p
            cand = {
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
    return best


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


def load_realized_bit_lengths() -> dict:
    """Read actual realized prime bit-lengths directly from Mollu's benchmark receipts."""
    root = Path(__file__).resolve().parent.parent
    b002 = json.loads((root / "benchmarks/batch-002-refresh-m1-max.json").read_text())
    b011 = json.loads((root / "benchmarks/batch-011-asymmetric-refresh.json").read_text())
    b004_42 = json.loads((root / "benchmarks/batch-004-refresh-aux-42x42.json").read_text())

    b002_q = sum(math.log2(q) for q in b002["bootstrap_q"])
    b002_p = sum(math.log2(p) for p in b002["bootstrap_p"])
    b011_q = sum(math.log2(q) for q in b011["q"])
    b011_q0 = math.log2(b011["q"][0])
    b011_profiles = {}
    for pr in b011["profiles"]:
        p_bits = sum(math.log2(p) for p in pr["p"])
        b011_profiles[pr["basis_name"]] = round(b011_q + p_bits, 3)

    b004_42_qp = round(
        sum(math.log2(q) for q in b004_42["bootstrap_q"]) + sum(math.log2(p) for p in b004_42["bootstrap_p"]),
        3,
    )

    return {
        "b002_n": b002["ring_degree"],
        "b002_log_qp": round(b002_q + b002_p, 3),
        "b004_two42_log_qp": b004_42_qp,
        "b011_n": b011["ring_degree"],
        "b011_dense_h": b011["dense_weight"],
        "b011_sparse_h": b011["sparse_weight"],
        "b011_q_bits": round(b011_q, 3),
        "b011_q0_bits": round(b011_q0, 3),
        "b011_profiles": b011_profiles,
    }


def run_audit() -> dict:
    sigma_e = 3.19
    realized = load_realized_bit_lengths()

    # 1. Calibration against Bossuat et al. (ePrint 2024/463) Table 5.2 (128-bit uniform ternary)
    calibration_refs = [
        ("Bossuat24 Table 5.2 N=4096 Q=109", 4096, 109.0),
        ("Bossuat24 Table 5.2 N=8192 Q=218", 8192, 218.0),
        ("Bossuat24 Table 5.2 N=16384 Q=438", 16384, 438.0),
        ("Bossuat24 Table 5.2 N=32768 Q=868", 32768, 868.0),
    ]
    calibration = []
    bias_by_n = {}
    for label, n, lq in calibration_refs:
        est_p = primal_usvp(n, lq, sigma_e, math.sqrt(2.0 / 3.0))
        est_d = dual_attack(n, lq, sigma_e, math.sqrt(2.0 / 3.0))
        best_est = min(est_p["bdgl16_classical_bits"], est_d["bdgl16_classical_bits"])
        delta = round(best_est - 128.0, 2)
        bias_by_n[n] = max(0.0, delta)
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

    # 2. Audit all realized Mollu profiles (including spec-required B002 H=192, two-42, toys)
    profile_specs = [
        {
            "id": "B002-refresh-two56-dense-H16384",
            "batch_scope": "Batches 002-006 timed refresh (dense fixed-weight H=16384)",
            "n": realized["b002_n"],
            "log2_qp": realized["b002_log_qp"],
            "secret_h": 16384,
            "max_m": 2 * realized["b002_n"],
            "cyclic_kdm": True,
            "note": "Exceeds Bossuat et al. 868-bit guideline by +26 bits",
        },
        {
            "id": "B002-refresh-two56-lattigo-H192",
            "batch_scope": "Batch 002 declared Lattigo default H=192 at QP=894",
            "n": realized["b002_n"],
            "log2_qp": realized["b002_log_qp"],
            "secret_h": 192,
            "max_m": 2 * realized["b002_n"],
            "cyclic_kdm": True,
            "note": "Below 128 bits even under plain primal uSVP; sparser than uniform ternary",
        },
        {
            "id": "B004-refresh-two42-dense",
            "batch_scope": "Batch 004/007 two-42 auxiliary profile (realized prime sum)",
            "n": realized["b002_n"],
            "log2_qp": realized["b004_two42_log_qp"],
            "secret_h": 16384,
            "max_m": 2 * realized["b002_n"],
            "cyclic_kdm": True,
            "note": "Borderline at 866 bits; requires external Sage MATZOV verification",
        },
        {
            "id": "B011-018-native-one56-dense",
            "batch_scope": "Batches 011-018 native one-56 full-ring refresh",
            "n": realized["b011_n"],
            "log2_qp": realized["b011_profiles"]["native-one56"],
            "secret_h": realized["b011_dense_h"],
            "max_m": 2 * realized["b011_n"],
            "cyclic_kdm": True,
            "note": "Clears 128-bit ordinary LWE even after -2.30b bias adjustment; KDM open",
        },
        {
            "id": "B010-018-grouped-two35-mixed-dense",
            "batch_scope": "Batches 010-018 grouped two-35 / mixed Trace (max QP across bases)",
            "n": realized["b011_n"],
            "log2_qp": round(realized["b011_q_bits"] + 70.0, 3),
            "secret_h": realized["b011_dense_h"],
            "max_m": 2 * realized["b011_n"],
            "cyclic_kdm": True,
            "note": "Clears 128-bit ordinary LWE after bias adjustment; multi-basis joint exposure open",
        },
        {
            "id": "B011-p56-p28-dense",
            "batch_scope": "Batch 011 p56-p28 auxiliary profile",
            "n": realized["b011_n"],
            "log2_qp": realized["b011_profiles"]["p56-p28"],
            "secret_h": realized["b011_dense_h"],
            "max_m": 2 * realized["b011_n"],
            "cyclic_kdm": True,
            "note": "Borderline after -2.30b bias adjustment (~128.3b); do not treat as comfortably >=128b without Sage MATZOV",
        },
        {
            "id": "B011-018-sparse-bridge-Q0P0",
            "batch_scope": "Batches 011-018 dense-to-sparse encapsulation row at Q0*P0=96b",
            "n": realized["b011_n"],
            "log2_qp": round(realized["b011_q0_bits"] + 56.0, 3),
            "secret_h": realized["b011_sparse_h"],
            "max_m": realized["b011_n"],
            "cyclic_kdm": True,
            "note": "MITM-hybrid cuts estimate from 193.7b (zero-drop) to ~141-167b; Hou-Jiang ring-aware dual-hybrid remains required check",
        },
        {
            "id": "COUNTEREXAMPLE-sparse-H32-at-full-QP",
            "batch_scope": "Falsifier: publishing sparse-target H=32 rows at full QP=838",
            "n": realized["b011_n"],
            "log2_qp": realized["b011_profiles"]["native-one56"],
            "secret_h": realized["b011_sparse_h"],
            "max_m": 2 * realized["b011_n"],
            "cyclic_kdm": True,
            "note": "Catastrophic sparse-secret MITM-hybrid collapse if encapsulation target modulus is raised",
        },
        {
            "id": "DEV-toy-LogN11-unit-test",
            "batch_scope": "Batches 019-021 reduced-ring CI/precision Go test profile (LogN=11)",
            "n": 2048,
            "log2_qp": 850.0,
            "secret_h": 64,
            "max_m": 4096,
            "cyclic_kdm": True,
            "note": "Poly-time LLL-broken toy test profile; correctness-only",
        },
        {
            "id": "DEV-toy-LogN8-N256",
            "batch_scope": "Small-ring N=256 differential test fixture",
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
        sigma_s = math.sqrt(spec["secret_h"] / spec["n"])
        usvp = primal_usvp(spec["n"], spec["log2_qp"], sigma_e, sigma_s, max_m=spec["max_m"])
        dual = dual_attack(spec["n"], spec["log2_qp"], sigma_e, sigma_s, max_m=spec["max_m"])
        if spec["secret_h"] <= 256:
            mitm_hyb = mitm_hybrid_sparse(
                spec["n"], spec["log2_qp"], sigma_e, spec["secret_h"], max_m=spec["max_m"]
            )
            mitm = odlyzko_mitm_bits(spec["n"], spec["secret_h"])
            best_raw = min(
                usvp["bdgl16_classical_bits"],
                dual["bdgl16_classical_bits"],
                mitm_hyb["bdgl16_mitm_hybrid_bits"],
                mitm,
            )
        else:
            mitm_hyb = None
            mitm = None
            best_raw = min(usvp["bdgl16_classical_bits"], dual["bdgl16_classical_bits"])

        bias = bias_by_n.get(spec["n"], 0.0)
        bias_adjusted = round(best_raw - bias, 2)
        if bias_adjusted >= 130.0:
            verdict = "clears_128_ordinary_lwe"
        elif bias_adjusted >= 127.0:
            verdict = "borderline_requires_sage_matzov"
        else:
            verdict = "fails_128_ordinary_lwe"

        audited_profiles.append({
            "id": spec["id"],
            "batch_scope": spec["batch_scope"],
            "ring_degree": spec["n"],
            "log2_qp": spec["log2_qp"],
            "secret_weight_h": spec["secret_h"],
            "primal_usvp": usvp,
            "dual_attack": dual,
            "mitm_hybrid_sparse": mitm_hyb,
            "odlyzko_mitm_bits": mitm,
            "best_raw_bdgl16_bits": round(best_raw, 2),
            "calibration_bias_adjusted_bits": bias_adjusted,
            "ordinary_lwe_verdict": verdict,
            "requires_kdm_or_circular_assumption": spec["cyclic_kdm"],
            "note": spec["note"],
        })

    # 3. Key-switching graph acyclicity audit (mirroring Mollu/KeyGraphSecurity.lean + Batch 019 CI cycle)
    graphs = {
        "mollu_refresh_pipeline": {
            "edges": [["dense", "dense"], ["dense", "sparse"], ["sparse", "dense"]],
            "is_acyclic": is_dag([["dense", "dense"], ["dense", "sparse"], ["sparse", "dense"]]),
            "reduction_status": "Requires circular/KDM assumption (self-loops + dense<->sparse 2-cycle)",
        },
        "ci_ckks_domain_switcher": {
            "edges": [["s_CI", "s_CI"], ["s_CI", "s_Std"], ["s_Std", "s_CI"], ["s_Std", "s_Std"]],
            "is_acyclic": is_dag([["s_CI", "s_CI"], ["s_CI", "s_Std"], ["s_Std", "s_CI"], ["s_Std", "s_Std"]]),
            "reduction_status": "Requires circular/KDM assumption (adds s_CI<->s_Std domain-switching 2-cycle)",
        },
        "forward_only_bridge": {
            "edges": [["dense", "sparse"]],
            "is_acyclic": is_dag([["dense", "sparse"]]),
            "reduction_status": "Admits topological hybrid peeling under standard RLWE + IND-CPA",
        },
    }
    assert graphs["mollu_refresh_pipeline"]["is_acyclic"] is False
    assert graphs["ci_ckks_domain_switcher"]["is_acyclic"] is False
    assert graphs["forward_only_bridge"]["is_acyclic"] is True

    return {
        "batch": "022",
        "calibration_bossuat2024_table52": calibration,
        "key_graph_acyclicity": graphs,
        "audited_profiles": audited_profiles,
    }


def main():
    print(json.dumps(run_audit(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
