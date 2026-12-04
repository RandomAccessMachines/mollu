"""Replay B310's native CI square qualification without reconstructing ciphertexts."""

import argparse
from fractions import Fraction
from gzip import decompress
from hashlib import sha256
import json
from math import hypot, isfinite, prod, sqrt, ulp
from pathlib import Path

from experiments.execution_provenance import strict_json
from experiments.replay_b242_fresh_client import check, digest as file_digest, valid_hash
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b303_ci_scale import scale_round
from experiments.replay_b304_dense_fresh_client import fixtures
from experiments.stories_b301_full_occupancy_bgv import ARCHIVE, BENCH, COHORTS, MODEL, N, ROOT, digest, pinned, point_layer
from experiments.stories_b248_quadratic_prepared import prime64

STEM = "batch-310-retuned-ci-square"
SPEC = ROOT / "research/batches/310-retuned-ci-square-spec.md"
SUMMARY = BENCH / (STEM + "-replay.json")
SOURCE = "d3711011a0758406fa2f4b9889a54781d312a0a7"
Q0 = 288230376150876161
LAST = (17592185438209, 17592186028033)
ROSTER = (2251799813554177, 4503599627124737, 9007199254429697, 18014398508400641)
ORDER = 4*N
DOMAINS = ("mollu/b310/square-a/v1", "mollu/b310/square-b/v1")


def public_panel(domain, model):
    features, total = [], 0
    first, second = model["first"], model["second"]
    for i in range(N):
        seed = sha256(domain.encode() + i.to_bytes(8, "little")).digest()[:16]
        row = [(word >> shift) & 3 for word in seed for shift in (0, 2, 4, 6)]
        features.append(row)
        h = point_layer(row, first, "edge", first["centers"], True)
        score = point_layer(h, second, "square", [0]*10, False)
        total += (score[0] - score[1])**2
    return digest(features), total


def public_screen(rows):
    selected, results = None, []
    for q, row in zip(ROSTER, rows, strict=True):
        expected = (Q0, q, *LAST)
        width_ceiling = 1 << q.bit_length()
        check(tuple(row["q"]) == expected and all(p % ORDER == 1 and prime64(p) for p in expected)
              and len(set(expected)) == 4, "CI roster prime or root constraint changed")
        check(not any(prime64(p) for p in range(q + ORDER, width_ceiling, ORDER)), "square prime is not widest in its row")
        scales = [Fraction(2**44)]
        for divisor in reversed(expected[1:]):
            scales.append(scale_round(scale_round(scales[-1]**2) / divisor))
        check(list(map(parse_hex, row["scales_hex"])) == scales, "realized scales differ from the exact 128-bit cascade")
        peaks = []
        check(len(row["public_phase_extrema"]) == len(DOMAINS), "both public screens are required")
        for note in row["public_phase_extrema"]:
            lower, upper = note["minimum"], note["maximum"]
            check(type(lower) is type(upper) is int and lower <= upper and
                  2 * max(abs(lower), abs(upper)) < prod(expected) and note["coordinates"] == 11*N,
                  "invalid recorded full-Q clear extrema")
            for k in ("min_column_coefficient", "max_column_coefficient"):
                column, index = note[k]
                check(0 <= column <= 10 and 0 <= index < N, "clear phase witness is outside the eleven columns")
            peaks.append(max(abs(lower), abs(upper)))
        admitted = all(8*p <= 3*Q0 for p in peaks)
        check(row["admitted"] is admitted, "wrong recorded public headroom decision")
        if admitted and selected is None:
            selected = row
        results.append({"square_prime": q, "sampled_clear_peaks": peaks, "passed": admitted})
    check(selected is not None, "no admitted public profile")
    return selected, results


def magnitude_sq(re, im, target):
    return (Fraction(re)-target)**2 + Fraction(im)**2


def rounded(x):
    """Math.Round on finite binary64 with ties away from zero."""
    num, den = x.as_integer_ratio()
    return ((2*abs(num) + den)//(2*den)) * (-1 if num < 0 else 1)


def witness(gate, refs):
    i, j = gate["worst_slot"], gate["worst_column"]
    check(type(i) is type(j) is int and 0 <= i < N and 0 <= j < len(refs[i]), "recorded error witness out of bounds")
    a, b = gate["worst_observed_complex"]
    target = refs[i][j]
    mag = hypot(float(a) - target, float(b))
    check(gate["worst_expected"] == target and abs(mag - gate["max_complex_error"]) <= 2 * ulp(mag),
          "recorded complex witness disagrees with the classifier reference")
    return i, (a, b)


def predecessor(gate, refs):
    counts = [gate[k] for k in ("nonfinite", "outside_gate", "wrong_rounded")]
    peak = gate["max_complex_error"]
    check(type(peak) in (int, float) and isfinite(peak) and 0 <= peak and
          all(type(c) is int and 0 <= c <= N*len(refs[0]) for c in counts), "invalid predecessor gate evidence")
    check(bool(gate["outside_gate"]) == (peak > 0.25), "predecessor outside count contradicts its maximum")
    if peak:
        witness(gate, refs)
    return not any(counts) and peak <= 0.25


def square_results(draw, targets):
    pts = draw["square_observations"]
    check(len(pts) == N, "missing native square observations")
    errors, wrong, missing, imaginary = {}, 0, 0, 0
    for i, (point, target) in enumerate(zip(pts, targets, strict=True)):
        if point is None:
            missing += 1
            continue
        check(isinstance(point, list) and len(point) == 2
              and all(type(x) in (int, float) and isfinite(x) for x in point), "invalid finite square observation")
        a, b = map(float, point)
        errors[i] = magnitude_sq(a, b, target)
        imaginary = max(imaginary, abs(b))
        wrong += rounded(a) != target
    gate = draw["square"]
    outside = sum(value >= Fraction(1, 4) for value in errors.values())
    check((gate["nonfinite"], gate["outside_gate"], gate["wrong_rounded"]) == (missing, outside, wrong),
          "native square counters disagree with exact per-slot replay")
    peak_slot = max(errors, key=errors.get)
    recorded_slot, recorded_point = witness(gate, [(x,) for x in targets])
    check(errors[peak_slot] == errors[recorded_slot] and pts[recorded_slot] == list(recorded_point),
          "native square peak does not index the stored largest error")
    return {"outside_gate": outside, "wrong_rounded": wrong, "nonfinite": missing,
            "max_complex_error": gate["max_complex_error"], "min_complex_error_summary": sqrt(min(errors.values())),
            "exact_max_magnitude_squared": str(errors[peak_slot]), "max_imaginary_magnitude": imaginary,
            "peak_slot": peak_slot, "peak_expected_square": targets[peak_slot], "peak_actual_complex": pts[peak_slot]}


def replay(path, binary=None):
    stored = path.read_bytes()
    raw = decompress(stored) if path.suffix == ".gz" else stored
    data = strict_json(raw)
    check((data["schema"], data["status"], data["source_revision"]) ==
          ("mollu/b310-retuned-ci-square/v1", "complete", SOURCE), "B310 frozen source or completion differs")
    check(data["spec_sha256"] == file_digest(SPEC) and data["b301_sha256"] == file_digest(ARCHIVE)
          and data["model_sha256"] == MODEL[1] and data["fixture_sha256"] == COHORTS[1], "frozen spec or model changed")
    check(valid_hash(data["binary_sha256"]) and (binary is None or file_digest(binary) == data["binary_sha256"]), "wrong native binary")
    check((data["ring"], data["ring_degree"], data["slots"], data["ntt_order"], data["p"], data["evaluation_key_bytes"])
          == ("ConjugateInvariant", N, N, ORDER, [], 0), "native layout or key exposure changed")
    check((data["gomaxprocs"], data["gogc"], data["gomemlimit"], data["original_gate"], data["strict_square_gate"])
          == (1, 100, "2200MiB", 0.25, 0.5), "B310 frozen runtime or accuracy gate changed")
    check(data["secret"] == {"Type": "Ternary", "P": 2/3}
          and data["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "native distributions changed")

    model = pinned(MODEL)["model"]
    b305 = pinned(("batch-305-ci-recenter-raw.json", "c3a3cbdb13e40f4665b15340ac189459c9d08d3badf2b02f7eff370dc1f13494"))
    centers = b305["profiles"]["recentered"]["centers"]
    panels = [public_panel(domain, model) for domain in DOMAINS]
    hashes, totals = zip(*panels, strict=True)
    center = (sum(totals)+N)//(2*N)
    check(data["centers"] == centers and data["square_center"] == center and data["public_domains"] == list(DOMAINS)
          and data["public_hashes"] == list(hashes), "public calibration or exact rounded square center differs")
    selected, screen = public_screen(data["screen"])
    q_square = selected["q"][1]
    contract = {"centers": centers, "model_sha256": MODEL[1], "q": selected["q"],
                "scales_hex": selected["scales_hex"], "square_center": center}
    check(data["selected_square_prime"] == q_square and data["frame_binding"] == contract
          and data["frame_binding_sha256"] == digest(dict(sorted(contract.items()))), "selected physical frame binding differs")
    widths = [(q-1).bit_length() for q in selected["q"]]
    sizes = {"request": 32+64*2*N*sum(widths)//8, "original_reply": 32+10*5*N*widths[0]//8,
             "square_reply": 32+9*N*widths[0]//8}

    profiles = fixtures()
    check((data["mixed_sha256"], data["warmup_sha256"]) == (profiles["holdout"][0], profiles["calibration"][0])
          and len(set((*hashes, data["mixed_sha256"], data["warmup_sha256"]))) == 4, "encrypted fixtures differ or overlap the public screen")
    reference = {"b303_synthetic_warmup": profiles["calibration"][1], "b301_mixed": profiles["holdout"][1]}
    check([(row["fixture"], row["draw"]) for row in data["draws"]] ==
          [(name, draw) for name, count in (("b303_synthetic_warmup", 2), ("b301_mixed", 4)) for draw in range(count)],
          "incomplete frozen native draw schedule")
    fingerprints = {field: set() for field in sizes}
    results = []
    for draw in data["draws"]:
        check(draw["query_count"] == N and draw["distinct_secret"] is True, "wrong client size or repeated key")
        for k, size in sizes.items():
            packet = draw[k]
            check(packet["bytes"] == size and valid_hash(packet["sha256"]) and packet["sha256"] not in fingerprints[k],
                  "incorrect or repeated physical frame")
            fingerprints[k].add(packet["sha256"])
        hidden, scores = zip(*reference[draw["fixture"]], strict=True)
        contrasts = [(v[0]-v[1],) for v in scores]
        clear_squares = [d[0]**2 for d in contrasts]
        prior = [predecessor(draw[name], ref) for name, ref in
                 (("hidden", hidden), ("original_scores", scores), ("contrast", contrasts))]
        square = square_results(draw, clear_squares)
        passed = all(prior) and not any(square[k] for k in ("wrong_rounded", "nonfinite", "outside_gate"))
        check(draw["qualified"] is passed, "native numerical verdict disagrees")
        results.append({"fixture": draw["fixture"], "draw": draw["draw"], "qualified": passed,
                        "predecessor_pass": prior, "predecessor_max_complex_errors":
                            [draw[k]["max_complex_error"] for k in ("hidden", "original_scores", "contrast")],
                        "max_margin": max(abs(d[0]) for d in contrasts), "square": square})
    accepted = all(x["qualified"] for x in results)
    check(data["qualified"] is accepted, "overall qualification verdict disagrees")
    return {"schema": "mollu/b310-retuned-ci-replay/v1", "source_revision": SOURCE, "native_json_sha256": sha256(raw).hexdigest(),
            "binary_sha256": data["binary_sha256"], "qualified": accepted, "public_screen": screen,
            "realized_frame_binding": contract, "public_square_sums": list(totals),
            "physical_frame_bytes": sizes, "physical_total_bytes": sum(sizes.values()), "draws": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCH / (STEM + "-raw.json.gz"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    summary = replay(args.raw, args.binary)
    if args.verify:
        check(summary == strict_json(SUMMARY.read_bytes()), "B310 archived replay differs")
        print(f"B310 complete native square-slot replay agrees, qualified={summary['qualified']}")
    else:
        print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
