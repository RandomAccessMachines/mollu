"""Exact high-code return fixture and phase/capacity replay."""

from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import prod
import sys

from experiments.periodic_state_screen import center, digest, nearest, read


BASELINE = "benchmarks/batch-168-shared-weighted-comparison-raw.json"
B197 = "benchmarks/batch-197-shared-mask-cohort.json"
SPEC = "research/batches/200-high-code-return-spec.md"
DRIVER = "experiments/quantized/stories_b200_high_code_return_test.go"
RAW = "benchmarks/batch-200-high-code-return-raw.json"
SOURCE = "experiments/high_code_return.py"
T, HIGH_SCALE, VALUE_SCALE = 1 << 64, 1 << 48, 1 << 34
RANK, DEGREE, WIDE = 3, 512, 16384
GAINS = ((Fraction(1, 4), Fraction(-3, 8)), (Fraction(1, 2), Fraction(-1, 4)))
CARRIES = ((-2, 1), (3, -4))


def coefficient(mask, secret, position):
    n = len(mask)
    return sum((1 if i <= position else -1) * mask[(position-i) % n] * s
               for i, s in enumerate(secret) if s)


def make_fixture():
    baseline = read(BASELINE)
    record = next(row for row in baseline["draws"][0] if row["arm"] == "shared_weighted")
    moduli = record["q"][:5]
    assert baseline["log_n"] == 14 and baseline["output_log_scale"] == 34
    supports = [[range(1+16*(2*r+j), 17+16*(2*r+j)) for j in range(2)] for r in range(RANK)]
    secrets = [[[int(i in support) for i in range(DEGREE)] for support in rows] for rows in supports]
    pairs = []
    for pair, gains in enumerate(GAINS):
        masks = [[0] * DEGREE for _ in range(RANK)]
        bodies = [[0] * DEGREE for _ in gains]
        for lane, gain in enumerate(gains):
            carry = CARRIES[pair][lane]
            for i in list(supports[0][lane])[:4*abs(carry)]:
                masks[0][DEGREE-i] = (1 if carry > 0 else -1) * (T//4)
            masks[1][DEGREE-supports[1][lane][0]] = T>>20
            masks[2][DEGREE-supports[2][lane][0]] = -(T>>20)
            bodies[lane][0] = int(gain * HIGH_SCALE)
            adjacent = sum(coefficient(a, s[lane], 1) for a, s in zip(masks, secrets, strict=True))
            bodies[lane][1] = center(adjacent + HIGH_SCALE//8, T)
        pairs.append({"bodies": bodies, "masks": masks, "gain": [float(x) for x in gains]})
    return {"schema": "mollu/batch-200/input/v1", "q": moduli, "p": baseline["p"], "secrets": secrets,
            "pairs": pairs, "high_scale": HIGH_SCALE, "value_scale": VALUE_SCALE}


def interleave(members):
    return [a for group in zip(*members, strict=True) for a in group]


def phase_after_map(body, masks, secrets, multiplier, mod, pos):
    return center(nearest(multiplier*body[pos]) -
                  sum(coefficient([nearest(multiplier*a) for a in row], key, pos)
                      for row, key in zip(masks, secrets, strict=True)), mod)


def bridge(fixtures, mod):
    ratio = Fraction(mod, T)
    fixed = Fraction(VALUE_SCALE, HIGH_SCALE)
    secrets = [interleave(row) for row in fixtures["secrets"]]
    records = []
    for pair, packet in enumerate(fixtures["pairs"]):
        body = interleave(packet["bodies"])
        masks = [interleave((row, [0]*len(row))) for row in packet["masks"]]
        for lane, gain in enumerate(GAINS[pair]):
            raw = body[lane] - sum(coefficient(a, s, lane) for a, s in zip(masks, secrets, strict=True))
            torus = center(raw, T)
            carry = (raw - torus)//T
            assert torus == HIGH_SCALE*gain and carry == CARRIES[pair][lane]
            neighboring = center(body[lane+2] - sum(coefficient(a, s, lane+2)
                                                    for a, s in zip(masks, secrets, strict=True)), T)
            assert neighboring == HIGH_SCALE//8
            scaled = phase_after_map(body, masks, secrets, ratio, mod, lane)
            raised = phase_after_map(body, masks, secrets, fixed, mod, lane)
            rounding_bound = Fraction(1+sum(sum(s) for s in secrets), 2)
            exact_scaled = ratio * torus
            assert abs(exact_scaled - scaled) <= rounding_bound
            assert raised == VALUE_SCALE*gain + (T//HIGH_SCALE)*VALUE_SCALE*carry
            records.append({"pair": pair, "lane": lane, "gain": str(gain), "carry": carry,
                            "torus_code": torus, "next_coefficient_code": neighboring,
                            "ratio_preserving_centered_coefficient": str(scaled),
                            "normalized_lift_centered_coefficient": str(raised)})
    return records


def depth_and_price():
    # With sixteen signed quarter-torus contributions at a wrapped tap,
    # every required carry is reached by a different public mask.
    period = T//HIGH_SCALE
    xs = []
    src = [0] + [1]*16 + [0]*(DEGREE-17)
    for k, shift in product(range(-4, 5), (-1, 1)):
        mask = [0]*DEGREE
        for j in range(1, 4*abs(k)+1):
            mask[DEGREE-j] = (1 if k > 0 else -1) * (T//4)
        body = shift*(HIGH_SCALE//4)
        raw = body - coefficient(mask, src, 0)
        assert raw == k*T + body
        xs.append(str(Fraction(raw, HIGH_SCALE)))
    assert all(Fraction(x) < Fraction(y) for x, y in zip(xs, xs[1:]))
    rows = len(xs) - 1
    depth = (rows-1).bit_length()
    before, after = 4 + depth, 3 + depth
    def key(level):
        return 8*WIDE*(level+1)*(level+2)
    pair = next(row for row in read(B197)["conditional_three_mask_variants"] if row["lanes"] == 2)
    allowance = pair["ordinary_mask_seeded_headroom_before_return_bytes"]
    return {"ordered_alternating_scalar_inputs": xs, "distinct_needed_roots": rows,
            "depth_lower_bound": depth, "needed_input_level": before,
            "one_ingress_key_model_bytes": key(before), "first_post_rescale_relin_model_bytes": key(after),
            "total_two_keys_model_bytes": key(before) + key(after),
            "return_allowance_bytes": allowance}


def native_replay(raw, records, fixture_bytes):
    assert raw["schema"] == "mollu/batch-200/native-scale/v1" and raw["driver_sha256"] == digest(DRIVER)
    assert raw["input_sha256"] == sha256(fixture_bytes).hexdigest()
    assert len(raw["draws"]) == 2
    seen_keys = set()
    results = []
    for draw in raw["draws"]:
        assert len(draw["transfers"]) == 8 and len(draw["switch_bank_bytes"]) == RANK
        assert all(n > 0 for n in draw["switch_bank_bytes"])
        assert len(draw["switch_bank_sha256"]) == RANK
        for name in draw["switch_bank_sha256"]:
            assert len(name) == 64 and int(name, 16) > 0 and name not in seen_keys
            seen_keys.add(name)
        schedule = product(("ratio_preserving", "normalized_lift"), records)
        for transfer, (mode, exact) in zip(draw["transfers"], schedule, strict=True):
            assert transfer["mode"] == mode
            fixed = mode == "normalized_lift"
            assert transfer["pair"] == exact["pair"] and transfer["lane"] == exact["lane"]
            suffix = ("normalized_lift" if fixed else "ratio_preserving") + "_centered_coefficient"
            assert transfer["actual_minus_exact"] == str(int(transfer["centered_coefficient"]) - int(exact[suffix]))
            assert transfer["matches_gain_gate"] is not fixed
        assert set(draw["consumer"]) == {"ratio_preserving", "normalized_control"}
        high, low = [draw["consumer"][key] for key in ("ratio_preserving", "normalized_control")]
        assert high["gain_max_error"] <= 1.7e-6 and low["gain_max_error"] <= 1.7e-6
        for name in ("square", "weighted", "constant_weighted"):
            assert high[name+"_max_error"] > .2 and low[name+"_max_error"] <= .0005
        results.append({
            "serialized_switch_bank_bytes": sum(draw["switch_bank_bytes"]),
            "ratio_preserving_accepted_taps": sum(t["matches_gain_gate"] for t in draw["transfers"][:4]),
            "normalized_lift_accepted_taps": sum(t["matches_gain_gate"] for t in draw["transfers"][4:]),
            "largest_native_coefficient_delta": max(abs(int(t["actual_minus_exact"])) for t in draw["transfers"]),
            "consumer_maximum_errors": draw["consumer"],
        })
    return results


def main():
    fixture = make_fixture()
    fixture_bytes = (json.dumps(fixture, separators=(",", ":")) + "\n").encode()
    if sys.argv[1:] == ["--fixture"]:
        sys.stdout.buffer.write(fixture_bytes)
        return
    assert not sys.argv[1:]
    q = prod(fixture["q"])
    ideal_scale = Fraction(q*HIGH_SCALE, T)
    last = fixture["q"][-1]
    taps = bridge(fixture, q)
    witness = nearest(ideal_scale / 2)
    rescale = lambda c: nearest(Fraction(center(c, q), last))
    predicted = {"gain": str(witness / ideal_scale),
                 "rescaled_square": str(rescale(witness*witness)/(ideal_scale**2/last)),
                 "rescaled_weighted_unit": str(rescale(witness*VALUE_SCALE)/(ideal_scale*VALUE_SCALE/last))}
    assert abs(Fraction(predicted["rescaled_square"])) < Fraction(1, 1000)
    assert abs(Fraction(predicted["rescaled_weighted_unit"])) < Fraction(1, 1000)
    output = {"schema": "mollu/batch-200/high-code-return/v1", "q": fixture["q"], "p": fixture["p"],
              "q4": str(q), "ratio_preserving_scale": str(ideal_scale), "normalized_scale": VALUE_SCALE,
              "centered_square_mean_capacity": str(Fraction(T*T, 2*q*HIGH_SCALE**2)),
              "centered_value_mean_capacity": str(Fraction(T, 2*HIGH_SCALE*VALUE_SCALE)),
              "exact_constant_half_witness": predicted, "interleaved_taps": taps,
              "normalization_depth_and_price": depth_and_price(),
              "native": native_replay(read(RAW), taps, fixture_bytes),
              "source_sha256": {name: digest(name) for name in (RAW, BASELINE, B197, DRIVER, SOURCE, SPEC)}}
    print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
