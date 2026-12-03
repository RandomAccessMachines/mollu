"""Check the prepared-plan and fresh-client accuracy receipt against B241."""

import argparse
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
STEM = "batch-242-fresh-client-plan"
B241 = BENCH / "batch-241-early-bgv-transaction" / "68ff6813-6a74-4f11-a83c-c1d999a17e5d"
PROFILES = ("std-n4096-two-drops", "bgv-100-early-packed")
ORDER = ["prepare", "setup0", "encode0", "setup1", "encode1", "evaluate0", "evaluate1", "release1", "release0"]
GO_INPUTS = (
    "go.mod", "go.sum", "two_stage_b242_fresh_client_test.go", "two_stage_transaction_test.go",
    "two_stage_columns_test.go", "two_stage_column_codec_test.go", "two_stage_transport_test.go",
    "two_stage_packed_reply_test.go", "two_stage_half_ring_test.go", "two_stage_digits_test.go",
)


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def reject_nonfinite(name):
    raise ValueError(f"nonfinite JSON token {name}")


def load(path):
    raw = path.read_bytes()
    return json.loads(raw, parse_constant=reject_nonfinite), sha256(raw).hexdigest()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def valid_hash(value, size=64):
    return isinstance(value, str) and len(value) == size and all(c in "0123456789abcdef" for c in value)


def reference():
    campaign, campaign_digest = load(B241 / "campaign.json")
    summary, _ = load(B241 / "summary.json")
    proof = summary["provenance"]
    check(proof["campaign_sha256"] == campaign_digest and proof["eligibility"]["timing_eligibility"] == "eligible" and
          campaign["accepted"] is True and len(campaign["blocks"]) == 12, "B241 reference changed")
    signatures = {profile: set() for profile in PROFILES}
    for block in campaign["blocks"]:
        for arm in block["arms"]:
            profile = arm["profile"]
            if profile in signatures:
                for sample in [arm["warmup"], *arm["samples"]]:
                    check(sample["passed"] and arm["key_bytes"] == 0, "B241 reference lacks accepted case")
                    signatures[profile].add((tuple(arm["q"]), tuple(arm["p"]),
                                             sample["request_bytes"], sample["reply_bytes"]))
    check(all(len(v) == 1 for v in signatures.values()), "B241 public parameters or frames disagree between draws")
    return campaign_digest, {k: next(iter(v)) for k, v in signatures.items()}


def replay(path, binary=None):
    b241_hash, baseline = reference()
    data, raw_hash = load(path)
    check((data["schema"], data["status"], data["timing_class"], data["gomaxprocs"], data["gogc"]) ==
          ("mollu/batch-242/fresh-client-plan/v1", "complete", "accuracy_only", 1, "100"), "wrong launch or incomplete receipt")
    check(valid_hash(data["source_revision"], 40) and valid_hash(data["binary_sha256"]), "missing source or binary identity")
    if binary is not None:
        check(data["binary_sha256"] == digest(binary), "binary digest mismatch")
    for f in GO_INPUTS:
        check(data["source_sha256"][f] == digest(ROOT / "experiments/quantized" / f), f"source differs for {f}")
    for key, name in (("model_sha256", "batch-046-learned-two-stage-model.json"),
                      ("fixture_sha256", "batch-047-columns-fixture.json")):
        check(data[key] == digest(BENCH / name), "pinned model or fixture mismatch")
    check(tuple(r["profile"] for r in data["rows"]) == PROFILES, "unstable arm order or missing plan")
    metrics, all_requests, admitted = {}, set(), True
    for row in data["rows"]:
        profile = row["profile"]
        q, p, request, reply = baseline[profile]
        check(tuple(row["q"]) == q and tuple(row["p"]) == p and row["evaluation_key_bytes"] == 0, "modulus or key exposure differs")
        check((row["public_plan_count"], row["server_workspace_count"], row["client_context_count"],
               row["input_and_release_encoders_per_client"], row["server_client_plaintext_buffers"]) == (1, 1, 2, 2, 0) and
              row["server_workspace_serialized"] is True and row["distinct_keys_and_client_scratch"] is True,
              "wrong client-workspace ownership")
        check(row["public_digest_before"] == row["public_digest_after"] and valid_hash(row["public_digest_before"]),
              "prepared public material changed")
        check(row["interleaving"] == ORDER, "client operations were not run in the frozen order")
        obs = row["observations"]
        check([(o["client"], o["cohort"]) for o in obs] == [(0, "confirmation0"), (1, "confirmation1")], "incorrect cohorts")
        max_absolute, max_paired, max_hidden = 0, 0, 0
        for o in obs:
            check((o["score_count"], o["request_bytes"], o["reply_bytes"]) == (5120, request, reply), "wire or score count differs")
            check(all(valid_hash(o[k]) for k in ("request_sha256", "reply_sha256", "repeat_reply_sha256")) and
                  o["repeat_reply_sha256"] == o["reply_sha256"], "key-free replay differs")
            all_requests.add(o["request_sha256"])
            s = o["score_gate"]
            absolute, paired, hidden = s["max_absolute_error"], s["max_paired_complex_error"], o["hidden_error"]
            check(all(type(x) in (int, float) and isfinite(x) and x >= 0 for x in (absolute, paired, hidden)),
                  "nonfinite or malformed errors")
            cutoff = 0.25 if profile == PROFILES[0] else 0
            check(type(s["finite"]) is bool and type(s["wrong_rounded_scores"]) is int and 0 <= s["wrong_rounded_scores"] <= 5120 and
                  s["passed"] is (s["finite"] and s["wrong_rounded_scores"] == 0 and max(absolute, paired) <= cutoff) and
                  type(o["hidden_passed"]) is bool and (not o["hidden_passed"] or hidden <= cutoff) and
                  type(o["released_exact_scores"]) is bool, "gate fields contradict observed scores")
            admitted = admitted and s["passed"] and o["hidden_passed"] and o["released_exact_scores"]
            max_absolute, max_paired, max_hidden = max(max_absolute, absolute), max(max_paired, paired), max(max_hidden, hidden)
        metrics[profile] = {"fresh_first_transactions": len(obs), "released_scores": sum(o["score_count"] for o in obs),
                            "max_absolute_error": max_absolute, "max_paired_error": max_paired, "max_hidden_error": max_hidden,
                            "request_bytes": request, "reply_bytes": reply, "prepared_material_sha256": row["public_digest_before"]}
    check(len(all_requests) == 4 and data["numerical_passed"] is admitted, "decision or realized-request identity disagrees")
    return {"schema": "mollu/batch-242/fresh-client-plan-replay/v1", "B241_campaign_sha256": b241_hash,
            "raw_sha256": raw_hash, "numerical_passed": admitted, "profiles": metrics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=BENCH / (STEM + "-raw.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--require-pass", action="store_true")
    args = parser.parse_args()
    result = replay(args.raw, args.binary)
    output = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.require_pass and not result["numerical_passed"]:
        raise SystemExit("fresh-client qualification failed")
    if args.verify:
        if (BENCH / (STEM + "-replay.json")).read_text() != output:
            raise SystemExit("exact fresh-client replay differs from archived summary")
        print("Exact fresh-client replay matches the archived summary")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
