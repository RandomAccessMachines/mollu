"""Check the release-anchored F38 cross energy and exact phase budget."""

import argparse
from fractions import Fraction as F
import json
from math import gcd
from pathlib import Path

from experiments import stories_b326_cross_energy_phase as phase
from experiments.execution_provenance import file_sha256, require
from experiments.stories_b248_quadratic_prepared import product_exact


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/329-release-anchor-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-329-release-anchor.json"


def tensor_budget(peak, n, t, p, packed_ckks):
    # Relax each width to its largest odd integer and Q0 > T to bit length only.
    min_split_prime = phase.b266.prime_at(2, 2*n)
    minimum_possible_q = (t+1) * min_split_prime
    wrap_bound = (peak + minimum_possible_q//2)//minimum_possible_q
    no_wrap_floor = 2*peak+1
    over_floor = []
    under_ckks = []
    for q0_bits in range(t.bit_length(), 62):
        for q1_bits in range(min_split_prime.bit_length(), 62):
            q, d = (1 << q0_bits)-1, (1 << q1_bits)-1
            cost = phase.cost(n, q, d, p, False)["tight_recurrent_coefficient_bytes"]
            if q*d >= no_wrap_floor:
                over_floor.append((cost, q0_bits, q1_bits))
            if cost < packed_ckks:
                under_ckks.append((q*d, cost, q0_bits, q1_bits))

    no_wrap_necessary = wrap_bound < t
    if no_wrap_necessary:
        # A wrap whose multiple is less than T cannot vanish after invertible batching.
        require(over_floor and under_ckks, "unexpected empty tensor-budget roster")
    return {"tensor_peak": peak, "maximum_absolute_wrap_multiple_over_relaxed_profiles": wrap_bound,
            "necessary_q_product_floor": no_wrap_floor if no_wrap_necessary else None,
            "optimistic_minimum_recurrent_bytes_and_widths": min(over_floor) if no_wrap_necessary else None,
            "largest_product_below_packed_ckks_bytes_and_widths": max(under_ckks),
            "strict_compact_window_refused_by_clean_tensor":
                no_wrap_necessary and max(under_ckks)[0] < no_wrap_floor}


def check_ring(n, values, words, energy, width):
    q, d, p, original_ckks, packed_ckks = phase.POINTS[n]
    t = phase.b266.prime_at(width, 2*n)
    require(q > t >= width and all(phase.prime64(x) and x % (2*n) == 1 for x in (t, q, d, p))
            and len({t, q, d, p}) == 4, "split distinct primes at the frozen paid geometry")
    put, read = phase.ring_context(n, t)
    r = phase.producer(values["R"], words["R"], n, t, put, read)
    u = phase.producer(values["U"], words["U"], n, t, put, read)
    v = phase.producer(values["V"], words["V"], n, t, put, read)
    require(all(abs(w) < t//2 for key in ("R", "U") for row in words[key] for w in row),
            "retain both residuals in the field")
    factor = [a-16*b for a, b in zip(r, v, strict=True)]
    tensor = product_exact(v, factor, [0]*n)
    for k in (0, 1, n//2, n-1):
        direct = sum(x*factor[(k-j) % n]*(1 if j <= k else -1) for j, x in enumerate(v))
        require(tensor[k] == direct, "independent signed tensor coefficient")
    local = phase.slots([[v*(r-16*v) for r, v in zip(a, b, strict=True)]
                         for a, b in zip(words["R"], words["V"], strict=True)], n)
    require(read(tensor) == [x % t for x in local], "F38 tensor in every physical slot")
    return {"ring_degree": n, "t": t, "q": [q, d], "p": p, "unused_in_energy_numerator_sha256": phase.digest(u),
            "literal_tensor": phase.compare_orders(tensor, n, t, q, d, local, energy, read),
            "paid_low_fold_price": phase.cost(n, q, d, p, False), "paid_high_fold_price": phase.cost(n, q, d, p, True),
            "ckks_original_packed_recurrent_bytes": [original_ckks, packed_ckks],
            "compact_budget": tensor_budget(max(map(abs, tensor)), n, t, p, packed_ckks)}


def robust_fitted_witness(raw, words, energy):
    _, archive = phase.b323.inputs()
    gamma = list(map(F, archive["gamma"]))
    coefficients = list(map(F, archive["chebyshev"]))
    best, witness = F(0), None
    for q in range(8, 32):
        tokens, _, _, _, residual_refs, energy_refs = raw[q]
        prepared_chart = (F(energy_refs[0], phase.b266.ENERGY_DENOM)-9)/7
        target_gain = phase.b323.chebyshev(coefficients, prepared_chart)
        z = phase.b323.chart(F(energy[q], 2**38))
        endpoints = phase.b323.inverse_bounds(z)
        for f, (r, u, weight) in enumerate(zip(residual_refs, words["U"][q], gamma, strict=True)):
            slope = weight*F(u, 2**24)
            target = weight*F(r[0], phase.b266.RESIDUAL_DENOM)*target_gain
            for sign in (-1, 1):
                inverse = [x+sign*phase.PERTURB for x in endpoints]
                lo, _ = phase.b323.signed_error(slope, inverse, target)
                if lo > best:
                    best, witness = lo, [q, tokens, f, sign]
    return {"error_lower_in_1e-12": best*10**12//1, "row_tokens_feature_perturbation_sign": witness,
            "rigorous_failure_witness": best > phase.b323.FIT_GATE}


def replay():
    raw = phase.b266.fixture()
    values = {key: list(phase.b266.quantized(raw, *spec, False, False, False))
              for key, spec in (("R", (10, 12)), ("U", (11, 13)))}
    cases = {}
    for pair in phase.FIELDS:
        values["V"] = list(phase.b266.quantized(raw, *pair, False, False, False))
        words = {key: phase.residual(value) for key, value in values.items()}
        energy = [sum(v*(r-16*v) for r, v in zip(a, b, strict=True))
                  for a, b in zip(words["R"], words["V"], strict=True)]
        other = [sum(r*r-(r-32*v)**2 for r, v in zip(a, b, strict=True))
                 for a, b in zip(words["R"], words["V"], strict=True)]
        require(other == [64*x for x in energy], "release-anchored F38 identity")
        width = max(energy)-min(energy)+1
        # B326's finite gate accepts F40 words. Exact multiplying by four is format conversion for this oracle.
        gates = phase.exact_gates(raw, words, [4*x for x in energy])
        rings = {str(n): check_ring(n, values, words, energy, width) for n in phase.POINTS} if gates["all32"]["passed"] else {}
        fitted_witness = robust_fitted_witness(raw, words, energy)
        require(not (gates["all32"]["passed"] and fitted_witness["rigorous_failure_witness"]),
                "lower fitted witness conflicts with upper gate")
        cases[f"F{pair[0]}/F{pair[1]}"] = {"finite_gates": gates, "F38_extrema": [min(energy), max(energy)],
                "F38_span_including_endpoints": width, "F38_difference_gcd": gcd(*(x-energy[0] for x in energy)),
                "held_fitted_witness": fitted_witness, "phase_test_skipped_on_precision_failure": not gates["all32"]["passed"],
                "ring_points": rings}
    return {"schema": "mollu/batch-329/release-anchor/v1", "source_sha256": {
        str(path.relative_to(ROOT)): file_sha256(path) for path in (SPEC, Path(__file__), Path(phase.__file__))},
        "released_residual": [10, 12], "normalized_numerator": [11, 13], "energy_anchor": [10, 12],
        "energy_fraction_bits": 38, "cases": cases}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    output = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(output == ARCHIVE.read_text(), "B329 exact replay differs")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
