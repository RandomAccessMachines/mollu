"""Bounded, public-profile ordinary-LWE screen of the realized B322 arms."""

import argparse
import contextlib
import gzip
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys

from experiments import b241_lwe_screen as donor
from experiments import stories_b314_security_fairness as b314
from experiments import replay_b322_n8192_live_square as b322
from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.projected_trace_storage_screen import prime64


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "benchmarks/batch-322-n8192-live-square-client/f6cdb371-b9bb-47ae-a60f-7e8264fdc934"
SPEC = ROOT / "research/batches/335-n8192-ordinary-lwe-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-335-n8192-ordinary-lwe.json"
N, TIMEOUT = 8192, 18
ARMS = ("bgv_sparse", "ci")
CAPS = {"one_coefficient_per_mask": 64, "all_correlated_rows_as_iid": 64*N}
ATTACKS = ("primal_usvp", "dual")
CAP_NAMES = ("standard_signed_mask", "ci_doubled_nonconstant_mask")
ENV = {**donor.ENV, "PYTHONDONTWRITEBYTECODE": "1"}


def pinned(path, digest):
    blob = path.read_bytes()
    require(sha256(blob).hexdigest() == digest, f"changed B335 input {path.name}")
    return strict_json(gzip.decompress(blob) if path.suffix == ".gz" else blob)


def profiles():
    benchmarks = ROOT / "benchmarks"
    pins = {
        BUNDLE / "campaign.json": "d565348f1ed347e60a6808d397cf6d66179ba8a9bce7a7715985fa8980c161d1",
        BUNDLE / "summary.json": "c8b39d5a7698a67814f2e31929829be25debe8f4bc90617f8c22f5009b1f0023",
        benchmarks / "batch-319-ci-n8192-native-raw.json.gz": "429ec29bcc476634f0848470d563eb8afb0a6f50e9436e49c3bb406ce0c0e088",
        benchmarks / "batch-321-bgv-native-sparse-raw.json.gz": "4480c9d3303a782bc1ba9f40925ac5e155c3888d8ec4f313e93e43b5f560170f",
        b314.RECEIPT: "741a864f5e913d83cde644fdae2e2c4d45b20cf2ac05434f552b9d91ddf7eb24",
        benchmarks / "batch-241-early-bgv-transaction/ordinary-lwe.json":
            "fc1e9659129b5bc3dd0a2baaf70730d5dbf9f7dd4fb79bc3ad2da20aed912e60",
    }
    (campaign, summary, ci, bgv, projected, old) = [pinned(p, h) for p, h in pins.items()]
    selected = {"bgv_sparse": bgv, "ci": ci}
    source = "1995caf47455bc49ba340f18aafca9d852f0dc23"
    provenance = summary["provenance"]
    require(provenance["campaign_sha256"] == pins[BUNDLE / "campaign.json"]
            and provenance["run_uuid"] == campaign["execution"]["run_uuid"] == BUNDLE.name
            and provenance["eligibility"]["timing_eligibility"] == "eligible"
            and campaign["accepted"] is True and campaign["execution_complete"] is True
            and campaign["schema"] == b322.SCHEMA and campaign["compiled_source_revision"] == source
            and provenance["source_revision"] == source and len(campaign["blocks"]) == summary["completed_blocks"] == 12,
            "B322 archived eligible source binding")
    require(projected["coefficient_projection_fixture"] == b314.projection_fixture()
            and old["estimator_revision"] == donor.REV and old["red_cost_model"] == "RC.MATZOV",
            "B314 projection or B241 convention changed")

    by_arm, key_receipts = {}, set()
    for block in campaign["blocks"]:
        require(sorted(a["arm"] for a in block["arms"]) == ["bgv_repeated", "bgv_sparse", "ci"],
                "B322 recorded all benchmark arms")
        for a in block["arms"]:
            for stage in ("sample", "warmup"):
                row = a[stage]
                require(row["client_key_distinct"] and row["passed"] and row["key_sha256"] not in key_receipts,
                        "a request reused a client secret across the campaign")
                key_receipts.add(row["key_sha256"])
            arm = a["arm"]
            if arm not in ARMS:
                continue
            q, q_score, q_square = a["q"], a["score_frame_q"], a["square_frame_q"]
            qualifiers = selected[arm]
            qualification_q = qualifiers["frame_binding"]["q"] if arm == "ci" else qualifiers["q"]
            ring_profile, order = ("ConjugateInvariant", 4*N) if arm == "ci" else ("Standard", 2*N)
            sampler = {"Type": "Ternary", "P": 2/3}
            error = {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}
            require(a["profile"] == b322.PROFILES[arm].name and q == qualification_q == list(b322.PROFILES[arm].q)
                    and a["ring"] == qualifiers["ring"] == ring_profile
                    and a["ntt_order"] == qualifiers["ntt_order"] == order
                    and a["ring_degree"] == qualifiers["ring_degree"] == N and not a["p"] and not qualifiers["p"]
                    and a["evaluation_key_bytes"] == qualifiers["evaluation_key_bytes"] == 0
                    and a["secret"] == qualifiers["secret"] == sampler and a["error"] == qualifiers["error"] == error
                    and qualifiers["qualified"] is True and qualifiers["status"] == "complete",
                    "B322 profile differs from its native qualification")
            require(type(q) is list and len(set(q)) == len(q) and all(
                type(x) is int and x % order == 1 and prime64(x) for x in q)
                and q_square == q[:-2] and q_score == q[:-3], "unexpected exact full-Q geometry")
            width = sum((x-1).bit_length() for x in q)
            per_poly_msg = 2*N*width//8
            count, rem = divmod(a["sample"]["request_bytes"]-32, per_poly_msg)
            require((count, rem) == (64, 0) and all(
                tuple(a[stage][k] for k in ("request_bytes", "reply_bytes", "square_reply_bytes")) == b322.packet_sizes(arm)
                for stage in ("sample", "warmup")), "a frame changed its ciphertext count or level")
            modulus = math.prod(q)
            candidate = {"profile": a["profile"], "ring": ring_profile, "ring_coefficient_rank": N,
                         "ordered_q": q, "computed_modulus_integer": str(modulus), "log2_q": math.log2(modulus),
                         "p": [], "public_encryption_keys": 0, "evaluation_keys": 0, "symmetric_ring_masks_per_secret": count,
                         "request_bytes": a["sample"]["request_bytes"], "secret": sampler, "error": error,
                         "reply_q_prefixes": [q_score, q_square], "diagnostic_plaintext_slots": a["message_slots"],
                         "qualifying_source_revision": qualifiers["source_revision"],
                         "constant_coefficient_projection": CAP_NAMES[1 if arm == "ci" else 0]}
            require(arm not in by_arm or by_arm[arm] == candidate, "request parameter profile changed under the same arm")
            by_arm[arm] = candidate
    require(len(key_receipts) == campaign["client_context_count"] == 72 and set(by_arm) == set(ARMS), "fresh contexts missing")
    return {
        "schema": "mollu/batch-335/ordinary-lwe-screen/v1",
        "campaign_revision": source, "campaign_run_uuid": BUNDLE.name, "bound_campaign_client_contexts": len(key_receipts),
        "input_sha256": {str(p.relative_to(ROOT)): h for p, h in pins.items()},
        "spec_sha256": file_sha256(SPEC), "driver_sha256": file_sha256(Path(__file__)),
        "profiles": by_arm, "estimator_revision": donor.REV, "attack_roster": list(ATTACKS),
        "sample_caps": CAPS, "cost_model": "RC.MATZOV",
        "shape_model_primal": "GSA", "direct_dual_success_probability": 0.99, "timeout_seconds": TIMEOUT,
    }


def run_one(checkout, profile, m, attack):
    sys.path.insert(0, str(checkout))
    from estimator import LWE, ND, RC
    from sage.all import ZZ, log, oo

    require(attack in ATTACKS and m in CAPS.values(), "unexpected attack envelope")
    secret = ND.Uniform(-1, 1, n=N)
    require(secret.bounds == (-1, 1) and abs(float(secret.stddev)**2-2/3) < 1e-15, "unmatched ternary model")
    noise = ND.DiscreteGaussian(profile["error"]["Sigma"])
    noise.bounds = (-19, 19)
    params = LWE.Parameters(n=N, q=ZZ(profile["computed_modulus_integer"]), Xs=secret, Xe=noise, m=m)
    opts = {"red_cost_model": RC.MATZOV}
    if attack == "primal_usvp":
        opts["red_shape_model"] = "gsa"
    else:
        opts["success_probability"] = 0.99
    capture = io.StringIO()
    with contextlib.redirect_stdout(capture), contextlib.redirect_stderr(capture):
        try:
            result = getattr(LWE, attack)(params, **opts)
        except Exception as exc:
            return {"status": "estimator_error", "type": type(exc).__name__, "message": str(exc), "log": capture.getvalue()}
    raw = {k: str(v) for k, v in result.items() if k != "problem"}
    output = {"raw": raw, "log": capture.getvalue()}
    estimate = result["rop"]
    if not 0 < estimate < oo:
        return {"status": "no_finite_cost", **output}
    d, beta = result.get("d"), result.get("beta")
    if d is not None and (d <= 0 or beta is not None and (beta <= 0 or beta > d)):
        return {"status": "incompatible_reported_shape", **output}
    if (attack == "primal_usvp" and (d is None or d > N + m + 1)) or (
            attack == "dual" and result.get("m") is not None and result["m"] > m):
        return {"status": "incompatible_sample_use", **output}
    bits = float(log(estimate, 2))
    if not math.isfinite(bits):
        return {"status": "no_finite_cost", **output}
    return {"status": "complete", "log2_rop": bits, **output}


def rollout(checkout, source):
    import scipy
    from sage.version import version as sage_version

    require(os.environ.get("PYTHONDONTWRITEBYTECODE") == "1" and os.environ.get("DOT_SAGE"),
            "run Sage with an isolated cache and a read-only estimator checkout")
    git = ["git", "-C", str(checkout)]
    require(subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() == donor.REV
            and not subprocess.check_output([*git, "status", "--porcelain"], text=True).strip(),
            "unexpected pinned external estimator revision")
    work = {}
    for arm in ARMS:
        work[arm] = {}
        for label, m in CAPS.items():
            work[arm][label] = {}
            for attack in ATTACKS:
                args = [sys.executable, "-B", "-m", "experiments.b335_lwe_screen", str(checkout),
                        "--child", attack, str(m)]
                try:
                    result = subprocess.run(args, input=json.dumps(source["profiles"][arm]), timeout=TIMEOUT,
                                            text=True, capture_output=True, env={**os.environ, **ENV})
                except subprocess.TimeoutExpired as exc:
                    record = {"status": "timeout", "stdout": (exc.stdout or b"").decode(errors="replace"),
                              "stderr": (exc.stderr or b"").decode(errors="replace")}
                else:
                    if result.returncode != 0:
                        record = {"status": "process_error", "returncode": result.returncode,
                                  "stdout": result.stdout, "stderr": result.stderr}
                    else:
                        record = strict_json(result.stdout)
                        if result.stderr:
                            record["stderr"] = result.stderr
                work[arm][label][attack] = record
                print(arm, label, attack, record["status"], record.get("log2_rop"), file=sys.stderr, flush=True)
    return {**source, "environment": {"python": sys.version.split()[0], "sage": sage_version, "scipy": scipy.__version__,
                                    "platform": platform.platform(), "limits": ENV}, "results": work}


def verify(source):
    artifact = strict_json(ARCHIVE.read_bytes())
    require(all(artifact[k] == v for k, v in source.items()), "archived B335 public profile mismatch")
    require(set(artifact["results"]) == set(ARMS), "missing B335 profiles from receipt")
    for entry in artifact["results"].values():
        require(set(entry) == set(CAPS), "missing independent or surrogate cap")
        for round_ in entry.values():
            require(set(round_) == set(ATTACKS), "missing frozen attack")
            for outcome in round_.values():
                bits = outcome.get("log2_rop")
                require((outcome["status"] == "complete") == (bits is not None and math.isfinite(bits)),
                        "an unavailable attack was assigned finite cost")
    print(f"Verified {ARCHIVE.relative_to(ROOT)} and its bound public profiles")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path, nargs="?")
    parser.add_argument("--child", nargs=2, help=argparse.SUPPRESS)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify(profiles())
    elif args.child:
        attack, m = args.child
        print(json.dumps(run_one(args.checkout, strict_json(sys.stdin.read()), int(m), attack), allow_nan=False))
    else:
        require(args.checkout is not None, "supply the pinned external estimator checkout")
        print(json.dumps(rollout(args.checkout.resolve(), profiles()), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
