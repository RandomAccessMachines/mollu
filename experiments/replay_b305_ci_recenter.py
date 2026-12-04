"""Replay B305 public choices and all recorded encrypted correctness gates."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.replay_b242_fresh_client import check, digest as file_digest, load, valid_hash
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b302_dense_native import error_rows, packet_sizes
from experiments.replay_b303_ci_scale import phase_range
from experiments.stories_b301_full_occupancy_bgv import (
    ARCHIVE, BENCH, CKKS_Q, COHORTS, JOINT, MODEL, N, ROOT, cohort_inputs, digest, pinned,
)
from experiments.stories_b305_ci_recenter import MULTIPLIERS, PUBLIC_DOMAIN, RECEIPT, SPEC, STEM, replay as exact_replay
from experiments.two_stage_digits import first_values, second_values


SOURCE = "18a38c362fa435f92f47812376e59edf48e9980b"
DRIVER = ROOT / "experiments/quantized/two_stage_b305_ci_recenter_test.go"
CHECK_DOMAIN = "mollu/b305/encrypted-check/v1"
EXACT_SHA = "2bb32e2523951a665946085b052d569c5fbdfa12d0821eaf9fa6d13fc74d9d7b"
RAW = BENCH / f"{STEM}-raw.json"
LOG = BENCH / f"{STEM}.log"
SUMMARY = BENCH / f"{STEM}-replay.json"
PANELS = {"training":"training_calibration","synthetic":"synthetic_public"}
FIXTURES = ("b301_mixed","fresh_synthetic")


def synthetic_rows(model, domain=CHECK_DOMAIN):
    inputs, reference = [], []
    for i in range(N):
        words = sha256(domain.encode()+i.to_bytes(8,"little")).digest()[:16]
        x = [(u>>j)&3 for u in words for j in (0,2,4,6)]
        hidden = first_values(model["first"],x)
        reference.append((hidden,None,second_values(model["second"],hidden)))
        inputs.append(x)
    return inputs,reference


def verify_public(native, exact):
    check(native["centers"] == exact["centers"], "checked evaluator did not use frozen centers")
    check(len(native["public_screen"]) == len(MULTIPLIERS), "wrong public screen size")
    admitted, peaks = [], []
    for row, model in zip(native["public_screen"],exact["roster"],strict=True):
        m = model["multiplier"]
        panel_peaks = {}
        for panel in PANELS:
            actual = row[panel]
            check(actual["multiplier"] == m, "public roster changed")
            stages = ("input","hidden","final")
            check([parse_hex(actual[f"{j}_scale_hex"]) for j in stages] == [F(model[f"{j}_scale"]) for j in stages],
                  "executed public scales differ from the exact cascade")
            low, high = phase_range(actual["public_clear_phase"])
            peak = max(-low,high)
            check(0 < 2*peak < prod(CKKS_Q), "public coefficients lack full-Q centered headroom")
            check(actual["admitted"] is (8*peak <= 3*CKKS_Q[0]), "wrong exact public admission")
            panel_peaks[PANELS[panel]] = peak
        passes = all(row[p]["admitted"] for p in PANELS)
        check(row["admitted"] is passes, "only one panel was enforced")
        if passes:
            admitted.append(m)
        peaks.append(panel_peaks)
    check(native["selected_multiplier"] == max(admitted,default=0), "not the largest admitted multiplier")
    return peaks


def replay(binary, archive):
    raw, raw_digest = load(RAW)
    public_exact = pinned((RECEIPT.name,EXACT_SHA))
    if archive is not None:
        check(exact_replay(archive) == public_exact, "exact calibration receipt changed")
    check((raw["schema"],raw["source_revision"],raw["status"],raw["decision"]) ==
          ("mollu/b305-ci-recenter-native/v1",SOURCE,"complete","encrypted_draws_recorded"),
          "compiled source or completion changed")
    check(raw["spec_sha256"] == public_exact["spec_sha256"] == file_digest(SPEC) and
          raw["b301_sha256"] == file_digest(ARCHIVE) and raw["model_sha256"] == MODEL[1] and raw["fixture_sha256"] == COHORTS[1],
          "frozen model, fixture or spec changed")
    check(valid_hash(raw["binary_sha256"]) and (binary is None or raw["binary_sha256"] == file_digest(binary)), "wrong binary")
    check((tuple(raw["q"]),raw["p"],raw["ring"],raw["slots"],raw["complex_gate"]) == (CKKS_Q,[],"ConjugateInvariant",N,0.25),
          "frozen numeric contract changed")
    check((raw["gomaxprocs"],raw["gogc"],raw["gomemlimit"]) == (1,100,"2200MiB"), "execution environment changed")
    check(raw["secret"] == {"Type":"Ternary","P":2/3} and raw["error"] == {"Type":"DiscreteGaussian","Sigma":3.2,"Bound":19.2},
          "realized samplers changed")
    check((raw["public_domain"],raw["fresh_synthetic_domain"],raw["archive_sha256"],raw["training_calibration_rows_sha256"]) ==
          (PUBLIC_DOMAIN,CHECK_DOMAIN,public_exact["archive_sha256"],public_exact["training_calibration_rows_sha256"]),
          "public or fresh encrypted generator changed")
    a,b = public_exact["public_panels"].values()
    check((raw["training_sha256"],raw["public_sha256"]) == (a["feature_sha256"],b["feature_sha256"]), "public panel changed")
    model = pinned(MODEL)["model"]
    mixed, mixed_refs, archive_count = cohort_inputs(model,pinned(JOINT))
    new, new_refs = synthetic_rows(model)
    check(archive_count == 1536 and digest(mixed) == raw["b301_mixed_sha256"] and digest(new) == raw["fresh_synthetic_sha256"],
          "encrypted fixture changed")
    check(len({raw[k] for k in ("training_sha256","public_sha256","b301_mixed_sha256","fresh_synthetic_sha256")}) == 4,
          "public or encrypted payload unexpectedly repeated")
    references = dict(zip(FIXTURES,(mixed_refs,new_refs),strict=True))
    check(set(raw["profiles"]) == {"original","recentered"}, "wrong scope of profile comparison")
    request, reply = packet_sizes(CKKS_Q)
    result, all_requests, all_replies = {}, set(), set()
    for name, screened in raw["profiles"].items():
        peaks = verify_public(screened,public_exact["profiles"][name])
        contract = {"model_sha256":MODEL[1],"centers":screened["centers"],"multiplier":screened["selected_multiplier"]}
        check(digest(contract) == screened["frame_contract_sha256"], "public centers not bound to the wire")
        draws = screened["draws"]
        check([(x["fixture"],x["draw"]) for x in draws] == [(f,d) for f in FIXTURES for d in range(2)], "missing draw or fixture")
        outcomes = []
        for d in draws:
            check((d["request_bytes"],d["reply_bytes"],d["request_ciphertexts"],d["reply_ciphertexts"],d["evaluation_bank_bytes"]) ==
                  (request,reply,64,10,0), "frame or key cost changed")
            check(valid_hash(d["request_sha256"]) and valid_hash(d["reply_sha256"]),"missing frame hash")
            all_requests.add(d["request_sha256"])
            all_replies.add(d["reply_sha256"])
            refs = references[d["fixture"]]
            hidden = error_rows(d["hidden_by_group"],refs,0,raw["complex_gate"])
            final = error_rows(d["release_by_group"],refs,2,raw["complex_gate"])
            failure = "hidden" if not hidden else "release" if not final else None
            check((d["hidden_pass"],d["release_pass"],d["qualified"],d.get("first_failure")) ==
                  (hidden,final,hidden and final,failure), "observed gate disagrees with sampled errors")
            bottom,top = phase_range(d["reply_phase"])
            peak = max(-bottom,top)
            check(0 < 2*peak < CKKS_Q[0], "invalid centered reply extrema")
            outcomes.append({"fixture":d["fixture"],"draw":d["draw"],"qualified":hidden and final,"first_failure":failure,
                             "max_hidden_error":max(r["max_complex_error"] for r in d["hidden_by_group"]),
                             "max_release_error":max(r["max_complex_error"] for r in d["release_by_group"]),
                             "max_abs_centered_release_coefficient":peak})
        result[name] = {"multiplier":screened["selected_multiplier"],"public_peaks":peaks,"draws":outcomes,
                        "all_draws_qualified":all(r["qualified"] for r in outcomes)}
    check(len(all_requests) == len(all_replies) == 8, "repeated request or reply")
    check(0 < result["original"]["multiplier"] < result["recentered"]["multiplier"], "no recentering scale opportunity")
    # A postcampaign scope witness uses one legal encrypted-fixture row repeated in every lane.
    kept = public_exact["profiles"]["recentered"]
    final = F(next(r["final_scale"] for r in kept["roster"] if r["multiplier"] == result["recentered"]["multiplier"]))
    score = new_refs[2][2][4]
    word = (score-kept["centers"][4])*final
    check(word > F(CKKS_Q[0],2), "homogeneous-packet ideal wrap witness changed")
    return {"schema":"mollu/b305-ci-recenter-replay/v1","source_revision":SOURCE,"raw_sha256":raw_digest,
            "log_sha256":file_digest(LOG),"driver_sha256":file_digest(DRIVER),"exact_sha256":EXACT_SHA,
            "request_bytes":request,"reply_bytes":reply,"profiles":result,
            "homogeneous_ideal_wrap_witness":{"fresh_synthetic_row":2,"column":4,"score":score,
                                               "center":kept["centers"][4],"coefficient_over_q0":str(word/CKKS_Q[0])}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path)
    parser.add_argument("--binary",type=Path)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = replay(args.binary,args.archive)
    if args.verify:
        check(result == json.loads(SUMMARY.read_text()), "B305 replay differs from the archived summary")
        print("B305 public screens and all eight native outcomes reproduced")
    else:
        print(json.dumps(result,allow_nan=False,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
