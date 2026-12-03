"""Exact trace, guarded quotient and protected-coordinate gates for B173."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, floor, nextafter, inf
from pathlib import Path
import platform
from statistics import median

from experiments.stories_nibble_table_fold import prime64


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
SPEC = ROOT / "research/batches/173-guarded-coordinates.md"
RECEIPT = BENCH / "batch-173-guarded-coordinates.json"
CHECKPOINT = ROOT.parent / "prune-fhe/build/session-v2/assets/stories260K.bin"
N = 16384
P = 3583
IN_MOD = P ** 5
OUT_MOD = P ** 3
RADIX = P * P
GUARD = (RADIX - 1) // 2
GAP_SCALE = 1 << 40
VALUE_SCALE = 1 << 13
GAIN_SCALE = 1 << 16
OUTPUT_SCALE = VALUE_SCALE * GAIN_SCALE
GAIN_EPS = Fraction(9, 100000)
OUTPUT_EPS = Fraction(1, 2000)
LANES, HEADS, FEATURES = 32, 8, 64
RANK = 64
ROTATIONS = (32, 64, 128)
TRACE_FOLD = tuple(pow(P, 1 << k, 2 * N) for k in range(6))
MAX_STEP_ERROR = floor(Fraction(GAP_SCALE, (1 << 13) * RADIX) + Fraction(1, 2))


def center(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def rounded_coordinate(word):
    residue = (word + GUARD) % IN_MOD
    quotient = center(residue // RADIX, OUT_MOD)
    assert quotient == (word + GUARD) // RADIX
    assert -GUARD <= word - RADIX * quotient <= GUARD
    return quotient


def sigmoid_interval(word):
    """Outward integer recurrence for exp(|word|/2^40), then exact gain."""
    numerator = abs(word)
    assert numerator <= 20 * GAP_SCALE
    unit = 1 << 96
    term_lo = term_hi = unit
    total_lo = total_hi = unit
    for i in range(1, 97):
        den = GAP_SCALE * i
        term_lo = term_lo * numerator // den
        term_hi = (term_hi * numerator + den - 1) // den
        total_lo += term_lo
        total_hi += term_hi
    # Bound the remaining tail by 4/3 times the first omitted term.
    # Subsequent term ratios are at most 20/98 < 1/4.
    den = GAP_SCALE * 97
    omitted = (term_hi * numerator + den - 1) // den
    total_hi += (4 * omitted + 2) // 3
    pos_lo = Fraction(1, 2) - Fraction(unit, unit + total_lo)
    pos_hi = Fraction(1, 2) - Fraction(unit, unit + total_hi)
    if word < 0:
        return -pos_hi, -pos_lo
    return pos_lo, pos_hi


def gain_word(gap):
    lo, hi = sigmoid_interval(rounded_coordinate(gap) * RADIX)
    code = round(lo * GAIN_SCALE)
    assert code == round(hi * GAIN_SCALE)
    return code


def dx(a, b):
    lower, upper = sigmoid_interval(a)
    lower_b, upper_b = sigmoid_interval(b)
    return lower_b - upper, upper_b - lower


def add_monomial(poly, exponent, scalar):
    k = exponent % (2 * N)
    if k >= N:
        k -= N
        scalar = -scalar
    value = (poly.get(k, 0) + scalar) % IN_MOD
    if value:
        poly[k] = value
    else:
        poly.pop(k, None)


def negacyclic_trace(poly):
    for g in TRACE_FOLD:
        folded = poly.copy()
        for exponent, value in poly.items():
            add_monomial(folded, exponent * g, value)
        poly = folded
    return poly


def trace_dot(query, k0, k1):
    product = {}
    inv_rank = pow(RANK, -1, IN_MOD)
    for i, q in enumerate(query):
        for j, (a, b) in enumerate(zip(k0, k1, strict=True)):
            add_monomial(product, i - j, q * (a - b) * inv_rank)
    traced = negacyclic_trace(product)
    assert all(k == 0 for k in traced)
    return center(traced.get(0, 0), IN_MOD)


def geometry():
    order = 2 * N
    assert all(not prime64(p) or pow(p, RANK, order) != 1 for p in range(3, P, 2))
    assert prime64(P) and pow(P, RANK, order) == 1 and pow(P, RANK // 2, order) != 1
    subgroup = {pow(P, i, order) for i in range(RANK)}
    representatives = [pow(5, i, order) for i in range(LANES * HEADS)]
    covered = {a * g % order for a in representatives for g in subgroup}
    assert covered == set(range(1, order, 2))
    assert pow(5, LANES * HEADS, order) in subgroup
    assert all(pow(5, s, order) not in subgroup for s in ROTATIONS)
    assert len(set(TRACE_FOLD)) == 6
    for d in range(-7, 8):
        monomial = {}
        add_monomial(monomial, d, 1)
        assert negacyclic_trace(monomial) == ({0: RANK} if d == 0 else {})
    for q in range(-2, 3):
        mid = q * RADIX
        assert [rounded_coordinate(mid + k) for k in (-GUARD - 1, -GUARD, GUARD, GUARD + 1)] == [q - 1, q, q, q + 1]
    return {"prime": P, "plaintext_input_modulus": IN_MOD, "plaintext_output_modulus": OUT_MOD,
            "cyclotomic_order": order, "slot_rank": RANK, "available_slots": len(representatives),
            "trace_galois_elements": TRACE_FOLD, "slot_wrap_element": pow(5, LANES * HEADS, order),
            "head_rotation_steps": ROTATIONS, "rounding_bound_f40_words": GUARD,
            "lattigo_two_power_of_t_minus_one": [(x - 1) & -(x - 1) for x in (IN_MOD, OUT_MOD)],
            "deterministic_ideal_gain_error_bound": str(Fraction(GUARD, 4 * GAP_SCALE) + Fraction(1, 2 * GAIN_SCALE)),
            "max_fused_quotient_integer_error_for_2^-13": MAX_STEP_ERROR}


def linear_fold(slots):
    # A wrap between canonical representatives includes Frobenius.
    # Mark those entries as unobserved instead of applying a fake wrap.
    for rotation in ROTATIONS:
        new = [None] * len(slots)
        for j in range(len(slots) - rotation):
            left, right = slots[j], slots[j + rotation]
            if left is not None and right is not None:
                new[j] = [(a + b) % OUT_MOD for a, b in zip(left, right, strict=True)]
        slots = new
    return slots


def single_key_head_fold(slots):
    state = slots
    for _ in range(HEADS - 1):
        base_rows = slots[:len(state) - LANES]
        rotated_rows = state[LANES:]
        state = [[(a + b) % OUT_MOD for a, b in zip(left, right, strict=True)]
                 for left, right in zip(base_rows, rotated_rows, strict=True)]
    return state


def exact_packet(sources, references):
    assert len(sources) == len(references) and len(sources) in (1, LANES)
    raw_values, scores, peak_step = [], [], 0
    for row, ref in zip(sources, references, strict=True):
        assert row["tokens"] == ref["tokens"]
        gaps = []
        outputs = []
        for h in range(HEADS):
            q, k0, k1 = (row[name][h] for name in ("query_f20", "previous_key_f20", "current_key_f20"))
            m = trace_dot(q, k0, k1)
            assert m == row["new_gap_f40"][h] == sum(a * (b - c) for a, b, c in zip(q, k0, k1, strict=True))
            coord = rounded_coordinate(m)
            peak_step = max(peak_step, abs(coord * RADIX - m))
            lo, hi = sigmoid_interval(m)
            code = gain_word(m)
            gain_error = max(abs(Fraction(code, GAIN_SCALE) - endpoint) for endpoint in (lo, hi))
            assert gain_error <= Fraction(GUARD, 4 * GAP_SCALE) + Fraction(1, 2 * GAIN_SCALE)
            gaps.append((m, coord, code))
            outputs.append([(u + v) * (GAIN_SCALE // 2) + code * (u - v)
                            for u, v in zip(ref["u"][h], ref["v"][h], strict=True)])
        raw_values.append(outputs)
        scores.append(gaps)
    slots = [raw_values[q % len(sources)][h] for h in range(HEADS) for q in range(LANES)]
    projected = linear_fold(slots)
    assert projected[:LANES] == single_key_head_fold(slots)
    worst = (-1, [])
    max_quantity = 0
    for q, ref in enumerate(references):
        before = [sum(row[j] for row in raw_values[q]) for j in range(FEATURES)]
        decoded = [center(word, OUT_MOD) for word in projected[q]]
        assert decoded == before
        for j, (numerator, target) in enumerate(zip(decoded, ref["real_target"], strict=True)):
            max_quantity = max(max_quantity, abs(numerator))
            error = abs(Fraction(numerator, OUTPUT_SCALE) - Fraction(target))
            if error > worst[0]:
                worst = (error, [q, j, numerator, float(target).hex()])
    assert worst[0] <= OUTPUT_EPS
    return {"lanes": len(sources) * HEADS, "features": len(sources) * FEATURES,
            "words_coords_gains_sha256": sha256(json.dumps(scores, separators=(",", ":")).encode()).hexdigest(),
            "coordinate_error_max_f40_words": peak_step, "max_abs_numerator": max_quantity,
            "max_abs_error_exact": str(worst[0]), "max_abs_error_outward": nextafter(float(worst[0]), inf),
            "worst_witness": worst[1]}


def artifact(name):
    raw = (BENCH / name).read_bytes()
    return json.loads(raw), sha256(raw).hexdigest()


def scale_ceiling(b158):
    witnesses = b158["records"][0]["range_witnesses"]
    witness = max(witnesses, key=lambda w: abs(float.fromhex(w["target_binary64"])))
    target = abs(Fraction(float.fromhex(witness["target_binary64"])))
    maximum = floor(Fraction(OUT_MOD // 2, VALUE_SCALE) / (target - OUTPUT_EPS))
    assert Fraction(OUT_MOD // 2, VALUE_SCALE * (maximum + 1)) < target - OUTPUT_EPS
    return {"maximum_uniform_gain_scale": maximum, "reference_witness": witness["coordinate"],
            "reference_binary64": witness["target_binary64"]}


def witness_point(m, q, k0, k1, pair):
    values = [list(map(int, arr)) for arr in (q, k0, k1)]
    integer = int(m)
    assert integer == sum(a * (b - c) for a, b, c in zip(*values, strict=True))
    return {"pair": list(pair), "f40": integer, "guarded": integer + GUARD,
            "coarse": rounded_coordinate(integer), "operands": values}


def first_collision(np, class_ids, labels):
    order = np.argsort(class_ids, kind="stable")
    ids = class_ids[order]
    vals = labels[order]
    k = int(np.flatnonzero((ids[:-1] == ids[1:]) & (vals[:-1] != vals[1:]))[0])
    return int(order[k]), int(order[k + 1])


def input_proof(np, words, witness):
    y = words + GUARD
    residue = y % P
    lifted = y // P % P
    r = int(np.unique(residue).size)
    upper = np.full(P, -1, dtype=np.int64)
    lower = np.full(P, P, dtype=np.int64)
    np.maximum.at(upper, residue, lifted)
    np.minimum.at(lower, residue, lifted)
    multiplicity = int((upper > lower).sum())
    r_second = int(np.unique(lifted).size)
    first = first_collision(np, residue, lifted)
    second = first_collision(np, lifted, y // RADIX % P)
    # A fixed lower residue modulo p^2 with a strongly separated
    # true quotient still rules out approximate coordinate extraction.
    order = np.argsort(y % RADIX, kind="stable")
    residues = y[order] % RADIX
    distances = center_vector(np, (y[order[1:]] // RADIX) - (y[order[:-1]] // RADIX))
    i = int(np.flatnonzero((residues[:-1] == residues[1:]) & (np.abs(distances) > 2 * MAX_STEP_ERROR))[0])
    fused = int(order[i]), int(order[i + 1])
    return {"occupied_mod_p": r, "mod_p_classes_with_distinct_first_lifts": multiplicity,
            "occupied_normalized_first_mod_p": r_second, "stage_one_witness": [witness(k) for k in first],
            "stage_two_witness": [witness(k) for k in second], "fused_witness": [witness(k) for k in fused],
            "one_digit_degree_lower_bound": r, "canonical_second_digit_degree_lower_bound": r_second,
            "fused_degree_lower_bound": r + multiplicity}


def center_vector(np, values):
    return (values + P // 2) % P - P // 2


def gain_collision(np, words, witness, ceiling):
    rounded = (words + GUARD) // RADIX
    coarse, origins = np.unique(rounded, return_index=True)
    low = np.searchsorted(coarse, ceil(Fraction(13 * GAP_SCALE, 4 * RADIX)))
    high = np.searchsorted(coarse, floor(Fraction(5 * GAP_SCALE, RADIX)))
    partners = np.searchsorted(coarse, coarse[low:high] + P)
    for i, j in zip(range(low, high), partners, strict=True):
        if j >= len(coarse) or coarse[j] != coarse[i] + P:
            continue
        a, b = int(origins[i]), int(origins[j])
        lo, hi = dx(int(words[a]), int(words[b]))
        if lo > 2 * GAIN_EPS and ceiling * (hi + 2 * GAIN_EPS) < P:
            return make_gain_collision(witness(a), witness(b), ceiling)
    raise ValueError("the prespecified all-scale witness search found no pair")


def make_gain_collision(a, b, ceiling):
    assert b["coarse"] - a["coarse"] == P
    lo, hi = dx(a["f40"], b["f40"])
    assert lo > 2 * GAIN_EPS and ceiling * (hi + 2 * GAIN_EPS) < P
    return {"inputs": [a, b], "true_gain_difference_interval": [str(lo), str(hi)],
            "strict_difference_lower_per_unit_scale": str(lo - 2 * GAIN_EPS),
            "strict_code_difference_upper_at_ceiling": str(ceiling * (hi + 2 * GAIN_EPS))}


def programmable_sign_probe(independent, b161, cpu_envelope):
    a, b = independent["inputs"]
    assert b161["lut_cells"] == 32768 and b161["output_field"] == 3065085953
    denominator = GAP_SCALE // 1024
    error = GAP_SCALE // 2048
    threshold = round(Fraction(a["f40"] + b["f40"], 2 * denominator))
    bounds = [[round(Fraction(pt["f40"] + sign * error, denominator)) for sign in (-1, 1)] for pt in (a, b)]
    assert bounds[0][1] < threshold <= bounds[1][0]
    lo = round(Fraction(-19 * GAP_SCALE - error, denominator))
    hi = round(Fraction(19 * GAP_SCALE + error, denominator))
    cells = {}
    for i in range(lo, hi + 1):
        turn, cell = divmod(i, b161["lut_cells"])
        gain = -1 if i < threshold else 1
        value = -gain if turn % 2 else gain
        assert cell not in cells or cells[cell] == value
        cells[cell] = value
    cheapest = min(b161["arms"], key=lambda arm: median(p["online_process_cpu_ns"] for p in arm["probes"]))
    return {"threshold_f10_index": threshold, "reachable_indices_for_two_actual_inputs": bounds,
            "admitted_index_bounds": [lo, hi], "anti_periodic_cells": len(cells),
            "requested_centered_sign_codes": [-1, 1], "output_field": b161["output_field"],
            "ordinary_serial_pbs_diagnostic_ns_per_input": median(p["online_process_cpu_ns"] for p in cheapest["probes"]),
            "ordinary_serial_pbs_serialized_blind_bank": cheapest["blind_rotation_key"]["serialized_bytes"],
            "average_ns_per_gap_if_every_other_operation_is_free": str(Fraction(cpu_envelope) / (LANES * HEADS))}


def row_coefficient_count(level):
    count = level + 1
    return 2 * N * 8 * count * (count + 1)


def priced_profile(total_digit_depth, kept):
    dot_level = total_digit_depth + kept + 2
    trace_level = dot_level - 1
    request = 2 * N * 8 * (3 * (dot_level + 1) + 2 * (kept + 2))
    relin = row_coefficient_count(dot_level)
    direct_trace = 6 * row_coefficient_count(trace_level)
    min_trace = row_coefficient_count(trace_level)
    one_head = row_coefficient_count(kept)
    head = 3 * one_head
    waive_value = 2 * row_coefficient_count(trace_level - 1) + one_head
    return {"guarded_extraction_arithmetic_depth": total_digit_depth, "kept_levels": kept,
            "dot_q_cap": dot_level, "trace_q_cap": trace_level, "head_q_cap": kept,
            "one_relinearization_key": relin, "three_head_keys": head,
            "one_high_trace_key": min_trace, "six_high_trace_keys": direct_trace,
            "minimum_key_coefficient_bytes_63_trace_switches": relin + min_trace + head,
            "one_key_each_63_trace_and_7_head_switches": relin + min_trace + one_head,
            "late_relin_one_key_each_fold": 2 * min_trace + one_head,
            "late_relin_one_key_each_fold_no_reserved_value_level": waive_value,
            "two_trace_key_coefficient_bytes_14_trace_switches": relin + 2 * min_trace + head,
            "direct_key_coefficient_bytes_6_trace_switches": relin + direct_trace + head,
            "five_request_ciphertext_coefficient_bytes": request,
            "one_projected_reply_ciphertext_coefficient_bytes": 2 * N * 8 * (kept + 1)}


def paid_models(b168, b171, b166):
    proj = [a for group in b168["draws"] for a in group if a["arm"] == "shared_weighted"]
    full = [a for a in b171["runs"] if a["arm"] == "shared_weighted"]
    assert len(proj) == len(full) == 4
    assert all(a["packet"]["output_gate"] for a in proj) and all(a["packet"]["pass"] for a in full)
    a, b = proj[0], full[0]
    b166proj = b166["projected_consumer_caps"]
    return {"B168": {"median_cpu_ns": median(a["packet"]["online_process_cpu_ns"] for a in proj),
                     "serialized_keys": a["key_bank"]["bytes"],
                     "serialized_request": sum(w["bytes"] for w in a["packet"]["request"]),
                     "serialized_reply": sum(w["wire"]["bytes"] for w in a["packet"]["reply"])},
            "B171": {"median_cpu_ns": median(a["packet"]["online_cpu_ns"] for a in full),
                     "serialized_keys": b["key_bank"]["bytes"],
                     "serialized_request": sum(w["bytes"] for w in b["packet"]["inputs"]),
                     "serialized_reply": b["packet"]["output"]["bytes"]},
            "B166_short_transport": {"median_cpu_ns": median(a["online_process_cpu_ns"] for a in b166proj["observations"]),
                                     "serialized_keys": b166proj["active_key_bytes"],
                                     "serialized_request": b166proj["input_bytes"],
                                     "serialized_reply": b166proj["output_bytes"]}}


def archives():
    names = {"projection": "batch-154-projection-fixture.json", "values": "batch-132-terminal-packed-attention-fixture.json",
             "B158": "batch-158-direct-gain-envelope.json", "B166": "batches-165-166-slot-transport-replay.json",
             "B168": "batch-168-shared-weighted-comparison-raw.json", "B171": "batch-171-shared-rms-diagnostic-raw.json",
             "B161": "batch-161-scalar-gain-raw.json"}
    data, fingerprints = {}, {}
    for name, file in names.items():
        data[name], fingerprints[name] = artifact(file)
    assert data["projection"]["b132_sha256"] == fingerprints["values"]
    assert data["B168"]["fixture_sha256"] == fingerprints["projection"]
    fingerprints["checkpoint"] = data["projection"]["checkpoint_sha256"]
    assert fingerprints["checkpoint"] == data["B158"]["checkpoint_sha256"]
    fingerprints["source"] = sha256(Path(__file__).read_bytes()).hexdigest()
    freeze = SPEC.read_bytes().split(b"\n## Decision\n", 1)[0]
    fingerprints["frozen_spec"] = sha256(freeze.rstrip() + b"\n").hexdigest()
    return data, fingerprints


def finite_packet_checks(data):
    projection, values = data["projection"], data["values"]
    return {"packet": exact_packet(projection["pairs"], values["pairs"]),
            "warmup": exact_packet([projection["warmup"]], [values["warmup"]])}


def load_point(point):
    m = sum(a * (b - c) for a, b, c in zip(*point["operands"], strict=True))
    assert m == point["f40"]
    assert point["guarded"] == m + GUARD and point["coarse"] == rounded_coordinate(m)
    return point["guarded"]


def verify_proof(witness):
    a, b = map(load_point, witness["stage_one_witness"])
    assert (a - b) % P == 0 and (a // P - b // P) % P != 0
    a, b = map(load_point, witness["stage_two_witness"])
    assert (a // P - b // P) % P == 0 and (a // RADIX - b // RADIX) % P != 0
    a, b = map(load_point, witness["fused_witness"])
    assert a % RADIX == b % RADIX
    assert abs(center(a // RADIX - b // RADIX, P)) > 2 * MAX_STEP_ERROR
    r = witness["occupied_mod_p"]
    r2 = witness["occupied_normalized_first_mod_p"]
    multiplicity = witness["mod_p_classes_with_distinct_first_lifts"]
    assert 1 <= r <= P and 1 <= r2 <= P and 1 <= multiplicity <= r
    assert witness["one_digit_degree_lower_bound"] == r
    assert witness["canonical_second_digit_degree_lower_bound"] == r2
    assert witness["fused_degree_lower_bound"] == r + multiplicity


def depth_costs(heads):
    first = max((x["one_digit_degree_lower_bound"] - 1).bit_length() for x in heads)
    sequential = max((x["one_digit_degree_lower_bound"] - 1).bit_length()
                     + (x["canonical_second_digit_degree_lower_bound"] - 1).bit_length() for x in heads)
    fused = max((x["fused_degree_lower_bound"] - 1).bit_length() for x in heads)
    return {"first_digit_only_optimistic": {str(kept): priced_profile(first, kept) for kept in (0, 6)},
            "fused_ideal_gain_grant": {str(kept): priced_profile(fused, kept) for kept in (0, 6)},
            "canonical_sequential": {str(kept): priced_profile(sequential, kept) for kept in (0, 6)}}


def validate(receipt):
    data, fingerprints = archives()
    assert receipt["bound_inputs"] == fingerprints
    assert receipt["roster"] == finite_packet_checks(data)
    assert receipt["basis_and_trace"] == json.loads(json.dumps(geometry()))
    assert receipt["scale_ceiling"] == scale_ceiling(data["B158"])
    assert receipt["paid_profiles"] == paid_models(data["B168"], data["B171"], data["B166"])
    assert receipt["full_waveform_sha256_i64le"] == data["B158"]["wide_f40_sha256_le_i64"]
    heads = receipt["head_extraction_witnesses"]
    assert len(heads) == HEADS
    for row in heads:
        verify_proof(row)
    for name in ("gain_witness", "independent_gain_witness"):
        a, b = receipt[name]["inputs"]
        load_point(a)
        load_point(b)
        assert receipt[name] == make_gain_collision(a, b, receipt["scale_ceiling"]["maximum_uniform_gain_scale"])
    assert receipt["coefficient_model"] == depth_costs(heads)
    assert receipt["next_programmable_sign_probe"] == programmable_sign_probe(
        receipt["independent_gain_witness"], data["B161"], receipt["paid_profiles"]["B168"]["median_cpu_ns"])
    value_width = receipt["finite_value_fold"]
    assert value_width["integer_bound"] == value_width["max_feature_sum_head_abs_caps"] * GAIN_SCALE < OUT_MOD // 2


def make_report(checkpoint):
    from experiments.stories_projection_ingress import integer_dot, preparation

    data, fingerprints = archives()
    np, arrays, projected, _, _, _ = preparation(checkpoint)
    triples, words = integer_dot(np, arrays, 20)
    digest = sha256(words.astype("<i8").tobytes()).hexdigest()
    assert words.shape == (8, 512, 512) and digest == data["B158"]["wide_f40_sha256_le_i64"]
    assert abs(int(words.max())) < IN_MOD // 2 - GUARD and abs(int(words.min())) < IN_MOD // 2 - GUARD
    assert sha256(checkpoint.read_bytes()).hexdigest() == fingerprints["checkpoint"]
    q, k0, k1 = triples
    def point(head, index):
        previous, current = divmod(index, 512)
        return witness_point(words[head, previous, current], q[head, current], k0[head, previous],
                             k1[head, current], (previous, current))
    heads = [input_proof(np, words[h].reshape(-1), lambda i: point(h, i)) for h in range(HEADS)]
    ceiling = scale_ceiling(data["B158"])
    cap = ceiling["maximum_uniform_gain_scale"]
    found = gain_collision(np, words[0].reshape(-1), lambda i: point(0, i), cap)
    independent = make_gain_collision(point(0, 448 * 512 + 361), point(0, 380), cap)
    features = np.abs(np.rint(np.ldexp(projected, 13)).astype(np.int64)).max(axis=1).sum(axis=0)
    max_cap = int(features.max())
    assert max_cap * GAIN_SCALE < OUT_MOD // 2
    paid = paid_models(data["B168"], data["B171"], data["B166"])
    return {"schema": "mollu/batch-173/guarded-coordinates/v1", "frozen_revision": "9d5ab73",
            "bound_inputs": fingerprints, "basis_and_trace": geometry(), "roster": finite_packet_checks(data),
            "full_waveform_sha256_i64le": digest, "head_extraction_witnesses": heads, "scale_ceiling": ceiling,
            "gain_witness": found, "independent_gain_witness": independent,
            "finite_value_fold": {"max_feature_sum_head_abs_caps": max_cap, "feature": int(features.argmax()),
                                  "integer_bound": max_cap * GAIN_SCALE},
            "coefficient_model": depth_costs(heads), "paid_profiles": paid,
            "next_programmable_sign_probe": programmable_sign_probe(independent, data["B161"], paid["B168"]["median_cpu_ns"]),
            "environment": {"system": platform.system(), "machine": platform.machine(),
                            "python": platform.python_version(), "numpy": np.__version__}}


def main():
    if not __debug__:
        raise RuntimeError("B173 requires enabled assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path, nargs="?", const=RECEIPT)
    parser.add_argument("--checkpoint", type=Path, default=CHECKPOINT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.verify is not None:
        validate(json.loads(args.verify.read_bytes()))
        print("B173 reproduced tracked packets, exact witnesses, and key geometry")
        return
    report = json.dumps(make_report(args.checkpoint), sort_keys=True, indent=2) + "\n"
    validate(json.loads(report))
    if args.output is None:
        print(report, end="")
    else:
        args.output.write_text(report)


if __name__ == "__main__":
    main()
