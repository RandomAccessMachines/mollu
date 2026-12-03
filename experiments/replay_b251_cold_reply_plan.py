"""Rebuild the B251 direct decode witness and verify the source-bound receipt."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

from experiments.b251_reply_overlay import payload
from experiments.replay_b247_direct_prepared_ckks import check, load, valid_hash


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
STEM = "batch-251-cold-reply-plan"
SOURCE_HASH = "a13554b9b94ea3c61fb5a1226c956f3d9a03cefaec9dd4c335fa03d3fbdae18b"


def center(x, modulus):
    return (x + modulus//2) % modulus - modulus//2


def direct_oracle(q, t, primitive_q, primitive_t):
    """Audit the scaled coefficient lift and independent signed odd-root evaluation."""
    n = 512
    zeta = pow(primitive_t,(t-1)//(2*n),t)
    for p,r in ((q[0],primitive_q),(t,primitive_t)):
        check((p-1)%(2*n) == 0 and pow(r,(p-1)//2,p) == p-1, "incorrect small-ring root order")
    slots = [pow(5,i%(n//2),2*n)*(1 if i<n//2 else -1) % (2*n) for i in range(n)]
    check(len(set(slots)) == n and all(e%2 for e in slots), "signed slot roots incomplete")
    z = q[0]
    edges = [0,1,z-1,z//2-1,z//2,z//2+1,z//2+2,t//2,z-t//2]
    oracle = []
    for i in range(n):
        representative = edges[i%len(edges)]
        if i >= len(edges) and i%3 == 0:
            representative = (representative+982451653*i)%z
        cipher_coordinate = representative*pow(t,-1,z)%z
        native_centered = ((cipher_coordinate*t+z//2)%z-z//2)%t
        check(native_centered == center(representative,z)%t, "centering failed at a signed boundary")
        oracle.append(native_centered)
    first_scale = pow(q[2],-1,t)
    final_scale = first_scale**2*pow(q[1],-1,t)%t
    results = []
    for scale in (1,final_scale):
        values = []
        for exponent in slots:
            root = pow(zeta,exponent,t)
            term = 0
            for coefficient in reversed(oracle):
                term = (term*root+coefficient)%t
            values.append(center(term*pow(scale,-1,t)%t,t))
        digest = sha256(b"".join(struct.pack("<q",v) for v in values)).hexdigest()
        results.append({"scale":scale,"slots":len(values),"expected_centered_word_sha256":digest})
    return results


def replay(path, binary=None):
    raw = path.read_bytes()
    d = load(raw)
    baseline = load((BENCH/"batch-242-fresh-client-plan-raw.json").read_bytes())
    native = ROOT/"experiments/quantized/two_stage_b251_cold_reply_plan_test.go"
    check((d["schema"],d["status"],d["timing_class"]) == ("mollu/batch-251/cold-reply-plan/v1","complete","accuracy_only"),
          "incomplete or incompatible B251 execution")
    check(sha256(native.read_bytes()).hexdigest() == SOURCE_HASH and valid_hash(d["binary_sha256"]) and
          valid_hash(d["source_revision"],40) and sha256(payload()).hexdigest() == d["overlay_sha256"], "source or overlay binding changed")
    if binary:
        check(sha256(binary.read_bytes()).hexdigest() == d["binary_sha256"], "different native executable")
    check(d["model_sha256"] == baseline["model_sha256"] == sha256((BENCH/"batch-046-learned-two-stage-model.json").read_bytes()).hexdigest()
          and d["fixture_sha256"] == baseline["fixture_sha256"] == sha256((BENCH/"batch-047-columns-fixture.json").read_bytes()).hexdigest(),
          "model or confirmation fixture changed")
    std, bgv = baseline["rows"]
    check((std["profile"],bgv["profile"]) == ("std-n4096-two-drops","bgv-100-early-packed") and d["q"] == bgv["q"] and
          d["std_public_digest"] == std["public_digest_before"] == std["public_digest_after"] and
          d["bgv_public_digest"] == bgv["public_digest_before"] == bgv["public_digest_after"], "public plan identity changed")
    q, t = d["q"], d["plaintext_modulus"]
    check(q == [1125899906826241,33538049,33292289] and t == 147457, "BGV literal changed")
    check(d["q0_primitive_generator"] == 22 and d["t_primitive_generator"] == 10, "reply generator changed")
    direct = direct_oracle(q,t,d["q0_primitive_generator"],d["t_primitive_generator"])
    check(d["transparent_checked_slots"] == sum(a["slots"] for a in direct) and d["unsupported_material_rejected"] == 7,
          "boundary checks incomplete")
    check(d["exact_hidden_frame_and_scores"] is True and d["private_client_buffers"] is True and d["passed"] is True,
          "encrypted or ownership gate failed")
    check(d["reply_constructor_subrings"] == {"original_q_t_qmul":[1,1,1],"narrow_q_t_qmul":[1,0,0]} and
          d["native_encoder_constructors_per_bgv_client"] == [2,1], "incorrect constructor accounting")
    check(len(d["observations"]) == 2, "confirmation pair incomplete")
    for j,(actual,base) in enumerate(zip(d["observations"],bgv["observations"],strict=True)):
        check((actual["client"],actual["cohort"],actual["score_count"]) == (j,f"confirmation{j}",5120) and
              actual["score_gate"] == base["score_gate"] == {"max_absolute_error":0,"max_paired_complex_error":0,
              "wrong_rounded_scores":0,"passed":True,"finite":True} and actual["hidden_passed"] is True and
              actual["hidden_error"] == 0 and actual["released_exact_scores"] is True, "inherited BGV numerical gate changed")
        check(actual["request_bytes"] == base["request_bytes"] == 6553632 and actual["reply_bytes"] == base["reply_bytes"] == 256032
              and valid_hash(actual["request_sha256"]) and valid_hash(actual["reply_sha256"])
              and actual["reply_sha256"] == actual["repeat_reply_sha256"], "encrypted transaction geometry or reuse changed")
    for key in ("request_sha256","reply_sha256"):
        check(len({ob[key] for ob in d["observations"]}) == 2, "duplicated client transaction")
    return {"schema":"mollu/batch-251/cold-reply-plan-replay/v1", "raw_sha256":sha256(raw).hexdigest(), "passed":True,
            "direct_decode_reference":direct, "compiled_revision":d["source_revision"], "native_wire_bytes":6809664,
            "sampled_clients":2, "exact_scores_checked":10240, "native_q0_t_qmul_subrings":d["reply_constructor_subrings"],
            "native_encoder_constructors_per_bgv_client":[2,1], "timing_class":"accuracy_only"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw",type=Path,default=BENCH/(STEM+"-raw.json"))
    parser.add_argument("--binary",type=Path)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = replay(args.raw,args.binary)
    out = json.dumps(result,sort_keys=True,indent=2)+"\n"
    if args.verify:
        check(out == (BENCH/(STEM+"-replay.json")).read_text(),"B251 deterministic replay differs")
        print("B251 source, arithmetic and encrypted transaction receipt match")
    else:
        print(out,end="")


if __name__ == "__main__":
    main()
