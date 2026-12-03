"""Exact native-stage oracle for the B153 one-product F30 character cut."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from struct import pack

from experiments.replay_bin_local_native import GUARDED_P, GUARDED_Q, ciphertext_bytes
from experiments.stories_bin_local_affine_grid import RECEIPT as B144
from experiments.stories_bin_local_fold import rotate
from experiments.stories_blocked_affine import HEAD_WIDTH, coordinates
from experiments.stories_character_affine import prime_factors
from experiments.stories_nibble_table_fold import ACCURACY_GATE, B102, B132, FEATURES, HEADS_PER_ROW, QUERIES, RING_DEGREE, ROW_SIZE, digest
from experiments.stories_round_free_f30_grid import LEFT_BITS, MEAN, RECEIPT as B152, affine_table, verify as verify_grid
from experiments.stories_sheared_affine import TEMP_BABY, TEMP_DOUBLE, TEMP_GIANT, TEMP_GRADE_STEP
from experiments.stories_sheared_affine import sheared_coordinates, temporary_coordinates, work as earlier_work


T = 3_065_085_953
FRACTION = 30
NATIVE_SCHEMA = "mollu/batch-153/round-free-character-native-input/v1"
SCHEMA = "mollu/batch-153/round-free-character-expected/v1"


def residue_hash(values):
    values = tuple(value % T for value in values)
    if len(values) != RING_DEGREE:
        raise ValueError("wrong number of native residues")
    return sha256(pack(f"<{RING_DEGREE}I", *values)).hexdigest()


def slots(evaluate, layout=coordinates):
    return tuple(evaluate(*layout(slot)) % T for slot in range(RING_DEGREE))


def add(left, right):
    return tuple((a + b) % T for a, b in zip(left, right, strict=True))


def multiply(left, right):
    return tuple(a * b % T for a, b in zip(left, right, strict=True))


def slot_characters(guard):
    # Lattigo ring.SubRing uses the least generator starting at 3. In v6.2.0
    # bgv.permuteMatrix de-bit-reverses the odd exponents into the two rows.
    factors = prime_factors(T - 1)
    generator = next(g for g in range(3, T) if all(pow(g, (T - 1) // f, T) != 1 for f in factors))
    psi = pow(generator, (T - 1) // (2 * RING_DEGREE), T)
    if (generator, psi) != (guard["primitive_generator"], guard["negacyclic_root"]) or pow(psi, RING_DEGREE, T) != T - 1:
        raise ValueError("slot root detached from the exact B152 field")
    exponents = tuple(pow(5, i, 2 * RING_DEGREE) for i in range(ROW_SIZE))
    values = tuple(pow(psi, sign * expo, T) for sign in (1, -1) for expo in exponents)
    ratio = guard["row_zero_head_ratio"]
    other = pow(ratio, -1, T)
    if (pow(ratio, 2, T) != T - 1
            or rotate(values, HEAD_WIDTH) != tuple(v * (ratio if j < ROW_SIZE else other) % T
                                                    for j, v in enumerate(values))
            or any(sum(pow(ratio, h * k, T) for h in range(4)) % T != 0 for k in (1, 2, 3))):
        raise ValueError("character does not have both prescribed four-head orbits")
    return values, {"x_sha256_le_u32": residue_hash(values), "primitive_generator": generator, "psi": psi,
                    "head_increment_by_row": [ratio, other], "t_minus_1_prime_factors": factors}


def issue(query, table, grid):
    heads = []
    lo, hi = grid["nominal_bin_range"]
    limit = grid["max_abs_quantized_unary"]
    for word, left, right in zip(query["gap_words"], query["u"], query["v"], strict=True):
        beta = word // (1 << 37)
        local = round(Fraction(word, 1 << 31)) - (64 * beta + 32)
        if (not lo <= beta <= hi or not -32 <= local <= 32
                or len(left) != FEATURES or len(right) != FEATURES):
            raise ValueError("query outside the checked F30 domain")
        index = beta + 256
        a0, a1 = table[index]
        differences = tuple(u - v for u, v in zip(left, right, strict=True))
        means = tuple((u + v) * MEAN for u, v in zip(left, right, strict=True))
        if (max(map(abs, left + right)) > limit
                or max(map(abs, differences)) > grid["max_abs_difference"]):
            raise ValueError("prepared unary ingress exceeds the exact grid guard")
        heads.append((index, local, a0 + a1 * local, differences, means))
    if len(heads) != 2 * HEADS_PER_ROW or len(query["real_target"]) != FEATURES:
        raise ValueError("incomplete native fixture query")
    return tuple(heads)


def head_fold(values):
    pair = add(values, rotate(values, HEAD_WIDTH))
    return add(pair, rotate(pair, 2 * HEAD_WIDTH))


def packet(queries, table, grid, characters, native_fixture):
    prepared = tuple(issue(query, table, grid) for query in queries)

    def low_map(q, h, g):
        index = prepared[q][h][0]
        return table[16 * (g // 2) + index % 16][g % 2]

    def select(q, h, g):
        index, local, _, _, _ = prepared[q][h]
        return low_map(q, h, g) * (local if g % 2 else 1) if g // 2 == index // 16 else 0

    selected = slots(select, temporary_coordinates)
    temporary = selected
    for shift, repetitions in ((TEMP_BABY, 3), (TEMP_GIANT, 3), (TEMP_DOUBLE, 1)):
        base = temporary
        for _ in range(repetitions):
            temporary = add(base, rotate(temporary, shift))

    def target_coefficient(q, h, g):
        index, local, _, _, _ = prepared[q][h]
        return table[index][g % 2] * (local if g % 2 else 1)

    if temporary != slots(target_coefficient, temporary_coordinates):
        raise ValueError("selected coefficient fold does not preserve the H-weighted odd coefficient")
    affine = add(temporary, rotate(temporary, TEMP_GRADE_STEP))
    if affine != slots(lambda q, h, g: prepared[q][h][2], temporary_coordinates):
        raise ValueError("parity fold does not hold the same affine factor in both coefficient lanes")

    image, shifted = affine, affine
    for j in range(1, HEADS_PER_ROW):
        shifted = rotate(shifted, QUERIES)
        image = add(image, multiply(shifted, tuple(pow(x, j, T) for x in characters)))
    inverse_four = pow(HEADS_PER_ROW, -1, T)
    direct, dual = [], []
    for index, x in enumerate(characters):
        q, h, f = coordinates(index)
        row_start = h // HEADS_PER_ROW * HEADS_PER_ROW
        coefficient = weight = 0
        for j in range(HEADS_PER_ROW):
            eta = row_start + (f + j) % HEADS_PER_ROW
            _, _, gain, differences, _ = prepared[q][eta]
            coefficient += pow(x, j, T) * gain
            weight += pow(x, -j, T) * differences[f]
        direct.append(coefficient % T)
        dual.append(weight * inverse_four % T)
    if image != tuple(direct):
        raise ValueError("native monomial operations choose different logical heads than the direct character sum")

    weighted = multiply(image, dual)
    with_mean = add(weighted, slots(lambda q, h, f: prepared[q][sheared_coordinates(h, f)[0]][4][f]))
    head_local = head_fold(with_mean)
    output = add(head_local, head_local[ROW_SIZE:] + head_local[:ROW_SIZE])

    def row_dot(q, h, f, include_mean):
        first = h // HEADS_PER_ROW * HEADS_PER_ROW
        return sum(gain * differences[f] + (means[f] if include_mean else 0)
                   for _, _, gain, differences, means in prepared[q][first:first + HEADS_PER_ROW])

    numerators = tuple(tuple(row_dot(q, 0, f, True) + row_dot(q, HEADS_PER_ROW, f, True) for f in range(FEATURES))
                       for q in range(QUERIES))
    if (head_fold(weighted) != slots(lambda q, h, f: row_dot(q, h, f, False))
            or head_local != slots(lambda q, h, f: row_dot(q, h, f, True))
            or output != slots(lambda q, h, f: numerators[q][f])
            or any(abs(value) > T // 2 or not grid["numerator_range"][0] <= value <= grid["numerator_range"][1]
                   for row in numerators for value in row)):
        raise ValueError("character pairing misses the exact centered F30 head contract")
    model_error = max(abs(Fraction(value, 1 << FRACTION) - Fraction(target))
                      for query, row in zip(queries, numerators, strict=True)
                      for value, target in zip(row, query["real_target"], strict=True))
    if model_error > ACCURACY_GATE or model_error > Fraction(grid["max_outward_error"]):
        raise ValueError("packet F30 model error exceeds the B152 contract")
    stages = {"low_map": slots(low_map, temporary_coordinates), "selected_before_rescale": selected,
              "selected": selected, "coefficients_tmp": temporary, "affine_tmp": affine, "character_same": image,
              "weighted_raw": weighted, "weighted_after_relin": weighted, "weighted": weighted,
              "head_with_mean": with_mean, "head_local": head_local, "output": output}
    if native_fixture:
        return stages
    distinct = dict(zip((tuple(query["tokens"]) for query in queries), numerators, strict=True))
    return {"stage_residue_sha256_le_u32": {stage: residue_hash(values) for stage, values in stages.items()},
            "output_numerator_range": [min(map(min, numerators)), max(map(max, numerators))],
            "max_abs_feature_error": float(model_error), "maximum_error_ratio": str(model_error),
            "token_pairs": list(distinct), "output_numerators": list(distinct.values()), "checked_slots": RING_DEGREE}


def main_result(native_fixture=False):
    verify_grid(B152)
    sources = {"b102": B102, "b132": B132, "b144": B144, "b152": B152}
    hashes = {name: digest(path) for name, path in sources.items()}
    fixture, grid = (json.loads(p.read_bytes()) for p in (B132, B152))
    if (grid["minimum_ntt_prime_N16384"] != T or not grid["passes_finite_gate"]
            or fixture["checkpoint_sha256"] != grid["checkpoint_sha256"] or fixture["b102_sha256"] != hashes["b102"]
            or (fixture["gap_frac"], fixture["value_frac"]) != (40, 13)
            or len(fixture["pairs"]) != QUERIES or len({tuple(row["tokens"]) for row in fixture["pairs"]}) != QUERIES
            or any(row["tokens"] == fixture["warmup"]["tokens"] for row in fixture["pairs"])):
        raise ValueError("B132 query roster detached from the exact B152 grid profile")
    table = affine_table()
    table_hash = sha256(b"".join(pack("<2q", *row) for row in table)).hexdigest()
    if table_hash != grid["table_sha256_i64le"]:
        raise ValueError("B153 coefficient table detached from B152")
    characters, root = slot_characters(grid["prospective_native_guard"])
    cases = {name: packet(queries, table, grid, characters, native_fixture)
             for name, queries in (("warmup", [fixture["warmup"]] * QUERIES), ("packet", fixture["pairs"]))}
    if native_fixture:
        return {"schema": NATIVE_SCHEMA, "cases": cases}
    q1, q2 = GUARDED_Q[1] % T, GUARDED_Q[2] % T
    levels = (2, 2, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0)
    scales = (1, q2, 1, 1, 1, 1, q1, q1, 1, 1, 1, 1)
    degrees = (1, 1, 1, 1, 1, 1, 2, 1, 1, 1, 1, 1)
    stages = {name: {"level": level, "scale": scale, "degree": degree}
              for name, level, scale, degree in zip(cases["packet"]["stage_residue_sha256_le_u32"],
                                                   levels, scales, degrees, strict=True)}
    plan = earlier_work()
    plan.update(public_transport_masks=0, monomial_products=3, monomial_coefficient_l1=[1, 1, 1],
                encrypted_products=2, request_bytes=sum(map(ciphertext_bytes, (2, 2, 1, 0))))
    return {"schema": SCHEMA, "layout": "round_free_four_head_character",
            "profile": {"t": T, "n": RING_DEGREE, "denominator": 1 << FRACTION, "left_bits": LEFT_BITS},
            "input_sha256": hashes, "table_sha256_le_i64": table_hash, "q": GUARDED_Q, "p": GUARDED_P,
            "work": plan, "character": root, "stage_metadata": stages, "cases": cases}


def native_fixture_bytes():
    result = json.dumps(main_result(native_fixture=True), separators=(",", ":"), sort_keys=True, allow_nan=False)
    return (result + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", type=Path, help="compare an archived deterministic oracle result")
    mode.add_argument("--native-fixture", action="store_true", help="emit all expected native residues")
    args = parser.parse_args()
    if args.native_fixture:
        print(native_fixture_bytes().decode(), end="")
        return
    result = json.dumps(main_result(), indent=2, sort_keys=True, allow_nan=False)
    if args.verify is None:
        print(result)
    elif json.loads(result) != json.loads(args.verify.read_bytes()):
        raise SystemExit("F30 native fixture replay differs from the archive")
    else:
        print("B153 exact F30 packet, single character channel and terminal numerators reproduced")


if __name__ == "__main__":
    main()
