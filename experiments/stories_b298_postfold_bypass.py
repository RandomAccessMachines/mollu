"""Verify the exact bounded post-fold T1 obstruction without a solver."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments import certified_precision as iv
from experiments import stories_b295_power_collision as collision
from experiments import stories_b296_preangle_bypass as prior
from experiments.stories_b272_fused_inverse import horner
from experiments.stories_b297_cubic_dual import solve


BASE_REVISION = "52ad30d8b575d02421aa472984b9453c0ca385b8"
SPEC = collision.ROOT / "research/batches/298-postfold-bypass-spec.md"
RECEIPT = collision.ROOT / "benchmarks/batch-298-postfold-bypass.json"
SINE_UNIT = 2**30
POWER_DROP_LEVELS = (13, 12, 11)
SUPPORT = (
    (3, -1, 1, -681142147),
    (9, 1, -1, 680532582),
    (13, -1, 1, -681142147),
    (16, 1, -1, 680532582),
)


def derivative_bounds(coefficients):
    derivative = [iv.interval(i*c) for i, c in enumerate(coefficients) if i]
    step = 2*prior.CHART/prior.SEGMENTS
    cells = []
    for i in range(prior.SEGMENTS):
        lo = -prior.CHART+i*step
        box = (iv.interval(lo)[0], iv.interval(lo+step)[1])
        bound = derivative[-1]
        for coefficient in reversed(derivative[:-1]):
            bound = iv.add(iv.mul(bound, box), coefficient)
        cells.append(bound)
    upper = F(max(hi for _, hi in cells), iv.FIXED_UNIT)
    assert upper < 0
    return upper, max(map(iv.magnitude, cells))


def stock_powers(q, input_scale, t):
    word = t+collision.nearest(F(-input_scale, 72))
    scale = F(input_scale)
    headroom = [F(2*abs(word), prod(q[:14]))]
    words, scales = [1], [F(1)]
    for level in POWER_DROP_LEVELS:
        raw = 2*word**2+collision.nearest(-scale**2)
        word = collision.nearest(F(raw, q[level]))
        scale = scale**2/q[level]
        headroom.extend((F(2*abs(raw), prod(q[:level+1])), F(2*abs(word), prod(q[:level]))))
        assert q[level] % 2 and 2*abs(raw-q[level]*word) < q[level]
        words.append(word)
        scales.append(scale)
    maximum_ratio = max(headroom)
    assert maximum_ratio < 1
    return words, scales, maximum_ratio


def replay():
    data = collision.pinned("batch-295-power-collision.json", prior.B295_SHA)
    assert data == json.loads(json.dumps(collision.replay()))
    seed = collision.pinned("batch-291-compact-factor.json", collision.B291_SHA)["seed"]
    q, f = seed["q"], seed["input_scale"]
    assert len(q) == 15 and f == data["input_scale"] == 2**24 and q[13] == data["first_divisor"]
    a = F(data["amplitude"])
    fit = collision.pinned("batch-272-fused-inverse.json", prior.FIT_SHA)
    polynomial = next(row for row in fit["fits"] if row["degree"] == 15)
    coefficients = [F(int(n), 2**40) for n in polynomial["quantized_monomial_numerators_in_2^-40"]]
    derivative_upper, lipschitz = derivative_bounds(coefficients)

    witness = data["witness"]
    left, right = (witness[key]["t1_input_word"] for key in ("left", "right"))
    left_words, scales, left_headroom = stock_powers(q, f, left)
    right_words, right_scales, right_headroom = stock_powers(q, f, right)
    assert left_words == right_words and scales == right_scales
    assert left_words[1] == witness["left"]["t2_word"] == witness["right"]["t2_word"]
    target = [F(word)/scale for word, scale in zip(left_words, scales, strict=True)]
    delta_t = F(right-left, f)
    target_gap = F(witness["target_gap_lower"])
    assert delta_t > 0 and target_gap > 2*collision.GATE
    coefficient_lower = (target_gap-2*collision.GATE)/(lipschitz*delta_t)
    assert coefficient_lower > 13

    constant_t = F(collision.nearest(F(16*f, 18)), f)
    constant_upper = (1+prior.CHART)/constant_t
    assert 0 < constant_upper < 2

    rows, upper, support = [], [], []
    for carry, energy, side, sine_word in SUPPORT:
        assert -16 <= carry <= 16 and energy in (-1, 0, 1) and side in (-1, 1)
        sine = F(sine_word, SINE_UNIT)
        assert -prior.CHART < sine < prior.CHART
        lower_target, upper_target = (F(v, collision.TARGET_UNITS)
                                     for v in collision.target_enclosure(F(energy)))
        output = horner(coefficients, sine)
        margin = lower_target-collision.GATE-output if side == 1 else output-upper_target-collision.GATE
        assert margin > 0

        t = collision.nearest((carry+a*energy)*F(f, 18))
        words, point_scales, headroom = stock_powers(q, f, t)
        assert point_scales == scales
        row = [side*F(t, f)*F(word)/scale for word, scale in zip(words, scales, strict=True)]
        rows.append(row)
        upper.append(1+side*sine)
        support.append({"carry": carry, "energy": energy, "side": side, "outward_sine": str(sine),
                        "outward_margin_lower": str(margin), "encoded_t1_word": t,
                        "headroom_ratio_upper": str(headroom), "constraint_upper": str(upper[-1]),
                        "signed_feature_row": list(map(str, row))})
    columns = list(zip(*rows, strict=True))
    weights = solve([list(column)+[value] for column, value in zip(columns, target, strict=True)])
    assert all(weight > 0 for weight in weights)
    assert [sum(a*w for a, w in zip(column, weights, strict=True)) for column in columns] == target
    coefficient_upper = sum(w*u for w, u in zip(weights, upper, strict=True))
    assert coefficient_upper < F(13, 4) < coefficient_lower

    return {
        "schema": "mollu/b298-postfold-bypass/v1",
        "baseline_revision": BASE_REVISION,
        "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
        "verifier_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "pinned_inputs": {"b291_sha256": collision.B291_SHA, "b282_sha256": collision.B282_SHA,
                          "b295_sha256": prior.B295_SHA, "f40_sha256": prior.FIT_SHA},
        "input_scale": f,
        "stock_power_drop_levels": list(POWER_DROP_LEVELS),
        "stock_power_scales": list(map(str, scales[1:])),
        "output_gate": str(collision.GATE),
        "f40_chart": str(prior.CHART),
        "f40_derivative_cells": prior.SEGMENTS,
        "f40_derivative_upper": str(derivative_upper),
        "f40_absolute_derivative_upper": str(lipschitz),
        "collision": {"encoded_t1_words": [left, right], "signed_t2_word": left_words[1],
                      "common_features": list(map(str, target)), "normalized_delta_t1": str(delta_t),
                      "target_gap_lower": str(target_gap), "coefficient_lower": str(coefficient_lower),
                      "headroom_ratio_upper": str(max(left_headroom, right_headroom))},
        "global_constant": {"carry": 16, "energy": 0, "normalized_t1": str(constant_t),
                            "coefficient_upper": str(constant_upper)},
        "support": support,
        "positive_weights": list(map(str, weights)),
        "coefficient_upper_at_collision": str(coefficient_upper),
        "decision": "reject_constant_and_affine_stock_power_weights_in_the_bounded_fold_model",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    formatted = json.dumps(replay(), indent=2, allow_nan=False) + "\n"
    if args.verify:
        assert RECEIPT.read_text() == formatted, "B298 exact certificate changed"
    else:
        print(formatted, end="")
