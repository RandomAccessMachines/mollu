"""Rebuild the exact scope of the Batch 014 controlled Trace key material."""

import json
from math import prod
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1] / "benchmarks"
    raw = json.loads((root / "batch-014-trace-confirmation-m1-max.json").read_text())
    prior = json.loads((root / "batch-011-asymmetric-refresh-strict-m1-max.json").read_text())
    q = raw["q"]
    arms = {a["arm"]: a for a in raw["blocks"][0]["arms"]}
    p0, p1 = arms["E"]["p"]
    assert arms["A"]["p"] == [p0] and (p0, p1) == (72057594038321153, 786433)
    old_one_p = next(case for case in prior["profiles"] if case["basis_name"] == "native-one56")
    gals = old_one_p["native_galois_elements"]
    trace_gals = [s["galois_element"] for s in arms["A"]["steps"]]
    assert set(trace_gals) <= set(gals)
    de_union = [
        sorted({tuple(row["q_indices"]) for side in ("D", "E")
                for row in arms[side]["steps"][j]["groups"]})
        for j in range(len(trace_gals))
    ]
    assert all(len(layout) == 20 for layout in de_union)
    low, one, two = q[0] * p0, prod(q) * p0, prod(q) * p0 * p1
    transcript = {
        "n": raw["n"],
        "q": q,
        "p": [p0, p1],
        "moduli_decimal_exact": {"low_bridge": str(low), "one_p": str(one), "two_p": str(two)},
        "secrets": {
            "s": "fixed H=16384 with uniform support and random signs",
            "t": "fixed H=32 with uniform support and random signs",
        },
        "row_sampler": {
            "mask": "uniform at the row Q/P basis",
            "error": "Lattigo v6.2.0 DefaultXe discrete Gaussian Sigma 3.2 Bound 19.2",
            "scope": "fresh sampler draws per emitted primitive row; aggregates sum those realized rows",
        },
        "families_per_controlled_block": [
            {"name": "shared low bridge", "source": "s", "destination": "t",
             "basis": "low_bridge", "rows": 1},
            {"name": "one-P native return held by suffix constructor", "source": "t", "destination": "s",
             "basis": "one_p", "rows": 17, "unused_in_trace_and_suffix": True},
            {"name": "one-P later suffix and A", "source": "s", "destination": "sigma^-1(s)",
             "basis": "one_p", "galois_elements": gals, "rows_per_element": 17},
            {"name": "one-P relinearization", "source": "s^2", "destination": "s",
             "basis": "one_p", "rows": 17},
            {"name": "B/C common native bank", "source": "s", "destination": "sigma^-1(s)",
             "basis": "two_p", "galois_elements": trace_gals, "rows_per_element": 9},
            {"name": "D/E common bank", "source": "s", "destination": "sigma^-1(s)",
             "basis": "two_p", "galois_elements": trace_gals, "groups_per_element": de_union},
            {"name": "pre-Trace grouped return", "source": "t", "destination": "s",
             "basis": "two_p", "emitted_primitive_rows": 14, "held_after_generation": 1},
        ],
        "resident_return_deployment_alternatives": [
            {"name": "original optimized lazy", "basis": "two_p", "rows": 14,
             "error": "each sampled row error remains separate"},
            {"name": "aggregate-only", "basis": "two_p", "rows": 1,
             "error": "sum of 14 errors, recovered row masks also summed"},
            {"name": "fresh", "basis": "two_p", "rows": 1,
             "error": "one independent sampler draw, secret payload remains P*t"},
            {"name": "optimized aggregate control", "basis": "one_p", "rows": 1,
             "error": "sum of 17 errors"},
        ],
        "comparison": {
            "controlled": "A differs in basis. B/C share rows exactly. D/E share the bank union and input.",
            "security": "joint related messages and approximate releases require a separate game",
            "estimator": "no new estimate; fixed-weight joint transcript outside current iid ternary adapter",
        },
    }
    print(json.dumps(transcript, indent=2))


if __name__ == "__main__":
    main()
