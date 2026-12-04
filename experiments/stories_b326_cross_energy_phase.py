"""Exact phase tests for a factored cross-energy BGV statistic."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import gcd
from pathlib import Path

from experiments import replay_b323_rms_scalar as b323
from experiments import stories_b266_bgv_row_pair as b266
from experiments.execution_provenance import file_sha256, require
from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b248_quadratic_prepared import Codec, product_exact
from experiments.stories_b258_late_bgv_square import transparent_drop
from experiments.stories_b259_high_fold_drop import COMPOSED


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/326-cross-energy-phase-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-326-cross-energy-phase.json"
POINTS = {
    4096: (17592185659393, 144115188075749377, 40961, 1162240, 719872),
    8192: (17592185438209, 144115188075134977, 65537, 1439744, 997376),
}
FIELDS = {
    (5, 12): {4096: 8898840051713, 8192: 8898840051713},
    (4, 13): {4096: 8899605405697, 8192: 8899605430273},
}
SHIFTS = (32, 64, 128, 256, 512, 1024)
PERTURB = F(3, 25000)


def digest(words):
    return sha256(json.dumps(words, separators=(",", ":")).encode()).hexdigest()


def residual(factors):
    return [[sum(a * b for a, b in zip(g, row, strict=True)) + off
             for row, off in zip(ds, offsets, strict=True)] for g, ds, offsets in factors]


def exact_gates(rows, words, energies):
    prepared_rows, reference = b323.inputs()
    gamma = [F(g) for g in reference["gamma"]]
    coeffs = [F(c) for c in reference["chebyshev"]]
    Y, Y_model = [], []
    for row, model in zip(prepared_rows, reference["pairs"], strict=True):
        y = b323.prepared_row(b323.operands(row))
        gain = b323.chebyshev(coeffs, b323.chart(sum(x*x for x in y)))
        Y.append([v*g*gain for v, g in zip(y, gamma, strict=True)])
        Y_model.append([F(v) for v in model["model_norm"]])
    sections = {}
    for label, extent in (("calibration", range(8)), ("held", range(8, 32)), ("all32", range(32))):
        errors = [F(0)] * 6
        strict_chart = True
        for j in extent:
            energy = F(energies[j], 2**40)
            z = b323.chart(energy)
            strict_chart &= -1 < z < 1
            inv_lo, inv_hi = b323.inverse_bounds(z)
            gain = (inv_lo - PERTURB, inv_hi + PERTURB)
            refs, e_refs = rows[j][-2:]
            for k in range(2):
                errors[k+2] = max(errors[k+2], abs((energy + 64*b323.EPS - F(e_refs[k], b266.ENERGY_DENOM))/7))
            for f, (released, numerator) in enumerate(zip(words["R"][j], words["U"][j], strict=True)):
                for k in range(2):
                    errors[k] = max(errors[k], abs(F(released, 2**22) - F(refs[f][k], b266.RESIDUAL_DENOM)))
                slope = gamma[f]*F(numerator, 2**24)
                for k, target in enumerate((Y[j][f], Y_model[j][f])):
                    errors[k+4] = max(errors[k+4], b323.signed_error(slope, gain, target)[1])
        gates = [b266.GATE] * 5 + [b323.MODEL_GATE]
        sections[label] = {
            "strict_chart": strict_chart, "inclusive_gate": [str(g) for g in gates],
            "outward_error_upper_in_1e-12": [-(-e*10**12//1) for e in errors],
            "passed": strict_chart and all(e <= g for e, g in zip(errors, gates, strict=True)),
        }
    return sections


def ring_context(n, t):
    codec = Codec(n, t, 1)
    order = [(sign * pow(5, j, 2*n) % (2*n) - 1)//2 for sign in (1, -1) for j in range(n//2)]
    require(len(set(order)) == n, "complete root enumeration")

    def put(words):
        arranged = [(0, 0)] * n
        for i, word in zip(order, words, strict=True):
            arranged[i] = word, 0
        return codec.encode(arranged)

    def read(poly):
        natural = codec.evaluate(poly)
        return [natural[i][0] for i in order]

    return put, read


def slots(words, n):
    return [words[q][f] for f in range(64) for q in range(32)] * (n//2048)


def producer(factors, expected, n, t, put, read):
    panels, shards = n//4096, 16384//n
    output = [0] * n
    for shard in range(shards):
        heads = [4*row+panels*shard+p for row in range(2) for p in range(panels)]
        gains = [factors[q][0][h] for h in heads for _ in range(64) for q in range(32)]
        differences = [factors[q][1][f][h] for h in heads for f in range(64) for q in range(32)]
        contribution = product_exact(put(gains), put(differences), [0]*n)
        require(read(contribution) == [x*y % t for x, y in zip(gains, differences, strict=True)],
                "independent lane equation at panel tensor")
        output = [x+y for x, y in zip(output, contribution, strict=True)]
    if panels == 2:
        output = b266.fold(output, pow(5, 2048, 2*n))
    output = b266.fold(output, 2*n - 1)
    offsets = slots([row[2] for row in factors], n)
    unwrapped = [x+y for x, y in zip(output, put(offsets), strict=True)]
    canonical = [b266.center(x, t) for x in unwrapped]
    require(read(canonical) == [x % t for x in slots(expected, n)], "panel producer changed residual")
    return canonical


def stage(poly, modulus, factor, expected, t, read):
    realized = [b266.center(x, modulus) for x in poly]
    actual = [factor*x % t for x in read(realized)]
    okay = [word % t for word in expected]
    wrong = [i for i, (x, y) in enumerate(zip(actual, okay, strict=True)) if x != y]
    wraps = [(i, (x-y)//modulus) for i, (x, y) in enumerate(zip(poly, realized, strict=True)) if x != y]
    require((not wrong) == all(multiple % t == 0 for _, multiple in wraps),
            "invertible residue transform detects every nonzero wrap modulo T")
    wrapped = [i for i, _ in wraps]
    return {
        "wrong_physical_slots": len(wrong),
        "first_wrong": [wrong[0], actual[wrong[0]], okay[wrong[0]]] if wrong else None,
        "wrapped_linear_lift_coefficients": len(wrapped),
        "max_absolute_wrap_multiple": max((abs(multiple) for _, multiple in wraps), default=0),
        "first_wrap": [wrapped[0], poly[wrapped[0]], realized[wrapped[0]]] if wrapped else None,
        "unwrapped_peak": max(map(abs, poly)),
        "state_sha256": digest(actual),
    }, actual


def dropped(poly, t, q, d):
    high = q*d
    centered = [b266.center(x, high) for x in poly]
    lowered, rho = transparent_drop(centered, t, q, d)
    inv = pow(t, -1, d)
    clean = [(x-t*b266.center(x*inv, d))//d for x in poly]
    require(all((x-y) % q == 0 for x, y in zip(clean, lowered, strict=True)), "native quotient modulo Q0")
    result = {"abs_remainder_peak": max(map(abs, rho)), "high_centering_count":
              sum(x != y for x, y in zip(centered, poly, strict=True))}
    return clean, result


def folded_stages(poly, local_words, t, q, factor, read):
    stages = []
    n = len(poly)
    for shift in SHIFTS:
        poly = b266.fold(poly, pow(5, shift, 2*n))
        local_words = [x+local_words[(i//(n//2))*(n//2) + (i+shift) % (n//2)]
                       for i, x in enumerate(local_words)]
        sample, _ = stage(poly, q, factor, local_words, t, read)
        stages.append({"shift": shift, **sample})
    return poly, local_words, stages


def compare_orders(tensor, n, t, q, d, local, energy, read):
    at_high, _ = stage(tensor, q*d, 1, local, t, read)
    low_tensor, low_rounding = dropped(tensor, t, q, d)
    at_low, _ = stage(low_tensor, q, d, local, t, read)
    low_end, expected_low, low_stages = folded_stages(low_tensor, local, t, q, d, read)
    high_end, expected_high, high_stages = folded_stages(tensor, local, t, q*d, 1, read)
    expected = energy * (n//32)
    require(expected_low == expected_high == expected, "six feature folds changed the clear sum")
    # At N8192 the panel fold already places this tensor in the even subring.
    require(high_end == [64*x if i % (n//64) == 0 else 0 for i, x in enumerate(tensor)],
            "signed coefficient trace agrees with feature-fold composition")
    direct, direct_words = stage(low_end, q, d, expected, t, read)
    inherited = b266.canonical_late_drop(tensor, n, t, q, d, energy, read)
    for key in ("wrong_physical_slots", "first_wrong"):
        require(inherited[key] == direct[key], "B266 low fold and drop replay")
    high_quotient, high_rounding = dropped(high_end, t, q, d)
    high_final, high_words = stage(high_quotient, q, d, expected, t, read)
    anchor = min(energy)
    for report, actual in ((direct, direct_words), (high_final, high_words)):
        decoded = [anchor + (x-anchor) % t for x in actual]
        report["wrong_signed_energy_slots"] = sum(x != y for x, y in zip(decoded, expected, strict=True))
        require(report["wrong_signed_energy_slots"] == report["wrong_physical_slots"], "anchored code mismatch")
    all_valid = lambda stages: all(s["wrong_physical_slots"] == 0 for s in stages)
    return {
        "tensor_high": at_high, "tensor_low": at_low,
        "low_then_fold": {"passed": all_valid([at_high, at_low, *low_stages]), "folds": low_stages, "final": direct,
                          "rounding": low_rounding},
        "fold_then_low": {"passed": all_valid([at_high, *high_stages, high_final]), "folds": high_stages,
                          "final": high_final, "rounding": high_rounding},
    }


def cost(n, q, d, p, high_fold):
    high_frames = 16384//n*2+2
    high_keys, low_keys = 2+int(n == 8192), 4
    if high_fold:
        high_keys, low_keys = high_keys+low_keys, 0
    bits = q.bit_length(), d.bit_length(), p.bit_length()
    recur = 2*n*(high_frames*(bits[0]+bits[1])+bits[0])//8
    keys = b266.key_words(n, high_keys, low_keys, sum(bits[:2]), bits[0], bits[2])
    return {"tight_recurrent_coefficient_bytes": recur, "tight_seeded_key_coefficient_bytes": keys,
            "tight_first_coefficient_bytes": recur+keys, "key_counts_q1_q0": [high_keys, low_keys]}


def run_point(n, t, values, words, energy):
    q, d, p, ckks, optimistic = POINTS[n]
    require(len({t, q, d, p}) == 4 and all(prime64(x) and x % (2*n) == 1 for x in (t, q, d, p)),
            "exact distinct split primes")
    put, read = ring_context(n, t)
    r, u, v = (producer(values[key], words[key], n, t, put, read) for key in ("R", "U", "V"))
    require(all(x == b266.center(x, t) for x in r), "centered spectator release")
    local = slots([[b*(a-64*b) for a, b in zip(uu, vv, strict=True)]
                   for uu, vv in zip(words["U"], words["V"], strict=True)], n)
    w = [x-64*y for x, y in zip(u, v, strict=True)]
    recentered = [b266.center(x, t) for x in w]
    carries = [(x-y)//t for x, y in zip(w, recentered, strict=True)]
    require(all(x == y+t*k and abs(k) <= 32 for x, y, k in zip(w, recentered, carries, strict=True)),
            "unavailable centered-phase carry")
    primary = product_exact(v, w, [0]*n)
    optimistic_factor = product_exact(v, recentered, [0]*n)
    correction = product_exact(v, carries, [0]*n)
    require(all(x == y+t*c for x, y, c in zip(primary, optimistic_factor, correction, strict=True)),
            "recentered product needs the encrypted carry correction")
    for tensor in (primary, optimistic_factor):
        require(read(tensor) == [x % t for x in local], "exact per-feature cross energy")
    for k in (0, 1, n//2, n-1):
        require(primary[k] == sum(x*w[(k-j) % n]*(1 if j <= k else -1) for j, x in enumerate(v)),
                "independent signed-product coordinate")

    low_theta = compare_orders(primary, n, t, q, d, local, energy, read)
    alternate = compare_orders(optimistic_factor, n, t, q, d, local, energy, read)
    search = []
    if not any(low_theta[key]["passed"] for key in ("low_then_fold", "fold_then_low")):
        for bits in range(q.bit_length(), 62):
            primes = b266.largest_primes(bits, 2*n, {q, d, p, t})
            ceiling = (1 << bits) - 1
            if cost(n, ceiling, d, p, True)["tight_recurrent_coefficient_bytes"] >= ckks:
                break
            if not primes or primes[0] <= q:
                continue
            candidate = primes[0]
            item = compare_orders(primary, n, t, candidate, d, local, energy, read)
            passed = [name for name in ("low_then_fold", "fold_then_low") if item[name]["passed"]]
            search.append({"q0": candidate, "q0_bits": bits, "passed_schedules": passed,
                           "low_wrong_final": item["low_then_fold"]["final"]["wrong_physical_slots"],
                           "high_wrong_final": item["fold_then_low"]["final"]["wrong_physical_slots"],
                           "price_low_fold": cost(n, candidate, d, p, False),
                           "price_high_fold": cost(n, candidate, d, p, True)})
            if passed:
                break

    key_shifts = sorted({step for group in COMPOSED for step in group})
    require(len(key_shifts) == 4 and all(
        pow(5, sum(group), 2*n) == pow(5, shift, 2*n) for shift, group in zip(SHIFTS, COMPOSED, strict=True)),
        "unsigned Galois composition equals each signed coefficient permutation")
    return {
        "n": n, "t": t, "q": [q, d], "p": p, "out_scale_mod_t": pow(d, -1, t),
        "checked_residual_and_local_tensor_slots_per_branch": n,
        "declared_ckks_recurrent_original_optimistic_bytes": [ckks, optimistic],
        "price_low_fold": cost(n, q, d, p, False), "price_high_fold": cost(n, q, d, p, True),
        "feature_direct_shifts": list(SHIFTS), "feature_four_key_shifts": key_shifts,
        "feature_four_key_galois_elements": [pow(5, step, 2*n) for step in key_shifts],
        "derived_factor_carry": {"nonzero": sum(k != 0 for k in carries),
                                 "peak": max(map(abs, carries)),
                                 "removed_tensor_t_multiple_peak": max(map(abs, correction))},
        "literal_derived_factor": low_theta, "optimistic_derived_factor_recenter": alternate,
        "bounded_q0_search": search,
    }


def result():
    raw = b266.fixture()
    values = {key: list(b266.quantized(raw, *spec, False, False, False))
              for key, spec in (("R", (10, 12)), ("U", (11, 13)))}
    entries = {}
    for spec, fields in FIELDS.items():
        values["V"] = list(b266.quantized(raw, *spec, False, False, False))
        words = {key: residual(value) for key, value in values.items()}
        energy = [sum(v*(u-64*v) for u, v in zip(a, b, strict=True))
                  for a, b in zip(words["U"], words["V"], strict=True)]
        squares = [sum(u*u-(u-128*v)**2 for u, v in zip(a, b, strict=True))
                   for a, b in zip(words["U"], words["V"], strict=True)]
        require(squares == [256*x for x in energy], "common-scale exact cross identity")
        lo, hi = min(energy), max(energy)
        width = hi-lo+1
        require(all(width <= t and t > 2*max(abs(x) for row in words["R"] for x in row) for t in fields.values()),
                "frozen exact energy interval and signed residual fit")
        gates = exact_gates(raw, words, energy)
        require(all(gate["passed"] for gate in gates.values()), "the frozen quantizer violates its clear gate")
        entries[f"F{spec[0]}/F{spec[1]}"] = {
            "energy_word_minimum_maximum": [lo, hi], "energy_word_width_inclusive": width,
            "energy_word_difference_gcd": gcd(*(x-energy[0] for x in energy)),
            "calibration_minimum_maximum": [min(energy[:8]), max(energy[:8])],
            "word_provenance": {key: digest(value) for key, value in words.items()},
            "gates_order": ["prepared release", "model release", "prepared chart", "model chart", "robust fitted", "robust model"],
            "fixture_gates": gates,
            "ring_points": {str(n): run_point(n, t, values, words, energy) for n, t in fields.items()},
        }
    return {"schema": "mollu/batch-326/cross-energy-phase/v1", "frozen_source": "05079675e152bb14fd3e96013588897e5dca43c0",
            "source_sha256": {str(path.relative_to(ROOT)): file_sha256(path) for path in
                              (SPEC, Path(__file__), Path(b266.__file__), Path(b323.__file__), b266.B170)},
            "separate_release_quantizer": [10, 12], "normalized_numerator_quantizer": [11, 13],
            "cross_energy_fraction_bits": 40, "entries": entries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    output = json.dumps(result(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(output == ARCHIVE.read_text(), "B326 exact replay differs")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
