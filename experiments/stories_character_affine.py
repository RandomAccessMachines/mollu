"""Exact slot and character oracle for the B150 affine BGV cut."""

import argparse
import json
from pathlib import Path

from experiments.replay_bin_local_native import GUARDED_P, GUARDED_Q
from experiments.stories_bin_local_affine_native import affine_table, main_result as affine_result, query_words
from experiments.stories_bin_local_fold import T, add, residue_hash, rotate
from experiments.stories_blocked_affine import HEAD_WIDTH, coordinates, multiply, slots, weights
from experiments.stories_nibble_table_fold import B102, B132, HEADS_PER_ROW, QUERIES, RING_DEGREE, ROW_SIZE
from experiments.stories_sheared_affine import TEMP_GRADE_STEP, replica, sheared_coordinates, temporary_slots
from experiments.stories_sheared_affine import work as sheared_work


SCHEMA = "mollu/batch-150/character-affine-expected/v1"
NATIVE_SCHEMA = "mollu/batch-150/character-affine-native-input/v1"
GALOIS_GEN = 5
NTH_ROOT = 2 * RING_DEGREE


def prime_factors(n):
    factors = []
    divisor = 2
    while divisor * divisor <= n:
        if n % divisor == 0:
            factors.append(divisor)
            while n % divisor == 0:
                n //= divisor
        divisor += 1
    if n > 1:
        factors.append(n)
    return factors


def bit_reverse(value, bits):
    return int(f"{value:0{bits}b}"[::-1], 2)


def decode_monomial_x():
    """Read X using the v6.2.0 forward NTT butterfly and BGV index matrix."""
    factors = prime_factors(T - 1)
    primitive = next(g for g in range(3, T) if all(pow(g, (T - 1) // f, T) != 1 for f in factors))
    psi = pow(primitive, (T - 1) // NTH_ROOT, T)
    if (T - 1) % NTH_ROOT or pow(psi, RING_DEGREE, T) != T - 1:
        raise ValueError("bad negacyclic root for the frozen plaintext field")
    bits = RING_DEGREE.bit_length() - 1
    # Mod-t equivalent of ring/subring.go: GenNTTConstants and ring/ntt.go: nttLazy.
    roots = tuple(pow(psi, bit_reverse(i, bits), T) for i in range(RING_DEGREE))
    values = [0] * RING_DEGREE
    values[1] = 1
    for layer in range(bits):
        groups = 1 << layer
        half = RING_DEGREE // (2 * groups)
        for group in range(groups):
            twiddle = roots[groups + group]
            for i in range(2 * group * half, (2 * group + 1) * half):
                u = values[i]
                v = values[i + half] * twiddle
                values[i], values[i + half] = (u + v) % T, (u - v) % T
    # schemes/bgv/encoder.go: permuteMatrix and DecodeRingT at scale one.
    indexes = tuple(bit_reverse(pow(GALOIS_GEN, j, NTH_ROOT) >> 1, bits) for j in range(ROW_SIZE))
    decoded = tuple(values[index] for index in (*indexes, *(RING_DEGREE - 1 - i for i in indexes)))
    ideal = tuple(pow(psi, sign * pow(GALOIS_GEN, j, NTH_ROOT), T) for sign in (1, -1) for j in range(ROW_SIZE))
    if decoded != ideal:
        raise ValueError("independent odd-root slot evaluation disagrees with the pinned NTT/index matrix")
    return decoded, {"primitive_generator": primitive, "psi": psi, "t_minus_1_prime_factors": factors}


def check_orbits(x, shifted):
    """Test both row orientations and all four cyclic head steps at every slot."""
    ratio = pow(x[0], pow(GALOIS_GEN, HEAD_WIDTH, NTH_ROOT) - 1, T)
    other = pow(ratio, -1, T)
    if pow(ratio, 2, T) != T - 1:
        raise ValueError("head increment is not primitive fourth order")
    for r in (ratio, other):
        if any(sum(pow(r, h * d, T) for h in range(4)) % T for d in (1, 2, 3)):
            raise ValueError("character terms fail finite-field orthogonality")
    for vector in (x, shifted):
        expected = tuple(value * (ratio if slot < ROW_SIZE else other) % T for slot, value in enumerate(vector))
        if rotate(vector, HEAD_WIDTH) != expected:
            raise ValueError("a physical orbit uses an inconsistent row ratio")
    if shifted != tuple(pow(value, pow(GALOIS_GEN, TEMP_GRADE_STEP, NTH_ROOT), T) for value in x):
        raise ValueError("shifted character disagrees with the BGV automorphism")
    return [ratio, other]


def head_fold(values):
    pair = add(values, rotate(values, HEAD_WIDTH))
    return add(pair, rotate(pair, 2 * HEAD_WIDTH))


def packet(queries, table, source, reference, x, shifted_x, native_fixture):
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
        raise ValueError("temporary fold disagrees with direct coefficient repetition")

    same, rotated = temporary, temporary
    for j in range(1, HEADS_PER_ROW):
        rotated = rotate(rotated, QUERIES)
        monomial = tuple(pow(value, j, T) for value in x)
        same = add(same, multiply(monomial, rotated))
    shifted = rotate(same, TEMP_GRADE_STEP)

    inverse_four = pow(HEADS_PER_ROW, -1, T)
    products = []
    for opposite, actual, character in ((0, same, x), (1, shifted, shifted_x)):
        direct, encoded_weight = [], []
        for slot, value in enumerate(character):
            q, h, f = coordinates(slot)
            row_start = h // HEADS_PER_ROW * HEADS_PER_ROW
            coefficient_terms = 0
            weight_terms = 0
            for j in range(HEADS_PER_ROW):
                eta, parity = sheared_coordinates(row_start + j, f)
                coefficient = table[address(q, eta)][parity ^ opposite]
                coefficient_terms += pow(value, j, T) * coefficient
                weight_terms += pow(value, -j, T) * right[q][eta][f][parity ^ opposite]
            direct.append(coefficient_terms % T)
            encoded_weight.append(weight_terms * inverse_four % T)
        if actual != tuple(direct):
            raise ValueError("monomial transport disagrees with the direct character sum")
        product = multiply(actual, encoded_weight)

        def direct_dot(q, h, f):
            row_start = h // HEADS_PER_ROW * HEADS_PER_ROW
            total = 0
            for j in range(HEADS_PER_ROW):
                eta, parity = sheared_coordinates(row_start + j, f)
                term = parity ^ opposite
                total += table[address(q, eta)][term] * right[q][eta][f][term]
            return total

        if head_fold(product) != slots(direct_dot):
            raise ValueError("inverse character weighting leaves cross-head terms after summation")
        products.append(product)
    weighted = add(*products)
    with_mean = add(weighted, slots(lambda q, h, f: prepared[q][sheared_coordinates(h, f)[0]][2][f]))
    head_local = head_fold(with_mean)
    output = add(head_local, head_local[ROW_SIZE:] + head_local[:ROW_SIZE])

    def direct_head_sum(q, h, f):
        first = h // HEADS_PER_ROW * HEADS_PER_ROW
        return sum(product[f] + mean[f] for _, product, mean in prepared[q][first:first + HEADS_PER_ROW])

    numerators = reference["output_numerators"]
    if head_local != slots(direct_head_sum) or output != slots(lambda q, h, f: numerators[q % len(numerators)][f]):
        raise ValueError("character head sum changes the original signed terminal numerator")
    values = {
        "low_map": low_map,
        "selected_before_rescale": selected,
        "selected": selected,
        "coefficients_tmp": temporary,
        "character_same": same,
        "character_shifted": shifted,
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


def main_result(native_fixture=False):
    affine = affine_result()
    source, fixture = (json.loads(path.read_bytes()) for path in (B102, B132))
    table = affine_table(source)
    characters, root = decode_monomial_x()
    shifted = rotate(characters, TEMP_GRADE_STEP)
    ratios = check_orbits(characters, shifted)
    cases = {name: packet(queries, table, source, affine["cases"][name], characters, shifted, native_fixture)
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
    plan = sheared_work()
    plan.update(public_transport_masks=0, monomial_products=3, monomial_coefficient_l1=[1, 1, 1])
    return {
        "schema": SCHEMA,
        "layout": "four_head_character_pairing",
        "profile": affine["profile"],
        "input_sha256": affine["input_sha256"],
        "table_sha256_le_i64": affine["table_sha256_le_i64"],
        "q": GUARDED_Q,
        "p": GUARDED_P,
        "work": plan,
        "stage_metadata": stage_metadata,
        "character": {**root, "head_increment_by_row": ratios,
                      "x_sha256_le_u32": residue_hash(characters),
                      "shifted_x_sha256_le_u32": residue_hash(shifted)},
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
        raise SystemExit("character affine oracle replay differs from the archive")
    else:
        print("B150 independent character, weighted head sums and terminal numerators reproduced")


if __name__ == "__main__":
    main()
