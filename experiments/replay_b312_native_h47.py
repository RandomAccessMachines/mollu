"""Replay the frozen B312 H47 native CI phase and all encoded outputs."""

import argparse
from fractions import Fraction as F
from gzip import decompress
from hashlib import sha256
import json
from math import floor, hypot, isfinite, prod, ulp
from pathlib import Path

from experiments.execution_provenance import strict_json
from experiments.replay_b242_fresh_client import check, digest as file_digest, valid_hash
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b303_ci_scale import scale_round
from experiments.replay_b304_dense_fresh_client import fixtures
from experiments.stories_b301_full_occupancy_bgv import ARCHIVE, BENCH, COHORTS, MODEL, N, ROOT, centered, digest, product_exact

STEM = "batch-312-native-h47"
SOURCE = "abfb97c36fa2ebdf6f6dbad56164f35dee98bb7d"
SPEC = ROOT / "research/batches/312-native-h47-spec.md"
SCOUT = BENCH / "batch-312-ci-precision-headroom-scout.json"
SCOUT_SHA = "cf8d1da20c3da7b18b6bc0f2980baa7a626c5bcdeb316c06ecff2c6075c34581"
Q = (288230376150876161, 557057, 709314416096919553, 17592185438209, 17592186028033)
ACTIVE = prod(Q[:3])
PREDECESSORS = ("hidden", "live_scores", "original_scores")


def profile(data, scout):
    check(file_digest(scout) == SCOUT_SHA, "public H47 screen digest changed")
    public = strict_json(scout.read_bytes())
    h47 = next(row for row in public["profiles"] if row["input_scale_log"] == 47)
    tag = data["frame_binding"]
    check(tuple(tag["q"]) == tuple(h47["q"]) == Q and tag["model_sha256"] == MODEL[1]
          and tag["centers"] == public["score_centers"] and tag["square_center"] == public["square_center"],
          "native realization differs from the frozen H47 selection")
    inp = F(2**47)
    hidden = scale_round(scale_round(inp**2) / Q[-1])
    score = scale_round(scale_round(hidden**2) / Q[-2])
    square = scale_round(score**2)
    actual = list(map(parse_hex, tag["scale_hex"]))
    check(actual == [inp, hidden, score, square] == [F(h47["ordered_scale_tags"][i]) for i in (0, 2, 4, 5)]
          and F(h47["physical_unrescaled_square_scale"]) == F(tag["unrescaled_square_scale"]) == score**2,
          "native scale tags differ from the exact schedule")
    check(data["frame_binding_sha256"] == digest(dict(sorted(tag.items()))), "actual frame binding differs")
    d = tag["centers"][0] - tag["centers"][1]
    offset = floor(F(1, 2) + d*score)
    center = floor(F(1, 2) + tag["square_center"]*score**2)
    check(data["contrast_restore_word"] == str(offset) and data["square_center_word"] == str(center),
          "physical center or contrast restoration rounding differs from the frozen rule")

    widths = [(q-1).bit_length() for q in Q]
    sizes = {"request": 32+64*2*N*sum(widths)//8, "original_reply": 32+10*5*N*sum(widths[:2])//8,
             "square_reply": 32+9*N*sum(widths[:3])//8}
    check(list(sizes.values()) == [h47["cost"][k] for k in ("request_bytes", "original_scores_bytes", "square_bytes")],
          "the tight codec has different packet geometry")
    return sizes, center


def witness(gate, refs):
    i, j = gate["worst_slot"], gate["worst_column"]
    check(type(i) is type(j) is int and 0 <= i < N and 0 <= j < len(refs[i]), "incorrect error witness coordinate")
    point = gate["worst_observed_complex"]
    expected = refs[i][j]
    check(len(point) == 2 and all(type(x) in (int, float) and isfinite(x) for x in point)
          and gate["worst_expected"] == expected, "malformed or incorrect worst witness")
    mag = hypot(float(point[0]) - expected, float(point[1]))
    check(abs(mag - gate["max_complex_error"]) <= 2*ulp(mag), "native complex error does not match its target")
    return i, point


def check_gate(gate, refs, bound, strict=False):
    peak = gate["max_complex_error"]
    counters = [gate[k] for k in ("nonfinite", "outside_gate", "wrong_rounded")]
    check(all(type(c) is int and 0 <= c <= len(refs)*len(refs[0]) for c in counters)
          and type(peak) in (int, float) and isfinite(peak) and peak >= 0, "malformed H47 accuracy receipt")
    outside = peak >= bound if strict else peak > bound
    check(outside == bool(gate["outside_gate"]), "native gate and peak disagree")
    if peak:
        witness(gate, refs)
    return not any(counters)


def round_away(x):
    num, den = x.numerator, x.denominator
    return (2*abs(num)+den)//(2*den) * (-1 if num < 0 else 1)


def decoded_slots(row, label, refs, bound, strict=False):
    gate = row[label]
    ok = check_gate(gate, [(x,) for x in refs], bound, strict)
    points = row["observed_" + label]
    check(len(points) == N, "stored decoded vectors are incomplete")
    errors, seen, nonfinite, outside, wrong = {}, {}, 0, 0, 0
    for i, (point, expected) in enumerate(zip(points, refs, strict=True)):
        if point is None:
            nonfinite += 1
            continue
        check(len(point) == 2 and all(type(x) in (int, float) and isfinite(x) for x in point), "nonfinite decoded vector entry")
        a, b = (F(float(x)) for x in point)
        seen[i] = a, b
        norm2 = (a-expected)**2+b**2
        errors[i] = norm2
        if strict:
            outside += norm2 >= F(bound)**2
        else:
            outside += norm2 > F(bound)**2
        wrong += round_away(a) != expected
    check((gate["nonfinite"], gate["outside_gate"], gate["wrong_rounded"]) == (nonfinite, outside, wrong),
          "native counts disagree with exact recorded binary64 values")
    biggest = max(errors, key=errors.get)
    i, point = witness(gate, [(x,) for x in refs])
    check(errors[i] == errors[biggest] and points[i] == point, "maximal native error is not in the recorded vector")
    return ok, seen, errors[biggest]


def read_phase(row, label, *, n=N, active=ACTIVE):
    data = row[label + "_centered_phase"]
    out = [int(x) for x in data]
    check(len(out) == n and all(type(word) is str and str(v) == word and abs(v) <= active//2
                               for word, v in zip(data, out, strict=True)), "centered CI phase is incomplete or noncanonical")
    return out


def square_ci(words):
    """Use the conjugation-fixed subring of the degree-2N negacyclic ring."""
    n = len(words)
    lifted = words + [0] + [-x for x in words[:0:-1]]
    result = product_exact(lifted, lifted, [0]*(2*n))
    check(result[n] == 0 and all(result[i] == -result[-i] for i in range(1, n)),
          "lifted integer square left the CI subring")
    return result[:n]


def phase_result(row, center):
    contrast, output = read_phase(row, "contrast"), read_phase(row, "square")
    ideal = square_ci(contrast)
    ideal[0] -= center
    check(output == [centered(x, ACTIVE) for x in ideal], "native phase is not the exact centered modular CI square")
    wraps = [divmod(w-v, ACTIVE) for w, v in zip(ideal, output, strict=True)]
    check(all(r == 0 for _, r in wraps), "nonintegral centered representative quotient")
    peak = max(map(abs, ideal))
    return {"peak_centered_contrast_coefficient": str(max(map(abs, contrast))),
            "peak_unreduced_centered_square_coefficient": str(peak),
            "radius_over_peak": str(F(ACTIVE//2, peak)),
            "wrap_coefficients": sum(w != 0 for w, _ in wraps), "coefficient_checks": len(ideal)}


def replay(path, scout, binary=None):
    stored = path.read_bytes()
    raw = decompress(stored) if path.suffix == ".gz" else stored
    data = strict_json(raw)
    check((data["schema"], data["status"], data["source_revision"]) ==
          ("mollu/b312-native-h47/v1", "complete", SOURCE), "wrong completed version")
    check(file_digest(SPEC) == data["spec_sha256"] and file_digest(ARCHIVE) == data["b301_sha256"] and
          data["fixture_sha256"] == COHORTS[1], "frozen spec or archived inputs changed")
    check(valid_hash(data["binary_sha256"]) and (binary is None or file_digest(binary) == data["binary_sha256"]), "wrong native binary")
    check((data["ring"], data["ring_degree"], data["slots"], data["ntt_order"], data["p"], data["evaluation_key_bytes"]) ==
          ("ConjugateInvariant", N, N, 4*N, [], 0), "H47 algebraic or exposure parameters differ")
    check(data["dropped_primes"] == list(reversed(Q[-2:])) and
          (data["gomaxprocs"], data["gogc"], data["gomemlimit"], data["original_gate"], data["strict_square_gate"]) ==
          (1, 100, "2200MiB", 0.25, 0.5), "H47 runtime, gate or actual drops changed")
    check(data["secret"] == {"Type": "Ternary", "P": 2/3} and
          data["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "disclosed samplers differ")
    sizes, center = profile(data, scout)
    inputs = fixtures()
    check((data["warmup_sha256"], data["mixed_sha256"]) == (inputs["calibration"][0], inputs["holdout"][0]),
          "paired fixture differs from the frozen original")
    populations = {"b303_synthetic_warmup": inputs["calibration"][1], "b301_mixed": inputs["holdout"][1]}
    check([(r["fixture"], r["draw"]) for r in data["draws"]] ==
          [(fixture, i) for fixture, count in (("b303_synthetic_warmup", 2), ("b301_mixed", 4)) for i in range(count)],
          "missing or reordered H47 draw")
    fingerprints = {field: set() for field in sizes}
    rows = []
    for row in data["draws"]:
        check(row["distinct_secret"] is True and row["query_count"] == N and row["projected_coefficients_checked"] == 10*5*2*N,
              "missing independent draw or Q1 projection checks")
        for name, size in sizes.items():
            packet = row[name]
            check(packet["bytes"] == size and valid_hash(packet["sha256"]) and packet["sha256"] not in fingerprints[name],
                  "invalid or duplicated actual tight frame")
            fingerprints[name].add(packet["sha256"])
        hidden, scores = zip(*populations[row["fixture"]], strict=True)
        d = [x[0]-x[1] for x in scores]
        s = [x*x for x in d]
        prior = [check_gate(row[k], ref, 0.25) for k, ref in zip(PREDECESSORS, (hidden, scores, scores), strict=True)]
        contrast_ok, contrast, contrast_peak = decoded_slots(row, "contrast", d, 0.25)
        square_ok, square, square_peak = decoded_slots(row, "square", s, 0.5, strict=True)
        perfect_errors, additional_errors = [], []
        for i in contrast.keys() & square.keys():
            a, b = contrast[i]
            x, y = a*a-b*b, 2*a*b
            z, w = square[i]
            perfect_errors.append((x-s[i])**2+y**2)
            additional_errors.append((z-x)**2+(w-y)**2)
        endpoints = (*PREDECESSORS, "contrast", "square")
        failure = next((name for name, ok in zip(endpoints, (*prior, contrast_ok, square_ok), strict=True) if not ok), "")
        check(row["qualified"] is (not failure) and row["first_failure"] ==
              ("projected_scores" if failure == "original_scores" else failure), "native gate disposition differs")
        rows.append({"fixture": row["fixture"], "draw": row["draw"], "first_failure": row["first_failure"],
                     "max_predecessor_errors": {k: row[k]["max_complex_error"] for k in PREDECESSORS},
                     "max_contrast_error": row["contrast"]["max_complex_error"], "max_square_error": row["square"]["max_complex_error"],
                     "max_contrast_error_norm_squared": str(contrast_peak), "max_square_error_norm_squared": str(square_peak),
                     "max_ideal_square_of_observed_contrast_error_norm_squared": str(max(perfect_errors)),
                     "max_additional_error_norm_squared": str(max(additional_errors)), "phase": phase_result(row, center)})
    passed = all(not row["first_failure"] for row in rows)
    check(data["qualified"] is passed, "batch qualification changed")
    return {"schema": "mollu/b312-native-h47-replay/v1", "qualified": passed, "source_revision": SOURCE,
            "native_json_sha256": sha256(raw).hexdigest(), "binary_sha256": data["binary_sha256"], "scout_sha256": SCOUT_SHA,
            "retained_phase_modulus": str(ACTIVE), "actual_frame_bytes": sizes, "actual_total_bytes": sum(sizes.values()), "draws": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCH / (STEM + "-raw.json.gz"))
    parser.add_argument("--scout", type=Path, default=SCOUT)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    summary = replay(args.raw, args.scout, args.binary)
    if args.verify:
        check(summary == strict_json((BENCH / (STEM + "-replay.json")).read_bytes()), "H47 native archive replay differs")
        print(f"B312 exact phase and all-slot replay agrees, sampled qualification={summary['qualified']}")
    else:
        print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
