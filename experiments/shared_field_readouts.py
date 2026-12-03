"""Exact B218 signed table occupancy, shared step filters and raw-gain receiver."""

import argparse
import json
from hashlib import sha256
from math import prod

from experiments.factored_noise_maps_screen import B201, frozen_inputs
from experiments.periodic_state_screen import B168, B178, QK_FIXTURE, ROOT, VALUE_FIXTURE, center, digest, read
from experiments.projected_trace_storage_screen import prime64
from experiments.query_crt_head_fold import (
    CHANNELS, HEADS, QUERY_COUNT, STRIDE, WIDTH,
    accumulate_product, evaluations, interpolation, lift, query_roots, sign,
)
from experiments.small_field_occupancy import ARCHIVE as B217


ARCHIVE = "benchmarks/batch-218-shared-field-readouts.json"
SPEC = "research/batches/218-shared-field-readouts-spec.md"
ALIGNMENT = "research/batches/218-residual-alignment-spec.md"
B197 = "benchmarks/batch-197-shared-mask-cohort.json"
B208 = "benchmarks/batch-208-canonical-odd-rgsw.json"
N = 16384
TURN = 2 * N
CHUNKS = 32
FIELDS = (193, 257, 449, 577)
MASK = (1 << N) - 1


def data_hash(data):
    return sha256(json.dumps(data, separators=(",", ":")).encode()).hexdigest()


def forced_values(entries, codes, t, channel):
    return {a % N: (-1 if a < 0 else 1) * center(codes[a][channel], t) for a in entries}


def occupancy(entries, high, fine):
    occupied = sum(1 << (a % N) for a in entries)
    high_nonzero = sum(1 << k for k, j in high.items() if j)
    fine_nonzero = sum(1 << k for k, j in fine.items() if j)
    compatible, best_overlap, offset, disjoint = 0, -1, None, None
    for d in range(N):
        overlap = occupied & (((occupied << d) | (occupied >> (N - d))) & MASK)
        if not overlap:
            compatible += 2
            if d % CHUNKS == 0 and disjoint is None:
                disjoint = d
            if best_overlap < 0:
                best_overlap, offset = 0, d
            continue
        valid = [True, True]
        remaining = overlap
        while remaining and any(valid):
            x = (remaining & -remaining).bit_length() - 1
            # At x, a fine index wrapped iff x < d. The optional
            # half-turn adds a second global sign to the same shape.
            y = (x - d) % N
            f = fine[y] * (-1 if x < d else 1)
            valid[0] &= high[x] == f
            valid[1] &= high[x] == -f
            remaining &= remaining - 1
        compatible += sum(valid)
        if any(valid):
            nonzero = (overlap & high_nonzero).bit_count()
            if nonzero > best_overlap:
                best_overlap, offset = nonzero, d if valid[0] else d + N
    assert disjoint is not None and compatible and best_overlap >= 0
    h, f = high_nonzero.bit_count(), fine_nonzero.bit_count()
    return {"nonzero_high": h, "nonzero_fine": f, "compatible_full_turn_offsets": compatible,
            "maximum_valid_nonzero_overlap": best_overlap, "overlap_maximizing_offset": offset,
            "minimum_nonzero_positions": h + f - best_overlap, "disjoint_chunk_zero_offset": disjoint}


def shared_filter(entries, forced, codes, t, channel):
    anchors = sorted(forced.items())
    n, current = 0, -anchors[-1][1]
    table = []
    for i, value in anchors:
        table.extend([current] * (i - n))
        n, current = i, value
    table.extend([current] * (N - n))
    difference = [table[0] + table[-1], *(b - a for a, b in zip(table, table[1:]))]
    norm = sum(map(abs, difference))
    minimum = abs(anchors[0][1] + anchors[-1][1]) + sum(abs(b[1] - a[1]) for a, b in zip(anchors, anchors[1:]))
    assert norm == minimum
    total, prefix = sum(difference), 0
    for x, coefficient in enumerate(difference):
        prefix += coefficient
        assert 2 * table[x] == 2 * prefix - total
    for a in entries:
        assert table[a % N] * (-1 if a < 0 else 1) == center(codes[a][channel], t)

    # An exact independent coefficient box achieves the norm at readout
    # zero. This direction describes one chosen output, not all channels.
    errors = [0] * N
    errors[0] = sign(difference[0])
    for k in range(1, N):
        errors[N - k] = -sign(difference[k])
    dot = difference[0] * errors[0] - sum(difference[k] * errors[N - k] for k in range(1, N))
    assert dot == norm
    largest_tap, weight = max(enumerate(difference), key=lambda item: abs(item[1]))
    return {"min_l1_filter": norm, "filter_support": sum(v != 0 for v in difference),
            "occupied_filter_chunks": len({k % CHUNKS for k, v in enumerate(difference) if v}),
            "largest_tap": [largest_tap, weight], "unit_box_endpoint": dot,
            "filter_sha256": data_hash(difference), "unit_box_signs_sha256": sha256(bytes(v + 1 for v in errors)).hexdigest()}


def packing_inputs(t, channel, codes, packet):
    roots = query_roots(t, QUERY_COUNT)
    matrix = interpolation(roots, t)
    signed = [[center(x, t) for x in row] for row in matrix]
    slots = [[codes[heads[h][0]][channel] for _, heads in packet] for h in range(HEADS)]
    return roots, matrix, signed, slots


def lifted(slots, matrices, t):
    matrix, signed = matrices
    safe = lift(slots, matrix, t)
    centered = [sum(center(j, t) * basis for j, basis in zip(slots, row, strict=True)) for row in signed]
    universal = [sum(j * basis for j, basis in zip(slots, row, strict=True)) for row in signed]
    assert all((a - b) % t == 0 and (a - c) % t == 0 for a, b, c in zip(safe, centered, universal, strict=True))
    return safe, centered, universal


def differences_and_mean(t, channel, matrix, packet, f):
    differences = [[row["u"][h][f] - row["v"][h][f] for row, _ in packet] for h in range(HEADS)]
    means = [sum(row["u"][h][f] + row["v"][h][f] for h in range(HEADS)) << 16 if channel == 0 else 0 for row, _ in packet]
    return [lift(row, matrix, t) for row in differences], lift(means, matrix, t), differences, means


def packing_screen(q, t, channel, codes, packet):
    roots, matrix, signed, slots = packing_inputs(t, channel, codes, packet)
    gains = [lifted(h, (matrix, signed), t) for h in slots]
    controls = [{"representative": name, "max_abs_gain_lift": max(abs(x) for h in gains for x in h[i]),
                 "gain_lift_l1": sum(abs(x) for h in gains for x in h[i]), "max_abs_argument": 0,
                 "wrapped_coefficients": 0, "wrong_query_features": 0, "first_wrong": None}
                for i, name in enumerate(("centered_output_oracle", "linear_centered_field_input", "linear_universal_raw_input"))]
    value_norm = 0
    for f in range(WIDTH):
        ds, m, differences, means = differences_and_mean(t, channel, matrix, packet, f)
        value_norm += sum(abs(x) for d in ds for x in d)
        expected = [(sum(slots[h][i] * differences[h][i] for h in range(HEADS)) + means[i]) % t
                    for i in range(QUERY_COUNT)]
        for i, control in enumerate(controls):
            out = m.copy()
            for rows, d in zip(gains, ds, strict=True):
                accumulate_product(out, rows[i], d)
            assert evaluations(out, roots, t) == expected
            centered_q = [center(x, q) for x in out]
            decoded = evaluations(centered_q, roots, t)
            control["max_abs_argument"] = max(control["max_abs_argument"], *map(abs, out))
            control["wrapped_coefficients"] += sum(a != b for a, b in zip(out, centered_q, strict=True))
            changed = [query for query, (a, b) in enumerate(zip(decoded, expected, strict=True)) if a != b]
            control["wrong_query_features"] += len(changed)
            if changed and control["first_wrong"] is None:
                k = next(i for i, (a, b) in enumerate(zip(out, centered_q, strict=True)) if a != b)
                control["first_wrong"] = {"feature": f, "ambient_coefficient": STRIDE * k + HEADS * f + HEADS - 1,
                                          "raw_argument": out[k], "wrap_quotient": (out[k] - centered_q[k]) // q,
                                          "first_query": changed[0], "expected": expected[changed[0]], "actual": decoded[changed[0]]}
    assert not controls[0]["wrong_query_features"] and not controls[0]["wrapped_coefficients"]
    return {"field": t, "channel": CHANNELS[channel], "D_value_l1": value_norm,
            "max_centered_matrix_row_l1": max(sum(map(abs,row)) for row in signed), "lifts": controls}


def raw_product_witness(q, p):
    # Deliberately use nonzero masks, mean, prior and native value error.
    # Each ciphertext is a scalar ring element at one chosen coefficient.
    t, s = 577, -3
    j, d, m, E, eg, ed, em = -116, 285, -17, 2, 23, -2, 5
    inv = pow(t, -1, q*p)
    gain = p*(j + E) + eg
    value = inv*d + ed
    mean = p*inv*m + em
    g1, d1, m1 = (p-1)//2 + 17, (p-1)//2, 2*p+3
    g0, d0, m0 = gain-g1*s, value-d1*s, mean-m1*s
    c = (g0*d0+m0, g0*d1+g1*d0+m1, g1*d1)
    rho = [center(x, p) for x in c]
    rho_phase = sum(r*s**i for i, r in enumerate(rho))
    late_numerator = eg*(d+t*ed) + t*em - t*rho_phase
    assert late_numerator % p == 0 and rho[2] != 0
    actual = t*sum(((x-rho[i])//p)*s**i for i, x in enumerate(c))
    ideal = j*d+m
    model = ideal + t*j*ed + E*(d+t*ed) + late_numerator//p
    assert actual % q == model % q
    return {"field": t, "secret": s, "arguments": [j,d,m,E,eg,ed,em], "remainder_components": rho,
            "quadratic_quotient_term_retained": rho[2]*s*s, "raw_model_argument": model,
            "decoded_residue": center(actual, q)%t, "noiseless_residue": ideal%t}


def one_digit_witness(q, p, codes, packet, tests):
    t, channel, query = max(FIELDS), 0, 0
    roots, matrix, signed, slots = packing_inputs(t, channel, codes, packet)
    h = 0
    f = 0
    tap, weight = tests[h]["fields"][-1]["filters"]["high"]["largest_tap"]
    assert weight
    ds, out, _, _ = differences_and_mean(t, channel, matrix, packet, f)
    for operands, d in zip(slots, ds, strict=True):
        _, centered, _ = lifted(operands, (matrix, signed), t)
        accumulate_product(out, centered, d)
    ideal = evaluations(out, roots, t)
    packed_error = [row[query]*weight for row in signed]
    change = [0] * QUERY_COUNT
    accumulate_product(change, packed_error, ds[h])
    k = max(range(QUERY_COUNT), key=lambda i: abs(change[i]))
    assert change[k]
    digit_quotient = sign(change[k]) * ((q//2-out[k])//abs(change[k])+1)
    digit = p*digit_quotient
    assert abs(digit) <= q*p//2
    after = [x + digit_quotient*y for x, y in zip(out, change, strict=True)]
    q_reduced = [center(x, q) for x in after]
    carry = (after[k]-q_reduced[k])//q
    assert carry == 1
    actual = evaluations(q_reduced, roots, t)
    changed = [i for i, (a, b) in enumerate(zip(ideal, actual, strict=True)) if a != b]
    assert changed
    a = packet[query][1][h][0]
    # A fresh public step accumulator rotated by −a has an exact first
    # difference (X−1)P X^(−a) S/2 = −P X^(−a). With source bit zero an
    # allowed unit row error gives this signed monomial error even though
    # the ideal update is zero. This uses the same chart and address.
    row_exponent = (a - tap) % N
    wrap, offset = divmod(-a + row_exponent + tap, N)
    assert offset == 0
    first_quotient = 1 if wrap % 2 else -1
    first = [x + first_quotient*y for x, y in zip(out, change, strict=True)]
    assert all(abs(x) <= q//2 for x in first)
    first_actual = evaluations(first, roots, t)
    first_changed = [i for i, (good,bad) in enumerate(zip(ideal, first_actual, strict=True)) if good != bad]
    assert first_changed == [query]
    return {"field": t, "lookup_address": a, "head": h, "feature": f, "source_query": query,
            "source_tokens": packet[query][0]["tokens"], "filter_tap": [tap, weight],
            "signed_unit_row_error_exponent": (-tap) % N, "signed_unit_row_error": -1 if tap else 1,
            "one_digit_constant": digit, "gain_error_divided_by_P_at_readout": weight*digit_quotient,
            "target_coefficient": STRIDE*k + HEADS - 1, "clean_argument": out[k],
            "weighted_slope_per_digit_quotient": change[k], "damaged_argument": after[k], "carry": carry,
            "first_wrong_query": changed[0], "expected": ideal[changed[0]], "actual": actual[changed[0]],
            "changed_feature_replies": len(changed),
            "first_update_without_any_wrap": {"public_monomial_exponent": -a, "selected_bit": 0,
                "digit_symbolic": "-P*X**(-address)", "unit_error_row_exponent": row_exponent,
                "unit_error_row_coefficient": 1, "final_raw_gain_error_units": first_quotient*weight,
                "largest_absolute_decoder_argument": max(map(abs,first)), "first_wrong_query": query,
                "expected": ideal[query], "actual": first_actual[query]}}


def alignment_options(q, p, tests, packing):
    norm = {(t,c):max(f["filters"][c]["min_l1_filter"] for h in tests for f in h["fields"] if f["field"] == t)
            for t in FIELDS for c in CHANNELS}
    radius = {}
    for screen in packing:
        t,c = screen["field"],screen["channel"]
        _, accepted, _ = screen["lifts"]
        j, d = accepted["gain_lift_l1"], screen["D_value_l1"]
        with_prior = accepted["max_abs_argument"] + t*(j + d + N*t + 1)
        assert with_prior < q//2
        # The high mean contributes at most t before division. The B217
        # unit-error envelope already grants a separate prior mean error.
        final_rho = t*((p-1)//2)*(1+32+32**2)
        allowance = p*(q//2-with_prior) - final_rho - t
        map_norm = screen["max_centered_matrix_row_l1"] * norm[t,c]
        radius[t,c] = allowance // (map_norm*(d+N*t))
        screen["linear_centered_lift_B217_joint_unit_phase_ceiling"] = with_prior
        screen["unscaled_rotor_integer_error_radius_before_multiplying_by_group_product"] = radius[t,c]
    options = [(FIELDS,)]
    a,b,c,d = FIELDS
    options += [((a,b),(c,d)),((a,c),(b,d)),((a,d),(b,c)),tuple((t,) for t in FIELDS)]
    modes = []
    for groups in options:
        result = []
        for group in groups:
            k = prod(group)
            state_amplitude = p*pow(2*k,-1,q*p) % (q*p)
            assert (2*k*state_amplitude) % (q*p) == p
            group_radius = min(radius[t,c]//k for t in group for c in CHANNELS)
            result.append({"fields": group, "literal_filter_multiplier": k, "shared_state_amplitude_mod_qp": state_amplitude,
                           "max_integer_rotor_coefficient_error_under_sufficient_box": group_radius})
        modes.append({"field_groups": result, "width_two_views": 128*len(groups),
                      "minimum_rotation_error_radius": min(r["max_integer_rotor_coefficient_error_under_sufficient_box"] for r in result)})
    return modes


def price(q, p):
    incumbent = read(B168)
    control = read(B208)["cost"]
    budget, ingress = control["B168_complete_serialized_key_bytes"], control["known_B178_ingress_bytes"]
    break_even = budget - ingress
    small_degree = N // CHUNKS
    r_min = next(r for r in range(2*small_degree+1, 1<<20, 2*small_degree) if r not in (q,p) and prime64(r))
    layouts = []
    for width, coordinates in ((2,688), (1,687)):
        views = HEADS*QUERY_COUNT // width
        rows = coordinates * width * (3 + width) * small_degree
        for digits, moduli in ((1,(q,p)),(1,(q,p,r_min)), (2,(q,p)), (2,(q,p,r_min))):
            words = digits*rows
            tight = (words * sum(x.bit_length() for x in moduli)+7)//8
            ordinary = words * len(moduli) * 8
            products = digits*views*coordinates*CHUNKS*(3+width)**2
            layouts.append({"width": width, "source_coordinates": coordinates, "digits": digits,
                            "modeled_limb_moduli": moduli, "rotor_views": views,
                            "body_only_tight_prime_codec_bytes": tight, "ordinary_seeded_coefficient_bytes": ordinary,
                            "tight_bit_headroom_before_unknown_returns_bytes": break_even-tight,
                            "ordinary_headroom_before_unknown_returns_bytes": break_even-ordinary,
                            "logical_external_products_per_rotor_pass": views*coordinates*CHUNKS,
                            "dense_small_polynomial_products_per_rotor_pass": products})
    return {"measured_B168_key_wire_bytes": budget, "measured_B168_diagnostic_cpu_ns": control["B168_complete_process_cpu_median_ns_diagnostic"],
            "known_B178_ingress_bytes": ingress, "B168_p_basis": incumbent["p"],
            "modeled_third_limb_smallest_degree512_prime": r_min, "illustrative_key_banks": layouts,
            "width_two_views_per_shared_rotation": 128, "strong_four_field_translated_control_views": 512,
            "eight_separate_table_control_views": 1024,
            "timed_scalar_extractions": HEADS*QUERY_COUNT*len(FIELDS)*len(CHANNELS),
            "warmup_scalar_extractions": HEADS*len(FIELDS)*len(CHANNELS),
            "upper_base_polynomial_products_for_eight_filtered_output_extractions_per_active_limb": HEADS*QUERY_COUNT*len(FIELDS)*len(CHANNELS)*CHUNKS*4,
            "hypothetical_three_degree16384_one_row_QP_switches_payload_bytes": 3*2*2*N*8,
            "centered_unused_cells_optimally_completed_in_fixed_filter": True}


def replay():
    profile = read(B217)
    q, (p,) = profile["q"], read(B168)["p"]
    assert tuple(profile["selected_fields"]) == FIELDS and 2*STRIDE*QUERY_COUNT == TURN
    assert all((q-1)%TURN == (p-1)%TURN == 0 and q > t*t and (t-1)%64 == 0 for t in FIELDS)
    support, codes, packet = frozen_inputs()
    tests = []
    for h, entries in enumerate(support):
        proofs = []
        for t in FIELDS:
            tables = [forced_values(entries, codes, t, c) for c in range(len(CHANNELS))]
            proofs.append({"field": t, "translation": occupancy(entries,*tables),
                           "filters": {name: shared_filter(entries, table, codes, t, c)
                                       for c, (table,name) in enumerate(zip(tables, CHANNELS, strict=True))}})
        tests.append({"head": h, "guarded_cells": len(entries), "fields": proofs,
                      "minimum_canonical_nonzero_positions": sum(f["translation"]["minimum_nonzero_positions"] for f in proofs)})
    assert any(row["minimum_canonical_nonzero_positions"] > N for row in tests)
    timed = packet[:QUERY_COUNT]
    packing = [packing_screen(q,t,c,codes,timed) for t in FIELDS for c in range(len(CHANNELS))]
    assert any(s["lifts"][2]["wrong_query_features"] for s in packing)
    modeled_price = price(q,p)
    alignment = alignment_options(q,p,tests,packing)
    refs = (B168, B178, B197, B201, B208, B217, QK_FIXTURE, VALUE_FIXTURE, SPEC, ALIGNMENT,
            "experiments/shared_field_readouts.py", "experiments/factored_noise_maps_screen.py",
            "experiments/taylor_weighted_return_screen.py", "experiments/query_crt_head_fold.py")
    return {"schema": "mollu/batch-218/shared-field-readouts/v1", "q": q, "p": p, "lookup_ring_degree": N,
            "lookup_full_turn": TURN, "field_product": prod(FIELDS), "address_pairs_checked_per_fragment_and_field": sum(map(len,support)),
            "head_screens": tests, "prepared_packet_linear_lifts": packing,
            "raw_tensor_exact_witness": raw_product_witness(q,p), "one_digit_no_aux_witness": one_digit_witness(q,p,codes,timed,tests),
            "aligned_scalar_controls": alignment,
            "cost_model": modeled_price, "source_sha256": {name: digest(name) for name in refs}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    text = json.dumps(replay(), indent=2, sort_keys=True)+"\n"
    if args.verify:
        if (ROOT/ARCHIVE).read_text() != text:
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
