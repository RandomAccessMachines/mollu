"""Exact torus and split-field checks for the B184 periodic gain interface."""

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from statistics import median

from experiments.projected_trace_storage_screen import prime64


ROOT = Path(__file__).resolve().parents[1]
QK_FIXTURE = "benchmarks/batch-154-projection-fixture.json"
VALUE_FIXTURE = "benchmarks/batch-132-terminal-packed-attention-fixture.json"
B166 = "benchmarks/batch-166-projected-full-raw.json"
B168 = "benchmarks/batch-168-shared-weighted-comparison-raw.json"
B178 = "benchmarks/batch-178-module-sign-raw.json"
B178_REPLAY = "benchmarks/batch-178-module-sign-replay.json"
SOURCE_FILENAMES = (QK_FIXTURE, VALUE_FIXTURE, B166, B168, B178, B178_REPLAY,
                    "experiments/quantized/stories_module_sign_return_test.go",
                    "experiments/compact_periodic_gain_screen.py", "experiments/projected_trace_storage_screen.py",
                    "experiments/periodic_state_screen.py",
                    "research/batches/184-periodic-state-spec.md", "research/batches/184-odd-field-free-cell-spec.md")
PHASE_ERROR = Fraction(1, 1 << 19)  # 2^-13 in gap units, divided by period 64.
VALUE_GATE = Fraction(1, 2000)
GAIN_GATE = Fraction(9, 100000)
TORUS_SCALE = 1 << 62
FIELD_SCALE = 1 << 30


def read(path):
    return json.loads((ROOT / path).read_text())


def digest(path):
    return sha256((ROOT / path).read_bytes()).hexdigest()


def floor(x):
    return x.numerator // x.denominator


def ceil(x):
    return -floor(-x)


def nearest(x):
    q, r = divmod(x.numerator, x.denominator)
    d = x.denominator
    return q + int(2 * r > d or (2 * r == d and q % 2))


def center(x, q):
    return (x + q // 2) % q - q // 2


def exp_bounds(x, terms):
    assert 0 <= x < terms + 2
    lower = term = Fraction(1)
    for j in range(1, terms + 1):
        term = term * x / j
        lower += term
    tail = (term * x / (terms + 1)) / (1 - x / (terms + 2))
    return lower, lower + tail


def exp_to_gain(e):
    return (e - 1) / (2 * (e + 1))


@dataclass(frozen=True)
class Gap:
    word: int
    query: int
    head: int
    tokens: tuple
    turns: Fraction
    targets: tuple

    def id(self):
        return {"tokens": self.tokens, "query": self.query, "head": self.head, "f40": self.word}

    def code_interval(self):
        lo, hi = self.targets
        outer = (ceil(TORUS_SCALE * (lo - GAIN_GATE)), floor(TORUS_SCALE * (hi + GAIN_GATE)))
        inner = (ceil(TORUS_SCALE * (hi - GAIN_GATE)), floor(TORUS_SCALE * (lo + GAIN_GATE)))
        assert outer == inner
        return outer


def gap_data(packet, profile):
    gaps = []
    q, k = profile["q0"], profile["k"]
    for j, row in enumerate(packet):
        for h, word in enumerate(row["new_gap_f40"]):
            u, v, w = (row[name][h] for name in ("query_f20", "previous_key_f20", "current_key_f20"))
            assert word == sum(x * (y - z) for x, y, z in zip(u, v, w, strict=True))
            targets = tuple(exp_to_gain(x) for x in exp_bounds(Fraction(abs(word), 1 << 40), 128))
            if word < 0:
                targets = (-targets[1], -targets[0])
            turns = Fraction(center(k * word, q), q)
            gaps.append(Gap(word, j, h, tuple(row["tokens"]), turns, targets))
    return gaps


def addresses(gap, length, mode, component_cells):
    a = 2 * length * gap.turns
    if mode == "nominal":
        return range(nearest(a), nearest(a) + 1)
    uncertainty = 2 * length * PHASE_ERROR
    if mode == "ideal_final_round":
        return range(nearest(a - uncertainty), nearest(a + uncertainty) + 1)
    assert mode == "component_box"
    return range(ceil(a - uncertainty - component_cells), floor(a + uncertainty + component_cells) + 1)


def admit_chart(gaps, length, mode, component_cells):
    intervals = {}
    for gap in gaps:
        lo, hi = gap.code_interval()
        for address in addresses(gap, length, mode, component_cells):
            half, index = divmod(address % (2 * length), length)
            interval = (-hi, -lo) if half else (lo, hi)
            place = (gap.head, index)
            if place not in intervals:
                intervals[place] = (interval[0], (gap, address), interval[1], (gap, address))
                continue
            v_lo, id_lo, v_hi, id_hi = intervals[place]
            if interval[0] > v_lo:
                v_lo, id_lo = interval[0], (gap, address)
            if interval[1] < v_hi:
                v_hi, id_hi = interval[1], (gap, address)
            intervals[place] = (v_lo, id_lo, v_hi, id_hi)
            if v_lo > v_hi:
                return {"admitted": False, "head": gap.head, "anti_periodic_cell": index,
                        "required_minimum_code": v_lo, "required_maximum_code": v_hi,
                        "lower_band_witness": dict(id_lo[0].id(), signed_address=id_lo[1]),
                        "upper_band_witness": dict(id_hi[0].id(), signed_address=id_hi[1])}
    return {"admitted": True, "constrained_head_cells": len(intervals)}


def signed_rotate(values, modulus):
    return (-values[-1] % modulus, *values[:-1])


def torus_orbit_check():
    """Exhaustively count small derivative modules without using the chain proof."""
    n, modulus = 4, 4
    eligible = 0
    for table in product(range(modulus), repeat=n):
        if all(2 * v % modulus == 0 for v in table):
            continue
        eligible += 1
        derivative = tuple((x - y) % modulus for x, y in zip(signed_rotate(table, modulus), table, strict=True))
        span = {(0,) * n}
        for _ in range(n):
            span = {tuple((x + c * y) % modulus for x, y in zip(v, derivative, strict=True))
                    for v in span for c in range(modulus)}
            derivative = signed_rotate(derivative, modulus)
        doubled = {tuple(2 * x % modulus for x in row) for row in span}
        assert len(span) == len(doubled) * (1 << n)
    assert eligible == modulus**n - 2**n
    return {"modulus": modulus, "half_width": n, "eligible_tables_checked": eligible,
            "derivative_module_minimum_word_generators": n}


def root_of_unity(t, length):
    assert (t - 1) % (2 * length) == 0
    for g in range(2, 100):
        root = pow(g, (t - 1) // (2 * length), t)
        if pow(root, length, t) == t - 1:
            assert pow(root, 2 * length, t) == 1
            return root
    raise ValueError("could not find an exact root of order 2L")


def field_selector_check():
    p, length = 97, 8
    root = root_of_unity(p, length)
    bits = (1, 0, 0, 0, 1, 0)
    bodies = (2, -3)
    masks = ((2, 11, -1, 4, 3, 7), (1, -4, 3, 9, -8, 0))
    state = [pow(root, b, p) for b in bodies]
    for first in range(0, len(bits), 3):
        for j, mask in enumerate(masks):
            factor = 1 + sum(bits[k] * (pow(root, mask[k], p) - 1) for k in range(first, first + 3))
            state[j] = state[j] * factor % p
    phases = [(b + sum(x * a for x, a in zip(bits, mask, strict=True))) % (2 * length)
              for b, mask in zip(bodies, masks, strict=True)]
    assert state == [pow(root, u, p) for u in phases] and state[0] != state[1]
    assert all(pow(root, u + length, p) == -code % p for u, code in zip(phases, state, strict=True))
    return {"field": p, "half_width": length, "independent_lane_phases": phases,
            "compressed_state_field_words": len(state), "codes": state,
            "lookup": "single character, not sigmoid"}


def field_chart(length):
    precision = 1 << 120
    e_lo, e_hi = exp_bounds(Fraction(32, length), 32)
    ratio_lo, ratio_hi = floor(e_lo * precision), ceil(e_hi * precision)
    low = high = precision
    short = []
    for _ in range(length // 2 + 1):
        a = nearest(FIELD_SCALE * exp_to_gain(Fraction(low, precision)))
        b = nearest(FIELD_SCALE * exp_to_gain(Fraction(high, precision)))
        assert a == b
        short.append(a)
        low = low * ratio_lo // precision
        high = -(-high * ratio_hi // precision)
    return short + short[1:-1][::-1]


def ntt(values, inverse_root, p):
    data = list(values)
    n = len(data)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            data[i], data[j] = data[j], data[i]
    width = 2
    while width <= n:
        step = pow(inverse_root, n // width, p)
        for start in range(0, n, width):
            omega = 1
            for i in range(start, start + width // 2):
                j = i + width // 2
                left, right = data[i], data[j] * omega % p
                data[i], data[j] = (left + right) % p, (left - right) % p
                omega = omega * step % p
        width *= 2
    return data


def check_chart_spectrum(table, t):
    length = len(table)
    assert prime64(t)
    root = root_of_unity(t, length)
    adjusted = [a * pow(root, -j, t) % t for j, a in enumerate(table)]
    inverse_spectrum = ntt(adjusted, pow(root, -2, t), t)
    restored = ntt(inverse_spectrum, pow(root, 2, t), t)
    assert restored == [length * a % t for a in adjusted]
    largest = max(min(j, 2 * length - j) for j in range(1, 2 * length, 2) if inverse_spectrum[j // 2])
    signed_frequency = largest if inverse_spectrum[largest // 2] else -largest
    direct = sum(c * pow(root, -signed_frequency * a, t) for a, c in enumerate(table)) % t
    assert direct == inverse_spectrum[(signed_frequency % (2 * length)) // 2] and direct != 0
    depth = (largest - 1).bit_length()
    return {"field": t, "root_of_order_2l": root, "occupied_odd_modes": sum(bool(c) for c in inverse_spectrum),
            "largest_occupied_signed_frequency": largest,
            "direct_dot_value_at_reported_signed_frequency": direct, "direct_dot_signed_frequency": signed_frequency,
            "exact_reciprocal_pair_readout_depth_floor": depth,
            "spectrum_sha256_u64le": sha256(b"".join(x.to_bytes(8, "little") for x in inverse_spectrum)).hexdigest()}


def field_code(table, address):
    half, index = divmod(address % (2 * len(table)), len(table))
    return (-1 if half else 1) * table[index]


def check_value_output(gaps, values, table, t):
    n = len(table)
    assert len(gaps) == 8 * len(values)
    nominal_error = interval_error = numerator_abs = Fraction(0)
    single_round_witness = {}
    lower_bound_witness = Fraction(0)
    gains = []
    for gap in gaps:
        nominal = field_code(table, nearest(2 * n * gap.turns))
        gains.append(nominal)
        nominal_error = max(nominal_error, *(abs(Fraction(nominal, FIELD_SCALE) - g) for g in gap.targets))
        for address in addresses(gap, n, "ideal_final_round", 0):
            value = Fraction(field_code(table, address), FIELD_SCALE)
            interval_error = max(interval_error, *(abs(value - g) for g in gap.targets))
            new_lower_bound = max(gap.targets[0] - value, value - gap.targets[1])
            if new_lower_bound > lower_bound_witness:
                lower_bound_witness = new_lower_bound
                single_round_witness = dict(gap.id(), address=address, code_f30=int(value * FIELD_SCALE))

    error = Fraction(0)
    for q, row in enumerate(values):
        assert all(g.tokens == tuple(row["tokens"]) for g in gaps[8 * q:8 * q + 8])
        for j, target in enumerate(row["real_target"]):
            term = 0
            for h in range(8):
                u, v = row["u"][h][j], row["v"][h][j]
                term += (u + v) * (FIELD_SCALE // 2) + (u - v) * gains[8 * q + h]
            assert term == center(term, t)
            numerator_abs = max(numerator_abs, abs(term))
            error = max(error, abs(Fraction(term, 1 << 43) - Fraction(target)))
    return {"gains_checked": len(gaps), "features_checked": 64 * len(values), "max_abs_f43_numerator": int(numerator_abs),
            "max_nominal_gain_error_enclosure_f60": ceil((1 << 60) * nominal_error),
            "max_single_final_round_gain_error_enclosure_f60": ceil((1 << 60) * interval_error),
            "single_final_round_witness": dict(single_round_witness, gain_error_lower_f60=floor((1 << 60) * lower_bound_witness)),
            "max_feature_error_exact": str(error), "passes_nominal_gain_gate": nominal_error <= GAIN_GATE,
            "passes_single_final_round_gain_gate": interval_error <= GAIN_GATE,
            "passes_nominal_feature_gate": error <= VALUE_GATE}


def interpolate(xs, ys, t):
    """Newton divided differences converted to ascending monomial coefficients."""
    diff = list(ys)
    for d in range(1, len(xs)):
        for j in range(len(xs) - 1, d - 1, -1):
            diff[j] = (diff[j] - diff[j - 1]) * pow(xs[j] - xs[j - d], -1, t) % t
    coeffs = [diff[-1]]
    for j in range(len(xs) - 2, -1, -1):
        moved = [(-xs[j] * v) % t for v in coeffs] + [0]
        moved[0] = (moved[0] + diff[j]) % t
        for k, c in enumerate(coeffs):
            moved[k + 1] = (moved[k + 1] + c) % t
        coeffs = moved
    return coeffs


def free_cells(gaps, length):
    accepted = [{} for _ in range(8)]
    for gap in gaps:
        lo, hi = gap.code_interval()
        for raw in addresses(gap, length, "ideal_final_round", 0):
            half, a = divmod(raw % (2 * length), length)
            left, right = (-hi, -lo) if half else (lo, hi)
            old_left, old_right = accepted[gap.head].get(a, (left, right))
            accepted[gap.head][a] = (max(old_left, left), min(old_right, right))
    codes = []
    for head in accepted:
        table = {}
        for a, (lo, hi) in sorted(head.items()):
            left, right = -(-lo // (1 << 32)), hi // (1 << 32)
            assert left <= right
            table[a] = (left + right) // 2
        codes.append(table)
    return codes


def field_readout(poly, z, t):
    offset, coeffs = poly
    value, square = 0, z * z % t
    for c in reversed(coeffs):
        value = (value * square + c) % t
    return center(value * pow(z, -offset, t), t)


def free_cell_field_screen(gaps, qk, values, length, t, upstream, key_budget):
    root = root_of_unity(t, length)
    codes = free_cells(gaps, length)
    polys = []
    for head in codes:
        d = len(head) if len(head) % 2 else len(head) - 1
        xs = [pow(root, 2 * a, t) for a in head]
        ys = [v * pow(root, d * a, t) % t for a, v in head.items()]
        assert len(xs) == len(set(xs)) and d % 2 == 1
        poly = (d, interpolate(xs, ys, t))
        for a, v in head.items():
            z = pow(root, a, t)
            assert field_readout(poly, z, t) == v and field_readout(poly, -z, t) == -v
        polys.append(poly)
    maximum_exponents = [max(abs(2 * j - d) for j, c in enumerate(coeffs) if c) for d, coeffs in polys]
    readout_depth = (max(maximum_exponents) - 1).bit_length()
    code_intervals = []
    max_gain_error = Fraction(0)
    for gap in gaps:
        opts = [field_readout(polys[gap.head], pow(root, a, t), t) for a in addresses(gap, length, "ideal_final_round", 0)]
        code_intervals.append((min(opts), max(opts)))
        max_gain_error = max(max_gain_error, *(abs(Fraction(u, FIELD_SCALE) - v) for u in opts for v in gap.targets))
    assert max_gain_error <= GAIN_GATE

    assert [x["tokens"] for x in qk["pairs"] + [qk["warmup"]]] == [x["tokens"] for x in values]
    max_feature_error = max_numerator = Fraction(0)
    for index, row in enumerate(values):
        for j, target in enumerate(row["real_target"]):
            lo = hi = 0
            for h, (c_lo, c_hi) in enumerate(code_intervals[8 * index:8 * index + 8]):
                u, v = row["u"][h][j], row["v"][h][j]
                terms = ((u + v) * (FIELD_SCALE // 2) + (u - v) * c for c in (c_lo, c_hi))
                a, b = sorted(terms)
                lo += a
                hi += b
            assert lo == center(lo, t) and hi == center(hi, t)
            max_numerator = max(max_numerator, abs(lo), abs(hi))
            max_feature_error = max(max_feature_error, *(abs(Fraction(c, 1 << 43) - Fraction(target)) for c in (lo, hi)))
    assert max_feature_error <= VALUE_GATE

    blocks, lanes = 229, 256
    initialization_depth = (blocks - 1).bit_length()
    initial_level = initialization_depth + readout_depth + 1
    relin_level = initial_level - 1
    profiles = []
    for n, cap in ((4096, 106), (8192, 214), (16384, 430), (32768, 868)):
        qP_lower_log2 = 46 + (initial_level + 1) * n.bit_length()
        bit_records = 3 * -(-blocks // (n // lanes))
        relin_bytes = 2 * n * 8 * (relin_level + 1) * (relin_level + 2)
        profiles.append({"degree": n, "partly_padded_issued_bit_ciphertexts": bit_records,
                         "bit_ciphertext_bank_coeff_bytes_at_initial_level": bit_records * 2 * n * 8 * (initial_level + 1),
                         "first_rescale_relin_coeff_bytes": relin_bytes,
                         "ingress_plus_first_rescale_relin_bytes": upstream + relin_bytes,
                         "one_relin_plus_ingress_over_B168": upstream + relin_bytes > key_budget,
                         "strict_modulus_lower_log2": qP_lower_log2,
                         "Category_128_ordinary_reference_log2": cap, "exceeds_modulus_screen": qP_lower_log2 >= cap})
    assert all(p["one_relin_plus_ingress_over_B168"] or p["exceeds_modulus_screen"] for p in profiles)
    return {"checked_nominal_and_enclosed_gain_addresses": sum(map(len, codes)),
            "checked_features_including_warmup": sum(len(row["real_target"]) for row in values),
            "maximum_possible_f43_feature_numerator": int(max_numerator),
            "uniform_ideal_final_round_max_gain_error_enclosure_f60": ceil((1 << 60) * max_gain_error),
            "uniform_ideal_final_round_max_feature_error_exact": str(max_feature_error),
            "per_head_independent_cells": list(map(len, codes)),
            "per_head_maximum_abs_laurent_exponent": maximum_exponents,
            "per_head_chart_coefficient_sha256": sha256(json.dumps(polys, separators=(",", ":")).encode()).hexdigest(),
            "exact_balanced_character_tree_depth": initialization_depth,
            "declared_laurent_polynomial_read_depth": readout_depth,
            "declared_wide_value_product_depth": 1, "initial_level": initial_level,
            "first_rescale_relin_level": relin_level, "structural_profiles": profiles}


def cost_screen(length, b178, b168, spectrum):
    lanes, lwe_dimension, block_width, glwe_rank, stock_degree = 256, 687, 3, 3, 512
    material = [{i["name"]: i["bytes"] for i in b["published_keys"]} for b in b178["blocks"]]
    assert all(row == material[0] for row in material)
    keys = material[0]
    upstream = sum(size for name, size in keys.items() if name != "stock_uint2_brk" and not name.startswith("destination_"))
    stock_bank = keys["stock_uint2_brk"]
    per_cell = lwe_dimension * (glwe_rank + 1)**2 * 8
    assert stock_bank == 40 + stock_degree * per_cell
    serial = read(B178_REPLAY)
    budget = serial["b168_complete_weighted_projection"]
    incumbent = [next(a for a in d if a["arm"] == "shared_weighted") for d in b168["draws"]]
    assert all(a["key_bank"]["bytes"] == budget["serialized_keys"] for a in incumbent)
    assert median(row["packet"]["online_process_cpu_ns"] for row in incumbent) == budget["median_cpu_ns"]
    relin_level = spectrum["exact_reciprocal_pair_readout_depth_floor"] - 1
    return {"B168_complete_projection_budget": budget, "B178_protected_ingress_serialized_bytes": upstream,
            "B178_sampled_max_gap_error_original_256": serial["original_256_max_gap_error"],
            "full_wide_weighted_return_serialized_bytes": None,
            "torus_minimum_live_plaintext_state_words_joint": lanes * length,
            "torus_minimum_live_plaintext_state_bytes_joint": lanes * length * 8,
            "direct_enlarged_rank_three_brk_alone_serialized_bytes": 40 + length * per_cell,
            "stock_brk_once_serialized_bytes": stock_bank,
            "stock_extended_chunks_per_lane": length // stock_degree,
            "stock_extended_interior_external_products_all_lanes":
                (lwe_dimension - 2 * block_width) * (length // stock_degree) * lanes,
            "stock_512_sign_serial_repetition_diagnostic_cpu_ns": int(serial["serial_256_diagnostic_pbs_only_model_ns"]),
            "reciprocal_pair_readout_first_relin_after_rescale_level": relin_level,
            "reciprocal_pair_readout_one_P_relin_at_declared_level_coeff_bytes":
                2 * 16384 * (relin_level + 1) * (relin_level + 2) * 8}


def main():
    qk, values, b166, b168, b178 = [read(k) for k in (QK_FIXTURE, VALUE_FIXTURE, B166, B168, B178)]
    assert digest(QK_FIXTURE) == b166["fixture_sha256"] == b168["fixture_sha256"] == b178["fixture_sha256"]
    assert digest(VALUE_FIXTURE) == qk["b132_sha256"] and values["value_frac"] == 13
    profile = b166["phase_profile"]
    assert profile["q0"] == b178["q_source"] == profile["k"] * profile["t"] + profile["remainder"]
    assert len(qk["pairs"]) == len(values["pairs"]) == 32
    main_gaps, warmup = [gap_data(p, profile) for p in (qk["pairs"], [qk["warmup"]])]
    gaps = main_gaps + warmup
    for h in range(8):
        assert any((lo > 0 or hi < 0) and -(1 << 63) < lo <= hi < 1 << 63
                   for g in gaps if g.head == h for lo, hi in (g.code_interval(),))
    modes = ("nominal", "ideal_final_round", "component_box")
    scan = {mode: [] for mode in modes}
    for length in (1 << h for h in range(6, 17)):
        for mode in modes:
            scan[mode].append(dict(admit_chart(gaps, length, mode, 115), half_width=length))
    first = next(row["half_width"] for row in scan["nominal"] if row["admitted"])
    chart = field_chart(first)
    spectrum = check_chart_spectrum(chart, profile["t"])
    costs = cost_screen(first, b178, b168, spectrum)
    alternate = free_cell_field_screen(gaps, qk, values["pairs"] + [values["warmup"]], first, profile["t"],
                                      costs["B178_protected_ingress_serialized_bytes"],
                                      costs["B168_complete_projection_budget"]["serialized_keys"])
    report = {"schema": "mollu/batch-184/periodic-state-screen/v1",
              "source_sha256": {name: digest(name) for name in SOURCE_FILENAMES},
              "protected_profile": {"transport_basis": [b178["q_small"], b178["aux_p"]], "original_alignment": profile,
                                    "phase_guard_turns": str(PHASE_ERROR), "short_key_weight_limit": 229,
                                    "torus_centered_gain_scale": TORUS_SCALE, "gain_error_budget": str(GAIN_GATE)},
              "address_scan": scan, "first_nominally_admitted_half_width": first,
              "exact_torus_derivative_check": torus_orbit_check(), "exact_split_field_selector_check": field_selector_check(),
              "canonical_split_field_gain": {"spectrum": spectrum,
                                             "packet": check_value_output(main_gaps, values["pairs"], chart, profile["t"]),
                                             "warmup": check_value_output(warmup, [values["warmup"]], chart, profile["t"])},
              "free_cell_split_field_gain": alternate,
              "cost_screen": costs}
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
