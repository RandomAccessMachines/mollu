"""Exact transparent high-square and degree-two drop at the B250 bases."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.stories_b248_quadratic_prepared import Codec, centered, product_exact, psi
from experiments.stories_b250_split_rms_energy import (
    ARCHIVE as B250, BASELINE, B170, GATE, LANES, FEATURES, N,
    baseline_inventory, chart, cost, encode_in_slot_order, exact_inputs,
    integer_partials, quantize, ring_fold, split_slot_order,
)


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/258-late-bgv-square-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-258-late-bgv-square.json"
B250_SHA = "577150b848404c9cc44b04f110ad1590f76991b27563fb86fd6441fcf67d2554"
F_G, F_D = 10, 12
UNIT = 1 << (F_G+F_D)
ENERGY_OFFSET = 9*UNIT**2
STRIDE = 4
SUBRING = N//STRIDE
FOLD_SHIFTS = (32, 64, 128, 256, 512, 1024)


def digest(words):
    return sha256(json.dumps(words, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def signed_decoder_residue(word, modulus):
    return (word+modulus//2) % modulus-modulus//2


def square_coefficients(poly):
    square = product_exact(poly, poly, [0]*len(poly))
    for k in (0, 1, len(poly)//4, len(poly)//2, len(poly)-1):
        direct = sum(x*poly[(k-j) % len(poly)]*(1 if j <= k else -1) for j, x in enumerate(poly))
        require(square[k] == direct, f"direct signed square coefficient {k}")
    return square


def transparent_drop(argument, field, q0, dropped):
    # The other components and their remainders are zero. Check the actual
    # coefficient rounding independently of the t-scaled quotient identity.
    high = q0*dropped
    inv_high = pow(field, -1, high)
    inv_dropped = pow(field, -1, dropped)
    quotient, remainders = [], []
    for word in argument:
        require(abs(word) <= high//2, "input to drop must be the actual high centered argument")
        phase = word*inv_high % high
        rho = centered(word*inv_dropped, dropped)
        q, rem = divmod(word-field*rho, dropped)
        rounded_phase = (phase+dropped//2)//dropped
        require(rem == 0 and (phase-rho)//dropped == rounded_phase, "component drop rounding")
        require(field*rounded_phase % q0 == q % q0, "t-scaled quotient correspondence")
        quotient.append(q)
        remainders.append(rho)
    return quotient, remainders


def fixture_values(records):
    residual = [[sum(parts) for parts, _, _ in integer_partials(gains, features, F_G, F_D)]
                for _, gains, features, _, _ in records]
    energy = [sum(r*r for r in row)-ENERGY_OFFSET for row in residual]
    return residual, energy


def row_order(rows):
    return [rows[q][f] for f in range(FEATURES) for q in range(LANES)]


def query_rows(words):
    return [[words[q+f*LANES] for f in range(FEATURES)] for q in range(LANES)]


def read_frame(codec, order, poly, scale):
    natural = codec.evaluate(poly)
    inv_scale = pow(scale, -1, codec.t)
    values = [natural[i][0]*inv_scale % codec.t for i in order]
    count = LANES*FEATURES
    require(values[:count] == values[count:], "both codec rows share each replicated feature")
    return values[:count]


def wraps(lift, realized, modulus):
    require(all((a-b) % modulus == 0 for a, b in zip(lift, realized, strict=True)), "residue recurrence")
    changed = [(i, a, b) for i, (a, b) in enumerate(zip(lift, realized, strict=True)) if a != b]
    witness = None
    if changed:
        i, a, b = changed[0]
        witness = {"physical_coefficient": STRIDE*i, "integer_argument": a,
                   "decoder_argument": b, "modulus_multiple": (a-b)//modulus}
    peak = max(map(abs, lift))
    return {"peak_absolute_argument": peak, "minimum_modulus_for_no_wrap": 2*peak+1,
            "wrapped_coefficients": len(changed), "first_wrap": witness}


def stage(codec, order, modulus, scale, lift, expected, tokens, local=None):
    local = lift if local is None else local
    actual = [signed_decoder_residue(word, modulus) for word in local]
    result = read_frame(codec, order, actual, scale)
    mismatches = [i for i, (r, e) in enumerate(zip(result, expected, strict=True)) if r != e % codec.t]
    first = None
    if mismatches:
        i = mismatches[0]
        q, f = i % LANES, i//LANES
        first = {"tokens": tokens[q], "feature": f, "expected_field_word": expected[i] % codec.t,
                 "actual_field_word": result[i]}
    report = {"modulus": modulus, "scale": scale, "unwrapped_lift": wraps(lift, actual, modulus),
              "local_wrapped_coefficients": sum(x != y for x, y in zip(local, actual, strict=True)),
              "wrong_queries": len({i % LANES for i in mismatches}),
              "wrong_physical_slots": len(mismatches)*(N//len(expected)), "first_wrong_slot": first,
              "decoder_coefficients_sha256": digest(actual), "field_slots_sha256": digest(result)}
    return report, actual, result


def fixture_lift(codec, order, full_root, residual):
    source = row_order(residual)
    require(pow(full_root, STRIDE, codec.t) == codec.psi[0], "same plaintext roots in the subring")
    full = split_slot_order(N)
    half = SUBRING//2
    require([i % SUBRING for i in full] == order[:half]*STRIDE+order[half:]*STRIDE, "actual nested slot order")
    poly = encode_in_slot_order(codec, order, source*2)
    for j in (0, 1, LANES-1, LANES, SUBRING//2, SUBRING-1):
        point = pow(codec.psi[0], 2*order[j]+1, codec.t)
        value = 0
        for coeff in reversed(poly):
            value = (value*point+coeff) % codec.t
        require(value == source[j % (LANES*FEATURES)] % codec.t, "direct Horner check of the lift")
    return poly


def field_run(field, q0, dropped, residual, energies, tokens):
    high = q0*dropped
    out_scale = pow(dropped, -1, field)
    codec, order = Codec(SUBRING, field, 1), split_slot_order(SUBRING)
    root, _ = psi(N, field, 1)
    a = fixture_lift(codec, order, root, residual)
    src = row_order(residual)
    high_residual, _, high_read = stage(codec, order, high, 1, a, src, tokens)
    require(high_residual["wrong_queries"] == 0, "granted high residual must be clean")
    copy_quotient, copy_rho = transparent_drop(a, field, q0, dropped)
    low_residual, _, low_read = stage(codec, order, q0, out_scale, copy_quotient, src, tokens)
    low_residual["maximum_absolute_body_remainder"] = max(map(abs, copy_rho))

    sq = square_coefficients(a)
    square_words = [r*r for r in src]
    high_square, high_actual, _ = stage(codec, order, high, 1, sq, square_words, tokens)
    quotient, rho = transparent_drop(high_actual, field, q0, dropped)
    drop, actual, _ = stage(codec, order, q0, out_scale, quotient, square_words, tokens)
    drop["maximum_absolute_body_remainder"] = max(map(abs, rho))
    drop["remainder_sha256"] = digest(rho)

    sums = query_rows(square_words)
    lift, folds = quotient, []
    for shift in FOLD_SHIFTS:
        step = shift//LANES
        sums = [[v+r[(f+step) % FEATURES] for f, v in enumerate(r)] for r in sums]
        gal = pow(5, shift, 2*SUBRING)
        lift, local = ring_fold(lift, gal), ring_fold(actual, gal)
        fold, actual, _ = stage(codec, order, q0, out_scale, lift, row_order(sums), tokens, local)
        folds.append({"shift": shift, **fold})
    require(lift == [FEATURES*x if i % FEATURES == 0 else 0 for i, x in enumerate(quotient)],
            "direct coefficient trace matches six signed automorphisms")
    bias = centered(-ENERGY_OFFSET*out_scale, field)
    lift[0] += bias
    actual[0] += bias
    energy_words = energies*FEATURES
    ideal_fold_read = read_frame(codec, order, lift, out_scale)
    unwrapped_missed = sum(r != e % field for r, e in zip(ideal_fold_read, energy_words, strict=True))
    final, _, final_read = stage(codec, order, q0, out_scale, lift, energy_words, tokens, actual)
    require(all(final_read[f*LANES:(f+1)*LANES] == final_read[:LANES] for f in range(FEATURES)),
            "feature trace forced the same energy in every feature")
    reports = {"t": field, "ordered_q": [q0, dropped], "high_residual": high_residual,
               "optional_low_residual": low_residual, "high_square": high_square, "degree_two_drop": drop,
               "low_feature_folds": folds, "energy": {**final, "normalized_scalar_argument": bias,
                   "wrong_slots_without_low_centering": unwrapped_missed*(N//len(energy_words))}}
    return reports, (high_read, low_read, final_read[:LANES])


def signed_release(fields, frames):
    m = prod(fields)
    factors = [m//t*pow(m//t, -1, t) for t in fields]
    return [centered(sum(coeff*v for coeff, v in zip(factors, slot, strict=True)), m)
            for slot in zip(*frames, strict=True)]


def assess(words, targets, refs, denominator, energy=False):
    coordinates = [Fraction(x, denominator) for x in words]
    if energy:
        coordinates = [chart(x+9) for x in coordinates]
    errors = [(abs(a-b), abs(a-c)) for a, (b, c) in zip(coordinates, refs, strict=True)]
    missed = [max(pair) > GATE or (energy and not -1 < a < 1)
              for a, pair in zip(coordinates, errors, strict=True)]
    return {"max_errors_prepared_model": [str(max(axis)) for axis in zip(*errors, strict=True)],
            "missed_error_budgets_prepared_model": [sum(e > GATE for e in axis) for axis in zip(*errors, strict=True)],
            "outside_energy_chart": sum(not -1 < a < 1 for a in coordinates) if energy else 0,
            "missed_accuracy_gate": sum(missed), "wrong_signed_integers": sum(x != y for x, y in zip(words, targets, strict=True)),
            "decoded_sha256": digest(words)}


def comparison(numbers):
    fields = len(numbers)
    q0, dropped = numbers[0]["ordered_q"]
    q_bits = [q0.bit_length(), dropped.bit_length()]
    minimum = max(x["energy"]["unwrapped_lift"]["minimum_modulus_for_no_wrap"] for x in numbers)
    high_contract = cost(q_bits, 17, fields, (1, 3, 0, 6))
    low_contract = cost(q_bits, 17, fields, (1, 3, 0, 6), residual_low=True)
    return {"retain_high_residual_forecast": high_contract, "low_copy_forecast": low_contract,
            "fixed_d_no_wrap_energy_modulus": minimum, "fixed_d_no_wrap_energy_bits": minimum.bit_length()}


def replay():
    require(file_sha256(B250) == B250_SHA, "pinned B250 donor")
    donor = strict_json(B250.read_bytes())
    raw, records = exact_inputs()
    fixture_hash = sha256(raw).hexdigest()
    require(fixture_hash == donor["fixture_sha256"] and file_sha256(B170) == donor["source_sha256"][str(B170.relative_to(ROOT))],
            "prepared and original fixtures")
    target = quantize(records, F_G, F_D)
    require(target["passes"] and digest(target) == digest(donor["best_one"]) == digest(donor["best_two"]),
            "B250 exact selected quantizer")
    ckks = baseline_inventory(BASELINE, donor["b249_native_inventory"], fixture_hash)
    residuals, energies = fixture_values(records)
    residual_ref = row_order([[f[2:4] for f in row[2]] for row in records])
    energy_ref = [row[3:5] for row in records]
    target_residual = row_order(residuals)
    tokens = [row[0] for row in records]
    ideal_residual = assess(target_residual, target_residual, residual_ref, UNIT)
    ideal_energy = assess(energies, energies, energy_ref, UNIT**2, energy=True)
    require(ideal_energy["missed_accuracy_gate"] == ideal_residual["missed_accuracy_gate"] == 0, "unchanged ideal gates")

    # Odd-modulus midpoints, sign and zero also exercise the independent phase drop identities.
    midpoint = 97*113//2
    check = (0, 17*56+113, -(17*56+113), midpoint, -midpoint)
    toy, _ = transparent_drop(check, 17, 97, 113)
    require(toy[0] == 0 and toy[1] == -toy[2] == 1 and toy[3] == -toy[4], "signed quotient boundary toy")
    fields, outputs = [], []
    for row in donor["canonical_early_drop_witnesses"]:
        analysis, readouts = field_run(row["field"], row["q0"], row["dropped_prime"], residuals, energies, tokens)
        fields.append(analysis)
        outputs.append(readouts)

    deployments = []
    for indices in ([0], [1, 2]):
        ts = [fields[i]["t"] for i in indices]
        high, low, energy = (signed_release(ts, [outputs[i][j] for i in indices]) for j in range(3))
        deployments.append({"fields": ts, "high_residual": assess(high, target_residual, residual_ref, UNIT),
                            "optional_low_residual": assess(low, target_residual, residual_ref, UNIT),
                            "energy": assess(energy, energies, energy_ref, UNIT**2, energy=True),
                            "forecast": comparison([fields[i] for i in indices])})
    return {"schema": "mollu/batch-258/late-bgv-square/v1", "fixture_sha256": fixture_hash,
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p) for p in (SPEC, Path(__file__), B250, B170)},
            "physical_degree": N, "coefficient_subring_degree": SUBRING, "quantizer": [F_G, F_D],
            "ideal": {"residual": ideal_residual, "energy": ideal_energy}, "fields": fields,
            "signed_releases": deployments, "unchanged_ckks_native": ckks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.verify:
        require(ARCHIVE.read_text() == rendered, "B258 exact replay")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
