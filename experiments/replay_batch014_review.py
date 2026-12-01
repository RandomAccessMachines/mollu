"""Independent replay of prior order strata and the uniform Trace proxy oracle."""

import argparse
from collections import defaultdict
from fractions import Fraction
import json
from math import isfinite, prod
from pathlib import Path
from statistics import median, quantiles


BENCHMARKS = Path(__file__).resolve().parents[1] / "benchmarks"


def load(name):
    return json.loads((BENCHMARKS / name).read_text())


def describe_pairs(pairs, candidate="indexed", reference="contiguous"):
    ratios = [Fraction(indexed, contiguous) for indexed, contiguous in pairs]
    differences = [indexed - contiguous for indexed, contiguous in pairs]
    low, _, high = quantiles(ratios, n=4, method="inclusive")
    return {
        "observations": len(pairs),
        f"{candidate}_wins": sum(indexed < contiguous for indexed, contiguous in pairs),
        f"median_{candidate}_over_{reference}": float(median(ratios)),
        "ratio_iqr": [float(low), float(high)],
        "median_paired_difference_ns": median(differences),
    }


def two35_strata():
    raw = load("batch-010-prefix35-confirmatory-m1-max.json")
    overall, order, keys, cells = [], defaultdict(list), defaultdict(list), defaultdict(list)
    bounds = []
    for profile in raw["profiles"]:
        key = profile["key_id"]
        cases = {i: case["policy"] for i, case in enumerate(profile["cases"])}
        row_counts = {case["policy"]: case["active_rows"] for case in profile["cases"]}
        transforms = {
            case["policy"]: sum(case["observed_single_switch_limb_trace"].values())
            for case in profile["cases"]
        }
        assert row_counts == {"contiguous": 15, "indexed": 14}
        assert transforms == {"contiguous": 323, "indexed": 304}
        assert len({case["shared_bank_coefficient_bytes"] for case in profile["cases"]}) == 1
        bounds.append({
            case["policy"]: case["deterministic_coefficient_bound_exact"]
            for case in profile["cases"]
        })
        timings = {(row["trial"], row["position"]): row for row in profile["timings"]}
        assert len(timings) == 2 * len(profile["trials"]) == len(profile["timings"])
        for trial in profile["trials"]:
            positions = [timings[trial["trial"], position] for position in range(2)]
            assert [row["case_index"] for row in positions] == trial["candidate_order"]
            values = {cases[row["case_index"]]: row["wall_ns"] for row in positions}
            pair = values["indexed"], values["contiguous"]
            first = cases[positions[0]["case_index"]] + "_first"
            overall.append(pair)
            order[first].append(pair)
            keys[key].append(pair)
            cells[key, first].append(pair)

    assert len(keys) == raw["key_sets_per_basis"] == 4
    assert all(len(pairs) == 6 for pairs in keys.values())
    assert all(len(pairs) == 3 for pairs in cells.values()) and len(cells) == 8
    assert all(Fraction(b["indexed"]) > Fraction(b["contiguous"]) for b in bounds)
    return {
        "overall": describe_pairs(overall),
        "by_order": {first: describe_pairs(pairs) for first, pairs in order.items()},
        "by_key_draw": {key: describe_pairs(pairs) for key, pairs in keys.items()},
        "by_key_and_order": {
            key: {
                first: describe_pairs(pairs)
                for (key_id, first), pairs in cells.items() if key_id == key
            }
            for key in keys
        },
        "total_coefficient_bounds_by_key": dict(zip(keys, bounds)),
    }


def cap_valid_pair_matchings(q, cap, eligible):
    if not eligible:
        yield ()
        return
    first, *tail = eligible
    for rest in cap_valid_pair_matchings(q, cap, tail):
        yield ((first,), *rest)
    for second in tail:
        if q[first] * q[second] <= cap:
            for rest in cap_valid_pair_matchings(q, cap, [i for i in tail if i != second]):
                yield ((first, second), *rest)


def trace_uniform_proxy():
    report = load("batch-011-asymmetric-refresh-strict-m1-max.json")
    q = report["q"]
    profile = next(p for p in report["profiles"] if p["basis_name"] == "p56-p20")
    special = profile["p"]
    assert special == [72057594038321153, 786433]
    p = prod(special)
    cap = p // 4
    assert prod(sorted(q)[:3]) > cap
    forced = tuple(i for i, qi in enumerate(q) if all(
        qi * qj > cap for j, qj in enumerate(q) if i != j
    ))
    assert forced == tuple(range(7, 17))
    forced_groups = tuple((i,) for i in forced)
    layouts = [tuple(sorted((*forced_groups, *layout))) for layout in cap_valid_pair_matchings(
        q, cap, [i for i in range(len(q)) if i not in forced]
    )]
    rows = min(map(len, layouts))
    assert rows == 14
    best_row_count = [layout for layout in layouts if len(layout) == rows]

    def digit_weight(layout):
        return sum(prod(q[i] for i in group) - 1 for group in layout)

    strongest = min(best_row_count, key=digit_weight)
    ends = profile["grouped_end_indices"]
    greedy = tuple(tuple(range(a, b)) for a, b in zip([0, *ends[:-1]], ends))
    assert strongest == ((0,), (1, 5), (2, 4), (3, 6), *forced_groups)
    assert len(greedy) == rows

    return {
        "p": special,
        "cap": str(cap),
        "observed_native_group_products": [str(prod(q[i:i + 2])) for i in range(0, len(q), 2)],
        "minimum_rows": rows,
        "minimum_row_layout_count": len(best_row_count),
        "same_per_row_worst_case_error_l1_assumed": True,
        "greedy": {"layout": greedy, "sum_group_product_minus_one": str(digit_weight(greedy))},
        "strong_uniform": {
            "layout": strongest, "sum_group_product_minus_one": str(digit_weight(strongest)),
        },
        "strong_uniform_relative_digit_weight_reduction":
            float(1 - Fraction(digit_weight(strongest), digit_weight(greedy))),
    }


def controlled_trace(path):
    raw = json.loads(path.read_text())
    n, slots, q = raw["n"], raw["slots"], raw["q"]
    assert n == 32768 and slots == 128 and len(q) == 17
    gals = [pow(5, 2**i, 2*n) for i in range(slots.bit_length()-1, n.bit_length()-2)]
    expected_accuracy = {arm: arm in "ADE" for arm in "ABCDE"}
    observations, timings, order_stats, key_stats = [], [], defaultdict(list), {}
    seen_inputs = set()
    for block in raw["blocks"]:
        arm_map = {arm["arm"]: arm for arm in block["arms"]}
        assert sorted(arm_map) == list("ABCDE")
        assert block["pre_trace_sha256"] not in seen_inputs
        seen_inputs.add(block["pre_trace_sha256"])
        for label, arm in arm_map.items():
            steps = arm["steps"]
            assert [step["galois_element"] for step in steps] == gals
            prior = 0
            p = prod(arm["p"])
            for step in steps:
                local = int(step["local_residual_coeff_max"])
                final = int(step["accumulated_residual_coeff_max"])
                assert 0 <= final <= 2 * prior + local
                prior = final
                numerator = 0
                indices = []
                for group in step["groups"]:
                    index = group["q_indices"]
                    indices.extend(index)
                    modulus = int(group["product"])
                    digit = int(group["centered_digit_max"])
                    assert modulus == prod(q[i] for i in index)
                    assert 0 <= digit <= modulus // 2
                    numerator += digit * group["row_error_l1"]
                    if label == "B":
                        assert group["native_lift_agrees"]
                assert sorted(indices) == list(range(len(q)))
                assert Fraction(numerator, p) == Fraction(step["centered_digit_error_bound_exact"])
                rho0, rho1 = map(int, step["exact_centered_component_remainder_max"])
                assert Fraction(rho0 + rho1 * (n//2), p) == Fraction(step["exact_centered_lowering_bound"])
                if label in "BCDE":
                    assert local <= Fraction(numerator + rho0 + rho1 * (n//2), p)
                if label == "B":
                    assert all(step[key] for key in (
                        "native_exact_qp_accumulator_agree",
                        "native_exact_lowering_agree_on_native_accumulator",
                        "native_exact_lowering_agree_on_exact_accumulator",
                    ))
            if label in "AB":
                assert arm["pinned_trace_agrees"]
            suffix = arm["suffix"]
            assert not suffix.get("execution_error")
            assert suffix["within_application_tolerance"] == expected_accuracy[label]
            application = suffix["abs_complex_application_error"]
            assert isfinite(application)
            stage = suffix["stages"][-1]
            assert stage["level_q"] == 2 and stage["scale"] == 2**31 and stage["log_columns"] == 7
            assert expected_accuracy[label] == (application <= raw["application_tolerance"])
        a, b = arm_map["B"], arm_map["C"]
        assert a["suffix"]["abs_complex_application_error"] == b["suffix"]["abs_complex_application_error"]
        for s, t in zip(a["steps"], b["steps"]):
            for field in ("key_id", "local_residual_coeff_max", "accumulated_residual_coeff_max"):
                assert s[field] == t[field]

        observations.append({
            "key_block": block["key_block"],
            "application_errors": {label: arm["suffix"]["abs_complex_application_error"]
                                   for label, arm in arm_map.items()},
            "first_local_residual": {label: arm["steps"][0]["local_residual_coeff_max"]
                                     for label, arm in arm_map.items()},
            "final_trace_residual": {label: arm["steps"][-1]["accumulated_residual_coeff_max"]
                                     for label, arm in arm_map.items()},
            "actual_upstream_replay_errors": [
                suffix["abs_complex_application_error"] for suffix in block.get("grouped_actual_upstream_replay", [])
            ],
        })
        if raw["pilot"]:
            assert not block.get("timing")
            continue
        rows = block["timing"]
        assert len(rows) == 8
        case_timings = []
        for i, expected_first in enumerate("DEED" if block["key_block"] % 2 == 0 else "EDDE"):
            first, second = rows[2*i:2*i+2]
            assert first["position"] == 0 and second["position"] == 1
            assert first["pair"] == i == second["pair"]
            assert first["input_sha256"] == block["pre_trace_sha256"] == second["input_sha256"]
            assert first["arm"] == expected_first and {first["arm"], second["arm"]} == {"D", "E"}
            durations = {row["arm"]: row["online_ns"] for row in (first, second)}
            pair = durations["E"], durations["D"]
            case_timings.append(pair)
            timings.append(pair)
            order_stats[expected_first].append(pair)
        key_stats[block["key_block"]] = describe_pairs(case_timings, "E", "D")
    assert len(observations) == (1 if raw["pilot"] else 3)
    return {
        "pilot": raw["pilot"],
        "sampled_arms": observations,
        "E_over_D": describe_pairs(timings, "E", "D") if timings else {},
        "E_over_D_by_first_arm": {arm: describe_pairs(pairs, "E", "D") for arm, pairs in order_stats.items()},
        "E_over_D_by_key_block": key_stats,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, help="audit a held-out controlled Trace report")
    args = parser.parse_args()
    report = (controlled_trace(args.trace) if args.trace
              else {"two35": two35_strata(), "trace_uniform_proxy": trace_uniform_proxy()})
    print(json.dumps(report, indent=2, allow_nan=False))
