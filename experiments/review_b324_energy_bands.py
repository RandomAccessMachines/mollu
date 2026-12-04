"""Independent exact feasibility check by inverting the RMS output bands."""

import argparse
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from math import gcd
from pathlib import Path

from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "benchmarks" / "batch-324-energy-bands-independent.json"
ARCHIVE = ROOT / "benchmarks" / "batch-170-residual-rms-fixture.json"
B170_SHA = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
B219_SHA = "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0"
NUMERATORS = ((10, 12), (11, 12), (10, 13), (11, 13))
RELEASE = NUMERATORS[0]
GROUPS = {"calibration": range(8), "held": range(8, 32), "all": range(32)}
EPS64 = Q(64, 100000)
FIT = Q(1, 2000)
MODEL = Q(1, 500)
PERTURB = Q(3, 25000)


def require(test, message):
    if not test:
        raise ValueError(message)


def load():
    packed, archived = fixture_bytes(), ARCHIVE.read_bytes()
    require(
        (sha256(packed).hexdigest(), sha256(archived).hexdigest()) == (B219_SHA, B170_SHA),
        "unexpected prepared or model fixture",
    )
    rows = json.loads(packed)["rows"]
    model = json.loads(archived)
    require(len(rows) == len(model["pairs"]) == 32, "expected the frozen 32 rows")
    require(
        all(r["tokens"] == m["tokens"] for r, m in zip(rows, model["pairs"], strict=True)),
        "model rows and operands differ",
    )
    return rows, model


def owner_factors(row):
    gain = [Q(hi * 65536 + lo, 2**33) for hi, lo in zip(*row["gain"], strict=True)]
    diff = [[Q(sample, 8192) for sample in feature] for feature in row["differences"]]
    offset = [Q(mean, 2**30) + Q(skip, 8192) for mean, skip in zip(row["mean"], row["skip_f13"], strict=True)]
    return gain, diff, offset


def dot_row(gain, diff, offset):
    return [sum(a * b for a, b in zip(gain, col, strict=True)) + c for col, c in zip(diff, offset, strict=True)]


def quantized(gain, diff, offset, gain_bits, diff_bits):
    scale = 1 << (gain_bits + diff_bits)
    rounded_gain = [round(value * (1 << gain_bits)) for value in gain]
    rounded_diff = [[round(value * (1 << diff_bits)) for value in col] for col in diff]
    return dot_row(rounded_gain, rounded_diff, [round(value * scale) for value in offset])


def chebyshev_clenshaw(coeff, x):
    following = next_following = 0
    for coefficient in reversed(coeff[1:]):
        following, next_following = coefficient + 2 * x * following - next_following, following
    return coeff[0] + x * following - next_following


def physical_rows(rows, model, factors):
    gamma = list(map(Q, model["gamma"]))
    coeff = list(map(Q, model["chebyshev"]))
    prepared = [dot_row(*row) for row in factors]
    normalization, transport = [], []
    for row, ref, p, words in zip(rows, model["pairs"], prepared, factors, strict=True):
        direct_energy = sum(x*x for x in p)
        fitted_gain = chebyshev_clenshaw(coeff, (direct_energy + EPS64 - 9) / 7)
        fitted = [x * g * fitted_gain for x, g in zip(p, gamma, strict=True)]
        observed = list(map(Q, ref["model_norm"]))
        normalization.append((fitted, observed))
        model_energy = 64 * Q(ref["model_energy"]) - EPS64
        energy_targets = (direct_energy, model_energy)
        transport_band = (max(energy_targets) - 7 * FIT, min(energy_targets) + 7 * FIT)
        release = [Q(x, 1 << sum(RELEASE)) for x in quantized(*words, *RELEASE)]
        model_residual = [
            Q(v) + Q(skip) for v, skip in zip(row["projection_target"], ref["skip"], strict=True)
        ]
        residual_error = max(abs(x-y) for x, y in zip(release, p, strict=True))
        toward_model = max(abs(x-y) for x, y in zip(release, model_residual, strict=True))
        transport.append((transport_band, residual_error, toward_model))
    return gamma, normalization, transport


def energy_band(slopes, objectives, allowance):
    lows, highs = [], []
    for truth, gate in zip(objectives, (FIT, MODEL), strict=True):
        for slope, target in zip(slopes, truth, strict=True):
            if not slope:
                if abs(target) > gate:
                    return None
                continue
            a, b = (target - gate) / slope, (target + gate) / slope
            lows.append(min(a, b))
            highs.append(max(a, b))
    require(lows, "all-zero row lies outside the frozen ratio construction")
    lower, upper = max(lows) + allowance, min(highs) - allowance
    if lower > upper:
        return None
    require(lower > 0, "row lacks a strictly positive lower gain bound")
    return 64 / (upper * upper) - EPS64, 64 / (lower * lower) - EPS64


def least_span(bands, group):
    if any(bands[q] is None for q in group):
        return None
    lower = max(group, key=lambda q: bands[q][0])
    upper = min(group, key=lambda q: bands[q][1])
    return {
        "span": str(max(0, bands[lower][0] - bands[upper][1])),
        "endpoint_rows": [lower, upper],
    }


def summarize_eligible(roster, energy_words, tables, energy_bits=lambda p: 2 * sum(p), list_all=False):
    def accepted(pair, group, require_transport, robust):
        energies = [Q(e, 1 << energy_bits(pair)) for e in energy_words[pair]]
        for row in group:
            value = energies[row]
            if not 2 < value + EPS64 < 16:
                return False
            band = tables[robust][row]
            if band is None or not band[0] <= value <= band[1]:
                return False
            if require_transport:
                transport, prep, model = tables["transport"][row]
                if not (max(prep, model) <= FIT and transport[0] <= value <= transport[1]):
                    return False
        return True

    def report(pairs, group):
        if not pairs:
            result = {"count": 0, "min_fraction_bits": None, "min_profiles": [], "min_code_width_pair": None}
            return {**result, "profiles": []} if list_all else result
        minimum = min(map(sum, pairs))

        def width(pair):
            words = [energy_words[pair][q] for q in group]
            hi, lo = max(words), min(words)
            return 1 + (hi - lo) // (gcd(*(w - lo for w in words)) or 1)

        pair = min(pairs, key=lambda p: (width(p), sum(p), p))
        result = {
            "count": len(pairs),
            "min_fraction_bits": minimum,
            "min_profiles": [p for p in pairs if sum(p) == minimum],
            "min_code_width_pair": [*pair, width(pair)],
        }
        return {**result, "profiles": pairs} if list_all else result

    return {
        name: {
            f"{endpoint}_{allowance}": report(
                [pair for pair in roster if accepted(pair, group, endpoint == "joint", allowance)], group
            )
            for endpoint, allowance in product(("fit_model", "joint"), ("exact", "perturbed"))
        }
        for name, group in GROUPS.items()
    }


def replay():
    rows, model = load()
    factors = [owner_factors(row) for row in rows]
    gamma, targets, transport = physical_rows(rows, model, factors)
    all_pairs = list(product(range(34), range(14)))
    frozen = [pair for pair in all_pairs if pair[0] < 14]
    energy_words = {}
    quantized_numerators = {}
    for pair in all_pairs:
        quantized_rows = [quantized(*row, *pair) for row in factors]
        energy_words[pair] = [sum(x*x for x in row) for row in quantized_rows]
        if pair in NUMERATORS:
            quantized_numerators[pair] = quantized_rows
    evidence = {}
    for pair, values in quantized_numerators.items():
        tables = {"transport": transport}
        for name, allowance in (("exact", Q(0)), ("perturbed", PERTURB)):
            tables[name] = [
                energy_band([g * Q(x, 1 << sum(pair)) for x, g in zip(row, gamma, strict=True)], truths, allowance)
                for row, truths in zip(values, targets, strict=True)
            ]
        evidence[f"F{pair[0]}/F{pair[1]}"] = {
            "empty_rows": {name: [q for q, band in enumerate(tables[name]) if band is None]
                           for name in ("exact", "perturbed")},
            "arbitrary_energy_span_floor": {name: least_span(tables["exact"], group) for name, group in GROUPS.items()},
            "frozen": summarize_eligible(frozen, energy_words, tables, list_all=True),
            "extended": summarize_eligible(all_pairs, energy_words, tables),
        }
    require(
        [q for q in evidence["F10/F12"]["empty_rows"]["exact"] if q >= 8] == [8, 20],
        "B323 disjoint held bands changed",
    )
    return {
        "schema": "mollu-b324-independent-energy-bands/v1",
        "b170_sha256": B170_SHA,
        "b219_sha256": B219_SHA,
        "frozen_energy_profiles": len(frozen),
        "extended_energy_profiles": len(all_pairs),
        "profiles": evidence,
    }


def compare_primary(replayed, primary):
    require(primary["b170_sha256"] == B170_SHA, "primary model binding differs")
    require(primary["frozen_candidate_count"] == 4 * 196, "primary roster changed")
    primary_panels = {"calibration": "calibration_first8", "held": "held_out_last24", "all": "whole32_audit"}
    primary_gates = {
        "joint_exact": "charged_nominal",
        "joint_perturbed": "charged_perturbed",
        "fit_model_exact": "normalized_only_nominal",
        "fit_model_perturbed": "normalized_only_perturbed",
    }
    for group, label in primary_panels.items():
        for endpoint, gate in primary_gates.items():
            candidates = []
            for numerator in NUMERATORS:
                fg, fd = numerator
                profile = f"F{fg}/F{fd}"
                independent = replayed["profiles"][profile]["frozen"][group][endpoint]
                expected = primary["passing_counts_by_panel"][profile][label][gate]
                require(independent["count"] == expected, f"primary count differs for {profile}/{label}/{gate}")
                keys = [f"U{fg}-{fd}_E{eg}-{ed}" for eg, ed in independent["profiles"]]
                candidates.extend(keys)
                if group == "calibration":
                    nominee = primary["calibration_nominees"][profile][gate]
                    require(nominee in keys if keys else nominee is None, "primary nominee is outside calibration")
            if group == "all":
                require(candidates == primary["all32_survivors"][gate], f"survivor set differs for {gate}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--precision-receipt", type=Path)
    args = parser.parse_args()
    evidence = replay()
    if args.precision_receipt is not None:
        compare_primary(evidence, json.loads(args.precision_receipt.read_text()))
    text = json.dumps(evidence, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(text == RECEIPT.read_text(), "independent B324 replay differs")
    else:
        print(text, end="")
