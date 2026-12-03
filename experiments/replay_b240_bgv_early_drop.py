"""Verify the exact BGV early-drop observations and the held-out choice."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import isfinite, prod
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "benchmarks"
STEM = "batch-240-bgv-early-drop"
N, T, SLOTS, CLASSES = 4096, 147457, 512, 10
INCUMBENT = "bgv-n4096-106-drop"
PROFILES = {
    INCUMBENT: ([9007199254429697, 9007199254364161], [0, 1]),
    "A": ([576460752303439873, 4398046150657], [1, 0]),
    "B": ([1125899906826241, 33538049, 33292289], [1, 1]),
    "C": ([562949952847873, 8404993, 536903681], [1, 1]),
}
GO_INPUTS = (
    "two_stage_b240_early_drop_test.go", "two_stage_b237_bgv_packed_phase_test.go",
    "two_stage_packed_reply_test.go", "two_stage_columns_test.go", "two_stage_column_codec_test.go",
    "two_stage_transport_test.go", "two_stage_half_ring_test.go", "two_stage_digits_test.go", "go.mod", "go.sum",
)


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def reject_nonfinite(word):
    raise ValueError(f"nonfinite receipt token {word}")


def load(path):
    raw = path.read_bytes()
    obj = json.loads(raw, parse_constant=reject_nonfinite)
    return obj, sha256(raw).hexdigest()


def hash_string(word, size=64):
    return isinstance(word, str) and len(word) == size and all(c in "0123456789abcdef" for c in word)


def score_gate(data):
    err, incorrect = data["max_absolute_error"], data["wrong_rounded_scores"]
    check(type(data["finite"]) is bool and type(err) in (int, float) and
          isfinite(err) and err >= 0 and type(incorrect) is int and 0 <= incorrect <= SLOTS * CLASSES and
          data["max_paired_complex_error"] == 0, "invalid score observation")
    passed = data["finite"] and err == 0 and incorrect == 0
    check(data["passed"] is passed, "score gate inconsistent with its data")
    return passed


def centered(value, q):
    return (value + q//2) % q - q//2


def native_stage(data, q, level, degree, drop, scale):
    lower = q[level] if drop else 1
    after = level - drop
    output_scale = scale * pow(lower, -1, T) % T
    check((data["degree"], data["pre_level"], data["post_level"], data["dropped_prime"],
           data["predrop_scale_mod_t"], data["postdrop_scale_mod_t"]) ==
          (degree, level, after, lower if drop else 0, scale, output_scale), "drop metadata mismatch")
    pre_q, post_q = prod(q[:level+1]), prod(q[:after+1])
    rho_bound = ((lower-1)//2) * sum(N**j for j in range(degree + 1))
    check((int(data["input_modulus"]), int(data["output_modulus"]), int(data["component_remainder_phase_bound"])) ==
          (pre_q, post_q, rho_bound) and 2*rho_bound < pre_q, "incorrect remainder-phase capacity")
    check(data["phase_coordinate_checks"] == CLASSES * N and data["component_quotient_checks"] ==
          drop * CLASSES * N * (degree+1) * (after+1), "incomplete native phase audit")
    check(0 <= data["drop_nonzero_wrap_mod_t"] <= data["drop_wraps"] <= drop * CLASSES * N and
          all(0 <= data[f"{prefix}_off_coset_nonzero_mod_t"] <= CLASSES * (N-SLOTS)
              for prefix in ("predrop", "postdrop")), "invalid drop error counts")
    check(0 <= int(data["max_abs_predrop_t_phase"]) <= pre_q//2 and
          0 <= int(data["max_abs_postdrop_t_phase"]) <= post_q//2, "phase not centered")
    return output_scale


def witness(data, q, drop):
    row, k = data["selected_class"], data["small_ring_coefficient"]
    check(0 <= row < CLASSES and 0 <= k < SLOTS, "invalid selected witness coordinate")
    first = row // 8 * 8
    at = 8*k + row-first
    terms = data["actual_original_phase_terms"]
    check([t["class"] for t in terms] == list(range(first, min(first+8, CLASSES))), "missing witness terms")
    total, own = 0, None
    for term in terms:
        coord = at - (term["class"]-first)
        check((term["coordinate"], term["negacyclic_sign"]) ==
              (coord % N, -1 if coord < 0 else 1), "wrong negacyclic branch")
        before, rho, u = map(int, (term["pre_t_phase"], term["dropped_component_phase"],
                                   term["unwrapped_drop_quotient"]))
        check(before - T*rho == drop*u and centered(u, q) == term["post_t_phase"],
              "wrong exact drop witness")
        total += term["negacyclic_sign"] * term["post_t_phase"]
        if term["class"] == row:
            own = term["post_t_phase"]
    packed = centered(total, q)
    check((data["unwrapped_sum"], data["actual_centered_packed_t_phase"], data["packing_wrap_quotient"]) ==
          (total, packed, (total-packed)//q), "wrong exact packing witness")
    check((data["original_residue"], data["off_coset_delta_mod_t"], data["packing_wrap_delta_mod_t"],
           data["actual_packed_residue"]) == (own%T, (total-own)%T, (packed-total)%T, packed%T) and
          packed%T != own%T, "wrong field residue attribution")


def validate_row(row, names, std_wire):
    q, drops = PROFILES[row["name"]]
    widths = [(x-1).bit_length() for x in q]
    check((row["q"], row["p"], row["actual_wire_bits"], row["hidden_and_final_drops"], row["evaluation_key_bytes"]) ==
          (q, [], widths, drops, 0), "wrong native prime, digit or key inventory")
    check(row["secret"] == {"Type": "Ternary", "P": 2/3} and
          row["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "wrong secret or error sampler")
    check(tuple(s["batch"] for s in row["cohorts"]) == names, "cohort set or order changed")
    request, ordinary, packed = 32+65536*sum(widths), 32+25600*widths[0], 32+5120*widths[0]
    maximum = len(q)-1
    distinct_requests = set()
    for data in row["cohorts"]:
        check(data["stage"] == "complete", "missing executed native stage")
        candidate = data["packed_width8"]
        check((data["request_bytes"], data["ordinary_reply_bytes"], candidate["serialized_reply_bytes"],
               data["packed_transaction_bytes"]) == (request, ordinary, packed, request+packed), "wire mismatch")
        check(hash_string(data["request_sha256"]) and hash_string(data["ordinary_reply_sha256"]), "missing pairing")
        distinct_requests.add(data["request_sha256"])
        hidden_scale = native_stage(data["hidden_phase"], q, maximum, 2, drops[0], 1)
        native_stage(data["final_phase"], q, maximum-drops[0], 4, drops[1], hidden_scale**2 % T)
        for tag in ("hidden_before_ordinary_drop_exact", "hidden_exact"):
            check(type(data[tag]) is bool, "missing hidden-state gate")
        score_gate(data["output_before_ordinary_drop"])
        original = score_gate(data["ordinary_scores"])
        admitted = score_gate(candidate["observed_packed_scores"])
        score_gate(candidate["unwrapped_sum_scores"])
        score_gate(candidate["original_plus_observed_wrap_scores"])
        check((candidate["width"], candidate["reply_objects"], candidate["complete_packed_phase_checks"],
               candidate["selected_coefficient_checks"]) == (8, 2, 2*N, CLASSES*SLOTS) and
              candidate["retained_degree_four_one_limb"] is True and candidate["width8_bit_exact_B236_match"] is True,
              "incomplete or incompatible width-eight path")
        wrong = candidate["wrong_selected_coefficients"]
        extra, wrap = candidate["selected_only_off_coset_residue"], candidate["selected_only_wrap_residue"]
        both, cancel = candidate["selected_both_residue_terms"], candidate["selected_nonzero_terms_cancel"]
        check(0 <= cancel <= both and 0 <= wrong == extra + wrap + both - cancel <= CLASSES*SLOTS and
              candidate["selected_nonzero_off_coset_residues"] == extra + both and
              candidate["selected_nonzero_wrap_residues"] == wrap + both <= candidate["selected_packing_wraps"] <= CLASSES*SLOTS,
              "inconsistent selected wrap and field counts")
        proof = candidate["first_wrong_selected_coefficient"]
        check((proof is None) == (wrong == 0), "wrong selected residue witness presence")
        if proof is not None:
            witness(proof, q[0], q[1] if drops[1] else 1)
        check(data["accepted_by_all_gates"] is (data["hidden_exact"] and original and admitted and request+packed<std_wire),
              "incorrect admission decision")
    check(len(distinct_requests) == len(names), "request reuse")
    return distinct_requests


def bind(data, mode, std_wire, binary):
    check((data["schema"], data["mode"], data["status"], data["timing_class"], data["n"], data["t"], data["slots"],
           data["gomaxprocs"], data["gogc"], data["standard_ckks_complete_wire_bytes"]) ==
          ("mollu/batch-240/bgv-early-drop/v1", mode, "complete", "accuracy_only", N, T, SLOTS, 1, "100", std_wire),
          "unbound or incomplete native run")
    check(hash_string(data["source_revision"], 40) and hash_string(data["binary_sha256"]), "missing source linkage")
    if binary is not None:
        check(data["binary_sha256"] == sha256(binary.read_bytes()).hexdigest(), "unmatched executable")
    for name in GO_INPUTS:
        local = (ROOT / "experiments/quantized" / name).read_bytes()
        check(data["source_sha256"][name] == sha256(local).hexdigest(), f"stale native source {name}")
    for field, file in (("model_sha256", "batch-046-learned-two-stage-model.json"),
                        ("fixture_sha256", "batch-047-columns-fixture.json")):
        check(data[field] == sha256((BASE / file).read_bytes()).hexdigest(), "unmatched fixtures")


def limits(rows):
    cohorts = [s for r in rows for s in r["cohorts"]]
    return {"cohorts": len(cohorts), "scores_per_release_arm": len(cohorts)*SLOTS*CLASSES,
            "accepted_cohorts": sum(s["accepted_by_all_gates"] for s in cohorts),
            "hidden_exact_cohorts": sum(s["hidden_exact"] for s in cohorts),
            "original_exact_cohorts": sum(s["ordinary_scores"]["passed"] for s in cohorts),
            "packed_exact_cohorts": sum(s["packed_width8"]["observed_packed_scores"]["passed"] for s in cohorts),
            "unpacked_off_coset_nonzero_counts": [s["final_phase"]["postdrop_off_coset_nonzero_mod_t"] for s in cohorts],
            "selected_packing_wrap_counts": [s["packed_width8"]["selected_packing_wraps"] for s in cohorts],
            "selected_off_coset_counts": [s["packed_width8"]["selected_nonzero_off_coset_residues"] for s in cohorts],
            "phase_quotient_checks": sum(s[p]["phase_coordinate_checks"] for s in cohorts for p in ("hidden_phase","final_phase")),
            "component_quotient_checks": sum(s[p]["component_quotient_checks"] for s in cohorts for p in ("hidden_phase","final_phase")),
            "packed_phase_checks": sum(s["packed_width8"]["complete_packed_phase_checks"] for s in cohorts),
            "max_final_t_phase": max(int(s["final_phase"]["max_abs_postdrop_t_phase"]) for s in cohorts),
            "packed_transaction_bytes": cohorts[0]["packed_transaction_bytes"]}


def replay(explore, holdout, binary=None):
    b236, b236_hash = load(BASE / "batch-236-keyless-packed-reply-raw.json")
    std = [s for r in b236["rows"] if r["profile"] == "std-n4096-two-drops" for s in r["observations"]]
    check(len(std) == 8 and all(s["packed"]["passed"] and s["request_bytes"]+s["packed_reply_bytes"] == 7243840 for s in std),
          "incorrect admitted Standard CKKS wire control")
    std_wire = 7243840
    e, e_hash = load(explore)
    bind(e, "explore", std_wire, binary)
    check([r["name"] for r in e["rows"]] == list(PROFILES) and all(r["key_block"] == 0 for r in e["rows"]),
          "exploratory arms or key count mismatch")
    requests = set()
    for r in e["rows"]:
        requests.update(validate_row(r, ("extrema","pilot"), std_wire))
    eligible = [(r["cohorts"][0]["packed_transaction_bytes"], index, r["name"])
                for index, r in enumerate(e["rows"])
                if index and all(s["accepted_by_all_gates"] for s in r["cohorts"])]
    choice = min(eligible, default=(None, None, ""))
    selected = choice[2]
    check(e["selected_profile"] == selected and e["holdout_admitted"] is False and len(requests) == 8,
          "wrong frozen exploration decision")
    out = {"schema": "mollu/batch-240/bgv-early-drop-replay/v1", "exploration_sha256": e_hash,
           "B236_sha256": b236_hash, "B236_standard_ckks_complete_wire_bytes": std_wire,
           "exploration": {r["name"]: limits([r]) for r in e["rows"]}, "selected_profile": selected,
           "holdout_admitted": False}
    if not selected:
        check(holdout is None, "holdout keys used without an eligible candidate")
        return out
    check(holdout is not None, "selected candidate is missing independent holdout")
    h, h_hash = load(holdout)
    bind(h, "holdout", std_wire, binary)
    check(h["source_revision"] == e["source_revision"] and h["binary_sha256"] == e["binary_sha256"] and
          h["exploration_sha256"] == e_hash and h["selected_profile"] == selected and
          [(r["name"],r["key_block"]) for r in h["rows"]] == [(selected,0),(selected,1)], "holdout provenance mismatch")
    for r in h["rows"]:
        requests.update(validate_row(r, ("confirmation0","confirmation1"), std_wire))
    check(len(requests) == 12, "request repeated across the exploration and confirmation")
    result = limits(h["rows"])
    passed = result["accepted_cohorts"] == result["cohorts"] == 4
    check(h["holdout_admitted"] is passed, "wrong holdout decision")
    wire = result["packed_transaction_bytes"]
    out.update({"holdout_sha256": h_hash, "holdout": result, "holdout_admitted": passed,
                "wire_saving_bytes": std_wire-wire, "wire_saving_fraction": str(Fraction(std_wire-wire,std_wire)),
                "holdout_eight_term_bound_for_realized_phases": 8*result["max_final_t_phase"],
                "final_modulus_half": PROFILES[selected][0][0]//2})
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--explore", type=Path, default=BASE / (STEM + "-explore.json"))
    parser.add_argument("--holdout", type=Path, default=BASE / (STEM + "-holdout.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--require-admission", action="store_true")
    args = parser.parse_args()
    result = replay(args.explore, args.holdout if args.holdout.is_file() else None, args.binary)
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.require_admission and not result["holdout_admitted"]:
        raise SystemExit("confirmation did not qualify the selected profile")
    if args.verify:
        if (BASE / (STEM + "-replay.json")).read_text() != text:
            raise SystemExit("exact early-drop replay differs from the archived summary")
        print("Exact early-drop replay matches the archived summary")
    else:
        print(text, end="")


if __name__ == "__main__":
    main()
