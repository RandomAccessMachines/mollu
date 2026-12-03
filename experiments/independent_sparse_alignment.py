"""Bound B218 scalar readout error with exact support-preserving packing.

Run from the Mollu repository root. The bound excludes any extra error
from the implementation of encrypted extraction and interpolation.
"""

from hashlib import sha256
import json
from pathlib import Path


def center(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def inverse_vandermonde(field, size):
    nonresidue = next(x for x in range(2, field)
                      if pow(x, (field - 1) // 2, field) == field - 1)
    primitive = pow(nonresidue, (field - 1) // (2 * size), field)
    roots = [pow(primitive, 2 * index + 1, field) for index in range(size)]
    inverse_size = pow(size, -1, field)
    return [[inverse_size * pow(root, -index, field) % field for root in roots]
            for index in range(size)]


def heaviest_value_slice(values, matrix, field, filter_norms):
    """One selected feature sees the 32 layers of its eight head residues."""
    maximum = 0
    for feature in range(64):
        cost = 0
        for head, filter_norm in enumerate(filter_norms):
            differences = [row["u"][head][feature] - row["v"][head][feature]
                           for row in values]
            lifted = [center(sum(a * b for a, b in zip(differences, weights, strict=True)), field)
                      for weights in matrix]
            cost += filter_norm * (sum(map(abs, lifted)) + len(matrix) * field)
        maximum = max(maximum, cost)
    return maximum


def error_radius(case, archive, values):
    field, channel = case["field"], case["channel"]
    q, p = archive["q"], archive["p"]
    prior = case["linear_centered_lift_B217_joint_unit_phase_ceiling"]
    final_remainder = field * ((p - 1) // 2) * (1 + 32 + 32**2)
    allowance = p * (q // 2 - prior) - final_remainder - field

    filter_norms = [next(x for x in head["fields"] if x["field"] == field)
                    ["filters"][channel]["min_l1_filter"]
                    for head in archive["head_screens"]]
    matrix = inverse_vandermonde(field, len(values))
    row_norm = max(sum(abs(center(x, field)) for x in row) for row in matrix)
    assert row_norm == case["max_centered_matrix_row_l1"]
    slice_cost = heaviest_value_slice(values, matrix, field, filter_norms)
    return allowance // (archive["field_product"] * row_norm * slice_cost)


if __name__ == "__main__":
    archive = json.loads(Path("benchmarks/batch-218-shared-field-readouts.json").read_text())
    fixture_path = Path("benchmarks/batch-132-terminal-packed-attention-fixture.json")
    fixture = fixture_path.read_bytes()
    assert sha256(fixture).hexdigest() == archive["source_sha256"][str(fixture_path)]
    values = json.loads(fixture)["pairs"]
    assert len(values) == 32
    result = {(case["field"], case["channel"]): error_radius(case, archive, values)
              for case in archive["prepared_packet_linear_lifts"]}
    for (field, channel), radius in result.items():
        print(field, channel, radius)
    assert min(result.values()) == 17
    print("Common integer rotor-error allowance", min(result.values()))
