"""Exact one-layer sheared transport oracle for the B149 affine BGV cut."""

import argparse
import json
from pathlib import Path

from experiments.replay_bin_local_native import GUARDED_P, GUARDED_Q, bank_bytes, ciphertext_bytes
from experiments.stories_bin_local_affine_native import affine_table, main_result as affine_result, query_words
from experiments.stories_bin_local_fold import T, add, residue_hash, rotate
from experiments.stories_blocked_affine import HEAD_WIDTH, coordinates, multiply, slots, weights
from experiments.stories_nibble_table_fold import B102, B132, HEADS_PER_ROW, QUERIES, RING_DEGREE, ROW_SIZE


SCHEMA = "mollu/batch-149/sheared-affine-expected/v1"
NATIVE_SCHEMA = "mollu/batch-149/sheared-affine-native-input/v1"
TEMP_GRADE_STEP = QUERIES * HEADS_PER_ROW
TEMP_BABY, TEMP_GIANT, TEMP_DOUBLE = 2 * TEMP_GRADE_STEP, 8 * TEMP_GRADE_STEP, ROW_SIZE // 2


def temporary_coordinates(slot):
    row, column = divmod(slot, ROW_SIZE)
    grade, lane = divmod(column, TEMP_GRADE_STEP)
    head, query = divmod(lane, QUERIES)
    return query, row * HEADS_PER_ROW + head, grade


def temporary_slots(evaluate):
    return tuple(evaluate(*temporary_coordinates(slot)) % T for slot in range(RING_DEGREE))


def head_mask(head):
    return tuple(int(slot % ROW_SIZE // HEAD_WIDTH == head) for slot in range(RING_DEGREE))


def sheared_coordinates(head, feature):
    row, block = divmod(head, HEADS_PER_ROW)
    eta = row * HEADS_PER_ROW + (block + feature) % HEADS_PER_ROW
    parity = (block + feature) % (2 * HEADS_PER_ROW) // HEADS_PER_ROW
    return eta, parity


def transport(temporary):
    """Apply both masked sums at Q1 and compare with direct pulling in both rows."""
    same, next_before_shift, rotated = temporary, temporary, temporary
    for head in range(1, HEADS_PER_ROW):
        mask = head_mask(head)
        rotated = rotate(rotated, QUERIES)
        delta = tuple((a - b) % T for a, b in zip(rotated, temporary, strict=True))
        same = add(same, multiply(mask, delta))
        next_before_shift = add(next_before_shift, multiply(rotate(mask, -TEMP_GRADE_STEP), delta))
    shifted = rotate(next_before_shift, TEMP_GRADE_STEP)
    for offset, observed in ((0, same), (TEMP_GRADE_STEP, shifted)):
        direct = tuple(
            temporary[slot - slot % ROW_SIZE + (slot % ROW_SIZE + offset
                                                 + (slot % ROW_SIZE // HEAD_WIDTH) * QUERIES) % ROW_SIZE]
            for slot in range(RING_DEGREE)
        )
        if observed != direct:
            raise ValueError("sheared transport differs from direct two-row pull")
    return same, shifted


def replica(selected):
    result = selected
    for shift, count in ((TEMP_BABY, 3), (TEMP_GIANT, 3), (TEMP_DOUBLE, 1)):
        source = result
        for _ in range(count):
            result = add(source, rotate(result, shift))
    return result


def packet(queries, table, source, reference, native_fixture):
    prepared = tuple(query_words(query, table, source) for query in queries)
    right = tuple(map(weights, queries))

    def address(query, head):
        return prepared[query][head][0]

    def mapped(q, h, g):
        return table[16 * (g // 2) + address(q, h) % 16][g % 2]

    low_map = temporary_slots(mapped)
    selected = temporary_slots(lambda q, h, g: mapped(q, h, g) if g // 2 == address(q, h) // 16 else 0)
    temporary = replica(selected)
    if temporary != temporary_slots(lambda q, h, g: table[address(q, h)][g % 2]):
        raise ValueError("temporary coefficient recurrence disagrees with direct repetition")

    same, shifted = transport(temporary)

    def sheared_coefficient(q, h, f, opposite):
        eta, parity = sheared_coordinates(h, f)
        return table[address(q, eta)][parity ^ opposite]

    def packed_weight(q, h, f, opposite):
        eta, parity = sheared_coordinates(h, f)
        return right[q][eta][f][parity ^ opposite]

    if (same != slots(lambda q, h, f: sheared_coefficient(q, h, f, 0))
            or shifted != slots(lambda q, h, f: sheared_coefficient(q, h, f, 1))):
        raise ValueError("a physical pull chose a different rational head or coefficient parity")
    w0 = slots(lambda q, h, f: packed_weight(q, h, f, 0))
    w1 = slots(lambda q, h, f: packed_weight(q, h, f, 1))
    weighted = add(multiply(same, w0), multiply(shifted, w1))
    if weighted != slots(lambda q, h, f: prepared[q][sheared_coordinates(h, f)[0]][1][f]):
        raise ValueError("weighted ciphertext does not carry the unchanged F25 dot product")
    with_mean = add(weighted, slots(lambda q, h, f: prepared[q][sheared_coordinates(h, f)[0]][2][f]))
    pair = add(with_mean, rotate(with_mean, HEAD_WIDTH))
    head_local = add(pair, rotate(pair, 2 * HEAD_WIDTH))
    output = add(head_local, head_local[ROW_SIZE:] + head_local[:ROW_SIZE])

    def direct_head_sum(q, h, f):
        first = h // HEADS_PER_ROW * HEADS_PER_ROW
        return sum(product[f] + mean[f] for _, product, mean in prepared[q][first:first + HEADS_PER_ROW])

    numerators = reference["output_numerators"]
    if head_local != slots(direct_head_sum) or output != slots(lambda q, h, f: numerators[q % len(numerators)][f]):
        raise ValueError("sheared head sum changes the logical terminal feature")
    values = {
        "low_map": low_map,
        "selected_before_rescale": selected,
        "selected": selected,
        "coefficients_tmp": temporary,
        "same_coefficients": same,
        "shifted_coefficients": shifted,
        "weighted_raw": weighted,
        "weighted_after_relin": weighted,
        "weighted": weighted,
        "head_with_mean": with_mean,
        "head_local": head_local,
        "output": output,
    }
    if native_fixture:
        return values
    return {**reference, "stage_residue_sha256_le_u32": {name: residue_hash(v) for name, v in values.items()}}


def work():
    by_level = {
        2: [TEMP_BABY] * 3 + [TEMP_GIANT] * 3,
        1: [TEMP_BABY] * 3 + [TEMP_GIANT] * 3 + [TEMP_DOUBLE] + [QUERIES] * 3 + [TEMP_GRADE_STEP],
        0: [HEAD_WIDTH, 2 * HEAD_WIDTH],
    }
    caps = {2 * RING_DEGREE - 1: 0}
    for level, shifts in by_level.items():
        for step in shifts:
            gal = pow(5, step, 2 * RING_DEGREE)
            caps[gal] = max(caps.get(gal, 0), level)
    return {
        "column_rotations_by_level": by_level,
        "galois_actions": sum(map(len, by_level.values())) + 1,
        "public_transport_masks": 2 * (HEADS_PER_ROW - 1),
        "rotation_key_caps": {str(gal): cap for gal, cap in sorted(caps.items())},
        "encrypted_products": 3,
        "relinearizations": 2,
        "rescales": 2,
        "bank_bytes": bank_bytes(2, caps.values()),
        "request_bytes": sum(map(ciphertext_bytes, (2, 2, 1, 1, 0))),
        "reply_bytes": ciphertext_bytes(0),
    }


def main_result(native_fixture=False):
    affine = affine_result()
    source, fixture = (json.loads(path.read_bytes()) for path in (B102, B132))
    table = affine_table(source)
    cases = {name: packet(queries, table, source, affine["cases"][name], native_fixture)
             for name, queries in (("warmup", [fixture["warmup"]] * QUERIES), ("packet", fixture["pairs"]))}
    if native_fixture:
        return {"schema": NATIVE_SCHEMA, "cases": cases}
    q1, q2 = GUARDED_Q[1] % T, GUARDED_Q[2] % T
    levels = (2, 2, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0)
    scales = (1, q2, 1, 1, 1, 1, q1, q1, 1, 1, 1, 1)
    degrees = (1, 1, 1, 1, 1, 1, 2, 1, 1, 1, 1, 1)
    stage_metadata = {name: {"level": level, "scale": scale, "degree": degree}
                      for name, level, scale, degree in zip(cases["packet"]["stage_residue_sha256_le_u32"],
                                                           levels, scales, degrees, strict=True)}
    patterned = tuple((slot**3 + 139 * slot + 43 * coordinates(slot)[1]) % T for slot in range(RING_DEGREE))
    same, shifted = transport(patterned)
    return {
        "schema": SCHEMA,
        "layout": "one_layer_sheared",
        "profile": affine["profile"],
        "input_sha256": affine["input_sha256"],
        "table_sha256_le_i64": affine["table_sha256_le_i64"],
        "q": GUARDED_Q,
        "p": GUARDED_P,
        "work": work(),
        "stage_metadata": stage_metadata,
        "patterned_transport_sha256_le_u32": {"same": residue_hash(same), "shifted": residue_hash(shifted)},
        "mask_checks": {str(h): {"ones": sum(mask), "same_sha256_le_u32": residue_hash(mask),
                                  "shifted_sha256_le_u32": residue_hash(rotate(mask, -TEMP_GRADE_STEP))}
                        for h in range(1, HEADS_PER_ROW) for mask in (head_mask(h),)},
        "cases": cases,
    }


def native_fixture_bytes():
    result = json.dumps(main_result(native_fixture=True), separators=(",", ":"), sort_keys=True, allow_nan=False)
    return (result + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", type=Path, help="compare an archived deterministic oracle result")
    mode.add_argument("--native-fixture", action="store_true", help="emit unsigned residues for every native checkpoint")
    args = parser.parse_args()
    if args.native_fixture:
        print(native_fixture_bytes().decode(), end="")
        return
    result = json.dumps(main_result(), indent=2, sort_keys=True, allow_nan=False)
    if args.verify is None:
        print(result)
    elif json.loads(result) != json.loads(args.verify.read_bytes()):
        raise SystemExit("sheared affine oracle replay differs from the archive")
    else:
        print("B149 exact affine numerators and one-layer sheared transport reproduced")


if __name__ == "__main__":
    main()
