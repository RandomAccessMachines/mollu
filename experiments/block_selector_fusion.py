"""Exact qPR block selector test with the existing B220 row semantics."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from experiments.execution_provenance import require, strict_json


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-220-protected-carrier-native.json"
RECEIPT = ROOT / "benchmarks/batch-230-block-selector-fusion.json"
N, RANK, ACTIVE, AUX = 4, 2, 17*41, 97
SECRET = (1, 0, -1, 0)
SHIFTS = (1, 3, -2)
INPUT = (
    ((320, 180, 696, 170), (19, 560, 120, 420)),
    ((666, 25, 350, 22), (540, 120, 30, 391)),
)


def coefficients(a, b, sign=1):
    return tuple(x+sign*y for x, y in zip(a, b, strict=True))


def residues(x, modulus):
    return tuple(y % modulus for y in x)


def centered(x, modulus):
    return tuple((y+modulus//2) % modulus-modulus//2 for y in x)


def multiply(a, b):
    out = [0]*len(a)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            index = i+j
            out[index % len(a)] += (-1 if index >= len(a) else 1)*x*y
    return tuple(out)


def phase(pair):
    return coefficients(pair[0], multiply(pair[1], SECRET))


def combine(a, b, sign=1, modulus=None):
    out = tuple(coefficients(x, y, sign) for x, y in zip(a, b, strict=True))
    return out if modulus is None else tuple(residues(c, modulus) for c in out)


def rotate(words, exponent):
    n = len(words)
    out = [0]*n
    for i, value in enumerate(words):
        cycles, j = divmod(i+exponent, n)
        out[j] = -value if cycles % 2 else value
    return tuple(out)


def shift_strands(lanes, exponent):
    out = [None]*len(lanes)
    for j, word in enumerate(lanes):
        power, destination = divmod(j+exponent, len(lanes))
        out[destination] = rotate(word, power)
    return tuple(out)


def shift_pairs(lanes, exponent):
    return tuple(zip(*(shift_strands(parts, exponent) for parts in zip(*lanes, strict=True)), strict=True))


def interleave(lanes):
    return tuple(x for words in zip(*lanes, strict=True) for x in words)


def key_rows(index, bit):
    modulus = ACTIVE*AUX
    noise = tuple(tuple(((j+1)*(index+2)+3*k) % 7-3 for j in range(N)) for k in range(2))
    rows = []
    for k, (payload, error) in enumerate(zip(((1, 0, 0, 0), SECRET), noise, strict=True)):
        mask = tuple((107 + 881*index + 3109*k + (index+7)*(j+3)**3) % modulus for j in range(N))
        signal = tuple(AUX*bit*x for x in payload)
        body = coefficients(coefficients(signal, error), multiply(mask, SECRET), -1)
        row = residues(body, modulus), mask
        require(residues(phase(row), modulus) == residues(coefficients(signal, error), modulus), "realized GSW row phase")
        rows.append(row)
    return tuple(rows), noise


def contract(digits, rows, errors):
    product = tuple(residues(coefficients(multiply(digits[0], rows[0][i]), multiply(digits[1], rows[1][i])),
                             ACTIVE*AUX) for i in range(2))
    err = coefficients(multiply(digits[0], errors[0]), multiply(digits[1], errors[1]))
    return product, err


def lower(raw, raw_error, intended_increment):
    """Check the unwrapped local integer error and both modular phases."""
    rounding = tuple(centered(x, AUX) for x in raw)
    quotient = tuple(tuple(((x-y)//AUX) % ACTIVE for x, y in zip(a, b, strict=True))
                     for a, b in zip(raw, rounding, strict=True))
    numerator = coefficients(raw_error, phase(rounding), -1)
    require(all(x % AUX == 0 for x in numerator), "exact phase quotient divisibility")
    error = tuple(x//AUX for x in numerator)
    signal = tuple(AUX*x for x in intended_increment)
    require(residues(phase(raw), ACTIVE*AUX) == residues(coefficients(signal, raw_error), ACTIVE*AUX), "prelower phase")
    require(residues(phase(quotient), ACTIVE) == residues(coefficients(intended_increment, error), ACTIVE), "postlower phase")
    return quotient, error


def ideal_phases(state):
    return tuple(residues(phase(c), ACTIVE) for c in state)


def sequential(bits, keys):
    current = INPUT
    locals_ = []
    for bit, exponent, (rows, errors) in zip(bits, SHIFTS, keys, strict=True):
        shifted = shift_pairs(current, exponent)
        following = []
        local = []
        for original, other in zip(current, shifted, strict=True):
            diff = combine(other, original, -1, ACTIVE)
            raw, err = contract(tuple(centered(c, ACTIVE) for c in diff), rows, errors)
            inc = tuple(bit*v for v in phase(diff))
            switched, correction = lower(raw, err, inc)
            following.append(combine(original, switched, 1, ACTIVE))
            local.append(correction)
        current = tuple(following)
        locals_.append(local)
    return current, locals_


def combined_full_width_raw(keys):
    """Premix the existing embedded key rows at the full logical degree."""
    zero = (0,)*N
    digits = tuple(centered(interleave(parts), ACTIVE) for parts in zip(*INPUT, strict=True))
    output = []
    for component in range(2):
        signal = (0,)*(N*RANK)
        for k, digit in enumerate(digits):
            mixed_row = (0,)*(N*RANK)
            for exponent, (rows, _) in zip(SHIFTS, keys, strict=True):
                embedded = interleave((rows[k][component], zero))
                mixed_row = coefficients(mixed_row, coefficients(ideal_rotate(embedded, exponent), embedded, -1))
            signal = coefficients(signal, multiply(digit, mixed_row))
        output.append(residues(signal, ACTIVE*AUX))
    return tuple(output)


def fused(bits, keys):
    zero = (0,)*N
    sums = [(zero, zero) for _ in INPUT]
    error_sums = [zero for _ in INPUT]
    modulus = ACTIVE*AUX
    for j, pair in enumerate(INPUT):
        digits = tuple(centered(c, ACTIVE) for c in pair)
        for exponent, (rows, errors) in zip(SHIFTS, keys, strict=True):
            raw, err = contract(digits, rows, errors)
            power, dst = divmod(j+exponent, RANK)
            moved = tuple(rotate(c, power) for c in raw)
            sums[dst] = combine(sums[dst], moved, 1, modulus)
            sums[j] = combine(sums[j], raw, -1, modulus)
            error_sums[dst] = coefficients(error_sums[dst], rotate(err, power))
            error_sums[j] = coefficients(error_sums[j], err, -1)
    require(tuple(interleave(parts) for parts in zip(*sums, strict=True)) == combined_full_width_raw(keys),
            "source-major raw sum matches premixed logical key before centered lower")
    before = ideal_phases(INPUT)
    result, mistakes = [], []
    for j, (raw, err) in enumerate(zip(sums, error_sums, strict=True)):
        intended = zero
        for bit, exponent in zip(bits, SHIFTS, strict=True):
            if bit:
                intended = coefficients(intended, coefficients(shift_strands(before, exponent)[j], before[j], -1))
        switched, correction = lower(raw, err, intended)
        result.append(combine(INPUT[j], switched, 1, ACTIVE))
        mistakes.append(correction)
    return tuple(result), mistakes


def monomial(power):
    total = N*RANK
    return tuple(0 if i != power % total else (-1 if (power//total) % 2 else 1) for i in range(total))


def ideal_rotate(words, power):
    return multiply(words, monomial(power))


def exact_fixture():
    initial_stages = ideal_phases(INPUT)
    initial = interleave(initial_stages)
    wrap_shifts = range(-2*N*RANK, 2*N*RANK)
    for power in wrap_shifts:
        expected = ideal_rotate(initial, power)
        require(interleave(shift_strands(initial_stages, power)) == expected, "independent ring/strand wrap")
    results = []
    for bits in ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)):
        keys = tuple(key_rows(i, bit) for i, bit in enumerate(bits))
        ideal = monomial(sum(bit*power for bit, power in zip(bits, SHIFTS, strict=True)))
        exact = residues(multiply(initial, ideal), ACTIVE)
        ideal_fused = initial
        for bit, power in zip(bits, SHIFTS, strict=True):
            if bit:
                ideal_fused = coefficients(ideal_fused, coefficients(ideal_rotate(initial, power), initial, -1))
        require(exact == residues(ideal_fused, ACTIVE), "one-hot ideal fusion")
        serial, seq_err = sequential(bits, keys)
        packed, fused_err = fused(bits, keys)
        propagated = (0,)*(N*RANK)
        for bit, power, errors in zip(bits, SHIFTS, seq_err, strict=True):
            if bit:
                propagated = ideal_rotate(propagated, power)
            propagated = coefficients(propagated, interleave(errors))
        seq_phi, fused_phi = interleave(ideal_phases(serial)), interleave(ideal_phases(packed))
        require(seq_phi == residues(coefficients(exact, propagated), ACTIVE), "sequential propagated local error")
        require(fused_phi == residues(coefficients(exact, interleave(fused_err)), ACTIVE), "fused local error")
        results.append({"selector": bits, "ideal_phase": exact, "sequential_realized_phase": seq_phi,
                        "fused_realized_phase": fused_phi, "sequential_propagated_error": propagated,
                        "fused_error": interleave(fused_err)})
    require(any(r["sequential_realized_phase"] != r["fused_realized_phase"] for r in results), "legal different realized errors")
    # The two live bits violate the actual sampler promise. Even ideal
    # switching cannot replace X¹ X³ by 1+(X¹−1)+(X³−1).
    serial = monomial(4)
    fused_ideal = coefficients(coefficients(monomial(1), monomial(3)), monomial(0), -1)
    require(serial != fused_ideal, "nonexclusive two-bit failure")
    return {"moduli": [17, 41, AUX], "physical_degree": N, "rank": RANK, "secret": SECRET,
            "public_exponents": SHIFTS, "logical_rotation_checks": len(wrap_shifts), "legal_patterns": results,
            "equal_full_width_raw_accumulators": len(results),
            "nonexclusive_ideal_counterexample": {"selector": [1, 1, 0], "input": monomial(0),
                                                     "sequential_phase": serial, "fused_phase": fused_ideal}}


def work_model():
    data = RAW.read_bytes()
    b220 = strict_json(data)
    n, rank, dimension = b220["n"], b220["rank"], 687
    require((n, rank, b220["target_weight"], b220["blind_rotation_row_count"]) == (512, 32, 32, 2*dimension)
            and all(r["external_products"] == dimension*rank for r in b220["results"]), "B220 realized schedule")
    blocks = dimension//3
    seq = {"limb_transforms": 36, "gadget_montgomery_products": 36, "monomial_montgomery_products": 12,
           "lowering_scalar_products": 12, "residue_adds_and_subtractions": 54}
    joint = {"limb_transforms": 12, "gadget_montgomery_products": 36, "monomial_montgomery_products": 18,
             "lowering_scalar_products": 4, "residue_adds_and_subtractions": 62}
    for schedule in (seq, joint):
        schedule["counted_pointwise_products"] = sum(schedule[k] for k in ("gadget_montgomery_products",
                                                                            "monomial_montgomery_products", "lowering_scalar_products"))
    raw_scratch = rank*2*3*n*8
    old_monomial_bytes, new_monomial_bytes = (2*n*n*k*8 for k in (2, 3))
    q, p, r, h = (b220[k] for k in ("q", "p", "aux", "target_weight"))
    key_argument_bound = n*(q*p-1)*19
    lower_bound = (h+1)*(r-1)//2
    ceilings = {"sequential": 3*((key_argument_bound+lower_bound)//r),
                "fused": (6*key_argument_bound+lower_bound)//r}
    source = ROOT / "experiments/quantized"
    tfhe_version = "v0.6.2-0.20261130111809-1aaad14d98de"
    require(f"github.com/sp301415/tfhe-go {tfhe_version}" in (source/"go.mod").read_text(), "pinned ParamsUint2 source")
    return {"b220_raw_sha256": sha256(data).hexdigest(), "physical_degree": n, "strands": rank,
            "b220_driver_sha256": sha256((source/"stories_protected_carrier_test.go").read_bytes()).hexdigest(),
            "tfhe_go_version": tfhe_version, "secret_block_size": 3,
            "blocks_per_address": blocks, "b220_charged_contractions_per_address_both_modes": dimension*rank,
            "per_block_per_strand_scaled_by_degree_except_limb_calls": {"sequential": seq, "fused": joint},
            "per_address_limb_transforms": {"sequential": blocks*rank*seq["limb_transforms"], "fused": blocks*rank*joint["limb_transforms"]},
            "per_address_transformed_prime_coefficient_visits": {"sequential": blocks*rank*n*seq["limb_transforms"],
                                                                 "fused": blocks*rank*n*joint["limb_transforms"]},
            "per_address_counted_pointwise_products": {"sequential": blocks*rank*n*seq["counted_pointwise_products"],
                                                         "fused": blocks*rank*n*joint["counted_pointwise_products"]},
            "explicit_raw_sum_scratch_bytes": raw_scratch,
            "modeled_local_scratch_bytes_excluding_shared_pools": {"sequential": 12*n*8, "fused": raw_scratch+8*n*8},
            "full_monomial_table_coefficient_bytes": {"sequential": old_monomial_bytes, "fused": new_monomial_bytes},
            "unchanged_serialized_selector_bank_bytes": next(k["bytes"] for k in b220["eval_keys"] if k["name"] == "qPR_binary_switch_rows"),
            "unchanged_serialized_donor_bank_total_bytes": sum(k["bytes"] for k in b220["eval_keys"]),
            "conditional_error_ceiling_per_block": {"row_bound": 19, **ceilings},
            "conditional_whole_rotor_error_ceiling": {mode: blocks*ceiling for mode, ceiling in ceilings.items()},
            "pre_chart_carrier_guard_threshold": p//2}


def replay():
    return {"schema": "mollu/batch-230/block-selector-fusion/v1", "native_execution": False,
            "decision": "same_bank_block_fusion_survives_exact_phase_and_work_screen_precision_unqualified",
            "exact_fixture": exact_fixture(), "work_model": work_model()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False)+"\n"
    if args.verify:
        require(result == RECEIPT.read_text(), "B230 exact replay changed")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
