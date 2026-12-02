"""Replay the active-edge forest basis for the frozen Batch 046 model."""

import argparse
from itertools import accumulate, combinations
import json
from math import prod
from pathlib import Path

from experiments.centered_digits import PIXELS, ROOT
from experiments.two_stage_digits import digest, first_values, second_values, symbols
from experiments.two_stage_joint_basis import load_model


DEFAULT_RECEIPT = ROOT / "benchmarks/batch-047-forest-basis.json"
SCHEMA = "mollu/batch-047/active-edge-forest/v1"


def paths_at_edges(edges):
    if len(edges) == PIXELS:
        raise ValueError("the selected edges form a cycle")
    paths = []
    for start in range(PIXELS):
        if (start - 1) % PIXELS in edges:
            continue
        path = [start]
        while path[-1] in edges:
            path.append((path[-1] + 1) % PIXELS)
        paths.append(path)
    if sorted(v for path in paths for v in path) != list(range(PIXELS)):
        raise ValueError("the selected paths do not partition the pixels")
    return paths


def path_linear_choices(path, linear):
    prefix = [list(accumulate((row[v] for v in path), initial=0)) for row in linear]
    return {
        root: [[sums[-1]] + [left if cut < pos else left - sums[-1]
                             for cut, left in enumerate(sums[1:-1])]
               for sums in prefix]
        for pos, root in enumerate(path)
    }


def score(rows):
    words = [word for row in rows for word in row]
    return sum(word != 0 for word in words), sum(map(abs, words)), max(map(abs, words))


def root_frontier(paths, choices):
    # Equal score states have identical cost effects under every remaining component.
    # Retain their multiplicity and the first root tuple in lexicographic order.
    histogram = {(0, 0, 0): (1, ())}
    for path, root_rows in zip(paths, choices, strict=True):
        costs = [(root, score(root_rows[root])) for root in path]
        extended = {}
        for (terms, size, largest), (count, roots) in histogram.items():
            for root, (extra_terms, extra_size, extra_largest) in costs:
                key = terms + extra_terms, size + extra_size, max(largest, extra_largest)
                candidate = roots + (root,)
                if key in extended:
                    old_count, old_roots = extended[key]
                    extended[key] = old_count + count, min(candidate, old_roots)
                else:
                    extended[key] = count, candidate
        histogram = extended
    if sum(count for count, _ in histogram.values()) != prod(map(len, paths)):
        raise ValueError("some root assignments are absent from the catalog")
    pareto = []
    for cost in sorted(histogram):
        if all(any(x > y for x, y in zip(other, cost, strict=True)) for other in pareto):
            pareto.append(cost)
    return [(cost, *histogram[cost]) for cost in pareto], len(histogram)


def path_layout(paths, roots, choices, edge):
    coordinates = []
    linear = [[] for _ in edge]
    quadratic = [[] for _ in edge]
    for path, root, root_rows in zip(paths, roots, choices, strict=True):
        coordinates.extend([["pixel", root]] + [["difference", v] for v in path[:-1]])
        for row, powers, linear_row, edge_row in zip(linear, quadratic, root_rows[root], edge, strict=True):
            row.extend(linear_row)
            powers.extend([0] + [edge_row[v] for v in path[:-1]])
    return coordinates, linear, quadratic


def feature_values(coordinates, values):
    return [values[v] if kind == "pixel" else values[v] - values[(v + 1) % PIXELS]
            for kind, v in coordinates]


def restore_paths(paths, roots, coordinates, values):
    features = {tuple(c): val for c, val in zip(coordinates, values, strict=True)}
    restored = [0] * PIXELS
    for path, root in zip(paths, roots, strict=True):
        restored[root] = features["pixel", root]
        pos = path.index(root)
        for v in reversed(path[:pos]):
            restored[v] = restored[(v + 1) % PIXELS] + features["difference", v]
        for v in path[pos:-1]:
            restored[(v + 1) % PIXELS] = restored[v] - features["difference", v]
    return restored


def hidden_for_layout(layout, first, words):
    coordinates, linear, quadratic = layout
    features = feature_values(coordinates, words)
    return [b - c + sum(a * x + q * x * x for x, a, q in zip(features, row, powers, strict=True))
            for row, powers, b, c in zip(linear, quadratic, first["bias"], first["centers"], strict=True)]


def arithmetic(linear, quadratic, encrypted_differences):
    nonzero, total_abs, max_abs = score(linear)
    quadratic_terms = sum(coef != 0 for row in quadratic for coef in row)
    joins = sum(max(0, sum(a != 0 for a in row) + sum(b != 0 for b in powers) - 1)
                for row, powers in zip(linear, quadratic, strict=True))
    return {
        "linear_nonzeros": nonzero,
        "linear_sum_absolute": total_abs,
        "linear_max_absolute": max_abs,
        "linear_max_row_sum_absolute": max(sum(map(abs, row)) for row in linear),
        "nonunit_linear_terms": sum(abs(coef) > 1 for row in linear for coef in row),
        "quadratic_nonzeros": quadratic_terms,
        "ciphertext_joins_excluding_bias": joins,
        "encrypted_differences": encrypted_differences,
        "joins_and_difference_subtractions": joins + encrypted_differences,
    }


def layout_record(layout):
    coordinates, linear, quadratic = layout
    return {
        "columns": coordinates,
        "layout_sha256": digest(layout),
        "encrypted_input_columns": sum(any(col) or any(powers)
                                       for col, powers in zip(zip(*linear), zip(*quadratic), strict=True)),
        "arithmetic": arithmetic(linear, quadratic, 0),
    }


def check_layouts(base, layout_specs):
    model = base["model"]
    first = model["first"]
    units = [[int(pixel == j) for pixel in range(PIXELS)] for j in range(PIXELS)]
    for paths, roots, layout in layout_specs:
        coordinates, linear, _ = layout
        for j, unit in enumerate(units):
            encoded = feature_values(coordinates, unit)
            if restore_paths(paths, roots, coordinates, encoded) != unit:
                raise ValueError(f"basis inverse disagrees on pixel {j}")
            reconstructed = [sum(a * b for a, b in zip(row, encoded, strict=True)) for row in linear]
            if reconstructed != [row[j] for row in first["linear"]]:
                raise ValueError(f"the linear coefficient at pixel {j} changed")
    # The constant, all pure squares, and every mixed quadratic coefficient
    # are determined by these inputs and the independently checked linear map.
    inputs = [[0] * PIXELS] + units + [[a + b for a, b in zip(u, v, strict=True)]
                                     for u, v in combinations(units, 2)]
    for words in inputs:
        expected = first_values(first, words)
        for _, _, layout in layout_specs:
            if hidden_for_layout(layout, first, words) != expected:
                raise ValueError("the degree-two polynomial changed on a basis probe")

    fixtures = base["fixture"]["held_out_cases"] + base["fixture"]["hidden_extremal_cases"]
    alphabet = model["quantizer"]["alphabet_max"]
    for case in fixtures:
        words = case.get("symbols") or symbols(case["pixels"], alphabet)
        for _, _, layout in layout_specs:
            hidden = hidden_for_layout(layout, first, words)
            if hidden != case["hidden"] or second_values(model["second"], hidden) != case["scores"]:
                raise ValueError("the transformed circuit disagrees with a frozen scored case")
    return {
        "inverse_and_linear_basis_vectors_per_layout": len(units),
        "zero_unit_and_pair_probes_per_layout": len(inputs),
        "trained_two_stage_cases_per_layout": len(fixtures),
        "layouts_checked": len(layout_specs),
    }


def generate(base, source):
    first = base["model"]["first"]
    linear, edge = first["linear"], first["edge"]
    active_edges = {i for i, column in enumerate(zip(*edge)) if any(column)}
    live_pixels = {i for i, column in enumerate(zip(*linear)) if any(column)}
    server_pixels = live_pixels | active_edges | {(i + 1) % PIXELS for i in active_edges}
    paths = paths_at_edges(active_edges)
    choices = [path_linear_choices(path, linear) for path in paths]
    entries, distinct_costs = root_frontier(paths, choices)
    layouts = []
    records = []
    for cost, count, roots in entries:
        layout = path_layout(paths, roots, choices, edge)
        if score(layout[1]) != cost:
            raise ValueError("materialized cost disagrees with root selection")
        records.append(layout_record(layout) | {
            "roots": list(roots), "objective": list(cost), "assignments_with_score": count,
        })
        layouts.append((paths, roots, layout))

    fixed_cut = 31
    if fixed_cut in active_edges:
        raise ValueError("the Batch 043 single anchor omits a live edge")
    fixed_path = paths_at_edges(set(range(PIXELS)) - {fixed_cut})[0]
    fixed_choices = path_linear_choices(fixed_path, linear)
    fixed_layout = path_layout([fixed_path], [32], [fixed_choices], edge)
    layouts.append(([fixed_path], [32], fixed_layout))

    global_candidates = []
    for cut in sorted(set(range(PIXELS)) - active_edges):
        path = paths_at_edges(set(range(PIXELS)) - {cut})[0]
        for root, rows in path_linear_choices(path, linear).items():
            global_candidates.append((score(rows), cut, root))
    _, best_cut, best_root = min(global_candidates)
    best_path = paths_at_edges(set(range(PIXELS)) - {best_cut})[0]
    best_layout = path_layout([best_path], [best_root], [path_linear_choices(best_path, linear)], edge)
    layouts.append(([best_path], [best_root], best_layout))

    witness_path, witness_pixels = [14, 15, 16, 17], [3, 1, 2, 0]
    witness_original = [linear[0][v] for v in witness_path]
    witness_sum = sum(a * x for a, x in zip(witness_original, witness_pixels, strict=True))
    witness_rows = path_linear_choices(witness_path, linear)
    witness_roots = []
    differences = [a - b for a, b in zip(witness_pixels[:-1], witness_pixels[1:], strict=True)]
    for root in (16, 17):
        words = [witness_pixels[witness_path.index(root)]] + differences
        row = witness_rows[root][0]
        if sum(a * x for a, x in zip(row, words, strict=True)) != witness_sum:
            raise ValueError("the root-choice witness changed its exact linear contribution")
        witness_roots.append({"root": root, "coordinates": words, "weights": row})

    pixel_cost = arithmetic(linear, edge, len(active_edges))
    forest_cost = records[0]["arithmetic"]
    return {
        "schema": SCHEMA,
        "source": source,
        "coordinate_rule": "each path sends the root pixel and oriented adjacent differences u[i]-u[(i+1)%64]",
        "coefficient_rule": "anchor gets the component sum. A difference gets the left sum when the root is right of its cut, otherwise minus the right sum",
        "active_edge_starts": sorted(active_edges),
        "components_in_edge_order": paths,
        "root_assignment_count": prod(map(len, paths)),
        "distinct_costs": distinct_costs,
        "objective_order": ["linear_nonzeros", "linear_sum_absolute", "linear_max_absolute"],
        "pareto_records": records,
        "pixel_controls": {
            "server_forms_differences": {"encrypted_input_columns": len(server_pixels), "arithmetic": pixel_cost},
            "client_forms_differences": {"encrypted_input_columns": len(live_pixels) + len(active_edges),
                                         "arithmetic": arithmetic(linear, edge, 0)},
        },
        "batch_043_global_anchor": layout_record(fixed_layout) | {"omitted_edge": fixed_cut, "root": 32},
        "best_single_anchor": layout_record(best_layout) | {"omitted_edge": best_cut, "root": best_root,
                                                           "assignments_checked": len(global_candidates)},
        "first_pareto_record_minus_server_pixel_control": {
            field: forest_cost[field] - pixel_cost[field] for field in pixel_cost
        },
        "root_choice_witness": {
            "vertices": witness_path,
            "hidden_row": 0,
            "pixels": witness_pixels,
            "original_weights": witness_original,
            "root_layouts": witness_roots,
            "linear_contribution": witness_sum,
        },
        "decision": "retain the server pixel baseline for column-wise encrypted evaluation",
        "decision_evidence": "the same-width forest removes encrypted differences, raises total joins and subtractions, and uses more nonunit linear weights",
        "cost_scope": "direct accumulation of one term per nonzero coefficient, excluding bias and common squares. The counts describe the clear circuit structure",
        "checks": check_layouts(base, layouts),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true", help="write the exact receipt to stdout")
    parser.add_argument("--verify", type=Path, default=DEFAULT_RECEIPT, help="replay the specified receipt")
    args = parser.parse_args()
    base, source = load_model()
    actual = json.dumps(generate(base, source), indent=2, sort_keys=True) + "\n"
    if args.generate:
        print(actual, end="")
    else:
        if args.verify.read_text() != actual:
            raise ValueError("the forest basis search or exact correspondence differs from the receipt")
        print("Batch 047 forest basis catalog and exact two-stage correspondence replay passed")


if __name__ == "__main__":
    main()
