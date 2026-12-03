"""Audit B256's distinct outer-descriptor arms and reuse B253's paired statistics."""

import argparse
import json
from pathlib import Path

from . import replay_b253_cold_first_transaction as b253
from .b256_cold_outer_overlay import payloads
from .execution_provenance import (
    OUTER_COLD_CLASSIFIER, configuration, file_sha256, inspect_execution, is_digest, require, sha256, strict_json,
)


BENCH = b253.BENCH
SCHEMA = "mollu/batch-256/classifier-cold-outer-rlwe/v1"


def validate(report, config, timed, started=None, ended=None):
    require(config == configuration(OUTER_COLD_CLASSIFIER), "B256 manifest configuration changed")
    overlays = payloads()
    require(report["schema"] == SCHEMA and report["mode"] == OUTER_COLD_CLASSIFIER and
            report["model_sha256"] == b253.MODEL and report["fixture_sha256"] == b253.FIXTURE and
            report["joint_basis_sha256"] == config["joint_basis_sha256"] and
            (report["overlay_sha256"],report["driver_sha256"]) == tuple(map(sha256,overlays)) and
            is_digest(report["compiled_source_revision"],40), "B256 plan or driver binding changed")
    for key in ("gomaxprocs","gomemlimit","gogc"):
        require(report[key] == config[key], f"B256 process policy mismatch for {key}")
    require(report["timing_class"] == ("observer_required" if timed else "accuracy_only"), "B256 accuracy pilot cannot qualify timings")
    if not timed:
        require("execution" not in report and is_digest(report["binary_sha256"]), "B256 invalid pilot executable binding")
    roots = strict_json(b253.B242_REPLAY.read_bytes())["profiles"]
    digests = {name:ref["prepared_material_sha256"] for name,ref in roots.items()}
    frames = {"request_sha256":set(), "reply_sha256":set()}
    ordinal, last, passed = 0, started, True
    orders = config["arm_order"] if timed else config["arm_order"][:1]
    require(len(report["blocks"]) == len(orders), "B256 planned block missing")
    for index,(block,order) in enumerate(zip(report["blocks"],orders,strict=True)):
        require(block["draw"] == index and block["order"] == order and [row["arm"] for row in block["arms"]] == list(order),
                "B256 observed order differs from the frozen schedule")
        for row in block["arms"]:
            arm = row["arm"]
            expected_count = 1 if arm == config["outer_specialization"] else 0
            require(len(row["samples"]) == config["timed_inputs"], "B256 confirmation input missing")
            for j,sample in enumerate(row["samples"]):
                require(type(sample["outer_rlwe_constructor_count"]) is int and sample["outer_rlwe_constructor_count"] == expected_count,
                        "B256 outer descriptor use disagrees with the arm")
                # B and C have the B253 C codec, mathematical profile and private encoder contract.
                b253.validate_sample(sample,"A" if arm == "A" else "C",config["query_count"],ordinal,j,digests,frames)
                if timed:
                    last = b253.validate_clock(sample,last,ended)
                else:
                    require(not (b253.TIME_FIELDS | {k+"_ns" for k in b253.MEASURED}) & sample.keys(), "B256 timing fields in pilot")
                passed = passed and sample["passed"]
                ordinal += 1
    require(report["execution_complete"] is True and report["accepted"] is passed and
            report["numerical_status"] == ("pass" if passed else "fail") and
            report["client_context_count"] == report["public_plan_count"] == ordinal, "B256 execution or accuracy verdict differs")
    return ordinal


def validate_report(report, config, started, ended):
    return validate(report,config,True,started,ended)


def audit_pilot(path, binary=None):
    data = path.read_bytes()
    report = strict_json(data)
    count = validate(report,configuration(OUTER_COLD_CLASSIFIER),False)
    if binary:
        require(file_sha256(binary) == report["binary_sha256"], "B256 pilot executable differs")
    profiles = {}
    for arm in report["blocks"][0]["arms"]:
        s = arm["samples"]
        profiles[arm["arm"]] = {"requests":len(s),"native_wire_bytes":s[0]["request_bytes"]+s[0]["reply_bytes"],
            "maximum_hidden_error":max(x["hidden_error"] for x in s),"outer_rlwe_constructions":sum(x["outer_rlwe_constructor_count"] for x in s),
            "maximum_complex_error":max(x["score_gate"]["max_paired_complex_error"] for x in s),"passed": all(x["passed"] for x in s)}
    return {"schema":"mollu/batch-256/classifier-cold-outer-rlwe-pilot-replay/v1","raw_sha256":sha256(data),
            "transactions":count,"timing_eligibility":"not_applicable","profiles":profiles,"passed":report["accepted"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle",type=Path,nargs="?")
    parser.add_argument("--pilot",type=Path)
    parser.add_argument("--binary",type=Path)
    parser.add_argument("--verify-summary",action="store_true")
    parser.add_argument("--require-eligible",action="store_true")
    args = parser.parse_args()
    if args.pilot:
        require(not args.bundle and not args.require_eligible,"B256 pilot cannot qualify timing")
        result = audit_pilot(args.pilot,args.binary)
        expected = BENCH/"batch-256-outer-rlwe-cold-pilot-replay.json"
    else:
        require(args.bundle is not None,"supply a B256 observer bundle or --pilot")
        path = args.bundle/"campaign.json"
        report = strict_json(path.read_bytes())
        require(report["mode"] == OUTER_COLD_CLASSIFIER,"B256 cannot relabel another campaign")
        evidence = inspect_execution(args.bundle/"observer.json",path)
        if args.require_eligible:
            require(evidence["eligibility"]["timing_eligibility"] == "eligible",evidence["eligibility_failure"])
        result = b253.summarize(report,evidence)
        expected = args.bundle/"summary.json"
    out = json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n"
    if args.verify_summary:
        require(out == expected.read_text(),"B256 archived summary differs")
        print("B256 verified summary matches")
    else:
        print(out,end="")
    if args.pilot and not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
