"""Freeze the B189 fresh projection fixture and its archived B183 anchor."""

import argparse
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import platform

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments.capture_stories_ffn import CHECKPOINT_HASH
from experiments.stories_b183_holdout import compare, digest, pack, pair_id, read, require
from experiments.stories_projection_ingress import BENCH, integer_dot, preparation

FILES = {
    "B089": BENCH / "batch-089-two-token-lut.json",
    "B132": BENCH / "batch-132-terminal-packed-attention-fixture.json",
    "B183": BENCH / "batch-183-first-block-holdout-fixture.json",
}
B183_SHA = "36705c039ff9247edbfdc8091652030d8afa3f1343cbc4bbccc7dcb609738976"
COHORTS = ("archived_edge", "fresh_projection")
SLOTS = 32


def build(checkpoint):
    archive, prior132, prior183 = map(read, FILES.values())
    bindings = {name: digest(p) for name, p in FILES.items()}
    require(bindings["B183"] == B183_SHA and digest(checkpoint) == CHECKPOINT_HASH, "wrong checkpoint or anchor")
    head = archive["selected_ckks"]
    radii = np.asarray(head["radii"], dtype=np.int64)
    seen = {pair_id(r["tokens"]) for r in prior132["pairs"]} | {pair_id(prior132["warmup"]["tokens"])}
    seen |= {pair_id(r["ingress"]["tokens"]) for c in prior183["cohorts"] for r in c["rows"]}
    seen |= {pair_id(pair) for pair in ((448,361), (0,380))}
    pool = [p for k in range(256) if (p := (189+104729*k) % 512**2) not in seen]
    require(len(pool) == len(set(pool)), "duplicate fresh candidate")
    anchor, = [p for p in prior183["cohorts"] if p["name"] == "edges"]
    anchor_ids = [pair_id(r["ingress"]["tokens"]) for r in anchor["rows"]]
    require(anchor["rows"][23]["ingress"]["tokens"] == [32,477], "anchor slot changed")

    _, triples, values, gates, original_words, _ = preparation(checkpoint)
    (query, previous_key, current_key), words = integer_dot(np, triples, 20)
    values13 = np.rint(np.ldexp(values, 13)).astype(np.int64)
    all_ids = pool + anchor_ids
    i, j = np.divmod(all_ids, 512)
    g = words[:, i, j]
    x = g/(radii[:,None]*2**40)
    gain = np.stack([cheb.chebval(u, v) for u, v in zip(x, head["coefficients"], strict=True)])
    u, v = values13[:, i, :]/2**13, values13[:, j, :]/2**13
    a, b = values[:, i, :], values[:, j, :]
    ideal = ((u+v)/2 + gain[...,None]*(u-v)).sum(axis=0)
    target = ((a+b)/2 + (gates[:,i,j,None]-.5)*(a-b)).sum(axis=0)
    error = np.max(np.abs(ideal-target), axis=1)
    require(np.isfinite(x).all() and np.isfinite(error).all(), "nonfinite fixture")
    feasible, outcomes = [], Counter()
    for p, pid in enumerate(pool):
        if np.any(np.abs(g[:,p]) > radii*2**40):
            outcomes["head_domain"] += 1
        elif error[p] > 5e-4:
            outcomes["projection"] += 1
        else:
            outcomes["admitted"] += 1
            feasible.append(p)
    require(len(feasible) >= SLOTS, "underfilled fresh fixture")
    head_extreme = lambda p: max(Fraction(abs(int(word)), int(r)) for word, r in zip(g[:,p], radii, strict=True))
    ordered = feasible[:16] + sorted(feasible[16:], key=lambda p: (-head_extreme(p), all_ids[p]))[:16]

    def record(p, why):
        u, v = int(i[p]), int(j[p])
        tokens = [u, v]
        return {
            "selection": why,
            "ideal_projection_max_component": float(error[p]),
            "ingress": {"tokens": tokens, "query_f20": query[:,v].tolist(), "previous_key_f20": previous_key[:,u].tolist(),
                        "current_key_f20": current_key[:,v].tolist(), "new_gap_f40": g[:,p].tolist()},
            "terminal": {"tokens": tokens, "real_target": target[p].tolist(), "gap_words": original_words[:,u,v].tolist(),
                         "u": values13[:,u].tolist(), "v": values13[:,v].tolist()},
        }

    locked_anchor = []
    for p, row in enumerate(anchor["rows"], len(pool)):
        actual = record(p, "historical_edge")
        compare(actual["ingress"], row["ingress"])
        compare(actual["terminal"], row["terminal"])
        compare(actual["ideal_projection_max_component"], row["clear"]["projection_error"])
        locked_anchor.append(actual)
    fresh = [record(p, "permutation" if n < 16 else "head_magnitude") for n, p in enumerate(ordered)]
    return {
        "schema": "mollu/batch-189/mixed-dot-fixture/v1", "checkpoint_sha256": CHECKPOINT_HASH,
        "source_sha256": digest(Path(__file__)), "archive_sha256": bindings, "numpy_version": np.__version__,
        "python_version": platform.python_version(), "fresh_pool_size": len(pool), "fresh_pool_gates": dict(outcomes),
        "cohorts": [{"name": COHORTS[0], "rows": locked_anchor}, {"name": COHORTS[1], "rows": fresh}],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    generated = build(args.checkpoint)
    if args.verify is None:
        print(pack(generated), end="")
    else:
        compare(generated, read(args.verify))
        print("B189 fixture replays with exact integers and 2e-11 binary64 reference tolerance")


if __name__ == "__main__":
    main()
