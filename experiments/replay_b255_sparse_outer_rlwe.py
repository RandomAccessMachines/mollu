"""Check the frozen B255 outer-prefix differential and its measured-source binding."""

import argparse
import json
from math import gcd, prod
from pathlib import Path

from .b255_outer_overlay import payload
from .execution_provenance import file_sha256, is_digest, require, sha256, strict_json
from .stories_nibble_table_fold import prime64


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
STEM = "batch-255-sparse-outer-rlwe"
SOURCE_SHA = "0947ddbec002557ab335381a13b8e12ff7cd8f91ef2802e2334da8f0aee826d9"


def verify(path, binary=None):
    encoded = path.read_bytes()
    d = strict_json(encoded)
    b251 = strict_json((BENCH/"batch-251-cold-reply-plan-raw.json").read_bytes())
    driver = ROOT/"experiments/quantized/two_stage_b255_sparse_outer_rlwe_test.go"
    require((d["schema"],d["status"],d["timing_class"]) == ("mollu/batch-255/sparse-outer-rlwe/v1","complete","accuracy_only") and
            all(d[k] is True for k in ("passed","own_candidate_issuance","exact_hidden_and_reply")), "B255 incomplete or failed")
    require(d["overlay_sha256"] == sha256(payload()) and file_sha256(driver) == SOURCE_SHA and
            is_digest(d["source_revision"],40) and is_digest(d["binary_sha256"]), "B255 measured source mismatch")
    if binary:
        require(file_sha256(binary) == d["binary_sha256"], "B255 executable differs")
    require(d["model_sha256"] == b251["model_sha256"] == file_sha256(BENCH/"batch-046-learned-two-stage-model.json") and
            d["fixture_sha256"] == b251["fixture_sha256"] == file_sha256(BENCH/"batch-047-columns-fixture.json") and
            d["public_plan_digest"] == b251["bgv_public_digest"], "B255 changed public model, fixture or plan")
    n, width, q, t = 4096, 512, d["q"], d["t"]
    require(q == b251["q"] and t == b251["plaintext_modulus"] and prime64(t) and 16 <= t <= q[0] and t%(2*n) == 1 and
            all(prime64(p) and gcd(p,t) == 1 and p%(4*n) == 1 for p in q), "B255 realized split or coprimality contract failed")
    require(d["hidden_scale"] == pow(q[-1],-1,t), "B255 did not audit the actual hidden scale")
    full_qmul = ((prod(q)).bit_length()+12+60)//61
    require(d["outer_constructor_subrings"] == {"original_q_t_qmul":[len(q),1,full_qmul],
            "specialized_q_t_qmul":[len(q),0,0]}, "B255 constructor accounting mismatch")
    require(d["input_exact_coefficients"] == 2*n*sum(range(1,len(q)+1)) and d["input_decoded_slots"] == 2*width*len(q) and
            d["rejected_invalid_profiles"] == 6, "B255 exact prefix or rejected-profile checks missing")
    require(len(d["observations"]) == 2, "B255 own-client comparison incomplete")
    for i,(base,o) in enumerate(zip(b251["observations"],d["observations"],strict=True)):
        require((o["client"],o["cohort"],o["score_count"]) == (i,f"confirmation{i}",5120) and o["score_count"] == base["score_count"] and
                o["score_gate"] == base["score_gate"] and o["hidden_error"] == 0 and o["hidden_passed"] is True and
                o["released_exact_scores"] is True and o["request_bytes"] == base["request_bytes"] == 6553632 and
                o["reply_bytes"] == base["reply_bytes"] == 256032, "B255 exact classifier gate or wire changed")
        require(is_digest(o["request_sha256"]) and is_digest(o["reply_sha256"]) and o["repeat_reply_sha256"] == o["reply_sha256"],
                "B255 paired reply equality evidence incomplete")
    for k in ("request_sha256","reply_sha256"):
        require(len({o[k] for o in d["observations"]}) == 2, "B255 fresh client identities reused")
    return {"schema":"mollu/batch-255/sparse-outer-rlwe-replay/v1","timing_class":"accuracy_only","raw_sha256":sha256(encoded),
            "outer_degree":n,"message_degree":width,"clear_stride":n//width,"t":t,"q":q,
            "input_coefficients":d["input_exact_coefficients"],"input_decoded_slots":d["input_decoded_slots"],
            "removed_outer_t_and_qmul_subrings":[1,full_qmul],"rejected_invalid_profiles":d["rejected_invalid_profiles"],
            "own_client_requests":len(d["observations"]),"exact_scores":10240,"complete_native_wire_bytes":6809664,"passed":True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw",type=Path,default=BENCH/(STEM+"-raw.json"))
    parser.add_argument("--binary",type=Path)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = verify(args.raw,args.binary)
    out = json.dumps(result,sort_keys=True,indent=2)+"\n"
    if args.verify:
        require(out == (BENCH/(STEM+"-replay.json")).read_text(), "B255 archive replay differs")
        print("B255 source-bound differential and constructor accounting match")
    else:
        print(out,end="")


if __name__ == "__main__":
    main()
