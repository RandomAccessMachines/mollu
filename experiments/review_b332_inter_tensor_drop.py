"""Audit borrowed B332 packet bases with a direct signed constant-term certificate."""

import argparse
from collections import Counter
from functools import cache
import json
from pathlib import Path

from experiments.projected_trace_storage_screen import prime64
from experiments.review_b324_energy_bands import dot_row, load, owner_factors, require
from experiments.review_b326_phase import center, drop, from_slots, negacyclic_product, root, slot_order, wrong
from experiments.review_b327_shared_f13 import scaled_operands


ROOT = Path(__file__).resolve().parents[1]


def row_local_parents(n, t):
    rows, _ = load()
    gains = list(map(owner_factors, rows))
    u, v = (scaled_operands(gains, fg, 13) for fg in (11, 4))
    b = []
    for (ug, ud, uo), (vg, vd, vo) in zip(u, v, strict=True):
        require(ud == vd, "product differences changed")
        b.append(([x - 64*y for x, y in zip(ug, vg, strict=True)], ud,
                  [x - 64*y for x, y in zip(uo, vo, strict=True)]))
    locations = [(16*r+q, f, panel) for r in range(2) for panel in range(4)
                 for f in range(64) for q in range(16)]
    psi, order = root(n, t), slot_order(n)

    def put(words):
        return from_slots(words, t, psi, order)

    def signed_sum(words, shift):
        folded = list(words)
        g = pow(5, shift, 2*n)
        for i, word in enumerate(words):
            sign, at = divmod(i*g % (2*n), n)
            folded[at] += -word if sign else word
        return folded

    parents, targets, peaks = {}, {}, []
    for label, factors in zip(("U", "V", "B"), (u, v, b), strict=True):
        terms = []
        for delta in (0, 4):
            left = put([factors[q][0][head+delta] for q, _, head in locations])
            right = put([factors[q][1][f][head+delta] for q, f, head in locations])
            product = negacyclic_product(left, right)
            terms.append(product)
            peaks.extend(max(map(abs, words)) for words in (left, right, product))
        subtotal = [x+y for x, y in zip(*terms, strict=True)]
        half = signed_sum(subtotal, 1024)
        complete = signed_sum(half, 2048)
        offset = put([factors[q][2][f] for q, f, _ in locations])
        parents[label] = [x+y for x, y in zip(complete, offset, strict=True)]
        peaks.extend(max(map(abs, w)) for w in (subtotal, half, complete, offset, parents[label]))
        direct = [dot_row(*row) for row in factors]
        targets[label] = [direct[q][f] for q, f, _ in locations]
    return parents, targets, max(peaks), psi, order


def widths_and_primes(t, p, n, budget):
    stride = 2 * n
    first = next(x for x in range(stride+1, stride*16, stride) if prime64(x)).bit_length()

    @cache
    def candidates(width):
        high = (1 << width) - 1
        found = []
        for q in range(high - (high-1) % stride, (1 << (width-1))-1, -stride):
            if q not in (t, p) and prime64(q):
                found.append(q)
                if len(found) == 3:
                    break
        return found

    for a in range(t.bit_length(), 62):
        for b in range(first, 62):
            for c in range(first, min(61, (budget-1-5*a-4*b)//3)+1):
                q2 = next(iter(candidates(c)), None)
                q1 = next((q for q in candidates(b) if q != q2), None)
                q0 = next((q for q in candidates(a) if q not in (q1, q2) and q > t), None)
                yield (a, b, c), (q0, q1, q2)


def replay(raw):
    n, t, p = (raw[k] for k in ("n", "t", "p"))
    parents, targets, peak, psi, order = row_local_parents(n, t)
    require(peak == raw["max_absolute_raw_producer_coefficient"][0], "raw producer peak differs")
    budget = raw["strict_common_ckks_bytes"] // (n//4)
    require(budget == 487 and (n//4)*budget == 997376, "strict compact ceiling changed")
    geometry = list(widths_and_primes(t, p, n, budget))
    encoded = raw["width_roster"]
    rows = encoded["lexicographic_first_gate_codes"]
    require(len(rows) == len(geometry) == encoded["count"] == 9315, "width roster differs")
    require(min(a*b*c for _, (a,b,c) in geometry if None not in (a,b,c)) ==
            raw["minimum_q2_product_in_distinct_prime_roster"], "distinct-prime roster minimum differs")

    @cache
    def interdrop(q2):
        # This signed representative is independent of q0 and q1 before centering.
        lifted = {k: [drop(x, t, q2) for x in words] for k, words in parents.items()}
        v, b = lifted["V"], lifted["B"]
        constant = v[0]*b[0] - sum(v[j]*b[n-j] for j in range(1, n))
        return lifted, max(abs(x) for words in lifted.values() for x in words), constant

    selected = raw["selected_direct_decoder_replays"]["least_bytes_preserving_all_parents"]
    q0, q1, q2 = selected["q"]
    lifted, _, constant = interdrop(q2)
    stages = selected["independent_slot_checks"]
    require(q1 < t < q0 and q2 < t and all(s["scale_mod_t"] == pow(q2, -1, t) for s in stages[:-1]),
            "small limb or parent tag differs")
    require(all(wrong(words, q0*q1, t, q2, targets[k], psi, order) == 0 for k, words in lifted.items()),
            "post-drop lane witness failed")
    stage = stages[-1]
    require(stage["first_wrap"] == [0, constant, center(constant, q0*q1)] and stage["scale_mod_t"] == pow(q2, -2, t),
            "direct signed cross witness differs")

    counts, final_witnesses = Counter(), Counter()
    for encoded_gate, (shape, (q0, q1, q2)) in zip(rows, geometry, strict=True):
        if None in (q0, q1, q2):
            stage = "no_distinct_split_prime_witness"
        elif peak * 2 + 1 > q0*q1*q2:
            # The largest raw producer wrap is too small to be a multiple of T.
            require((peak + q0*q1*q2//2)//(q0*q1*q2) < t, "a high wrap might vanish")
            stage = "raw_producer_q2"
        else:
            _, post_peak, c = interdrop(q2)
            require(2*post_peak+1 <= q0*q1, "parent prefix assertion failed")
            require((c-center(c, q0*q1)) % t != 0, "literal cross constant missed an archived case")
            stage = "cross_tensor_q1"
            # Every automorphism preserves the constant coefficient. The
            # six folds therefore multiply it by exactly 64 in either order.
            for name, word in (("fold_then_drop", drop(64*c, t, q1)), ("drop_then_fold", 64*drop(c, t, q1))):
                if (word-center(word, q0)) % t != 0:
                    final_witnesses[name] += 1
        require(encoded["first_gate_codebook"][stage] == encoded_gate, f"gate mismatch at {shape}")
        counts[stage] += 1
    require(dict(counts) == raw["count_by_first_gate"] and interdrop.cache_info().currsize == 44, "gate count differs")
    require(all(final_witnesses[label] == counts["cross_tensor_q1"] for label in ("drop_then_fold", "fold_then_drop")),
            "a final modular witness is missing")
    return {"widths": len(geometry), "final_constant_phase_witnesses": dict(final_witnesses), "stages": dict(counts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "benchmarks/batch-332-inter-tensor-drop.json")
    args = parser.parse_args()
    print(json.dumps(replay(json.loads(args.source.read_text())), sort_keys=True))


if __name__ == "__main__":
    main()
