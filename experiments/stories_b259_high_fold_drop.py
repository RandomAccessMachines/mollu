"""Keep the exact B258 square, feature sum and affine center at Q1."""

import argparse
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments import stories_b258_late_bgv_square as b258
from experiments import stories_b248_quadratic_prepared as b248
from experiments import stories_b250_split_rms_energy as b250
from experiments.stories_b248_quadratic_prepared import Codec, centered, product_exact, psi
from experiments.stories_b250_split_rms_energy import cost, ring_fold, split_slot_order


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/259-high-fold-drop-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-259-high-fold-drop.json"
B254_RAW = ROOT / "benchmarks/batch-254-native-four-key-fold-raw.json"
B254_REPLAY = ROOT / "benchmarks/batch-254-native-four-key-fold-replay.json"
DONORS = {
    b258.ARCHIVE: "0adcc13c1057adefec5e64908a82b49f80956eff6a8fecad62fa2e0a7f1c8ae2",
    B254_RAW: "56b058f63fd0aceed793d0fe0d56b73f7da840bcd43a00eb6378b83b0ed77aa4",
    B254_REPLAY: "2ff7daa071cadb437b1e31789934275e061a8cc0f9d99b00aafc83b6507e6c53",
}
FEATURES, LANES, N = b258.FEATURES, b258.LANES, b258.N
COMPOSED = ((32,), (64,), (128,), (128, 128), (512,), (512, 512))


def load(path):
    return strict_json(path.read_bytes())


def field_run(previous, residual, energy, tokens):
    field = previous["t"]
    q0, dropped = previous["ordered_q"]
    high = q0*dropped
    out_scale = pow(dropped, -1, field)
    codec = Codec(b258.SUBRING, field, 1)
    order = split_slot_order(b258.SUBRING)
    root, _ = psi(N, field, 1)
    a = b258.fixture_lift(codec, order, root, residual)
    src = b258.row_order(residual)
    high_residual, _, high_read = b258.stage(codec, order, high, 1, a, src, tokens)
    sq = b258.square_coefficients(a)
    inv_t = pow(field, -1, high)
    physical = [x*inv_t % high for x in a]
    physical_square = product_exact(physical, physical, [0]*len(physical))
    require(all((field*x-y*inv_t) % high == 0 for x, y in zip(physical_square, sq, strict=True)),
            "stock t-scaled physical tensor on each normalized square coefficient")
    square_words = [x*x for x in src]
    high_square, actual, _ = b258.stage(codec, order, high, 1, sq, square_words, tokens)
    require(high_residual == previous["high_residual"] and high_square == previous["high_square"],
            "bit-for-bit donor high checkpoints")

    sums = b258.query_rows(square_words)
    lift, folds = sq, []
    for shift in b258.FOLD_SHIFTS:
        step = shift//LANES
        sums = [[x+row[(f+step) % FEATURES] for f, x in enumerate(row)] for row in sums]
        gal = pow(5, shift, 2*b258.SUBRING)
        lift, local = ring_fold(lift, gal), ring_fold(actual, gal)
        report, actual, _ = b258.stage(codec, order, high, 1, lift, b258.row_order(sums), tokens, local)
        folds.append({"shift": shift, **report})
    require(lift == [FEATURES*x if i % FEATURES == 0 else 0 for i, x in enumerate(sq)],
            "direct signed six-stage coefficient trace")
    require([row[0]-b258.ENERGY_OFFSET for row in sums] == energy
            and all(len(set(row)) == 1 for row in sums), "independent full feature sum")

    bias = centered(-b258.ENERGY_OFFSET, field)
    lift[0] += bias
    actual[0] += bias
    expected = energy*FEATURES
    high_affine, a, _ = b258.stage(codec, order, high, 1, lift, expected, tokens, actual)
    quotient, rho = b258.transparent_drop(a, field, q0, dropped)
    require(all((x % field)*dropped % field == y % field for x, y in zip(quotient, a, strict=True)),
            "unwrapped quotient field scale")
    unwrapped = b258.read_frame(codec, order, quotient, out_scale)
    final, _, final_read = b258.stage(codec, order, q0, out_scale, quotient, expected, tokens)
    require(all(final_read[i:i+LANES] == final_read[:LANES] for i in range(0, len(final_read), LANES)),
            "energy replica equality after the drop")

    stages = [high_residual, high_square, *folds, high_affine, final]
    return {"t": field, "ordered_q": [q0, dropped], "high_residual": high_residual,
            "high_square": high_square, "high_feature_folds": folds,
            "high_affine": {**high_affine, "normalized_scalar_argument": bias},
            "degree_two_aggregate_drop": {**final, "maximum_absolute_body_remainder": max(map(abs, rho)),
                "remainder_sha256": b258.digest(rho),
                "wrong_queries_without_low_centering": len({i % LANES for i, (v, e) in enumerate(zip(unwrapped, expected, strict=True)) if v != e % field})},
            "all_field_stages_passed": all(stage["wrong_queries"] == 0 for stage in stages)}, (high_read, final_read[:LANES])


def baseline():
    raw, replay = load(B254_RAW), load(B254_REPLAY)
    require(raw["passed"] and replay["passed"] and replay["raw_sha256"] == DONORS[B254_RAW],
            "passing B254 control bound to actual key receipts")
    out = []
    for raw_draw, audit in zip(raw["draws"], replay["draws"], strict=True):
        frames = [*raw_draw["request"], raw_draw["shared_residual"]["frame"], raw_draw["compact_energy"]["frame"]]
        keys = [k["seeded_wire"] for k in raw_draw["selected_keys"]]
        recurrent, key_bytes = ([sum(f[name] for f in items) for name in
                                ("native_bytes", "tight_with_native_headers_bytes")] for items in (frames, keys))
        first = [r+k for r, k in zip(recurrent, key_bytes, strict=True)]
        prices = audit["actual_key_objects_and_forecast_first_packet"]
        require(prices["recurrent_both_states_native"] == recurrent[0]
                and [prices["compact_first_both_states_native"], prices["compact_first_both_states_tight"]] == first,
                "B254 reconstructed first and recurring packet")
        out.append({"recurrent_native_tight_bytes": recurrent, "first_native_tight_bytes": first,
                    "key_native_tight_bytes": key_bytes,
                    "expanded_key_coefficient_bytes": prices["compact_expanded_coefficients"]})
    require(len(out) == 2 and out[0] == out[1], "same geometry across both actual B254 draws")
    return out[0]


def prices(numbers, ckks):
    q = numbers[0]["ordered_q"]
    require(all(row["ordered_q"] == q for row in numbers), "conditional common-basis bank model")
    q_bits = [x.bit_length() for x in q]
    heads = [pow(5, j, 2*N) for j in (2048, 4096)]+[2*N-1]
    options = {}
    for name, shifts, high in (("b258_low_six", tuple((s,) for s in b258.FOLD_SHIFTS), False),
                               ("high_six", tuple((s,) for s in b258.FOLD_SHIFTS), True),
                               ("high_four", COMPOSED, True)):
        support = sorted({s for group in shifts for s in group})
        galois = [pow(5, s, 2*N) for s in support]
        require(not set(galois) & set(heads), "no free high-cap reuse of head keys")
        for step, group in zip(b258.FOLD_SHIFTS, shifts, strict=True):
            require(prod(pow(5, s, 2*N) for s in group) % (2*N) == pow(5, step, 2*N),
                    "composed physical ideal permutation")
        key_counts = (1, 3+len(galois), 0, 0) if high else (1, 3, 0, len(galois))
        geometry = cost(q_bits, 17, len(numbers), key_counts)
        first = [geometry["forecast_native_first"], geometry["forecast_tight_first_with_headers"]]
        recurrence = [geometry["forecast_native_recurrent"], geometry["forecast_tight_recurrent_with_headers"]]
        options[name] = {"feature_key_q_level": int(high), "feature_key_shifts": support,
                         "feature_galois_elements": galois, "feature_switches_per_field": sum(map(len, shifts)),
                         "feature_additions_per_field": len(shifts), "geometry": geometry,
                         "first_delta_native_tight_bytes_vs_b254": [r-c for r, c in zip(first, ckks["first_native_tight_bytes"], strict=True)],
                         "recurrent_delta_native_tight_bytes_vs_b254": [r-c for r, c in zip(recurrence, ckks["recurrent_native_tight_bytes"], strict=True)]}
    return {"head_galois_elements": heads, "options": options}


def replay():
    for path, pin in DONORS.items():
        require(file_sha256(path) == pin, f"frozen receipt {path.name}")
    donor = load(b258.ARCHIVE)
    require(file_sha256(b258.B250) == b258.B250_SHA and all(file_sha256(ROOT/path) == pin for path, pin in donor["source_sha256"].items()),
            "B258 source and B250 profile binding")
    raw, records = b258.exact_inputs()
    fixture_sha = sha256(raw).hexdigest()
    require(fixture_sha == donor["fixture_sha256"], "identical prepared objective")
    residual, energy = b258.fixture_values(records)
    residual_words = b258.row_order(residual)
    residual_ref = b258.row_order([[f[2:4] for f in row[2]] for row in records])
    energy_ref = [row[3:5] for row in records]
    tokens = [row[0] for row in records]
    fields, frames = zip(*(field_run(profile, residual, energy, tokens) for profile in donor["fields"]), strict=True)
    ckks = baseline()
    releases = []
    for indices in ((0,), (1, 2)):
        group = [fields[i] for i in indices]
        ts = [v["t"] for v in group]
        r, e = (b258.signed_release(ts, [frames[i][j] for i in indices]) for j in (0, 1))
        rg = b258.assess(r, residual_words, residual_ref, b258.UNIT)
        eg = b258.assess(e, energy, energy_ref, b258.UNIT**2, energy=True)
        passed = (all(v["all_field_stages_passed"] for v in group)
                  and all(v[key] == 0 for v in (rg, eg) for key in ("wrong_signed_integers", "missed_accuracy_gate")))
        inventory = prices(group, ckks) if passed else None
        improvements = {}
        if inventory is not None:
            for name in ("high_six", "high_four"):
                item = inventory["options"][name]
                first = item["first_delta_native_tight_bytes_vs_b254"]
                recurring = item["recurrent_delta_native_tight_bytes_vs_b254"]
                for codec, f, r in zip(("native", "tight"), first, recurring, strict=True):
                    if f < 0 or r < 0:
                        improvements.setdefault(name, {})[codec] = {"first_packet": f < 0, "recurrent_packet": r < 0,
                            "last_strictly_cheaper_request_count": ((-f-1)//r+1 if f < 0 < r else None)}
        releases.append({"fields": ts, "high_residual": rg, "energy": eg, "passes_exact_and_accuracy": passed,
                         "favorable_inventory_forecast": inventory, "modeled_byte_advantages_vs_b254": improvements})
    prior = []
    for field in donor["fields"]:
        wrong = next((s for s in field["low_feature_folds"] if s["wrong_queries"] > 0), None)
        require(wrong is not None and field["degree_two_drop"]["wrong_queries"] == 0,
                "B258 donor starts from a clean low square and first misses in its fold")
        prior.append({"t": field["t"], "first_wrong_fold_shift": wrong["shift"],
                      "first_wrong_queries": wrong["wrong_queries"],
                      "first_wrong_slot": wrong["first_wrong_slot"],
                      "first_fold_wrap": wrong["unwrapped_lift"]["first_wrap"]})
    return {"schema": "mollu/batch-259/high-fold-drop/v1", "fixture_sha256": fixture_sha,
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p) for p in
                              (SPEC, Path(__file__), Path(b248.__file__), Path(b250.__file__),
                               Path(b258.__file__), b258.B250, b258.B170, *DONORS)},
            "physical_degree": N, "coefficient_subring_degree": b258.SUBRING, "quantizer": [b258.F_G, b258.F_D],
            "b258_low_fold_control": prior, "fields": fields, "signed_releases": releases,
            "b254_both_state_control": ckks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.verify:
        require(ARCHIVE.read_text() == rendered, "B259 exact replay")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
