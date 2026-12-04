"""Exact finite check for the F22 release with shared F13 differences."""

import argparse
from fractions import Fraction as F
from itertools import product
import json
from math import ceil, floor, gcd

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.replay_b275_rms_reference import ALLOWANCE, chebyshev, inverse_interval
from experiments.replay_b323_rms_scalar import FIT_GATE, MODEL_GATE, chart, inputs
from experiments.stories_b266_bgv_row_pair import (
    B170, BITS, ENERGY_DENOM, RESIDUAL_DENOM, ROOT, fixture, quantized, prime_at,
)
from experiments.stories_b324_dual_quantizer_price import DEGREES, ceil_div, ckks_controls, price_basis


SPEC = ROOT / "research/batches/327-shared-f13-difference-spec.md"
RESULT = ROOT / "benchmarks/batch-327-shared-f13-difference.json"
CROSS_CONTROL = ROOT / "benchmarks/batch-324-cross-energy-exploratory.json"
RELEASE, SHARED, U, V = (10, 12), (9, 13), (11, 13), (4, 13)
F22_TO_REFERENCE = 1 << (BITS - 22)


def residual(gains, differences, offsets):
    return [sum(a * d for a, d in zip(gains, ds, strict=True)) + o
            for ds, o in zip(differences, offsets, strict=True)]


def scores(words, references, factor):
    return [max((abs(w * factor - ref[k]), -f) for f, (w, ref) in
                enumerate(zip(words, references, strict=True))) for k in (0, 1)]


def report(scored, words):
    return {name: {"error": str(F(error, RESIDUAL_DENOM)), "feature": -f, "word": words[-f],
                   "passes": F(error, RESIDUAL_DENOM) <= FIT_GATE}
            for name, (error, f) in zip(("prepared", "model"), scored, strict=True)}


def intersection(references):
    gate = FIT_GATE * RESIDUAL_DENOM
    return [(ceil((max(r) - gate) / F22_TO_REFERENCE), floor((min(r) + gate) / F22_TO_REFERENCE))
            for r in references]


def bracket_cover(candidates, limits):
    """List enough feature intervals to reject all lexicographic assignments."""
    masks = [sum(1 << i for i, (_, w, _) in enumerate(candidates) if not lo <= w[f] <= hi)
             for f, (lo, hi) in enumerate(limits)]
    uncovered = (1 << len(candidates)) - 1
    witness = []
    while uncovered:
        f = max(range(len(masks)), key=lambda i: (masks[i] & uncovered).bit_count())
        newly_excluded = (masks[f] & uncovered).bit_count()
        require(newly_excluded > 0, "infeasibility witness leaves a gain assignment")
        witness.append({"feature": f, "allowed_f22_words": limits[f],
                        "rejecting_assignments_hex": hex(masks[f]), "newly_excluded": newly_excluded})
        uncovered &= ~masks[f]
    return witness


def check_row(index, row, original, nearest, audit_bracket):
    tokens, raw_gain, _, _, refs, _ = row
    g_nearest, ds, off = nearest
    old_words, new_words = residual(*original), residual(*nearest)
    control = report(scores(old_words, refs, F22_TO_REFERENCE), old_words)
    result = {"row": index, "tokens": tokens, "original_f22": control,
              "nearest_f9_f22": {"gains": g_nearest, **report(scores(new_words, refs, F22_TO_REFERENCE), new_words)}}
    require(all(v["passes"] for v in control.values()), "archived release control failed")
    if not audit_bracket:
        return result, g_nearest, min(new_words), max(new_words)

    choices = [sorted({floor(F(g, 1 << 24)), ceil(F(g, 1 << 24))}) for g in raw_gain]
    require(all(g in c for g, c in zip(g_nearest, choices, strict=True)), "nearest-even outside its bracket")
    candidates = []
    limits = intersection(refs)
    feasible = 0
    for g in product(*choices):
        w = residual(g, ds, off)
        sc = scores(w, refs, F22_TO_REFERENCE)
        fits = all(lo <= x <= hi for (lo, hi), x in zip(limits, w, strict=True))
        require(fits == all(e * FIT_GATE.denominator <= RESIDUAL_DENOM for e, _ in sc),
                "integer interval and exact error gates disagree")
        feasible += fits
        candidates.append((g, w, sc))
    prepared_gain, w, sc = min(candidates, key=lambda c: (c[2][0][0], c[0]))
    jointly_best, w_joint, sc_joint = min(candidates, key=lambda c: (max(e for e, _ in c[2]), c[0]))
    result.update({"floor_ceiling_words": choices, "gain_assignments": len(candidates),
                   "prepared_only": {"gains": prepared_gain, **report(sc, w)},
                   "jointly_best_retrospective": {"gains": jointly_best, **report(sc_joint, w_joint)},
                   "joint_feasible_count": feasible})
    if not feasible:
        result["infeasible_cover"] = bracket_cover(candidates, limits)
    return result, prepared_gain, min(min(w) for _, w, _ in candidates), max(max(w) for _, w, _ in candidates)


def cross_continuation(rows, us, vs):
    _, archive = inputs()
    gamma, coeff = [list(map(F, archive[k])) for k in ("gamma", "chebyshev")]
    cross, peaks, strict = [], [[F(-1), 0, 0] for _ in range(4)], True
    peak_factor = 0
    for q, (row, u, v, mr) in enumerate(zip(rows, us, vs, archive["pairs"], strict=True)):
        require(row[0] == mr["tokens"], "unaligned B170 model row")
        u, v = residual(*u), residual(*v)
        factor = [x - 64 * y for x, y in zip(u, v, strict=True)]
        peak_factor = max(peak_factor, max(map(abs, factor)))
        word = sum(y * x for x, y in zip(factor, v, strict=True))
        require(256 * word == sum(x * x - (x - 128*y)**2 for x, y in zip(u, v, strict=True)),
                "different F40 cross-energy word")
        cross.append(word)
        at = chart(F(word, 1 << 40))
        if not -1 < at < 1:
            strict = False
            continue
        refs = [(F(value, ENERGY_DENOM)-9)/7 for value in row[5]]
        for k, truth in enumerate(refs):
            peaks[k] = max(peaks[k], [abs(at - truth), q, 0])
        fitted = chebyshev(coeff, refs[0])
        inverse = inverse_interval(at)
        for f, (u_word, g, (p, _), model) in enumerate(zip(u, gamma, row[4], mr["model_norm"], strict=True)):
            for k, target in enumerate((g * F(p, RESIDUAL_DENOM) * fitted, F(model)), 2):
                for gain in (inverse[0] - ALLOWANCE, inverse[1] + ALLOWANCE):
                    peaks[k] = max(peaks[k], [abs(g * F(u_word, 1 << 24) * gain - target), q, f])
    names = ("chart_prepared", "chart_model", "fitted_perturbed", "model_perturbed")
    gates = (FIT_GATE, FIT_GATE, FIT_GATE, MODEL_GATE)
    bounds = {name: {"ceil_error_times_1e12": ceil(peak * 10**12), "row": q, "feature": f,
                     "gate": str(gate), "passes": strict and peak <= gate}
              for name, (peak, q, f), gate in zip(names, peaks, gates, strict=True)}
    prior = strict_json(CROSS_CONTROL.read_bytes())["fixed_error_controls_including_inverse_perturbation"]["F4/F13"]
    require(all(strict and b["passes"] for b in bounds.values()) and
            [ceil(max(peaks[0][0], peaks[1][0]) * 10**12), *[ceil(p[0] * 10**12) for p in peaks[2:]]] ==
            [prior[k]["upper_bound_in_1e-12"] for k in ("chart_transport", "fitted", "model")],
            "unchanged F24/F17 cross contract drifted from the independent B324 replay")
    return cross, peak_factor, {"strict_chart": strict, "errors": bounds}


def geometry(payloads, cross, peak_factor, release_extrema):
    gain_panels = set()
    offset_panels = set()
    for (fg, fd), rows in payloads:
        gain_panels.update(tuple(row[0][h] << (11 - fg) for row in rows) for h in range(8))
        offset_panels.add(tuple(o << (24 - fg - fd) for _, _, offsets in rows for o in offsets))
    differences = payloads[0][1]
    require(all(gr[1] == dr[1] for _, p in payloads for gr, dr in zip(p, differences, strict=True)),
            "the exact F13 difference stream is not shared")
    diff_panels = {tuple(d[h] for _, ds, _ in differences for d in ds) for h in range(8)}
    residual_extrema = [abs(v) for v in release_extrema]
    residual_extrema.extend(abs(x) for _, rows in payloads[1:] for row in rows for x in residual(*row))
    operand_max = max(abs(x) for _, rows in payloads for gs, ds, offsets in rows
                      for x in [*gs, *offsets, *(w for feature in ds for w in feature)])
    signed_peak = max(peak_factor, operand_max, *residual_extrema)
    span = max(cross) - min(cross) + 1
    cap = max(2*signed_peak + 1, span)
    panels = [len(p) for p in (gain_panels, diff_panels, offset_panels)]
    raw = 32*panels[0] + 2048*sum(panels[1:])
    choices = {}
    for n in DEGREES:
        t = prime_at(cap, 2 * n)
        require(t is not None, "state fits no B266 prime")
        full_requests = sum(ceil_div(2048 * p, n) for p in panels)
        raw_requests = ceil_div(raw, n)
        choices[str(n)] = {"raw_request_frames": raw_requests, "full_request_frames": full_requests,
                           "raw": price_basis(n, (t,), raw_requests + 1, 1, 2 + int(n == 8192), 4),
                           "full": price_basis(n, (t,), full_requests + 1, 1, 2 + int(n == 8192), 4)}
    return {"signed_operand_peak": operand_max, "signed_operand_or_residual_peak": signed_peak,
            "release_extrema_all_brackets": release_extrema, "cross_energy_extrema": [min(cross), max(cross)],
            "cross_energy_span_including_endpoints": span, "cross_energy_difference_gcd_not_used": gcd(
                *(s - cross[0] for s in cross)), "state_code_capacity": cap, "gain_diff_offset_panels": panels,
            "raw_scalar_slots": raw, "degrees": choices}


def replay():
    rows = fixture()
    stage = [list(quantized(rows, *pair, False, False, False)) for pair in (RELEASE, SHARED, U, V)]
    original, nearest, us, vs = stage
    for old, (_, _, off) in zip(original, nearest, strict=True):
        require(old[2] == off, "F22 offset changed")
    audit = any(not all(e * FIT_GATE.denominator <= RESIDUAL_DENOM
                        for e, _ in scores(residual(*p), row[4], F22_TO_REFERENCE))
                for p, row in zip(nearest, rows, strict=True))
    trials = [check_row(i, row, old, near, audit) for i, (row, old, near) in
              enumerate(zip(rows, original, nearest, strict=True))]
    observed, gains, lo, hi = zip(*trials, strict=True)
    selected = [(g, ds, off) for g, (_, ds, off) in zip(gains, nearest, strict=True)]
    cross, peak, successor = cross_continuation(rows, us, vs)
    price = geometry([(SHARED, selected), (U, us), (V, vs)], cross, peak, [min(lo), max(hi)])
    alternate = None
    if audit and any(trial["joint_feasible_count"] == 0 for trial in observed):
        words = [residual(*u) for u in us]
        extrema = [min(map(min, words)), max(map(max, words))]
        alternate = {"output_fraction_bits": 24, "exact_downshift_to_f22_words": sum(
            w % 4 == 0 for r in words for w in r), "rows": [report(scores(w, r[4], 1 << (BITS - 24)), w)
                                                             for r, w in zip(rows, words, strict=True)],
            "price_forecast": geometry([(U, us), (V, vs)], cross, peak, extrema)}
    return {"schema": "mollu/b327-shared-f13-difference/v1", "spec_sha256": file_sha256(SPEC),
            "prepared_fixture_sha256": "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0",
            "model_fixture_sha256": file_sha256(B170), "cross_control_sha256": file_sha256(CROSS_CONTROL),
            "quantizers": {"reference_release": RELEASE, "shared_release": SHARED, "numerator": U, "cross": V},
            "split_row_bound": 8, "bracket_audit": audit, "rows": observed, "cross_f40_words": cross,
            "unchanged_cross_continuation": successor, "shared_f13_price_forecast": price,
            "ckks_price_controls": ckks_controls(), "f24_changed_interface_diagnostic": alternate,
            "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(rendered == RESULT.read_text(), "B327 exact replay differs")
        print(f"Verified {RESULT.relative_to(ROOT)}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
