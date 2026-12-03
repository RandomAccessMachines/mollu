"""Bounded, pinned ordinary-LWE comparison of the public B241 request profiles."""

import argparse
import contextlib
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys


REV = "67e4e7d7f658b572128c22698a0fb6226e1e8358"
SRC = "3e0adc599e536b26d90309fb5ec04215ff22e032"
CAMPAIGN_SHA256 = "8bfc0fe2878a5eeca6088322baf895b2cc146c675cbd7a569dccd3c31d4518eb"
ATTACKS = ("primal_usvp", "primal_bdd", "dual", "dual_hybrid")
TIMEOUT = 9
N = 4096
ENV = {name: "1" for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                              "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}


def profiles(path):
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != CAMPAIGN_SHA256:
        raise ValueError("expected the archived, observer-bound B241 campaign")
    data = json.loads(raw)
    if data["schema"] != "mollu/batch-241/classifier-early-bgv/v1" or data["compiled_source_revision"] != SRC or not data["accepted"]:
        raise ValueError("expected the exact eligible B241 campaign source")
    if len(data["blocks"]) != 12:
        raise ValueError("missing audited key blocks")
    expected = {"A": "bgv-n4096-106-drop", "B": "std-n4096-two-drops", "C": "bgv-100-early-packed"}
    by_arm = {}
    for block in data["blocks"]:
        if sorted(a["arm"] for a in block["arms"]) != list(expected):
            raise ValueError("missing profile arm")
        for a in block["arms"]:
            name, q, p = a["arm"], a["q"], a["p"]
            if a["profile"] != expected[name] or a["key_bytes"] != 0 or p or len(a["samples"]) != 2:
                raise ValueError("unexpected exposure or profile")
            if a["secret"] != {"Type": "Ternary", "P": 2/3} or a["error"] != {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}:
                raise ValueError("unexpected secret or noise law")
            if any(type(limb) != int or limb % (2*N) != 1 for limb in q) or len(set(q)) != len(q):
                raise ValueError("unexpected exact ordered primes")
            result = {"profile": a["profile"], "ordered_q": q, "p": [], "computed_modulus_integer": str(math.prod(q)),
                      "log2_q": math.log2(math.prod(q)), "secret": a["secret"], "error": a["error"]}
            if name in by_arm and by_arm[name] != result:
                raise ValueError("profile varies across audited fresh key blocks")
            by_arm[name] = result
    return {"campaign_sha256": digest, "compiled_source_revision": SRC,
            "run_uuid": data["execution"]["run_uuid"], "profiles": dict(sorted(by_arm.items()))}


def estimate(checkout, profile, m, attack):
    sys.path.insert(0, str(checkout))
    from estimator import LWE, ND, RC
    from sage.all import ZZ, log, oo

    error = ND.DiscreteGaussian(profile["error"]["Sigma"])
    error.bounds = (-19, 19)
    secret = ND.Uniform(-1, 1, n=N)
    if secret.bounds != (-1, 1) or abs(float(secret.stddev)**2-2/3) > 1e-15:
        raise ValueError("unexpected IID ternary estimator representation")
    params = LWE.Parameters(n=N, q=ZZ(profile["computed_modulus_integer"]), Xs=secret, Xe=error, m=m)
    opts = {"red_cost_model": RC.MATZOV}
    if attack.startswith("primal_"):
        opts["red_shape_model"] = "gsa"
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
        try:
            cost = getattr(LWE, attack)(params, **opts)
        except Exception as err:
            status = "unsupported" if isinstance(err, NotImplementedError) else "estimator_error"
            return {"status": status, "exception": type(err).__name__, "message": str(err), "log": captured.getvalue()}
    rop = cost["rop"]
    bits = float(log(rop, 2)) if 0 < rop < oo else None
    if bits is not None and not math.isfinite(bits):
        bits = None
    return {"status": "complete" if bits is not None else "no_finite_cost", "log2_rop": bits,
            "raw": {k: str(v) for k, v in cost.items() if k != "problem"}, "log": captured.getvalue()}


def run(args, source):
    import scipy
    from sage.version import version as sage_version

    git = ["git", "-C", str(args.checkout)]
    rev = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
    changes = subprocess.check_output([*git, "status", "--porcelain"], text=True).strip()
    if rev != REV or changes:
        raise ValueError("expected the pinned clean local estimator checkout")
    result = {**source, "schema": "mollu/batch-241/ordinary-lwe-screen/v1", "dimension": N,
              "ring": "standard negacyclic", "generator": "64 symmetric full-Q ring encryptions per request, no public or evaluation keys",
              "secret_model": "ND.Uniform(-1,1,n=4096), IID uniform ternary, variance 2/3",
              "error_model": "ND.DiscreteGaussian(3.2), nominal moments, declared integer support [-19,19]",
              "sample_model": "One or two complete requests per key. The estimates treat all 4096 signed negacyclic coefficient rows per request ciphertext as IID, a surrogate. One fixed coefficient row per ring ciphertext gives 64 or 128 samples with independent uniform masks across ring encryptions and is not estimated here. Native benchmark warmup is a third request outside the comparison's exposure model.",
              "scope": "Known-message ordinary-LWE classical attack cost screen, excluding ring-aware and joint dependency analysis, active and circuit privacy questions, and any concrete security certificate.",
              "environment": {"platform": platform.platform(), "python": platform.python_version(), "sage": sage_version,
                              "scipy": scipy.__version__, "thread_limits": ENV},
              "estimator_revision": rev, "estimator_url": "https://github.com/malb/lattice-estimator",
              "red_cost_model": "RC.MATZOV", "primal_shape_model": "GSA", "timeout_seconds_per_attack": TIMEOUT,
              "attacks": list(ATTACKS), "results": {}}
    for arm in result["profiles"]:
        result["results"][arm] = {}
        for requests in (1, 2):
            m = N*64*requests
            attacks = {}
            for attack in ATTACKS:
                command = [sys.executable, "-B", str(Path(__file__).resolve()), str(args.campaign), str(args.checkout),
                           "--one", arm, str(m), attack]
                try:
                    child = subprocess.run(command, env={**os.environ, **ENV}, text=True, capture_output=True, timeout=TIMEOUT)
                except subprocess.TimeoutExpired:
                    attacks[attack] = {"status": "timeout"}
                    continue
                if child.returncode:
                    attacks[attack] = {"status": "error", "returncode": child.returncode, "stdout": child.stdout, "stderr": child.stderr}
                else:
                    attacks[attack] = json.loads(child.stdout)
                    if child.stderr:
                        attacks[attack]["stderr"] = child.stderr
            result["results"][arm][str(requests)] = {"ring_encryptions": 64*requests,
                                                   "nominal_independent_scalar_samples": m, "attacks": attacks}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--one", nargs=3, help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.campaign, args.checkout = args.campaign.resolve(), args.checkout.resolve()
    data = profiles(args.campaign)
    if args.one:
        arm, m, attack = args.one
        print(json.dumps(estimate(args.checkout, data["profiles"][arm], int(m), attack), allow_nan=False))
    else:
        print(json.dumps(run(args, data), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
