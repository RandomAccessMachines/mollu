"""Exact replay of the fixed B221 Stories260K reply coalescing candidates."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.b221_split_residual_preflight import FIELDS, N, PANEL
from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.replay_b219_small_field_receiver import words
from experiments.stories_b219_small_field_receiver import GATE, MODULI, fixture_bytes, numerators


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
RAW = BENCH / "batch-221-split-residual-raw.json"
GUARD = BENCH / "batch-221-split-residual-preflight.json"
ARCHIVE = BENCH / "batch-245-stories-parity-reply.json"
SPEC = ROOT / "research/batches/245-stories-parity-reply-spec.md"
CHECKPOINT = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"
DONOR_SHA = "d3cad441e720537061efafb80bde0b5450550bf94b3a01f9952090c4a3b19bbe"
BLOCK, FEATURES, HEADS = 512, 64, 8
WEIGHT, ERR = 32, 19


def centered(x, modulus):
    half = modulus // 2
    return (x + half) % modulus - half


def query_roots(field):
    nonsquare = next(x for x in range(2, field) if pow(x, (field - 1)//2, field) == field - 1)
    primitive = pow(nonsquare, (field - 1)//(2*PANEL), field)
    roots = [pow(primitive, 2*i+1, field) for i in range(PANEL)]
    require(len(set(roots)) == PANEL and all(pow(z, PANEL, field) == field - 1 for z in roots),
            "split query roots")
    return roots


def interpolate(query_polynomials, roots, field):
    width = len(query_polynomials[0])
    require(width in (HEADS, BLOCK), "supported block geometry")
    columns = list(zip(*query_polynomials, strict=True))
    inv = pow(PANEL, -1, field)
    ambient = [0]*N
    for layer in range(PANEL):
        weights = [inv*pow(root, -layer, field) % field for root in roots]
        for index, samples in enumerate(columns):
            value = sum(a*b for a, b in zip(weights, samples, strict=True))
            ambient[BLOCK*layer+index] = centered(value, field)
    return ambient


def evaluated_blocks(rows):
    """Independently multiply in each query factor F_t[X]/(X^512-root)."""
    value, products = [], [[], []]
    for row, root in rows:
        d = [v for feature in row["differences"] for v in reversed(feature)]
        value.append(d)
        for channel, replies in enumerate(products):
            block = [0]*BLOCK
            for i, coefficient in enumerate(d):
                for h, gain in enumerate(row["gain"][channel]):
                    target = i+h
                    if target < BLOCK:
                        block[target] += coefficient*gain
                    else:
                        block[target-BLOCK] += root*coefficient*gain
            if channel == 0:
                for f in range(FEATURES):
                    block[HEADS*f+7] += row["mean"][f] + (row["skip_f13"][f] << 17)
            replies.append(block)
    return value, products


def monomial(poly, shift):
    result = [0]*len(poly)
    for index, coefficient in enumerate(poly):
        wraps, pos = divmod(index+shift, len(poly))
        result[pos] = -coefficient if wraps % 2 else coefficient
    return result


def read_selected(poly, offset, roots, field):
    coefficients = [poly[BLOCK*i+HEADS*f+offset] % field for i in range(PANEL) for f in range(FEATURES)]
    replies = []
    for root in roots:
        for f in range(FEATURES):
            value = 0
            for coefficient in reversed(coefficients[f::FEATURES]):
                value = (value*root + coefficient) % field
            replies.append(value)
    return coefficients, replies


def phase_guard(field):
    q, p = MODULI["q"], MODULI["p"]
    half = (field-1)//2
    gain_l1 = PANEL*HEADS*half
    # The native singleton digit's >= midpoint branch includes -(q+1)/2.
    digit = (q+1)//2
    switch = (N*digit*ERR + (p//2)*(1+WEIGHT))//p
    tensor_correction = []
    arguments = []
    for has_mean_skip in (True, False):
        lower_num = N*ERR*(half+field*ERR) + has_mean_skip*ERR
        lower = (lower_num + (p//2)*(1+WEIGHT+WEIGHT**2))//p
        tensor_correction.append(lower)
        arguments.append(gain_l1*half + 2*has_mean_skip*half
                         + field*(gain_l1*ERR + lower + switch + has_mean_skip*ERR))
    peak = 2*max(arguments) + field*switch
    require(peak <= q//2, "prepared native parity guard")
    return {"field": field, "gain_l1_ceiling": gain_l1, "singleton_digit_ceiling": digit,
            "tensor_lowering_residual_ceilings": tensor_correction,
            "relin_or_galois_residual_ceiling": switch, "unmerged_argument_ceilings": arguments,
            "parity_argument_ceiling": peak, "centered_q_margin": q//2-peak}


def prior_error_corner(gain, value, field):
    """One reproducible protected unit-box corner at the first selected coefficient."""
    target = 7
    a_errors, d_errors = [0]*N, [0]*N
    terms = []
    for i, a in enumerate(gain):
        j = (target-i) % N
        sign = 1 if i <= target else -1
        term, ea, ed = max((sign*(a+field*u)*(value[j]+field*v), u, v)
                           for u in (-1, 1) for v in (-1, 1))
        a_errors[i], d_errors[j] = ea, ed
        terms.append(term)
    return sum(terms), [sha256(bytes(x+1 for x in error)).hexdigest() for error in (a_errors, d_errors)]


def field_check(raw, rows):
    field, start = raw["field"], raw["panel_start"]
    roots = query_roots(field)
    require(roots == raw["roots"], "real query roots")
    value_rows, query_products = evaluated_blocks(zip(rows, roots, strict=True))
    high, fine = [interpolate(channel, roots, field) for channel in query_products]
    original = [read_selected(poly, 7, roots, field) for poly in (high, fine)]
    upstream = (raw["fragments"][0]["after_skip"], raw["fragments"][1]["after_relin"])
    for native, (coefficients, replies) in zip(upstream, original, strict=True):
        require(native["wrapped_selected_arguments"] == 0 and native["selected_coefficients_sha256"] == words(coefficients)
                and native["ordered_queries_sha256"] == words(replies), "unchanged native release")

    direct, direct_replies = [], []
    for offset in range(1, HEADS):
        packed = [a+b for a, b in zip(high, monomial(fine, offset), strict=True)]
        errors, witnesses, channels = [], [], []
        for candidate, (_, expected) in zip((packed, monomial(packed, -offset)), original, strict=True):
            _, replies = read_selected(candidate, 7, roots, field)
            channels.append(replies)
            wrong = [(i, want, actual) for i, (want, actual) in enumerate(zip(expected, replies, strict=True))
                     if want != actual]
            require(wrong, "keyless shift passes one readout and needs independent review")
            errors.append(len(wrong))
            i, want, actual = wrong[0]
            witnesses.append({"tokens": rows[i//FEATURES]["tokens"], "feature": i % FEATURES,
                              "expected": want, "actual": actual})
        direct.append({"fine_shift": offset, "wrong_query_features_high_fine": errors,
                       "first_high_fine_witnesses": witnesses})
        direct_replies.append(channels)

    # Apply the involution to the difference, independently of the parity expectation.
    shifted = monomial(fine, -1)
    g = N+1
    total = [a+b for a, b in zip(high, shifted, strict=True)]
    for i, (a, b) in enumerate(zip(high, shifted, strict=True)):
        wraps, destination = divmod(i*g, N)
        total[destination] -= (a-b) * (-1 if wraps % 2 else 1)
    decoded = [c*pow(2, -1, field) % field for c in total]
    require(all(actual == (fine_word if i % 2 == 0 else high_word) % field
                for i, (actual, high_word, fine_word) in enumerate(zip(decoded, high, shifted, strict=True))),
            "all parity residue coefficients")
    repaired = [read_selected(decoded, offset, roots, field) for offset in (7, 6)]
    require(repaired == original, "parity repaired native digests")
    report = {"field": field, "panel_start": start, "roots": roots, "keyless": direct,
              "nonzero_off_class7_high_fine": [sum(word != 0 and i % HEADS != 7 for i, word in enumerate(poly))
                                              for poly in (high, fine)],
              "scale2_ambient_residue_sha256": words(c % field for c in total),
              "decoded_ambient_residue_sha256": words(decoded),
              "selected_high_fine_sha256": [words(x) for x, _ in repaired],
              "query_high_fine_sha256": [words(x) for _, x in repaired]}

    if (start, field) == (0, max(FIELDS)):
        gain = interpolate([row["gain"][0] for row in rows], roots, field)
        value = interpolate(value_rows, roots, field)
        base, seeds = prior_error_corner(gain, value, field)
        # At coefficient seven the query interpolation constant equals the
        # inverse-Vandermonde average of the high mean and skip across queries.
        mean_and_skip = [sum(row[name][0] << shift for row in rows)*pow(PANEL, -1, field)
                         for name, shift in (("mean", 0), ("skip_f13", 17))]
        base += sum(centered(x, field) for x in mean_and_skip)
        q = MODULI["q"]
        residue = original[0][0][0]
        observed = centered(2*base, q)*pow(2, -1, field) % field
        require(abs(base) <= q//2 < abs(2*base) and base % field == residue != observed,
                "one unit-prior-error boundary witness")
        report["protected_unit_error_corner"] = {
            "ambient_coefficient": 7, "gain_and_value_signed_error_vector_sha256": seeds,
            "unmerged_argument": base, "parity_argument": 2*base,
            "removed_q_carry": (2*base-centered(2*base, q))//q,
            "expected_coefficient": residue, "scale2_decoded_coefficient": observed}
    return report, [query for _, query in repaired], direct_replies


def signed_crt(field_values):
    modulus = prod(FIELDS)
    partials = [modulus//field for field in FIELDS]
    weights = [part*pow(part, -1, field) for field, part in zip(FIELDS, partials, strict=True)]
    return [centered(sum(v*w for v, w in zip(columns, weights, strict=True)), modulus)
            for columns in zip(*field_values, strict=True)]


def pricing(native):
    runs = native["field_runs"]
    request = sum(row[name]["bytes"] for row in runs
                  for name in ("same_realized_value_both_channels", "high_mean", "encrypted_skip_input"))
    request += sum(ch["gain"]["bytes"] for row in runs for ch in row["fragments"])
    original = sum(row["fragments"][0]["successor_result"]["bytes"] + row["fragments"][1]["degree_one_result"]["bytes"]
                   for row in runs)
    key, pairs = native["realized_shared_relin_key"]["bytes"], len(runs)
    word_bits = MODULI["q"].bit_length()
    require(original == pairs*2*(16*N+318) and key == 32*N+96, "B221 native shape and reply bytes")
    tight_q = (2*N*word_bits)//8
    tight_high = (2*N*(word_bits+MODULI["p"].bit_length()))//8
    return {"existing_request_bytes": request, "existing_reply_bytes": original,
            "packed_reply_bytes_forecast": pairs*(16*N+318),
            "coefficient_bit_floor_request": pairs*(4*tight_high+tight_q),
            "coefficient_bit_floor_original_reply": pairs*2*tight_q,
            "coefficient_bit_floor_packed_reply": pairs*tight_q,
            "existing_serialized_relin_key_bytes": key, "additional_galois_key_bytes_forecast": key+16,
            "additional_galois_coefficient_payload_bytes": 32*N, "galois_element": N+1,
            "common_public_monomial_coefficients_bytes": 8*N,
            "existing_relinearizations": 2*pairs, "added_galois_calls": pairs,
            "added_public_ciphertext_monomial_products": pairs, "added_public_ntt_setup_transforms": 1,
            "added_two_component_adds_or_subtracts": 3*pairs,
            "added_pointwise_q_monomial_words": 2*N*pairs,
            "added_galois_permuted_q_words": 2*N*pairs,
            "added_galois_key_coefficient_visit_bytes": 32*N*pairs,
            "existing_receiver_online_limb_transforms": 26*pairs,
            "additional_online_limb_transforms": 7*pairs, "original_reply_objects": 2*pairs,
            "packed_reply_objects": pairs}


def max_residual_error(reconstructed, rows):
    result, index = Fraction(-1), 0
    for i, (high, fine) in enumerate(zip(*reconstructed, strict=True)):
        row, f = rows[i//FEATURES], i % FEATURES
        target = Fraction(row["projection_target"][f])+Fraction(row["skip_target"][f])
        error = abs(Fraction(high, 2**30)+Fraction(fine, 2**46)-target)
        if error > result:
            result, index = error, i
    return result, index


def receipt():
    public_fixture = fixture_bytes()
    public = strict_json(public_fixture)
    forensic = strict_json(RAW.read_bytes())
    guard = strict_json(GUARD.read_bytes())
    fixture_sha = sha256(public_fixture).hexdigest()
    provenance = [BENCH / f"batch-{name}.json" for name in
                  ("132-terminal-packed-attention-fixture", "154-projection-fixture", "170-residual-rms-fixture")]
    require(all(strict_json(path.read_bytes())["checkpoint_sha256"] == CHECKPOINT for path in provenance[:2]),
            "unchanged Stories260K checkpoint")
    require(file_sha256(RAW) == DONOR_SHA and forensic["fixture_sha256"] == fixture_sha == guard["b219_fixture_sha256"]
            and forensic["preflight_sha256"] == file_sha256(GUARD) and forensic["status"] == "native_projection_and_residual_pass"
            and tuple(forensic["profile"]["fields"]) == FIELDS and forensic["profile"]["n"] == N
            and forensic["profile"]["panel"] == PANEL and forensic["signed_secret_weight"] == WEIGHT
            and forensic["gaussian_bound"] == 19.2 and all(forensic[word] == value for word, value in MODULI.items()),
            "real receiver source, exact cohort and native key profile")
    runs = forensic["draw"]["field_runs"]
    require([(run["panel_start"], run["field"]) for run in runs] == [(s, t) for s in (0, PANEL) for t in FIELDS],
            "complete field and panel schedule")
    panels = []
    reconstructed = [[], []]
    direct_reconstructed = [[[], []] for _ in range(1, HEADS)]
    for start in (0, PANEL):
        per_field, direct_per_field = [], []
        rows = public["rows"][start:start+PANEL]
        for run in (r for r in runs if r["panel_start"] == start):
            report, values, direct = field_check(run, rows)
            panels.append(report)
            per_field.append(values)
            direct_per_field.append(direct)
        for ch in range(2):
            reconstructed[ch].extend(signed_crt([v[ch] for v in per_field]))
            for offset, channels in enumerate(direct_reconstructed):
                channels[ch].extend(signed_crt([v[offset][ch] for v in direct_per_field]))

    result_fraction, _ = max_residual_error(reconstructed, public["rows"])
    unpacked_failures = []
    for shift, channels in enumerate(direct_reconstructed, start=1):
        error, i = max_residual_error(channels, public["rows"])
        require(error > GATE, "keyless shift misses the unchanged real-output gate")
        unpacked_failures.append({"fine_shift": shift, "max_absolute_model_error": str(error),
                                  "tokens_at_peak": public["rows"][i//FEATURES]["tokens"], "feature_at_peak": i % FEATURES,
                                  "high_fine_alias_at_peak": [channel[i] for channel in channels]})
    expected = [(high, fine) for row in public["rows"] for _, fine, high in numerators(row)]
    hashes = [words(v) for v in reconstructed]
    native_hashes = forensic["draw"]["signed_crt_query_major_sha256"]
    require(list(zip(*reconstructed, strict=True)) == expected and hashes == [native_hashes[2], native_hashes[1]]
            and result_fraction == Fraction(public["preflight"]["largest_exact_residual_error"]) <= GATE,
            "unchanged signed CRT and model contract")
    lower_gate = [phase_guard(t) for t in FIELDS]
    guard_with_prior = [2*(row["primary_unit_box_argument_ceiling"]+row["selected_low_skip_argument_ceiling"])
                        + row["field"]*local["relin_or_galois_residual_ceiling"]
                        for row, local in zip(guard["coefficient_envelopes"], lower_gate, strict=True)]
    require(max(guard_with_prior) > MODULI["q"]//2, "distinguish prepared inputs and guarded prior gain error")
    paths = [SPEC, Path(__file__).resolve(), RAW, GUARD, *provenance]
    return {"schema": "mollu/batch-245/stories-parity-reply/v1", "checkpoint_sha256": CHECKPOINT,
            "input_sha256": fixture_sha, "source_sha256": {str(path.relative_to(ROOT)): file_sha256(path) for path in paths},
            "n": N, "panel": PANEL, "fields": FIELDS, **MODULI,
            "prepared_keyless_relative_shifts_rejected": list(range(1, HEADS)),
            "keyless_real_residual_failures": unpacked_failures,
            "prepared_parity_conditional": "pass", "phase_guards": lower_gate, "panel_field_checks": panels,
            "prior_unit_error_parity_ceilings_excluding_original_relin": guard_with_prior,
            "role": "signed F30 residual and F46 fine at trusted release", "residue_scale": 2,
            "signed_crt_high_fine_sha256": hashes, "each_signed_crt_feature_count": len(expected),
            "ideal_max_absolute_model_error": str(result_fraction), "gate": str(GATE),
            "price": pricing(forensic["draw"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    payload = json.dumps(receipt(), indent=2, sort_keys=True, allow_nan=False)+"\n"
    if args.verify:
        require(payload == ARCHIVE.read_text(), "deterministic B245 archive replay")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
