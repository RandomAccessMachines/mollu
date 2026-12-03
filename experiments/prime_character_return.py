"""Exact B186 prime-aligned character, gain readout, and schedule screen."""

from fractions import Fraction
from hashlib import sha256
from itertools import count
import json
from math import floor
from random import Random

from experiments.compact_periodic_gain_screen import ROOT, center, key_coeff_bytes, read_json
from experiments.projected_trace_storage_screen import prime64


DEGREE = 16384
LANES = 256
BLOCKS = 229
WIDTH = 3
GAIN_SCALE = 1 << 30
GAIN_GATE = Fraction(9, 100000)
PHASE_GATE = Fraction(1, 1 << 19)
NAMES = ("batch-178-module-sign-raw.json", "batch-166-projected-full-raw.json",
         "batch-168-shared-weighted-comparison-raw.json", "batch-154-projection-fixture.json",
         "batch-132-terminal-packed-attention-fixture.json")


def split_field(q):
    step = q * 2 * DEGREE
    start = ((1 << 46) + step - 2) // step
    for k in count(start):
        field = 1 + k * step
        if prime64(field):
            break
    assert prime64(q) and field < 1 << 60 and (field - 1) % (2 * DEGREE) == 0
    root = next(z for a in count(2) if (z := pow(a, (field - 1) // q, field)) != 1)
    assert pow(root, q, field) == 1
    return field, root, k


def block_factor(q, t, omega, mask, secret):
    assert len(mask) == len(secret) == WIDTH and sum(secret) <= 1
    return (1 + sum((pow(omega, a % q, t) - 1) * b for a, b in zip(mask, secret, strict=True))) % t


def reduce_slot_pack(factors, lanes, t):
    row_size = len(factors) // 2
    groups = row_size // lanes
    assert groups > 0 and groups & (groups - 1) == 0
    out = list(factors)
    for step in (1 << i for i in range(groups.bit_length() - 1)):
        shift = step * lanes
        out = [(out[j] * out[(j // row_size) * row_size + (j + shift) % row_size]) % t
               for j in range(len(out))]
    return [(out[j] * out[(j + row_size) % len(out)]) % t for j in range(len(out))]


def packed_identity(q, t, omega):
    rng = Random(186)
    blocks, lanes, size = 13, 4, 32
    fixtures = 16
    for _ in range(fixtures):
        secret = [[int(s == chosen) for s in range(WIDTH)] for chosen in
                  (rng.randrange(WIDTH + 1) for _ in range(blocks))]
        flat = [b for block in secret for b in block]
        masks = [[[rng.randrange(-q, q) for _ in range(WIDTH)] for _ in range(blocks)]
                 for _ in range(lanes)]
        bodies = [rng.randrange(-q, q) for _ in range(lanes)]
        slots_per_pack = size // lanes
        packed = []
        for batch in range(0, blocks, slots_per_pack):
            f = [block_factor(q, t, omega, masks[j][b], secret[b])
                 for b in range(batch, min(blocks, batch + slots_per_pack)) for j in range(lanes)]
            packed.append(reduce_slot_pack(f + [1] * (size - len(f)), lanes, t))
        assert len(packed) == 2
        got = [(x * y * pow(omega, bodies[i % lanes] % q, t)) % t
               for i, (x, y) in enumerate(zip(*packed, strict=True))]
        expected = []
        for body, m in zip(bodies, masks, strict=True):
            phase = body + sum(a * b for a, b in zip((x for block in m for x in block), flat, strict=True))
            expected.append(pow(omega, phase % q, t))
        assert got == expected * slots_per_pack
    return {"random_seed": 186, "checked_packed_slots": size * fixtures,
            "blocks_per_fixture": blocks, "packs_per_fixture": 2}


def code_interval(word):
    magnitude = Fraction(abs(word), 1 << 40)
    assert magnitude < 130
    bound = term = Fraction(1)
    for j in range(1, 129):
        term *= magnitude / j
        bound += term
    remainder = (term * magnitude / 129) / (1 - magnitude / 130)

    def gain(exp):
        return (exp - 1) / (2 * (exp + 1))

    lo, hi = gain(bound), gain(bound + remainder)
    return (-hi, -lo) if word < 0 else (lo, hi)


def eval_poly(poly, z, t):
    y = 0
    for c in reversed(poly):
        y = (z * y + c) % t
    return y


def interpolate(xs, ys, t):
    known = {}
    for x, y in zip(xs, ys, strict=True):
        if x in known:
            assert known[x] == y
        known[x] = y
    poly = [0] * len(known)
    basis = [1]
    for x, y in known.items():
        factor = (y - eval_poly(poly[:len(basis)], x, t)) * pow(eval_poly(basis, x, t), -1, t) % t
        for i, b in enumerate(basis):
            poly[i] = (poly[i] + factor * b) % t
        last = 0
        for i, b in enumerate(basis):
            basis[i], last = (last - x * b) % t, b
        basis.append(last)
    while poly[-1] == 0 and len(poly) > 1:
        poly.pop()
    for x, y in known.items():
        assert eval_poly(poly, x, t) == y
    return poly


def exact_readout(q, t, omega, profile, qk, values):
    rows = [*qk["pairs"], qk["warmup"]]
    tails = [*values["pairs"], values["warmup"]]
    words, codes, intervals, residues = [], [], [], []
    for row in rows:
        for h, word in enumerate(row["new_gap_f40"]):
            qv, k0, k1 = (row[key][h] for key in ("query_f20", "previous_key_f20", "current_key_f20"))
            assert word == sum(a * (b - c) for a, b, c in zip(qv, k0, k1, strict=True))
            r = round(Fraction(q * center(profile["k"] * word, profile["q0"]), profile["q0"]))
            lo, hi = code_interval(word)
            code = round(GAIN_SCALE * lo)
            assert round(GAIN_SCALE * hi) == code
            words.append(word)
            codes.append(code)
            intervals.append((lo, hi))
            residues.append(r)

    polys, centered = [], []
    for h in range(8):
        xs = [pow(omega, r % q, t) for r in residues[h::8]]
        polys.append(interpolate(xs, [c % t for c in codes[h::8]], t))
        offset = (len(set(xs)) - 1) // 2
        shifted_codes = [c * pow(x, offset, t) % t for x, c in zip(xs, codes[h::8], strict=True)]
        centered.append((offset, interpolate(xs, shifted_codes, t)))
    errors = []
    for row_index, row in enumerate(tails):
        assert row["tokens"] == rows[row_index]["tokens"]
        for f, target in enumerate(row["real_target"]):
            numerator = 0
            for h in range(8):
                u, v = row["u"][h][f], row["v"][h][f]
                numerator += (u + v) * (GAIN_SCALE // 2) + (u - v) * codes[row_index * 8 + h]
            assert center(numerator, t) == numerator
            errors.append(abs(Fraction(numerator, 1 << 43) - Fraction(target)))
    max_error = max(errors)
    assert len(errors) == 2112 and max_error <= Fraction(1, 2000)

    def test_neighbors(chart):
        misses, witness = 0, None
        for idx, r in enumerate(residues):
            row, head = divmod(idx, 8)
            lo, hi = intervals[idx]
            shift, poly = chart[head]
            z = pow(omega, r % q, t)
            assert center(eval_poly(poly, z, t) * pow(z, -shift, t), t) == codes[idx]
            for offset in (-1, 1):
                shifted = r + offset
                assert abs(Fraction(shifted, q) - Fraction(words[idx], 1 << 46)) < PHASE_GATE
                z = pow(omega, shifted % q, t)
                code = center(eval_poly(poly, z, t) * pow(z, -shift, t), t)
                decoded = Fraction(code, GAIN_SCALE)
                error = max(decoded - hi, lo - decoded)
                if error > GAIN_GATE:
                    misses += 1
                    if witness is None:
                        witness = {
                            "tokens": rows[row]["tokens"], "head": head, "f40_word": words[idx],
                            "original_residue": r, "neighbor_residue": shifted,
                            "nominal_gain_code": codes[idx], "decoded_neighbor_code": code,
                            "gain_error_lower_bound_f30": floor(error * GAIN_SCALE),
                        }
        assert witness is not None
        return {"coefficient_sha256": sha256(json.dumps(chart, separators=(",", ":")).encode()).hexdigest(),
                "max_absolute_exponent_each_head": [max(shift, len(p) - 1 - shift) for shift, p in chart],
                "adjacent_gain_rejections": misses, "first_adjacent_witness": witness}

    return {"nominal_scalar_words_checked": len(words), "clear_features_checked": len(errors),
            "nominal_max_feature_error": str(max_error), "adjacent_cells_checked_per_chart": 2 * len(words),
            "ordinary": test_neighbors([(0, p) for p in polys]),
            "reciprocal": test_neighbors(centered)}


def deployment(readout, ingress, budget, character_trees):
    groups_per_ct = DEGREE // LANES
    packs = (BLOCKS + groups_per_ct - 1) // groups_per_ct
    local_depth, cross_depth = 6, 2
    assert groups_per_ct == 64 and packs == 4
    gain_degree = max(readout["max_absolute_exponent_each_head"])
    poly_depth = (gain_degree - 1).bit_length()
    top_cap = local_depth + cross_depth + poly_depth + 1
    relin = key_coeff_bytes(DEGREE, top_cap, top_cap + 1)
    rotation_caps = [top_cap - layer for layer in range(local_depth)]
    rotation_bytes = sum(key_coeff_bytes(DEGREE, cap, cap + 1) for cap in rotation_caps)
    bit_bank = (WIDTH * packs) * 2 * DEGREE * 8 * (top_cap + 1)
    first_rotation = key_coeff_bytes(DEGREE, rotation_caps[0], rotation_caps[0] + 1)
    assert ingress + relin + first_rotation > budget
    return {"value_ring_degree": DEGREE, "effective_mask_coordinates": BLOCKS * WIDTH,
            "block_slots_per_ciphertext": groups_per_ct, "factor_packs": packs,
            "unused_identity_block_slots": packs * groups_per_ct - BLOCKS,
            "ct_by_ct_product_count_before_readout": character_trees * (local_depth * packs + packs - 1),
            "phase_product_depth": local_depth + cross_depth,
            "minimum_depth_for_frozen_polynomial_degree": poly_depth, "modeled_top_q_cap": top_cap,
            "candidate_selector_ciphertext_coefficient_bytes": bit_bank,
            "maximum_cap_each_rotation_key": rotation_caps,
            "native_phase_rotation_key_coefficient_bytes": rotation_bytes,
            "native_maximum_relin_coefficient_bytes": relin,
            "ingress_plus_one_native_relin_bytes": ingress + relin,
            "ingress_plus_relin_and_first_rotation_bytes": ingress + relin + first_rotation,
            "omitted": ["ciphertext and key file headers", "public mask preparation",
                        "level and layout conversions in the value tail", "all online CPU costs"]}


def run():
    b178, b166, b168, qk, values = map(read_json, NAMES)
    q = b178["q_small"]
    assert b178["gomaxprocs"] == 2 and b178["fixture_sha256"] == b166["fixture_sha256"] == b168["fixture_sha256"]
    assert sha256((ROOT / "benchmarks" / NAMES[-1]).read_bytes()).hexdigest() == qk["b132_sha256"]
    assert values["value_frac"] == 13
    t, omega, k = split_field(q)
    algebra = packed_identity(q, t, omega)
    readout = exact_readout(q, t, omega, b166["phase_profile"], qk, values)
    roles = {"bgv_relin", "low_dense_to_sparse_q0", "bgv_trace_0", "bgv_trace_1"}
    source = sum(row["bytes"] for row in b166["draws"][0]["published_material"] if row["name"] in roles)
    bank = next(a["key_bank"]["bytes"] for a in b168["draws"][0] if a["arm"] == "shared_weighted")
    projected = sum(k["bytes"] for k in b178["blocks"][0]["published_keys"] if k["name"].startswith("project_"))
    inputs = [f"benchmarks/{n}" for n in NAMES]
    inputs.extend(("experiments/prime_character_return.py", "experiments/projected_trace_storage_screen.py",
                   "experiments/compact_periodic_gain_screen.py"))
    return {"schema": "mollu/batch-186/prime-character-return/v1",
            "source_sha256": {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in inputs},
            "protected_phase_modulus": q, "plaintext_field": t,
            "plaintext_multiplier": k, "root_of_order_q": omega,
            "checked_packing_identity": algebra, "nominal_and_adjacency": readout,
            "b168_complete_serialized_key_budget": bank, "actual_upstream_and_module_ingress_bytes": source + projected,
            "declared_schedule_cost": {
                name: deployment(readout[name], source + projected, bank, trees)
                for name, trees in (("ordinary", 1), ("reciprocal", 2))
            },
            "native_admission": False}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
