"""Exact slot oracle for the B145 two-coefficient refresh-free affine cut."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from struct import pack

from experiments.stories_bin_local_affine_grid import RECEIPT as B144, verify as verify_grid
from experiments.stories_bin_local_fold import T, add, head_fast_mask, residue_hash, rotate
from experiments.stories_nibble_table_fold import (
    ACCURACY_GATE,
    B102,
    B132,
    FEATURES,
    HEADS_PER_ROW,
    NIBBLE,
    QUERIES,
    RING_DEGREE,
    ROW_SIZE,
    digest,
    folded_table,
)


SCHEMA = "mollu/batch-145/bin-local-affine-expected/v1"
DENOMINATOR = 1 << 25
LEFT_BITS = (12, 15)
RIGHT_BITS = (13, 10)
GRADE_STRIDE = HEADS_PER_ROW * QUERIES


def affine_table(source):
    """Recover the centered line by evaluating the original cubic at five points."""
    original = folded_table(source)
    table = []
    for beta in range(-256, 256):
        coefficients = original[beta // 2 + 128]
        center = 64 * beta + 32
        full_lo, half_lo, middle, half_hi, full_hi = (
            sum(a * 512 ** (3 - k) * point**k for k, a in enumerate(coefficients))
            for point in (center - 32, center - 16, center, center + 16, center + 32)
        )
        # Symmetric values recover b0+b2/2 and b1+3*b3/4 exactly.
        constant = Fraction(2 * middle + full_lo + full_hi, 4 << 44)
        slope = Fraction(full_hi - full_lo + half_hi - half_lo, 3 << 44)
        table.append(tuple(round(value * (1 << bits))
                           for value, bits in zip((constant, slope), LEFT_BITS, strict=True)))
    return tuple(table)


def query_words(query, table, source):
    """Compute the selected coefficients, signed dot products, and exact means."""
    heads = []
    for word, u, v in zip(query["gap_words"], query["u"], query["v"], strict=True):
        beta = word // (1 << 37)
        local = round(Fraction(word, 1 << 31)) - (64 * beta + 32)
        if (not source["signed_origin"] <= beta // 2 < source["signed_origin"] + len(source["table"])
                or not -32 <= local <= 32 or len(u) != FEATURES or len(v) != FEATURES):
            raise ValueError("query outside the signed half-bin or missing projected features")
        index = beta + 256
        constant, slope = table[index]
        products = tuple(
            constant * (a - b) + slope * round(Fraction((a - b) * local, 256))
            for a, b in zip(u, v, strict=True)
        )
        means = tuple((a + b) << 11 for a, b in zip(u, v, strict=True))
        heads.append((index, products, means))
    if len(heads) != 2 * HEADS_PER_ROW or len(query["real_target"]) != FEATURES:
        raise ValueError("wrong head count or terminal feature count")
    return tuple(heads)


def packet(queries, table, source):
    if len(queries) != QUERIES:
        raise ValueError("wrong physical query count")
    prepared = tuple(query_words(query, table, source) for query in queries)
    low_map, selected, coefficients, weighted, with_mean = [], [], [], [], []
    for slot in range(RING_DEGREE):
        row, column = divmod(slot, ROW_SIZE)
        grade, lane = divmod(column, GRADE_STRIDE)
        q, h = divmod(lane, HEADS_PER_ROW)
        index, products, means = prepared[q][row * HEADS_PER_ROW + h]
        high, low = divmod(index, NIBBLE)
        block, term = divmod(grade, 2)
        mapped = table[NIBBLE * block + low][term]
        low_map.append(mapped)
        selected.append(mapped if block == high else 0)
        coefficients.append(table[index][term])
        weighted.append(products[grade])
        with_mean.append(products[grade] + means[grade])

    # Direct coefficient broadcast across all 32 high rows.
    for first in range(2 * GRADE_STRIDE):
        for row in range(2):
            addresses = range(row * ROW_SIZE + first, (row + 1) * ROW_SIZE, 2 * GRADE_STRIDE)
            total = sum(selected[slot] for slot in addresses)
            if any(coefficients[slot] != total for slot in addresses):
                raise ValueError("high-row selector did not yield the repeated coefficients")

    head_local = []
    for slot in range(RING_DEGREE):
        row, column = divmod(slot, ROW_SIZE)
        head_local.append(sum(with_mean[row * ROW_SIZE + (column + h) % ROW_SIZE]
                              for h in range(HEADS_PER_ROW)))
    head_masked = tuple(value if slot % HEADS_PER_ROW == 0 else 0
                        for slot, value in enumerate(head_local))
    combined = tuple(head_masked[j] + head_masked[ROW_SIZE + j] for j in range(ROW_SIZE)) * 2
    output = combined
    for shift in (-1, -2):
        output = add(output, rotate(output, shift))

    numerators = tuple(
        tuple(sum(products[f] + means[f] for _, products, means in heads)
              for f in range(FEATURES))
        for heads in prepared
    )
    for slot, residue in enumerate(output):
        grade, lane = divmod(slot % ROW_SIZE, GRADE_STRIDE)
        value = numerators[lane // HEADS_PER_ROW][grade]
        if residue != value % T or abs(value) > T // 2:
            raise ValueError("released slot disagrees with the centered direct head sum")

    maximum = max(
        abs(Fraction(value, DENOMINATOR) - Fraction(target))
        for row, query in zip(numerators, queries, strict=True)
        for value, target in zip(row, query["real_target"], strict=True)
    )
    if maximum > ACCURACY_GATE:
        raise ValueError("affine packet exceeds the shared terminal model gate")
    stages = {
        "low_map": low_map,
        "selected_before_rescale": selected,
        "selected": selected,
        "coefficients": coefficients,
        "weighted_raw": weighted,
        "weighted_after_relin": weighted,
        "weighted": weighted,
        "head_with_mean": with_mean,
        "head_local": head_local,
        "head_masked": head_masked,
        "both_rows": combined,
        "output": output,
    }
    distinct = dict(zip((tuple(query["tokens"]) for query in queries), numerators, strict=True))
    return {
        "stage_residue_sha256_le_u32": {name: residue_hash(values) for name, values in stages.items()},
        "output_numerator_range": [min(map(min, numerators)), max(map(max, numerators))],
        "max_abs_feature_error": float(maximum),
        "maximum_error_ratio": str(maximum),
        "token_pairs": list(distinct),
        "output_numerators": list(distinct.values()),
        "checked_slots": RING_DEGREE,
    }


def main_result():
    verify_grid(B144)
    sources = {"b102": B102, "b132": B132, "b144": B144}
    hashes = {name: digest(path) for name, path in sources.items()}
    source, fixture, grid = (json.loads(path.read_bytes()) for path in sources.values())
    if (fixture["schema"] != "mollu/batch-132/terminal-packed-attention-fixture/v1"
            or fixture["b102_sha256"] != hashes["b102"]
            or fixture["b089_sha256"] != grid["source_sha256"]["benchmarks/batch-089-two-token-lut.json"]
            or fixture["checkpoint_sha256"] != grid["checkpoint_sha256"]
            or (fixture["gap_frac"], fixture["value_frac"]) != (40, 13)
            or (grid["old_t"], grid["minimum_ntt_prime_N16384"]) != (T, T)
            or grid["passes_finite_gate"] is not True):
        raise ValueError("packet detached from the frozen B144 affine profile")
    roster = {tuple(query["tokens"]) for query in fixture["pairs"]}
    if len(roster) != QUERIES or tuple(fixture["warmup"]["tokens"]) in roster:
        raise ValueError("packet must contain 32 distinct pairs and a separate warmup pair")
    table = affine_table(source)
    table_hash = sha256(b"".join(pack("<2q", *row) for row in table)).hexdigest()
    if table_hash != grid["table_sha256_i64le"]:
        raise ValueError("independent five-value affine table disagrees with the B144 receipt")
    return {
        "schema": SCHEMA,
        "profile": {"t": T, "n": RING_DEGREE, "denominator": DENOMINATOR,
                    "left_bits": LEFT_BITS, "right_bits": RIGHT_BITS},
        "input_sha256": hashes,
        "table_sha256_le_i64": table_hash,
        "mask_lift": head_fast_mask(),
        "cases": {
            "warmup": packet([fixture["warmup"]] * QUERIES, table, source),
            "packet": packet(fixture["pairs"], table, source),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, help="compare an archived deterministic oracle result")
    args = parser.parse_args()
    result = json.dumps(main_result(), indent=2, sort_keys=True, allow_nan=False)
    if args.verify is None:
        print(result)
    elif json.loads(result) != json.loads(args.verify.read_bytes()):
        raise SystemExit("affine oracle replay differs from the archive")
    else:
        print("B145 affine packet and all 12 stage digests reproduced")


if __name__ == "__main__":
    main()
