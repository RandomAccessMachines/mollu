"""Exact two-row head-major oracle for the B148 affine BGV cut."""

import argparse
from fractions import Fraction
import json
from pathlib import Path

from experiments.replay_bin_local_native import GUARDED_P, GUARDED_Q, bank_bytes, ciphertext_bytes
from experiments.stories_bin_local_affine_native import affine_table, main_result as affine_result, query_words
from experiments.stories_bin_local_fold import T, add, residue_hash, rotate
from experiments.stories_nibble_table_fold import B102, B132, FEATURES, HEADS_PER_ROW, QUERIES, RING_DEGREE, ROW_SIZE


SCHEMA = "mollu/batch-148/blocked-affine-expected/v1"
NATIVE_SCHEMA = "mollu/batch-148/blocked-affine-native-input/v1"
HEAD_WIDTH = FEATURES * QUERIES
SMALL, LARGE, DOUBLE, PAIR = 64, 256, 1024, 32


def coordinates(slot):
    row, col = divmod(slot, ROW_SIZE)
    local_head, offset = divmod(col, HEAD_WIDTH)
    grade, query = divmod(offset, QUERIES)
    return query, row * HEADS_PER_ROW + local_head, grade


def slots(evaluate):
    return tuple(evaluate(*coordinates(slot)) % T for slot in range(RING_DEGREE))


def virtual_wrap_mask(shift):
    return tuple(int(slot % HEAD_WIDTH >= HEAD_WIDTH - shift) for slot in range(RING_DEGREE))


def blocked_rotation(values, shift):
    """R_s + m_s (R_{-head_width} R_s - R_s), compared to a direct local pull."""
    if not 0 < shift < HEAD_WIDTH:
        raise ValueError("unexpected within-head rotation")
    direct = rotate(values, shift)
    wrapped = rotate(direct, -HEAD_WIDTH)
    result = tuple((a + use_wrap * (b - a)) % T
                   for a, b, use_wrap in zip(direct, wrapped, virtual_wrap_mask(shift), strict=True))
    expected = tuple(values[slot - slot % HEAD_WIDTH + (slot + shift) % HEAD_WIDTH] % T
                     for slot in range(RING_DEGREE))
    if result != expected:
        raise ValueError("blocked rotation leaked across a head or row boundary")
    return result


def multiply(left, right):
    return tuple(a * b % T for a, b in zip(left, right, strict=True))


def lookup(low, table, shift, keep):
    babies = [low]
    for j in range(1, 4):
        babies.append(shift(f"baby_{j}", babies[-1], SMALL, 2))
    acc = None
    for i in range(3, -1, -1):
        terms = []
        for j, baby in enumerate(babies):
            def diagonal(_q, _h, grade):
                high, term = divmod((grade - 8 * i) % FEATURES, 2)
                return table[16 * high + (high + 4 * i + j) % 16][term]

            terms.append(multiply(baby, slots(diagonal)))
        group = tuple(sum(terms_at_slot) % T for terms_at_slot in zip(*terms, strict=True))
        acc = group if acc is None else add(group, shift(f"giant_{i}", acc, LARGE, 2))
        keep(f"horner_{i}", acc, 2)
    return acc


def fold(selected, shift, keep):
    result = selected
    for step in (SMALL, LARGE, DOUBLE):
        source = result
        for j in range(1, 2 if step == DOUBLE else 4):
            result = add(source, shift(f"fold_{step}_{j}", result, step, 1))
            keep(f"fold_{step}_sum_{j}", result, 1)
    return result


def weights(query):
    by_head = []
    for word, left, right in zip(query["gap_words"], query["u"], query["v"], strict=True):
        beta = word // (1 << 37)
        local = round(Fraction(word, 1 << 31)) - (64 * beta + 32)
        by_head.append(tuple((a - b, round(Fraction((a - b) * local, 256)))
                             for a, b in zip(left, right, strict=True)))
    return tuple(by_head)


def packet(queries, table, source, reference, native_fixture):
    prepared = tuple(query_words(query, table, source) for query in queries)
    right = tuple(map(weights, queries))
    bounds = {}
    route = []
    native_values = {}

    def keep(name, values, level):
        if name in bounds:
            raise ValueError("duplicate intermediate name")
        bounds[name] = {"residue_sha256_le_u32": residue_hash(values), "level": level, "scale": 1, "degree": 1}
        if native_fixture:
            native_values[name] = values

    def shift(name, values, distance, level):
        moved = blocked_rotation(values, distance)
        route.append({"stage": name, "level": level, "step": distance, "native_steps": [distance, -HEAD_WIDTH]})
        keep(name, moved, level)
        return moved

    def address(query, head):
        return prepared[query][head][0]

    low = slots(lambda q, h, g: int(g // 2 % 16 == address(q, h) % 16))
    high = slots(lambda q, h, g: int(g // 2 == address(q, h) // 16))
    mapped = lookup(low, table, shift, keep)
    selected = multiply(mapped, high)
    coefficients = fold(selected, shift, keep)
    moved = shift("weight_shift_32", coefficients, PAIR, 1)
    w0 = slots(lambda q, h, g: right[q][h][g][g % 2])
    w1 = slots(lambda q, h, g: right[q][h][g][(g + 1) % 2])
    weighted = add(multiply(coefficients, w0), multiply(moved, w1))
    with_mean = add(weighted, slots(lambda q, h, g: prepared[q][h][2][g]))
    head_pair = add(with_mean, rotate(with_mean, -HEAD_WIDTH))
    head_local = add(head_pair, rotate(head_pair, 2 * HEAD_WIDTH))
    output = add(head_local, head_local[ROW_SIZE:] + head_local[:ROW_SIZE])

    def direct_head_sum(q, h, grade):
        first = h // HEADS_PER_ROW * HEADS_PER_ROW
        return sum(p[grade] + m[grade] for _, p, m in prepared[q][first:first + HEADS_PER_ROW])

    def direct_mapped(q, h, g):
        return table[16 * (g // 2) + address(q, h) % 16][g % 2]

    numerators = reference["output_numerators"]
    comparisons = (
        ("low_map", mapped, direct_mapped),
        ("selected", selected, lambda q, h, g: direct_mapped(q, h, g) if g // 2 == address(q, h) // 16 else 0),
        ("coefficients", coefficients, lambda q, h, g: table[address(q, h)][g % 2]),
        ("weight_shift_32", moved, lambda q, h, g: table[address(q, h)][(g + 1) % 2]),
        ("weighted", weighted, lambda q, h, g: prepared[q][h][1][g]),
        ("head_local", head_local, direct_head_sum),
        ("output", output, lambda q, h, g: numerators[q % len(numerators)][g]),
    )
    for name, observed, direct in comparisons:
        if observed != slots(direct):
            raise ValueError(f"{name} differs from the independent slot oracle")

    tracked = {
        "low_map": mapped,
        "selected_before_rescale": selected,
        "selected": selected,
        "coefficients": coefficients,
        "weighted_raw": weighted,
        "weighted_after_relin": weighted,
        "weighted": weighted,
        "head_with_mean": with_mean,
        "head_local": head_local,
        "output": output,
    }
    if native_fixture:
        return tracked | native_values, route
    return {
        **reference,
        "stage_residue_sha256_le_u32": {name: residue_hash(values) for name, values in tracked.items()},
        "intermediate_residue_sha256_le_u32": {name: row["residue_sha256_le_u32"] for name, row in bounds.items()},
        "intermediate_metadata": {name: {k: v for k, v in row.items() if k != "residue_sha256_le_u32"}
                                  for name, row in bounds.items()},
    }, route


def work(route):
    rotations = [(part["level"], step) for part in route for step in part["native_steps"]]
    rotations += [(0, -HEAD_WIDTH), (0, 2 * HEAD_WIDTH)]
    caps = {}
    for level, step in rotations:
        gal = pow(5, step, 2 * RING_DEGREE)
        caps[gal] = max(level, caps.get(gal, 0))
    caps[2 * RING_DEGREE - 1] = 0
    bank = bank_bytes(2, caps.values())
    request = sum(map(ciphertext_bytes, (2, 2, 1, 1, 0)))
    reply = ciphertext_bytes(0)
    return {
        "virtual_rotation_schedule": route,
        "galois_actions": len(rotations) + 1,
        "public_wrap_selections": len(route),
        "rotation_key_caps": {str(gal): cap for gal, cap in sorted(caps.items())},
        "encrypted_products": 3,
        "relinearizations": 2,
        "rescales": 2,
        "bank_bytes": bank,
        "request_bytes": request,
        "reply_bytes": reply,
    }


def main_result(native_fixture=False):
    affine = affine_result()
    source, fixture = (json.loads(path.read_bytes()) for path in (B102, B132))
    table = affine_table(source)
    cases = {}
    for name, queries in (("warmup", [fixture["warmup"]] * QUERIES), ("packet", fixture["pairs"])):
        cases[name], route = packet(queries, table, source, affine["cases"][name], native_fixture)
    if native_fixture:
        return {"schema": NATIVE_SCHEMA, "cases": cases}
    levels = (2, 2, 1, 1, 1, 1, 0, 0, 0, 0)
    scales = (1, GUARDED_Q[2] % T, 1, 1, GUARDED_Q[1] % T, GUARDED_Q[1] % T, 1, 1, 1, 1)
    degrees = (1, 1, 1, 1, 2, 1, 1, 1, 1, 1)
    stage_metadata = {name: {"level": level, "scale": scale, "degree": degree}
                      for name, level, scale, degree in zip(cases["packet"]["stage_residue_sha256_le_u32"],
                                                           levels, scales, degrees, strict=True)}
    arbitrary = tuple((slot**2 + 97 * slot + 29 * (slot // HEAD_WIDTH)) % T for slot in range(RING_DEGREE))
    masks = {str(shift): {"wrap_slots": shift * RING_DEGREE // HEAD_WIDTH,
                          "mask_sha256_le_u32": residue_hash(virtual_wrap_mask(shift)),
                          "rotation_check_sha256_le_u32": residue_hash(blocked_rotation(arbitrary, shift))}
             for shift in (PAIR, SMALL, LARGE, DOUBLE)}
    return {
        "schema": SCHEMA,
        "layout": "head_major",
        "profile": affine["profile"],
        "input_sha256": affine["input_sha256"],
        "table_sha256_le_i64": affine["table_sha256_le_i64"],
        "q": GUARDED_Q,
        "p": GUARDED_P,
        "stage_metadata": stage_metadata,
        "mask_checks": masks,
        "work": work(route),
        "cases": cases,
    }


def native_fixture_bytes():
    result = json.dumps(main_result(native_fixture=True), separators=(",", ":"), sort_keys=True, allow_nan=False)
    return (result + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", type=Path, help="compare an archived deterministic oracle result")
    mode.add_argument("--native-fixture", action="store_true", help="emit exact unsigned residues for the native run")
    args = parser.parse_args()
    if args.native_fixture:
        print(native_fixture_bytes().decode(), end="")
        return
    result = json.dumps(main_result(), indent=2, sort_keys=True, allow_nan=False)
    if args.verify is None:
        print(result)
    elif json.loads(result) != json.loads(args.verify.read_bytes()):
        raise SystemExit("blocked affine oracle replay differs from the archive")
    else:
        print("B148 exact head-major slot and blocked rotation checks reproduced")


if __name__ == "__main__":
    main()
