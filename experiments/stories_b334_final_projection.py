"""Test the released BGV energy after discarding dead high coefficient modes."""

import argparse
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from experiments import stories_b266_bgv_row_pair as b266
from experiments import stories_b326_cross_energy_phase as b326
from experiments import stories_b331_row_local_heads as b331
from experiments import stories_b332_inter_tensor_drop as b332
from experiments.execution_provenance import file_sha256, require, strict_json


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/334-final-projection-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-334-final-projection.json"
B332_HASH = "3978870e7a1494336c94ec5b0b925d1af0a530b8d21a79295e194a1ac78613bc"
N, T, P = b332.N, b332.T, b332.P
SHIFTS = (16, 32, 64, 128, 256, 512)
STRIDE, FACTOR = 256, 64


def modular_projection(poly, shifts, modulus):
    n = len(poly)
    out = [b266.center(x, modulus) for x in poly]
    for step in shifts:
        out = [b266.center(x, modulus) for x in b266.fold(out, pow(5, step, 2*n))]
    return out


def direct_projection(poly, stride, factor):
    return [factor*x if i % stride == 0 else 0 for i, x in enumerate(poly)]


def proof_checks():
    # powers of 5^1024 have order four and square to the sign on odd exponents.
    mod = 2*N
    head, base = pow(5, 1024, mod), pow(5, 16, mod)
    require(pow(head, 2, mod) == N+1 and all(
        (i*head-i) % mod == (N if i % 4 else 0) for i in range(0, N, 2)),
        "head invariants are exactly indices divisible by four")
    feature = [pow(base, i, mod) for i in range(FACTOR)]
    full = {g*pow(head, k, mod) % mod for g in feature for k in range(4)}
    require(full == set(range(1, mod, 64)), "feature representatives do not cover the global 256-element subgroup")
    for i in range(0, N, 4):
        out = Counter()
        for g in feature:
            image = i*g % mod
            out[image % N] += 1 if image < N else -1
        expected = {i: FACTOR} if i % STRIDE == 0 else {}
        require({j: c for j, c in out.items() if c} == expected, "wrong signed monomial projection")

    n, t, q0, d = 32, 193, 257, 449
    toy = [(-1)**(i//4) * (120481+117*i) if i % 4 == 0 else 0 for i in range(n)]
    small = direct_projection(toy, 16, 4)
    explicit = modular_projection(toy, (1, 2), q0*d)
    require(explicit == [b266.center(x, q0*d) for x in small] and explicit != small,
            "wrapped toy modular projection disagrees")
    a, _ = b326.dropped(explicit, t, q0, d)
    b, _ = b326.dropped(small, t, q0, d)
    require([x % q0 for x in a] == [x % q0 for x in b], "wrapped toy centered quotient differs")
    return {"head_element": head, "feature_generator": base, "invariant_monomials_checked": N//4,
            "retained_coefficient_count": N//STRIDE, "toy_q0_q1_t": [q0, d, t],
            "toy_nonzero_high_wraps": sum(x != y for x, y in zip(explicit, small, strict=True))}


@lru_cache(maxsize=None)
def reciprocal(q):
    return pow(T, -1, q)


def wrap(x, modulus):
    return (x-b266.center(x, modulus))//modulus


def quotient(x, d):
    rho = b266.center(x*reciprocal(d), d)
    y, r = divmod(x-T*rho, d)
    require(not r and (d*y-x) % T == 0, "constant centered quotient")
    return y


def constant_product(a, b):
    # The upper half of the convolution wraps with X^N = -1.
    return a[0]*b[0] - sum(x*y for x, y in zip(a[1:], b[:0:-1], strict=True))


def seeded_key_cost(widths):
    b0, b1, b2 = widths
    p = P.bit_length()
    # One compatible singleton relinearization key is capped at Q2 and reused at Q1.
    return {"q2_key_count": 3, "q1_key_count": 6,
            "tight_seeded_coefficient_bytes": N*(3*3*(b0+b1+b2+p)+6*2*(b0+b1+p))//8,
            "uint64_seeded_coefficient_bytes": N*8*(3*3*4+6*2*3)}


def detailed_check(tensor, expected, read, q, constant):
    q0, q1, q2 = q
    projected = direct_projection(tensor, STRIDE, FACTOR)
    modular = modular_projection(tensor, SHIFTS, q0*q1)
    require(tensor[0] == constant and modular == [b266.center(x, q0*q1) for x in projected],
            "full ring explicit modular projection")
    high, _ = b326.stage(projected, q0*q1, q2*q2 % T, expected, T, read)

    explicit, _ = b326.dropped(modular, T, q0, q1)
    shortcut, _ = b326.dropped(projected, T, q0, q1)
    require(shortcut[0] == quotient(FACTOR*constant, q1) and
            [x % q0 for x in explicit] == [x % q0 for x in shortcut], "full ring high-fold quotient")
    high_final, decoded = b326.stage(shortcut, q0, q1*q2*q2 % T, expected, T, read)

    low_lift, _ = b326.dropped(tensor, T, q0, q1)
    low_explicit = modular_projection(low_lift, SHIFTS, q0)
    low_short = direct_projection(low_lift, STRIDE, FACTOR)
    require(low_short[0] == FACTOR*quotient(constant, q1) and
            low_explicit == [b266.center(x, q0) for x in low_short], "full ring low-fold quotient")
    low_final, _ = b326.stage(low_short, q0, q1*q2*q2 % T, expected, T, read)
    anchor = min(expected)
    decoded = [anchor+(word-anchor) % T for word in decoded]
    require(high_final["wrong_physical_slots"] == sum(a != b for a, b in zip(decoded, expected, strict=True)),
            "active interval decode changes the gate")
    return {"high_projection": high, "high_final_drop": high_final, "low_final_fold": low_final, "decoded": decoded}


def replay():
    require(file_sha256(b332.ARCHIVE) == B332_HASH, "changed B332 receipt")
    donor = strict_json(b332.ARCHIVE.read_bytes())
    gates = donor["width_roster"]["lexicographic_first_gate_codes"]
    codes = donor["width_roster"]["first_gate_codebook"]
    targets = {tuple(v["q"]): k for k, v in donor["selected_direct_decoder_replays"].items()}
    site, words, original_energies, read, _, raw = b332.load_fixture()
    energy = [sum(v*b for v, b in zip(a, c, strict=True)) for a, c in zip(words["V"], words["B"], strict=True)]
    require(energy == original_energies, "independent logical F40 sums differ")
    expected = [energy[q] for q, _, _ in site]
    require(max(energy)-min(energy) < T, "F40 anchored interval needs a larger field")
    for poly in raw.values():
        require(all(x == 0 for i, x in enumerate(poly) if i % 4), "raw producer escaped head invariance")

    counts, status_codes, records, full, parent_cache = Counter(), [], [], [], {}
    for (widths, byte_count, q), old_gate in zip(b332.geometry(), gates, strict=True):
        if old_gate != codes["cross_tensor_q1"]:
            continue
        q0, q1, q2 = q
        if q2 not in parent_cache:
            low = {role: b332.centered_quotient(poly, q2) for role, poly in raw.items()}
            require(all(x == 0 for poly in low.values() for i, x in enumerate(poly) if i % 4),
                    "centered drop does not preserve signed head invariance")
            parent_cache[q2] = low, {k: b332.peak_for(v) for k, v in low.items()}, constant_product(low["V"], low["B"])
        low, peaks, constant = parent_cache[q2]
        require(all(b332.coefficient_witness(poly, q0*q1, peaks[k]) is None for k, poly in low.items()),
                "parent-passing B332 prime witness differs")
        high_projected = wrap(FACTOR*constant, q0*q1)
        high_final_lift = quotient(FACTOR*constant, q1)
        low_final_lift = FACTOR*quotient(constant, q1)
        high, low_wrap = wrap(high_final_lift, q0), wrap(low_final_lift, q0)
        gates_failed = (int(bool(high_projected % T)), int(bool(high % T)), int(bool(low_wrap % T)))
        label = "".join(map(str, gates_failed))
        counts[label] += 1
        status_codes.append(str(int(label, 2)))
        item = {"widths": widths, "q": q, "recurrent_bytes": byte_count, "signed_tensor_constant": constant,
                "high_projected_wrap_multiple": high_projected, "high_final_wrap_multiple": high,
                "low_final_wrap_multiple": low_wrap}
        records.append(item)
        if not all(gates_failed[1:]) or q in targets:
            cross = b331.signed_tensor(low["V"], low["B"])
            require(all(x == 0 for i, x in enumerate(cross) if i % 4), "cross tensor left the invariant subring")
            active = detailed_check(cross, expected, read, q, constant)
            for failed, name in zip(gates_failed, ("high_projection", "high_final_drop", "low_final_fold"), strict=True):
                require(not failed or active[name]["wrong_physical_slots"] > 0,
                        "full ring decode disagrees with the constant witness")
            decoded = active.pop("decoded")
            if not active["high_final_drop"]["wrong_physical_slots"]:
                require(decoded == expected, "surviving logical energy has an incorrect physical copy")
                active["exact_energy_words_by_logical_query"] = [
                    decoded[next(i for i, (q, _, _) in enumerate(site) if q == query)] for query in range(32)
                ]
            full.append({**item, **active, "why_selected": targets.get(q, "full_projector_needed"),
                         "tight_key_forecast": seeded_key_cost(widths)})
    require(len(records) == donor["count_by_first_gate"]["cross_tensor_q1"], "B332 parent gate coverage")
    return {
        "schema": "mollu/batch-334/final-projection/v1",
        "spec_and_donors_sha256": {str(p.relative_to(ROOT)): file_sha256(p)
                                   for p in (SPEC, Path(__file__), Path(b332.__file__), b332.ARCHIVE)},
        "constant_failure_bit_fields": ["high_projected_dc", "high_then_drop_final_dc", "drop_then_low_final_dc"],
        "counts_by_constant_failure_bits": counts, "parent_passing_geometry_count": len(records),
        "b332_lexicographic_parent_passing_failure_codes": "".join(status_codes),
        "whole_witness_rows_sha256": sha256(json.dumps(records, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        "independent_projector_checks": proof_checks(), "independently_derived_energy_words": energy,
        "selected_detailed_reruns": full,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    output = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(output == ARCHIVE.read_text(), "B334 exact replay differs")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
