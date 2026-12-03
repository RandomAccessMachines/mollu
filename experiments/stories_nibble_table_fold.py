"""Exact BGV plaintext-slot oracle for a prepared 32-query attention fold."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from struct import pack as word_bytes


ROOT = Path(__file__).resolve().parents[1]
B102 = ROOT / "benchmarks/batch-102-categorical-cubic-fixture.json"
B129 = ROOT / "benchmarks/batch-129-full-grid-r27.json"
B132 = ROOT / "benchmarks/batch-132-terminal-packed-attention-fixture.json"
QUERIES, FEATURES, HEADS = 32, 64, 8
NIBBLE, COEFFICIENTS = 16, 4
RING_DEGREE, ROW_SIZE, HEADS_PER_ROW = 16384, 8192, 4
FEATURE_STRIDE = QUERIES * HEADS_PER_ROW
NIBBLE_STRIDE = FEATURE_STRIDE * COEFFICIENTS
WEIGHT_SHIFT, DENOMINATOR = 27, 1 << 30
T = 3064823809
Q = (18014398510661633, 9007199255560193, 9007199255658497)
P = (36028797019389953,)
ACCURACY_GATE = Fraction(1, 2000)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def prime64(n):
    if n < 2 or n % 2 == 0:
        return n == 2
    odd = n - 1
    doublings = 0
    while odd % 2 == 0:
        odd //= 2
        doublings += 1
    # The deterministic Miller–Rabin witness set for unsigned 64-bit integers.
    for witness in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
        if witness % n == 0:
            continue
        power = pow(witness, odd, n)
        if power in (1, n - 1):
            continue
        for _ in range(doublings - 1):
            power = power * power % n
            if power == n - 1:
                break
        else:
            return False
    return True


def centered(x):
    return (x + T // 2) % T - T // 2


def nearest_even(n, shift):
    q, r = divmod(n, 1 << shift)
    half = 1 << (shift - 1)
    return q + (r > half or (r == half and q % 2 == 1))


def folded_table(fixture):
    folded = {}
    for i, row in enumerate(fixture["table"], fixture["signed_origin"]):
        quotient, residue = divmod(i, 128)
        coefficients = tuple(x * (-1) ** (quotient % 2) for x in row)
        if folded.setdefault(residue, coefficients) != coefficients:
            raise ValueError("inconsistent negacyclic table")
    if len(folded) != 128:
        raise ValueError("missing negacyclic row")
    return tuple(tuple(x * (-1) ** (i // 128 % 2) for x in folded[i % 128]) for i in range(-128, 128))


def layout():
    return tuple(
        tuple((query, row * HEADS_PER_ROW + head, feature)
              for feature in range(FEATURES)
              for head in range(HEADS_PER_ROW)
              for query in range(QUERIES))
        for row in range(2)
    )


def pack(coordinates, value):
    return tuple(tuple(value(q, h, g) % T for q, h, g in row) for row in coordinates)


def rotate_columns(matrix, shift):
    """Lattigo BGV's positive RotateColumns shifts each row left."""
    shift %= ROW_SIZE
    return tuple(row[shift:] + row[:shift] for row in matrix)


def pointwise(left, right, multiply=False):
    return tuple(
        tuple((a * b if multiply else a + b) % T for a, b in zip(x, y, strict=True))
        for x, y in zip(left, right, strict=True)
    )


def combine(matrices):
    matrices = iter(matrices)
    total = next(matrices)
    for mat in matrices:
        total = pointwise(total, mat)
    return total


def lookup_diagonals(coordinates, table):
    # Output nibble row i and cubic coefficient k occupy g = 4*i + k.
    return tuple(
        pack(coordinates, lambda _q, _h, g: table[
            NIBBLE * (g // COEFFICIENTS) + ((g // COEFFICIENTS + s) % NIBBLE)
        ][g % COEFFICIENTS])
        for s in range(NIBBLE)
    )


def apply_bsgs(low, diagonals):
    babies = tuple(rotate_columns(low, NIBBLE_STRIDE * j) for j in range(4))
    pieces = []
    for giant in range(0, NIBBLE, 4):
        shift = NIBBLE_STRIDE * giant
        block = combine(
            pointwise(rotate_columns(diagonals[giant + j], -shift), b, multiply=True)
            for j, b in enumerate(babies)
        )
        pieces.append(rotate_columns(block, shift))
    return combine(pieces)


def issue(queries):
    addresses, weights, means = [], [], []
    for case in queries:
        if case is None:
            addresses.append(None)
            weights.append(None)
            means.append((0,) * FEATURES)
            continue
        words, left, right = case["gap_words"], case["u"], case["v"]
        addresses.append(tuple((word >> 38) + 128 for word in words))
        if any(not 0 <= i < NIBBLE**2 for i in addresses[-1]):
            raise ValueError("input lies outside the public 8-bit index chart")
        by_head = []
        for word, u, v in zip(words, left, right, strict=True):
            gap = nearest_even(word, 31)
            by_head.append(tuple(
                tuple(nearest_even((x - y) * gap**k * 512**(3 - k), WEIGHT_SHIFT)
                      for k in range(COEFFICIENTS))
                for x, y in zip(u, v, strict=True)
            ))
        weights.append(tuple(by_head))
        means.append(tuple(sum(u + v for u, v in zip(a, b, strict=True)) << 16
                           for a, b in zip(zip(*left, strict=True), zip(*right, strict=True), strict=True)))
    return addresses, weights, means


def assess_packet(coordinates, table, diagonals, cases, perturb=None):
    addresses, weights, means = issue(cases)
    if perturb is not None:
        q, h, replacement = perturb
        changed = list(addresses[q])
        changed[h] = (changed[h] // NIBBLE) * NIBBLE + replacement
        addresses[q] = tuple(changed)

    def selected_nibble(q, h, g, high):
        if addresses[q] is None:
            return 0
        a, b = divmod(addresses[q][h], NIBBLE)
        return int(g // COEFFICIENTS == (a if high else b))

    low = pack(coordinates, lambda q, h, g: selected_nibble(q, h, g, False))
    high = pack(coordinates, lambda q, h, g: selected_nibble(q, h, g, True))
    for r, row in enumerate(coordinates):
        for i, (q, h, f) in enumerate(row):
            # Every nibble appears in four adjacent coefficient lanes for the same query/head.
            duplicate = i - ((f % COEFFICIENTS) * FEATURE_STRIDE)
            if low[r][i] != low[r][duplicate] or high[r][i] != high[r][duplicate]:
                raise ValueError("nibble ingress spilled across coefficient lanes")
        for inner in range(HEADS_PER_ROW):
            for q in range(QUERIES):
                i = q + QUERIES * inner
                for selector in (low, high):
                    if sum(selector[r][i + s * NIBBLE_STRIDE] for s in range(NIBBLE)) != int(cases[q] is not None):
                        raise ValueError("invalid one-hot occupancy or padding")

    matrix = apply_bsgs(low, diagonals)
    direct_diagonals = combine(pointwise(d, rotate_columns(low, NIBBLE_STRIDE * s), multiply=True)
                               for s, d in enumerate(diagonals))
    direct_cells = pack(coordinates, lambda q, h, g: 0 if addresses[q] is None else table[
        NIBBLE * (g // COEFFICIENTS) + (addresses[q][h] % NIBBLE)
    ][g % COEFFICIENTS])
    if not matrix == direct_diagonals == direct_cells:
        raise ValueError("BSGS lookup disagrees with the direct diagonals or independent lookup")

    coeffs = pointwise(matrix, high, multiply=True)
    for step in (1, 2, 4, 8):
        coeffs = pointwise(coeffs, rotate_columns(coeffs, step * NIBBLE_STRIDE))
    chosen = pack(coordinates, lambda q, h, g: 0 if addresses[q] is None else table[addresses[q][h]][g % COEFFICIENTS])
    if coeffs != chosen:
        raise ValueError("high selector or nibble cycle did not replicate the selected coefficients")

    products = []
    for step in range(COEFFICIENTS):
        packed_weights = pack(coordinates, lambda q, h, f: 0 if weights[q] is None else weights[q][h][f][(f + step) % COEFFICIENTS])
        products.append(pointwise(rotate_columns(coeffs, step * FEATURE_STRIDE), packed_weights, multiply=True))
    contribution = combine(products)
    partial = pointwise(contribution, rotate_columns(contribution, QUERIES))
    partial = pointwise(partial, rotate_columns(partial, 2 * QUERIES))
    partial = pointwise(partial, (partial[1], partial[0]))
    mask = pack(coordinates, lambda _q, h, _f: int(h % HEADS_PER_ROW == 0))
    visible = pointwise(partial, mask, multiply=True)
    for r, row in enumerate(coordinates):
        if any(visible[r][i] for i, (_, h, _) in enumerate(row) if h % HEADS_PER_ROW):
            raise ValueError("a partial head result survived the release mask")
    repeat = pointwise(visible, rotate_columns(visible, -QUERIES))
    repeat = pointwise(repeat, rotate_columns(repeat, -2 * QUERIES))
    out = pointwise(repeat, pack(coordinates, lambda q, _h, f: means[q][f]))
    return out, contribution


def reference(case, table, query_index, perturb):
    if case is None:
        return (0,) * FEATURES, ((0,) * FEATURES,) * HEADS, Fraction(0)
    heads, window_peaks, total = [], [], [0] * FEATURES
    bounds = [[0] * FEATURES for _ in range(2)]
    for h, (word, u, v) in enumerate(zip(case["gap_words"], case["u"], case["v"], strict=True)):
        # Independent signed-bin path and rational ties-to-even rounding.
        group = (word // (1 << 35)) // 8
        if perturb is not None and (query_index, h) == perturb[:2]:
            group = ((group + 128) // NIBBLE) * NIBBLE + perturb[2] - 128
        coeffs = table[group + 128]
        low = ((word >> 35) - 10) // 8
        high = ((word >> 35) + 10) // 8
        gap = round(Fraction(word, 1 << 31))
        head = []
        for j, (x, y) in enumerate(zip(u, v, strict=True)):
            folded_weights = tuple(round(Fraction((x-y)*(gap**k)*(512**(3-k)), 1 << WEIGHT_SHIFT))
                                   for k in range(COEFFICIENTS))
            value = sum(c*w for c, w in zip(coeffs, folded_weights, strict=True))
            mean = (x + y) * (1 << 16)
            head.append(value)
            total[j] += value + mean
            candidates = [sum(c*w for c, w in zip(table[b+128], folded_weights, strict=True))
                          for b in range(low, high + 1)]
            bounds[0][j] += mean + min(candidates)
            bounds[1][j] += mean + max(candidates)
        heads.append(tuple(head))
    for j, target in enumerate(case["real_target"]):
        window_peaks.extend(abs(Fraction(r[j], DENOMINATOR) - Fraction(target)) for r in bounds)
    return tuple(total), tuple(heads), max(window_peaks)


def check_packet(coordinates, table, diagonals, cases, perturb=None):
    output, contribution = assess_packet(coordinates, table, diagonals, cases, perturb)
    expected, heads, windows = zip(*(reference(c, table, q, perturb) for q, c in enumerate(cases)), strict=True)
    if contribution != pack(coordinates, lambda q, h, f: heads[q][h][f]):
        raise ValueError("cyclic value contraction disagrees with independent per-head products")
    for actual, row in zip(output, coordinates, strict=True):
        for value, (q, _h, f) in zip(actual, row, strict=True):
            if centered(value) != expected[q][f]:
                raise ValueError("centered release or head replication is not exact")
    lower = min(x for row in expected for x in row)
    upper = max(x for row in expected for x in row)
    real_error = max(abs(Fraction(x, DENOMINATOR) - Fraction(y))
                     for e, c in zip(expected, cases, strict=True) if c is not None
                     for x, y in zip(e, c["real_target"], strict=True))
    if perturb is None and max(real_error, max(windows)) > ACCURACY_GATE:
        raise ValueError("fixture exceeds the unchanged projected-model accuracy gate")
    return output, expected, {
        "checked_slots": sum(map(len, output)), "active_queries": sum(c is not None for c in cases),
        "release_padding_slots": sum(c is None for c in cases) * FEATURES * HEADS,
        "output_numerator_range": [lower, upper], "observed_model_error": str(real_error),
        "output_residue_sha256_le_u32": sha256(b"".join(word_bytes("<I", x) for row in output for x in row)).hexdigest(),
        "model_address_window_error": str(max(windows)),
    }


def profile():
    top = (512, 1024, 1536, 2048, 4096, 6144)
    middle = (128, 256, 384)
    bottom = (32, 64, -32, -64, "row_swap")
    limb_bytes = 2 * RING_DEGREE * 8
    keys = ((len(top) + 1) * (3 * 4) + len(middle) * (2 * 3) + len(bottom) * (1 * 2)) * limb_bytes
    return {
        "ring_degree": RING_DEGREE, "q": Q, "p": P, "plaintext_prime": T,
        "rotation_keys_by_max_q_level": [bottom, middle, top], "relinearization_q_level": 2,
        "coefficient_key_bytes_single_p_singleton_rows": keys,
        "coefficient_input_bytes_by_kind": [2 * 3 * limb_bytes, COEFFICIENTS * 2 * limb_bytes, limb_bytes],
        "coefficient_output_bytes": limb_bytes,
        "ciphertext_products": 5, "relinearizations": 2, "rescales": 2,
        "plaintext_products": 17, "rotations_including_row_swap": 18,
    }


def main_result():
    table_source, range_check, fixture = (json.loads(p.read_bytes()) for p in (B102, B129, B132))
    if (fixture["b102_sha256"] != digest(B102) or range_check["table_sha256"] != digest(B102)
            or fixture["checkpoint_sha256"] != range_check["checkpoint_sha256"]
            or range_check["shift"] != WEIGHT_SHIFT or (fixture["gap_frac"], fixture["value_frac"]) != (40, 13)
            or not range_check["passes_finite_gate"] or range_check["features"] != FEATURES
            or range_check["ordered_pairs"] != 512**2
            or len({tuple(p["tokens"]) for p in fixture["pairs"]}) != QUERIES
            or fixture["warmup"]["tokens"] in [p["tokens"] for p in fixture["pairs"]]):
        raise ValueError("mismatched source table, full-grid profile or held-out fixture")
    mods = (*Q, *P, T)
    if len(set(mods)) != len(mods) or any(n % (2 * RING_DEGREE) != 1 or not prime64(n) for n in mods):
        raise ValueError("invalid NTT modulus plan")
    model_peak = max(map(abs, range_check["numerator_range"]))
    if 2 * model_peak + 1 != range_check["required_centered_crt_product"] or 2 * model_peak >= T:
        raise ValueError("plaintext prime cannot contain the public model output range")
    table, coordinates = folded_table(table_source), layout()
    if any(table[i+128] != tuple(row) for i, row in enumerate(table_source["table"], table_source["signed_origin"])):
        raise ValueError("folded rows disagree with the signed source table")
    if len({entry for row in coordinates for entry in row}) != RING_DEGREE:
        raise ValueError("query / feature / head layout is not bijective")
    diagonals = lookup_diagonals(coordinates, table)
    cases = fixture["pairs"]
    full, exact, full_summary = check_packet(coordinates, table, diagonals, cases)
    _, _, warm_summary = check_packet(coordinates, table, diagonals, [fixture["warmup"]] * QUERIES)
    _, _, padding_summary = check_packet(coordinates, table, diagonals, [fixture["warmup"]] + [None] * (QUERIES - 1))

    addresses, weights, means = issue(cases)
    all_addresses = tuple(i for row in addresses for i in row)
    gap_words = tuple(word for case in cases for word in case["gap_words"])
    # Select a wrap at 15→0 in the low nibble, holding original weights fixed.
    perturb = next((q, h, 0) for q, row in enumerate(addresses) for h, index in enumerate(row)
                   if index % NIBBLE == NIBBLE - 1 and any(
                       sum((a-b) * w for a, b, w in zip(table[index], table[index-15], lane, strict=True))
                       for lane in weights[q][h]))
    mutated, alternate, _ = check_packet(coordinates, table, diagonals, cases, perturb)
    changed = [j for j, (a, b) in enumerate(zip(exact[perturb[0]], alternate[perturb[0]], strict=True)) if a != b]
    if not changed or any(a != b for q, (a, b) in enumerate(zip(exact, alternate, strict=True)) if q != perturb[0]):
        raise ValueError("retained a stale table lookup or crossed a query boundary")
    if sum(a != b for r, s in zip(full, mutated, strict=True) for a, b in zip(r, s, strict=True)) != HEADS * len(changed):
        raise ValueError("perturbed release does not change exactly the replicated target query")

    return {
        "schema": "mollu/batch-136/nibble-table-fold-exact/v1",
        "sources_sha256": {p.name: digest(p) for p in (B102, B129, B132, Path(__file__))},
        "profile": profile(), "denominator": DENOMINATOR, "rounded_weight_shift": WEIGHT_SHIFT,
        "public_full_grid_output_range": range_check["numerator_range"],
        "plaintext_centering_margin": T // 2 - model_peak,
        "full_packet": full_summary, "repeated_warmup": warm_summary, "zero_padded_warmup": padding_summary,
        "fixture_index_range": [min(all_addresses), max(all_addresses)],
        "fixture_max_abs_gap_word": max(map(abs, gap_words)),
        "fixture_max_abs_rounded_gap": max(abs(nearest_even(word, 31)) for word in gap_words),
        "fixture_max_abs_rounded_weight": max(abs(x) for q in weights for h in q for f in h for x in f),
        "fixture_max_abs_encrypted_mean_input": max(abs(x) for q in means for x in q),
        "low_nibble_wrap_perturbation": {
            "query_lane": perturb[0], "tokens": cases[perturb[0]]["tokens"], "head": perturb[1],
            "old_index": addresses[perturb[0]][perturb[1]], "changed_features": changed,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, help="compare an archived deterministic receipt")
    args = parser.parse_args()
    encoded = json.dumps(main_result(), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if args.verify is None:
        print(encoded, end="")
    elif args.verify.read_text() != encoded:
        raise SystemExit("archived nibble-table receipt disagrees with exact replay")
    else:
        print("Batch 136 exact nibble table fold verified")


if __name__ == "__main__":
    main()
