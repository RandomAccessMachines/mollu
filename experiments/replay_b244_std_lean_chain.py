"""Replay the fixed packed-CKKS screen and the public coefficient witnesses."""

import argparse
import cmath
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
STEM = "batch-244-std-lean-chain"
MODEL = BENCH / "batch-046-learned-two-stage-model.json"
FIXTURE = BENCH / "batch-047-columns-fixture.json"
REFERENCE = "std-n4096-two-drops"
PROFILES = {
    REFERENCE: ([288230376150876161, 8273921, 33538049], 83),
    "A": ([2251799813554177, 8273921, 33538049], 33),
    "B": ([1125899906826241, 8273921, 67043329], 39),
    "C": ([1125899906826241, 8273921, 133857281], 55),
}
GO_INPUTS = (
    "go.mod", "go.sum", "two_stage_b244_std_lean_test.go", "two_stage_b240_early_drop_test.go",
    "two_stage_b237_bgv_packed_phase_test.go", "two_stage_packed_reply_test.go",
    "two_stage_columns_test.go", "two_stage_transport_test.go", "two_stage_half_ring_test.go",
    "two_stage_transaction_test.go", "stories_ffn_field_jet_test.go", "stories_protected_carrier_test.go",
    "circuit_ckks_test.go",
)
BUDGET = 6809664
SLOTS = 512


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def nonfinite(value):
    raise ValueError(f"nonfinite JSON token {value}")


def load(path):
    raw = path.read_bytes()
    return json.loads(raw, parse_constant=nonfinite), sha256(raw).hexdigest()


def valid_hash(value, length=64):
    return isinstance(value, str) and len(value) == length and all(c in "0123456789abcdef" for c in value)


def scales(q, multiplier):
    initial = Fraction(multiplier*(1 << 22))
    hidden = initial**2 / q[2]
    return initial, hidden, hidden**2 / q[1]


def wire(q):
    widths = [(v-1).bit_length() for v in q]
    return 32+65536*sum(widths), 32+5120*widths[0]


def pilot_scores(model, fixture):
    first, second = (model["model"][p] for p in ("first", "second"))
    cohort = fixture["cohorts"][0]
    rows = []
    for words in cohort["pixels"]:
        x = [(3*fixture["pixel_alphabet"].index(v)+8)//16 for v in words]
        hidden = [b-c+sum(w*y+e*(y-x[(i+1)%64])**2 for i,(w,e,y) in enumerate(zip(a,d,x,strict=True)))
                  for b,c,a,d in zip(first["bias"],first["centers"],first["linear"],first["edge"],strict=True)]
        s = [b+sum(w*y+p*y*y for w,p,y in zip(a,d,hidden,strict=True))
             for b,a,d in zip(second["bias"],second["linear"],second["square"],strict=True)]
        rows.append(s)
    check(sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest() == cohort["scores_sha256"],
          "public pilot scores differ from the B047 fixture")
    return rows


def signed_interval(z, lo, hi):
    return sorted((z*lo, z*hi))


def public_screen():
    model, _ = load(MODEL)
    fixture, _ = load(FIXTURE)
    centers = model["output_envelope"]["centers"]
    ext = model["fixture"]["hidden_extremal_cases"]
    plain = {"extrema": [ext[i%len(ext)]["scores"] for i in range(SLOTS)], "pilot": pilot_scores(model,fixture)}
    centered = {name: [[x-y for x,y in zip(row,centers,strict=True)] for row in rows] for name,rows in plain.items()}
    q, m = PROFILES[REFERENCE]
    _, _, final = scales(q,m)
    dc = Fraction(sum(row[7] for row in centered["pilot"]), SLOTS)
    check(dc == Fraction(11862638,512), "fixed pilot mean changed")
    permitted_q0 = max(b for b in range(1,61) if 64+65536*(b+48)+5120*b <= BUDGET)
    max_coeff = Fraction((1 << (permitted_q0-1))-1) / final
    check(permitted_q0 == 51 and dc-Fraction(1,4) > max_coeff, "fixed-scale canonical obstruction failed")

    # Post-freeze control: fixed integer offsets remove only DC terms. The
    # k=384 witness uses order-sixteen roots, bounded by rational arithmetic.
    extrema = centered["extrema"]
    X = [sum(row[8] for row in extrema[j::4]) for j in range(4)]
    Y = [sum(row[9] for row in extrema[j::4]) for j in range(4)]
    a, b = -X[0]+Y[1]+X[2]-Y[3], Y[0]+X[1]-Y[2]-X[3]
    r2_min, r2_max = Fraction(1414,1000), Fraction(1415,1000)
    check(r2_min**2 < 2 < r2_max**2, "sqrt(2) enclosure failed")
    cosine = (Fraction(923,1000),Fraction(924,1000))
    sine = (Fraction(382,1000),Fraction(383,1000))
    check(4*cosine[0]**2 < 2+r2_min and 2+r2_max < 4*cosine[1]**2 and
          4*sine[0]**2 < 2-r2_max and 2-r2_min < 4*sine[1]**2, "nested radical enclosure failed")
    lo = (min(signed_interval(a,*cosine))+min(signed_interval(b,*sine)))/SLOTS
    hi = (max(signed_interval(a,*cosine))+max(signed_interval(b,*sine)))/SLOTS
    check(hi < -max_coeff-Fraction(1,4), "the non-DC exact witness no longer excludes the fixed-scale family")
    min_q = 2*final*(-hi-Fraction(1,4))+1

    def means(rows):
        return [Fraction(sum(col),SLOTS) for col in zip(*rows,strict=True)]
    offsets = [round(x) for x in means(centered["pilot"])]
    rotation = [pow(5,i,4*SLOTS) for i in range(SLOTS)]
    roots = [cmath.exp(-2j*math.pi*i/(4*SLOTS)) for i in range(4*SLOTS)]
    descriptive = {}
    for name, rows in centered.items():
        cols = list(zip(*rows,strict=True))
        pairs = [list(map(complex,cols[i],cols[i+1])) for i in range(0,10,2)]
        peak = 0
        for k in range(1,SLOTS):
            weights = [roots[(i*k)%(4*SLOTS)] for i in rotation]
            for col in pairs:
                v = sum(a*b for a,b in zip(col,weights,strict=True))/SLOTS
                peak = max(peak,abs(v.real),abs(v.imag))
        # Whole-unit bins describe the double transform and do not certify it.
        descriptive[name] = {"non_dc_peak_unit_bin": [math.floor(peak),math.ceil(peak)],
                             "largest_dc_after_pilot_offsets": str(max(abs(x-y) for x,y in zip(means(rows),offsets,strict=True)))}
    return {"pilot_column7_imaginary_mean": str(dc), "largest_wire_eligible_q0_bits_with_fixed_drops": permitted_q0,
            "exact_centered_capacity_with_old_scale": str(max_coeff), "fixed_scale_q0_only_rejected": True,
            "post_freeze_public_mean_centering": {"fixed_pilot_offsets": offsets, "descriptive_fft": descriptive,
                "extrema_witness": {"pair": 4, "non_dc_index": 384, "grouped_integer_sums": [X,Y],
                                    "imaginary_interval": [str(lo),str(hi)],
                                    "minimum_surviving_prime_necessary": math.ceil(min_q),
                                    "minimum_surviving_prime_bits_necessary": math.ceil(min_q).bit_length()}}}


def score(data, paired):
    x, y = data["max_absolute_error"], data["max_paired_complex_error"]
    check(all(type(z) in (int,float) and math.isfinite(z) and z >= 0 for z in (x,y)) and
          type(data["finite"]) is bool and type(data["wrong_rounded_scores"]) is int and
          0 <= data["wrong_rounded_scores"] <= 5120 and (paired or y == 0), "invalid score gate")
    decision = data["finite"] and data["wrong_rounded_scores"] == 0 and max(x,y) <= 0.25
    check(data["passed"] is decision, "score gate has inconsistent decision")
    return decision


def audit_row(row, labels):
    q, multiplier = PROFILES[row["profile"]]
    request, reply = wire(q)
    check(row["q"] == q and row["p"] == [] and row["evaluation_key_bytes"] == 0, "wrong parameter or key exposure")
    check(all(abs(x-float(y)) <= 2*math.ulp(float(y))
              for x,y in zip(row["input_hidden_final_scales"],scales(q,multiplier),strict=True)), "realized scales differ")
    obs = row["observations"]
    check(tuple(o["batch"] for o in obs) == labels, "wrong cohorts")
    for o in obs:
        check((o["stage"],o["request_bytes"],o["packed_reply_bytes"],o["packed_transaction_bytes"],
               o["packed_phase_checks"]) == ("complete",request,reply,request+reply,8192) and
              o["original_reply_bytes"] == 32+25600*(q[0]-1).bit_length() and
              all(valid_hash(o[key]) for key in ("request_sha256","packed_reply_sha256")), "incomplete phase or frame observation")
        for key, i, degree in (("hidden_drop",2,2),("final_drop",1,4)):
            audit = o[key]
            check((audit["pre_level"],audit["post_level"],audit["dropped_prime"],audit["checked_phase_quotients"],
                   audit["checked_component_quotients"]) == (i,i-1,q[i],40960,40960*(degree+1)*i) and
                  0 <= audit["wrapped_phase_quotients"] <= 40960, "incomplete actual centered drop audit")
        public = o["public_range"]
        p = all(public[f"{stage}_public_coefficient_peak"] < public[f"{stage}_public_coefficient_radius"]
                for stage in ("hidden", "packed"))
        check(public["public_sample_range_fits"] is p and 0 <= o["packed_phase_wraps"] <= 8192 and
              math.isfinite(o["hidden_error"]) and 0 <= o["hidden_error"] and
              (o["hidden_passed"] is (o["hidden_error"] <= .25)), "invalid public or native range check")
        ordinary, packed = score(o["original_scores"],False), score(o["packed_scores"],True)
        check(o["qualified"] is (p and o["hidden_passed"] and ordinary and packed and
                                  o["packed_rounded_release_exact"] and request+reply <= BUDGET), "wrong candidate decision")
    return obs


def bind(data, mode, binary):
    check((data["schema"],data["status"],data["mode"],data["timing_class"]) ==
          ("mollu/batch-244/std-lean-chain/v1","complete",mode,"accuracy_only"), "incomplete run")
    check(valid_hash(data["source_revision"],40) and valid_hash(data["binary_sha256"]), "missing executable linkage")
    if binary is not None:
        check(sha256(binary.read_bytes()).hexdigest() == data["binary_sha256"], "wrong binary")
    check(data["model_sha256"] == sha256(MODEL.read_bytes()).hexdigest() and
          data["fixture_sha256"] == sha256(FIXTURE.read_bytes()).hexdigest(), "fixture or model changed")
    for name in GO_INPUTS:
        check(data["source_sha256"][name] == sha256((ROOT/"experiments/quantized"/name).read_bytes()).hexdigest(),
              f"compiled source changed: {name}")


def summary(obs):
    drops = [o[k] for o in obs for k in ("hidden_drop", "final_drop")]
    return {"cohorts": len(obs), "qualified": sum(o["qualified"] for o in obs),
            "hidden_passes": sum(o["hidden_passed"] for o in obs),
            "ordinary_passes": sum(o["original_scores"]["passed"] for o in obs),
            "packed_passes": sum(o["packed_scores"]["passed"] for o in obs),
            "packed_rounded_misses": sum(o["packed_scores"]["wrong_rounded_scores"] for o in obs),
            "packed_pair_errors": [o["packed_scores"]["max_paired_complex_error"] for o in obs],
            "component_drop_checks": sum(d["checked_component_quotients"] for d in drops),
            "phase_drop_checks": sum(d["checked_phase_quotients"] for d in drops),
            "phase_drop_wraps": sum(d["wrapped_phase_quotients"] for d in drops),
            "packed_phase_checks": sum(o["packed_phase_checks"] for o in obs),
            "packed_phase_wraps": sum(o["packed_phase_wraps"] for o in obs),
            "packed_transaction_bytes": obs[0]["packed_transaction_bytes"],
            "hidden_score_error_peak": max(o["hidden_error"] for o in obs)}


def replay(exploration, holdout, binary):
    control, _ = load(BENCH/"batch-240-bgv-early-drop-replay.json")
    check(control["holdout_admitted"] is True and control["holdout"]["packed_transaction_bytes"] == BUDGET,
          "incorrect B240 reference wire")
    raw, raw_hash = load(exploration)
    bind(raw,"explore",binary)
    check([(r["profile"],r["draw"]) for r in raw["rows"]] == [(p,0) for p in PROFILES], "exploratory roster changed")
    rows = {r["profile"]: audit_row(r,("extrema","pilot")) for r in raw["rows"]}
    check(len({o["request_sha256"] for r in rows.values() for o in r}) == 8, "request reuse")
    candidates = [(o[0]["packed_transaction_bytes"],j,p) for j,(p,o) in enumerate(rows.items()) if j and all(x["qualified"] for x in o)]
    pick = min(candidates,default=(None,None,""))[2]
    check(raw["selected_profile"] == pick and raw["holdout_passed"] is False, "frozen selection disagrees")
    result = {"schema":"mollu/batch-244/std-lean-chain-replay/v1","exploration_sha256":raw_hash,
              "public_screen":public_screen(), "B240_reference_wire_bytes":BUDGET, "selected_profile":pick,
              "exploration":{p:summary(o) for p,o in rows.items()}, "holdout_started":holdout is not None, "holdout_passed":False}
    check((holdout is not None) == bool(pick), "holdout prerequisite differs from the selection")
    if holdout is not None:
        d, hold_hash = load(holdout)
        bind(d,"holdout",binary)
        check(d["source_revision"] == raw["source_revision"] and d["binary_sha256"] == raw["binary_sha256"] and
              d["exploration_sha256"] == raw_hash and d["selected_profile"] == pick and
              [(r["profile"],r["draw"]) for r in d["rows"]] == [(pick,0),(pick,1)], "holdout lineage mismatch")
        obs = [o for r in d["rows"] for o in audit_row(r,("confirmation0","confirmation1"))]
        passed = all(o["qualified"] for o in obs)
        check(d["holdout_passed"] is passed, "holdout status inconsistent")
        result.update({"holdout":summary(obs), "holdout_sha256":hold_hash, "holdout_passed":passed})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--explore", type=Path, default=BENCH/(STEM+"-explore.json"))
    parser.add_argument("--holdout", type=Path, default=BENCH/(STEM+"-holdout.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay(args.explore,args.holdout if args.holdout.is_file() else None,args.binary)
    output = json.dumps(result,indent=2,sort_keys=True)+"\n"
    if args.verify:
        if output != (BENCH/(STEM+"-replay.json")).read_text():
            raise SystemExit("exact lean-chain replay differs from the archived result")
        print("Exact lean-chain replay matches the archived result")
    else:
        print(output,end="")


if __name__ == "__main__":
    main()
