"""Audit both B328 F4/F13 schedules at N8192 and a literal lineage witness."""

import argparse
import json
from pathlib import Path

from experiments.review_b324_energy_bands import dot_row, load, owner_factors, require
from experiments.review_b326_phase import (
    SHIFTS, blocks, center, drop, fold_states, from_slots, negacyclic_product, price, root, slot_order, wrong,
)
from experiments.review_b327_shared_f13 import scaled_operands


ROOT = Path(__file__).resolve().parents[1]
N = 8192


def encoded_raw(factors, put):
    summed = [0] * N
    for heads in ((0, 1, 4, 5), (2, 3, 6, 7)):
        gain = put([g[h] for h in heads for _ in range(64) for g, _, _ in factors])
        diff = put([d[f][h] for h in heads for f in range(64) for _, d, _ in factors])
        summed = [x + y for x, y in zip(summed, negacyclic_product(gain, diff), strict=True)]

    offset = put(blocks([o for _, _, o in factors], N))
    # The half-row shift negates odd coefficients. Conjugation is X^i -> -X^(N-i) for i > 0.
    even = [2 * x if i % 2 == 0 else 0 for i, x in enumerate(summed)]
    return [even[0] * 2 + offset[0], *[even[i] - even[N-i] + offset[i] for i in range(1, N)]]


def folded_words(local, steps):
    count = 2**steps
    return [sum(local[base + (j + 32 * i) % (N // 2)] for i in range(count))
            for base in (0, N // 2) for j in range(N // 2)]


def check_case(case, factors, mode, local, psi, order):
    t, q, d, _ = case["basis_tqp"]

    def put(words):
        return from_slots(words, t, psi, order)

    phases = {k: put(blocks([dot_row(*row) for row in operands], N)) for k, operands in factors.items()}
    if mode == "aligned":
        left = phases["W"]
        right = [a - b for a, b in zip(phases["U"], left, strict=True)]
        tag = 64
    else:
        left, right = phases["V"], phases["B"]
        tag = 1
    require(case["energy_tag"] == {"tensor": tag, "output_scale_mod_t": tag * pow(d, -1, t) % t}, "incorrect energy tag")
    inv = pow(tag, -1, t)
    high = negacyclic_product(left, right)
    low = [drop(x, t, d) for x in high]
    ref = case["phase"]["canonical_producers"]
    for label, words, modulus, scale in (("high_tensor", high, q * d, inv), ("low_tensor", low, q, d * inv)):
        require(wrong(words, modulus, t, scale, local, psi, order) == ref[label]["wrong_physical_slots"],
                "canonical tensor does not match the receipt")
    for label, words, modulus, scale in (("drop_then_fold", low, q, d * inv), ("fold_then_drop", high, q * d, inv)):
        for count, (step, state) in enumerate(zip(SHIFTS, fold_states(words), strict=True), 1):
            expected = folded_words(local, count)
            observed = wrong(state, modulus, t, scale, expected, psi, order)
            require([step, observed] == ref["schedules"][label]["fold_steps"][count-1], "different feature state")
        final = [drop(x, t, d) for x in state] if label == "fold_then_drop" else state
        require(wrong(final, q, t, d * inv, expected, psi, order) == ref["schedules"][label]["final"]["wrong_physical_slots"],
                "different final state")

    cost = case["price"]
    require(price(N, q, d, 4) == cost["difference_only_tight_floor_bytes"] == 1124352, "difference-only price mismatch")
    require(price(N, q, d, cost["granted_q1_input_frames"]) == cost["tight_recurrent_coefficient_bytes"], "compact price mismatch")
    if mode == "combined":
        v, b = (encoded_raw(factors[k], put) for k in ("V", "B"))
        for k, raw in (("V", v), ("B", b)):
            target = blocks([dot_row(*r) for r in factors[k]], N)
            require(wrong(raw, q*d, t, 1, target, psi, order) == 0, "raw producer not exact before the tensor")
        constant = v[0] * b[0] - sum(v[i] * b[N-i] for i in range(1, N))
        centered = center(constant, q * d)
        require((constant - centered) % t != 0, "constant wrap does not witness a phase error")
        require(case["phase"]["literal_producers"]["high_tensor"]["first_wrap"] == [0, constant, centered],
                "literal constant wrap differs")
        print(json.dumps({"literal_combined_tensor_constant": constant, "centered_q_product": centered,
                          "constant_change_mod_t": (constant - centered) % t}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "benchmarks/batch-328-owner-aligned-factor.json")
    args = parser.parse_args()
    archive = json.loads(args.source.read_text())["rows"]
    rows, _ = load()
    factors = list(map(owner_factors, rows))
    release, u, v = (scaled_operands(factors, *spec) for spec in ((10, 12), (11, 13), (4, 13)))
    w = [([64*x for x in gs], ds, [64*x for x in off]) for gs, ds, off in v]
    combined = [([a-b for a, b in zip(ug, wg, strict=True)], ud, [a-b for a, b in zip(uo, wo, strict=True)])
                for (ug, ud, uo), (wg, wd, wo) in zip(u, w, strict=True) if ud == wd]
    require(len(combined) == len(u), "combined factors require identical F13 differences")
    numerator, v_words = ([dot_row(*row) for row in f] for f in (u, v))
    local = blocks([[b * (a - 64 * b) for a, b in zip(up, down, strict=True)]
                    for up, down in zip(numerator, v_words, strict=True)], N)
    t = archive["F4/F13/8192/aligned"]["basis_tqp"][0]
    psi, order = root(N, t), slot_order(N)
    for mode, stages in (("aligned", {"R": release, "U": u, "W": w}), ("combined", {"R": release, "U": u, "V": v, "B": combined})):
        check_case(archive[f"F4/F13/8192/{mode}"], stages, mode, local, psi, order)


if __name__ == "__main__":
    main()
