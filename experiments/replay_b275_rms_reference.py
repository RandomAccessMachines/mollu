"""Enclose the ideal normalized join on the archived B271 observed states."""

import argparse
import base64
from fractions import Fraction as F
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.execution_provenance import require, strict_json
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b263_paired_head import exact_fixture
from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-271-paid-scale-rms-raw.json"
REFERENCE = ROOT / "benchmarks/batch-170-residual-rms-fixture.json"
RECEIPT = ROOT / "benchmarks/batch-275-rms-reference-join.json"
SPEC = ROOT / "research/batches/275-rms-reference-join-spec.md"
RAW_SHA = "1116c4badace5156ad4f0404739a9ec7b368f389cda5c0fe127f0609bc794d40"
UNIT = 1 << 160
REPORT_UNIT = 10**12
ALLOWANCE = F(3, 25000)
FITTED_GATE, MODEL_GATE = F(1, 2000), F(1, 500)


def checked_input(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, f"unexpected input {path.name}")
    return strict_json(data)


def inverse_interval(e):
    require(-1 <= e <= 1, "realized coefficient outside the declared chart")
    squared = 64 * UNIT**2 / (9 + 7 * e)
    lo = math.isqrt(squared.numerator // squared.denominator)
    return F(lo, UNIT), F(lo + 1, UNIT)


def chebyshev(coeff, e):
    last = before_last = F(0)
    for c in reversed(coeff[1:]):
        last, before_last = c + 2*e*last - before_last, last
    return coeff[0] + e*last - before_last


def error_interval(inverse, multiplier, target, additional):
    a, b = sorted((multiplier*(inverse[0] - additional) - target,
                   multiplier*(inverse[1] + additional) - target))
    return max(a, -b, 0), max(abs(a), abs(b))


def root_report(bounds, gate):
    lo, hi = (x * REPORT_UNIT**2 for x in bounds)
    lo = math.isqrt(lo.numerator // lo.denominator)
    hi = math.isqrt(hi.numerator // hi.denominator) + 1
    return {"enclosure_in_1e-12": [lo, hi], "gate": str(gate),
            "decision": "bounded_pass" if bounds[1] <= gate**2 else
            "witness_exceeds_gate" if bounds[0] > gate**2 else "bound_exceeds_gate"}


def decoded_pairs(data, fmt, count):
    raw = base64.b64decode(data, validate=True)
    values = list(struct.iter_unpack(fmt, raw))
    require(len(values) == count, "incomplete observed coordinate array")
    return values


def check_arm(arm, gamma, fitted, model):
    require(arm["qualified"] and arm["arm"] in "BC", "unqualified upstream arm")
    paired = arm["arm"] == "C"
    stride = 16 if paired else 32
    chart = arm["chart"]
    scale = parse_hex(chart["metadata"]["scale_hex"])
    words = decoded_pairs(chart["centered_coefficients_le"], "<q", 8192)
    inverse = [inverse_interval(centered / scale) for (centered,) in words[::256]]
    encoded = arm["residual"]["decoded"]["slot_components_le"]
    residual = decoded_pairs(encoded, "<dd", 4096)
    results = {}
    for allowance in (F(0), ALLOWANCE):
        best_fit, best_model = [F(0), F(0)], [F(0), F(0)]
        for slot, (x, y) in enumerate(residual):
            require(math.isfinite(x) and math.isfinite(y), "nonfinite observed residual")
            q, f = slot % stride, slot // stride % 64
            other = q + 16 if paired else q
            indices = ((q, f, F(x)), (other, f, F(y)))
            for reference, best, complex_norm in ((fitted, best_fit, True), (model, best_model, False)):
                targets = [reference[q][f], reference[other][f] if paired else 0]
                components = [error_interval(inverse[i], gamma[j]*r, target, allowance)
                              for (i, j, r), target in zip(indices, targets, strict=True)]
                aggregate = sum if complex_norm else max
                for end in range(2):
                    best[end] = max(best[end], aggregate(t[end]**2 for t in components))
        results[str(allowance)] = {"fitted_complex": root_report(best_fit, FITTED_GATE),
                                   "model_component": root_report(best_model, MODEL_GATE)}
    return {"arm": arm["arm"], "physical_slots": len(residual), "results": results}


def replay():
    upstream = checked_input(RAW, RAW_SHA)
    archive = checked_input(REFERENCE, "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e")
    digest, (residual, _), (chart, _) = exact_fixture(strict_json(fixture_bytes()), archive)
    require(digest == upstream["clear_f46_sha256"] and upstream["accepted"], "unqualified source receipt")
    gamma, coeff = list(map(F, archive["gamma"])), list(map(F, archive["chebyshev"]))
    require(len(gamma) == 64 and len(coeff) == 16, "unexpected B170 operator")
    gains = [chebyshev(coeff, r) for r in chart]
    fitted = [[gamma[f]*residual[q*64+f]*gains[q] for f in range(64)] for q in range(32)]
    model = [list(map(F, pair["model_norm"])) for pair in archive["pairs"]]
    draws = upstream["blocks"]
    require([block["draw"] for block in draws] == [0, 1], "expected two complete B271 key blocks")
    result = []
    for draw in draws:
        arms = draw["arms"]
        require([arm["arm"] for arm in arms] == ["B", "C"], "expected both native layouts")
        result.append({"draw": draw["draw"], "arms": [check_arm(a, gamma, fitted, model) for a in arms]})
    return {"schema": "mollu/b275/rms-reference-join/v1", "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "input_receipt_sha256": RAW_SHA, "upstream_executable_sha256": upstream["binary_sha256"],
            "draws": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    value = replay()
    if args.verify:
        require(value == strict_json(RECEIPT.read_bytes()), "B275 reference replay differs")
    else:
        print(json.dumps(value, indent=2))
