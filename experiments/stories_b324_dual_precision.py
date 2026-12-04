"""Screen independently quantized owner factors for the Stories260K RMS join."""

import argparse
import json
from fractions import Fraction as F
from math import gcd
from typing import NamedTuple

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.replay_b275_rms_reference import ALLOWANCE, chebyshev, inverse_interval
from experiments.replay_b323_rms_scalar import FIT_GATE, MODEL_GATE, chart, inputs, interval
from experiments.stories_b266_bgv_row_pair import (
    ARCHIVE as B266, B170, ENERGY_DENOM, RESIDUAL_DENOM, ROOT, fixture, profile, quantized,
)


SPEC = ROOT / "research/batches/324-dual-precision-spec.md"
RECEIPT = ROOT / "benchmarks/batch-324-dual-precision.json"
B323 = ROOT / "benchmarks/batch-323-rms-scalar.json"
RELEASE = (10, 12)
NUMERATORS = (RELEASE, (11, 12), (10, 13), (11, 13))
ENERGIES = tuple((g, d) for g in range(14) for d in range(14))
ROLES = ("release", "numerator", "energy")
FACTORS = ("gain", "difference", "offset")
PANELS = {"calibration_first8": range(8), "held_out_last24": range(8, 32), "whole32_audit": range(32)}
CRITERIA = ("charged_nominal", "charged_perturbed", "normalized_only_nominal", "normalized_only_perturbed")


class Quantization(NamedTuple):
    words: list[list[int]]
    energies: list[int]
    charts: list[F]
    inverse: list[tuple[F, F] | None]
    operand_extrema: dict[str, dict[str, int]]
    center: int


def integer_extrema(words):
    words = list(words)
    lo, hi = min(words), max(words)
    return {"minimum": lo, "maximum": hi, "signed_codes": 2*max(abs(lo), abs(hi))+1}


def prepare(rows, precision):
    payloads = list(quantized(rows, *precision, False, False, False))
    extents = dict(zip(FACTORS, (
        integer_extrema(a for gains, _, _ in payloads for a in gains),
        integer_extrema(d for _, diffs, _ in payloads for feature in diffs for d in feature),
        integer_extrema(o for _, _, offsets in payloads for o in offsets),
    ), strict=True))
    words = [[sum(a*d for a, d in zip(gains, ds, strict=True))+o
              for ds, o in zip(diffs, offsets, strict=True)] for gains, diffs, offsets in payloads]
    energies = [sum(x*x for x in row) for row in words]
    bits = sum(precision)
    charts = [chart(F(s, 1 << (2*bits))) for s in energies]
    inverse = [inverse_interval(z) if -1 < z < 1 else None for z in charts]
    cal = energies[:8]
    center = round(F(min(cal)+max(cal), 2))
    return Quantization(words, energies, charts, inverse, extents, center)


def gain_band(slopes, references, gate):
    lower, upper = None, None
    for slope, target in zip(slopes, references, strict=True):
        if slope == 0:
            if abs(target) > gate:
                return None
            continue
        lo, hi = sorted(((target-gate)/slope, (target+gate)/slope))
        lower = lo if lower is None else max(lower, lo)
        upper = hi if upper is None else min(upper, hi)
    return None if lower is not None and lower > upper else (lower, upper)


def passes_band(inverse, band, allowance):
    if inverse is None or band is None:
        return False
    lo, hi = band
    return (lo is None or lo <= inverse[0]-allowance) and (hi is None or inverse[1]+allowance <= hi)


def row_gates(squared, fitted_bands, model_bands, energy_targets, released_residual_ok, allowance):
    result = []
    for inverse, actual, fitted, model, energy, residual_ok in zip(squared.inverse, squared.charts, fitted_bands,
                                                                 model_bands, energy_targets, released_residual_ok,
                                                                 strict=True):
        energy_ok = all(abs(actual-v) <= FIT_GATE for v in energy)
        normalized = residual_ok and passes_band(inverse, fitted, allowance) and passes_band(inverse, model, allowance)
        result.append((normalized and energy_ok, normalized))
    return result


def owner_aliases(release, numerator, energy):
    pairs = (release, numerator, energy)
    output = {}
    for i, factor in enumerate(FACTORS):
        grouped = {}
        for role, pair in zip(ROLES, pairs, strict=True):
            bits = pair[i] if i < 2 else sum(pair)
            grouped.setdefault(bits, []).append(role)
        output[factor] = [{"fraction_bits": k, "routes": v} for k, v in sorted(grouped.items())]
    return output


def code_width(profile, panel):
    return 2*max(abs(profile.energies[i]-profile.center) for i in panel)+1


def selection_key(energy, candidate):
    width = code_width(energy, PANELS["calibration_first8"])
    aliases = sum(len(groups) for groups in candidate["owner_factor_aliases"].values())
    return ((width-1).bit_length(), aliases, width, *candidate["quantizers"]["energy"])


def choose_candidates(candidates, profiles):
    nominees = {}
    for pair in NUMERATORS:
        entries = [v for v in candidates if v["quantizers"]["numerator"] == pair]
        nominees[profile_name(pair)] = {}
        for kind in CRITERIA:
            passes = [v for v in entries if not v["failed"]["calibration_first8"][kind]]
            nominees[profile_name(pair)][kind] = (
                min(passes, key=lambda v: selection_key(profiles[v["quantizers"]["energy"]], v))["id"]
                if passes else None
            )
    return nominees


def normalized_error(indices, inverses, slopes, refs, gate, allowance, tokens):
    lower, upper = F(0), F(0)
    lower_witness, upper_witness = None, None
    allowed_deltas = (-allowance, allowance) if allowance else (F(0),)
    for q in indices:
        inverse = inverses[q]
        if inverse is None:
            return {"decision": "invalid_chart", "row": q, "tokens": tokens[q]}
        for f, (multiplier, target) in enumerate(zip(slopes[q], refs[q], strict=True)):
            for delta in allowed_deltas:
                a, b = sorted(multiplier*(endpoint+delta)-target for endpoint in inverse)
                floor = max(F(0), a, -b)
                if lower_witness is None or floor > lower:
                    lower = floor
                    lower_witness = {"row": q, "tokens": tokens[q], "feature": f, "inverse_delta": str(delta)}
                size = max(abs(a), abs(b))
                if upper_witness is None or size > upper:
                    upper = size
                    upper_witness = {"row": q, "tokens": tokens[q], "feature": f, "inverse_delta": str(delta)}
    return {"max_error_enclosure_in_1e-12": interval(lower, upper), "lower_witness": lower_witness,
            "upper_witness": upper_witness, "gate": str(gate),
            "decision": "passes" if upper <= gate else "witnessed_failure" if lower > gate else "unresolved_enclosure"}


def exact_panel_error(indices, observed, references, tokens, gate):
    peak, location = F(0), None
    for q in indices:
        for f, (value, target) in enumerate(zip(observed[q], references[q], strict=True)):
            error = abs(value-target)
            if location is None or error > peak:
                peak = error
                location = {"row": q, "tokens": tokens[q], "component": f}
    return {"max_error": str(peak), "witness": location, "gate": str(gate), "passes": peak <= gate}


def ranges(profile, indices, bits, tokens, cal_step):
    series = profile.energies
    lo_row = min(indices, key=series.__getitem__)
    hi_row = max(indices, key=series.__getitem__)
    lo, hi = series[lo_row], series[hi_row]
    gcd_step = gcd(*(series[i]-lo for i in indices)) or 1
    feature_values = [x for q in indices for x in profile.words[q]]
    largest_square = max(map(abs, feature_values))**2
    return {"residual_fbits": bits, "residual_words": integer_extrema(feature_values), "energy_fbits": 2*bits,
            "maximum_single_residual_square_word": largest_square,
            "energy_extrema": [lo, hi], "energy_minimum_witness": {"row": lo_row, "tokens": tokens[lo_row]},
            "energy_maximum_witness": {"row": hi_row, "tokens": tokens[hi_row]},
            "energy_raw_signed_codes": 2*hi+1,
            "energy_near_nine_signed_codes": 2*max(abs(lo-9*(1 << (2*bits))), abs(hi-9*(1 << (2*bits))))+1,
            "energy_calibration_centered_codes": code_width(profile, indices),
            "energy_calibration_center": profile.center, "energy_observed_interval_codes": hi-lo+1,
            "energy_observed_difference_gcd": gcd_step, "energy_observed_quotient_codes": (hi-lo)//gcd_step+1,
            "energy_calibration_difference_gcd": cal_step, "energy_calibration_residue": series[0] % cal_step,
            "rows_matching_calibration_congruence": sum((series[i]-series[0]) % cal_step == 0 for i in indices)}


def profile_name(p):
    return f"F{p[0]}/F{p[1]}"


def candidate_id(numerator, energy):
    return f"U{numerator[0]}-{numerator[1]}_E{energy[0]}-{energy[1]}"


def replay():
    rows = fixture()
    prepared_rows, archive = inputs()
    tokens = [r[0] for r in rows]
    require(tokens == [r["tokens"] for r in prepared_rows], "mismatched fixtures")
    gamma, coeff = list(map(F, archive["gamma"])), list(map(F, archive["chebyshev"]))
    residual_targets = [[[F(values[n], RESIDUAL_DENOM) for values in row[4]] for row in rows] for n in range(2)]
    energy_targets = [[(F(value, ENERGY_DENOM)-9)/7 for value in row[5]] for row in rows]
    fitted_gains = [chebyshev(coeff, charts[0]) for charts in energy_targets]
    fitted = [[v*g*gain for v, g in zip(residual, gamma, strict=True)]
              for residual, gain in zip(residual_targets[0], fitted_gains, strict=True)]
    model = [list(map(F, r["model_norm"])) for r in archive["pairs"]]
    release_profile = prepare(rows, RELEASE)
    original = profile(rows, *RELEASE, False, False, False, quantized(rows, *RELEASE, False, False, False))
    require(original == strict_json(B266.read_bytes())["selected_exact_words"]["public_interval_divided"]
            and original["passed"], "changed B266 F22 release control")
    released = [[F(x, 1 << sum(RELEASE)) for x in r] for r in release_profile.words]
    release_ok = [all(abs(value-ref) <= FIT_GATE for target in residual_targets
                      for value, ref in zip(r, target[q], strict=True)) for q, r in enumerate(released)]
    require(all(release_ok), "F22 no longer meets the released residual gates")
    profiles = {pair: prepare(rows, pair) for pair in ENERGIES}
    require(profiles[RELEASE] == release_profile, "quantized alias changed")

    candidates = []
    slopes_by_pair = {}
    for numerator in NUMERATORS:
        normalized = profiles[numerator]
        slopes = [[F(x, 1 << sum(numerator))*w for x, w in zip(r, gamma, strict=True)] for r in normalized.words]
        slopes_by_pair[numerator] = slopes
        fitted_bands = [gain_band(a, t, FIT_GATE) for a, t in zip(slopes, fitted, strict=True)]
        model_bands = [gain_band(a, t, MODEL_GATE) for a, t in zip(slopes, model, strict=True)]
        for precision, squared in profiles.items():
            nominal = row_gates(squared, fitted_bands, model_bands, energy_targets, release_ok, F(0))
            perturbed = row_gates(squared, fitted_bands, model_bands, energy_targets, release_ok, ALLOWANCE)
            decisions = {key: [i for i in range(32) if not checks[i][j]] for key, (checks, j) in zip(
                CRITERIA, ((nominal, 0), (perturbed, 0), (nominal, 1), (perturbed, 1)), strict=True)}
            candidates.append({"id": candidate_id(numerator, precision),
                               "quantizers": dict(zip(ROLES, (RELEASE, numerator, precision), strict=True)),
                               "owner_factor_aliases": owner_aliases(RELEASE, numerator, precision),
                               "energy_fields": {name: code_width(squared, ids) for name, ids in PANELS.items()},
                               "failed": {name: {kind: [i for i in misses if i in ids] for kind, misses in decisions.items()}
                                          for name, ids in PANELS.items()}})

    nominees = choose_candidates(candidates, profiles)
    detailed = {candidate_id(p, p) for p in NUMERATORS}
    detailed.update(v for values in nominees.values() for v in values.values() if v is not None)
    detailed.update(v["id"] for v in candidates if not v["failed"]["whole32_audit"]["normalized_only_nominal"])
    receipts = {}
    for c in candidates:
        if c["id"] not in detailed:
            continue
        labels = c["quantizers"]
        numerator, energy = labels["numerator"], labels["energy"]
        squared = profiles[energy]
        cal_step = gcd(*(x-squared.energies[0] for x in squared.energies[:8])) or 1
        costs = {role: profiles[p].operand_extrema for role, p in labels.items()}
        released_charts = [[v] for v in squared.charts]
        panels = {}
        for name, ids in PANELS.items():
            panels[name] = {"row_indices": list(ids),
                            "released_residual": integer_extrema(x for q in ids for x in release_profile.words[q]),
                            "normalization_numerator": integer_extrema(x for q in ids for x in profiles[numerator].words[q]),
                            "energy_range": ranges(squared, ids, sum(energy), tokens, cal_step),
                            "inverse_enclosure_in_1e-12": interval(min(squared.inverse[q][0] for q in ids),
                                                                  max(squared.inverse[q][1] for q in ids))
                            if all(squared.inverse[q] is not None for q in ids) else None,
                            "invalid_chart_rows": [q for q in ids if squared.inverse[q] is None],
                            "energy_transport_errors": {
                                label: exact_panel_error(ids, released_charts, [[r[j]] for r in energy_targets], tokens, FIT_GATE)
                                for j, label in enumerate(("prepared", "model"))},
                            "normalized_errors": {mode: {
                                label: normalized_error(ids, squared.inverse, slopes_by_pair[numerator], refs, gate, a, tokens)
                                for label, refs, gate in (("fitted", fitted, FIT_GATE), ("model", model, MODEL_GATE))}
                                for mode, a in (("nominal", F(0)), ("perturbed", ALLOWANCE))}}
            report = panels[name]
            energy_ok = all(e["passes"] for e in report["energy_transport_errors"].values())
            for mode, result in report["normalized_errors"].items():
                normalized_ok = all(e["decision"] == "passes" for e in result.values())
                require(normalized_ok == (not c["failed"][name][f"normalized_only_{mode}"])
                        and (energy_ok and normalized_ok) == (not c["failed"][name][f"charged_{mode}"]),
                        "admissible scalar bands disagree with explicit error endpoints")
        receipts[c["id"]] = {**c, "operand_extrema": costs, "panels": panels}
    shared = receipts[candidate_id(NUMERATORS[-1], NUMERATORS[-1])]["panels"]["held_out_last24"]
    upstream = strict_json(B323.read_bytes())["controls"]["F11/F13"]["ideal_join_fitted_and_model"]
    require([shared["normalized_errors"]["nominal"][name]["max_error_enclosure_in_1e-12"]
             for name in ("fitted", "model")] == [g["max_error_enclosure_in_1e-12"] for g in upstream],
            "F24 shared ideal results disagree with the independent B323 targets")

    counts = {profile_name(p): {name: {
        criterion: sum(not c["failed"][name][criterion] for c in candidates if c["quantizers"]["numerator"] == p)
        for criterion in CRITERIA} for name in PANELS} for p in NUMERATORS}
    surviving_full = {key: [c["id"] for c in candidates if not c["failed"]["whole32_audit"][key]] for key in CRITERIA}
    release_gates = {name: {label: exact_panel_error(ids, released, target, tokens, FIT_GATE)
                            for label, target in zip(("prepared", "model"), residual_targets, strict=True)}
                     for name, ids in PANELS.items()}
    return {"schema": "mollu/b324-dual-precision/v1", "spec_sha256": file_sha256(SPEC),
            "b170_sha256": file_sha256(B170), "b266_sha256": file_sha256(B266), "b323_sha256": file_sha256(B323),
            "frozen_candidate_count": len(candidates), "logical_shape": [32, 64, 8],
            "transport_layout": "real query slots as in B265 B", "native_execution": False,
            "released_residual_gates": release_gates, "reported_controls": {profile_name(p): candidate_id(p, p) for p in NUMERATORS},
            "calibration_nominees": nominees, "passing_counts_by_panel": counts, "all32_survivors": surviving_full,
            "detailed_candidates": receipts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    flags = parser.parse_args()
    result = json.dumps(replay(), sort_keys=True, indent=2) + "\n"
    if flags.verify:
        require(result == RECEIPT.read_text(), "archived B324 precision scout changed")
        print(f"Verified {RECEIPT.relative_to(ROOT)}")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
