"""Independent audit of the frozen two-cycle CKKS comparison."""

import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
import json
import math
from pathlib import Path
from statistics import median, quantiles


ONE_P = (72057594038321153,)
ASYMMETRIC_P = (*ONE_P, 786433)
N = 32768
LOG_SLOTS = 7
SLOTS = 1 << LOG_SLOTS
LIMB_BYTES = N * 8
TOLERANCE = 2e-4
SCALE = 1 << 31
NATIVE = "native"
GROUPED = "grouped"
ONE_P_GROUPED = "one-p-return-grouped-trace"
ONE_P_MIXED = "one-p-return-mixed-trace"
TWO_P_MIXED = "two-p-return-mixed-trace"
MIXED_ARMS = (ONE_P_MIXED, TWO_P_MIXED)
TWO_P_RETURN_ARMS = (GROUPED, TWO_P_MIXED)
MIXED_ORDERS = ((0, 1, 2), (2, 1, 0), (1, 2, 0), (0, 2, 1))
MODES = {
    "pilot": (1500, 1, (NATIVE, GROUPED)),
    "confirmation": (1600, 4, (NATIVE, GROUPED)),
    "crossed": (1700, 2, (NATIVE, ONE_P_GROUPED)),
    "mixed-one-p": (1800, 4, (NATIVE, ONE_P_GROUPED, ONE_P_MIXED)),
    "mixed-two-p": (1900, 4, (NATIVE, GROUPED, TWO_P_MIXED)),
}
Q = (
    1099512938497, 2147352577, 2146959361, 2148728833, 34359410689,
    34359214081, 34357444609, 36028797019488257, 36028797020209153,
    36028797017456641, 36028797020602369, 36028797020864513,
    36028797023420417, 36028797014704129, 36028797014573057,
    4503599627763713, 4503599628353537,
)


def layout_partitions():
    """The two fourteen-row partitions as sets of exact Q-limb indices."""
    singletons = [[i] for i in range(7, len(Q))]
    return {
        "contiguous": [[0, 1], [2, 3], [4, 5], [6], *singletons],
        "indexed": [[0], [1, 5], [2, 4], [3, 6], *singletons],
    }


def cap_lower_bound():
    cap = math.prod(ASYMMETRIC_P) // 4
    valid_pairs = {pair for pair in combinations(range(len(Q)), 2) if math.prod(Q[i] for i in pair) <= cap}
    eligible = {i for pair in valid_pairs for i in pair}
    smallest_triple = math.prod(sorted(Q)[:3])
    require(smallest_triple > cap, "cap permits larger groups")
    row_lower_bound = len(Q) - len(eligible) // 2
    maximal_pairings = [groups for groups in combinations(valid_pairs, len(eligible) // 2)
                        if len({i for pair in groups for i in pair}) == 2 * len(groups)]
    # The public linear proxy assumes the same per-row error-norm envelope.
    def digit_products_sum(groups):
        used = {i for pair in groups for i in pair}
        return sum(Q[i] for i in range(len(Q)) if i not in used) + sum(Q[a] * Q[b] for a, b in groups)

    minimum_weight = min(map(digit_products_sum, maximal_pairings))
    partitions = layout_partitions()
    weights = {arm: sum(math.prod(Q[i] for i in group) for group in partition)
               for arm, partition in partitions.items()}
    require(all(len(rows) == row_lower_bound for rows in partitions.values()), "unattained cap lower bound")
    require(weights["indexed"] == minimum_weight, "indexed proxy is above the cap-constrained minimum")
    return {
        "cap": str(cap),
        "smallest_triple_product": str(smallest_triple),
        "pair_eligible_q_indices": sorted(eligible),
        "minimum_full_prefix_row_count": row_lower_bound,
        "minimum_row_partition_count": len(maximal_pairings),
        "digit_products_sum": {arm: str(weight) for arm, weight in weights.items()},
    }


def rotation_support(terms, slots, width):
    offsets = {offset % slots for offset in terms}
    baby = {offset % width for offset in offsets}
    giant = {offset - offset % width for offset in offsets}
    return baby, giant


def skew_two_bsgs_rotations(terms, slots):
    """Pinned DFT width rule using exact integer comparisons of rotation counts."""
    width = 1
    chosen = 1
    while width < slots:
        baby, giant = rotation_support(terms, slots, width)
        baby_count, giant_count = len(baby - {0}), len(giant - {0})
        if giant_count > 0 and baby_count == 2 * giant_count:
            chosen = width
            break
        if baby_count > 2 * giant_count:
            chosen = width // 2
            break
        width *= 2
    baby, giant = rotation_support(terms, slots, chosen)
    return (baby | giant) - {0}


def dft_supports(encode, factors, log_slots=LOG_SLOTS):
    """Form the possible diagonals by composing cyclic butterfly supports."""
    remaining = log_slots
    merge = []
    for factors_left in range(factors, 0, -1):
        layers = (remaining + factors_left - 1) // factors_left
        merge.append(layers)
        remaining -= layers
    if not encode:
        merge.reverse()
    remaining = log_slots
    active_slots = 1 << log_slots
    for factor, layers in enumerate(merge):
        # The first inverse repacking factor combines the two slot halves.
        repack = not encode and factor == 0
        slots = 2 * active_slots if repack else active_slots
        terms = {0, active_slots} if repack else {0}
        for step in range(remaining, remaining - layers, -1):
            roll = 1 << (step - 1 if encode else log_slots - step)
            terms = {(base + offset) % slots for base in terms for offset in (0, -roll, roll)}
        yield terms
        remaining -= layers


def galois(offset, n=N):
    return pow(5, offset, 2 * n)


def trace_galois_sequence(n=N, log_slots=LOG_SLOTS):
    return [galois(1 << j, n) for j in range(log_slots, n.bit_length() - 2)]


def use(stage, detail, q_level, p_level=0, q_max=None):
    return {
        "stage": stage,
        "detail": detail,
        "level_q_min": q_level,
        "level_q_max": q_level if q_max is None else q_max,
        "level_p": p_level,
    }


def suffix_key_uses(n=N, log_slots=LOG_SLOTS):
    """Derive active prefixes independently from the frozen factorization and rescale schedule."""
    uses = {}

    def need(g, description):
        uses.setdefault(g, []).append(description)

    for encode, factors, stage, level in ((True, 2, "coeffs_to_slots", 16),
                                          (False, 3, "slots_to_coeffs", 6)):
        for factor, terms in enumerate(dft_supports(encode, factors, log_slots)):
            for rotation in skew_two_bsgs_rotations(terms, 2 << log_slots):
                need(galois(rotation, n), use(stage, f"factor_{factor}", level - factor))
    need(2 * n - 1, use("coeffs_to_slots", "conjugate", 14))
    need(galois(1 << log_slots, n), use("coeffs_to_slots", "repack", 14))
    need(galois(1 << (log_slots - 1), n), use("application", "projection", 3))
    return uses


def dependencies():
    """Derive actual one-P suffix dependencies and their overlap with Trace."""
    stages = {}
    for g, uses in suffix_key_uses().items():
        for entry in uses:
            stages.setdefault(entry["stage"], set()).add(g)
    stages["trace"] = set(trace_galois_sequence())
    return stages


def geometry():
    traces = dependencies()
    suffix = set.union(*(ids for name, ids in traces.items() if name != "trace"))
    trace = traces["trace"]
    one_row = 2 * LIMB_BYTES * (len(Q) + len(ONE_P))
    two_row = 2 * LIMB_BYTES * (len(Q) + len(ASYMMETRIC_P))
    one_gk = len(Q) * one_row
    two_gk = 14 * two_row
    low_bridge = 4 * LIMB_BYTES
    return {
        "public_group_cap": cap_lower_bound(),
        "consumer_galois_ids": {consumer: sorted(ids) for consumer, ids in traces.items()},
        "suffix_galois_ids": sorted(suffix),
        "trace_overlap_galois_ids": sorted(trace & suffix),
        "full_prefix_coeff_bytes": {
            "native": (len(suffix | trace) + 1) * one_gk + one_row + low_bridge,
            "grouped": (len(suffix) + 1) * one_gk + len(trace) * two_gk + two_row + low_bridge,
        },
        "trace_pair_product_bit_lengths": {
            strategy: [math.prod(Q[i] for i in row).bit_length() for row in rows if len(row) > 1]
            for strategy, rows in layout_partitions().items()
        },
    }


def require(condition, message):
    if not condition:
        raise ValueError(message)


def expected_bases():
    return {
        label: {"q": list(q), "p": list(p), "qp_decimal": str(math.prod((*q, *p)))}
        for label, q, p in (
            ("q0-p0", Q[:1], ONE_P),
            ("full-q-p0", Q, ONE_P),
            ("full-q-p0p1", Q, ASYMMETRIC_P),
        )
    }


def expected_manifest(arm, layout, n=N, log_slots=LOG_SLOTS):
    bases = expected_bases()
    native_basis, asymmetric_basis = "full-q-p0", "full-q-p0p1"
    require(arm in (NATIVE, GROUPED, ONE_P_GROUPED, *MIXED_ARMS), "unknown pipeline arm")
    if arm == NATIVE:
        require(layout == "", "unexpected grouped layout in native arm")
    else:
        require(layout in layout_partitions(), "unknown grouped layout")
    two_p_return = arm in TWO_P_RETURN_ARMS
    return_basis = asymmetric_basis if two_p_return else native_basis
    singletons = [[i] for i in range(len(Q))]
    groups = layout_partitions()
    keys = {}

    formats = {
        "low-switch": "lattigo-uncompressed-evk",
        "aggregate-return": "summed-qp-ntt-montgomery-row",
        "relinearization": "lattigo-uncompressed-evk",
        "native-galois": "lattigo-uncompressed-galois",
        "exact-galois": "indexed-qp-ntt-montgomery-rows",
    }

    def record(id_, kind, basis, source, target, rows, payload, consumers):
        coefficient_bytes = rows * 2 * n * 8 * (len(bases[basis]["q"]) + len(bases[basis]["p"]))
        limb_count = len(bases[basis]["q"]) + len(bases[basis]["p"])
        # Each row has two QP polynomials, each containing two length-prefixed
        # limb matrices. Native gadget rows add their base-two/vector lengths.
        row_header = 32 + 16 * limb_count
        gadget_header = (16 + 16 * rows) if kind in (
            "low-switch", "relinearization", "native-galois"
        ) else 0
        serialized_bytes = coefficient_bytes + rows * row_header + gadget_header
        serialized_bytes += 16 if kind == "native-galois" else 0
        keys[id_] = {
            "id": id_,
            "kind": kind, "basis": basis, "source": source, "target": target, "format": formats[kind],
            "resident_rows": rows, "row_payload_q_indices": payload,
            "consumers": consumers,
            "loaded_coefficient_bytes": coefficient_bytes,
            "serialized_bytes": serialized_bytes,
        }

    record("bridge", "low-switch", "q0-p0", "dense", "sparse", 1, [[0]],
           [use("dense_to_sparse", "low bridge", 0)])
    return_groups = groups["contiguous"] if two_p_return else singletons
    record(f"return-{return_basis}", "aggregate-return", return_basis, "sparse", "dense",
           1, return_groups, [use("aggregate_return", "shared digit", 16, int(two_p_return))])
    record("relin", "relinearization", native_basis, "dense^2", "dense",
           len(Q), singletons, [use("eval_mod", "consumed-stage interval", 6, q_max=14)])

    native_uses = suffix_key_uses(n, log_slots)
    trace_ids = trace_galois_sequence(n, log_slots)
    native_trace_count = len(trace_ids) if arm == NATIVE else int(arm in MIXED_ARMS)
    for step, g in enumerate(trace_ids[:native_trace_count]):
        native_uses.setdefault(g, []).append(use("trace", f"step_{step}", 16))
    for g, consumers in native_uses.items():
        id_ = f"native-{g}"
        record(id_, "native-galois", native_basis, "dense", f"sigma_{g}^-1(dense)",
               len(Q), singletons, consumers)
        keys[id_]["galois"] = g
    if arm != NATIVE:
        for step in range(native_trace_count, len(trace_ids)):
            g = trace_ids[step]
            id_ = f"grouped-{g}"
            record(id_, "exact-galois", asymmetric_basis, "dense", f"sigma_{g}^-1(dense)",
                   len(groups[layout]), groups[layout], [use("trace", f"step_{step}", 16, 1)])
            keys[id_]["galois"] = g
    return keys


def valid_hash(value):
    return (isinstance(value, str) and len(value) == 64
            and all(c in "0123456789abcdef" for c in value))


def key_identity(item):
    return item["kind"], item["basis"], item.get("galois")


def audit_manifest(manifest, n=N, log_slots=LOG_SLOTS):
    arm = manifest["arm"]
    layout = manifest.get("grouped_trace_layout", "")
    require(manifest["log_n"] == n.bit_length() - 1 and manifest["log_slots"] == log_slots,
            "wrong manifest profile")
    expected = expected_manifest(arm, layout, n, log_slots)
    entries = manifest["keys"]
    ids = [item["id"] for item in entries]
    actual = {key_identity(item): item for item in entries}
    required = {key_identity(item): item for item in expected.values()}
    require(len(ids) == len(set(ids)) == len(actual) and set(actual) == set(required),
            f"{arm}: wrong key closure")
    for identity_, item in actual.items():
        id_ = item["id"]
        properties = required[identity_]
        for name, value in properties.items():
            got = item[name]
            if name == "consumers":
                got, value = [sorted(json.dumps(entry, sort_keys=True) for entry in uses) for uses in (got, value)]
            require(got == value, f"{arm}: incompatible {name} on {id_}")
        require(item["serialized_bytes"] > item["loaded_coefficient_bytes"]
                and valid_hash(item["material_sha256"]),
                f"{arm}: bad serialized key receipt for {id_}")
        require(item["generation_ns"] >= 0 and item["aggregation_ns"] >= 0
                and item["serialization_and_hash_ns"] > 0,
                f"{arm}: missing issuance timings for {id_}")
    return {item["id"]: item for item in manifest["keys"]}


def five_number(values):
    if len(values) == 1:
        return values * 5
    q1, _, q3 = quantiles(values, n=4, method="inclusive")
    return [min(values), q1, median(values), q3, max(values)]


STAGES = ("copy_and_drop", "scale_down", "dense_to_sparse", "aggregate_return", "trace",
          "coeffs_to_slots", "eval_mod", "slots_to_coeffs", "application")
MEMORY_FIELDS = ("loaded_key_coefficient_bytes", "loaded_key_serialized_bytes",
                 "post_gc_heap_before_key_load_bytes", "post_gc_heap_after_key_load_bytes",
                 "post_gc_heap_after_binding_and_input_load_bytes", "post_gc_heap_after_warmup_bytes",
                 "return_scratch_coefficient_bytes", "grouped_trace_scratch_coefficient_bytes",
                 "return_output_buffer_bytes", "peak_process_rss_through_online_bytes")
SETUP_FIELDS = ("public_plan_preparation_ns", "key_loading_and_validation_ns",
                "bind_and_explicit_scratch_preparation_ns", "input_loading_and_validation_ns")


def audit_accuracy(accuracy, *, enforce_contract=True, log_slots=LOG_SLOTS):
    expected = {"level": 2, "degree": 1, "log_slots": log_slots, "log_rows": 0,
                "ntt": True, "montgomery": False, "batched": True, "bit_reversed": False}
    for name, value in expected.items():
        require(accuracy[name] == value, f"incorrect projection metadata for {name}")
    scale = accuracy["scale"]
    require(math.isfinite(scale) and scale > 0 and abs(math.log2(scale / SCALE)) <= 1e-9,
            "incorrect projection scale")
    max_error = accuracy["max_absolute"]
    for metric in ("max_absolute", "rms", "max_relative", "max_imaginary_error"):
        require(math.isfinite(accuracy[metric]) and accuracy[metric] >= 0, f"invalid {metric}")
    if enforce_contract:
        require(max_error <= TOLERANCE, "projection tolerance failure")
    require(accuracy["rms"] <= max_error + 1e-15 and accuracy["max_imaginary_error"] <= max_error + 1e-15,
            "inconsistent complex error summaries")
    require(0 <= accuracy["relative_slots"] <= 1 << log_slots, "invalid number of relative-error slots")


def audit_worker(worker, manifest, inputs, seen_outputs, n, log_slots):
    limb_bytes = 8 * n
    arm = worker["arm"]
    require(arm == manifest["arm"] and not worker.get("worker_failure"), "incorrect or failed worker")
    bank = audit_manifest(manifest, n, log_slots)
    require(set(worker["loaded_key_ids"]) == set(bank)
            and len(worker["loaded_key_ids"]) == len(bank), "incorrect loaded key inventory")
    for metric, entry in (("loaded_key_serialized_bytes", "serialized_bytes"),
                          ("loaded_key_coefficient_bytes", "loaded_coefficient_bytes")):
        require(worker[metric] == sum(key[entry] for key in bank.values()), f"{arm}: bad {metric} accounting")
    require(worker["completed_two_cycle_warmups"] == 1 and worker["warmup_input"] == inputs[0],
            "warmup mismatch")
    iq, ip = len(Q), len(ASYMMETRIC_P) if arm in TWO_P_RETURN_ARMS else len(ONE_P)
    require(worker["return_scratch_coefficient_bytes"] == limb_bytes * (1 + 2 * iq + 3 * (iq + ip)),
            "unexpected explicit return scratch size")
    require(worker["return_output_buffer_bytes"] == limb_bytes * 2 * iq, "wrong return output size")
    trace_scratch = 0 if arm == "native" else limb_bytes * (8 * iq + 3 * (iq + len(ASYMMETRIC_P)))
    require(worker["grouped_trace_scratch_coefficient_bytes"] == trace_scratch, "wrong grouped Trace scratch size")
    for metric in MEMORY_FIELDS + SETUP_FIELDS:
        require(worker[metric] >= 0, f"invalid {metric}")
    require(worker["peak_process_rss_through_online_bytes"] > 0, "missing peak process RSS")
    require(len(worker["samples"]) == len(inputs) - 1, "missing sample(s)")
    stage_sums = []
    for declared, sample in zip(inputs[1:], worker["samples"], strict=True):
        require(sample["input"] == declared, "timed input pairing mismatch")
        require(sample["two_cycle_online_ns"] > 0, "missing online timing")
        require(len(sample["cycles"]) == 2, "missing cycle")
        source = declared["ciphertext_sha256"]
        stages = {stage: 0 for stage in STAGES}
        for cycle in sample["cycles"]:
            require(not cycle.get("failure") and cycle["pre_drop_input_sha256"] == source,
                    "output failure or broken chained state")
            source = cycle["projected_output_sha256"]
            require(valid_hash(source) and source not in seen_outputs, "invalid or repeated output ciphertext")
            seen_outputs.add(source)
            audit_accuracy(cycle["accuracy"], log_slots=log_slots)
            require(tuple(observation["name"] for observation in cycle["stages"]) == STAGES,
                    "missing or invalid timing stage")
            for observation in cycle["stages"]:
                require(observation["ns"] > 0, "invalid stage timing")
                stages[observation["name"]] += observation["ns"]
        require(sum(stages.values()) <= sample["two_cycle_online_ns"], "inconsistent timing boundaries")
        stage_sums.append(stages)
    return bank, stage_sums


def paired_summary(pairs):
    ratios = [grouped / native for native, grouped in pairs]
    differences = [grouped - native for native, grouped in pairs]
    return {
        "count": len(pairs),
        "candidate_faster_count": sum(delta < 0 for delta in differences),
        "ratio_min_q1_median_q3_max": five_number(ratios),
        "difference_ns_min_q1_median_q3_max": five_number(differences),
    }


def audit_layout(report):
    require(report["log_n"] == 15 and report["log_slots"] == LOG_SLOTS, "wrong layout-pilot workload")
    require(report["exact_bases"] == expected_bases(), "wrong layout-pilot bases")
    require(len(report["key_blocks"]) == 2, "wrong layout-pilot draw count")
    require(report["gomaxprocs"] == 2, "wrong layout-pilot thread count")
    layouts = layout_partitions()
    require(set(report["groups"]) == set(layouts), "wrong layout-pilot arms")
    union = {tuple(group) for partition in layouts.values() for group in partition}
    wide_load = {}
    for layout, partition in layouts.items():
        groups = report["groups"][layout]
        require([entry["indices"] for entry in groups] == partition, f"wrong {layout} partition")
        transforms = len(Q) + len(partition) * (len(Q) + len(ASYMMETRIC_P)) - len(Q)
        transforms += 2 * len(ASYMMETRIC_P) + 2 * len(Q)
        require(transforms == report["limb_transforms_per_switch_model"], "limb transform count mismatch")
        wide_load[layout] = 0.0
        for members, observed in zip(partition, groups, strict=True):
            product = math.prod(Q[i] for i in members)
            require(observed["product_decimal"] == str(product)
                    and observed["integer_bit_length"] == product.bit_length()
                    and product <= math.prod(ASYMMETRIC_P) // 4, "invalid group product or cap")
            if len(members) == 2:
                # A centered uniform digit is a thought experiment, not a
                # distributional premise for the evolving Trace ciphertext.
                wide_load[layout] += max(0, product - ((1 << 65) - 1)) / product

    all_pairs, by_draw, by_order = [], {}, {arm: [] for arm in layouts}
    errors = {arm: [] for arm in layouts}
    seen_inputs = set()
    for draw, block in enumerate(report["key_blocks"]):
        digest = block["pre_trace_sha256"]
        require(block["independent_key_draw"] == draw and valid_hash(digest)
                and digest not in seen_inputs, "bad layout-pilot input hash or draw")
        seen_inputs.add(digest)
        require(block["issued_rows_per_rotation"] == len(union)
                and block["identical_rows_per_rotation"] == 28 - len(union), "shared key-row count mismatch")
        checks = block["one_p_suffix_projection_checks"]
        require(len(checks) == 2 and {item["layout"] for item in checks} == set(layouts),
                "missing layout correctness checks")
        for check in checks:
            accuracy = check["output_accuracy"]
            audit_accuracy(accuracy, enforce_contract=False)
            within = accuracy["max_absolute"] <= TOLERANCE
            require(within == (not check.get("failure")), "layout gate inconsistent with complex error")
            errors[check["layout"]].append(accuracy["max_absolute"])
        require(len(block["timing"]) == 4, "missing layout timing observations")
        block_pairs = []
        for pair in range(2):
            observations = block["timing"][2 * pair: 2 * pair + 2]
            order = ("contiguous", "indexed") if (draw + pair) % 2 == 0 else ("indexed", "contiguous")
            times = {}
            for pos, (arm, observation) in enumerate(zip(order, observations, strict=True)):
                require(observation["input_sha256"] == digest and observation["key_block"] == draw
                        and observation["pair"] == pair and observation["position"] == pos
                        and observation["arm"] == arm and observation["online_ns"] > 0, "bad layout timing pair")
                times[arm] = observation["online_ns"]
            result = times["contiguous"], times["indexed"]
            all_pairs.append(result)
            block_pairs.append(result)
            by_order[order[0]].append(result)
        by_draw[draw] = paired_summary(block_pairs)
    qualified = {arm for arm, maxima in errors.items() if max(maxima) <= TOLERANCE}
    require(bool(qualified), "neither layout qualified")
    faster_ratio = median(indexed / contiguous for contiguous, indexed in all_pairs)
    draw_ratios = [summary["ratio_min_q1_median_q3_max"][2] for summary in by_draw.values()]
    if len(qualified) == 1:
        chosen = next(iter(qualified))
    elif faster_ratio >= 1 / 0.97 and all(value > 1 for value in draw_ratios):
        chosen = "contiguous"
    else:
        chosen = "indexed"
    require(report["selected_layout"] == chosen, "selected layout disagrees with frozen rule")
    return {
        "compiled_source_revision": report["compiled_source_revision"],
        "selected_layout": chosen,
        "qualifying_layouts": sorted(qualified),
        "max_projection_error_by_draw": errors,
        "rows_shared_per_rotation": 28 - len(union),
        "paired_indexed_over_contiguous": paired_summary(all_pairs),
        "by_key_draw": by_draw,
        "by_first_arm": {arm: paired_summary(items) for arm, items in by_order.items()},
        "wide_division_calls_per_target_uniform_centered_model": wide_load,
    }


def audit_campaign(report, *, small_mixed=False):
    mode = report["mode"]
    require(mode in MODES, "unknown campaign mode")
    n, log_slots, inputs_per_draw = N, LOG_SLOTS, 2
    offset, draws, arms = MODES[mode]
    if small_mixed:
        require(mode == "mixed-one-p", "wrong mode for small mixed receipt")
        n, log_slots, draws, inputs_per_draw = 2048, 3, 1, 1
    require(report["accepted"] is True and draws == report["required_independent_draws"] == len(report["key_blocks"]),
            "comparison failed or lacks independent blocks")
    require(report["grouped_trace_layout"] == "indexed", "campaign layout differs from frozen indexed layout")
    require(report["required_timed_inputs_per_draw"] == inputs_per_draw, "wrong within-block count")
    require(report["log_n"] == n.bit_length() - 1 and report["log_slots"] == log_slots, "wrong workload geometry")
    require(report["gomaxprocs"] == 2 and report["gomemlimit"] == "6800MiB", "wrong worker environment")
    require(report["row_error_sampler"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "wrong row error law")
    bases = report["exact_bases"]
    require(bases == expected_bases()
            and all(type(p) is int for basis in bases.values() for limb in ("q", "p") for p in basis[limb]),
            "wrong exact Q/P data")
    require(report["dense_ternary_weight"] == n // 2 and report["sparse_ternary_weight"] == 32,
            "wrong key law")
    suffix_count = len(suffix_key_uses(n, log_slots))
    seen_inputs, seen_outputs, seen_bridge, seen_worker_pids = set(), set(), set(), set()
    positions = {arm: [0] * len(arms) for arm in arms}
    observations = {arm: [] for arm in arms}
    comparisons = {
        pair: {"per_key": {}, "pairs": [], "by_order": {arm: [] for arm in pair},
               "stage_pairs": {stage: [] for stage in STAGES}}
        for pair in combinations(arms, 2)
    }
    for draw, block in enumerate(report["key_blocks"]):
        require(block["independent_key_draw"] == draw, "wrong block identity")
        inputs = block["inputs_warmup_then_timed"]
        require([item["public_fixture"] for item in inputs]
                == [offset + 10 * draw + index for index in range(inputs_per_draw + 1)], "wrong fixture sequence")
        for item in inputs:
            digest = item["ciphertext_sha256"]
            require(valid_hash(digest) and digest not in seen_inputs, "invalid or repeated input")
            seen_inputs.add(digest)
        if len(arms) == 3:
            expected_order = [arms[i] for i in MIXED_ORDERS[draw]]
        else:
            expected_order = list(arms if draw % 2 == 0 else reversed(arms))
        for field in ("manifests_in_execution_order", "workers_in_execution_order"):
            require([entry["arm"] for entry in block[field]] == expected_order, f"wrong order for {field}")
        workers, keys, stages = {}, {}, {}
        for position, (manifest, worker) in enumerate(
            zip(block["manifests_in_execution_order"], block["workers_in_execution_order"], strict=True)
        ):
            arm = worker["arm"]
            require(manifest.get("grouped_trace_layout", "") == ("" if arm == NATIVE else report["grouped_trace_layout"]),
                    "grouped layout mismatch")
            keys[arm], stages[arm] = audit_worker(worker, manifest, inputs, seen_outputs, n, log_slots)
            workers[arm] = worker
            observations[arm].append(worker)
            positions[arm][position] += 1
            pid = worker["pid"]
            require(type(pid) is int and pid > 0 and pid not in seen_worker_pids, "invalid or repeated worker PID")
            seen_worker_pids.add(pid)
        for arm_a, arm_b in comparisons:
            material_a = {key_identity(key): key for key in keys[arm_a].values()}
            material_b = {key_identity(key): key for key in keys[arm_b].values()}
            shared = material_a.keys() & material_b.keys()
            expected_shared = (len(material_b) if arm_a != NATIVE else
                               suffix_count + 2 + (arm_b not in TWO_P_RETURN_ARMS))
            require(len(shared) == expected_shared, "unexpected shared material count")
            for identity in shared:
                # Each manifest validates basis, payload, source, target and
                # format. Consumer edges may differ for the same loaded key.
                require(material_a[identity]["material_sha256"] == material_b[identity]["material_sha256"],
                        f"different realized material for compatible shared key {identity}")
            pair = comparisons[arm_a, arm_b]
            timed = [(left["two_cycle_online_ns"], right["two_cycle_online_ns"]) for left, right in
                     zip(workers[arm_a]["samples"], workers[arm_b]["samples"], strict=True)]
            pair["per_key"][draw] = timed
            first = min((arm_a, arm_b), key=expected_order.index)
            pair["by_order"][first].extend(timed)
            pair["pairs"].extend(timed)
            for left, right in zip(stages[arm_a], stages[arm_b], strict=True):
                for stage in STAGES:
                    pair["stage_pairs"][stage].append((left[stage], right[stage]))
        bridge = keys[NATIVE]["bridge"]["material_sha256"]
        require(bridge not in seen_bridge, "repeated key draw")
        seen_bridge.add(bridge)

    metrics = {}
    for arm, workers in observations.items():
        samples = [sample for worker in workers for sample in worker["samples"]]
        result = {name: median([worker[name] for worker in workers])
                  for name in MEMORY_FIELDS + SETUP_FIELDS}
        result["post_gc_key_heap_delta_bytes_median"] = median([
            worker["post_gc_heap_after_key_load_bytes"] - worker["post_gc_heap_before_key_load_bytes"]
            for worker in workers
        ])
        result["two_cycle_online_ns"] = five_number([sample["two_cycle_online_ns"] for sample in samples])
        result["median_sample_heap_allocated_bytes"] = median([sample["heap_allocated_bytes"] for sample in samples])
        result["median_sample_allocation_count"] = median([sample["allocation_count"] for sample in samples])
        result["total_timed_gc_cycles"] = sum(sample["gc_cycles"] for sample in samples)
        result["cycle_max_errors"] = [
            max(sample["cycles"][i]["accuracy"]["max_absolute"] for sample in samples) for i in range(2)
        ]
        result["cycle_median_rms_errors"] = [
            median([sample["cycles"][i]["accuracy"]["rms"] for sample in samples]) for i in range(2)
        ]
        result["cycle_max_imaginary_errors"] = [
            max(sample["cycles"][i]["accuracy"]["max_imaginary_error"] for sample in samples) for i in range(2)
        ]
        metrics[arm] = result
    evidence = {
        "compiled_source_revision": report["compiled_source_revision"],
        "mode": mode,
        "grouped_trace_layout": report["grouped_trace_layout"],
        "independent_draws": draws,
    }
    if len(arms) == 2:
        evidence.update(comparison_summary(*arms, comparisons[arms]))
    else:
        evidence["comparison_by_reference_then_candidate"] = {
            f"{a} / {b}": comparison_summary(a, b, pairs)
            for (a, b), pairs in comparisons.items()
        }
        evidence["process_position_counts"] = positions
        evidence["mixed_phase_outside_timing"] = audit_mixed_phases(report["key_blocks"][0], n, log_slots)
    evidence["worker_metrics"] = metrics
    return evidence


def integer_norm(value, modulus):
    require(isinstance(value, str) and value.isdigit(), "missing exact integer phase norm")
    result = int(value)
    require(result <= modulus // 2 and str(result) == value, "noncanonical centered phase norm")
    return result


def audit_mixed_phases(block, n, log_slots):
    worker, = (w for w in block["workers_in_execution_order"] if w["arm"] in MIXED_ARMS)
    projection_cycles = worker["samples"][0]["cycles"]
    phases = block["mixed_phase_outside_timing"]
    require(len(phases) == len(projection_cycles) == 2, "missing mixed phase diagnostics")
    gals = trace_galois_sequence(n, log_slots)
    modulus = math.prod(Q)
    for cycle_index, (cycle, phase) in enumerate(zip(projection_cycles, phases, strict=True), 1):
        require(phase["cycle"] == cycle_index and phase["input_sha256"] == cycle["pre_drop_input_sha256"]
                and phase["projection_sha256"] == cycle["projected_output_sha256"]
                and valid_hash(phase["final_trace_ciphertext_sha256"]), "phase diagnostics lost the output chain")
        integer_norm(phase["input_phase_residual_linf_q0"], Q[0])
        integer_norm(phase["bridge_phase_residual_linf_q0"], Q[0])
        integer_norm(phase["return_phase_residual_linf_q"], modulus)
        return_norm = integer_norm(phase["normalized_return_residual_linf_q"], modulus)
        combined_norm, trace_norm = return_norm, 0
        require([step["galois"] for step in phase["steps"]] == gals, "wrong observed phase order")
        for index, step in enumerate(phase["steps"]):
            kind = "native" if index == 0 else "grouped"
            require(step["key_id"] == f"{kind}-{gals[index]}" and step["key_id"] in worker["loaded_key_ids"],
                    "phase observations name a different execution key")
            local = integer_norm(step["local_residual_linf"], modulus)
            next_trace = integer_norm(step["trace_only_residual_linf"], modulus)
            next_return = integer_norm(step["propagated_return_residual_linf"], modulus)
            next_combined = integer_norm(step["residual_with_return_linf"], modulus)
            require(next_trace <= 2 * trace_norm + local and next_return <= 2 * return_norm
                    and next_combined <= 2 * combined_norm + local
                    and abs(next_trace - next_return) <= next_combined <= next_trace + next_return,
                    "mixed phase scalar norms violate a necessary composition bound")
            trace_norm, return_norm, combined_norm = next_trace, next_return, next_combined
    return phases


def audit_schedule_oracle(path, source):
    """Check both exhaustive tables from independent geometry and byte formulas."""
    raw = source.read_bytes()
    report, oracle = json.loads(raw), json.loads(path.read_bytes())
    require(oracle["schema"] == "mollu-trace-schedule-oracle/v1"
            and oracle["source_artifact_sha256"] == sha256(raw).hexdigest()
            and oracle["source_key_draw"] == 0 and oracle["n"] == N, "unexpected oracle source")
    audit_campaign(report)
    block = report["key_blocks"][0]
    receipts = {k["id"]: {name: value for name, value in k.items() if not name.endswith("_ns")}
                for m in block["manifests_in_execution_order"] for k in m["keys"]}
    require(oracle["key_receipts"] == receipts and oracle["q_and_p"] == expected_bases(),
            "oracle receipt or exact basis mismatch")
    gals = trace_galois_sequence()
    fixed = {f"native-{g}" for g in suffix_key_uses()} | {"bridge", "relin"}
    require(oracle["resident_besides_return"] == sorted(fixed)
            and oracle["choices_native_grouped_by_step"] == [[f"native-{g}", f"grouped-{g}"] for g in gals],
            "oracle uses the wrong suffix closure or Trace order")
    mib = 1 << 20
    require(oracle["ten_percent_threshold_against_actual_native_p0_bytes"] == 9 * 3988 * mib // 10,
            "wrong material payload threshold")
    checked = {}
    for basis, is_two in (("full-q-p0", 0), ("full-q-p0p1", 1)):
        table = oracle["by_return_basis"][basis]
        records = table["schedules"]
        require(table["count"] == len(records) == 128 and table["return_key"] == f"return-{basis}",
                "incomplete finite catalog")
        for record, bits in zip(records, product((0, 1), repeat=7), strict=True):
            label = "".join(map(str, bits))
            selections = [f'{"grouped" if bit else "native"}-{g}' for bit, g in zip(bits, gals, strict=True)]
            union = sorted(fixed | set(selections) | {table["return_key"]})
            count = sum(bits)
            grouped_weight = sum(1 << (6 - i) for i, bit in enumerate(bits) if bit)
            expectations = {
                "schedule": label,
                "trace_keys": selections,
                "resident_union": union,
                "coefficient_bytes": (3988 - 20 * (count - bits[0]) + 133 * bits[0]) * mib + is_two * mib // 2,
                "serialized_bytes_from_source_receipts": sum(receipts[k]["serialized_bytes"] for k in union),
                "trace_limb_transforms_per_cycle": 2513 - 55 * count,
                "trace_gadget_coeff_multiplications_per_cycle": 2 * N * (7 * 306 - 40 * count),
                "trace_logical_key_bytes_per_cycle": (7 * 153 - 20 * count) * mib,
                "explicit_grouped_trace_scratch_bytes": 193 * LIMB_BYTES if count else 0,
                "conditional_local_error_weights": {"native": 127 - grouped_weight, "grouped": grouped_weight},
                "precision": "no uniform certificate",
            }
            require(record["structurally_eligible"] is True and all(record[x] == value for x, value in expectations.items()),
                    f"{basis} / {label}: independently calculated schedule fields disagree")
        volumes = [point["coefficient_bytes"] for point in records]
        ordered_min = [point["schedule"] for point in records if point["coefficient_bytes"] == min(volumes)]
        require(ordered_min == ["0111111"] and table["exhaustive_minimum_payload_schedule"] == ordered_min[0]
                and table["resident_union_marginal_plan"] == ordered_min[0]
                and table["trace_only_key_bytes_minimum"] == "1111111"
                and table["payload_and_transform_frontier"] == ["0111111", "1111111"]
                and table["any_meets_ten_percent_payload_target"] is False,
                "oracle decisions disagree with exact finite comparison")
        checked[basis] = {"schedules_checked": len(records), "minimum_schedule": ordered_min[0],
                          "minimum_coefficient_bytes": min(volumes),
                          "payload_transform_frontier": table["payload_and_transform_frontier"]}
    return checked


def comparison_summary(a, b, data):
    points = data["stage_pairs"]
    return {
        "pair_summary": paired_summary(data["pairs"]),
        "by_key_draw": {draw: paired_summary(items) for draw, items in data["per_key"].items()},
        "by_first_arm": {name: paired_summary(items) for name, items in data["by_order"].items() if items},
        "timed_stage_median_ns_by_arm": {
            stage: {a: median([item[0] for item in measurements]), b: median([item[1] for item in measurements])}
            for stage, measurements in points.items()
        },
        "median_candidate_minus_native_stage_ns": {
            stage: median([right - left for left, right in measurements])
            for stage, measurements in points.items()
        },
    }


def audit_window(window_path, report_path, *, eligible=True):
    """Require the wrapper's receipt for the actual launched execution."""
    if __package__:
        from .execution_provenance import audit_execution, inspect_execution
    else:
        from execution_provenance import audit_execution, inspect_execution
    if eligible:
        return audit_execution(window_path, report_path)
    outcome = inspect_execution(window_path, report_path)
    require(outcome["eligibility"]["timing_eligibility"] == "ineligible",
            "the bound execution was eligible")
    return outcome


def decisions(report, metrics, *, bound):
    status = {
        "execution_completeness": "complete",
        "numerical_and_metadata_correctness": "pass",
        "provenance_validation": "pass" if bound else "unavailable",
        "reservation": "pass" if bound else "unavailable",
        "observed_interference": "none_observed" if bound else "unknown",
        "timing_eligibility": "eligible" if bound else "ineligible",
    }
    _, _, arms = MODES[report["mode"]]
    comparisons = {}
    for candidate in arms[1:]:
        latency = memory = "not_evaluated"
        if bound:
            ratios = []
            block_improvements = []
            for block in report["key_blocks"]:
                workers = {w["arm"]: w for w in block["workers_in_execution_order"]}
                paired = [
                    Fraction(b["two_cycle_online_ns"], a["two_cycle_online_ns"])
                    for a, b in zip(workers[NATIVE]["samples"], workers[candidate]["samples"], strict=True)
                ]
                ratios.extend(paired)
                block_improvements.append(median(paired) < 1)
            latency = "pass" if median(ratios) <= Fraction(95, 100) and all(block_improvements) else "missed"
            base, new = (metrics["worker_metrics"][arm] for arm in (NATIVE, candidate))
            payload = "loaded_key_coefficient_bytes"
            heap, rss = "post_gc_heap_after_key_load_bytes", "peak_process_rss_through_online_bytes"
            memory = "pass" if (new[payload] * 10 <= base[payload] * 9
                                and new[heap] < base[heap] and new[rss] < base[rss]) else "missed"
        comparisons[candidate] = {"latency_target": latency, "memory_target": memory}
    if len(arms) == 2:
        status.update(comparisons[arms[1]])
    else:
        status["targets_vs_native"] = comparisons
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geometry", action="store_true", help="derive key closure without running encryption")
    parser.add_argument("--layout", type=Path, help="replay a full-ring Trace layout pilot")
    parser.add_argument("--campaign", type=Path, help="replay a measured full-pipeline artifact")
    windows = parser.add_mutually_exclusive_group()
    windows.add_argument("--window", type=Path, help="match a qualifying sampled CPU window to the campaign")
    windows.add_argument("--ineligible-window", type=Path,
                         help="match a bound but disqualified CPU window for diagnostic replay")
    parser.add_argument("--small-mixed", type=Path, help="check the small seven-step correctness receipt")
    parser.add_argument("--schedule-oracle", type=Path, help="check all exact schedule rows")
    parser.add_argument("--schedule-source", type=Path,
                        default=Path("benchmarks/batch-015-pipeline-build-overlap-m1-max.json"),
                        help="source key receipts for the exact oracle")
    parser.add_argument("--diagnostic", type=Path, action="append", default=[],
                        help="replay a functionally complete campaign excluded for resource contention")
    args = parser.parse_args()
    window_path = args.window or args.ineligible_window
    if window_path and not args.campaign:
        parser.error("--window and --ineligible-window require --campaign")
    if not (args.geometry or args.layout or args.campaign or args.diagnostic or args.small_mixed or args.schedule_oracle):
        parser.error("specify --geometry, --layout, --campaign, --diagnostic, --small-mixed, or --schedule-oracle")
    evidence = {}
    if args.geometry:
        evidence["geometry"] = geometry()
    if args.layout:
        evidence["layout_pilot"] = audit_layout(json.loads(args.layout.read_text()))
    if args.campaign:
        report_bytes = args.campaign.read_bytes()
        report = json.loads(report_bytes)
        evidence["campaign"] = audit_campaign(report)
        if window_path:
            require(report["mode"] in ("confirmation", "mixed-one-p", "mixed-two-p"),
                    "this campaign mode has no timed protocol")
            audited = audit_window(window_path, args.campaign, eligible=bool(args.window))
            require(audited["campaign_sha256"] == sha256(report_bytes).hexdigest(),
                    "campaign changed between statistical replay and provenance validation")
            evidence["measurement_window"] = audited
        evidence["decisions"] = decisions(report, evidence["campaign"], bound=bool(args.window))
        if args.ineligible_window:
            evidence["decisions"].update(audited["eligibility"])
    if args.layout and args.campaign:
        require(evidence["layout_pilot"]["selected_layout"] == evidence["campaign"]["grouped_trace_layout"],
                "campaign layout differs from pilot selection")
    if args.schedule_oracle:
        evidence["validated_schedule_oracle"] = audit_schedule_oracle(args.schedule_oracle, args.schedule_source)
    if args.small_mixed:
        small = json.loads(args.small_mixed.read_bytes())
        metrics = audit_campaign(small, small_mixed=True)
        evidence["small_mixed_correctness_only"] = {
            "compiled_source_revision": metrics["compiled_source_revision"],
            "worker_metrics": {
                arm: {field: values[field] for field in MEMORY_FIELDS + (
                    "cycle_max_errors", "cycle_median_rms_errors", "cycle_max_imaginary_errors"
                )} for arm, values in metrics["worker_metrics"].items()
            },
            "mixed_phase_outside_timing": metrics["mixed_phase_outside_timing"],
            "timing_eligibility": "ineligible",
        }
    if args.diagnostic:
        evidence["diagnostic_only_due_to_cpu_contention"] = {
            item.name: audit_campaign(json.loads(item.read_text())) for item in args.diagnostic
        }
    print(json.dumps(evidence, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
