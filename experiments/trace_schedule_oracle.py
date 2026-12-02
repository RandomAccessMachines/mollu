"""Exhaust the seven-step Trace choices over actual Batch 015 key receipts."""

import argparse
from hashlib import sha256
from itertools import product
import json
from math import prod
from pathlib import Path

from experiments.trace_planning import recurrence


ARTIFACT = Path("benchmarks/batch-015-pipeline-build-overlap-m1-max.json")
NATIVE = "full-q-p0"
GROUPED = "full-q-p0p1"


def material_identity(receipt, bases):
    """Identity within one key draw, including actual encoded material."""
    basis = bases[receipt["basis"]]
    return (
        receipt["kind"], receipt.get("galois"), receipt["source"], receipt["target"],
        tuple(basis["q"]), tuple(basis["p"]), receipt["format"], receipt["resident_rows"],
        tuple(map(tuple, receipt["row_payload_q_indices"])), receipt["material_sha256"],
    )


def catalog(raw):
    report = json.loads(raw)
    block = report["key_blocks"][0]
    if report["mode"] != "confirmation" or report["log_n"] != 15 or report["log_slots"] != 7:
        raise ValueError("expected the full-prefix seven-step diagnostic source")
    bases = report["exact_bases"]
    n = 1 << report["log_n"]
    q = bases[NATIVE]["q"]
    if q != bases[GROUPED]["q"] or len(q) != 17:
        raise ValueError("ordered Q basis differs")
    for basis in bases.values():
        primes = basis["q"] + basis["p"]
        if any(type(p) is not int for p in primes) or str(prod(primes)) != basis["qp_decimal"]:
            raise ValueError("moduli and products must remain exact integers")

    resident, returns = set(), {}
    steps = [dict(), dict()]
    receipts = {}
    for manifest in block["manifests_in_execution_order"]:
        for key in manifest["keys"]:
            identity = material_identity(key, bases)
            name = key["id"]
            loading = 16 * n * key["resident_rows"] * (len(identity[4]) + len(identity[5]))
            if loading != key["loaded_coefficient_bytes"] or key["serialized_bytes"] <= loading:
                raise ValueError(f"wrong bytes for {name}")
            if name in receipts:
                old = receipts[name]
                if identity != material_identity(old, bases) or key["serialized_bytes"] != old["serialized_bytes"]:
                    raise ValueError(f"incompatible material with same identifier {name}")
            receipts[name] = key
            if key["kind"] == "aggregate-return":
                if key["resident_rows"] != 1:
                    raise ValueError("return is not the realized aggregate")
                returns[key["basis"]] = name
                continue
            for use in key["consumers"]:
                if use["stage"] == "trace":
                    step = int(use["detail"].removeprefix("step_"))
                    choice = int(key["kind"] == "exact-galois")
                    if use["level_q_min"] != len(q) - 1 or use["level_q_max"] != len(q) - 1 or use["level_p"] != choice:
                        raise ValueError("Trace does not use the expected full prefix")
                    if step in steps[choice] and steps[choice][step] != name:
                        raise ValueError("ambiguous Trace material")
                    steps[choice][step] = name
                else:
                    resident.add(name)
    if any(set(uses) != set(range(7)) for uses in steps):
        raise ValueError("incomplete Trace choices")
    for step in range(7):
        a, b = (receipts[choice[step]] for choice in steps)
        if a.get("galois") != b.get("galois") or a["target"] != b["target"] or a["source"] != b["source"]:
            raise ValueError("Trace options have different phase relations")
    natives, grouped = ([uses[i] for i in range(7)] for uses in steps)
    if len(set(natives + grouped)) != 14:
        raise ValueError("cross-step reuse would invalidate the disjoint marginal planner")
    if resident.intersection(natives) != {"native-15873"} or resident.intersection(grouped):
        raise ValueError("unexpected resident overlap")
    # Once the receipts are compatible, deduplicate on the material identity,
    # rather than on a Galois element or an equal number of Q/P limbs.
    if len({material_identity(key, bases) for key in receipts.values()}) != len(receipts):
        raise ValueError("unexpected duplicate alias for the same realized row material")
    return n, bases, receipts, sorted(resident), returns, natives, grouped


def schedule_catalog(n, bases, receipts, resident, return_key, native, grouped):
    baseline = set(resident) | {return_key}
    q_limbs = len(bases[NATIVE]["q"])
    p_limbs = [len(bases[basis]["p"]) for basis in (NATIVE, GROUPED)]
    qpl = [q_limbs + p for p in p_limbs]
    rows = [receipts[bank[0]]["resident_rows"] for bank in (native, grouped)]
    transforms = [
        q_limbs + rows[0] * qpl[0] + 2 * qpl[0],
        q_limbs + rows[1] * qpl[1] - q_limbs + 2 * qpl[1],
    ]
    grouped_scratch = n * 8 * (8 * q_limbs + 3 * qpl[1])
    choices = list(zip(native, grouped, strict=True))
    records = []
    for selection in product((0, 1), repeat=7):
        keys = [pair[c] for pair, c in zip(choices, selection, strict=True)]
        union = sorted(baseline.union(keys))
        coeff = sum(receipts[k]["loaded_coefficient_bytes"] for k in union)
        serialized = sum(receipts[k]["serialized_bytes"] for k in union)
        traffic = sum(receipts[k]["loaded_coefficient_bytes"] for k in keys)
        records.append({
            "schedule": "".join(map(str, selection)),
            "trace_keys": keys,
            "resident_union": union,
            "structurally_eligible": True,
            "precision": "no uniform certificate",
            "coefficient_bytes": coeff,
            "serialized_bytes_from_source_receipts": serialized,
            "trace_limb_transforms_per_cycle": sum(transforms[c] for c in selection),
            "trace_gadget_coeff_multiplications_per_cycle": 2 * n * sum(rows[c] * qpl[c] for c in selection),
            "trace_logical_key_bytes_per_cycle": traffic,
            "explicit_grouped_trace_scratch_bytes": grouped_scratch if any(selection) else 0,
            "conditional_local_error_weights": {
                "native": recurrence([1 - c for c in selection]),
                "grouped": recurrence(selection),
            },
        })

    def axes(rec):
        return rec["coefficient_bytes"], rec["trace_limb_transforms_per_cycle"]

    def order(rec):
        return *axes(rec), rec["schedule"]

    optimal = min(records, key=order)
    marginal = "".join(str(min((0, 1), key=lambda c: (
        0 if pair[c] in baseline else receipts[pair[c]]["loaded_coefficient_bytes"], transforms[c],
    ))) for pair in choices)
    old_objective = min(records, key=lambda rec: rec["trace_logical_key_bytes_per_cycle"])
    if len(records) != 128 or len({s["schedule"] for s in records}) != 128 or optimal["schedule"] != marginal:
        raise AssertionError("exhaustive minimum and disjoint-marginal planner disagree")
    pareto = [r["schedule"] for r in records if not any(
        axes(s) != axes(r) and all(u <= v for u, v in zip(axes(s), axes(r), strict=True)) for s in records
    )]
    ref = records[0]["coefficient_bytes"]
    return {
        "return_key": return_key,
        "count": len(records),
        "exhaustive_minimum_payload_schedule": optimal["schedule"],
        "resident_union_marginal_plan": marginal,
        "trace_only_key_bytes_minimum": old_objective["schedule"],
        "payload_and_transform_frontier": pareto,
        "any_meets_ten_percent_payload_target": 10 * optimal["coefficient_bytes"] <= 9 * ref,
        "schedules": records,
    }


def result(raw):
    n, bases, receipts, resident, returns, native, grouped = catalog(raw)
    tables = {basis: schedule_catalog(n, bases, receipts, resident, key, native, grouped)
              for basis, key in sorted(returns.items())}
    ops = {
        "payload_scope": "exact resident union of compatible realized source receipts at fixed full prefixes",
        "serialized_scope": "sum of actual source receipt sizes for the selected IDs and encodings",
        "traffic_scope": "one traversal per Trace key use, two cycles per input, no cache or suffix model",
        "scratch_scope": "explicit grouped Trace arrays only, native evaluator pools and RSS are separate",
        "weight_scope": "2^remaining_steps for signed negacyclic I+sigma; includes 128 times normalized input error",
        "uniform_bound_requirements": "supply type-specific uniform local coefficient bounds after normalization",
        "precision_scope": "structural schedules only, encrypted samples and joint security are separate",
        "old_planner_scope": "Batch 014 searches digit widths at fixed P with a Trace-only key sum and coefficient ceiling",
    }
    return {
        "schema": "mollu-trace-schedule-oracle/v1",
        "source_artifact_sha256": sha256(raw).hexdigest(),
        "source_key_draw": 0,
        "n": n,
        "q_and_p": bases,
        "key_receipts": {
            key: {k: v for k, v in r.items() if not k.endswith("_ns")}
            for key, r in sorted(receipts.items())
        },
        "resident_besides_return": resident,
        "choices_native_grouped_by_step": list(zip(native, grouped, strict=True)),
        "scopes": ops,
        "by_return_basis": tables,
        "ten_percent_threshold_against_actual_native_p0_bytes": 9 * tables[NATIVE]["schedules"][0]["coefficient_bytes"] // 10,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ARTIFACT)
    args = parser.parse_args()
    print(json.dumps(result(args.source.read_bytes()), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
