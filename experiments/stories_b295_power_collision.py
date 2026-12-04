"""An exact constant-input collision after the first B291 power."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
from itertools import combinations
import json
from math import isqrt, prod
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/295-power-collision-spec.md"
RECEIPT = ROOT / "benchmarks/batch-295-power-collision.json"
B291_SHA = "cd47ba8e67eca7969b9c1df2d26517e6fef802043a3c357c2dfc9fb186edaff1"
B282_SHA = "6ca5cb4044d2e6a7a83107d5348d029f4aced11b52855b5fdab7b053959e9d57"
GATE = F(1, 2000)
NOISE = F(1, 2**24)
TARGET_UNITS = 2**128


def pinned(name, digest):
    data = (ROOT / "benchmarks" / name).read_bytes()
    assert sha256(data).hexdigest() == digest
    return json.loads(data)


def nearest(x):
    if x < 0:
        return -nearest(-x)
    return (2*x.numerator+x.denominator)//(2*x.denominator)


def target_enclosure(energy):
    scaled = 64*TARGET_UNITS**2/(9+7*energy)
    word = isqrt(scaled.numerator//scaled.denominator)
    assert word**2 <= scaled < (word+1)**2
    return word, word+1


def row(energy, amplitude, q, scale):
    shift = nearest(F(-scale, 72))
    input_ideal = amplitude*energy/18
    input_word = nearest(input_ideal*scale)
    shifted = input_word+shift
    raw = 2*shifted**2-scale**2
    t2 = nearest(F(raw, q[13]))
    assert 2*max(abs(shifted), abs(raw)) < prod(q[:14])
    assert 2*abs(t2) < prod(q[:13])
    return {
        "energy": str(energy),
        "t1_input_word": input_word,
        "shifted_word": shifted,
        "t2_numerator": raw,
        "t2_word": t2,
        "target_at_2^-128": target_enclosure(energy),
        "ideal_t2": str(2*(input_ideal+F(shift, scale))**2-1),
    }


def replay():
    archive = pinned("batch-291-compact-factor.json", B291_SHA)
    source = pinned("batch-282-fresh-scalar-raw.json", B282_SHA)
    q, scale = archive["seed"]["q"], archive["seed"]["input_scale"]
    amplitude = F(source["chart_amplitude"])
    paid_scale = F(2**51*741451, 1099511922689)
    assert amplitude == paid_scale**2*F(14*2**19, q[0]*q[1])
    assert source["slots"] == 32 and scale == 2**24
    energies = [F(-1)+F(j, 8192) for j in range(33)]
    rows = [row(e, amplitude, q, scale) for e in energies]
    witness = None
    for left, right in combinations(rows, 2):
        if left["t1_input_word"] == right["t1_input_word"] or left["t2_word"] != right["t2_word"]:
            continue
        gap = F(left["target_at_2^-128"][0]-right["target_at_2^-128"][1], TARGET_UNITS)
        if gap <= 2*GATE:
            continue
        midpoint = (F(left["ideal_t2"])+F(right["ideal_t2"]))/2
        required_error = abs(F(left["ideal_t2"])-midpoint)
        witness = {"left": left, "right": right, "target_gap_lower": str(gap),
                   "decoder_error_lower": str(gap/2), "local_error_midpoint": str(midpoint),
                   "required_error": str(required_error),
                   "allowed_error_model_also_collides": required_error <= NOISE}
        break
    return {"schema": "mollu/b295-power-collision/v1", "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "b291_sha256": B291_SHA, "b282_sha256": B282_SHA, "input_scale": scale, "first_divisor": q[13],
            "amplitude": str(amplitude), "target_gate": str(GATE), "t2_local_budget": str(NOISE),
            "roster_size": len(energies), "witness": witness}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, allow_nan=False) + "\n"
    if args.verify:
        assert RECEIPT.read_text() == result
    else:
        print(result, end="")
