"""Replay the full BGV tensor and the exact smaller-message release in B321."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.execution_provenance import strict_json
from experiments.replay_b242_fresh_client import check, digest as file_digest, valid_hash
from experiments.replay_b315_bgv_ring_lift import N, Q_WIDE, frame_sizes, load_profile, words
from experiments.replay_b316_bgv_sized_keep import CANDIDATE_KEEP, DRAW_ORDER as WIDE_DRAWS, public_margins, select_keep
from experiments.stories_b301_full_occupancy_bgv import BENCH, ROOT, T, FieldSlots, centered, digest, product_exact
from experiments.stories_b320_bgv_even_chart import RECEIPT as SCOUT, inspect_draw, root_charts

STEM = "batch-321-bgv-native-sparse"
RAW = BENCH / (STEM + "-raw.json.gz")
SUMMARY = BENCH / (STEM + "-replay.json")
LOG = BENCH / (STEM + ".log")
SPEC = ROOT / "research/batches/321-bgv-native-sparse-spec.md"
SOURCE = "3142d5a1dc7fb35f7b68d17b483554849e22c9ec"
RAW_SHA = "85f20e49706ab923cc7ea270874e8f519767156aaab1163ffb0ad3dd25e03321"
BINARY_SHA = "6f68c7eed508641981fe36b218fb7ae136deef1ac272c87913bb7996ac543d8c"
SCOUT_SHA = "b9e939d42d38c212baa201d0da0a5c3632af4d49fab62e3a6b9925626e9fa997"
BASIS = (Q_WIDE[0], CANDIDATE_KEEP, *Q_WIDE[2:])
ACTIVE = prod(BASIS[:2])
SMALL = N//2
SMALL_ROOT, LARGE_ROOT = 62093, 94083
DRAW_ORDER = ("transparent_mixed", *WIDE_DRAWS)


def check_fibers(words, tag, small, ambient, query_index):
    """Match the even words to the small decoder and both full-ring T roots."""
    projected = small.decode(words[::2], tag)
    large = ambient.decode(words, tag)
    sums = [0]*SMALL
    for i, value in zip(query_index, large, strict=True):
        sums[i] += value
    inv_two = pow(2, -1, T)
    average = [centered(s * inv_two, T) for s in sums]
    check(average == projected, "projected plaintext field has an incorrect X² root map")
    disagreements = sum(x != projected[i] for i, x in zip(query_index, large, strict=True))
    check(bool(disagreements) == any(x % T for x in words[1::2]), "odd field residual does not match the paired roots")
    return projected, disagreements


def replay(path, binary=None):
    raw, row, small, roots = load_profile(path, binary, spec=SPEC, source=SOURCE, schema="mollu/b321-bgv-native-sparse/v1",
                                          basis=BASIS, message_degree=SMALL)
    check(sha256(raw).hexdigest() == RAW_SHA and row["binary_sha256"] == BINARY_SHA, "native archive or executable differs")
    keep, sizing = select_keep()
    check(keep == BASIS[1] and file_digest(SCOUT) == SCOUT_SHA, "B316 keep selection or B320 scout changed")
    scout = strict_json(SCOUT.read_bytes())
    frames = frame_sizes(BASIS)
    check(list(BASIS) == scout["b316"]["q"] and frames == scout["b316"]["frame_bytes"] and
          sum(frames.values()) == sizing["modeled_total_bytes"], "the sparse profile did not preserve the B316 basis and frames")
    _, query_index = root_charts(N)
    check(digest(query_index) == scout["sparse_native_query_index_map_sha256"] and
          Counter(query_index) == {i: 2 for i in range(SMALL)}, "X² fibers do not give two roots per independent query")
    check(row["decoding_root"] == SMALL_ROOT and pow(LARGE_ROOT, 2, T) == SMALL_ROOT and pow(LARGE_ROOT, N, T) == T-1,
          "small plaintext root or large extension differs")
    ambient = FieldSlots(N, T, LARGE_ROOT)
    margins = public_margins(row)
    margins["transparent_mixed"] = margins["mixed_0"]
    check(tuple(d["fixture"] for d in row["draws"]) == DRAW_ORDER, "wrong or missing B321 native draw")
    for name in frames:
        check(len({d[name]["sha256"] for d in row["draws"]}) == len(DRAW_ORDER), "duplicate tight ciphertext frame")
    decisions = []
    for index, draw in enumerate(row["draws"]):
        check(draw["zero_mask"] is (index == 0) and (draw["physical_slots"], draw["unique_queries"], draw["checked_slots"]) ==
              (N, SMALL, SMALL), "wrong physical word count or logical occupancy")
        check(all(draw[name]["bytes"] == byte_count and valid_hash(draw[name]["sha256"]) for name, byte_count in frames.items()),
              "incorrect native tight frame evidence")
        phase = inspect_draw(draw, ACTIVE, small, row["square_tag"])
        check(phase["wraps_even_odd"] == phase["off_coset_even_odd"] == [0, 0], "unexpected wrap in the frozen B321 record")
        contrast, square = (words(draw, key, ACTIVE) for key in ("contrast_t_phase", "square_t_phase"))
        projected_contrast, contrast_fiber_errors = check_fibers(contrast, row["margin_tag"], small, ambient, query_index)
        projected_square, square_fiber_errors = check_fibers(square, row["square_tag"], small, ambient, query_index)
        expected = margins[draw["fixture"]]
        targets = [m*m for m in expected]
        check(projected_contrast == expected and all(2*abs(m) < T for m in expected), "logical BGV contrast changed")
        check(projected_square == [centered(s, T) for s in targets] and digest(projected_square) == draw["field_square_digest"],
              "native logical field square differs")
        recovered = [roots[x % T]**2 if x % T in roots else -1 for x in projected_square]
        check(recovered == targets and digest(recovered) == draw["integer_square_digest"], "canonical integer release differs")
        check(all(draw[k]["nonfinite"] == draw[k]["outside_gate"] == draw[k]["wrong_rounded"] == draw[k]["max_complex_error"] == 0
                  for k in ("hidden", "scores", "contrast", "field_square", "integer_square")) and draw["qualified"] is True,
              "a frozen native logical accuracy gate failed")
        # Odd × odd enters the even square as Y*B(Y)^2, with Y=X².
        odd = contrast[1::2]
        odd_sq = product_exact(odd, odd, [0]*SMALL)
        odd_square_even = [-odd_sq[-1], *odd_sq[:-1]]
        even_sq = product_exact(contrast[::2], contrast[::2], [0]*SMALL)
        check(square[::2] == [a+b for a, b in zip(even_sq, odd_square_even, strict=True)], "even tensor missed its odd input contribution")
        decisions.append({**phase, "peak_unreduced_square": str(max(map(abs, square))),
                          "contrast_odd_signed_words": sum(x != 0 for x in odd),
                          "square_odd_signed_words": sum(x != 0 for x in square[1::2]),
                          "square_odd_words_nonzero_mod_t": sum(x % T != 0 for x in square[1::2]),
                          "odd_square_even_injection_words": sum(x != 0 for x in odd_square_even),
                          "odd_square_even_injection_nonzero_mod_t": sum(x % T != 0 for x in odd_square_even),
                          "full_root_field_disagreements_with_projection": {"contrast": contrast_fiber_errors, "square": square_fiber_errors},
                          "exact_checked_logical_slots": SMALL, "physical_phase_coefficients": N})
    check(row["qualified"] is True, "inconsistent B321 result")
    return {"schema": "mollu/b321-bgv-native-sparse-replay/v1", "source_revision": SOURCE,
            "native_sha256": RAW_SHA, "binary_sha256": BINARY_SHA, "b320_scout_sha256": SCOUT_SHA,
            "spec_sha256": row["spec_sha256"], "native_log_sha256": file_digest(LOG),
            "input_q": list(BASIS), "square_q": list(BASIS[:2]), "t": T, "decoding_root": SMALL_ROOT,
            "ambient_root_extension": LARGE_ROOT, "query_root_map_sha256": digest(query_index),
            "logical_slots": SMALL, "physical_ring_degree": N, "frame_bytes": frames,
            "total_frame_bytes": sum(frames.values()), "qualified": True, "draws": decisions}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(args.raw, args.binary), indent=2, allow_nan=False) + "\n"
    if args.verify:
        check(result == SUMMARY.read_text(), "B321 archive replay differs")
    else:
        print(result, end="")
