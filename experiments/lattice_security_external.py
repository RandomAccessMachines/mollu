"""Run bounded external ordinary-LWE checks of the realized refresh exposures."""

import argparse
import contextlib
import io
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys

from experiments.lattice_security_audit import decision_exposures
from experiments.security_exposure import load_inventory


ESTIMATOR_REVISION = "67e4e7d7f658b572128c22698a0fb6226e1e8358"
ATTACKS = ("primal_usvp", "primal_bdd", "dual", "dual_hybrid")
ATTACK_SECONDS = 15
THREAD_LIMITS = {name: "1" for name in (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
)}


def verify_checkout(checkout):
    args = ["git", "-C", str(checkout)]
    revision = subprocess.check_output([*args, "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output([*args, "status", "--porcelain"], text=True).strip()
    if revision != ESTIMATOR_REVISION or dirty:
        raise ValueError("expected a clean checkout of the pinned lattice-estimator")
    return revision


def estimate_one(checkout, profile, attack):
    sys.path.insert(0, str(checkout))
    from estimator import LWE, ND, RC
    from sage.all import ZZ, log, oo

    n = profile["dimension"]
    h = profile["secret"]["hamming_weight"]
    m = profile["ordinary_error_rows"] * n
    secret = ND.SparseBinomial(1, h, n)
    if math.comb(5, 2) * 2**2 != ND.SparseBinomial(1, 2, 5).support_size():
        raise ValueError("unexpected SparseBinomial support")
    noise = ND.DiscreteGaussian(profile["row_error"]["Sigma"])
    param = LWE.Parameters(n=n, q=ZZ(profile["basis"]["qp_decimal"]), Xs=secret, Xe=noise, m=m)
    # The attack models use nominal moments. This is not an exact sampler
    # for Lattigo's bounded rounded Gaussian.
    param.Xe.bounds = (-19, 19)
    opts = {"red_cost_model": RC.MATZOV}
    if attack.startswith("primal_"):
        opts["red_shape_model"] = "gsa"

    log_output = io.StringIO()
    with contextlib.redirect_stdout(log_output), contextlib.redirect_stderr(log_output):
        try:
            cost = getattr(LWE, attack)(param, **opts)
        except NotImplementedError as exc:
            return {"status": "unsupported", "exception": type(exc).__name__, "message": str(exc),
                    "estimator_log": log_output.getvalue()}
        except Exception as exc:
            return {"status": "error", "exception": type(exc).__name__, "message": str(exc),
                    "estimator_log": log_output.getvalue()}
    raw = {k: str(v) for k, v in cost.items() if k != "problem"}
    # Infinity also means no finite estimate was obtained for this model.
    rop = cost["rop"]
    bits = float(log(rop, 2)) if 0 < rop < oo else None
    if bits is not None and not math.isfinite(bits):
        bits = None
    return {"status": "complete" if bits is not None else "no_finite_cost",
            "log2_rop": bits, "raw": raw, "estimator_log": log_output.getvalue()}


def external_receipt(checkout):
    import scipy
    from sage.version import version as sage_version

    verify_checkout(checkout)
    result = {
        "schema": "mollu-external-ordinary-lwe-check/v1",
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "sage": sage_version,
            "scipy": scipy.__version__,
            "thread_limits": THREAD_LIMITS,
        },
        "estimator": "https://github.com/malb/lattice-estimator",
        "revision": ESTIMATOR_REVISION,
        "red_cost_model": "RC.MATZOV",
        "primal_shape": "GSA",
        "attacks": list(ATTACKS),
        "stop_budget": {"seconds_per_attack": ATTACK_SECONDS,
                        "seconds_per_profile": ATTACK_SECONDS * len(ATTACKS)},
        "sample_model": (
            "Each ordinary-error row supplies N scalar samples at the largest single basis for "
            "the unknown target secret. They are treated as independent only in this screening "
            "model. No aggregate returns, other bases, or ring-dependent samples are modeled jointly."
        ),
        "target_law": "SparseBinomial(eta=1, hw=H, n=N), uniform H-element support and independent signs",
        "error_model": "Nominal discrete Gaussian, sigma=3.2, declared support [-19,19]. "
                       "A moment-based surrogate for the Lattigo sampler.",
        "outside_model": "Ring-aware hybrid, joint related-key/KDM exposure and aggregate convolution.",
        "profiles": {},
    }
    for name, profile in decision_exposures(load_inventory()).items():
        attacks = {}
        result["profiles"][name] = {
            "input": profile, "nominal_independent_scalar_samples": profile["ordinary_error_rows"] * profile["dimension"],
            "attacks": attacks,
        }
        for attack in ATTACKS:
            command = [sys.executable, "-B", "-m", "experiments.lattice_security_external",
                       str(checkout), "--one", name, attack]
            try:
                child = subprocess.run(command, env={**os.environ, **THREAD_LIMITS}, text=True,
                                       capture_output=True, timeout=ATTACK_SECONDS)
            except subprocess.TimeoutExpired:
                attacks[attack] = {"status": "timeout"}
                continue
            if child.returncode:
                attacks[attack] = {"status": "error", "returncode": child.returncode,
                                   "stdout": child.stdout, "stderr": child.stderr}
                continue
            attacks[attack] = json.loads(child.stdout)
            if child.stderr:
                attacks[attack]["stderr"] = child.stderr
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, help="clean checkout at the pinned estimator revision")
    parser.add_argument("--one", nargs=2, metavar=("PROFILE", "ATTACK"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    checkout = args.checkout.resolve()
    if args.one:
        name, attack = args.one
        if attack not in ATTACKS:
            parser.error(f"unknown attack {attack}")
        profiles = decision_exposures(load_inventory())
        result = estimate_one(checkout, profiles[name], attack)
    else:
        result = external_receipt(checkout)
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
