"""Recompute B249 head/feature support, all-slot accuracy, and key and frame bytes."""

import argparse
import base64
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.replay_b247_direct_prepared_ckks import FIXTURE_SHA256, check, load, prepared_references, valid_hash
from experiments.stories_b219_small_field_receiver import fixture_bytes
from experiments.stories_nibble_table_fold import prime64


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
STEM = "batch-249-ckks-rms-energy"
N, SLOTS = 16384, 8192
Q = [36028797017456641, 9007199253921793]
P = [9007199252840449]
B170_SHA = "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
SOURCE_SHA = "40a6bbf4c91beb6d39fe06e673b8d88cc8cacfc03646a5aba10d81429e907b3c"
ENERGY_SCALE = Fraction(7*2**102,Q[-1])
GATE = Fraction(1,2000)


def layout(heads):
    size = 32*64*heads
    for i in range(size):
        q, f = i%32, i//32%64
        check({(i+2048*h)%size for h in range(heads)} == {q+32*(f+64*h) for h in range(heads)}, "head fold crossed a feature")
        check({((i+32*r)%size)//32%64 for r in range(64)} == set(range(64)), "feature fold missed a feature")
        check(all((i+32*r)%size%32 == q for r in range(64)), "feature fold crossed a query")


def references(fixture, archive):
    rows, word_hash, _, _ = prepared_references(fixture)
    a, b = zip(*[(x,Fraction(y)+Fraction(z)) for x,y,z,_,_ in rows], strict=True)
    model_energy = [Fraction(r["model_energy"]) for r in archive["pairs"]]
    check([r["tokens"] for r in fixture["rows"]] == [r["tokens"] for r in archive["pairs"]], "model roster changed")
    def squared(v):
        return [sum(x*x for x in v[q*64:(q+1)*64]) for q in range(32)]
    sa, sb = squared(a), squared(b)
    eps = Fraction(1,100000)
    check(all(abs(x/64+eps-y) <= y*Fraction(256,2**52) for x,y in zip(sb,model_energy,strict=True)),
          "archived model energy differs from independently reconstructed residual")
    ca, cb = ([(x+64*eps-9)/7 for x in row] for row in (sa,sb))
    check(max(sa) < Fraction(Q[0]//2*Q[1],2**102)/2,
          "clear staged energy headroom changed")
    return word_hash, (a,b), (ca,cb), max(sa), max(abs(x-y) for x,y in zip(ca,cb,strict=True))


def check_stage(d, ref, energy):
    level, scale = (0,math.log2(float(ENERGY_SCALE))) if energy else (1,51)
    check((d["level"],d["slots"]) == (level,SLOTS) and abs(d["log2_scale"]-scale) <= 2*math.ulp(float(scale)), "stage metadata mismatch")
    raw = base64.b64decode(d["slot_components_le"],validate=True)
    check(len(raw) == 16*SLOTS, "stage has missing decoded slots")
    a, b = ref
    worst = [0,0]
    lo, hi, imaginary = math.inf, -math.inf, 0
    passed = True
    for i,(x,y) in enumerate(struct.iter_unpack("<dd",raw)):
        if not math.isfinite(x) or not math.isfinite(y):
            passed = False
            continue
        q, f = i%32, i//32%64
        j = q if energy else q*64+f
        xx, yy = Fraction(x), Fraction(y)**2
        for k, ref_y in enumerate((a[j],b[j])):
            sq = (xx-ref_y)**2 + yy
            worst[k] = max(worst[k],sq)
            passed = passed and sq <= GATE**2
        lo, hi, imaginary = min(lo,x), max(hi,x), max(imaginary,abs(y))
        passed = passed and (not energy or -1 < x < 1)
    check(passed != bool(d.get("failure")), "native and independent stage gates disagree")
    if lo != math.inf:
        check((lo,hi,imaginary) == (d["minimum_real"],d["maximum_real"],d["maximum_abs_imag"]), "slot extrema disagree")
        for sq,k in zip(worst,("max_complex_exact_prepared_error","max_complex_model_error"),strict=True):
            check(abs(math.sqrt(sq)-d[k]) <= 8e-15, "native model/error summary differs from independently computed slots")
    return passed, {"complex_prepared_error": d["max_complex_exact_prepared_error"], "complex_model_error": d["max_complex_model_error"],
                    "max_abs_imaginary": imaginary, "level": level, "log2_scale": d["log2_scale"], "decoded_sha256": sha256(raw).hexdigest()}


def check_wire(w, name, components, primes, headers, hashes):
    native = 8*N*len(primes)*components
    tight = N*sum((q-1).bit_length() for q in primes)*components//8
    check((w["name"],w["native_coefficient_bytes"],w["tight_coefficient_bytes"],w["native_bytes"],w["tight_with_native_headers_bytes"]) ==
          (name,native,tight,native+headers,tight+headers), f"incorrect wire geometry {name}")
    check(valid_hash(w["sha256"]) and w["sha256"] not in hashes, f"reused or invalid wire identity {name}")
    hashes.add(w["sha256"])


def audit_wire(d, hashes):
    check(len(d["request"]) == 3, "prepared request manifest incomplete")
    for w, name in zip(d["request"],("gain","difference","merged_mean_skip"),strict=True):
        check_wire(w,name,2,Q,334,hashes)
    check_wire(d["residual_frame"],"real_residual",2,Q,334,hashes)
    check_wire(d["energy_frame"],"rms_energy_coordinate",2,Q[:1],318,hashes)
    keys = d["evaluation_keys"]
    roster = [("shared_relinearization",0,1,2,160),("rotate_2048",pow(5,2048,2*N),1,1,176),
              ("rotate_4096",pow(5,4096,2*N),1,1,176),("conjugate",2*N-1,1,1,176)]
    roster.extend((f"rotate_{k}",pow(5,k,2*N),0,1,112) for k in (32,64,128,256,512,1024))
    for actual,(name,g,level,uses,headers) in zip(keys,roster,strict=True):
        rows = level+1
        check((actual["galois_element"],actual["q_level"],actual["p_level"],actual["rows"],actual["uses"]) ==
              (g,level,0,rows,uses), f"incorrect key closure {name}")
        w = actual["seeded_wire"]
        check_wire(w,name,rows,Q[:rows]+P,headers,hashes)
        expanded_headers = headers-32+rows*(32+8*level)
        check(actual["expanded_coefficient_bytes"] == 2*w["native_coefficient_bytes"] and
              actual["expanded_native_bytes"] == 2*w["native_coefficient_bytes"]+expanded_headers,
              f"incorrect expanded key accounting {name}")
    def bytes_of(ws):
        return [sum(w[k] for w in ws) for k in ("native_bytes","tight_with_native_headers_bytes")]
    ws = [k["seeded_wire"] for k in keys]
    energy = d["request"]+[d["energy_frame"]]
    both = energy+[d["residual_frame"]]
    return {"columns":["native_bytes","tight_payload_with_native_headers_model"], "seeded_keys":bytes_of(ws),
            "expanded_key_coefficient_bytes":sum(k["expanded_coefficient_bytes"] for k in keys),
            "request":bytes_of(d["request"]), "energy_only_reply":bytes_of([d["energy_frame"]]),
            "residual_frame":bytes_of([d["residual_frame"]]), "energy_only_first":bytes_of(ws+energy),
            "energy_only_recurrent":bytes_of(energy), "both_state_first":bytes_of(ws+both), "both_state_recurrent":bytes_of(both)}


def audit(path, binary, fixture):
    raw = path.read_bytes()
    d = load(raw)
    source = ROOT / "experiments/quantized/stories_b249_ckks_rms_energy_test.go"
    check(sha256(source.read_bytes()).hexdigest() == SOURCE_SHA and valid_hash(d["source_revision"],40) and
          valid_hash(d["binary_sha256"]), "source or executable identity mismatch")
    if binary:
        check(sha256(binary.read_bytes()).hexdigest() == d["binary_sha256"], "native binary mismatch")
    check((d["schema"],d["status"],d["timing_class"],d["ring_degree"],d["slots"],d["q"],d["p"],d["public_key_bytes"]) ==
          ("mollu/batch-249/ckks-rms-energy/v1","complete","accuracy_only",N,SLOTS,Q,P,0), "incompatible B249 receipt")
    a = fixture.read_bytes() if fixture else fixture_bytes()
    b = (BENCH / "batch-170-residual-rms-fixture.json").read_bytes()
    check(sha256(a).hexdigest() == d["fixture_sha256"] == FIXTURE_SHA256 and sha256(b).hexdigest() == d["b170_sha256"] == B170_SHA,
          "public input fingerprint mismatch")
    h, res, energy, ideal_sum, dz = references(load(a),load(b))
    check(h == d["clear_f46_sha256"], "clear dyadic input changed")
    layout(4)
    layout(8)
    hashes = set()
    result = []
    check(1 <= len(d["draws"]) <= 2, "incorrect number of draws")
    for i, draw in enumerate(d["draws"]):
        check(draw["draw"] == i and (i == 0 or result[0]["passed"]), "frozen stopping rule violated")
        r, dr = check_stage(draw["residual"],res,False)
        e, de = check_stage(draw["energy"],energy,True)
        check(draw["passed"] is (r and e), "draw decision differs")
        result.append({"draw":i,"passed":r and e,"residual":dr,"energy":de,"cost":audit_wire(draw,hashes)})
    passed = len(result) == 2 and result[-1]["passed"]
    check(passed is d["passed"] and (len(result) == 2 or not result[0]["passed"]), "batch decision differs")
    cq, cp = [Q[0], P[0]], [9007199252119553]
    check(all(prime64(q) and q%(4*N) == 1 for q in cq+cp), "CI modeled prime is incompatible")
    check([(q-1).bit_length() for q in cq+cp] == [(q-1).bit_length() for q in Q+P], "CI tight widths differ")
    return {"schema":"mollu/batch-249/ckks-rms-energy-replay/v1", "raw_sha256":sha256(raw).hexdigest(),
            "exact_ideal_square_sum_peak":str(ideal_sum), "exact_model_to_prepared_energy_coordinate_peak":str(dz),
            "energy_scale_exact":str(ENERGY_SCALE), "independently_audited_native_draws":result,"passed":passed,
            "unpaired_ci_model":{"physical_ring_degree":N,"real_slots":N,"q":cq,"p":cp,
                "head_shifts":[2048,4096,8192], "energy_shifts":[32,64,128,256,512,1024],
                "energy_scale_exact":str(Fraction(7*2**100,cq[-1])),"executed":False}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw",type=Path,default=BENCH/(STEM+"-raw.json"))
    parser.add_argument("--fixture",type=Path)
    parser.add_argument("--binary",type=Path)
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--require-admission",action="store_true")
    args = parser.parse_args()
    result = audit(args.raw,args.binary,args.fixture)
    out = json.dumps(result,sort_keys=True,indent=2)+"\n"
    if args.verify:
        check(out == (BENCH/(STEM+"-replay.json")).read_text(),"B249 replay differs from its archive")
        print("B249 all-slot accuracy and key/frame geometry match")
    else:
        print(out,end="")
    if args.require_admission and not result["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
