"""Audit B253 accuracy pilots and observer-bound cold-plan campaigns."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from .b253_classifier_overlay import payload
from .execution_provenance import (
    COLD_CLASSIFIER, COLD_ORDERS, configuration, file_sha256, inspect_execution, is_digest,
    positive_int, require, sha256, strict_json,
)
from .replay_b239_classifier_transaction import (
    ARMS, B242_REPLAY, EARLY_BGV, EARLY_REQUEST_BYTES, FIXTURE, MODEL, REQUEST_BYTES,
    STAGES, distribution, finite_error, profile_contracts,
)


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
SCHEMA = "mollu/batch-253/classifier-cold-plan/v1"
PUBLIC = ("input_parameters", "joint_basis", "layers_transport", "reply_layout")
MEASURED = (*PUBLIC,"client_setup",*STAGES)
PROFILES = {"A":ARMS["B"],"B":profile_contracts(EARLY_BGV)["C"],"C":profile_contracts(EARLY_BGV)["C"]}
TIME_FIELDS = {"started_wall_ns","ended_wall_ns","process_cpu_ns","complete_ns","gc","allocation_bytes","public_setup_ns"}


def validate_sample(s, arm, n, ordinal, input_index, digests, frames):
    name, q, reply = PROFILES[arm]
    tolerance = 0.25 if arm == "A" else 0
    require((s["client_ordinal"],s["input"],s["query_count"]) == (ordinal,f"confirmation{input_index}",n)
            and s["stage_boundaries"] == len(MEASURED) and s["profile"] == name and s["q"] == q and s["p"] == [] and s["key_bytes"] == 0
            and s["secret"] == {"Type":"Ternary","P":2/3}
            and s["error"] == {"Type":"DiscreteGaussian","Sigma":3.2,"Bound":19.2}, "invalid B253 input or cryptographic profile")
    require(s["reply_degree"] == 4 and s["reply_level"] == 0 and isinstance(s["reply_scale"],str)
            and s["shared_private_encoder"] is (arm == "C"), "B253 reply or client codec differs")
    actual = Fraction(s["reply_scale"])
    if arm == "A":
        ideal = Fraction((83*2**22)**4,q[2]**2*q[1])
        require(abs(actual-ideal) <= ideal/2**120, "B253 CKKS output scale mismatch")
    else:
        require(actual == pow(q[2],-2,147457)*pow(q[1],-1,147457)%147457, "B253 BGV output scale mismatch")
    request = REQUEST_BYTES if arm == "A" else EARLY_REQUEST_BYTES
    require(s["request_bytes"] == request and s["reply_bytes"] == reply and s["public_plan_digest"] == digests[name]
            and s["contract_passed"] is True, "B253 public plan or wire differs from B242")
    for name, identities in frames.items():
        digest = s[name]
        require(is_digest(digest) and digest not in identities, "missing or repeated transaction frame")
        identities.add(digest)
    g = s["score_gate"]
    require(all(type(v) is bool for v in (s["passed"], s["hidden_passed"], s["client_key_distinct"], g["passed"], g["finite"]))
            and all(finite_error(v) for v in (s["hidden_error"],g["max_absolute_error"],g["max_paired_complex_error"]))
            and type(g["wrong_rounded_scores"]) is int and 0 <= g["wrong_rounded_scores"] <= 10*n, "invalid B253 numerical receipt")
    require(not g["passed"] or (g["finite"] and g["wrong_rounded_scores"] == 0 and
            max(g["max_absolute_error"],g["max_paired_complex_error"]) <= tolerance), "B253 score gate exceeds the frozen contract")
    require(not s["hidden_passed"] or s["hidden_error"] <= tolerance, "B253 hidden gate exceeds the frozen contract")
    require(s["passed"] is (s["hidden_passed"] and g["passed"] and s["client_key_distinct"]), "B253 sample outcome does not match its gates")


def validate_clock(sample, previous_end, ended):
    a, b = sample["started_wall_ns"], sample["ended_wall_ns"]
    duration = sample["complete_ns"]
    require(positive_int(a) and positive_int(b) and previous_end <= a < b <= ended and positive_int(duration)
            and abs(b-a-duration) <= 1_000_000 and positive_int(sample["process_cpu_ns"]), "B253 timing lies outside the runner")
    steps = [sample[k+"_ns"] for k in MEASURED]
    require(all(type(x) is int and x >= 0 for x in steps) and sum(steps) == duration
            and positive_int(sample["public_setup_ns"]) and sample["public_setup_ns"] == sum(steps[:len(PUBLIC)])
            and positive_int(sample["client_setup_ns"]) and positive_int(sample["allocation_bytes"])
            and type(sample["gc"]) is int and sample["gc"] >= 0, "incomplete B253 public/client clock breakdown")
    return b


def validate(report, orders, timed, started=None, ended=None):
    cfg = configuration(COLD_CLASSIFIER)
    require(report["schema"] == SCHEMA and report["model_sha256"] == MODEL and report["fixture_sha256"] == FIXTURE
            and report["joint_basis_sha256"] == cfg["joint_basis_sha256"] and report["overlay_sha256"] == sha256(payload())
            and is_digest(report["compiled_source_revision"],40), "B253 public materials or compiled source mismatch")
    for key in ("mode","gomaxprocs","gomemlimit","gogc"):
        require(report[key] == cfg[key], f"B253 configuration mismatch for {key}")
    require(report["timing_class"] == ("observer_required" if timed else "accuracy_only"), "B253 pilot cannot qualify timings")
    if not timed:
        require("execution" not in report and is_digest(report["binary_sha256"]), "invalid pilot-executable binding")
    blocks = report["blocks"]
    require(len(blocks) == len(orders), "missing B253 planned block")
    ref = strict_json(B242_REPLAY.read_bytes())["profiles"]
    digests = {profile:value["prepared_material_sha256"] for profile,value in ref.items()}
    frames = {"request_sha256":set(), "reply_sha256":set()}
    ordinal, last, passed = 0, started, True
    for i,(block, order) in enumerate(zip(blocks,orders,strict=True)):
        require(block["draw"] == i and block["order"] == order and [row["arm"] for row in block["arms"]] == list(order),
                "B253 execution order differs from the frozen schedule")
        for row in block["arms"]:
            samples = row["samples"]
            require(len(samples) == cfg["timed_inputs"], "B253 confirmation input missing")
            for j,sample in enumerate(samples):
                validate_sample(sample,row["arm"],cfg["query_count"],ordinal,j,digests,frames)
                if timed:
                    last = validate_clock(sample,last,ended)
                else:
                    require(not TIME_FIELDS & sample.keys() and not any(k+"_ns" in sample for k in MEASURED), "timing data in accuracy pilot")
                passed = passed and sample["passed"]
                ordinal += 1
    require(report["execution_complete"] is True and report["accepted"] is passed
            and report["numerical_status"] == ("pass" if passed else "fail") and
            report["client_context_count"] == report["public_plan_count"] == ordinal, "B253 completeness or accuracy mismatch")
    return ordinal


def validate_report(report, config, started, ended):
    require(config == configuration(COLD_CLASSIFIER) and positive_int(started) and positive_int(ended), "B253 manifest contract changed")
    return validate(report,COLD_ORDERS,True,started,ended)


def summarize(report, provenance):
    rows = [{r["arm"]:r["samples"] for r in b["arms"]} for b in report["blocks"]]
    profiles, contrasts = {}, {}
    for arm in PROFILES:
        s = [sample for r in rows for sample in r[arm]]
        profiles[arm] = {"requests":len(s),"complete_wire_bytes":s[0]["request_bytes"]+s[0]["reply_bytes"],
            "wall_ns":distribution([x["complete_ns"] for x in s]),"cpu_ns":distribution([x["process_cpu_ns"] for x in s]),
            "median_stage_ns":{k:median(x[k+"_ns"] for x in s) for k in ("public_setup",*MEASURED)},
            "median_allocated_bytes":median(x["allocation_bytes"] for x in s),"gc_cycles":sum(x["gc"] for x in s),
            "maximum_hidden_error":max(x["hidden_error"] for x in s),
            "maximum_complex_error":max(x["score_gate"]["max_paired_complex_error"] for x in s)}
    eligible = provenance["eligibility"]["timing_eligibility"] == "eligible"
    for c,b in (("C","B"),("C","A"),("B","A")):
        paired = []
        for i,(order,row) in enumerate(zip(COLD_ORDERS,rows,strict=True)):
            val = {"draw":i,"order":order,"first":min((c,b),key=order.index)}
            for field, key in (("wall","complete_ns"),("cpu","process_cpu_ns"),("public_setup","public_setup_ns")):
                ca, cb = (sum(s[key] for s in row[arm]) for arm in (c,b))
                val[field+"_ratio"] = ca/cb
                val[field+"_delta_ns"] = ca-cb
            paired.append(val)
        wall = [r["wall_ratio"] for r in paired]
        delta = profiles[c]["complete_wire_bytes"]-profiles[b]["complete_wire_bytes"]
        win = median(wall) <= 0.95 and all(r < 1 for r in wall) and (delta == 0 if b == "B" else delta < 0)
        contrasts[c+"/"+b] = {"wall_ratios":distribution(wall),"cpu_ratios":distribution([r["cpu_ratio"] for r in paired]),
            "median_wall_delta_ns":median(r["wall_delta_ns"] for r in paired),"median_cpu_delta_ns":median(r["cpu_delta_ns"] for r in paired),
            "median_public_setup_delta_ns":median(r["public_setup_delta_ns"] for r in paired),"wire_delta_bytes":delta,
            "order_wall_medians":{x:median(r["wall_ratio"] for r in paired if r["first"] == x) for x in (c,b)},
            "practical_target":win if eligible else None,"paired_blocks":paired}
    return {"provenance":provenance,"profiles":profiles,"contrasts":contrasts}


def audit_pilot(path, binary=None):
    raw = path.read_bytes()
    report = strict_json(raw)
    n = validate(report,COLD_ORDERS[:1],False)
    if binary:
        require(file_sha256(binary) == report["binary_sha256"], "B253 pilot executable hash mismatch")
    outcomes = {}
    for arm in report["blocks"][0]["arms"]:
        s = arm["samples"]
        outcomes[arm["arm"]] = {"requests":len(s),"complete_wire_bytes":s[0]["request_bytes"]+s[0]["reply_bytes"],
            "maximum_hidden_error":max(x["hidden_error"] for x in s),
            "maximum_complex_error":max(x["score_gate"]["max_paired_complex_error"] for x in s),
            "all_passed": all(x["passed"] for x in s)}
    return {"schema":"mollu/batch-253/classifier-cold-plan-pilot-replay/v1","raw_sha256":sha256(raw),"transactions":n,
            "timing_eligibility":"not_applicable","profiles":outcomes,"passed":report["accepted"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle",type=Path,nargs="?")
    parser.add_argument("--pilot",type=Path)
    parser.add_argument("--binary",type=Path)
    parser.add_argument("--verify-summary",action="store_true")
    parser.add_argument("--require-eligible",action="store_true")
    args = parser.parse_args()
    if args.pilot:
        require(not args.bundle and not args.require_eligible,"pilot cannot qualify a timing run")
        result = audit_pilot(args.pilot,args.binary)
        expected = BENCH/"batch-253-cold-first-transaction-pilot-replay.json"
    else:
        require(args.bundle is not None,"supply an observer bundle or --pilot")
        report_path = args.bundle/"campaign.json"
        provenance = inspect_execution(args.bundle/"observer.json",report_path)
        if args.require_eligible:
            require(provenance["eligibility"]["timing_eligibility"] == "eligible", provenance["eligibility_failure"])
        result = summarize(strict_json(report_path.read_bytes()),provenance)
        expected = args.bundle/"summary.json"
    output = json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n"
    if args.verify_summary:
        require(output == expected.read_text(), "B253 summary differs")
        print("B253 verified summary matches")
    else:
        print(output,end="")
    if args.pilot and not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
