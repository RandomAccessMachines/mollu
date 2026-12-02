"""Exhaust capped Trace schedules from the compatible key uses in actual manifests."""

import argparse
from itertools import product
import json
from pathlib import Path

from experiments.execution_provenance import digest_json, sha256, strict_json
from experiments.key_prefix_oracle import (
    ARMS, CAP_KINDS, GROUPED, MIXED, NATIVE, SOURCE, check_bases, key_sizes,
)
from experiments.replay_batch015_review import LOG_SLOTS, N, audit_manifest, require
from experiments.trace_schedule_oracle import material_identity


def draw_demands(block, bases):
    """Normalize the same realized material across three uncapped arms within one draw."""
    manifests = block["manifests_in_execution_order"]
    require(sorted(m["arm"] for m in manifests) == sorted(ARMS), "incomplete same-return arm set")
    family_of = {}
    parents = {}
    fixed = set()
    trace = [dict(), dict()]
    for manifest in manifests:
        for name, parent in audit_manifest(manifest).items():
            identity = (N, *material_identity(parent, bases))
            require(family_of.setdefault(identity, name) == name, "duplicate aliases for one family")
            prior = parents.setdefault(name, parent)
            require(material_identity(prior, bases) == identity[1:], f"incompatible parent for {name}")
            require("projection_parent_sha256" not in parent, "projected view used in place of its parent")
            for use in parent["consumers"]:
                demand = (name, use["level_q_max"] + 1)
                basis = bases[parent["basis"]]
                require(0 <= use["level_q_min"] <= use["level_q_max"] < len(basis["q"])
                        and use["level_p"] + 1 == len(basis["p"]), f"illegal consumer on {name}")
                if use["stage"] == "trace":
                    step = int(use["detail"].removeprefix("step_"))
                    bit = int(parent["kind"] == "exact-galois")
                    require(trace[bit].setdefault(step, demand) == demand, "incompatible Trace choice")
                else:
                    fixed.add(demand)
    require(all(set(choices) == set(range(7)) for choices in trace), "incomplete Trace choices")
    choices = list(zip(*(tuple(group[i] for i in range(7)) for group in trace), strict=True))
    for native, grouped in choices:
        a, b = parents[native[0]], parents[grouped[0]]
        require((a["galois"], a["source"], a["target"]) == (b["galois"], b["source"], b["target"]),
                "Trace choices differ in phase relation")
    return parents, sorted(fixed), choices


def native_prefixable(parent, basis):
    if parent["kind"] not in CAP_KINDS:
        return False
    q_count = len(basis["q"])
    require(len(basis["p"]) == 1 and parent["resident_rows"] == q_count
            and parent["row_payload_q_indices"] == [[i] for i in range(q_count)],
            f"unsupported expanded singleton layout for {parent['id']}")
    return True


def lean_input(parents, fixed, choices, bases):
    """Send the planner storage curves and raw demands, with zero denoting unused."""
    names = sorted(parents)
    index = {name: i for i, name in enumerate(names)}
    curves = []
    for name in names:
        parent = parents[name]
        basis = bases[parent["basis"]]
        n = len(basis["q"])
        if native_prefixable(parent, basis):
            curve = [16 * N * count * (count + 1) for count in range(1, n + 1)]
        else:
            curve = [parent["loaded_coefficient_bytes"]] * n
        require(curve[-1] == parent["loaded_coefficient_bytes"], f"size curve disagrees with receipt for {name}")
        curves.append([0, *curve])
    return {
        "family_ids": names,
        "storage_bytes_by_count": curves,
        "fixed_uses": [[index[name], count] for name, count in fixed],
        "trace_choices": [[[index[name], count] for name, count in pair] for pair in choices],
    }


def exhaustive(parents, fixed, choices, bases):
    """Independently count each projected row and limb of every schedule's closure."""
    names = sorted(parents)
    results = []
    for schedule in product((0, 1), repeat=7):
        uses = [*fixed, *(pair[bit] for pair, bit in zip(choices, schedule, strict=True))]
        caps, coefficients, serialized = [], 0, 0
        for name in names:
            live = sorted({i for consumer, count in uses if consumer == name for i in range(count)})
            caps.append(len(live))
            if not live:
                continue
            parent = parents[name]
            basis = bases[parent["basis"]]
            aux = len(basis["p"])
            q_count = len(basis["q"])
            rows = parent["resident_rows"]
            if native_prefixable(parent, basis):
                selected_rows = set(live).intersection(row[0] for row in parent["row_payload_q_indices"])
                rows = len(selected_rows)
                q_count = sum(i in live for i, _ in enumerate(basis["q"]))
            # Count actual uint64 components on the retained coordinates.
            coefficients += rows * (q_count + aux) * 2 * N * 8
            serialized += key_sizes(parent["kind"], N, q_count, aux, rows)[1]
        results.append({
            "schedule": "".join(map(str, schedule)),
            "maximum_counts": caps,
            "coefficient_bytes": coefficients,
            "serialized_bytes": serialized,
        })
    return results


def run(source):
    raw = source.read_bytes()
    campaign = strict_json(raw)
    require(campaign["mode"] == "mixed-one-p" and campaign["log_n"] == N.bit_length() - 1
            and campaign["log_slots"] == LOG_SLOTS, "expected the recorded same-return inventory")
    bases = campaign["exact_bases"]
    check_bases(bases)
    blocks = campaign["key_blocks"]
    require(len(blocks) == campaign["required_independent_draws"] == 4, "incomplete source inventory")
    parents, fixed, choices = draw_demands(blocks[0], bases)
    data = lean_input(parents, fixed, choices, bases)
    states = exhaustive(parents, fixed, choices, bases)
    for block in blocks[1:]:
        others = draw_demands(block, bases)
        require(lean_input(*others, bases) == data and exhaustive(*others, bases) == states,
                "schedule geometry depends on the independent key draw")
    lowest = min(state["coefficient_bytes"] for state in states)
    minima = [state for state in states if state["coefficient_bytes"] == lowest]
    endpoints = {bits: next(state for state in states if state["schedule"] == bits)
                 for bits in ("0000000", "0111111", "1111111")}
    shared_index = data["family_ids"].index("native-15873")
    zero = endpoints["0000000"]
    shared_grouped = next(s for s in states if s["schedule"] == "1000000")
    shared_curve = data["storage_bytes_by_count"][shared_index]
    shared_native_count = zero["maximum_counts"][shared_index]
    shared_suffix_count = shared_grouped["maximum_counts"][shared_index]
    grouped_index = data["trace_choices"][0][1][0]
    grouped_bytes = data["storage_bytes_by_count"][grouped_index][shared_grouped["maximum_counts"][grouped_index]]
    upgrade = shared_curve[shared_native_count] - shared_curve[shared_suffix_count]
    require(shared_grouped["coefficient_bytes"] - zero["coefficient_bytes"] == grouped_bytes - upgrade,
            "unexpected first-step family interaction")
    families = []
    for name in data["family_ids"]:
        parent = parents[name]
        families.append({
            "id": name,
            "parent_material_sha256": parent["material_sha256"],
            "source": parent["source"], "target": parent["target"], "basis": parent["basis"],
            "degree": N, "galois": parent.get("galois"), "format": parent["format"],
            "kind": parent["kind"], "rows": parent["row_payload_q_indices"],
        })
    output = {
        "source_sha256": sha256(raw),
        "compiled_source_revision": campaign["compiled_source_revision"],
        "source_draws": len(blocks),
        "lean_input_sha256": digest_json(data),
        "compatibility_scope": "Within one realized draw, ordered Q/P and pinned expanded representation",
        "families": families,
        "exact_bases": bases,
        "schedules": states,
        "minima": minima,
        "endpoint_bytes": {
            arm: {field: endpoints[bits][field] for field in ("coefficient_bytes", "serialized_bytes")}
            for arm, bits in ((NATIVE, "0000000"), (MIXED, "0111111"), (GROUPED, "1111111"))
        },
        "first_step": {
            "family": "native-15873",
            "native_level": shared_native_count - 1,
            "suffix_only_level": shared_suffix_count - 1,
            "native_prefix_upgrade_bytes": upgrade,
            "separate_grouped_bytes": grouped_bytes,
            "net_saving_from_native_bytes": grouped_bytes - upgrade,
        },
        "any_schedule_meets_10_percent_target": 10 * lowest <= 9 * zero["coefficient_bytes"],
    }
    return data, output


def compare_lean(reference, result):
    def coefficients(state):
        return {k: state[k] for k in ("schedule", "maximum_counts", "coefficient_bytes")}

    actual = result["schedules"]
    expected = list(map(coefficients, reference["schedules"]))
    require(len(actual) == len(expected) == 128, "incomplete Lean output")
    require(sorted(actual, key=lambda state: state["schedule"]) == expected, "Lean closure or cost mismatch")
    require(result["minimum"] in tuple(map(coefficients, reference["minima"])), "Lean gave a nonminimum schedule")


def compare_access(data, reference, path):
    receipt = strict_json(path.read_bytes())
    require(receipt["ring_degree"] == N and receipt["slots"] == 1 << LOG_SLOTS,
            "wrong geometry for actual consumer inventory")
    manifests = [w["manifest"] for w in receipt["workers"] if w["manifest"]["arm"] in ARMS]
    bases = reference["exact_bases"]
    observed = draw_demands({"manifests_in_execution_order": manifests}, bases)
    require(lean_input(*observed, bases) == data and exhaustive(*observed, bases) == reference["schedules"],
            "full-ring diagnostic differs from the reference schedule geometry")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--lean-input", action="store_true", help="emit normalized raw uses and storage curves")
    mode.add_argument("--lean-output", type=Path, help="compare all schedules and the planner minimum")
    parser.add_argument("--access", type=Path, help="also compare the actual full-ring diagnostic inventory")
    args = parser.parse_args()
    data, reference = run(args.source)
    if args.lean_output is not None:
        compare_lean(reference, strict_json(args.lean_output.read_bytes()))
    if args.access is not None:
        compare_access(data, reference, args.access)
    print(json.dumps(data if args.lean_input else reference, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
