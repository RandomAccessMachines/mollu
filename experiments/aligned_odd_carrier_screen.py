"""B204 exact torus alignment and first paid-value algebra replay."""

import argparse
import json
from fractions import Fraction
from math import gcd, isqrt, prod

from experiments.periodic_state_screen import (
    B166, B168, B178, QK_FIXTURE, ROOT, VALUE_FIXTURE, ceil, center, digest, floor, gap_data, nearest, read,
)
from experiments.projected_trace_storage_screen import prime64
from experiments.taylor_weighted_return_screen import (
    DELTA, DYADIC, GADGET_STEP, guard, taylor_intervals, two_gain_codes,
)


S, TORUS = 2**18, 2**64
B197 = "benchmarks/batch-197-shared-mask-cohort.json"
B199 = "benchmarks/batch-199-low-code-rotation-raw.json"
B201 = "benchmarks/batch-201-weighted-return.json"
SPEC = "research/batches/204-aligned-odd-carrier-spec.md"
ARCHIVE = "benchmarks/batch-204-aligned-odd-carrier.json"


def code_at(cells, bound):
    lo, hi = bound[abs(cells)][0]
    if cells < 0:
        lo, hi = -hi, -lo
    return two_gain_codes(lo, hi)


def first_aligned_prime(minimum, exclude=()):
    m = max(1, -(-(minimum - 1) // S))
    while True:
        t = m * S + 1
        if t not in exclude and prime64(t):
            return t
        m += 1


def actual_inputs():
    fixture, values, profile = map(read, (QK_FIXTURE, VALUE_FIXTURE, B166))
    gaps = gap_data([*fixture["pairs"], fixture["warmup"]], profile["phase_profile"])
    rows = [*values["pairs"], values["warmup"]]
    assert len(gaps) == 8 * len(rows) == 264
    for i, row in enumerate(rows):
        assert all(g.tokens == tuple(row["tokens"]) for g in gaps[8*i:8*i+8])
    return gaps, rows


def clear_packet(gaps, rows, support, bounds, radius):
    # Each per-query/head interval is drawn from the same guard as B201.
    maximum = [0, 0, 0]
    witnesses = [None, None, None]
    for lane, row in enumerate(rows):
        ranges = []
        for gap in gaps[lane*8:lane*8+8]:
            x = Fraction(gap.word, 2**40)
            addresses = range(ceil((x-radius)*512), floor((x+radius)*512)+1)
            assert all(a in support[gap.head] for a in addresses)
            codes = [(h, f, (h << 16)+f) for h, f in (code_at(a, bounds) for a in addresses)]
            ranges.append([(min(v), max(v)) for v in zip(*codes, strict=True)])
        for feature in range(64):
            low, high = [0]*3, [0]*3
            for head, r in enumerate(ranges):
                u, v = row["u"][head][feature], row["v"][head][feature]
                mean = [(u+v) << 16, 0, (u+v) << 32]
                for i, (a, b) in enumerate(r):
                    p, q = sorted(((u-v)*a, (u-v)*b))
                    low[i] += p + mean[i]
                    high[i] += q + mean[i]
            for i, (p, q) in enumerate(zip(low, high, strict=True)):
                largest = max(abs(p), abs(q))
                if largest > maximum[i]:
                    maximum[i] = largest
                    witnesses[i] = {"feature": feature, "tokens": row["tokens"], "interval": [p,q]}
    names = ["high_weighted_F30", "fine_weighted_F46", "combined_weighted_F46"]
    return {name: {"maximum_centered_numerator": bound, "witness": witness}
            for name, bound, witness in zip(names, maximum, witnesses, strict=True)}


def quadratic_witness(gaps, rows, support, bounds):
    max_reduced = [0, 0]
    result = [None, None]
    for side in (-1, 1):
        for lane, row in enumerate(rows):
            coefficients = []
            for gap in gaps[lane*8:lane*8+8]:
                x = Fraction(gap.word, 2**40)
                a = nearest(x*512) + 32*side
                assert a in support[gap.head]
                delta = x - Fraction(a, 512)
                assert abs(delta) <= DELTA
                r = nearest(delta * 2**29)
                j, _ = code_at(a, bounds)
                p = 2**32 - j*j
                coefficients.append((p*r, -j*p*r*r, [a, j, r]))
            for f in range(64):
                d = [row["u"][h][f]-row["v"][h][f] for h in range(8)]
                for i, log_denominator in enumerate((76, 122)):
                    full = sum(d[h]*coefficients[h][i] for h in range(8))
                    exact = Fraction(full, 2**log_denominator)
                    if abs(exact.numerator) > max_reduced[i]:
                        max_reduced[i] = abs(exact.numerator)
                        result[i] = {"tokens": row["tokens"], "feature": f, "full_log_denominator": log_denominator,
                                     "full_numerator": full, "reduced_numerator": exact.numerator,
                                     "reduced_denominator": exact.denominator, "head_inputs": [c[2] for c in coefficients],
                                     "F13_differences": d}
    return result


def derivative_input_bound(support, bounds):
    high_displacement = 0
    for entries in support:
        for a in entries:
            lo, hi = bounds[abs(a)][0]
            if a < 0:
                lo, hi = -hi, -lo
            j, _ = code_at(a, bounds)
            high = j * (DYADIC >> 17)
            high_displacement = max(high_displacement, abs(high-lo), abs(high-hi))
    # Derivative coefficient slopes on |y| <= 1/2 are bounded by 1 and 1/2.
    return Fraction(high_displacement, DYADIC) * (DELTA + DELTA**2/2)


def carrier_code(j, t):
    return nearest(Fraction(t*j, S)) % t


def bgv_decode(phase, scale, q, t):
    return center(t*phase, q) * pow(scale, -1, t) % t


def small_carrier(j, t, q):
    # The integer phase of a transparent source, after ideal public modswitch.
    m = (t-1)//S
    scale = (-q*m) % t
    phase = nearest(Fraction(q*j, S)) % q
    assert bgv_decode(phase, scale, q, t) == j % t
    return phase, scale


def value_products(j, d, t, q):
    m = (t-1)//S
    gain, scale = small_carrier(j, t, q)
    expected = j*d % t
    assert d >= 0
    r = center(t*gain, q)
    k = nearest(Fraction(r*(d%t), q))
    d_phase = (pow(t, -1, q)*(d%t)) % q
    standard = bgv_decode(t*gain*d_phase, scale, q, t)
    assert standard == (j*d - S*k) % t
    target_scale = (-q) % t
    normalized = bgv_decode(-S*gain, target_scale, q, t)
    complementary = target_scale*pow(m, -1, t) % t
    rhs = ((complementary*d)%t)*pow(t, -1, q) % q
    # For scalar constant polynomials the two working bases contain
    # the product of the centered input lifts. The pinned lowering
    # subtracts its centered remainder mod q and then multiplies by t.
    bf_product = t * nearest(Fraction(center(gain, q)*center(rhs, q), q))
    invariant_scale = scale*complementary*pow(target_scale, -1, t) % t
    assert invariant_scale == target_scale
    invariant = bgv_decode(bf_product, invariant_scale, q, t)
    return {"t": t, "target_q": q, "expected_product_mod_t": expected, "standard_bgv_product_mod_t": standard,
            "standard_bgv_carry": k, "physically_normalized_gain_mod_t": normalized,
            "bfv_style_with_complementary_value_scale_mod_t": invariant}


def actual_product_witness(gaps, rows, support, bounds, moduli, q):
    aliases = {}
    first_mismatch = None
    biggest = 0
    matching_pair = None
    matching_residues = None
    max_value = max(abs(u-v) for row in rows for a,b in zip(row["u"], row["v"], strict=True)
                    for u,v in zip(a,b,strict=True))
    carry_shift_bound = Fraction(max(moduli)*max_value, 2*q)
    assert carry_shift_bound < Fraction(1, S)
    for lane, row in enumerate(rows):
        for h, gap in enumerate(gaps[lane*8:lane*8+8]):
            nominal = nearest(Fraction(gap.word, 2**31))
            for a in (nominal, nominal-32, nominal+32):
                assert a in support[h]
                j, _ = code_at(a, bounds)
                for f in range(64):
                    d = row["u"][h][f]-row["v"][h][f]
                    if d <= 0:
                        continue
                    p = j*d
                    datum = {"tokens": row["tokens"], "head": h, "feature": f, "coarse_address": a,
                             "j": j, "F13_difference": d, "integer_product": p, "phase_address_mod_S": p%S}
                    if first_mismatch is None and abs(p) > S and a == nominal:
                        results = [value_products(j, d, t, q) for t in moduli]
                        if all(r["expected_product_mod_t"] != r["standard_bgv_product_mod_t"] and
                               r["expected_product_mod_t"] != r["bfv_style_with_complementary_value_scale_mod_t"] for r in results):
                            first_mismatch = {**datum, "field_results": results}
                    # Midpoint ties are excluded so the two centered aliases share a lift.
                    if p%S == S//2:
                        continue
                    key = (h, f, p%S)
                    if key not in aliases:
                        aliases[key] = [datum, datum]
                    low, high = aliases[key]
                    if p < low["integer_product"]:
                        low = datum
                    if p > high["integer_product"]:
                        high = datum
                    aliases[key] = [low, high]
                    gap_p = high["integer_product"] - low["integer_product"]
                    if gap_p > biggest and low["tokens"] != high["tokens"]:
                        lhs = [value_products(low["j"], low["F13_difference"], t, q) for t in moduli]
                        rhs = [value_products(high["j"], high["F13_difference"], t, q) for t in moduli]
                        if all(x["standard_bgv_product_mod_t"] == y["standard_bgv_product_mod_t"]
                               for x, y in zip(lhs, rhs, strict=True)):
                            biggest = gap_p
                            matching_pair = [low, high]
                            matching_residues = {str(x["t"]): x["standard_bgv_product_mod_t"] for x in lhs}
    return {"first_nominal_product_failure": first_mismatch, "same_head_feature_alias": matching_pair,
            "alias_unscaled_feature_gap": str(Fraction(biggest, 2**30)), "alias_standard_product_residues": matching_residues,
            "checked_fields": moduli, "maximum_actual_absolute_F13_difference": max_value,
            "maximum_transparent_rounding_shift_in_BGV_carry": str(carry_shift_bound)}


def precise_rounding(t, prefixes, high_samples):
    m = (t-1)//S
    assert gcd(m,t) == 1 and pow(m, -1, t) == (-S)%t
    for j in (-65536, -32768, -3, -1, 0, 1, 3, 32768, 65536):
        assert carrier_code(j,t) == m*j % t
    errors = [abs(s["wanted_phase"] - s["actual_phase"]) for s in high_samples]
    record = {"t": t, "m": m, "high_raw_margin_ignoring_q_switch": str(Fraction(TORUS, 4*t)),
              "fine_raw_margin_ignoring_q_switch": str(Fraction(3*TORUS, 8*t)),
              "passes_pinned_plaintext_size_check_at_q0": t < prefixes[0],
              "high_sign_controls_correct": sum(nearest(Fraction(t*s["actual_phase"], TORUS)) % t ==
                                                m*(s["wanted_phase"]//GADGET_STEP) % t for s in high_samples),
              "high_sign_controls_total": len(high_samples), "prefixes": []}
    for level, q in enumerate(prefixes):
        assert gcd(q,t) == 1
        margin = Fraction(1, 4) - Fraction(t*max(errors),TORUS) - Fraction(t*1537,2*q)
        record["prefixes"].append({"level": level, "q": q, "scaled_code_margin_before_key_switch_error": str(margin),
                                  "passes_conditional_ingress_screen": margin > 0})
    return record


def prices(prime_records):
    baseline = read(B197)["budget"]
    raw = read(B168)
    ingress_by_draw = {
        sum(k["bytes"] for k in row["published_keys"]
            if k["name"] != "stock_uint2_brk" and not k["name"].startswith("destination_"))
        for row in read(B178)["blocks"]
    }
    ingress, = ingress_by_draw
    keys = next(v for v in read(B197)["conditional_three_mask_variants"] if v["lanes"] == 2)
    rows = []
    for name, mode in prime_records.items():
        levels = [p["level"] for p in mode["prefixes"] if p["passes_conditional_ingress_screen"]]
        if not levels:
            continue
        level = min(levels)
        # Three projected return terms, one relin and three head rotations.
        row = (2**raw["log_n"])*(level+1)*(level+2)*8
        subtotal = keys["ordinary_mask_seeded_body_bytes"] + ingress + 7*row
        rows.append({"mode": name, "optimistic_q_level": level, "modeled_call_coefficient_bytes": subtotal,
                     "modeled_remaining_budget_before_packing_bytes": baseline["B168_serialized_key_bytes"]-subtotal,
                     "hypothetical_number_of_rows": 7, "one_row_bytes": row})
    return {"actual_B168_complete_key_bytes": baseline["B168_serialized_key_bytes"],
            "actual_B168_cpu_ns_diagnostic": baseline["B168_packet_cpu_ns_median_diagnostic"],
            "B197_ordinary_mask_seeded_body_bytes": keys["ordinary_mask_seeded_body_bytes"],
            "modeled_front_end_serialized_ingress_bytes": ingress, "optimistic_return_relins_and_head_keys": rows,
            "timed_pair_coarse_products": keys["work"]["cm_extended_external_products"]}


def replay():
    support, tolerance, radius = guard()
    bounds = taylor_intervals(max(abs(a) for head in support for a in head))
    gaps, rows = actual_inputs()
    clear = clear_packet(gaps, rows, support, bounds, radius)
    combined = clear["combined_weighted_F46"]["maximum_centered_numerator"]
    factored = max(clear[x]["maximum_centered_numerator"] for x in ("high_weighted_F30", "fine_weighted_F46"))
    crt_base = isqrt(2*combined)+1
    crt1 = first_aligned_prime(crt_base)
    crt2 = first_aligned_prime(crt_base, (crt1,))
    fields = {"minimum": first_aligned_prime(1), "one_factored": first_aligned_prime(2*factored+1),
              "one_combined": first_aligned_prime(2*combined+1), "crt_A": crt1, "crt_B": crt2}
    assert crt1*crt2 > 2*combined
    controls = [s for s in read(B199)["samples"] if s["amplitude"] > GADGET_STEP]
    assert len(controls) == 8
    eta = max(abs(s["wanted_phase"] - s["actual_phase"]) for s in controls)
    upper_t = TORUS//(4*eta)
    raw = read(B168)
    shared = [next(a for a in draw if a["arm"] == "shared_weighted") for draw in raw["draws"]]
    q_chain, = {tuple(c["q"][:2]) for c in shared}
    primes = {name: precise_rounding(t, (q_chain[0], prod(q_chain)), controls) for name, t in fields.items()}
    correction = quadratic_witness(gaps, rows, support, bounds)
    correction_input_bound = derivative_input_bound(support, bounds)
    assert correction_input_bound < tolerance
    assert 2*abs(correction[0]["reduced_numerator"]) > upper_t**2
    assert 2*abs(correction[1]["reduced_numerator"]) > upper_t**2
    product_gate = actual_product_witness(gaps, rows, support, bounds, [fields[k] for k in ("minimum", "one_factored", "crt_A", "crt_B")], prod(q_chain))
    assert product_gate["first_nominal_product_failure"] is not None
    sources = (B166, B168, B178, QK_FIXTURE, VALUE_FIXTURE, B197, B199, B201, SPEC,
               "experiments/periodic_state_screen.py", "experiments/taylor_weighted_return_screen.py",
               "experiments/aligned_odd_carrier_screen.py", "experiments/quantized/go.mod")
    return {"schema": "mollu/batch-204/aligned-odd-carrier/v1", "gain_tolerance": str(tolerance),
            "calibration_raw_phase_maximum": eta, "pre_qswitch_t_ceiling_at_high_index": upper_t,
            "maximum_two_calibrated_field_product_upper": upper_t**2,
            "clear_coarse_weighted_capacities": clear, "selected_prefixes": q_chain, "field_modes": primes,
            "combined_CRT_product": crt1*crt2, "correction_numerator_witnesses": correction,
            "gain_perturbation_bound_using_high_code_for_derivatives": str(correction_input_bound),
            "product_gate": product_gate, "price_model": prices(primes),
            "source_sha256": {name: digest(name) for name in sources}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, sort_keys=True) + "\n"
    if args.verify:
        if result != (ROOT / ARCHIVE).read_text():
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
