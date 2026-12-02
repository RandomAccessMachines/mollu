"""Replay fixed-P, consumer-limited native key storage from Batch 016 receipts."""

import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import prod
from pathlib import Path
from statistics import median

from experiments.execution_provenance import inspect_execution, strict_json
from experiments.replay_batch015_review import (
    LOG_SLOTS, MEMORY_FIELDS, N, SETUP_FIELDS, STAGES, audit_accuracy, audit_manifest, audit_worker,
    comparison_summary, expected_bases, require, valid_hash,
)
from experiments.trace_schedule_oracle import material_identity


SOURCE = Path("benchmarks/batch-016-mixed-one-p-retry-interference/campaign.json")
NATIVE = "native"
GROUPED = "one-p-return-grouped-trace"
MIXED = "one-p-return-mixed-trace"
ARMS = (NATIVE, GROUPED, MIXED)
DEPLOYMENT_PAIRS = ((NATIVE, f"{NATIVE}-capped"), (MIXED, f"{MIXED}-capped"))
DEPLOYMENT_ARMS = tuple(arm for pair in DEPLOYMENT_PAIRS for arm in pair)
BALANCED_MODE = "cap-one-p-balanced"
BALANCED_ORDERS = ("ABDC", "BCAD", "CDBA", "DACB")
BALANCED_CONTRASTS = ("B/A", "D/C", "C/A", "D/B")
CAP_KINDS = {"native-galois", "relinearization"}
FORMATS = {
    "native-galois": "lattigo-uncompressed-galois",
    "relinearization": "lattigo-uncompressed-evk",
    "low-switch": "lattigo-uncompressed-evk",
    "aggregate-return": "summed-qp-ntt-montgomery-row",
    "exact-galois": "indexed-qp-ntt-montgomery-rows",
}


def key_sizes(kind, degree, q_count, p_count, rows):
    """Return coefficient and serialized bytes for the pinned expanded shape."""
    limbs = q_count + p_count
    coefficients = rows * 2 * degree * 8 * limbs
    # Each Q/P polynomial has an eight-byte limb-vector length and each
    # limb has its own eight-byte coefficient-vector length. Native gadget
    # rows add two vector lengths. Native objects add the base-two field
    # and row-vector length, plus Galois metadata for a rotation key.
    row_headers = 32 + 16 * limbs
    if kind in {"aggregate-return", "exact-galois"}:
        return coefficients, coefficients + rows * row_headers
    object_header = 32 if kind == "native-galois" else 16
    return coefficients, coefficients + object_header + rows * (row_headers + 16)


def check_bases(bases):
    if (bases != expected_bases() or any(type(p) is not int for basis in bases.values()
                                         for p in basis["q"] + basis["p"])):
        raise ValueError("unexpected ordered Q/P bases")


def plan_key(key, basis, degree):
    kind = key["kind"]
    name = key["id"]
    q_count, p_count = len(basis["q"]), len(basis["p"])
    rows = key["resident_rows"]
    if key["format"] != FORMATS[kind]:
        raise ValueError(f"unsupported material format for {name}")
    if len(bytes.fromhex(key["material_sha256"])) != 32:
        raise ValueError(f"missing realized material identity for {name}")
    before, serialized = key_sizes(kind, degree, q_count, p_count, rows)
    if (before, serialized) != (key["loaded_coefficient_bytes"], key["serialized_bytes"]):
        raise ValueError(f"pinned size formula differs from receipt for {name}")
    uses = key["consumers"]
    if not uses or any(not 0 <= u["level_q_min"] <= u["level_q_max"] < q_count
                       or u["level_p"] != p_count - 1 for u in uses):
        raise ValueError(f"out-of-basis consumer for {name}")
    cap = max(u["level_q_max"] for u in uses)
    if kind in CAP_KINDS:
        if (p_count != 1 or rows != q_count
                or key["row_payload_q_indices"] != [[i] for i in range(q_count)]):
            raise ValueError(f"projection needs expanded one-P singleton rows for {name}")
        capped_rows = cap + 1
    else:
        if cap != q_count - 1:
            raise ValueError(f"non-native projection outside policy for {name}")
        capped_rows = rows
    after, serialized_after = key_sizes(kind, degree, cap + 1, p_count, capped_rows)
    capped_id = f"{name}-q{cap}" if cap < q_count - 1 else name
    capped_basis = f"q-prefix-{cap + 1:02d}-p0" if cap < q_count - 1 else key["basis"]
    return {
        "id": name, "kind": kind, "basis": key["basis"], "consumers": uses,
        "full_level_q": q_count - 1, "cap_level_q": cap, "level_p": p_count - 1,
        "full_rows": rows, "cap_rows": capped_rows, "capped_id": capped_id, "capped_basis": capped_basis,
        "full_coefficient_bytes": before, "cap_coefficient_bytes": after,
        "full_serialized_bytes": serialized, "cap_serialized_bytes": serialized_after,
    }


def plans_for_block(block, bases, degree):
    plans = {}
    material_by_id = {}
    for manifest in block["manifests_in_execution_order"]:
        arm = manifest["arm"]
        if arm in plans:
            raise ValueError(f"duplicate manifest {arm}")
        keys = []
        for key in audit_manifest(manifest, n=degree).values():
            name = key["id"]
            identity = material_identity(key, bases)
            if material_by_id.setdefault(name, identity) != identity:
                raise ValueError(f"incompatible material for {name}")
            keys.append(plan_key(key, bases[key["basis"]], degree))
        plans[arm] = sorted(keys, key=lambda key: key["id"])
    if set(plans) != set(ARMS):
        raise ValueError("expected the three same-return deployments")
    if len(set(material_by_id.values())) != len(material_by_id):
        raise ValueError("duplicate aliases for one realized key")
    return plans


def totals(plans):
    fields = ("full_coefficient_bytes", "cap_coefficient_bytes", "full_serialized_bytes", "cap_serialized_bytes")
    return {
        arm: {field: sum(key[field] for key in keys) for field in fields}
        for arm, keys in plans.items()
    }


def rejected_caps(plans):
    """Find concrete consumers that defeat a suffix-only or final-use cap."""
    by_id = {key["id"]: key for key in plans[MIXED]}
    witnesses = []
    for name, low_stages, high_stage in (
        ("native-15873", {"coeffs_to_slots", "slots_to_coeffs"}, "trace"),
        ("native-7937", {"application"}, "coeffs_to_slots"),
    ):
        key = by_id[name]
        proposed = max(u["level_q_max"] for u in key["consumers"] if u["stage"] in low_stages)
        required = max(u["level_q_max"] for u in key["consumers"] if u["stage"] == high_stage)
        if proposed >= required:
            raise ValueError(f"expected an incompatible cap for {name}")
        witnesses.append({"id": name, "rejected_level_q": proposed, "required_level_q": required,
                          "missing_consumer_stage": high_stage})
    return witnesses


def post_cap_trace_catalog(plans, sizes):
    """Exhaust the original seven Trace choices under consumer-limited native storage."""
    steps = []
    for arm in (NATIVE, GROUPED):
        by_step = {}
        for key in plans[arm]:
            for use in key["consumers"]:
                if use["stage"] == "trace":
                    step = int(use["detail"].removeprefix("step_"))
                    require(step not in by_step, "ambiguous Trace consumer")
                    by_step[step] = key
        require(set(by_step) == set(range(7)), "incomplete Trace bank")
        steps.append(by_step)
    retained = {key["id"]: key for key in plans[GROUPED] if key["kind"] != "exact-galois"}
    states = []
    for schedule in product((0, 1), repeat=7):
        chosen = {steps[grouped][step]["id"]: steps[grouped][step] for step, grouped in enumerate(schedule)}
        # The only shared first-step entry updates the native suffix key
        # from its Q14 cap to full Q16 when the schedule calls native Trace.
        union = retained | chosen
        states.append({
            "trace_bits_grouped_is_one": "".join(map(str, schedule)),
            "cap_coefficient_bytes": sum(k["cap_coefficient_bytes"] for k in union.values()),
            "cap_serialized_bytes": sum(k["cap_serialized_bytes"] for k in union.values()),
        })
    by_schedule = {s["trace_bits_grouped_is_one"]: s for s in states}
    for arm, bits in ((NATIVE, "0000000"), (GROUPED, "1111111"), (MIXED, "0111111")):
        require(all(by_schedule[bits][metric] == sizes[arm][metric]
                    for metric in ("cap_coefficient_bytes", "cap_serialized_bytes")),
                f"capped catalog differs from the {arm} manifest")
    optimum = min(states, key=lambda state: state["cap_coefficient_bytes"])
    reference = sizes[NATIVE]["cap_coefficient_bytes"]
    for state in states:
        first, *later = state["trace_bits_grouped_is_one"]
        predicted = reference + ((100 * int(first) - 20 * later.count("1")) << 20)
        require(state["cap_coefficient_bytes"] == predicted, "capped catalog is not marginally additive")
    return {
        "states": states, "minimum": optimum, "capped_native_90_percent_byte_floor": reference * 9 // 10,
        "any_schedule_meets_10_percent_storage_target": 10 * optimum["cap_coefficient_bytes"] <= 9 * reference,
        "scope": "Fixed ordered Q and P0/P0P1, one-P return, identical suffix, indexed full-Q grouped keys",
    }


def result(source):
    raw = source.read_bytes()
    report = json.loads(raw)
    if report["mode"] != "mixed-one-p" or report["log_n"] != 15 or report["log_slots"] != 7:
        raise ValueError("expected the full-ring same-return campaign")
    bases = report["exact_bases"]
    check_bases(bases)
    degree = 1 << report["log_n"]
    blocks = report["key_blocks"]
    if len(blocks) != report["required_independent_draws"]:
        raise ValueError("missing same-return block")
    plans = plans_for_block(blocks[0], bases, degree)
    if any(plans_for_block(block, bases, degree) != plans for block in blocks[1:]):
        raise ValueError("structural plan depends on the key draw")
    sizes = totals(plans)
    return {
        "campaign_sha256": sha256(raw).hexdigest(),
        "campaign_source_revision": report["compiled_source_revision"],
        "degree": degree, "audited_draws": len(blocks), "totals": sizes,
        "plans": plans, "rejected_caps": rejected_caps(plans),
        "post_cap_trace_catalog": post_cap_trace_catalog(plans, sizes),
        "scope": "Minimum per declared consumer union over fixed-basis uncompressed singleton prefix caps",
    }


def deployment_bases():
    bases = expected_bases()
    full = bases["full-q-p0"]
    for count in range(1, len(full["q"])):
        q, p = full["q"][:count], full["p"]
        bases[f"q-prefix-{count:02d}-p0"] = {"q": q, "p": p, "qp_decimal": str(prod(q + p))}
    return bases


def audit_projected_bank(full, capped, bases):
    """Check the independently predicted smallest compatible prefix for each released key."""
    require({k: v for k, v in full.items() if k not in {"arm", "keys"}} ==
            {k: v for k, v in capped.items() if k not in {"arm", "keys"}}, "capped manifest changed profile")
    by_id = {key["id"]: key for key in capped["keys"]}
    require(len(by_id) == len(capped["keys"]) == len(full["keys"]), "capped key closure changed")
    for parent in full["keys"]:
        plan = plan_key(parent, bases[parent["basis"]], N)
        name, rows = plan["capped_id"], plan["cap_rows"]
        child = by_id[name]
        if name == parent["id"]:
            require(child == parent, f"unchanged key {name} differs")
            continue
        generated = {"material_sha256", "serialization_and_hash_ns", "parent_load_and_projection_ns"}
        expected = {
            **{k: v for k, v in parent.items() if k not in generated},
            "id": name, "basis": plan["capped_basis"], "resident_rows": rows,
            "row_payload_q_indices": parent["row_payload_q_indices"][:rows],
            "loaded_coefficient_bytes": plan["cap_coefficient_bytes"],
            "serialized_bytes": plan["cap_serialized_bytes"],
            "projection_parent_id": parent["id"], "projection_parent_sha256": parent["material_sha256"],
        }
        require({k: v for k, v in child.items() if k not in generated} == expected,
                f"unexpected cap or parent for {name}")
        require(valid_hash(child["material_sha256"]) and child["material_sha256"] != parent["material_sha256"]
                and child["serialization_and_hash_ns"] > 0 and child["parent_load_and_projection_ns"] > 0,
                f"missing projected-material receipt for {name}")
    return by_id


def audit_identical_outputs(full, capped, inputs, bank):
    require(not capped.get("worker_failure") and not capped.get("warmup_numerical_failure"), "cap worker failed")
    require(capped["completed_two_cycle_warmups"] == 1 and capped["warmup_input"] == inputs[0], "wrong cap warmup")
    require(sorted(capped["loaded_key_ids"]) == sorted(bank), "cap worker loaded a different key closure")
    for field, receipt in (("loaded_key_coefficient_bytes", "loaded_coefficient_bytes"),
                           ("loaded_key_serialized_bytes", "serialized_bytes")):
        require(capped[field] == sum(key[receipt] for key in bank.values()), f"wrong cap worker {field}")
    require(all(capped[field] >= 0 for field in MEMORY_FIELDS + SETUP_FIELDS)
            and capped["peak_process_rss_through_online_bytes"] > 0, "missing cap worker resource observations")
    for field in ("return_scratch_coefficient_bytes", "grouped_trace_scratch_coefficient_bytes",
                  "return_output_buffer_bytes"):
        require(capped[field] == full[field], f"capping unexpectedly changed {field}")
    require(len(capped["samples"]) == len(full["samples"]), "different paired sample counts")
    for a, b in zip(full["samples"], capped["samples"], strict=True):
        require(a["input"] == b["input"] and len(b["cycles"]) == 2 and b["two_cycle_online_ns"] > 0,
                "broken cap sample or input pairing")
        for left, right in zip(a["cycles"], b["cycles"], strict=True):
            require(not right.get("failure") and not right.get("numerical_failure"), "cap cycle failed")
            require(left["pre_drop_input_sha256"] == right["pre_drop_input_sha256"]
                    and left["projected_output_sha256"] == right["projected_output_sha256"],
                    "prefix capping changed a realized ciphertext")
            require(left["accuracy"] == right["accuracy"], "inconsistent errors for an identical ciphertext")
            audit_accuracy(right["accuracy"])
            require(tuple(stage["name"] for stage in right["stages"]) == STAGES
                    and all(stage["ns"] > 0 for stage in right["stages"]), "missing cap timing stages")
        require(sum(stage["ns"] for cycle in b["cycles"] for stage in cycle["stages"]) <= b["two_cycle_online_ns"],
                "inconsistent cap timing boundaries")


def replay_deployment(path, observer, *, balanced=False):
    raw = path.read_bytes()
    report = strict_json(raw) if balanced else json.loads(raw)
    bases = report["exact_bases"]
    mode = BALANCED_MODE if balanced else "cap-one-p"
    require(report["mode"] == mode and report["log_n"] == 15 and report["log_slots"] == LOG_SLOTS
            and report["grouped_trace_layout"] == "indexed", "unexpected cap workload")
    require(report["gomaxprocs"] == 2 and report["gomemlimit"] == "6800MiB", "unexpected cap worker environment")
    require(report["dense_ternary_weight"] == N // 2 and report["sparse_ternary_weight"] == 32
            and report["row_error_sampler"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2},
            "cap campaign changed the prescribed key or error law")
    require(report["accepted"] and report["execution_complete"] and report["numerical_status"] == "pass",
            "cap campaign did not complete and pass numerics")
    require(bases == deployment_bases() and all(type(p) is int for b in bases.values() for p in b["q"] + b["p"]),
            "cap campaign changed the ordered bases")
    blocks = report["key_blocks"]
    if balanced:
        require(observer is not None, "balanced timing requires the bound attempt and observer")
        arms = dict(zip("ABCD", DEPLOYMENT_ARMS, strict=True))
        orders = [tuple(arms[letter] for letter in order) for order in BALANCED_ORDERS]
        labels = {(arms[name[2]], arms[name[0]]): name for name in BALANCED_CONTRASTS}
        first_fixture = 2100
    else:
        orders = [DEPLOYMENT_ARMS, DEPLOYMENT_ARMS[::-1]]
        endpoints = DEPLOYMENT_PAIRS + ((DEPLOYMENT_PAIRS[0][1], DEPLOYMENT_PAIRS[1][1]),)
        labels = {(a, b): f"{a} / {b}" for a, b in endpoints}
        first_fixture = 2000
    require(len(blocks) == report["required_independent_draws"] == len(orders)
            and report["required_timed_inputs_per_draw"] == 2, "wrong cap campaign sample count")
    workers = {arm: [] for arm in DEPLOYMENT_ARMS}
    comparison_points = {
        (a, b): {"per_key": {}, "pairs": [], "by_order": {a: [], b: []},
                 "stage_pairs": {stage: [] for stage in STAGES}}
        for a, b in labels
    }
    seen_outputs = {full: set() for full, _ in DEPLOYMENT_PAIRS}
    seen_bridges, seen_inputs, seen_pids = set(), set(), set()
    cap_savings = {}
    for draw, (block, order) in enumerate(zip(blocks, orders, strict=True)):
        inputs = block["inputs_warmup_then_timed"]
        require(block["independent_key_draw"] == draw
                and [i["public_fixture"] for i in inputs] == [first_fixture + 10 * draw + i for i in range(3)],
                "wrong cap campaign fixtures")
        for item in inputs:
            digest = item["ciphertext_sha256"]
            require(valid_hash(digest) and digest not in seen_inputs, "repeated cap campaign input")
            seen_inputs.add(digest)
        manifests = {m["arm"]: m for m in block["manifests_in_execution_order"]}
        used = {w["arm"]: w for w in block["workers_in_execution_order"]}
        require(tuple(m["arm"] for m in block["manifests_in_execution_order"]) == order
                and tuple(w["arm"] for w in block["workers_in_execution_order"]) == order,
                "wrong cap campaign schedule")
        identity_by_id = {}
        for full, capped in DEPLOYMENT_PAIRS:
            old, _ = audit_worker(used[full], manifests[full], inputs, seen_outputs[full], N, LOG_SLOTS)
            new = audit_projected_bank(manifests[full], manifests[capped], bases)
            audit_identical_outputs(used[full], used[capped], inputs, new)
            if balanced:
                savings = {}
                for key in new.values():
                    parent = key.get("projection_parent_id")
                    if parent is not None:
                        kind = key["kind"]
                        delta = old[parent]["loaded_coefficient_bytes"] - key["loaded_coefficient_bytes"]
                        savings[kind] = savings.get(kind, 0) + delta
                require(cap_savings.setdefault(full, savings) == savings, "cap footprint changed across draws")
            for name, key in (old | new).items():
                identity = material_identity(key, bases)
                require(identity_by_id.setdefault(name, identity) == identity, f"inconsistent shared material {name}")
        bridge = identity_by_id["bridge"][-1]
        require(bridge not in seen_bridges, "reused independent draw")
        seen_bridges.add(bridge)
        for arm, worker in used.items():
            pid = worker["pid"]
            require(type(pid) is int and pid > 0 and pid not in seen_pids, "non-isolated cap worker PID")
            seen_pids.add(pid)
            workers[arm].append(worker)
        for a, b in labels:
            samples = list(zip(used[a]["samples"], used[b]["samples"], strict=True))
            pairs = [(x["two_cycle_online_ns"], y["two_cycle_online_ns"]) for x, y in samples]
            points = comparison_points[a, b]
            points["per_key"][draw] = pairs
            points["pairs"].extend(pairs)
            points["by_order"][min((a, b), key=order.index)].extend(pairs)
            for left, right in samples:
                for i, stage in enumerate(STAGES):
                    points["stage_pairs"][stage].append(tuple(
                        sum(cycle["stages"][i]["ns"] for cycle in sample["cycles"])
                        for sample in (left, right)
                    ))
    metrics = {arm: {field: median([w[field] for w in group])
                     for field in MEMORY_FIELDS + SETUP_FIELDS}
               for arm, group in workers.items()}
    for arm, group in workers.items():
        samples = [sample for worker in group for sample in worker["samples"]]
        metrics[arm].update({
            "two_cycle_online_ns": median([sample["two_cycle_online_ns"] for sample in samples]),
            "timed_heap_allocated_bytes": median([sample["heap_allocated_bytes"] for sample in samples]),
            "max_absolute_by_cycle": [max(s["cycles"][i]["accuracy"]["max_absolute"] for s in samples) for i in range(2)],
            "key_heap_delta_bytes": median([w["post_gc_heap_after_key_load_bytes"] -
                                            w["post_gc_heap_before_key_load_bytes"] for w in group]),
        })
    heap, rss, payload = ("post_gc_heap_after_key_load_bytes", "peak_process_rss_through_online_bytes",
                          "loaded_key_coefficient_bytes")
    observed = (inspect_execution(observer, path) if observer else
                {"eligibility": {"timing_eligibility": "unbound"}})
    eligible = observed["eligibility"]["timing_eligibility"] == "eligible"
    comparisons = {}
    for (a, b), points in comparison_points.items():
        before, after = metrics[a], metrics[b]
        pair = comparisons[labels[a, b]] = {
            **comparison_summary(a, b, points),
            "candidate_minus_reference_bytes": {k: after[k] - before[k] for k in (payload, heap, rss)},
            "memory_target": (10 * after[payload] <= 9 * before[payload]
                              and after[heap] < before[heap] and after[rss] < before[rss]),
        }
        if balanced:
            pair["median_candidate_minus_reference_stage_ns"] = pair.pop("median_candidate_minus_native_stage_ns")
        if balanced and labels[a, b] == "D/B":
            meets_target = median([Fraction(new, old) for old, new in points["pairs"]]) <= Fraction(95, 100)
            improves_each_draw = all(median([Fraction(new, old) for old, new in block]) < 1
                                     for block in points["per_key"].values())
            target = "pass" if meets_target and improves_each_draw else "missed"
            pair["latency_target"] = target if eligible else "unresolved_ineligible"
    output = {
        "campaign_sha256": sha256(raw).hexdigest(), "execution": observed,
        "compiled_source_revision": report["compiled_source_revision"],
        "independent_draws": len(blocks), "paired_timed_inputs_per_draw": 2,
        "identical_sampled_cycles_per_full_capped_pair": 4 * len(blocks),
        "timing_scope": "eligible" if eligible else "diagnostic",
        "worker_metrics": metrics, "comparisons": comparisons,
    }
    if balanced:
        output["arm_labels"] = arms
        output["position_orders"] = list(BALANCED_ORDERS)
        output["projection_coefficient_savings_by_full_arm_and_kind"] = cap_savings
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", type=Path, default=SOURCE)
    parser.add_argument("--deployment", type=Path, help="audit a full-ring capping campaign")
    parser.add_argument("--window", type=Path, help="optional bound CPU window for the deployment")
    parser.add_argument("--balanced", action="store_true", help="use the balanced Batch 018 deployment design")
    args = parser.parse_args()
    if args.window and not args.deployment:
        parser.error("--window requires a deployment campaign")
    if args.balanced and not (args.deployment and args.window):
        parser.error("--balanced requires --deployment and --window")
    report = (replay_deployment(args.deployment, args.window, balanced=args.balanced)
              if args.deployment else result(args.campaign))
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
