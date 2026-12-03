"""Freeze B219 public inputs from the B216 roster and the actual B170 skip."""

import argparse
from fractions import Fraction
import json
from math import prod

from experiments.factored_noise_maps_screen import B201, B204, frozen_inputs
from experiments.periodic_state_screen import QK_FIXTURE, VALUE_FIXTURE, digest, read


B216 = "benchmarks/batch-216-query-crt-head-fold.json"
B217 = "benchmarks/batch-217-small-field-occupancy.json"
B170 = "benchmarks/batch-170-residual-rms-fixture.json"
SPEC = "research/batches/219-small-field-receiver-spec.md"
SOURCE = "experiments/stories_b219_small_field_receiver.py"
PROFILES = (
    {"name": "four_full", "n": 16384, "panel": 32, "fields": [193, 257, 449, 577]},
    {"name": "three_split", "n": 8192, "panel": 16, "fields": [1153, 1217, 1601]},
)
MODULI = {"q": 87961108481, "p": 4503599627763713}
GATE = Fraction(1, 2000)


def numerators(row):
    for feature, differences in enumerate(row["differences"]):
        high, fine = (sum(d * g for d, g in zip(differences, gains, strict=True)) for gains in row["gain"])
        high += row["mean"][feature]
        yield high, fine, high + (row["skip_f13"][feature] << 17)


def fixture():
    _, codes, packet = frozen_inputs()
    prior = read(B216)
    picks = read(B217)
    skip = read(B170)
    assert prior["q0"] == picks["q"] == MODULI["q"]
    assert picks["selected_fields"] == PROFILES[0]["fields"] and picks["profiles"][1]["fields"] == PROFILES[1]["fields"]
    rows = []
    for (row, heads), residual, tokens in zip(packet[:32], skip["pairs"], prior["included_timed_tokens"], strict=True):
        assert row["tokens"] == residual["tokens"] == tokens
        rows.append({"tokens": tokens, "gain": [[codes[head[0]][channel] for head in heads] for channel in (0, 1)],
                     "differences": [[row["u"][h][f] - row["v"][h][f] for h in range(8)] for f in range(64)],
                     "mean": [sum(row["u"][h][f] + row["v"][h][f] for h in range(8)) << 16 for f in range(64)],
                     "skip_f13": [round(Fraction(x) * 8192) for x in residual["skip"]],
                     "projection_target": row["real_target"], "skip_target": residual["skip"]})
    max_projection = max_residual = Fraction(0)
    peaks = [0, 0, 0]
    capacity = (prod(PROFILES[1]["fields"]) - 1) // 2
    wraps = []
    for lane, row in enumerate(rows):
        for f, exact in enumerate(numerators(row)):
            h, lo, res = exact
            peaks = list(map(max, peaks, map(abs, exact)))
            value = Fraction(h, 2**30) + Fraction(lo, 2**46)
            target = Fraction(row["projection_target"][f])
            max_projection = max(max_projection, abs(value - target))
            max_residual = max(max_residual, abs(Fraction(res, 2**30) + Fraction(lo, 2**46) - target
                                                 - Fraction(row["skip_target"][f])))
            if abs(res) > capacity:
                wraps.append({"query": lane, "feature": f, "tokens": row["tokens"], "expected_high": res,
                              "aliased_high": (res + capacity) % (2*capacity + 1) - capacity})
    assert max_projection <= GATE and max_residual <= GATE
    assert peaks == [1006236054, 316752406, 1368975291] and len(wraps) == 17
    assert (wraps[0]["tokens"], wraps[0]["feature"], wraps[0]["expected_high"]) == ([259, 421], 38, 1159180169)
    names = B216, B217, B170, B201, B204, QK_FIXTURE, VALUE_FIXTURE, SOURCE, SPEC
    return {"schema": "mollu/batch-219/small-field-receiver-input/v1", **MODULI, "profiles": PROFILES, "rows": rows,
            "source_sha256": {name: digest(name) for name in names}, "preflight": {
                "peaks": peaks, "largest_exact_projection_error": str(max_projection),
                "largest_exact_residual_error": str(max_residual), "three_split_aliases": wraps}}


def fixture_bytes():
    return (json.dumps(fixture(), sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", action="store_true", required=True)
    parser.parse_args()
    print(fixture_bytes().decode(), end="")


if __name__ == "__main__":
    main()
