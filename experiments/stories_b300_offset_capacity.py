"""Check the uniform public-offset capacity bound on the first stored power."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import ceil, floor, prod

from experiments import stories_b295_power_collision as phase


SPEC = phase.ROOT / "research/batches/300-offset-capacity-spec.md"
RECEIPT = phase.ROOT / "benchmarks/batch-300-offset-capacity.json"
B295_SHA = "cb3d018ca83d65f71d0479cc4f6d8485fb9b667eea1da618a501c5b550e1f533"
COUNT = 64
FIRST_TARGET = F(56568, 10000)
TARGET_STEP = F(1001, 1_000_000)


def bounds(scale, amplitude, energies):
    first, last = energies[0], energies[-1]
    width = last-first
    # Nearest integer to p-ae_0 for any p in [0,1].
    lowest = phase.nearest(-amplitude*first)
    highest = phase.nearest(1-amplitude*first)
    assert -16 <= lowest <= highest <= 16
    # Each of the input and public shift roundings costs <= 1/2.
    radius = ceil(F(scale, 18)*(F(1, 2)+amplitude*width)+1)
    # The common shift cancels. The two input roundings cost <= 1.
    distance = ceil(F(scale, 18)*amplitude*width+1)
    return radius, distance, (lowest, highest)


def check_offsets(scale, divisor, amplitude, energies, radius, distance):
    result = []
    for gain in range(1, 5):
        largest = 0
        for num in range(33):
            p = F(num, 32)
            carry = phase.nearest(p-amplitude*energies[0])
            public = phase.nearest(F(scale, 18)*p)
            shifted = [phase.nearest(F(scale, 18)*(carry+amplitude*e))-public
                       for e in energies]
            assert max(map(abs, shifted)) <= radius
            assert max(shifted)-min(shifted) <= distance
            words = [phase.nearest(F(gain*(2*x*x-scale*scale), divisor)) for x in shifted]
            assert max(words)-min(words) <= (4*gain*radius*distance)//divisor+1
            largest = max(largest, len(set(words)))
        assert largest < COUNT
        result.append({"gain": gain, "max_distinct_at_33_sampled_offsets": largest})
    return result


def replay():
    fixture = phase.pinned("batch-295-power-collision.json", B295_SHA)
    seed = phase.pinned("batch-291-compact-factor.json", fixture["b291_sha256"])["seed"]
    amplitude = F(fixture["amplitude"])
    scale, divisor = fixture["input_scale"], fixture["first_divisor"]
    q = seed["q"]
    assert q[13] == divisor == 86867969 and scale == seed["input_scale"] == 2**24
    assert amplitude > 0 and divisor % 2 == 1
    assert TARGET_STEP > 2*phase.GATE
    targets = [FIRST_TARGET-j*TARGET_STEP for j in range(COUNT)]
    assert targets[-1] > 0
    energies = [(64/(target**2)-9)/7 for target in targets]
    assert -1 <= energies[0] < energies[-1] <= 1
    for e, target in zip(energies, targets, strict=True):
        assert (9+7*e)*target*target == 64

    radius, distance, carry_range = bounds(scale, amplitude, energies)
    assert (radius, distance) == (466696, 662)
    raw_headroom = 4*(2*radius**2+scale**2)
    assert 2*raw_headroom < prod(q[:14])
    assert 2*F(raw_headroom, divisor)+1 < prod(q[:13])
    capacity = floor(F(16*radius*distance, divisor))+2
    needed = F((COUNT-2)*scale**2, 4*radius*distance)
    assert capacity == 58 < COUNT and F(4*scale**2, divisor) < needed
    sample = check_offsets(scale, divisor, amplitude, energies, radius, distance)

    left = fixture["witness"]["left"]["t2_numerator"]
    right = fixture["witness"]["right"]["t2_numerator"]
    fixed_pair = [
        [phase.nearest(F(gain*word, divisor)) for word in (left, right)]
        for gain in (1, 2, 4)
    ]
    return {
        "schema": "mollu/b300-offset-capacity/v1",
        "spec_sha256": sha256(SPEC.read_bytes()).hexdigest(),
        "b295_sha256": B295_SHA,
        "q": q,
        "p_aux": seed["p"],
        "chart_amplitude": str(amplitude),
        "input_scale": scale,
        "first_divisor": divisor,
        "target_count": COUNT,
        "target_step": str(TARGET_STEP),
        "chart_energy_ends": [str(energies[0]), str(energies[-1])],
        "nearest_carry_range": list(carry_range),
        "shifted_abs_radius": radius,
        "shifted_word_diameter": distance,
        "word_capacity_at_max_gain_all_offsets": capacity,
        "minimum_first_output_scale_in_model": str(needed),
        "required_gain_over_b291_first_scale": str(needed*divisor/(scale**2)),
        "at_original_offset_b295_pair_words_for_gains_1_2_4": fixed_pair,
        "sampled_offset_controls": sample,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, allow_nan=False)+"\n"
    if args.verify:
        assert result == RECEIPT.read_text()
    else:
        print(result, end="")
