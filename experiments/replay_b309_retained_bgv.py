"""Check B309's wide native phase, field square, recovery and wire receipt."""

import argparse
from fractions import Fraction
import json
from pathlib import Path

from experiments.replay_b242_fresh_client import check, digest as file_digest, load, valid_hash
from experiments.replay_b307_native_contrast import HIDDEN_TAG, SCORE_TAG, SQUARE_TAG, metadata, native_diff
from experiments.stories_b248_quadratic_prepared import first_prime, prime64
from experiments.stories_b301_full_occupancy_bgv import (
    BENCH, COHORTS, JOINT, MODEL, N, Q, ROOT, T, FieldSlots, centered, cohort_inputs, digest, pinned, product_exact,
)

STEM = "batch-309-retained-bgv-square"
SPEC = ROOT / "research/batches/309-retained-bgv-square-spec.md"
ARCHIVE = BENCH / (STEM + "-replay.json")
KEEP = 194723964682241
Q_WIDE = (Q[0], KEEP, Q[1], Q[2])
ACTIVE = Q[0]*KEEP


def frozen_prime():
    name = "batch-307-masked-score-square-raw.json"
    raw = pinned((name, "bf86009086918ff6b4c8552257241e20dbd682e18feb5f2d9bfea62027c1f66c"))
    before = [row["contrast_centered_t_phase"] for row in raw["draws"]]
    peak = max(abs(y) for x in before for y in product_exact(x, x, [0]*N))
    lower = (16*peak + Q[0])//Q[0]
    check(first_prime(lower, 4*N, 1, (1 << 48)-1) == KEEP and KEEP.bit_length() == 48
          and ACTIVE//2 >= 8*peak, "retained-prime choice no longer follows the frozen B307 margin rule")
    return peak, lower


def wire_sizes():
    widths = [(q-1).bit_length() for q in Q_WIDE]
    return (32 + 64*2*N*sum(widths)//8, 32 + 10*5*N*widths[0]//8,
            32 + 9*N*sum(widths[:2])//8)


def centered_words(row, label):
    raw = row[label + "_centered_t_phase"]
    words = [int(x) for x in raw]
    check(len(words) == N and all(isinstance(r, str) and str(x) == r and abs(x) <= ACTIVE//2
                               for r, x in zip(raw, words, strict=True)), "B309 wide centered chart differs")
    return words


def replay_draw(row, slots, margins, squares, roots, offset):
    check(row["raw_q0_coefficients_checked"] == 10*5*N and row["component_tensor_checks"] == 2*9*N
          and row["contrast_phase_identity_checks"] == N, "incomplete projection, tensor or restored-contrast checks")
    for label, level, degree, tag in (
        ("input", 3, 1, 1), ("hidden", 2, 2, HIDDEN_TAG), ("live_score", 1, 4, SCORE_TAG),
        ("projected_score", 0, 4, SCORE_TAG), ("contrast", 1, 4, SCORE_TAG), ("square", 1, 8, SQUARE_TAG),
    ):
        check(row[label + "_metadata"] == metadata(degree, tag) | {"level": level},
              "wrong active level, tensor degree, field tag or representation")
    check(row["center_offset_in_t_phase"] == offset and row["body_residues_over_retained_q"] ==
          [offset*pow(T, -1, q) % q for q in Q_WIDE[:2]], "incorrect public restoration in the two physical limbs")
    before, after = centered_words(row, "contrast"), centered_words(row, "square")
    square = product_exact(before, before, [0]*N)
    check([centered(x, ACTIVE) for x in square] == after, "native wide phase is not the centered integer square")
    wraps = [(x-y)//ACTIVE for x, y in zip(square, after, strict=True)]
    check(all(y+ACTIVE*w == x for x, y, w in zip(square, after, wraps, strict=True)), "non-integral wide square quotient")
    got_margin = slots.decode(before, SCORE_TAG)
    observed = slots.decode(after, SQUARE_TAG)
    ideal = slots.decode(square, SQUARE_TAG)
    check(ideal == [centered(x*x, T) for x in got_margin] and
          (ideal == observed) == all(w % T == 0 for w in wraps), "elided wrap effect disagrees with field recovery")
    got_integer = [roots[y % T]**2 if y % T in roots else -1 for y in observed]
    check((row["native_contrast_slots_sha256"], row["native_square_slots_sha256"], row["trusted_root_square_slots_sha256"])
          == (digest(got_margin), digest(observed), digest(got_integer)), "independent field decode or integer recovery differs")
    check(row["square_field_nonroot_slots"] == got_integer.count(-1), "canonical root lookup coverage differs")

    counts, witnesses = {}, {}
    for label, actual, expected, count_key, witness_key in (
        ("contrast", got_margin, margins, "wrong_contrast_slots", "first_contrast_failure"),
        ("field_square", observed, [centered(x, T) for x in squares], "wrong_square_field_slots", "first_square_field_failure"),
        ("trusted_integer_square", got_integer, squares, "wrong_trusted_root_squares", "first_trusted_root_failure"),
    ):
        count, witness = native_diff(actual, expected, margins, got_integer)
        check(row[count_key] == count and row[witness_key] == witness, "native failure witness differs")
        counts[label], witnesses[label] = count, witness
    prior = row["distinct_secret"] is True and all(
        not any(row[k][metric] for metric in ("max_complex_error", "nonfinite", "outside_gate", "wrong_rounded"))
        for k in ("prior_hidden", "prior_live_scores", "prior_projected_scores"))
    failure = next((label for label, bad in (("predecessor", not prior), ("restored_contrast", counts["contrast"]),
                   ("square_field", counts["field_square"]), ("trusted_root", counts["trusted_integer_square"])) if bad), "")
    check(row["first_failure"] == failure and row["qualified"] is (not failure), "native decision does not match observations")
    peak = max(map(abs, square))
    return {"draw": row["draw"], "exact_modular_phase_checks": N, "max_abs_input_phase": str(max(map(abs, before))),
            "max_abs_unreduced_square": str(peak), "centered_radius_over_peak": str(Fraction(ACTIVE//2, peak)),
            "integer_wrap_coefficients": sum(bool(w) for w in wraps), "off_coset_wrap_coefficients": sum(bool(w % T) for w in wraps),
            "wrong_slots": counts, "first_failed_slots": witnesses, "first_failure": failure}


def replay(path, binary=None):
    data, raw_hash = load(path)
    check(data["schema"] == "mollu/b309-retained-bgv-square/v1" and data["status"] == "complete"
          and valid_hash(data["source_revision"], 40) and valid_hash(data["binary_sha256"]), "invalid native status or source revision")
    if binary is not None:
        check(file_digest(binary) == data["binary_sha256"], "native binary changed")
    check(data["spec_sha256"] == file_digest(SPEC) and data["fixture_sha256"] == COHORTS[1]
          and data["model_sha256"] == MODEL[1], "B309 frozen source or model changed")
    check(data["q"] == list(Q_WIDE) and data["p"] == [] and data["t"] == T
          and data["ring_degree"] == N and data["ring"] == "Standard"
          and data["dropped_primes"] == [Q[2], Q[1]] and data["contrast_columns"] == [0, 1]
          and data["evaluation_key_bytes"] == 0 and data["plaintext_root_order"] == 2*N,
          "B309 basis, level-removal policy or input contract changed")
    check(data["secret"] == {"Type": "Ternary", "P": 2/3}
          and data["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}
          and (data["gomaxprocs"], data["gogc"], data["gomemlimit"]) == (1, "100", "2200MiB"), "changed sampling or worker settings")
    check(data["phase_scope"] == "trusted local diagnostic for fixed public fixtures"
          and valid_hash(data["original_reply_frame_header"]), "invalid diagnostic scope or original frame binding")
    root = data["decoding_root"]
    check(type(root) is int and 0 < root < T and pow(root, N, T) == T-1
          and ACTIVE % T != 0 and prime64(T), "invalid BGV slot generator or retained modulus in the plaintext field")

    before_peak, prime_lower = frozen_prime()
    sizes = wire_sizes()
    check([row["draw"] for row in data["draws"]] == list(range(4)), "wrong key draw budget")
    for field in ("request_sha256", "original_reply_sha256", "square_reply_sha256"):
        values = [row[field] for row in data["draws"]]
        check(all(valid_hash(v) for v in values) and len(set(values)) == 4, "missing or duplicated actual frame digest")
    check(all((row["request_bytes"], row["original_reply_bytes"], row["square_reply_bytes"]) == sizes
              and row["query_count"] == N for row in data["draws"]), "payload or query count differs from the original contract")

    joint = pinned(JOINT)
    inputs, refs, archived = cohort_inputs(pinned(MODEL)["model"], joint)
    check(archived == 1536 and data["quantized_digest"] == digest(inputs), "B309 input corpus differs")
    margins = [scores[0]-scores[1] for _, _, scores in refs]
    check(2*max(map(abs, margins)) < T, "fixed corpus violates root recovery aperture")
    squares = [x*x for x in margins]
    roots = {x*x%T: x for x in range((T+1)//2)}
    check(len(roots) == (T+1)//2 and all(roots[y % T]**2 == y for y in squares), "reference root aperture is ambiguous")
    offset = centered((joint["envelope"]["centers"][0]-joint["envelope"]["centers"][1])*SCORE_TAG, T)
    slots = FieldSlots(N, T, root)
    rows = [replay_draw(row, slots, margins, squares, roots, offset) for row in data["draws"]]
    passed = all(not row["first_failure"] for row in rows)
    check(data["qualified"] is passed, "native qualification disagrees")
    return {"schema": "mollu/b309-retained-bgv-replay/v1", "source_revision": data["source_revision"],
            "raw_sha256": raw_hash, "binary_sha256": data["binary_sha256"], "qualified": passed, "q": list(Q_WIDE),
            "retained_modulus": str(ACTIVE), "retained_centered_radius": str(ACTIVE//2),
            "b307_peak": str(before_peak), "prime_search_floor": prime_lower, "actual_frame_bytes": list(sizes),
            "actual_total_bytes": sum(sizes), "trials": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCH / (STEM + "-raw.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    summary = replay(args.raw, args.binary)
    if args.verify:
        expected, _ = load(ARCHIVE)
        check(summary == expected, "B309 archived replay differs")
        print(f"B309 wide phase and field replay agrees, sampled square qualified={summary['qualified']}")
    else:
        print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
