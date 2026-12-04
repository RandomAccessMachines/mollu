"""Replay all four masked B316 field squares and the preceding keep-prime choice."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from experiments.execution_provenance import strict_json
from experiments.replay_b242_fresh_client import check
from experiments.replay_b305_ci_recenter import synthetic_rows
from experiments.replay_b315_bgv_ring_lift import (
    N, Q0, SOURCE as B315_SOURCE, SUMMARY as B315_SUMMARY, frame_sizes, load_profile, replay_draw,
)
from experiments.replay_b309_retained_bgv import Q_WIDE
from experiments.stories_b248_quadratic_prepared import first_prime
from experiments.stories_b301_full_occupancy_bgv import BENCH, COHORTS, JOINT, MODEL, ROOT, cohort_inputs, digest, pinned

STEM = "batch-316-bgv-sized-keep"
RAW = BENCH / (STEM + "-raw.json.gz")
SUMMARY = BENCH / (STEM + "-replay.json")
SPEC = ROOT / "research/batches/316-bgv-sized-keep-spec.md"
SOURCE = "81231e49275939071ea69c722acbc89c0ec3e3c1"
B315_SHA = "e84a7e0958302ca892c92d18bbe7423d983c5b3dc8dc61b3fff71e594ded0db0"
FRESH_DOMAIN = "mollu/b316/fresh/v1"
WARM_DOMAIN = "mollu/b303/public-calibration/v1"
CANDIDATE_KEEP = 4773235761119233
DRAW_ORDER = ("synthetic", "mixed_0", "mixed_1", "fresh")


def select_keep():
    raw = B315_SUMMARY.read_bytes()
    check(sha256(raw).hexdigest() == B315_SHA, "B315 evidence bytes changed")
    preceding = strict_json(raw)
    check(preceding["source_revision"] == B315_SOURCE, "wrong sizing source")
    peak = max(int(d["peak_unreduced_square"]) for d in preceding["draws"])
    minimum = (16 * peak + Q0) // Q0
    keep = first_prime(minimum, 2 * N, 1, (1 << 60) - 1)
    check(keep == CANDIDATE_KEEP and Q0 * keep // 2 >= 8 * peak, "frozen keep does not cover the archived peak")
    sizing = preceding["conditional_next_keep"]
    check((sizing["sampled_peak"], sizing["minimum_threshold"], sizing["first_compatible_prime"], sizing["width"]) ==
          (str(peak), minimum, keep, 53), "selection disagrees with the B315 exact replay")
    return keep, sizing


def public_margins(row):
    model = pinned(MODEL)["model"]
    mixed, mixed_refs, archived = cohort_inputs(model, pinned(JOINT))
    synthetic, synthetic_refs = synthetic_rows(model, WARM_DOMAIN)
    fresh, fresh_refs = synthetic_rows(model, FRESH_DOMAIN)
    check(archived == 1536 and row["fresh_domain"] == FRESH_DOMAIN, "wrong disjoint fixture namespace or mixed cohort")
    check((row["model_sha256"], row["fixture_sha256"], row["synthetic_sha256"], row["mixed_sha256"], row["fresh_sha256"]) ==
          (MODEL[1], COHORTS[1], digest(synthetic), digest(mixed), digest(fresh)), "frozen features or model changed")
    fresh_set = set(map(tuple, fresh))
    check(len(fresh_set) == N // 2 and all(fresh_set.isdisjoint(map(tuple, panel)) for panel in (mixed, synthetic)),
          "B316 fresh fixture overlaps an earlier fixture")
    references = (synthetic_refs, mixed_refs, mixed_refs, fresh_refs)
    return {name: [scores[0] - scores[1] for _, _, scores in refs]
            for name, refs in zip(DRAW_ORDER, references, strict=True)}


def run(path, binary=None):
    keep, sizing = select_keep()
    basis = (Q0, keep, *Q_WIDE[2:])
    active = Q0 * keep
    content, row, slots, roots = load_profile(path, binary, spec=SPEC, source=SOURCE,
                                               schema="mollu/b316-bgv-sized-keep/v1", basis=basis)
    frames = frame_sizes(basis)
    total = sum(frames.values())
    check(total == sizing["modeled_total_bytes"], "new frame totals differ from the frozen projection")
    margins = public_margins(row)
    check(tuple(d["fixture"] for d in row["draws"]) == DRAW_ORDER, "missing fresh masked draw or wrong order")
    for name in frames:
        check(len({d[name]["sha256"] for d in row["draws"]}) == len(DRAW_ORDER), "repeated ciphertext frame")
    decisions = []
    for draw in row["draws"]:
        decisions.append(replay_draw(draw, margins[draw["fixture"]], zero=False, active=active,
                                     slots=slots, roots=roots, frames=frames, tags=(row["margin_tag"], row["square_tag"])))
        if draw["qualified"]:
            check(all(draw[stage]["max_complex_error"] == 0
                      for stage in ("hidden", "scores", "contrast", "field_square", "integer_square")),
                  "nonzero accuracy witness for an exact pass")
    qualified = all(draw["qualified"] for draw in row["draws"])
    check(row["qualified"] is qualified, "campaign qualification differs from the recorded draws")
    return {"schema": "mollu/b316-bgv-sized-keep-replay/v1", "source_revision": SOURCE,
            "spec_sha256": row["spec_sha256"], "native_sha256": sha256(content).hexdigest(),
            "binary_sha256": row["binary_sha256"], "b315_replay_sha256": B315_SHA,
            "input_q": list(basis), "square_q": list(basis[:2]), "retained_centered_radius": str(active // 2),
            "fresh_domain": FRESH_DOMAIN, "fresh_sha256": row["fresh_sha256"], "fresh_queries_disjoint": N // 2,
            "frame_bytes": frames, "total_bytes": total, "draws": decisions, "qualified": qualified}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    output = json.dumps(run(args.raw, args.binary), indent=2, allow_nan=False) + "\n"
    if args.verify:
        check(output == SUMMARY.read_text(), "B316 exact replay differs")
    else:
        print(output, end="")
