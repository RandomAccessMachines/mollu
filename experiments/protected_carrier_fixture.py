"""Exact public charts and fixture binding for the B220 protected carrier."""
import argparse
import json
from fractions import Fraction

from experiments.aligned_odd_carrier_screen import actual_inputs, code_at
from experiments.periodic_state_screen import QK_FIXTURE, VALUE_FIXTURE, digest, nearest
from experiments.taylor_weighted_return_screen import guard, taylor_intervals


def fixture():
    gaps, rows = actual_inputs()
    support, _, _ = guard()
    chosen = gaps[:2]
    assert [g.tokens for g in chosen] == [(259, 421)] * 2
    nominals = [nearest(Fraction(g.word, 2**31)) for g in chosen]
    windows = [range(a-116, a+117) for a in nominals]
    bounds = taylor_intervals(max(abs(a) for window in windows for a in window))
    lanes = []
    for head, (g, nominal, window) in enumerate(zip(chosen, nominals, windows, strict=True)):
        assert g.head == head and len({a % 16384 for a in window}) == len(window)
        charts = [
            {"address": a, "codes": code_at(a, bounds), "in_archived_guard": a in support[head]}
            for a in window
        ]
        lanes.append({
            "head": head, "gap_f40": g.word, "nominal_address": nominal,
            "difference_f13": rows[0]["u"][head][0] - rows[0]["v"][head][0],
            "chart": charts,
        })
    return {
        "schema": "mollu/batch-220/protected-carrier-fixture/v1",
        "qk_sha256": digest(QK_FIXTURE), "value_sha256": digest(VALUE_FIXTURE),
        "tokens": rows[0]["tokens"], "fields": [193, 257, 449, 577], "lanes": lanes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=argparse.FileType("x"))
    args = parser.parse_args()
    json.dump(fixture(), args.out, separators=(",", ":"))
    args.out.write("\n")


if __name__ == "__main__":
    main()
