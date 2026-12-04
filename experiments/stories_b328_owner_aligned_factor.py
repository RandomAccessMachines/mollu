"""Exact BGV phase checks after aligning the energy factors at issue."""

import argparse
import json
from pathlib import Path

from experiments import stories_b266_bgv_row_pair as b266
from experiments import stories_b326_cross_energy_phase as b326
from experiments.execution_provenance import file_sha256, require
from experiments.stories_b248_quadratic_prepared import product_exact


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "benchmarks/batch-328-owner-aligned-factor.json"
SPEC = ROOT / "research/batches/328-owner-aligned-factor-spec.md"
B326_HASH = "965c37add9cb01594bed0ffe7b70c83494ca849a01f4e5829b76de9bc9960839"


def scaled_factors(factors, multiplier):
    return [([multiplier * x for x in gains], differences, [multiplier * x for x in offsets])
            for gains, differences, offsets in factors]


def difference_factors(upper, aligned):
    combined = []
    for (g, differences, offsets), (g_low, differences_low, offsets_low) in zip(upper, aligned, strict=True):
        require(differences == differences_low, "direct combined factor needs the same difference stream")
        combined.append(([a-b for a, b in zip(g, g_low, strict=True)], differences,
                         [a-b for a, b in zip(offsets, offsets_low, strict=True)]))
    return combined


def raw_producer(factors, expected, n, t, put, read):
    panels, shards = n//4096, 16384//n
    accumulated = [0] * n
    for shard in range(shards):
        heads = [4*row+panels*shard+panel for row in range(2) for panel in range(panels)]
        gains = [row[0][h] for h in heads for _ in range(64) for row in factors]
        differences = [row[1][f][h] for h in heads for f in range(64) for row in factors]
        terms = product_exact(put(gains), put(differences), [0]*n)
        require(read(terms) == [g*d % t for g, d in zip(gains, differences, strict=True)], "panel products")
        accumulated = [a+b for a, b in zip(accumulated, terms, strict=True)]
    if panels == 2:
        accumulated = b266.fold(accumulated, pow(5, 2048, 2*n))
    accumulated = b266.fold(accumulated, 2*n-1)
    offsets = put(b326.slots([row[2] for row in factors], n))
    raw = [a+b for a, b in zip(accumulated, offsets, strict=True)]
    require(read(raw) == [x % t for x in b326.slots(expected, n)], "producer's field lane identity")
    return raw


def compact_price(factors, n, t, q, d, aux, ckks):
    # Arrays with exactly identical encoded words can share a seed region.
    gain_arrays, difference_arrays, offset_arrays = set(), set(), set()
    for rows in factors.values():
        for h in range(8):
            gain_arrays.add(tuple(row[0][h] % t for row in rows))
            difference_arrays.add(tuple(row[1][f][h] % t for row in rows for f in range(64)))
        offset_arrays.add(tuple(row[2][f] % t for row in rows for f in range(64)))
    counts = [len(xs) for xs in (gain_arrays, difference_arrays, offset_arrays)]
    raw_slots = 32*counts[0]+2048*sum(counts[1:])
    inputs = (raw_slots+n-1)//n
    k1, k0 = 2+int(n == 8192), 4
    q0_bits, q1_bits, p_bits = q.bit_length(), d.bit_length(), aux.bit_length()
    bits = q0_bits+q1_bits
    recurrent = 2*n*((inputs+1)*bits+q0_bits)//8
    difference_frames = (2048*counts[1]+n-1)//n
    free_gain_and_offset_floor = 2*n*((difference_frames+1)*bits+q0_bits)//8
    return {
        "distinct_gain_difference_offset_arrays": counts, "free_compact_raw_slots": raw_slots,
        "granted_q1_input_frames": inputs, "full_panel_tensor_products": len(factors)*(16384//n),
        "tight_recurrent_coefficient_bytes": recurrent, "equal_grant_ckks_bytes": ckks,
        "difference_only_tight_floor_bytes": free_gain_and_offset_floor,
        "smaller_than_equal_grant_ckks": recurrent < ckks,
        "low_fold_seeded_key_coefficient_bytes": b266.key_words(n, k1, k0, bits, q0_bits, p_bits),
        "high_fold_seeded_key_coefficient_bytes": b266.key_words(n, k1+k0, 0, bits, q0_bits, p_bits),
    }


def phase_orders(normalized, roles, tag, local, energy, basis, read):
    n, t, q, d, _ = basis
    a, b = roles
    left = normalized[a]
    right = normalized[b] if a == "V" else [x-y for x, y in zip(normalized[b], left, strict=True)]
    inv = pow(tag, -1, t)
    high = q*d
    tensor = product_exact(left, right, [0]*n)
    require(read(tensor) == [tag*w % t for w in local], "factored tensor and lane readout differ modulo T")
    at_high, _ = b326.stage(tensor, high, inv, local, t, read)
    low_tensor, lower = b326.dropped(tensor, t, q, d)
    at_low, _ = b326.stage(low_tensor, q, d*inv, local, t, read)
    low_folded, low_words, steps_low = b326.folded_stages(low_tensor, local, t, q, d*inv, read)
    high_folded, high_words, steps_high = b326.folded_stages(tensor, local, t, high, inv, read)
    expected = energy*(n//32)
    require(expected == low_words == high_words, "declared energy does not match the feature fold")
    high_quotient, high_lower = b326.dropped(high_folded, t, q, d)
    results = {}
    for label, polynomial, stages, intermediate, rounding in (
        ("drop_then_fold", low_folded, steps_low, [at_high, at_low], lower),
        ("fold_then_drop", high_quotient, steps_high, [at_high], high_lower),
    ):
        final, readout = b326.stage(polynomial, q, d*inv, expected, t, read)
        lo = min(energy)
        decoded = [lo+(w-lo) % t for w in readout]
        require(max(energy)-lo < t and sum(x != y for x, y in zip(decoded, expected, strict=True)) ==
                final["wrong_physical_slots"], "output scale then interval decoding")
        results[label] = {
            "passes_all_tensor_and_fold_stages": not any(stage["wrong_physical_slots"]
                                                         for stage in [*intermediate, *stages, final]),
            "fold_steps": [(x["shift"], x["wrong_physical_slots"]) for x in stages],
            "final": final, "rounding": rounding,
        }
    return {"left_coefficient_peak": max(map(abs, left)), "literal_right_coefficient_peak": max(map(abs, right)),
            "high_tensor": at_high, "low_tensor": at_low, "schedules": results}


def test_point(factors, template, spec, production, n):
    point = spec["ring_points"][str(n)]
    t, p = point["t"], point["p"]
    q, d = point["q"]
    basis = n, t, q, d, p
    ckks = point["declared_ckks_recurrent_original_optimistic_bytes"][1]
    require(len({t, q, d, p}) == 4 and all(b326.prime64(k) and k % (2*n) == 1 for k in (t, q, d, p)),
            "split, distinct prime basis")
    words = {key: b326.residual(rows) for key, rows in template.items()}
    auxiliary_key = "W" if production == "aligned" else "B"
    words[auxiliary_key] = b326.residual(factors[auxiliary_key])
    target_words = [[v*(u-64*v) for u, v in zip(upper, lower, strict=True)]
                    for upper, lower in zip(words["U"], words["V"], strict=True)]
    energy = [sum(row) for row in target_words]
    require([min(energy), max(energy)] == spec["energy_word_minimum_maximum"], "original signed F40 energy")
    require(all(b326.digest(words[key]) == spec["word_provenance"][key] for key in template),
            "original release and numerator fixture")
    if production == "aligned":
        expected = [[64*x for x in row] for row in words["V"]]
        require(words["W"] == expected, "aligned owner product")
        roles, tag = ("W", "U"), 64
    else:
        expected = [[a-64*b for a, b in zip(u, v, strict=True)]
                    for u, v in zip(words["U"], words["V"], strict=True)]
        require(words["B"] == expected, "combined owner coefficients")
        roles, tag = ("V", "B"), 1
    tags = {"tensor": tag, "output_scale_mod_t": tag*pow(d, -1, t) % t}
    put, read = b326.ring_context(n, t)
    raw = {key: raw_producer(rows, words[key], n, t, put, read) for key, rows in factors.items()}
    canonical = {key: [b266.center(x, t) for x in row] for key, row in raw.items()}
    expected_local = b326.slots(target_words, n)
    results = {}
    for name, coefficients in (("canonical_producers", canonical), ("literal_producers", raw)):
        parents = {key: b326.stage(poly, q*d, 1, b326.slots(words[key], n), t, read)[0]
                   for key, poly in coefficients.items()}
        phase = phase_orders(coefficients, roles, tag, expected_local, energy, basis, read)
        results[name] = {"producer_stage": parents, **phase, "complete_schedules": [
            label for label, report in phase["schedules"].items()
            if report["passes_all_tensor_and_fold_stages"] and not any(row["wrong_physical_slots"] for row in parents.values())]}
    previous = {mode: [name for name in ("low_then_fold", "fold_then_low") if point[key][name]["passed"]]
                for mode, key in (("literal", "literal_derived_factor"),
                                  ("recentered", "optimistic_derived_factor_recenter"))}
    return {"basis_tqp": [t, q, d, p], "energy_tag": tags, "unchanged_clear_gates": spec["fixture_gates"],
            "b326_comparator_schedule_passes": previous, "phase": results,
            "price": compact_price(factors, n, t, q, d, p, ckks)}


def result():
    require(file_sha256(b326.ARCHIVE) == B326_HASH, "B326 exact source receipt hash")
    reference = json.loads(b326.ARCHIVE.read_text())
    raw = b266.fixture()
    base = {key: list(b266.quantized(raw, fg, fd, False, False, False))
            for key, fg, fd in (("R", 10, 12), ("U", 11, 13))}
    entries = {}
    for (fg, fd), fields in b326.FIELDS.items():
        label = f"F{fg}/F{fd}"
        spec = reference["entries"][label]
        v = list(b266.quantized(raw, fg, fd, False, False, False))
        w = scaled_factors(v, 64)
        template = {**base, "V": v}
        variants = {"aligned": {**base, "W": w}}
        if fd == 13:
            variants["combined"] = {**template, "B": difference_factors(template["U"], w)}
        for n, t in fields.items():
            require(spec["ring_points"][str(n)]["t"] == t, "unchanged plaintext field")
            for name, factors in variants.items():
                entries[f"{label}/{n}/{name}"] = test_point(factors, template, spec, name, n)
    return {"schema": "mollu/batch-328/owner-aligned-factor/v1", "b326_sha256": B326_HASH,
            "source_sha256": {str(path.relative_to(ROOT)): file_sha256(path)
                              for path in (SPEC, Path(__file__), Path(b326.__file__))}, "rows": entries}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--verify", action="store_true")
    action.add_argument("--emit", type=Path)
    args = parser.parse_args()
    expected = json.dumps(result(), sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(ARCHIVE.read_text() == expected, "B328 exact phase receipt changed")
        print(f"Verified {ARCHIVE.relative_to(ROOT)}")
    else:
        args.emit.write_text(expected)


if __name__ == "__main__":
    main()
