"""Replay the B281 word archives and the high-basis experiment price."""
import argparse
from fractions import Fraction
from itertools import count
import json
from math import prod
from pathlib import Path

from experiments.projected_trace_storage_screen import prime64
from experiments.replay_b279_reduced_energy import P, Q2, ROOT, Policy, replay

RAW = ROOT / "benchmarks/batch-281-wide-energy-raw.json"
POLICY = Policy(
    "43fea895bcbf6e05821569f9b5f10a28c9f40631", "mollu/b281/wide-energy/v1",
    "281-wide-energy-spec.md", 17179672577, 741451, 30, 8, True, 2,
)


def highest_splitting_prime(log_bound):
    step = 32768
    last = 2**log_bound-step+1
    return next(q for q in count(last, -step) if prime64(q))


def exact_geometry():
    high = json.loads((ROOT/"benchmarks/batch-278-short-scale.json").read_text())["q"]
    q0, cts = (highest_splitting_prime(b) for b in (34, 49))
    assert q0 == POLICY.q0 and cts == 562949952798721
    high_q = [q0, *high[1:-1], cts]
    next_q = [highest_splitting_prime(35), *high[1:-1], highest_splitting_prime(50)]
    assert all(v % 32768 == 1 and prime64(v) for v in high_q+[P, Q2])
    assert len(set(high_q+[P, Q2])) == 17
    high_qp, next_qp = prod(high_q)*P, prod(next_q)*P
    assert high_qp < 2**430 < next_qp
    d = Fraction(2**51*POLICY.k, Q2)
    scale = 7*d*d*2**19/high_q[1]
    ratio = Fraction(2*scale, q0) / Fraction(7*2**102, prod(high[:2]))
    gain = Fraction(2**20, 18*q0)
    return {"high_q": high_q, "high_p": [P], "next_nominal_q": next_q,
            "high_qp": str(high_qp), "next_nominal_qp": str(next_qp),
            "effective_square_scale": str(d), "chart_scale": str(scale),
            "strict_chart_amplitude": str(2*scale/q0), "amplitude_ratio_vs_b272": str(ratio),
            "stock_cts_gain": str(gain), "ideal_diagonal_slot_peak_times_top_q": str(gain*cts/32)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path, nargs="?", default=RAW)
    args = parser.parse_args()
    result = replay(args.raw, POLICY)
    result["geometry_and_prices"] = exact_geometry()
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
