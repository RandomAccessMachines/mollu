"""Bind security screening inputs to the actual issued refresh inventories."""

from hashlib import sha256
import json
import math
from pathlib import Path
import re

from experiments.key_prefix_oracle import audit_projected_bank, deployment_bases
from experiments.replay_batch015_review import audit_manifest, expected_bases, require


ROOT = Path(__file__).resolve().parents[1]
CAMPAIGNS = {
    "confirmation": "benchmarks/batch-016-frozen-confirmation/campaign.json",
    "mixed-one-p": "benchmarks/batch-016-mixed-one-p-retry-interference/campaign.json",
    "cap-one-p": "benchmarks/batch-017-capped-key-prefix/campaign.json",
}
TWO35 = "benchmarks/batch-010-prefix35-confirmatory-m1-max.json"
BASE_ERROR = {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}


def read_receipt(path):
    data = (ROOT / path).read_bytes()
    report = json.loads(data)
    source = {"path": path, "sha256": sha256(data).hexdigest()}
    if report.get("compiled_source_revision"):
        source["compiled_source_revision"] = report["compiled_source_revision"]
    return report, source


def exact_basis(q, p):
    primes = q + p
    require(primes and all(type(qi) is int and qi > 2 for qi in primes)
            and len(set(primes)) == len(primes), "invalid exact Q/P list")
    return {"q": q, "p": p, "qp_decimal": str(math.prod(primes))}


def historical_two35(report, source):
    """The earlier switching-only comparison issued a common full-basis bank."""
    weights = re.fullmatch(r"ring\.Ternary\{P:0, H:(\d+)\}", report["secret_sampler"])
    require(weights is not None and report["error_sampler"] == "ring.DiscreteGaussian{Sigma:3.2, Bound:19.2}",
            "unexpected historical switching sampler")
    degree = report["n"]
    row_bytes = 2 * degree * 8 * (len(report["q"]) + 2)
    profiles = report["profiles"]
    require(len(profiles) == report["key_sets_per_basis"] and len(profiles) > 0,
            "incomplete historical bank inventory")
    basis = exact_basis(report["q"], profiles[0]["common_exact_p"])
    payloads = {case["shared_bank_coefficient_bytes"] for draw in profiles for case in draw["cases"]}
    require(len(basis["p"]) == 2 and len(payloads) == 1
            and all(draw["common_exact_p"] == basis["p"] and draw["name"] == "two-35" for draw in profiles),
            "inconsistent historical two35 basis or row geometry")
    rows, leftover = divmod(payloads.pop(), row_bytes)
    require(rows > 0 and leftover == 0, "historical bank payload is not a whole number of rows")
    return {
        "source": source, "dimension": degree, "basis": basis,
        "independent_draws": len(profiles), "rows_per_shared_bank": rows,
        "secret": {"law": "uniform fixed weight with independent signs", "hamming_weight": int(weights[1])},
        "row_error": BASE_ERROR,
        "scope": "B010 switching comparison with separate publicly seeded fixture streams for source and target. "
                 "Nominal-law screening does not establish secrecy of the fixture keys or masks.",
    }


def _exposure(key):
    target = key["target"]
    # An inverse Galois image has the same marginal distribution, but
    # remains a dependent function of the dense secret in the transcript.
    target_family = "dense" if target.startswith("sigma_") else target
    require(target_family in ("dense", "sparse"), "unknown evaluation-key target secret")
    draws = len(key["row_payload_q_indices"]) if key["kind"] == "aggregate-return" else 1
    return {
        "id": key["id"], "source": key["source"], "target": target, "target_family": target_family,
        "kind": key["kind"], "basis": key["basis"], "format": key["format"], "rows": key["resident_rows"],
        "row_groups": key["row_payload_q_indices"], "material_sha256": key["material_sha256"],
        "error_draws_per_row": draws, "integer_error_support_bound": 19 * draws,
        "derivation": ({"parent_id": key["projection_parent_id"],
                        "parent_sha256": key["projection_parent_sha256"]}
                       if "projection_parent_id" in key else None),
    }


def deployed_inventory(report, mode, source):
    """Validate every realized draw, then retain the common geometry and one draw's key identities."""
    bases = report["exact_bases"]
    require(mode == report["mode"] and report["accepted"] is True and report["log_n"] == 15
            and report["log_slots"] == 7 and report["row_error_sampler"] == BASE_ERROR,
            "unexpected deployment profile, outcome or error sampler")
    require(bases == (deployment_bases() if mode == "cap-one-p" else expected_bases()),
            "incompatible exact Q/P basis or understated exposed modulus")
    for basis in bases.values():
        require(basis == exact_basis(basis["q"], basis["p"]), "inconsistent exact Q/P record")
    degree = 1 << report["log_n"]
    secrets = {
        family: {"law": "uniform fixed weight with independent signs", "hamming_weight": report[key]}
        for family, key in (("dense", "dense_ternary_weight"), ("sparse", "sparse_ternary_weight"))
    }
    require(all(type(s["hamming_weight"]) is int and 0 < s["hamming_weight"] < degree for s in secrets.values()),
            "malformed target-secret description")
    arms = {
        "confirmation": {"native", "grouped"},
        "mixed-one-p": {"native", "one-p-return-grouped-trace", "one-p-return-mixed-trace"},
        "cap-one-p": {"native", "native-capped", "one-p-return-mixed-trace", "one-p-return-mixed-trace-capped"},
    }[mode]
    blocks = report["key_blocks"]
    require(blocks and len(blocks) == report["required_independent_draws"], "missing key blocks")
    first_draw = None
    geometry = None
    for block in blocks:
        manifests = block["manifests_in_execution_order"]
        by_arm = {m["arm"]: m for m in manifests}
        require(set(by_arm) == arms and len(by_arm) == len(manifests), "wrong deployment closure")
        banks = {arm: audit_manifest(m) for arm, m in by_arm.items() if not arm.endswith("-capped")}
        for arm, m in by_arm.items():
            if arm.endswith("-capped"):
                banks[arm] = audit_projected_bank(by_arm[arm.removesuffix("-capped")], m, bases)
        deploy = {}
        for arm, bank in sorted(banks.items()):
            by_target = {family: [] for family in secrets}
            for key in bank.values():
                e = _exposure(key)
                by_target[e["target_family"]].append(e)
            deploy[arm] = by_target
        shape = {
            arm: {family: [{k: v for k, v in key.items() if k not in ("material_sha256", "derivation")}
                           for key in keys] for family, keys in targets.items()}
            for arm, targets in deploy.items()
        }
        if first_draw is None:
            first_draw, geometry = deploy, shape
        else:
            require(shape == geometry, "deployment differs across independent key draws")
    return {
        "source": source, "dimension": degree, "slots": 1 << report["log_slots"],
        "independent_draws": len(blocks), "target_secrets": secrets, "basis": bases,
        "row_error": BASE_ERROR, "deployments": first_draw,
        "same_draw_dependency": (
            "Each arm lists released key files, grouped by their original target secret family. "
            "This is per-worker deployment exposure. The fixture issuer also sees all arms' material. "
            "Original key masks are sampled uniformly at their Q/P basis. "
            "Inverse Galois targets are dependent permutations, not fresh secrets. "
            "The same material hash denotes reuse within a draw. Capped children are "
            "deterministic projections of the parent, not new samples. "
            "Aggregate returns expose one row with the convolution of the indicated "
            "base row error draws. Their constituent rows are not deployed."
        ),
    }


def load_inventory():
    out = {}
    for mode, path in CAMPAIGNS.items():
        report, source = read_receipt(path)
        out[mode] = deployed_inventory(report, mode, source)
    report, source = read_receipt(TWO35)
    out["historical-two35"] = historical_two35(report, source)
    return out


def screening_exposure(inventory, arm, target):
    """Return the largest charged basis for this target without discarding other banks in the inventory."""
    keys = inventory["deployments"][arm][target]
    require(keys, "no material for requested target")
    basis_name = max((key["basis"] for key in keys), key=lambda b: int(inventory["basis"][b]["qp_decimal"]))
    basis = inventory["basis"][basis_name]
    rows = [key for key in keys if key["basis"] == basis_name]
    ordinary_rows = sum(key["rows"] for key in rows if key["error_draws_per_row"] == 1)
    return {
        "basis_name": basis_name, "basis": basis, "dimension": inventory["dimension"],
        "target_family": target, "secret": inventory["target_secrets"][target],
        "row_error": inventory["row_error"], "ordinary_error_rows": ordinary_rows,
        "aggregate_rows": [{"key_id": key["id"], "rows": key["rows"], "error_draws_per_row": key["error_draws_per_row"]}
                           for key in rows if key["error_draws_per_row"] > 1],
        "source": inventory["source"], "arm": arm,
    }
