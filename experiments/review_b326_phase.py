"""Independently check the B326 clean phase by modular NTT and coefficient CRT."""

import argparse
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.review_b324_energy_bands import load, owner_factors, quantized, require


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "benchmarks/batch-326-cross-energy-independent.json"
SHIFTS = (32, 64, 128, 256, 512, 1024)
CRT_PRIMES = (998244353, 1004535809, 469762049, 167772161)
CKKS_Q = (36028797017456641, 9007199253921793)


def center(x, p):
    representative = x % p
    return representative - p if 2 * representative > p else representative


def root(n, p):
    require((p - 1) % (2 * n) == 0, "missing negacyclic roots")
    for base in range(2, 1024):
        candidate = pow(base, (p - 1) // (2 * n), p)
        if pow(candidate, n, p) == p - 1:
            return candidate
    raise ValueError("primitive root not found")


def dft(values, w, p):
    """Decimation in frequency, with natural input and a final bit reversal."""
    values = [x % p for x in values]
    n, length = len(values), len(values)
    while length > 1:
        stride = length // 2
        twiddle = [pow(w, j * n // length, p) for j in range(stride)]
        for base in range(0, n, length):
            for j, tw in enumerate(twiddle, base):
                x, y = values[j], values[j + stride]
                values[j] = (x + y) % p
                values[j + stride] = (x - y) * tw % p
        length = stride
    bits = n.bit_length() - 1
    return [values[int(f"{i:0{bits}b}"[::-1], 2)] for i in range(n)]


def blocks(table, n):
    return [row[f] for f in range(64) for row in table] * (n // 2048)


def slot_order(n):
    return [(sign * pow(5, j, 2 * n) % (2 * n)) // 2 for sign in (1, -1) for j in range(n // 2)]


def from_slots(slots, p, psi, order):
    natural = [0] * len(slots)
    for i, value in zip(order, slots, strict=True):
        natural[i] = value
    xi = pow(psi, -1, p)
    inverse = dft(natural, xi * xi, p)
    n_inverse = pow(len(slots), -1, p)
    return [center(x * pow(xi, i, p) * n_inverse, p) for i, x in enumerate(inverse)]


def to_slots(coeffs, p, psi, order):
    natural = dft([x * pow(psi, i, p) for i, x in enumerate(coeffs)], psi * psi, p)
    return [natural[i] for i in order]


def negacyclic_product(a, b):
    n = len(a)
    modulus = prod(CRT_PRIMES)
    require(2 * n * max(map(abs, a)) * max(map(abs, b)) < modulus, "CRT reconstruction bound too small")
    residues, weights = [], []
    for p in CRT_PRIMES:
        psi = root(n, p)
        order = range(n)
        u, v = (to_slots(x, p, psi, order) for x in (a, b))
        residues.append(from_slots([x * y % p for x, y in zip(u, v, strict=True)], p, psi, order))
        partial = modulus // p
        weights.append(partial * pow(partial, -1, p))
    return [center(sum(x * y for x, y in zip(words, weights, strict=True)), modulus)
            for words in zip(*residues, strict=True)]


def fold_states(coordinates):
    n = len(coordinates)
    for shift in SHIFTS:
        gain = pow(5, shift, 2 * n)
        shifted = list(coordinates)
        for i, value in enumerate(coordinates):
            signed, at = divmod(i * gain % (2 * n), n)
            shifted[at] += -value if signed else value
        coordinates = shifted
        yield coordinates


def drop(x, t, d):
    rho = center(x * pow(t, -1, d), d)
    quotient, rem = divmod(x - t * rho, d)
    require(rem == 0 and (d * quotient - x) % t == 0, "incorrect lowered phase tag")
    return quotient


def wrong(x, q, t, scale, expected, psi, order):
    words = to_slots([center(c, q) for c in x], t, psi, order)
    return sum((scale * a - b) % t != 0 for a, b in zip(words, expected, strict=True))


def price(n, q, d, request):
    return n * ((request + 1) * (q.bit_length() + d.bit_length()) + q.bit_length()) // 4


def screen(t, planes):
    """Exact thresholds valid when no nonzero wrap can be a multiple of T."""
    threshold = 0
    for coordinates, unit in planes:
        peak = max(map(abs, coordinates))
        require(2 * peak < t * t * unit, "large wraps need a modular test")
        # Over F_T, multiplication by the active modulus is invertible. A
        # nonzero wrap with magnitude below T necessarily changes a coefficient.
        minimum = -(-(2 * peak + 1) // unit)
        threshold = max(threshold, minimum)
    return threshold


def verify_schedule(record, tensor, expected, local, t, psi, order):
    n, d = record["n"], record["q"][1]
    q = record["q"][0]
    low = [drop(x, t, d) for x in tensor]
    highs, lows = list(fold_states(tensor)), list(fold_states(low))
    require(highs[-1] == [64 * x if i % (n // 64) == 0 else 0 for i, x in enumerate(tensor)],
            "paired feature trace identity")
    end = [drop(x, t, d) for x in highs[-1]]
    planned = (("low_then_fold", [(tensor, d), (low, 1), *((x, 1) for x in lows)]),
               ("fold_then_low", [(tensor, d), *((x, d) for x in highs), (end, 1)]))
    points = (("tensor_high", tensor, q * d, 1, local), ("tensor_low", low, q, d, local),
              ("low_then_fold", lows[-1], q, d, expected), ("fold_then_low", end, q, d, expected))
    for label, x, mod, scale, target in points:
        reported = record[label].get("final", record[label])
        require(wrong(x, mod, t, scale, target, psi, order) == reported["wrong_physical_slots"],
                f"{label} decoded count differs")
        require(max(map(abs, x)) == reported["unwrapped_peak"], f"{label} clean peak differs")

    return {label: screen(t, seq) for label, seq in planned}


def replay(archive):
    rows, _ = load()
    factors = list(map(owner_factors, rows))
    fine = [quantized(*r, 11, 13) for r in factors]
    # Nonzero rounding and wrapping witness. The unwrapped tag is valid.
    require(drop(4000, 17, 73) == 52 and drop(center(4000, 41 * 73), 17, 73) == 11
            and (73 * 52 - 4000) % 17 == 0 and (73 * 11 - 4000) % 17 == 16,
            "nonzero phase-wrap witness")

    results = {}
    for label, entry in archive["entries"].items():
        spec = [int(b[1:]) for b in label.split("/")]
        coarse = [quantized(*r, *spec) for r in factors]
        terms = [[v * (u - 64 * v) for u, v in zip(ur, vr, strict=True)]
                 for ur, vr in zip(fine, coarse, strict=True)]
        energy = [sum(row) for row in terms]
        require([min(energy), max(energy)] == entry["energy_word_minimum_maximum"], "wrong energy words")
        results[label] = {}
        for degree, record in entry["ring_points"].items():
            n, t = record["n"], record["t"]
            q, d = record["q"]
            require(q > t and pow(d, -1, t) == record["out_scale_mod_t"], "wrong field scale")
            psi, order = root(n, t), slot_order(n)
            require(len(set(order)) == n, "root row alias")
            u, v = (from_slots(blocks(table, n), t, psi, order) for table in (fine, coarse))
            literal = [a - 64 * b for a, b in zip(u, v, strict=True)]
            canonical = [center(x, t) for x in literal]
            carries = [(a - b) // t for a, b in zip(literal, canonical, strict=True)]
            require(max(map(abs, carries)) <= 32, "unexpected derived-factor carry")
            local = blocks(terms, n)
            expected = energy * (n // 32)
            request = 16384 * 2 // n + 1
            raw_ckks_request = -(-(8 * 32 + 9 * 2048) // n)
            ckks = price(n, *CKKS_Q, raw_ckks_request)
            require(ckks == record["declared_ckks_recurrent_original_optimistic_bytes"][1], "wrong equal-grant baseline")
            modeled = price(n, q, d, request)
            require(modeled == record["price_low_fold"]["tight_recurrent_coefficient_bytes"], "wrong BGV price")
            item = {"derived_nonzero_carries": sum(x != 0 for x in carries),
                    "derived_carry_abs_peak": max(map(abs, carries)),
                    "favorable_ckks_coefficient_bytes": ckks, "modeled_paid_bgv_coefficient_bytes": modeled}
            for scope, polynomial in (("literal_derived_factor", literal), ("optimistic_derived_factor_recenter", canonical)):
                tensor = negacyclic_product(v, polynomial)
                require(to_slots(tensor, t, psi, order) == [x % t for x in local], "paired feature layout mismatch")
                thresholds = verify_schedule({**record[scope], "n": n, "q": record["q"]},
                                             tensor, expected, local, t, psi, order)
                require(all((q >= threshold) == record[scope][order_name]["passed"]
                            for order_name, threshold in thresholds.items()), "clean threshold mismatch")
                if scope == "literal_derived_factor":
                    for step in record["bounded_q0_search"]:
                        matching = [name for name, required in thresholds.items() if step["q0"] >= required]
                        require(matching == step["passed_schedules"], "bounded search status mismatch")
                        require(price(n, step["q0"], d, request) ==
                                step["price_low_fold"]["tight_recurrent_coefficient_bytes"], "search byte count mismatch")
                item[scope] = thresholds
            results[label][degree] = item
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "benchmarks/batch-326-cross-energy-phase.json")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    archive = args.source.read_bytes()
    results = {"main_receipt_sha256": sha256(archive).hexdigest(), "points": replay(json.loads(archive))}
    output = json.dumps(results, sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(RECEIPT.read_text() == output, "B326 independent receipt changed")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
