"""Reconstruct the B307 frozen masked score-square experiment from diagnostic phases."""

import argparse
import json
from math import gcd
from pathlib import Path

from experiments.replay_b242_fresh_client import check, digest as file_digest, load, valid_hash
from experiments.replay_b302_dense_native import phase_drop
from experiments.stories_b301_full_occupancy_bgv import (
    BENCH, COHORTS, JOINT, MODEL, N, Q, ROOT, T, FieldSlots, centered, cohort_inputs, digest, pinned, product_exact,
)

STEM = "batch-307-masked-score-square"
SPEC = ROOT / "research/batches/307-masked-score-square-spec.md"
ARCHIVE = BENCH / (STEM + "-replay.json")
Q0 = Q[0]
HIDDEN_TAG = pow(Q[2], -1, T)
SCORE_TAG = HIDDEN_TAG**2 * pow(Q[1], -1, T) % T
SQUARE_TAG = SCORE_TAG**2 % T


def metadata(degree, scale):
    return {"level": 0, "degree": degree, "slots": N, "scale_mod_t": scale, "scale_modulus": T,
            "is_batched": True, "is_ntt": True, "is_montgomery": False, "is_bit_reversed": False}


def native_diff(actual, expected, margins, recovered):
    failing = [i for i, (a, b) in enumerate(zip(actual, expected, strict=True)) if a != b]
    if not failing:
        return 0, None
    i = failing[0]
    return len(failing), {"slot": i, "margin": margins[i], "expected": expected[i], "observed": actual[i],
                          "canonical_integer_square": recovered[i]}


def convolution_word(poly, index):
    # This selected signed sum checks the first witness without Kronecker substitution.
    return sum((1 if i <= index else -1) * x * poly[(index - i) % N] for i, x in enumerate(poly))


def replay_draw(row, slots, roots, margins, squares, offset):
    check(row["component_tensor_checks"] == 9*N and row["contrast_phase_identity_checks"] == N,
          "native component or center-restoration ledger is incomplete")
    check(row["contrast_metadata"] == metadata(4, SCORE_TAG) and row["square_metadata"] == metadata(8, SQUARE_TAG),
          "wrong level, representation or BGV scale tag")
    check(row["center_delta"] == -17648 and row["center_offset_in_t_phase"] == offset
          and row["added_body_residue_mod_q0"] == offset * pow(T, -1, Q0) % Q0,
          "the public bias correction does not use the actual field scale")

    before = row["contrast_centered_t_phase"]
    after = row["square_centered_t_phase"]
    for words in (before, after):
        check(len(words) == N and all(type(x) is int and abs(x) <= Q0//2 for x in words),
              "phase words are outside the canonical integer interval")
    product = product_exact(before, before, [0]*N)
    check(after == [centered(x, Q0) for x in product], "native phase differs from the exact modular product")
    wrap = [(x-y)//Q0 for x, y in zip(product, after, strict=True)]
    check(all(y+Q0*k == x for x, y, k in zip(product, after, wrap, strict=True)), "a wrap quotient is not integral")
    nonzero = [i for i, x in enumerate(wrap) if x]
    off_coset = [i for i, x in enumerate(wrap) if x % T]

    got_margin = slots.decode(before, SCORE_TAG)
    got_field = slots.decode(after, SQUARE_TAG)
    ideal_field = slots.decode(product, SQUARE_TAG)
    check(ideal_field == [centered(x*x, T) for x in got_margin], "unwrapped product disagrees with the incoming field contrast")
    effect = slots.decode([-Q0*k for k in wrap], SQUARE_TAG)
    check(got_field == [centered(x+y, T) for x, y in zip(ideal_field, effect, strict=True)]
          and (ideal_field == got_field) == (not off_coset), "field discrepancy disagrees with the exact wrap vector")
    missing = row["missing_root_sentinel"]
    check(missing == -1, "unexpected failure sentinel in trusted decoder")
    recovered = [roots[x % T]**2 if x % T in roots else missing for x in got_field]
    check((row["native_contrast_slots_sha256"], row["native_square_slots_sha256"], row["trusted_root_square_slots_sha256"])
          == (digest(got_margin), digest(got_field), digest(recovered)), "standalone decoder disagrees with native or trusted slots")

    absent = sum(x == missing for x in recovered)
    check(row["square_field_nonroot_slots"] == absent, "incorrect count of residues outside the root table")
    counts, witnesses = {}, {}
    for label, actual, expected, count_key, witness_key in (
        ("contrast", got_margin, margins, "wrong_contrast_slots", "first_contrast_failure"),
        ("field_square", got_field, [centered(y, T) for y in squares], "wrong_square_field_slots", "first_square_field_failure"),
        ("trusted_integer_square", recovered, squares, "wrong_trusted_root_squares", "first_trusted_root_failure"),
    ):
        count, witness = native_diff(actual, expected, margins, recovered)
        check(row[count_key] == count and row[witness_key] == witness, "incorrect native failure count or witness")
        counts[label], witnesses[label] = count, witness

    prior = row["distinct_secret"] is True and not row["wrong_delivered_scores"]
    for stage in ("prior_hidden", "prior_scores"):
        note = row[stage]
        prior = prior and not any(note[k] for k in ("max_complex_error", "nonfinite", "outside_gate", "wrong_rounded"))
    first, final = row["prior_first_drop"], row["prior_final_drop"]
    if first["wraps"] == final["wraps"] == 0:
        check(phase_drop(first, 2, 2, 1) == HIDDEN_TAG and
              phase_drop(final, 1, 4, HIDDEN_TAG**2 % T) == SCORE_TAG, "inherited predecessor phase shape changed")
    else:
        prior = False
    failure = next((label for label, bad in (("predecessor", not prior), ("restored_contrast", counts["contrast"]),
                   ("square_field", counts["field_square"]), ("trusted_root", counts["trusted_integer_square"])) if bad), "")
    check(row["prior_qualified"] is prior and row["qualified"] is (not failure)
          and row["first_failure"] == failure, "the sampled branch decision disagrees with the evidence")

    witness = None
    indices = off_coset or nonzero
    if indices:
        i = indices[0]
        check(convolution_word(before, i) == product[i], "direct negacyclic dot product disagrees on the first wrap")
        witness = {"coefficient": i, "unwrapped_square": str(product[i]), "centered_square": after[i],
                   "wrap_quotient": str(wrap[i]), "wrap_quotient_mod_t": wrap[i] % T,
                   "field_error_coefficient_before_scale_inverse": centered(-Q0*wrap[i], T)}
    return {"draw": row["draw"], "max_abs_input_phase": max(map(abs, before)),
            "max_abs_unreduced_square": str(max(map(abs, product))), "max_abs_centered_square": max(map(abs, after)),
            "max_abs_wrap_quotient": str(max(map(abs, wrap))), "integer_wrap_coefficients": len(nonzero),
            "off_coset_wrap_coefficients": len(off_coset), "first_wrap_witness": witness,
            "exact_modular_phase_checks": N, "wrong_slots": counts, "first_failed_slots": witnesses,
            "nonroot_square_residues": absent, "first_failure": failure}


def replay(path, binary=None):
    data, artifact = load(path)
    check(data["schema"] == "mollu/b307-native-score-contrast/v1" and data["status"] == "complete"
          and valid_hash(data["source_revision"], 40) and valid_hash(data["binary_sha256"]), "invalid native source or completion")
    if binary is not None:
        check(file_digest(binary) == data["binary_sha256"], "B307 native binary changed")
    check(data["spec_sha256"] == file_digest(SPEC) and data["model_sha256"] == MODEL[1]
          and data["fixture_sha256"] == COHORTS[1], "frozen specification or corpus changed")
    check(data["q"] == list(Q) and data["p"] == [] and data["t"] == T and data["comparison"] == [0, 1]
          and data["ring"] == "Standard" and data["ring_degree"] == N and data["input_scale_mod_t"] == 1
          and data["evaluation_key_bytes"] == 0 and data["plaintext_root_order"] == 2*N, "native parameter shape changed")
    check(data["secret"] == {"Type": "Ternary", "P": 2/3}
          and data["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}
          and (data["gomaxprocs"], data["gogc"], data["gomemlimit"]) == (1, "100", "2200MiB"),
          "frozen sampler or worker settings changed")
    check(data["phase_scope"] == "trusted local diagnostic for fixed public fixtures", "missing trusted phase-artifact scope")
    root = data["decoding_root"]
    check(type(root) is int and 0 < root < T and pow(root, N, T) == T-1
          and pow(root, 2*N, T) == 1 and gcd(Q0, T) == 1, "invalid signed ring root or modulus coprimality")

    joint = pinned(JOINT)
    inputs, refs, archived = cohort_inputs(pinned(MODEL)["model"], joint)
    check(archived == 1536 and data["quantized_digest"] == digest(inputs), "native inputs differ from the fixed corpus")
    margins = [score[0]-score[1] for _, _, score in refs]
    check(2*max(map(abs, margins)) < T, "canonical square-root magnitude domain fails on the declared fixture")
    squares = [v*v for v in margins]
    offset = centered((joint["envelope"]["centers"][0]-joint["envelope"]["centers"][1])*SCORE_TAG, T)
    roots = {v*v%T: v for v in range((T+1)//2)}
    check(len(roots) == (T+1)//2 and all(roots[y % T]**2 == y for y in squares), "canonical trusted reference root is ambiguous")
    slots = FieldSlots(N, T, root)
    check([row["draw"] for row in data["draws"]] == list(range(4)), "native sample budget differs")
    for field in ("request_sha256", "reply_sha256"):
        values = [row[field] for row in data["draws"]]
        check(all(valid_hash(v) for v in values) and len(set(values)) == 4, "missing or reused native packet identity")
    check(all((row["query_count"], row["request_bytes"], row["reply_bytes"]) == (N, 6553632, 1280032)
              for row in data["draws"]), "wire scope or workload size differs")

    trials = [replay_draw(row, slots, roots, margins, squares, offset) for row in data["draws"]]
    passed = all(not row["first_failure"] for row in trials)
    check(data["qualified"] is passed, "batch qualification does not match all four draws")
    return {"schema": "mollu/b307-native-score-square-replay/v1", "source_revision": data["source_revision"],
            "raw_sha256": artifact, "binary_sha256": data["binary_sha256"], "qualified": passed,
            "t_scaled_bias_offset": offset, "source_tag": SCORE_TAG, "squared_tag": SQUARE_TAG, "trials": trials}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCH / (STEM + "-raw.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    summary = replay(args.raw, args.binary)
    if args.verify:
        archived, _ = load(ARCHIVE)
        check(summary == archived, "B307 archived replay differs")
        print(f"B307 exact phase and field replay agrees, sampled square qualified={summary['qualified']}")
    else:
        print(json.dumps(summary, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
