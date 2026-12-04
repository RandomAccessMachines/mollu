"""Replay frozen headwise numerator refinement at the shared F22 energy."""

import argparse
from fractions import Fraction as F
from functools import cache
import json
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.replay_b323_rms_scalar import (
    FIT_GATE, MODEL_GATE, chart, chebyshev, inputs, interval, inverse_bounds,
    operands, prepared_row, quantized_row, signed_error,
)
from experiments.stories_b266_bgv_row_pair import ARCHIVE, fixture, profile, quantized


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/325-refined-heads-spec.md"
RECEIPT = ROOT / "benchmarks/batch-325-refined-heads.json"
B266_SHA = "eb0df803207a1753c661d9ae40b88377cd7cf8621fa1062e989d981744815507"
LOW = (10, 12)
HEADS, FEATURES, QUERIES = 8, 64, 32
CALIBRATION = tuple(range(8))
HELD = tuple(range(8, QUERIES))
ALL_ROWS = CALIBRATION + HELD
INVERSE_ALLOWANCE = F(3, 25000)
ROSTER = tuple((f"gain_plus_{i}", LOW, (10+i, 12), i) for i in range(1, 5)) + (
    ("joint_selected", LOW, (11, 13), 2),
    ("fine_gain_only_selected_differences", (11, 12), (11, 13), 2),
)


def flat(rows):
    return tuple(word for row in rows for word in row)


def word_interval(bits, inv, gamma, fitted, model):
    """Integer numerators satisfying both reference gates for every inverse in inv."""
    bounds = []
    for inv_endpoint in inv:
        slope = gamma * inv_endpoint / (1 << bits)
        require(slope != 0, "zero slope in the pinned normalized fixture")
        for target, gate in ((fitted, FIT_GATE), (model, MODEL_GATE)):
            bounds.append(sorted(((target-gate)/slope, (target+gate)/slope)))
    lower = max(pair[0] for pair in bounds)
    upper = min(pair[1] for pair in bounds)
    return -(-lower // 1), upper // 1


def assess(words, bands, panel):
    mistakes = []
    for row in panel:
        start = row * FEATURES
        for f, (v, (lo, hi)) in enumerate(zip(
                words[start:start+FEATURES], bands[start:start+FEATURES], strict=True)):
            if not lo <= v <= hi:
                mistakes.append((row, f))
    return mistakes


def envelope(words, bits, inv, gamma, targets, panel):
    lower, upper, witness = F(0), F(0), None
    for row in panel:
        for f, weight in enumerate(gamma):
            lo, hi = signed_error(F(words[row*FEATURES+f], 1 << bits) * weight,
                                  inv[row], targets[row][f])
            lower = max(lower, lo)
            if hi > upper:
                upper, witness = hi, [row, f]
    return {"max_error_enclosure_in_1e-12": interval(lower, upper), "upper_witness": witness}


def model_price(geometry, product_heads, right_heads, seed_heads):
    prices = {}
    for n in (4096, 8192):
        basis = geometry[str(n)]["public_interval_divided"]["single"]
        q0, q1 = ((q-1).bit_length() for q in basis["q"])
        wire_full, wire_low = 2*n*(q0+q1)//8, 2*n*q0//8

        def pages(count):
            return (count+n-1)//n

        ordinary = 2*pages(HEADS*QUERIES*FEATURES) + 1
        expanded = ordinary + pages(right_heads*QUERIES*FEATURES) + pages(seed_heads*QUERIES*FEATURES)
        compact = pages((HEADS+right_heads)*QUERIES*FEATURES) + pages(
            (HEADS+seed_heads)*QUERIES+QUERIES*FEATURES)
        prices[str(n)] = {
            "moduli_q0_q1": basis["q"], "regular_request_frames": expanded,
            "compact_optimistic_request_frames": compact,
            "direct_product_vectors_with_regrouping": pages(HEADS*QUERIES*FEATURES)
                + pages(product_heads*QUERIES*FEATURES),
            "regular_request_and_two_reply_tight_bytes": (expanded+1)*wire_full+wire_low,
            "compact_request_and_two_reply_tight_bytes": (compact+1)*wire_full+wire_low,
            "additional_numerator_reply_bytes": wire_full,
            "b266_seeded_keys_tight_bytes": basis["modeled_first_tight_coefficient_bytes"]
                - basis["modeled_recurrent_tight_coefficient_bytes"],
        }
    return prices


def replay():
    require(file_sha256(ARCHIVE) == B266_SHA, "different B266 price geometry")
    geometry = strict_json(ARCHIVE.read_bytes())["prime_geometry"]
    rows, archive = inputs()
    factors = tuple(map(operands, rows))
    residual = tuple(quantized_row(w, *LOW) for w in factors)
    prepared = tuple(map(prepared_row, factors))
    gamma, coeffs = (tuple(map(F, archive[key])) for key in ("gamma", "chebyshev"))
    exact_charts = [chart(sum(x*x for x in row)) for row in prepared]
    exact_gains = [chebyshev(coeffs, z) for z in exact_charts]
    fitted = [[w*x*g for w, x in zip(gamma, row, strict=True)]
              for row, g in zip(prepared, exact_gains, strict=True)]
    model = [tuple(map(F, row["model_norm"])) for row in archive["pairs"]]
    originals = fixture()
    transport = profile(originals, *LOW, False, False, False,
                        quantized(originals, *LOW, False, False, False))
    require(transport["passed"], "baseline residual or energy transport fails")
    energy = [sum(v*v for v in row) for row in residual]
    require([min(energy), max(energy)] == transport["energy_squares_extrema"], "baseline mismatch")
    inv = [inverse_bounds(chart(F(e, 1 << 44))) for e in energy]
    robust = [(lo-INVERSE_ALLOWANCE, hi+INVERSE_ALLOWANCE) for lo, hi in inv]
    offsets = flat(tuple(round(o * (1 << 22)) for o in words[2]) for words in factors)

    @cache
    def bands(bits, with_perturbation):
        paths = robust if with_perturbation else inv
        return flat(tuple(word_interval(bits, paths[q], w, t, m) for w, t, m in
                          zip(gamma, fitted[q], model[q], strict=True)) for q in ALL_ROWS)

    @cache
    def products(gbits, dbits, bits):
        shift = 1 << (bits-gbits-dbits)
        fixed = [(tuple(round(g*(1 << gbits)) for g in gains),
                  tuple(tuple(round(d*(1 << dbits)) for d in col) for col in diffs))
                 for gains, diffs, _ in factors]
        return tuple(tuple(shift*gains[h]*col[h] for gains, diff in fixed for col in diff)
                     for h in range(HEADS))

    def report(meta, words, panel):
        bits = meta["numerator_bits"]
        failures = assess(words, bands(bits, True), panel)
        return {"robust": not failures, "robust_failures": failures,
                "nominal": not assess(words, bands(bits, False), panel),
                "fitted_robust_error": envelope(words, bits, robust, gamma, fitted, panel),
                "model_robust_error": envelope(words, bits, robust, gamma, model, panel)}

    def selection(entry):
        return entry[0]["rank"]

    nominated, retrospective, families = [], [], {}
    for name, default, changed, k in ROSTER:
        bits = 22+k
        before, after = products(*default, bits), products(*changed, bits)
        increments = [tuple(b-a for a, b in zip(l, r, strict=True)) for l, r in zip(before, after, strict=True)]
        state = tuple((off << k)+sum(term[i] for term in before) for i, off in enumerate(offsets))
        history, candidate_counts = 0, [0, 0, 0]
        local_cal, local_full = [], []
        admissible = bands(bits, True)
        for code in range(1 << HEADS):
            mask = code ^ (code >> 1)
            if code:
                head = (history ^ mask).bit_length()-1
                direction = 1 if mask & (1 << head) else -1
                state = tuple(a+direction*b for a, b in zip(state, increments[head], strict=True))
            history = mask
            n = mask.bit_count()
            right = n if LOW[1] != changed[1] else 0
            extended_gain = name == "fine_gain_only_selected_differences"
            gain = product = HEADS if extended_gain else n
            meta = {"profile": name, "heads": [h for h in range(HEADS) if mask & 1 << h],
                    "numerator_bits": bits, "reissued_right_heads": right,
                    "reissued_gain_seed_heads": gain, "extra_product_heads": product,
                    "rank": [right, product, gain, bits, name, mask]}
            calibration_pass = not assess(state, admissible, CALIBRATION)
            if calibration_pass:
                candidate_counts[0] += 1
                local_cal.append((meta, state))
            if not assess(state, admissible, HELD):
                candidate_counts[1] += 1
                if calibration_pass:
                    candidate_counts[2] += 1
                    local_full.append((meta, state))
        lists = {"calibration_nominee": local_cal, "all_rows_retrospective": local_full}
        families[name] = {"robust_pass_counts_calibration_held_and_all_rows": candidate_counts,
                          **{label: min(items, key=selection)[0] if items else None
                             for label, items in lists.items()}}
        if local_cal:
            nominated.append(min(local_cal, key=selection))
        if local_full:
            retrospective.append(min(local_full, key=selection))

    def selected(items):
        if not items:
            return None
        meta, words = min(items, key=selection)
        args = (meta["extra_product_heads"], meta["reissued_right_heads"], meta["reissued_gain_seed_heads"])
        return {**meta, "calibration": report(meta, words, CALIBRATION),
                "held": report(meta, words, HELD), "modeled_prices": model_price(geometry, *args)}

    positive = flat(tuple(quantized_row(w, 11, 13)) for w in factors)
    return {
        "schema": "mollu/batch-325/refined-heads/v1", "spec_sha256": file_sha256(SPEC), "b266_sha256": B266_SHA,
        "candidate_count": len(ROSTER)*(1 << HEADS), "calibration_rows": CALIBRATION, "held_rows": HELD,
        "inverse_perturbation_absolute": str(INVERSE_ALLOWANCE), "baseline_transport": transport,
        "profiles": families, "calibration_nominee": selected(nominated),
        "all_rows_retrospective": selected(retrospective),
        "f24_independent_offset_control_held": report({"numerator_bits": 24}, positive, HELD),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), indent=2, sort_keys=True) + "\n"
    if args.verify:
        require(RECEIPT.read_text() == rendered, "B325 exact refinement receipt changed")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
