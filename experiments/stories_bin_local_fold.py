"""Exact slot oracle for the 32-query native bin-local F25 experiment."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from struct import pack

from experiments.stories_bin_local_grid import RECEIPT as B138
from experiments.stories_bin_local_grid import exact_round, translated
from experiments.stories_nibble_table_fold import (
    ACCURACY_GATE,
    B102,
    B132,
    COEFFICIENTS,
    FEATURES,
    HEADS_PER_ROW,
    NIBBLE,
    NIBBLE_STRIDE,
    QUERIES,
    RING_DEGREE,
    ROW_SIZE,
    digest,
    folded_table,
    prime64,
)


T = 95_813_633
FRACTION = 25
DENOMINATOR = 1 << FRACTION
COEFFICIENT_BITS = (12, 15, 18, 20)
RIGHT_BITS = (13, 10, 7, 5)
VALUE_FRACTION = 13
GAP_WORD_FRACTION = 40
GAP_ROUND_SHIFT = 31
BIN_SHIFT = 38
GIANT_STRIDE = COEFFICIENTS * NIBBLE_STRIDE
HEAD_FAST_MASK_SCALE = 4_651_856


def residue_hash(values):
    residues = tuple(v % T for v in values)
    if len(residues) != RING_DEGREE:
        raise ValueError("incorrect slot count")
    return sha256(pack(f"<{RING_DEGREE}I", *residues)).hexdigest()


def local_table(source, grid_profile):
    global_rows = folded_table(source)
    rows = tuple(
        tuple(
            exact_round(coefficient, 44 - bits)
            for coefficient, bits in zip(
                translated(global_row, index - 128), COEFFICIENT_BITS, strict=True
            )
        )
        for index, global_row in enumerate(global_rows)
    )
    signed_origin = source["signed_origin"]
    first = signed_origin + 128
    last = first + len(source["table"])
    public_rows = rows[first:last]
    archived_digest = sha256(b"".join(pack("<4q", *row) for row in public_rows)).hexdigest()
    if archived_digest != grid_profile["quantized_table_sha256_i64le"]:
        raise ValueError("F25 table does not reproduce the grid receipt")
    return rows


def rotate(slots, shift):
    """Positive step pulls from the larger index independently in each BGV row."""
    shift %= ROW_SIZE
    first, second = slots[:ROW_SIZE], slots[ROW_SIZE:]
    return first[shift:] + first[:shift] + second[shift:] + second[:shift]


def add(left, right):
    return tuple((a + b) % T for a, b in zip(left, right, strict=True))


def check_schedules():
    # Vary the two rows and all coordinates so accidental masking, broadcast,
    # wrong subtraction of the giant offset, or crossing the row boundary is visible.
    slots = tuple((13 * i**3 + 157 * i + 79 * (i // ROW_SIZE)) % T for i in range(RING_DEGREE))
    diagonals = tuple(
        tuple((89 * k**2 + 17 * (k + 1) * i + 5 * i**2 + (i // ROW_SIZE)) % T
              for i in range(RING_DEGREE))
        for k in range(NIBBLE)
    )
    pairs = tuple((i // ROW_SIZE * ROW_SIZE, i % ROW_SIZE) for i in range(RING_DEGREE))
    direct = tuple(
        sum(d[i] * slots[base + (j + offset * NIBBLE_STRIDE) % ROW_SIZE]
            for offset, d in enumerate(diagonals)) % T
        for i, (base, j) in enumerate(pairs)
    )
    babies = [slots]
    for _ in range(1, COEFFICIENTS):
        babies.append(rotate(babies[-1], NIBBLE_STRIDE))
    blocks = []
    for giant in range(NIBBLE // COEFFICIENTS):
        shifted = tuple(
            rotate(diagonals[giant * COEFFICIENTS + baby], -giant * GIANT_STRIDE)
            for baby in range(COEFFICIENTS)
        )
        blocks.append(tuple(
            sum(a * b for a, b in zip(d, x, strict=True)) % T
            for d, x in zip(zip(*shifted, strict=True), zip(*babies, strict=True), strict=True)
        ))
    composed = blocks[-1]
    for block in reversed(blocks[:-1]):
        composed = add(block, rotate(composed, GIANT_STRIDE))
    if direct != composed:
        raise ValueError("two-key lookup differs from the direct diagonal sum")

    direct_reduce = slots
    for step in (1, 2, 4, 8):
        direct_reduce = add(direct_reduce, rotate(direct_reduce, step * NIBBLE_STRIDE))
    composed_reduce = slots
    for stride in (NIBBLE_STRIDE, GIANT_STRIDE):
        block = composed_reduce
        for _ in range(1, COEFFICIENTS):
            composed_reduce = add(block, rotate(composed_reduce, stride))
    independent_reduce = tuple(
        sum(slots[base + (j + step * NIBBLE_STRIDE) % ROW_SIZE] for step in range(NIBBLE)) % T
        for base, j in pairs
    )
    if independent_reduce != direct_reduce or independent_reduce != composed_reduce:
        raise ValueError("the composed nibble reduction does not broadcast all 16 positions")
    return {
        "checked_slots": RING_DEGREE,
        "lookup_residue_sha256_le_u32": residue_hash(direct),
        "nibble_reduce_residue_sha256_le_u32": residue_hash(independent_reduce),
    }


def head_fast_mask():
    # For h fastest, selection has column period four and both rows match.
    # In Y=X^(N/8) its eight roots have exponents ±5^j for j=0..3.
    # Only exponents ±1 carry the mask value d at evaluation.
    n = 2 * HEADS_PER_ROW
    root = pow(5, (T - 1) // (2 * n), T)
    if pow(root, n, T) != T - 1:
        raise ValueError("wrong small-ring negacyclic root")
    scale = HEAD_FAST_MASK_SCALE
    inverse_scale = pow(scale, -1, T)
    inverse_n = pow(n, -1, T)
    coefficients = tuple(
        (scale * inverse_n * (pow(root, k, T) + pow(root, -k, T)) + T // 2) % T - T // 2
        for k in range(n)
    )
    values = []
    for i in range(RING_DEGREE):
        row, column = divmod(i, ROW_SIZE)
        exponent = (-1 if row else 1) * pow(5, column, 2 * n)
        value = sum(a * pow(root, exponent * k, T) for k, a in enumerate(coefficients)) % T
        selected = int(column % HEADS_PER_ROW == 0)
        if value != scale * selected or inverse_scale * value % T != selected:
            raise ValueError("signed lift does not realize the compensated logical mask at every slot")
        values.append(selected)
    return {
        "scale": scale,
        "inverse_scale": inverse_scale,
        "support_stride": RING_DEGREE // n,
        "centered_coefficients": coefficients,
        "coefficient_l1": sum(map(abs, coefficients)),
        "coefficient_linf": max(map(abs, coefficients)),
        "mask_values_sha256_le_u32": residue_hash(values),
    }


def query_words(query, table, source):
    identifiers, products, means = [], [], []
    for word, u, v in zip(query["gap_words"], query["u"], query["v"], strict=True):
        beta = word // (1 << BIN_SHIFT)
        if not source["signed_origin"] <= beta < source["signed_origin"] + len(source["table"]):
            raise ValueError("query bin outside the finite signed table")
        index = beta + 128
        identifiers.append(index)
        local = exact_round(word, GAP_ROUND_SHIFT) - (128 * beta + 64)
        if not -64 <= local <= 64 or len(u) != FEATURES or len(v) != FEATURES:
            raise ValueError("invalid bin coordinate or incomplete unary features")
        products.append(tuple(
            sum(a * exact_round((left - right) * local**k, VALUE_FRACTION + 6 * k - bits)
                for k, (a, bits) in enumerate(zip(table[index], RIGHT_BITS, strict=True)))
            for left, right in zip(u, v, strict=True)
        ))
        means.append(tuple((left + right) << (FRACTION - VALUE_FRACTION - 1)
                           for left, right in zip(u, v, strict=True)))
    if len(identifiers) != 2 * HEADS_PER_ROW:
        raise ValueError("unexpected head count")
    return identifiers, products, means


def packet(queries, table, source, head_fast=False):
    if len(queries) != QUERIES:
        raise ValueError("the native BGV packet must populate all 32 query positions")
    prepared = tuple(query_words(query, table, source) for query in queries)
    head_step, query_step = (1, HEADS_PER_ROW) if head_fast else (QUERIES, 1)
    grade_stride = QUERIES * HEADS_PER_ROW

    low_map, selected, coefficients, weighted, with_mean = [], [], [], [], []
    for i in range(RING_DEGREE):
        row, pos = divmod(i, ROW_SIZE)
        grade, lane = divmod(pos, grade_stride)
        head = lane // head_step % HEADS_PER_ROW + row * HEADS_PER_ROW
        q = lane // query_step % QUERIES
        indices, products, means = prepared[q]
        high, low = divmod(indices[head], NIBBLE)
        a, k = divmod(grade, COEFFICIENTS)
        mapped = table[a * NIBBLE + low][k]
        low_map.append(mapped)
        selected.append(mapped if a == high else 0)
        coefficients.append(table[indices[head]][k])
        weighted.append(products[head][grade])
        with_mean.append(products[head][grade] + means[head][grade])

    local, masked, combined, output = [], [], [], []
    for i in range(RING_DEGREE):
        row, j = divmod(i, ROW_SIZE)
        gather = sum(with_mean[row * ROW_SIZE + (j + head_step * h) % ROW_SIZE]
                     for h in range(HEADS_PER_ROW))
        local.append(gather)
        masked.append(gather if j // head_step % HEADS_PER_ROW == 0 else 0)
    for j in range(ROW_SIZE):
        combined.append(masked[j] + masked[ROW_SIZE + j])
    combined *= 2
    broadcast = tuple(combined)
    for stride in (head_step, 2 * head_step):
        broadcast = add(broadcast, rotate(broadcast, -stride))
    model_error, minimum, maximum = Fraction(0), T, -T
    for i in range(RING_DEGREE):
        _, j = divmod(i, ROW_SIZE)
        grade, lane = divmod(j, grade_stride)
        head = lane // head_step % HEADS_PER_ROW
        q = lane // query_step % QUERIES
        _, products, means = prepared[q]
        integer = sum(head[grade] for head in products) + sum(head[grade] for head in means)
        first_head = grade * grade_stride + q * query_step
        if integer != combined[first_head] or integer % T != broadcast[i] or abs(integer) > T // 2:
            raise ValueError("masked native head sum is not the centered terminal feature")
        output.append(integer)
        minimum, maximum = min(minimum, integer), max(maximum, integer)
        if head == 0 and i < ROW_SIZE:
            model_error = max(model_error, abs(Fraction(integer, DENOMINATOR)
                                               - Fraction(queries[q]["real_target"][grade])))
    if model_error > ACCURACY_GATE:
        raise ValueError("packet exceeds the original terminal accuracy gate")
    return {
        "stage_residue_sha256_le_u32": {
            "low_map": residue_hash(low_map),
            "selected_before_rescale": residue_hash(selected),
            "selected": residue_hash(selected),
            "coefficients": residue_hash(coefficients),
            "weighted_raw": residue_hash(weighted),
            "weighted_after_relin": residue_hash(weighted),
            "weighted": residue_hash(weighted),
            "head_with_mean": residue_hash(with_mean),
            "head_local": residue_hash(local),
            "head_masked": residue_hash(masked),
            "both_rows": residue_hash(combined),
            "output": residue_hash(output),
        },
        "output_numerator_range": [minimum, maximum],
        "max_abs_feature_error": float(model_error),
        "maximum_error_ratio": str(model_error),
        "checked_slots": RING_DEGREE,
    }


def main_result(head_fast=False):
    source, fixture, grid = (json.loads(path.read_bytes()) for path in (B102, B132, B138))
    input_hashes = {name: digest(path) for name, path in (("b102", B102), ("b132", B132), ("b138", B138))}
    profile = next(entry for entry in grid["records"] if entry["output_fraction"] == FRACTION)
    if (grid["schema"] != "mollu/batch-138/bin-local-grid/v1"
            or fixture["b102_sha256"] != input_hashes["b102"]
            or grid["source_sha256"][f"benchmarks/{B102.name}"] != input_hashes["b102"]
            or grid["checkpoint_sha256"] != fixture["checkpoint_sha256"]
            or (fixture["gap_frac"], fixture["value_frac"]) != (GAP_WORD_FRACTION, VALUE_FRACTION)
            or not profile["passes_finite_gate"]
            or profile["output_words"] != 512**2 * FEATURES
            or profile["minimum_ntt_prime_N16384"] != T
            or tuple(profile["left_fractional_bits"]) != COEFFICIENT_BITS
            or tuple(profile["right_fractional_bits"]) != RIGHT_BITS
            or T % (2 * RING_DEGREE) != 1 or not prime64(T)
            or len({tuple(row["tokens"]) for row in fixture["pairs"]}) != QUERIES
            or fixture["warmup"]["tokens"] in [row["tokens"] for row in fixture["pairs"]]):
        raise ValueError("B139 input detached from the frozen F25 public profile")
    table = local_table(source, profile)
    result = {
        "schema": "mollu/batch-139/bin-local-expected/v1",
        "profile": {"t": T, "denominator": DENOMINATOR, "n": RING_DEGREE,
                    "coefficient_bits": COEFFICIENT_BITS, "right_bits": RIGHT_BITS},
        "input_sha256": input_hashes,
        "table_sha256_le_i64": sha256(b"".join(pack("<4q", *row) for row in table)).hexdigest(),
        "schedule_check": check_schedules(),
        "cases": {
            "warmup": packet([fixture["warmup"]] * QUERIES, table, source, head_fast),
            "packet": packet(fixture["pairs"], table, source, head_fast),
        },
    }
    if head_fast:
        result.update(layout="head_fast", mask_lift=head_fast_mask())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", choices=("head_slow", "head_fast"), default="head_slow")
    parser.add_argument("--verify", type=Path, help="compare an archived exact receipt")
    args = parser.parse_args()
    result = json.dumps(main_result(args.layout == "head_fast"), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.verify is None:
        print(result, end="")
    elif json.loads(args.verify.read_bytes()) != json.loads(result):
        raise SystemExit("archived bin-local fold receipt disagrees with exact replay")
    else:
        print("Batch 139 bin-local fold and two-key schedules verified")


if __name__ == "__main__":
    main()
