"""Exact finite prepared residual and energy capacity plus optimistic BGV sizing."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b219_small_field_receiver import fixture_bytes
from experiments.stories_b248_quadratic_prepared import Codec, centered, first_prime, product_exact, round_down_bits


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
ARCHIVE = BENCH / "batch-250-split-rms-energy.json"
BASELINE = BENCH / "batch-249-ckks-rms-energy-raw.json"
BASELINE_SHA = "f031ce62c2ad473c5ff7e8e60862bb5946d79a824640f8b0d9e43b0385fae3e8"
SPEC = ROOT / "research/batches/250-split-rms-energy-spec.md"
B170 = BENCH / "batch-170-residual-rms-fixture.json"
N, HEADS, FEATURES, LANES = 16384, 8, 64, 32
GATE, EPSILON = Fraction(1, 2000), Fraction(1, 100000)
PERIOD, MAX_PRIME_BITS = 2*N, 61
B249_FRAME_HEADERS = (334, 318)
B249_KEY_HEADERS = ((160, 176), (96, 112))
CKKS_Q, CKKS_P = (36028797017456641, 9007199253921793), 9007199252840449


def chart(sum_squares):
    return (sum_squares-9+64*EPSILON)/7


def exact_inputs():
    raw = fixture_bytes()
    b170 = strict_json(B170.read_bytes())
    records = []
    for row, ref in zip(strict_json(raw)["rows"], b170["pairs"], strict=True):
        require(row["tokens"] == ref["tokens"] and row["skip_target"] == ref["skip"], "B249 references")
        gains = [(h << 16)+l for h, l in zip(*row["gain"], strict=True)]
        features = []
        for f, ds in enumerate(row["differences"]):
            mean = row["mean"][f]+(row["skip_f13"][f] << 17)
            exact = Fraction(sum(g*d for g, d in zip(gains, ds, strict=True))+(mean << 16), 1 << 46)
            target = Fraction(row["projection_target"][f])+Fraction(row["skip_target"][f])
            features.append((ds, mean, exact, target))
        original_energy = Fraction(ref["model_energy"])
        rebuilt = sum(f[3]**2 for f in features)/64+EPSILON
        require(abs(rebuilt-original_energy) <= original_energy*Fraction(256, 1 << 52), "original B170 energy")
        energy = (64*original_energy-9)/7
        records.append((row["tokens"], gains, features, chart(sum(f[2]**2 for f in features)), energy))
    require(len(records) == LANES and all(len(r[2]) == FEATURES for r in records), "complete 2048-coordinate workload")
    return raw, records


def least_pair(width):
    largest = first_prime(isqrt(width-1)+1, PERIOD, 1)
    while largest is not None:
        smallest = largest-PERIOD
        while smallest > 1 and not prime64(smallest):
            smallest -= PERIOD
        if smallest > 1 and smallest*largest >= width:
            return smallest, largest
        largest = first_prime(largest+PERIOD, PERIOD, 1)
    raise ValueError("no selected split prime pair")


def integer_partials(gains, features, fg, fd):
    g = [round_down_bits(x, 33-fg) for x in gains]
    for ds, mean, exact, target in features:
        d = [round_down_bits(x, 13-fd) for x in ds]
        share = round_down_bits(mean, 33-fg-fd)
        yield [x*y+share for x, y in zip(g, d, strict=True)], exact, target


def quantize(records, fg, fd):
    fractional = fg+fd
    unit = 1 << fractional
    peaks = [0]*4
    errors = [Fraction(0)]*4
    worst = [None]*4
    chart_inside = True

    def record_error(i, error, tokens, f):
        if error > errors[i]:
            errors[i], worst[i] = error, {"tokens": tokens, "feature": f}

    for tokens, gains, features, exact_energy, model_energy in records:
        sum_squares = 0
        for f, (partials, exact, target) in enumerate(integer_partials(gains, features, fg, fd)):
            r = sum(partials)
            peaks[:3] = [max(peaks[0], *map(abs, partials)), max(peaks[1], abs(r)), max(peaks[2], r*r)]
            sum_squares += r*r
            record_error(0, abs(Fraction(r, unit)-exact), tokens, f)
            record_error(1, abs(Fraction(r, unit)-target), tokens, f)
        e = chart(Fraction(sum_squares, unit*unit))
        peaks[3] = max(peaks[3], abs(sum_squares-9*unit*unit))
        chart_inside &= -1 < e < 1
        record_error(2, abs(e-exact_energy), tokens, None)
        record_error(3, abs(e-model_energy), tokens, None)
    width = 1+2*max(peaks[1], peaks[3])
    passed = chart_inside and all(e <= GATE for e in errors)
    single = first_prime(width, PERIOD, 1) if passed else None
    pair = least_pair(width) if passed else None
    return {"gain_difference_bits": [fg, fd], "residual_fraction_bits": fractional,
            "absolute_peaks_partial_residual_square_energy": peaks, "needed_signed_two_state_width": width,
            "max_errors_residual_exact_model_energy_exact_model": [str(e) for e in errors], "worst": worst,
            "passes": passed, "chart_inside": chart_inside, "one_field": single, "two_fields": pair,
            "signed_capacity_known_for_all_intermediate_words": bool(single and (single-1)//2 >= max(peaks))}


def cost(q_bits, p_bits, fields, keys, residual_low=False):
    high, low = sum(q_bits), q_bits[0]
    hi_relin, hi_galois, lo_relin, lo_galois = keys
    ct_high = 3+(not residual_low)
    ct_low = 1+residual_low
    coeff_recurrent = fields*(4*ct_high+2*ct_low)*N*8
    header_recurrent = fields*(ct_high*B249_FRAME_HEADERS[0]+ct_low*B249_FRAME_HEADERS[1])
    bits_recurrent = fields*2*N*(ct_high*high+ct_low*low)
    coeff_keys = ((hi_relin+hi_galois)*6+(lo_relin+lo_galois)*2)*N*8
    header_keys = sum(x*h for x, h in zip(keys, sum(B249_KEY_HEADERS, ()), strict=True))
    bits_keys = N*(2*(hi_relin+hi_galois)*(high+p_bits)+(lo_relin+lo_galois)*(low+p_bits))
    raw_key, raw_recurrent = coeff_keys+header_keys, coeff_recurrent+header_recurrent
    tight_key, tight_recurrent = bits_keys//8+header_keys, bits_recurrent//8+header_recurrent
    raw_seed_savings = fields*3*(2*N*8-32)
    tight_seed_savings = fields*3*(N*high//8-32)
    return {"q_limb_bits": q_bits, "p_bits": p_bits, "serialized_seeded_key_coefficients": coeff_keys,
            "forecast_expanded_key_coefficient_bytes": 2*coeff_keys,
            "forecast_native_keys": raw_key, "forecast_native_recurrent": raw_recurrent,
            "forecast_native_first": raw_key+raw_recurrent,
            "tight_coefficients_keys": bits_keys//8, "tight_coefficients_recurrent": bits_recurrent//8,
            "forecast_tight_keys_with_headers": tight_key, "forecast_tight_recurrent_with_headers": tight_recurrent,
            "forecast_tight_first_with_headers": tight_key+tight_recurrent,
            "forecast_native_seeded_requests_recurrent": raw_recurrent-raw_seed_savings,
            "forecast_native_seeded_requests_first": raw_key+raw_recurrent-raw_seed_savings,
            "forecast_tight_seeded_requests_recurrent": tight_recurrent-tight_seed_savings,
            "forecast_tight_seeded_requests_first": tight_key+tight_recurrent-tight_seed_savings}


def phase_geometry(fields, energy_peak):
    t = max(fields)
    product_variance = t**4*N*16**2
    lower_noise_ceiling_radius = isqrt(78*product_variance-1)+1
    model_q_min = 2*lower_noise_ceiling_radius+1
    first_low_q = first_prime(t+1, PERIOD, 1)
    stage_min = model_q_min.bit_length()
    widths = [(b0, b1) for b0 in range(first_low_q.bit_length(), MAX_PRIME_BITS+1)
              for b1 in range(17, MAX_PRIME_BITS+1) if b0+b1 >= stage_min]
    require(widths, "two-limb optimistic bit-width enumeration")
    options = {}
    for name, key_caps, low in (("logarithmic", (1, 3, 0, 6), False), ("composed", (1, 2, 0, 0), False),
                                ("early_low_residual", (0, 0, 1, 9), True)):
        costs = (cost(bits, 17, len(fields), key_caps, low) for bits in widths)
        options[name] = min(costs, key=lambda r: (r["forecast_tight_recurrent_with_headers"],
                                                   r["forecast_tight_first_with_headers"], r["q_limb_bits"]))
        options[name]["native_rotations_per_field"] = 256 if name == "composed" else 9
    # Triangle diagnostic for the limiting normalized remainder contribution
    # per prime divided out, at the full dense ternary norm envelope.
    drop_terms = {"degree_one": t*(1+N)//2, "degree_two": t*(1+N+N*N)//2}
    return {"fields": fields, "product": fields[0] if len(fields) == 1 else fields[0]*fields[1],
            "field_bits": [f.bit_length() for f in fields], "energy_signed_headroom": (prod_fields(fields)-1)//2-energy_peak,
            "first_product_only_symbolic_q_floor": model_q_min, "first_tensor_min_total_q_bits": stage_min,
            "one_native_prime_meets_that_symb_bound": stage_min <= MAX_PRIME_BITS,
            "dense_drop_remainder_diagnostics": drop_terms,
            "optimistic": options}


def prod_fields(fields):
    return fields[0] if len(fields) == 1 else fields[0]*fields[1]


def split_slot_order(n):
    return [((sign*pow(5, j, 2*n)) % (2*n)-1)//2 for sign in (1, -1) for j in range(n//2)]


def ring_fold(poly, exponent):
    n = len(poly)
    rotated = [0]*n
    for i, x in enumerate(poly):
        wraps, j = divmod(i*exponent, n)
        rotated[j] = -x if wraps % 2 else x
    return [x+y for x, y in zip(poly, rotated, strict=True)]


def encode_in_slot_order(codec, order, values):
    unsorted = [(0, 0)]*len(order)
    for i, word in zip(order, values, strict=True):
        unsorted[i] = word, 0
    return codec.encode(unsorted)


def largest_ntt_prime(bits, excluded=()):
    candidate = ((1 << bits)-2)//PERIOD*PERIOD+1
    while candidate >= 1 << (bits-1):
        if candidate not in excluded and prime64(candidate):
            return candidate
        candidate -= PERIOD
    raise ValueError("no candidate at requested width")


def canonical_early_drop_probe(case, geometry, data):
    """Clean centered residual lift after an early drop at the priced widths."""
    bits = geometry["optimistic"]["early_low_residual"]["q_limb_bits"]
    q0 = largest_ntt_prime(bits[0])
    dropped = largest_ntt_prime(bits[1], (q0,))
    require(q0*dropped >= geometry["first_product_only_symbolic_q_floor"], "explicit optimistic high modulus")
    fg, fd = case["gain_difference_bits"]
    unit = 1 << (fg+fd)
    residual = [[sum(p) for p, _, _ in integer_partials(g, features, fg, fd)] for _, g, features, _, _ in data]
    energy = [sum(r*r for r in row)-9*unit*unit for row in residual]
    order = split_slot_order(N)
    fields = []
    for t in geometry["fields"]:
        codec = Codec(N, t, 1)
        scale = pow(dropped, -1, t)
        input_slots = [scale*residual[q][f] for _ in range(HEADS) for f in range(FEATURES) for q in range(LANES)]
        encoded = encode_in_slot_order(codec, order, input_slots)
        square = product_exact(encoded, encoded, [0]*N)
        folded = square
        for shift in (32, 64, 128, 256, 512, 1024):
            folded = ring_fold(folded, pow(5, shift, 2*N))
        folded[0] -= centered(9*unit*unit*scale*scale, t)
        targets = [x*scale*scale % t for x in energy]
        clean = codec.evaluate(folded)
        require([clean[i][0] for i in order] == targets*(N//LANES), "exact full-ring energy from the canonical residual")
        wrapped = [centered(x, q0) for x in folded]
        values = codec.evaluate(wrapped)
        missed = [i for i in range(LANES) if values[order[i]][0] != targets[i]]
        fields.append({"field": t, "after_drop_scale": scale, "q0": q0, "dropped_prime": dropped,
                       "zero_error_canonical_square_peak": max(map(abs, square)),
                       "zero_error_canonical_energy_peak": max(map(abs, folded)),
                       "wrapped_energy_coefficients": sum(x != y for x, y in zip(folded, wrapped, strict=True)),
                       "wrong_query_field_energies": len(missed),
                       "first_wrong_query": {"tokens": data[missed[0]][0], "expected": targets[missed[0]],
                                             "actual": values[order[missed[0]]][0]} if missed else None})
    return fields


def toy():
    # Two rows, two head panels, two features, one query. These synthetic
    # values exercise phase-independent encoding, both folds and final CRT.
    g, d, m = [2,-3, 6,1, -2,3, 1,4], [7,9, -3,1, 2,-2, 14,8], [1,-2]*4
    expected_r = [sum(g[i]*d[i]+m[i] for i in range(f, 8, 2)) for f in (0, 1)]
    expected_e = sum(r*r for r in expected_r)-9
    primes = (97, 113)
    outputs = []
    for t in primes:
        codec = Codec(8, t, 1)
        order = split_slot_order(8)

        def read(poly):
            unsorted = codec.evaluate(poly)
            return [unsorted[i][0] for i in order]

        a, b, mean = [encode_in_slot_order(codec, order, v) for v in (g, d, m)]
        tensor = product_exact(a, b, mean)
        residual_poly = ring_fold(ring_fold(tensor, pow(5, 2, 16)), 15)
        squared = product_exact(residual_poly, residual_poly, [0]*8)
        energy_poly = ring_fold(squared, 5)
        energy_poly[0] -= 9
        r, energy = read(residual_poly), read(energy_poly)
        require(r == [x % t for x in expected_r]*4 and energy == [expected_e % t]*8, "toy evaluator folds")
        outputs.append([r[0], r[1], energy[0]])
    modulus = prod_fields(primes)
    result = [centered(sum(v*(modulus//p)*pow(modulus//p, -1, p) for v, p in zip(column, primes, strict=True)), modulus)
              for column in zip(*outputs, strict=True)]
    require(result == expected_r+[expected_e], "trusted toy two-state CRT decode")
    return {"n": 8, "fields": primes, "nested_fold_residues": outputs, "signed_release": result}


def baseline_inventory(path, model, fixture_sha):
    require(file_sha256(path) == BASELINE_SHA, "pinned native B249 receipt hash")
    raw = strict_json(path.read_bytes())
    require(tuple(raw["q"]) == CKKS_Q and raw["p"] == [CKKS_P] and raw["ring_degree"] == N
            and raw["fixture_sha256"] == fixture_sha and raw["b170_sha256"] == file_sha256(B170)
            and raw["passed"] and raw["public_key_bytes"] == 0, "observed B249 basis and application fixtures")
    totals = []
    for draw in raw["draws"]:
        frames = [*draw["request"], draw["residual_frame"], draw["energy_frame"]]
        keys = draw["evaluation_keys"]
        caps = [(x["q_level"], x["p_level"], x["rows"], x["galois_element"]) for x in keys]
        want = [(1, 0, 2, 0), *((1, 0, 2, g) for g in (24577, 16385, 32767)),
                *((0, 0, 1, pow(5, r, PERIOD)) for r in (32, 64, 128, 256, 512, 1024))]
        require(draw["passed"] and caps == want and draw["residual"]["level"] == 1 and draw["energy"]["level"] == 0
                and len(frames) == 5, "original B249 both-state native deployment")
        k = sum(x["seeded_wire"]["native_bytes"] for x in keys)
        c = sum(x["native_bytes"] for x in frames)
        kt = sum(x["seeded_wire"]["tight_with_native_headers_bytes"] for x in keys)
        ct = sum(x["tight_with_native_headers_bytes"] for x in frames)
        require((k, c, kt, ct) == (model["forecast_native_keys"], model["forecast_native_recurrent"],
                                      model["forecast_tight_keys_with_headers"], model["forecast_tight_recurrent_with_headers"]),
                "native B249 recorded/reconstructed prices")
        totals.append({"draw": draw["draw"], "actual_native_keys": k, "actual_native_recurrent": c,
                       "actual_native_first": k+c, "observed_tight_keys_with_headers": kt,
                       "observed_tight_recurrent_with_headers": ct})
    require(len(totals) == 2, "both independent B249 key draws")
    return {"sha256": BASELINE_SHA, "compiled_source": raw["source_revision"], "q": raw["q"], "p": raw["p"], "draws": totals}


def replay(b249_path):
    raw, data = exact_inputs()
    rows = [quantize(data, g, d) for g in range(9, 14) for d in range(9, 14)]
    eligible = [row for row in rows if row["passes"]]
    require(eligible, "no clear quantizer passes both frozen gates")
    high = min(eligible, key=lambda r: (r["one_field"], r["gain_difference_bits"]))
    pair = min(eligible, key=lambda r: (r["two_fields"][1], r["gain_difference_bits"]))
    comparison_bits = tuple(x.bit_length() for x in CKKS_Q), CKKS_P.bit_length()
    incumbent = cost(*comparison_bits, 1, (1, 3, 0, 6))
    fixture_sha = sha256(raw).hexdigest()
    native = baseline_inventory(b249_path, incumbent, fixture_sha)
    single_geometry = phase_geometry((high["one_field"],), high["absolute_peaks_partial_residual_square_energy"][3])
    dual_geometry = phase_geometry(pair["two_fields"], pair["absolute_peaks_partial_residual_square_energy"][3])
    return {"schema": "mollu/batch-250/split-rms-energy-exact/v1", "fixture_sha256": fixture_sha,
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p) for p in (SPEC, Path(__file__), B170)},
            "scope": "prepared residual and independent final signed RMS energy", "passed_quantizers": len(eligible),
            "fixed_catalog": rows, "best_one": high, "best_two": pair,
            "single_field": single_geometry, "two_fields": dual_geometry,
            "canonical_early_drop_witnesses": canonical_early_drop_probe(high, single_geometry, data)
            + canonical_early_drop_probe(pair, dual_geometry, data),
            "b249_native_receipt": native, "b249_native_inventory": incumbent,
            "cheaper_key_ckks_forecast": cost(*comparison_bits, 1, (1, 2, 0, 0)),
            "toy": toy()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--b249", type=Path, default=BASELINE)
    args = parser.parse_args()
    result = json.dumps(replay(args.b249), indent=2, sort_keys=True, allow_nan=False)+"\n"
    if args.verify:
        require(ARCHIVE.read_text() == result, "B250 exact replay")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
