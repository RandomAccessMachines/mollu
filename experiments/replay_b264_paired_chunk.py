"""Replay matched N8192 output contracts, material union and active key costs."""

import argparse
import base64
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import struct

from experiments.replay_b247_direct_prepared_ckks import FIXTURE_SHA256, check, load, valid_hash
from experiments.replay_b249_ckks_rms_energy import B170_SHA
from experiments.replay_b254_native_four_key_fold import parse_hex
from experiments.replay_b263_paired_head import exact_fixture
from experiments.stories_b219_small_field_receiver import fixture_bytes


N, Q, P = 8192, (36028797017456641, 9007199253921793), 9007199252840449
SLOTS = N//2
ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "experiments/quantized/stories_b264_paired_chunk_test.go"
ARMS = ("two_cut_duet_control", "paired_shards")
FEATURE_UNITS = (1, 2, 4, 4, 4, 16, 16, 16)


def ideal_layout():
    # The signed monomial's square acts uniformly over the selected complex roots.
    check((2*(3*N//4))//N == 1 and (2*(3*N//4))%N == N//2, "wrong negacyclic square")
    check(all((2*(3*N//4)*pow(5, j,2*N))%(2*N) == 3*N//2 for j in range(SLOTS)), "wrong canonical square image")
    for stride in (16, 32):
        panel = stride*64
        for i in range(SLOTS):
            # Trace each head contribution and the offset through the head fold.
            origins = [(i+j*panel)%SLOTS for j in range(SLOTS//panel)]
            want = {i%panel+j*panel for j in range(SLOTS//panel)}
            check(set(origins) == want and sum(j < panel for j in origins) == 1, "incorrect head/offset fold")
            heads = [g//panel for g in origins]
            if stride == 32:
                heads += [h+2 for h in heads]
            check(Counter(heads) == Counter(range(4)), "head pair multiplicity")
            check({((i+j*stride)%SLOTS)%panel for j in range(64)} == set(range(i%stride,panel,stride)),
                  "feature fold crosses a query")


def wire(frame, name, primes, count, headers, seen):
    n = N*len(primes)*count*8
    tight = N*sum((q-1).bit_length() for q in primes)*count//8
    check((frame["name"],frame["native_coefficient_bytes"],frame["tight_coefficient_bytes"],frame["native_bytes"],
           frame["tight_with_native_headers_bytes"]) == (name,n,tight,n+headers,tight+headers), "wrong B264 serializer geometry")
    check(valid_hash(frame["sha256"]) and frame["sha256"] not in seen, "wrong or reused material identity")
    seen.add(frame["sha256"])
    return frame["native_bytes"]


def stage(state, name, refs, level, stride, start, complex_pair, seen):
    m = state["metadata"]
    scale = Fraction(2**51) if level else Fraction(7*2**102,Q[1])
    check((m["n"],m["slots"],m["level"],m["degree"],m["log_rows"],m["log_cols"],m["is_batched"],m["is_ntt"],m["is_montgomery"]) ==
          (N,SLOTS,level,1,0,12,True,True,False) and abs(parse_hex(m["scale_hex"])-scale) <= scale*Fraction(1,2**126),
          "wrong matched B264 output metadata")
    size = wire(state["frame"], name, Q[:level+1], 2, 334 if level else 318, seen)
    observation = state["decoded"]
    check((observation["level"],observation["slots"]) == (level,SLOTS) and not observation.get("failure")
          and abs(observation["log2_scale"]-math.log2(float(scale))) <= 2*math.ulp(51.0), "incomplete decoded stage")
    words = base64.b64decode(observation["slot_components_le"],validate=True)
    check(len(words) == 16*SLOTS, "truncated B264 slot data")
    worst, extrema = [Fraction(0)]*2, [math.inf,-math.inf,0]
    for i,(x,y) in enumerate(struct.iter_unpack("<dd",words)):
        check(math.isfinite(x) and math.isfinite(y), "nonfinite B264 output")
        if not level:
            check(-1 < x < 1 and (not complex_pair or -1 < y < 1), "outside B264 energy chart")
        extrema = [min(extrema[0],x),max(extrema[1],x),max(extrema[2],abs(y))]
        q, f = start+i%stride, i//stride%64
        k = q*64+f if level else q
        other = k+(16*64 if level else 16)
        for j,reference in enumerate(refs):
            yr = reference[other] if complex_pair else 0
            worst[j] = max(worst[j],(Fraction(x)-reference[k])**2+(Fraction(y)-yr)**2)
    check(all(e <= Fraction(1,2000)**2 for e in worst), "unqualified B264 error")
    check(extrema == [observation[k] for k in ("minimum_real","maximum_real","maximum_abs_imag")], "incorrect output extrema")
    errors = [math.sqrt(e) for e in worst]
    check(all(abs(e-observation[f"max_complex_{k}_error"]) <= 8e-15 for e,k in zip(errors,("exact_prepared","model"),strict=True)),
          "native and independent measures disagree")
    return {"bytes":size,"prepared_complex_error":errors[0],"model_complex_error":errors[1],"words_sha256":sha256(words).hexdigest()}


def key_geometry(draw, seen):
    g = lambda k: pow(5,k,2*N)
    order = [("relinearize",0,1,160),("conjugate",2*N-1,1,176)]
    order.extend((f"rotate_{s}",g(s),1,176) for s in (1024,2048))
    order.extend((f"rotate_{s}",g(s),0,112) for s in (16,32,64,128,256,512))
    sums = {}
    for key,(name,gal,level,header) in zip(draw["shared_union_keys"],order,strict=True):
        rows = level+1
        check((key["q_level"],key["p_level"],key["rows"],key["galois_element"]) == (level,0,rows,gal), "wrong realized union key")
        n = wire(key["seeded_wire"],name,Q[:level+1]+(P,),rows,header,seen)
        check(key["expanded_coefficient_bytes"] == 2*(n-header), "wrong loaded coefficient count")
        sums[gal] = (n,key["expanded_coefficient_bytes"])
    hashes = draw["expanded_bank_sha256"]
    check(set(hashes) == {k[0] for k in order} and len(set(hashes.values())) == len(order)
          and all(valid_hash(d) for d in hashes.values()), "invalid expanded bank identities")
    return sums


def arm_report(draw, name, key_sizes, res, energies, seen):
    arm = draw[name]
    check(arm["passed"], "B264 arm failed")
    shards = name == ARMS[1]
    stride = 32 if shards else 16
    g = lambda k: pow(5,k,2*N)
    high = [g(2048),2*N-1] if shards else [g(1024),g(2048),2*N-1]*2
    accesses = high+[g(stride*s) for s in FEATURE_UNITS]
    expected_relin = 2 if shards else 3
    check(arm["key_access"] == {"galois":accesses,"relinearizations":expected_relin}, "wrong actual stock key accesses")
    request = sum(wire(frame,f"request_{i}",Q,2,334,seen) for i,frame in enumerate(arm["request"]))
    check(len(arm["request"]) == 5, "wrong compact request roster")
    result = {"request_bytes":request,"residual":stage(arm["residual"],"residual",res,1,stride,0,not shards,seen),
              "energy":stage(arm["energy"],"energy",energies,0,stride,0,not shards,seen)}
    ready = arm.get("separate_ready_real_diagnostic",[])
    check(len(ready) == (0 if shards else 4), "wrong diagnostic ready-real roster")
    real_only = []
    for j,state in enumerate(ready):
        q, is_energy = divmod(j,2)
        k = "energy" if is_energy else "residual"
        real_only.append(stage(state,f"ready_{k}_{q}",energies if is_energy else res,1-is_energy,16,16*q,False,seen))
    result["ready_real_diagnostic"] = real_only
    recurrent = request+result["residual"]["bytes"]+result["energy"]["bytes"]
    union = {0,*accesses}
    check(union <= key_sizes.keys(), "incomplete manifest closure")
    result.update({"recurrent_bytes":recurrent,"shared_union_first_bytes":recurrent+sum(n for n,_ in key_sizes.values()),
                   "active_bank_first_bytes":recurrent+sum(key_sizes[g][0] for g in union),
                   "active_expanded_key_coefficients":sum(key_sizes[g][1] for g in union),"active_keys":len(union),
                   "q1_relin_accesses":expected_relin,"q1_galois_accesses":len(high),"q0_galois_accesses":len(FEATURE_UNITS)})
    if real_only:
        result["ready_real_recurrent_bytes"] = request+sum(s["bytes"] for s in real_only)
    return result


def replay(path, binary=None):
    payload = path.read_bytes()
    raw = load(payload)
    hi = ("mollu/batch-264/matched-paired-chunks/v1","complete","accuracy_only",N,SLOTS,list(Q),[P],0)
    check(tuple(raw[k] for k in ("schema","status","timing_class","ring_degree","slots","q","p","public_key_bytes")) == hi and raw["passed"],
          "incomplete or changed B264 campaign")
    check(valid_hash(raw["source_revision"],40) and valid_hash(raw["binary_sha256"]) and
          raw["driver_sha256"] == sha256(DRIVER.read_bytes()).hexdigest(), "changed source or binary identity")
    if binary is not None:
        check(raw["binary_sha256"] == sha256(binary.read_bytes()).hexdigest(), "wrong B264 executable")
    f = fixture_bytes()
    b170 = (ROOT / "benchmarks/batch-170-residual-rms-fixture.json").read_bytes()
    check(sha256(f).hexdigest() == FIXTURE_SHA256 == raw["fixture_sha256"] and
          sha256(b170).hexdigest() == B170_SHA == raw["b170_sha256"], "wrong B264 fixture hashes")
    words, res, energies = exact_fixture(load(f),load(b170))
    check(raw["clear_f46_sha256"] == words, "B264 clear reference changed")
    ideal_layout()
    seen, draws = set(), []
    for j,d in enumerate(raw["draws"]):
        check(d["draw"] == j and d["last_checkpoint"] == "complete" and tuple(d["order"]) == ARMS[j:]+ARMS[:j], "incorrect two-block order")
        sign_error = d["monomial_square_max_minus_i_error"]
        check(math.isfinite(sign_error) and 0 <= sign_error <= 1e-13 and d["monomial_coefficient_oracle_match"], "wrong native monomial probe")
        keys = key_geometry(d,seen)
        arms = {name:arm_report(d,name,keys,res,energies,seen) for name in ARMS}
        check(all(a["recurrent_bytes"] == 1706258 and a["shared_union_first_bytes"] == 4066914 for a in arms.values()),
              "matched native packet did not meet the frozen ledger")
        draws.append({"draw":j,"arms":arms,"monomial_square_error":sign_error,
                      "shared_expanded_key_coefficients":sum(e for _,e in keys.values())})
    check(len(draws) == 2, "two independent matched blocks required")
    return {"schema":"mollu/batch-264/matched-paired-chunks-replay/v1","compiled_source":raw["source_revision"],
            "raw_sha256":sha256(payload).hexdigest(),"draws":draws,"timing_class":"accuracy_only",
            "verified_physical_destinations_per_layout":SLOTS}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw",type=Path)
    parser.add_argument("--binary",type=Path)
    arguments = parser.parse_args()
    print(json.dumps(replay(arguments.raw,arguments.binary),indent=2,sort_keys=True,allow_nan=False))
