"""Independently check the full-ring untimed consumer access receipt."""

import argparse
import json
from pathlib import Path

from experiments.execution_provenance import sha256, strict_json
from experiments.key_prefix_oracle import (
    DEPLOYMENT_ARMS, DEPLOYMENT_PAIRS, GROUPED, audit_projected_bank, deployment_bases,
)
from experiments.replay_batch015_review import LOG_SLOTS, N, STAGES, audit_manifest, require, valid_hash
from experiments.trace_schedule_oracle import material_identity


RECEIPT = Path("benchmarks/batch-018-native-consumer-access.json")
NATIVE_HOOKS = {"GadgetProduct", "GadgetProductLazy", "GadgetProductHoistedLazy"}


def consumer_tuple(e):
    return e["stage"], e["detail"], e["level_p"]


def check_accesses(cycle, bank, bases):
    maxima = {}
    for access in cycle["accesses"]:
        key = bank[access["artifact"]]
        family = key.get("projection_parent_id", key["id"])
        require(access["family"] == family, "recorded access has the wrong material lineage")
        if key["kind"] in ("aggregate-return", "exact-galois"):
            require(access["method"] == "exact", "custom consumer lacks its execution marker")
        else:
            require(access["method"] in NATIVE_HOOKS, "unexpected pinned gadget access marker")
        q, p = access["level_q"], access["level_p"]
        basis = bases[key["basis"]]
        require(0 <= q < len(basis["q"]) and p + 1 == len(basis["p"]), "request exceeds the actual allocation")
        matching = [use for use in key["consumers"] if consumer_tuple(use) == consumer_tuple(access)]
        require(any(use["level_q_min"] <= q <= use["level_q_max"] for use in matching),
                "unexpected active consumer or precision")
        if access["method"] != "GadgetProduct":  # The wrapper also emits the pre-clamp request.
            name = (family, *consumer_tuple(access))
            maxima[name] = max(maxima.get(name, -1), q)
    expected = {}
    for key in bank.values():
        family = key.get("projection_parent_id", key["id"])
        for use in key["consumers"]:
            name = (family, *consumer_tuple(use))
            expected[name] = max(expected.get(name, -1), use["level_q_max"])
    require(maxima == expected, "observed access maxima do not match the consumer closure")
    return maxima


def check_worker(worker, bank, bases, original_input):
    expected_files = sorted(["cipher-0-0.bin", *(name + ".bin" for name in bank)])
    require(worker["bank_files"] == expected_files, "isolated worker has additional key material")
    require(worker["allocated_coefficient_bytes"] == sum(k["loaded_coefficient_bytes"] for k in bank.values()),
            "allocation and inventory disagree")
    require(worker["serialized_key_bytes"] == sum(k["serialized_bytes"] for k in bank.values()),
            "serialized bytes and inventory disagree")
    require(len(worker["cycles"]) == 2, "missing chained consumer cycle")
    boundaries = {("input", stage, None) for stage in STAGES[1:]} | {("output", stage, None) for stage in STAGES[1:]}
    boundaries |= {(boundary, use["stage"], use["detail"])
                   for key in bank.values() for use in key["consumers"] for boundary in ("input", "output")
                   if use["stage"] in ("coeffs_to_slots", "slots_to_coeffs")}
    result = []
    source = original_input
    for cycle in worker["cycles"]:
        require(cycle["input_sha256"] == source, "broken chain in untimed worker")
        source = cycle["output_sha256"]
        checkpoints = cycle["checkpoints"]
        require(checkpoints and all(valid_hash(c["ciphertext_sha256"]) for c in checkpoints),
                "missing untimed checkpoints")
        addresses = {(c["boundary"], c["stage"], c.get("detail")) for c in checkpoints}
        require(addresses == boundaries and len(checkpoints) == len(addresses), "incomplete checkpoint boundaries")
        end = checkpoints[-1]
        require(end["stage"] == "application" and end["boundary"] == "output"
                and end["level_q"] == 2 and end["ciphertext_sha256"] == source,
                "final checkpoint doesn’t match worker output")
        demands = check_accesses(cycle, bank, bases)
        hits = {(q, p, stage, detail) for (family, stage, detail, p), q in demands.items()
                if family == "native-24129"}
        require(hits == {(5, 0, "slots_to_coeffs", "factor_1")}, "native-24129 caller differs")
        factor1 = [pt for pt in checkpoints if (pt["stage"], pt.get("detail"), pt["boundary"])
                   == ("slots_to_coeffs", "factor_1", "input")]
        require(len(factor1) == 1 and factor1[0]["level_q"] == 5, "unexpected actual StC factor level")
        result.append({
            "checkpoints": len(checkpoints),
            "accesses": len(cycle["accesses"]),
            "relin_levels_q": sorted({e["level_q"] for e in cycle["accesses"] if e["family"] == "relin"}),
            "native_15873_max_level_q": max(q for (family, *_), q in demands.items() if family == "native-15873"),
        })
    return result


def result(path):
    raw = path.read_bytes()
    receipt = strict_json(raw)
    require(receipt["ring_degree"] == N and receipt["slots"] == 1 << LOG_SLOTS,
            "expected the full-ring untimed access diagnostic")
    hashes = receipt["overlay_source_hashes"]
    require(len(hashes) == 4 and all(valid_hash(h["original"]) and valid_hash(h["overlay"])
                                     and h["original"] != h["overlay"] for h in hashes.values()),
            "missing original and instrumented source fingerprints")
    source = receipt["input"]["ciphertext_sha256"]
    require(valid_hash(source), "missing paired input fingerprint")
    entries = receipt["workers"]
    workers = {w["manifest"]["arm"]: w for w in entries}
    require(len(entries) == len({w["pid"] for w in entries}) == len(workers) == 5
            and set(workers) == {*DEPLOYMENT_ARMS, GROUPED}, "incomplete or nonisolated diagnostic worker set")
    bases = deployment_bases()
    banks = {arm: audit_manifest(workers[arm]["manifest"]) for arm in (*[a for a, _ in DEPLOYMENT_PAIRS], GROUPED)}
    for a, b in DEPLOYMENT_PAIRS:
        banks[b] = audit_projected_bank(workers[a]["manifest"], workers[b]["manifest"], bases)
    identity_by_name = {}
    for bank in banks.values():
        for name, key in bank.items():
            identity = material_identity(key, bases)
            require(identity_by_name.setdefault(name, identity) == identity, "draw did not share identical material")
    geometry = {}
    for arm, worker in workers.items():
        observations = check_worker(worker, banks[arm], bases, source)
        prefix = 14 if arm == GROUPED else 16
        require(all(obs["native_15873_max_level_q"] == prefix and max(obs["relin_levels_q"]) == 14
                    for obs in observations), "unexpected first Trace key or relin access maximum")
        geometry[arm] = observations
    for a, b in DEPLOYMENT_PAIRS:
        for left, right in zip(workers[a]["cycles"], workers[b]["cycles"], strict=True):
            require(left["checkpoints"] == right["checkpoints"] and left["output_sha256"] == right["output_sha256"],
                    "untimed full/capped checkpoint differs")
            require([{k: v for k, v in e.items() if k != "artifact"} for e in left["accesses"]]
                    == [{k: v for k, v in e.items() if k != "artifact"} for e in right["accesses"]],
                    "untimed full/capped access sequence differs")
    one_key = receipt["one_key"]
    parent, child = (banks[arm][name] for arm, name in zip(
        DEPLOYMENT_PAIRS[0], ("native-24129", "native-24129-q5"), strict=True))
    allocation = child["loaded_coefficient_bytes"]
    require(one_key["full_parent"] == parent and one_key["compact"] == child
            and 8 * one_key["equal_retained_coordinates"] == allocation
            and one_key["compact_coefficient_allocation_bytes"] == allocation
            and one_key["rejects_insufficient_cap"] is True and one_key["rejects_missing_row"] is True,
            "native-24129 milestone disagrees with actual projected object")
    require(receipt["exact_serialized_checkpoint_comparisons"] == 8, "missing direct byte comparisons")
    return {
        "receipt_sha256": sha256(raw),
        "one_key_full_coefficient_bytes": parent["loaded_coefficient_bytes"],
        "one_key_capped_coefficient_bytes": allocation,
        "one_key_full_serialized_bytes": parent["serialized_bytes"],
        "one_key_capped_serialized_bytes": child["serialized_bytes"],
        "equal_retained_coordinates": one_key["equal_retained_coordinates"],
        "timing_scope": "untimed_access_diagnostic",
        "cycles_by_arm": geometry,
        "runner_recorded_exact_byte_comparisons": receipt["exact_serialized_checkpoint_comparisons"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path, nargs="?", default=RECEIPT)
    args = parser.parse_args()
    print(json.dumps(result(args.receipt), indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
