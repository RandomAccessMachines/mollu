"""Replay the exact centered phase and packing witnesses of B237."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from experiments.execution_provenance import require, strict_json


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks/batch-237-bgv-packed-phase"
SOURCE = "4460318ffe29e03d52139f949416541029f60c11"
BINARY = "891d5ed4dcac92b14c40228d15c1cc46c823886fb59497f1ed50eb56462cf9d9"
B236 = "50165f19b19b4ed2534cfb52f78d36cf76dafa4effa54ccf7e022d2bae4f0a9e"
Q0, Q1, T, N = 9007199254429697, 9007199254364161, 147457, 4096


def center(x, modulus):
    return (x + modulus//2) % modulus-modulus//2


def check_witness(witness, width, bound, post_scale):
    class_, coeff = witness["selected_class"], witness["small_ring_coefficient"]
    base = class_//width*width
    coordinate = 8*coeff + class_-base
    require(0 <= class_ < 10 and 0 <= coeff < 512, "selected packed index")
    values = []
    for source, term in zip(range(base, min(base+width, 10)), witness["actual_original_phase_terms"], strict=True):
        at = coordinate-(source-base)
        pre, remainder, quotient = (int(term[k]) for k in ("pre_t_phase", "dropped_component_phase", "unwrapped_drop_quotient"))
        require(term["class"] == source and term["coordinate"] == at % N and term["negacyclic_sign"] == (-1 if at < 0 else 1),
                "signed monomial term")
        require(pre == center(pre, Q0*Q1) and abs(remainder) <= bound and Q1*quotient == pre-T*remainder,
                "actual exact predrop phase quotient")
        require(term["post_t_phase"] == center(quotient, Q0) == quotient, "original phase with zero drop wraps")
        if source != class_:
            require(pre % T == term["post_t_phase"] % T == 0 and term["coordinate"] % 8 != 0, "off-coset zero field residue")
        values.append(term["negacyclic_sign"]*term["post_t_phase"])
    own = values[class_-base]
    value = sum(values)
    centered = center(value, Q0)
    wrap = (value-centered)//Q0
    off, shift = (value-own) % T, (-Q0*wrap) % T
    require(off == 0 and wrap != 0 and witness["original_residue"] == own % T
            and witness["off_coset_delta_mod_t"] == off and witness["packing_wrap_delta_mod_t"] == shift
            and witness["unwrapped_sum"] == value and witness["actual_centered_packed_t_phase"] == centered
            and witness["packing_wrap_quotient"] == wrap and witness["actual_packed_residue"] == (own+shift) % T == centered % T,
            "exact sole wrap error on an actual packed coefficient")
    return {"class": class_, "coefficient": coeff, "sum": value, "centered": centered, "wrap": wrap,
            "before_undoing_scale": [own % T, centered % T],
            "after_undoing_scale": [own*pow(post_scale, -1, T) % T, centered*pow(post_scale, -1, T) % T]}


def cohort(record):
    d = record["drop"]
    bound = (Q1-1)//2*sum(N**j for j in range(5))
    require(record["first_incomplete_stage"] == "none" and record["ordinary_scores"]["passed"] is True and record["hidden_exact"] is True
            and record["ordinary_serialized_reply_bytes"] == 1356832 and record["request_bytes"] == 6946848,
            "paired ordinary and hidden controls")
    require(d["predrop_scale_mod_t"] == 1 and d["postdrop_scale_mod_t"] == pow(Q1, -1, T) == 114660
            and int(d["unscaled_remainder_phase_bound"]) == bound < Q0*Q1//2
            and d["actual_component_lowering_checks"] == 10*5*N and d["integer_phase_quotient_checks"] == 10*N,
            "fixed actual BGV profile and complete ordinary drop")
    for column in ("predrop_nonzero_by_class_coset", "postdrop_nonzero_by_class_coset", "ordinary_drop_wraps_by_class_coset"):
        require(len(d[column]) == 10 and all(len(x) == 8 and all(0 <= c <= 512 for c in x) for x in d[column]), "original coset accounting")
    pre = sum(sum(column[1:]) for column in d["predrop_nonzero_by_class_coset"])
    post = sum(sum(column[1:]) for column in d["postdrop_nonzero_by_class_coset"])
    drop_wrap = sum(sum(column) for column in d["ordinary_drop_wraps_by_class_coset"])
    require(pre == post == drop_wrap == 0 and d["first_off_coset_evidence_by_class"] == [None]*10, "zero original off-coset residue and drop-wrap observation")
    modes = []
    for width, raw in zip((2, 4, 8), record["packed_widths"], strict=True):
        objects = (10+width-1)//width
        wraps = raw["selected_packing_wraps"]
        require(raw["width"] == width and raw["reply_objects"] == objects and raw["retained_degree_four_one_limb"] is True
                and raw["serialized_reply_bytes"] == 32+objects*N*5*53//8
                and raw["complete_packed_phase_checks"] == N*objects and raw["selected_coefficient_checks"] == 10*512
                and raw["width8_bit_exact_B236_match"] is (width == 8), "native packed transport closure")
        require(raw["selected_nonzero_off_coset_residues"] == raw["selected_only_off_coset_residue"]
                == raw["selected_both_residue_terms"] == raw["selected_nonzero_terms_cancel"] == 0
                and wraps == raw["wrong_selected_coefficients"] == raw["selected_nonzero_wrap_residues"]
                == raw["selected_only_wrap_residue"], "full coefficient error mechanism")
        actual = raw["observed_packed_scores"]
        require(raw["unwrapped_sum_scores"]["passed"] is True and raw["unwrapped_sum_scores"]["wrong_rounded_scores"] == 0
                and actual == raw["original_plus_observed_wrap_scores"] and actual["finite"] is True and actual["passed"] is (width == 2)
                and (actual["wrong_rounded_scores"] > 0) == (wraps > 0), "observed score-level attribution and numerical gate")
        witness = raw["first_wrong_selected_coefficient"]
        exact = check_witness(witness, width, bound, d["postdrop_scale_mod_t"]) if wraps else None
        require((witness is not None) == (wraps > 0), "actual wrong-coefficient receipt exists")
        modes.append({"width": width, "objects": objects, "wire_bytes": raw["serialized_reply_bytes"],
                      "selected_wraps": wraps, "wrong_scores": actual["wrong_rounded_scores"], "passed": actual["passed"], "first_witness": exact})
    return {"name": record["batch"], "checked_original_off_coset_words_per_stage": 10*7*512,
            "predrop_nonzero_off_coset": pre, "postdrop_nonzero_off_coset": post, "ordinary_drop_wraps": drop_wrap, "modes": modes}


def replay():
    raw = BENCH.with_name(BENCH.name+"-raw.json").read_bytes()
    obs = strict_json(raw)
    source = ROOT / "experiments/quantized"
    require(obs["schema"] == "mollu/batch-237/bgv-packed-phase/v1" and obs["execution_ok"] is True
            and obs["profile"] == "bgv-n4096-106-drop" and (obs["n"], obs["q"], obs["t"]) == (N, [Q0, Q1], T)
            and obs["key_draws"] == 1 and obs["evaluation_keys"] == 0 and obs["timing_class"] == "diagnostic_correctness"
            and (obs["goos"], obs["goarch"], obs["go"], obs["gogc"], obs["gomaxprocs"]) == ("darwin", "arm64", "go1.25.2", "100", 1)
            and obs["secret"] == {"Type": "Ternary", "P": 2/3}
            and obs["error"] == {"Type": "DiscreteGaussian", "Sigma": 3.2, "Bound": 19.2}, "frozen native profile and execution")
    require(obs["source_revision"] == SOURCE and obs["binary_sha256"] == BINARY
            and obs["driver_sha256"] == sha256((source / "two_stage_b237_bgv_packed_phase_test.go").read_bytes()).hexdigest()
            and obs["b236_driver_sha256"] == sha256((source / "two_stage_packed_reply_test.go").read_bytes()).hexdigest() == B236
            and obs["fixture_sha256"] == sha256((ROOT / "benchmarks/batch-047-columns-fixture.json").read_bytes()).hexdigest()
            and obs["model_sha256"] == sha256((ROOT / "benchmarks/batch-046-learned-two-stage-model.json").read_bytes()).hexdigest(),
            "new and inherited source and model pins")
    require(BENCH.with_suffix(".log").read_text().endswith("\nPASS\n") and [r["batch"] for r in obs["cohorts"]] == ["extrema", "pilot"],
            "one complete observation in both frozen cohorts")
    return {"schema": "mollu/batch-237/bgv-packed-phase-replay/v1", "decision": "packing_wrap_only_width_two_passes_sampled",
            "raw_sha256": sha256(raw).hexdigest(), "source_revision": SOURCE, "binary_sha256": BINARY,
            "cohorts": [cohort(record) for record in obs["cohorts"]], "timing_eligible": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, allow_nan=False)+"\n"
    if args.verify:
        require(result == BENCH.with_name(BENCH.name+"-replay.json").read_text(), "B237 exact replay changed")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
