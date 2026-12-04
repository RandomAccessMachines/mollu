"""Check necessary slope signs for a fixed-branch real T1 bypass."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from math import prod

from experiments import certified_precision as iv
from experiments import stories_b295_power_collision as collision


ROOT = collision.ROOT
SPEC = ROOT / "research/batches/296-preangle-bypass-spec.md"
RECEIPT = ROOT / "benchmarks/batch-296-preangle-bypass.json"
FIT_SHA = "62e9d66617d6e736b5a1b37cb0735c10ccbf9b557b4f24890cd20a64bfd8e955"
B295_SHA = "cb3d018ca83d65f71d0479cc4f6d8485fb9b667eea1da618a501c5b550e1f533"
CHART = F(41, 64)
SEGMENTS = 1024


def derivative_upper_bound():
    fit = collision.pinned("batch-272-fused-inverse.json", FIT_SHA)
    poly = next(x for x in fit["fits"] if x["degree"] == 15)
    coeffs = [F(int(n), 2**40) for n in poly["quantized_monomial_numerators_in_2^-40"]]
    derivative = [iv.interval(i*c) for i, c in enumerate(coeffs) if i]
    step = 2*CHART/SEGMENTS
    maxima = []
    for i in range(SEGMENTS):
        lo = -CHART+i*step
        z = (iv.interval(lo)[0], iv.interval(lo+step)[1])
        result = derivative[-1]
        for coeff in reversed(derivative[:-1]):
            result = iv.add(iv.mul(result, z), coeff)
        maxima.append(result[1])
    upper = F(max(maxima), iv.FIXED_UNIT)
    assert upper < 0
    return upper


def branch(turn):
    turn %= 2
    folded = min(turn, 2-turn)
    j = int(folded*8)
    assert j < 8 and folded*8 != j
    return j


def word(k, j, a, q, scale):
    e = -1+F(j, 8192)
    t = collision.nearest((k+a*e)*F(scale, 18))
    shifted = t+collision.nearest(F(-scale, 72))
    numerator = 2*shifted**2-scale**2
    w = collision.nearest(F(numerator, q[13]))
    assert 2*abs(numerator) < prod(q[:14]) and 2*abs(w) < prod(q[:13])
    original_angle = (k+a*e-F(1, 4))/4
    return e, t, w, original_angle, F(18*shifted, 4*scale), collision.target_enclosure(e)


def first_pair(k, a, q, scale):
    states = [word(k, j, a, q, scale) for j in range(33)]
    for left, right in combinations(states, 2):
        e0, t0, w0, theta0, encoded0, g0 = left
        e1, t1, w1, theta1, encoded1, g1 = right
        gap = F(g0[0]-g1[1], collision.TARGET_UNITS)
        if t0 >= t1 or w0 != w1 or gap <= 2*collision.GATE:
            continue
        b = branch(theta0)
        assert {branch(theta1), branch(encoded0), branch(encoded1)} == {b}
        return {"carry": k, "energies": [str(e0), str(e1)], "t1_words": [t0, t1], "t2_word": w0,
                "target_gap_lower": str(gap), "monotone_branch": b, "required_slope_sign": (-1)**b}
    return None


def replay():
    archive = collision.pinned("batch-295-power-collision.json", B295_SHA)
    seed = collision.pinned("batch-291-compact-factor.json", archive["b291_sha256"])["seed"]
    q = seed["q"]
    scale = seed["input_scale"]
    assert q[13] == archive["first_divisor"] and scale == archive["input_scale"]
    a = F(archive["amplitude"])
    pairs = []
    for k in range(-16, 17):
        pair = first_pair(k, a, q, scale)
        if pair is not None:
            pairs.append(pair)
    pairs.sort(key=lambda p: p["t2_word"])
    assert len({p["t2_word"] for p in pairs}) == len(pairs)
    signs = [p["required_slope_sign"] for p in pairs]
    return {"schema": "mollu/b296-preangle-bypass/v1", "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "b295_sha256": B295_SHA, "f40_sha256": FIT_SHA, "chart": str(CHART),
            "derivative_segments": SEGMENTS, "derivative_upper": str(derivative_upper_bound()),
            "pairs": pairs, "minimum_weight_degree": sum(x != y for x, y in zip(signs, signs[1:]))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, allow_nan=False) + "\n"
    if args.verify:
        assert result == RECEIPT.read_text()
    else:
        print(result, end="")
