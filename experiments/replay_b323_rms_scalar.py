"""Check the anchored producer and two-feature RMS continuation independently."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
from math import gcd, isqrt
import json
from pathlib import Path

from experiments.stories_b219_small_field_receiver import fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
B170 = ROOT / "benchmarks" / "batch-170-residual-rms-fixture.json"
RECEIPT = ROOT / "benchmarks" / "batch-323-rms-scalar.json"
MODEL_SHA = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
PREPARED_SHA = "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0"
EPS, FIT_GATE, MODEL_GATE = F(1, 100000), F(1, 2000), F(1, 500)
DX, DY = 1 << 128, 10**12


def require(test, message):
    if not test:
        raise ValueError(message)


def inputs():
    prepared, archived = fixture_bytes(), B170.read_bytes()
    require(sha256(prepared).hexdigest() == PREPARED_SHA and sha256(archived).hexdigest() == MODEL_SHA,
            "different Stories260K fixture")
    archive = json.loads(archived)
    rows = json.loads(prepared)["rows"]
    require(len(rows) == 32 and len(archive["gamma"]) == 64 and len(archive["chebyshev"]) == 16
            and [r["tokens"] for r in rows] == [r["tokens"] for r in archive["pairs"]], "wrong model dimensions or rows")
    return rows, archive


def operands(row):
    gain = [F(h * 2**16 + l, 2**33) for h, l in zip(*row["gain"], strict=True)]
    differences = [[F(v, 2**13) for v in col] for col in row["differences"]]
    offsets = [F(m, 2**30) + F(s, 2**13) for m, s in zip(row["mean"], row["skip_f13"], strict=True)]
    return gain, differences, offsets


def prepared_row(words):
    gain, differences, offsets = words
    return [o + sum(a * b for a, b in zip(gain, col, strict=True))
            for o, col in zip(offsets, differences, strict=True)]


def quantized_row(words, fg, fd):
    gain, differences, offsets = words
    return [round(o * 2**(fg + fd))
            + sum(round(a * 2**fg) * round(b * 2**fd) for a, b in zip(gain, col, strict=True))
            for o, col in zip(offsets, differences, strict=True)]


def chart(sum_of_squares):
    return (sum_of_squares + 64 * EPS - 9) / 7


def chebyshev(coefficients, value):
    # Explicit T_n recurrence as an independent check of the B275 Clenshaw evaluation.
    previous, current = F(1), value
    total = coefficients[0] + value * coefficients[1]
    for coefficient in coefficients[2:]:
        previous, current = current, 2 * value * current - previous
        total += coefficient * current
    return total


def interval(lo, hi):
    return [lo * DY // 1, -(-hi * DY // 1)]


def inverse_bounds(value):
    operand = 64 * DX**2 / (9 + 7 * value)
    lo = isqrt(operand.numerator // operand.denominator)
    return F(lo, DX), F(lo + 1, DX)


def signed_error(multiplier, inverse, target):
    lo, hi = sorted(multiplier * g - target for g in inverse)
    return max(lo, -hi, 0), max(abs(lo), abs(hi))


def range_record(values):
    lo, hi = min(values), max(values)
    factor = gcd(*(v - values[0] for v in values)) or 1
    return {"extrema": [lo, hi], "code_width": hi - lo + 1, "difference_gcd": factor,
            "quotient_code_width": (hi - lo) // factor + 1, "held_row_witnesses": [values.index(lo) + 8, values.index(hi) + 8]}


def channels(words, anchor):
    delta = [x - a for x, a in zip(words, anchor, strict=True)]
    linear = 2 * sum(a * d for a, d in zip(anchor, delta, strict=True))
    quadratic = sum(d*d for d in delta)
    return linear, quadratic


def modeled_wire_floor(width, n, fields):
    # Grant exact width, an optimally balanced CRT pair and the B266 variance-only screen.
    t = width if fields == 1 else isqrt(width - 1) + 1
    total = (1 + 2 * (isqrt(78 * t**4 * n * 16**2 - 1) + 1)).bit_length()
    base = max(t.bit_length(), total - 61)
    high_frames = 4 * 8192 // n + 2
    return {"minimum_nominal_q_bits": total, "minimum_q0_bits": base,
            "recurrent_tight_coefficient_bytes_floor": fields * (2 * n // 8) * (high_frames * total + base)}


def consumer_witness(q, tokens, words, size, gamma, target):
    requirements = []
    for f, (x, weight, y) in enumerate(zip(words, gamma, target, strict=True)):
        slope = weight * F(x, size)
        if slope == 0:
            require(abs(y) <= FIT_GATE, "zero residual cannot reach fitted output")
            continue
        lo, hi = sorted(((y - FIT_GATE) / slope, (y + FIT_GATE) / slope))
        requirements.append((lo, hi, f, slope, y))
    lower = max(requirements, key=lambda row: row[0])
    upper = min(requirements, key=lambda row: row[1])
    if lower[0] <= upper[1]:
        return None
    slopes, targets = (lower[3], upper[3]), (lower[4], upper[4])
    best_pair = abs(slopes[1] * targets[0] - slopes[0] * targets[1]) / sum(map(abs, slopes))
    require(best_pair > FIT_GATE, "inconsistent obstruction")
    return {"row": q, "tokens": tokens, "features": [
        {"index": f, "frozen_residual": words[f], "slope": str(slope), "exact_target": str(y),
         "target_enclosure_in_1e-12": interval(y, y), "exact_scalar_band": [str(lo), str(hi)],
         "scalar_band_enclosure_in_1e-12": interval(lo, hi)}
        for lo, hi, f, slope, y in (lower, upper)], "best_pair_error_in_1e-12": interval(best_pair, best_pair)}


def ideal_join(words, energies, scale, gamma, fitted, model):
    maxima = []
    for refs, gate in ((fitted, FIT_GATE), (model, MODEL_GATE)):
        lower = (F(0), None)
        upper = F(0)
        for q in range(8, len(words)):
            z = chart(F(energies[q], scale**2))
            inv = inverse_bounds(z)
            for f, (x, weight, target) in enumerate(zip(words[q], gamma, refs[q], strict=True)):
                lo, hi = signed_error(F(x, scale) * weight, inv, target)
                if lo > lower[0]:
                    lower = (lo, [q, f])
                upper = max(upper, hi)
        decision = "passes" if upper <= gate else "witnessed_failure" if lower[0] > gate else "inconclusive"
        maxima.append({"gate": str(gate), "max_error_enclosure_in_1e-12": interval(lower[0], upper),
                       "largest_lower_bound_row_feature": lower[1], "decision": decision})
    return maxima


def check_lean_premises(witness):
    require(witness["tokens"] == [309, 489], "wrong literal Lean fixture")
    expected = ((19, F(109906441267, 8796093022208), 53909956851, 53909956852),
                (53, F(-202516489287, 35184372088832), -24044130442, -24044130441))
    for feature, (index, slope, lo, hi) in zip(witness["features"], expected, strict=True):
        require(feature["index"] == index and F(feature["slope"]) == slope
                and F(lo, DY) <= F(feature["exact_target"]) <= F(hi, DY), "literal Lean premise differs")


def replay():
    rows, archive = inputs()
    words = [operands(row) for row in rows]
    gamma, coeffs = list(map(F, archive["gamma"])), list(map(F, archive["chebyshev"]))
    model = [list(map(F, row["model_norm"])) for row in archive["pairs"]]
    prepared = [prepared_row(row) for row in words]
    charts = [chart(sum(v*v for v in row)) for row in prepared]
    gains = [chebyshev(coeffs, e) for e in charts]
    fitted = [[g*v*a for g, v in zip(gamma, row, strict=True)]
              for a, row in zip(gains, prepared, strict=True)]
    controls = {}
    for fg, fd in ((10, 12), (11, 12), (10, 13), (11, 13)):
        scale = 2**(fg+fd)
        x = [quantized_row(row, fg, fd) for row in words]
        anchor = [round(F(sum(col), 8)) for col in zip(*x[:8], strict=True)]
        energy = [sum(v*v for v in row) for row in x]
        split = [channels(row, anchor) for row in x]
        c = sum(a*a for a in anchor)
        require(all(c+l+h == e for (l, h), e in zip(split, energy, strict=True)), "split changed energy")
        l_record, h_record = [range_record(values) for values in zip(*split[8:], strict=True)]
        need = max(l_record["quotient_code_width"], h_record["quotient_code_width"])
        entry = {"residual_bits": fg+fd, "anchor_energy": c, "held_channels": {"L": l_record, "H": h_record},
                 "held_direct_energy": range_record(energy[8:]), "modeled_wire_floor": {
                     f"N{n}_{fields}_fields": modeled_wire_floor(need, n, fields)
                     for n in (4096, 8192) for fields in (1, 2)},
                 "ideal_join_fitted_and_model": ideal_join(x, energy, scale, gamma, fitted, model),
                 "arbitrary_common_scalar_refusals": []}
        for q in range(8, len(x)):
            w = consumer_witness(q, rows[q]["tokens"], x[q], scale, gamma, fitted[q])
            if w:
                entry["arbitrary_common_scalar_refusals"].append(w)
        if (fg, fd) == (10, 12):
            parity = [sum(x[q]) % 2 for q in (8, 9)]
            require(parity[0] != parity[1], "quadratic parity witness changed")
            entry["opposite_residual_sum_parity"] = {"rows": [8, 9], "parities": parity}
            entry["hypothetical_lossy_word_quotients"] = {}
            for shift in (32, 34):
                unit = 2**shift
                q_words = [tuple(round(F(w, unit)) for w in pair) for pair in split]
                rounded = [c + unit*(l+h) for l, h in q_words]
                entry["hypothetical_lossy_word_quotients"][shift] = {
                    "held_chart_error_to_prepared_in_1e-12": interval(0, max(
                        abs(chart(F(rounded[q], scale**2)) - charts[q]) for q in range(8, len(x)))),
                    "ideal_join_fitted_and_model": ideal_join(x, rounded, scale, gamma, fitted, model)}
            alt_anchor = [round(F(v) * scale) for v in archive["warmup"]["fitted_residual"]]
            alt = [channels(row, alt_anchor) for row in x]
            # This anchor conditions on the separate B170 warmup token pair only.
            entry["warmup_only_anchor"] = {
                "tokens": archive["warmup"]["tokens"],
                "all32_channel_extrema": [[min(col), max(col)] for col in zip(*alt, strict=True)],
                "all32_h_difference_gcd": gcd(*(h-alt[0][1] for _, h in alt))}
        controls[f"F{fg}/F{fd}"] = entry
    require([r["row"] for r in controls["F10/F12"]["arbitrary_common_scalar_refusals"]] == [8, 20]
            and not controls["F11/F13"]["arbitrary_common_scalar_refusals"], "important fixed witness changed")
    check_lean_premises(controls["F10/F12"]["arbitrary_common_scalar_refusals"][0])
    return {"schema": "mollu/batch-323/rms-scalar-review/v1", "b219_prepared_sha256": PREPARED_SHA, "b170_sha256": MODEL_SHA,
            "held_rows": [8, 32], "decimal_enclosure_denominator": DY, "controls": controls}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    flags = parser.parse_args()
    content = json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False) + "\n"
    if flags.verify:
        require(content == RECEIPT.read_text(), "B323 exact RMS receipt changed")
    else:
        print(content, end="")
