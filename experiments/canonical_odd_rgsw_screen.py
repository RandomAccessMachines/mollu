"""Exact B208 canonical scale-one BGV product and RGSW price screen."""

import argparse
import json
from fractions import Fraction
from math import gcd, prod

from experiments.aligned_odd_carrier_screen import actual_inputs, code_at
from experiments.periodic_state_screen import B168, B178, QK_FIXTURE, ROOT, VALUE_FIXTURE, center, digest, nearest, read
from experiments.projected_trace_storage_screen import prime64
from experiments.taylor_weighted_return_screen import guard, taylor_intervals


B197 = "benchmarks/batch-197-shared-mask-cohort.json"
B201 = "benchmarks/batch-201-weighted-return.json"
B204 = "benchmarks/batch-204-aligned-odd-carrier.json"
SPEC = "research/batches/208-canonical-odd-rgsw-spec.md"
ARCHIVE = "benchmarks/batch-208-canonical-odd-rgsw.json"
TABLE_DEGREE, RANK, CHUNKS = 512, 3, 32
DEGREE_WIDE, ALIGNMENT = 16384, 2**18
WIDE_SPLIT = 2*DEGREE_WIDE
GAIN_MAX = 65536


def residue_product(q, t, j, d, error=0, value_error=0):
    total = j*d + t*(d*error + j*value_error + t*error*value_error)
    balanced = center(total, q)
    k = (total - balanced)//q
    decoded = balanced % t
    assert (decoded == j*d % t) == (k % t == 0)
    return decoded, k


def transparent_product(q, t, j, d, error=0, value_error=0):
    inv = pow(t, -1, q)
    gain, value = (inv*j + error) % q, (inv*d + value_error) % q
    phase = (t*gain*value) % q
    decoded, k = residue_product(q, t, j, d, error, value_error)
    assert center(t*phase, q) % t == decoded
    if not error and not value_error and abs(j) <= (q-1)//2:
        assert center(t*gain, q) % t == j % t
    return {"gain_phase": gain, "value_phase": value, "product_phase": phase, "product_carry": k,
            "decoded_product": decoded, "expected_product": j*d % t, "gain_error": error,
            "value_error": value_error}


def fixed_rows():
    support, _, _ = guard()
    bounds = taylor_intervals(max(abs(a) for entries in support for a in entries))
    gaps, rows = actual_inputs()
    packets = []
    for i, row in enumerate(rows):
        head_codes = []
        for gap in gaps[i*8:i*8+8]:
            address = nearest(Fraction(gap.word, 2**31))
            assert address in support[gap.head]
            high, fine = code_at(address, bounds)
            head_codes.append({"address": address, "high": high, "fine": fine})
        packets.append((row, head_codes))
    return support, bounds, packets


def scalar_inputs(packets):
    for row, heads in packets:
        for h, head in enumerate(heads):
            for f, (u,v) in enumerate(zip(row["u"][h], row["v"][h], strict=True)):
                for channel in ("high", "fine"):
                    yield {"tokens": row["tokens"], "head": h, "feature": f, "address": head["address"],
                           "channel": channel, "j": head[channel], "D": u-v}


def decode_robustness(entries, q, t, maximum_d):
    qhalf = (q-1)//2
    safe_e = (qhalf - GAIN_MAX*maximum_d)//(t*maximum_d)
    safe_e_with_unit_value_error = (qhalf - GAIN_MAX*maximum_d - t*GAIN_MAX)//(t*(maximum_d+t))
    counts = []
    for error in (-1, 0, 1):
        outcomes = {"error": error, "correct": 0, "wrapped_but_correct": 0,
                    "failed": 0, "first_failure": None}
        for point in entries:
            j, d = point["j"], point["D"]
            out, k = residue_product(q, t, j, d, error)
            if k % t:
                outcomes["failed"] += 1
                if outcomes["first_failure"] is None:
                    outcomes["first_failure"] = {**point, "ideal_mod_t": j*d%t, "output_mod_t": out, "carry": k}
            else:
                outcomes["correct"] += 1
                outcomes["wrapped_but_correct"] += k != 0
        counts.append(outcomes)
    extreme = max(entries, key=lambda p: abs(p["D"]))
    return {"q": q, "t": t, "uniform_gain_error_no_wrap_radius_ideal_value": safe_e,
            "uniform_gain_error_no_wrap_radius_with_unit_value_error": (
                safe_e_with_unit_value_error if safe_e_with_unit_value_error >= 0 else None),
            "extreme_nominal_D": extreme, "extreme_unit_witnesses": [
                transparent_product(q,t,extreme["j"],extreme["D"],e) for e in (-1, 1)],
            "nominal_packet_counts": counts}


def prime_choices(q0, dmax, capacity):
    relaxed_ceiling = (q0-1)//(2*dmax)
    guaranteed_ceiling = relaxed_ceiling-GAIN_MAX
    assert relaxed_ceiling**2 < 2*capacity
    assert q0 > relaxed_ceiling and dmax+1 < WIDE_SPLIT
    small_alignment = [t for t in range(ALIGNMENT+1, relaxed_ceiling+1, ALIGNMENT) if prime64(t)]
    split = [t for t in range(WIDE_SPLIT+1, guaranteed_ceiling+1, WIDE_SPLIT) if prime64(t)][:3]
    assert len(split) == 3 and prod(split) > 2*capacity
    return {"two_any_field_product_upper_at_unit_error": relaxed_ceiling**2,
            "q0_relaxed_plaintext_cap_granting_zero_jD": relaxed_ceiling,
            "q0_guaranteed_no_wrap_plaintext_cap": guaranteed_ceiling,
            "all_aligned_primes_under_relaxed_cap": small_alignment,
            "three_fully_split_primes_under_strict_cap": split, "three_field_crt_product": prod(split),
            "B204_required_combined_centered_magnitude": capacity}


def crt_recover(rows, moduli):
    modulus = prod(moduli)
    weighted = 0
    for t, residue in zip(moduli, rows, strict=True):
        other = modulus//t
        weighted += residue*other*pow(other,-1,t)
    return center(weighted, modulus)


def coarse_weighted_crt(packets, q, moduli):
    peak = 0
    for row, heads in packets:
        for f in range(64):
            ideal = 0
            residues = [0]*len(moduli)
            for h, code in enumerate(heads):
                u,v = row["u"][h][f],row["v"][h][f]
                scale_mean = (u+v) << 32
                d = u-v
                ideal += scale_mean + d*((code["high"] << 16)+code["fine"])
                for i,t in enumerate(moduli):
                    high, _ = residue_product(q,t,code["high"],d)
                    fine, _ = residue_product(q,t,code["fine"],d)
                    residues[i] = (residues[i]+scale_mean+(high << 16)+fine) % t
            assert crt_recover(residues,moduli) == ideal
            peak = max(peak,abs(ideal))
    return {"fields": moduli, "rows": len(packets), "features": 64, "maximum_nominal_F46_magnitude": peak}


def factored_terminal(packets, q, moduli):
    half = (q-1)//2
    merge_failures = 0
    safe_radius = half
    for row, heads in packets:
        for f in range(64):
            high, fine, weight = 0, 0, 0
            for h, code in enumerate(heads):
                u, v = row["u"][h][f], row["v"][h][f]
                high += ((u+v) << 16)+(u-v)*code["high"]
                fine += (u-v)*code["fine"]
                weight += abs(u-v)
            assert crt_recover([center(high,q) % t for t in moduli],moduli) == high
            assert crt_recover([center(fine,q) % t for t in moduli],moduli) == fine
            if weight:
                safe_radius = min(safe_radius, (half-max(abs(high),abs(fine)))//(max(moduli)*weight))
            merged = (high << 16)+fine
            if any(center(merged,q) % t != merged % t for t in moduli):
                merge_failures += 1
    assert safe_radius >= 1
    return {"fields": moduli, "field_product": prod(moduli), "checked_actual_features": len(packets)*64,
            "no_wrap_gain_error_radius_after_eight_head_fold_ideal_value_and_mean": safe_radius,
            "noiseless_direct_F46_unreduced_scalar_merge_failures": merge_failures}


def row_error_witness(q, t, bounds, support, initial, final, d):
    # Unit body-row error under a g=1 full-width integer digit.
    assert {initial,final} <= support[0]
    j0, _ = code_at(initial,bounds)
    j1, _ = code_at(final,bounds)
    digit = center(pow(t,-1,q)*(j1-j0),q)
    wrong, k = residue_product(q,t,j1,d,digit)
    assert (j1*d)%t != wrong and wrong == ((2*j1-j0)*d)%t
    assert gcd(t*d,q) == 1
    return {"q": q, "t": t, "head": 0, "body_coeff_error": 1, "addresses": [initial, final],
            "high_codes": [j0, j1], "centered_full_width_digit": digit, "D": d, "product_carry": k,
            "weighted_mod_t_expected": j1*d%t, "weighted_mod_t_with_row_error": wrong,
            "conditional_uniform_scalar_digit_success_upper": str(Fraction(-(-q//t),q))}


def crt_gadget(primes):
    q = prod(primes)
    weights = [(q//p)*pow(q//p,-1,p) for p in primes]
    probes = [-q+3, -q//2-1, -17, 0, 1, q//2-2, q-1, q+17]
    for c in probes:
        digits = [center(c,p) for p in primes]
        assert sum(d*g for d,g in zip(digits,weights,strict=True)) % q == c % q
    return {"q": q, "primes": primes, "idempotents": weights,
            "absolute_signed_digit_bounds": [(p-1)//2 for p in primes], "exact_probes": probes}


def bank(n,w,limbs,digits):
    # Each of the k+w CM-GLev rows retains w bodies per digit.
    rows = RANK+w
    return {"input_coordinates": n, "lanes": w, "active_residue_limbs": limbs, "gadget_digits": digits,
            "ordinary_mask_seeded_bytes": n*digits*rows*w*limbs*TABLE_DEGREE*8,
            "expanded_coefficient_bytes": n*digits*rows*rows*limbs*TABLE_DEGREE*8,
            "modeled_ntt_polynomial_products_one_table_per_lane": (256//w)*CHUNKS*n*digits*limbs*rows**2}


def prices(chain):
    q0, q1 = chain[0], prod(chain)
    b197 = read(B197)["budget"]
    ingress, = {sum(k["bytes"] for k in row["published_keys"] if k["name"] != "stock_uint2_brk"
                   and not k["name"].startswith("destination_")) for row in read(B178)["blocks"]}
    budget = b197["B168_serialized_key_bytes"]
    controls = {"Q0_width2_singleton": bank(688,2,1,1),
                "Q0_width2_one_digit_plus_auxiliary_limb": bank(688,2,2,1),
                "Q0_width2_base18_exact": bank(688,2,1,-(-q0.bit_length()//18)),
                "Q1_width2_singleton": bank(688,2,2,2),
                "Q1_width2_full_width_one_digit": bank(688,2,2,1),
                "Q1_width2_one_digit_plus_auxiliary_limb": bank(688,2,3,1),
                "Q1_width2_base18_exact": bank(688,2,2,-(-q1.bit_length()//18)),
                "Q1_width1_singleton": bank(687,1,2,2)}
    for record in controls.values():
        record["headroom_after_only_bank_and_known_ingress_bytes"] = budget-ingress-record["ordinary_mask_seeded_bytes"]
    prime_bits = [p.bit_length() for p in chain]
    packed_bits = controls["Q1_width2_singleton"]["ordinary_mask_seeded_bytes"] * sum(prime_bits)
    assert packed_bits % (2*64) == 0
    codec = packed_bits // (2*64)
    return {"B168_complete_serialized_key_bytes": budget,
            "B168_complete_process_cpu_median_ns_diagnostic": b197["B168_packet_cpu_ns_median_diagnostic"],
            "known_B178_ingress_bytes": ingress, "RGSW_projections": controls,
            "Q1_width2_singleton_fixed_prime_bit_codec": {
                "prime_bits": prime_bits,
                "modeled_bank_bytes_before_seeds_or_headers": codec,
                "combined_with_known_ingress_bytes": codec+ingress,
                "excess_over_B168_bytes": codec+ingress-budget},
            "ct_products_or_assembly_and_residual_price": None}


def replay():
    b204 = read(B204)
    chain = b204["selected_prefixes"]
    q0,q1 = chain[0],prod(chain)
    assert all((p-1)%WIDE_SPLIT == 0 for p in chain)
    modes = b204["field_modes"]
    fields = [modes[k]["t"] for k in ("minimum","one_factored","crt_A","crt_B")]
    support,bounds,packets = fixed_rows()
    entries = list(scalar_inputs(packets))
    maximum_d = max(abs(p["D"]) for p in entries)
    actual_gate = b204["product_gate"]
    alias_pair = actual_gate["same_head_feature_alias"]
    first = actual_gate["first_nominal_product_failure"]
    canonical_alias = []
    for q in (q0,q1):
        for t in fields:
            records = [transparent_product(q,t,a["j"],a["F13_difference"]) for a in alias_pair]
            assert all(w["decoded_product"] == w["expected_product"] for w in records)
            assert records[0]["decoded_product"] != records[1]["decoded_product"]
            canonical_alias.append({"q": q, "t": t, "canonical_noiseless_products": [w["decoded_product"] for w in records]})
    capacity = b204["clear_coarse_weighted_capacities"]["combined_weighted_F46"]["maximum_centered_numerator"]
    choices = prime_choices(q0,maximum_d,capacity)
    alternative = choices["three_fully_split_primes_under_strict_cap"]
    max_factored = max(b204["clear_coarse_weighted_capacities"][mode]["maximum_centered_numerator"]
                       for mode in ("high_weighted_F30","fine_weighted_F46"))
    assert prod(alternative[:2]) > 2*max_factored
    robustness = [decode_robustness(entries,q,t,maximum_d) for t in fields for q in (q0,q1)]
    error = nearest(Fraction(q0,first["F13_difference"]))
    alias_error = [transparent_product(q0,t,first["j"],first["F13_difference"],error) for t in fields[2:]]
    assert all(x["decoded_product"] == x["expected_product"] and x["product_carry"] != 0 for x in alias_error)
    return {"schema": "mollu/batch-208/canonical-odd-rgsw/v1", "q0": q0, "q1": q1, "max_F13_D": maximum_d,
            "noiseless_alias_split": canonical_alias,
            "actual_B204_first_nominal": {"fixture": first, "canonical_results": [
                transparent_product(q,t,first["j"],first["F13_difference"]) for t in fields for q in (q0,q1)]},
            "unit_error_robustness": robustness, "canonical_nonzero_wrap_aliases": alias_error,
            "q0_alternative_fields": choices,
            "terminal_crt_controls": [coarse_weighted_crt(packets,q0,v) for v in (fields[2:],alternative)],
            "factored_terminal_q0": factored_terminal(packets,q0,alternative[:2]),
            "full_width_digit_counterexamples": [row_error_witness(q,t,bounds,support,0,first["coarse_address"],first["F13_difference"])
                                                   for q,t in ((q0,alternative[0]),(q1,fields[2]))],
            "crt_gadget": crt_gadget(chain), "cost": prices(chain),
            "source_sha256": {p:digest(p) for p in (B168,B178,B197,B201,B204,QK_FIXTURE,VALUE_FIXTURE,SPEC,
                              "experiments/canonical_odd_rgsw_screen.py","experiments/aligned_odd_carrier_screen.py",
                              "experiments/taylor_weighted_return_screen.py","experiments/quantized/go.mod")}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    data = json.dumps(replay(),sort_keys=True,indent=2)+"\n"
    if args.verify:
        if data != (ROOT/ARCHIVE).read_text():
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(data,end="")


if __name__ == "__main__":
    main()
