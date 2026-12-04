"""Replay exact parameters and selected floating B268 coefficient screens."""

import argparse
import cmath
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
import math
from pathlib import Path

from experiments.projected_trace_storage_screen import prime64
from experiments.replay_b247_direct_prepared_ckks import FIXTURE_SHA256, check, load, valid_hash
from experiments.replay_b249_ckks_rms_energy import B170_SHA, references
from experiments.stories_b219_small_field_receiver import fixture_bytes


N = 8192
Q0, Q1, P0 = 36028797017456641, 9007199253921793, 9007199252840449
ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "experiments/quantized/stories_b268_refresh_screen_test.go"
SPEC = ROOT / "research/batches/268-stock-refresh-screen-spec.md"
STEM = "batch-268-stock-refresh-screen"
GATE = 5e-4


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def cheb(xs, x):
    # Clenshaw recurrence, independent of the forward recurrence in Go.
    a = b = 0
    for c in reversed(xs[1:]):
        a, b = c+2*x*a-b, a
    return xs[0]+x*a-b


def eval_mod(row, cos, inv, phase, carry, sqrt=None):
    one = type(phase)(1)
    x = (phase+carry-one/4)/int(row["k"])
    y = cheb(cos,x)
    alpha = row["sqrt_2pi"] if sqrt is None else sqrt
    for _ in range(row["literal"]["double_angles"]):
        alpha *= alpha
        y = 2*y*y-alpha
    z = 0
    for c in reversed(inv):
        z = z*y+c
    return z


def close(x, y, label, coeff=False):
    # Float replay with another recurrence, not an approximation certificate.
    absolute = 4e-10 if coeff else 4e-13
    check(math.isfinite(x) and math.isfinite(y) and math.isclose(x,y,rel_tol=2e-11,abs_tol=absolute),label)


def diag_counts(factors, encode):
    depth = sum(map(len, factors))
    layer_groups = len(range(12))//depth
    check(layer_groups*depth == 12,"unexpected FFT factor lengths")
    result = []
    for i in range(depth):
        start = 12-(i+1)*layer_groups if encode else i*layer_groups
        shifts = [(-2**s,0,2**s) for s in range(start,start+layer_groups)]
        modulo = 4096
        if not encode and i == 0:
            shifts.append((0,4096))
            modulo *= 2
        result.append(len({sum(xs)%modulo for xs in product(*shifts)}))
    return result


def audit_geometry(row, suffix):
    if not row["admissible_constructor"]:
        check("exhausted" in row["error"],"unexpected constructor rejection")
        return None
    g, p = row["geometry"], row["polynomial"]
    q, basis = row["q"], row["p"]
    moduli = q+basis
    check(q[:g["retained_q_level"]+1]==suffix[:g["retained_q_level"]+1]
          and len(set(moduli))==len(moduli) and all(x%32768==1 and prime64(x) and x.bit_length()<=61 for x in moduli),
          "changed exact prefix or generated prime")
    check(len(basis)==1 and (basis==[P0])==g["reuse_original_p0_value"],"wrong auxiliary bank")
    exact_qp = math.prod(moduli)
    check(exact_qp==int(row["qp_product"]) and row["within_classical_ternary_guide_430"]==(exact_qp<=2**430),"wrong ordinary exposure comparison")
    close(row["log2_qp"],math.log2(exact_qp),"misstated filtered log QP")
    stc = g["retained_q_level"] + len(g["stc_factorization"])
    depth = max(p["nominal_degree"],35).bit_length()+p["double_angles"]+p["inverse_degree"].bit_length()
    mod = stc+depth
    cts = mod+len(g["cts_factorization"])
    check((stc,mod,cts,len(q)-1)==(row["stc_q_level"],row["mod1_q_level"],row["cts_q_level"],cts),"wrong constructed active Q intervals")
    check((row["dense_to_sparse_q_cap"],row["sparse_to_dense_q_cap"],row["relin_q_cap"],
           row["ring_up_q_cap"],row["ring_down_q_cap"])==(0,cts,mod,0,1),"wrong bridge or ring capability")
    payload = lambda cap:16*(2*N)*(cap+1)*(cap+2)
    used = list(row["galois_caps"].values())
    check(all(0<=v["q_level"]<=cts for v in used),"invalid Q cap")
    total = sum(payload(k) for k in [0,cts,mod,0,1]+[v["q_level"] for v in used])
    check(total==row["capped_refresh_including_ring_switch_coefficients"],"wrong priced key coefficient arrays")
    for name, encode, top in (("cts",True,cts),("stc",False,stc)):
        count = diag_counts(g[name+"_factorization"],encode)
        check(count==row[name+"_diagonal_counts"] and row[name+"_prepared_coefficients_bytes"]==sum(count)*8*(2*N)*(top+2),
              "wrong structural diagonal price")
    return {"q":q,"p":basis,"log2_qp":row["log2_qp"],"capped_key_coefficients":total,"guide_only":row["within_classical_ternary_guide_430"],
            "output_q_level":g["retained_q_level"],"polynomial":p,"geometry":g["name"],"evalmod_scale_power":g["evalmod_scale_power"]}


def verify_words(r, archive, fixture):
    _, _, energy, _, _ = references(fixture,archive)
    # Model entries follow the full B170 native readout's stored target values.
    model = [(64*Fraction(x["model_energy"])-9)/7 for x in archive["pairs"]]
    e = [energy[0],model]
    scale = Fraction(7*2**102,Q1)
    comparisons = []
    for phase,(name,reference) in zip(r["polynomial_coefficient_model"], product(("shards","duet"),("prepared","model")), strict=True):
        period = 32 if name=="shards" else 16
        check((phase["layout"],phase["reference"],phase["ideal_periodic_slots"])==(name,reference,period),"wrong native repeat pattern")
        x = e[reference=="model"]
        values = list(map(float,x)) if name=="shards" else [complex(float(x[i]),float(x[i+16])) for i in range(16)]
        words = phase["strict_centered_coefficient_words"]
        stride = N//(2*period)
        check(len(words)==N and all(type(v) is int and abs(v)<Q0//2 and v%2==0 for v in words),"wrong centered doubled phase representation")
        # Compare to independent small-slot numerical DFT and leave the source's
        # exact integer array authoritative for sampled phase checks.
        angles = [pow(5,k,4*period) for k in range(period)]
        oracle = [sum((v*cmath.exp(-1j*math.pi*r*j/(2*period))).real for v,r in zip(values,angles,strict=True))/period
                  for j in range(2*period)]
        error = max(abs(float(Fraction(w,2)/scale)-(oracle[i//stride] if i%stride==0 else 0)) for i,w in enumerate(words))
        check(error<4e-14,"native encoder does not follow repeated chart reference")
        comparisons.append({"layout":name,"reference":reference,"binary64_dft_max_difference":error,
                            "native_normalized_radius":float(Fraction(max(map(abs,words)),Q0)),
                            "nonzero_off_ideal_support":sum(w!=0 for i,w in enumerate(words) if i%stride)})
    return comparisons


def verify_profile(row, phases, perturbance, amplitude):
    cos, inv = ([float(Fraction(x)) for x in row[key]] for key in ("cos_exact_dyadic","inverse_exact_dyadic"))
    actual = []
    for p, report in zip(phases,row["screens"],strict=True):
        ws = p["strict_centered_coefficient_words"]
        shape = Counter(ws)
        support = Counter(ws[::N//(2*p["ideal_periodic_slots"])])
        full, ideal, clean = 0,0,0
        for w,count in shape.items():
            cs, e = 0,0
            for carry, endpoint in product(range(-17,18),(-1,0,1)):
                x = w/Q0 + endpoint*perturbance
                residual = abs(eval_mod(row,cos,inv,x,carry)-row["qdiff"]*x)
                e = max(e,residual)
                if endpoint==0:
                    cs = max(cs,residual)
            full += count*e*amplitude
            ideal += support[w]*e*amplitude
            clean += count*cs*amplitude
        actual.append(full)
        for x,key in ((full,"whole_sampled_endpoint_sum"),(ideal,"ideal_periodic_sampled_endpoint_sum"),
                      (clean,"whole_sampled_center_sum")):
            close(x,report[key],key,coeff=True)
    maximum = max(actual)
    check((maximum<=GATE)==row["passes_finite_sampled_screen"],"pointwise cross-replay changes finite gate")
    close(maximum,row["maximum_full_endpoint_sum"],"whole sampled result",coeff=True)
    return maximum


def exact_witness(row, w, perturbance, amplitude):
    cos, inv = ([Fraction(x) for x in row[key]] for key in ("cos_exact_dyadic","inverse_exact_dyadic"))
    x = Fraction(w["centered_word"],Q0)+w["perturbation_sign"]*Fraction(perturbance)
    value = eval_mod(row,cos,inv,x,w["carry"],Fraction(row["sqrt_2pi"]))
    error = abs(value-Fraction(row["qdiff"])*x)*Fraction(amplitude)
    # The numerator/denominator can exceed Python's decimal conversion limit.
    # Floor/ceil to a dyadic interval before serializing.
    k = (error*2**40).__floor__()
    close(float(error),w["error_after_stc_amplitude"],"exact stock witness orientation")
    return {"witness":w,"exact_error_dyadic_enclosure":[str(Fraction(k,2**40)),str(Fraction(k+1,2**40))],"exceeds_scalar_gate":error>Fraction(1,2000)}


def replay(path,binary=None):
    r = load(path.read_bytes())
    check((r["schema"],r["status"])==("mollu/b268/stock-refresh-screen/v1","complete") and valid_hash(r["source"],40)
          and valid_hash(r["binary_sha256"]) and r["driver_sha256"]==sha(DRIVER) and r["spec_sha256"]==sha(SPEC),"wrong B268 executable or protocol")
    if binary:
        check(sha(binary)==r["binary_sha256"],"wrong native executable")
    archive = (ROOT/"benchmarks/batch-170-residual-rms-fixture.json").read_bytes()
    fixture = fixture_bytes()
    check((sha256(fixture).hexdigest(),sha256(archive).hexdigest())==(FIXTURE_SHA256,B170_SHA)==(r["fixture_sha256"],r["b170_sha256"]),"wrong B268 fixture")
    clear_checks = verify_words(r,load(archive),load(fixture))
    rows = r["profiles"]
    check([tuple(x["literal"][k] for k in ("nominal_degree","double_angles","inverse_degree")) for x in rows]==
          list(product((36,48,64),range(4),(0,3,5,7))),"wrong frozen polynomial roster")
    accepted = []
    for i,x in enumerate(rows):
        check(x["passes_finite_sampled_screen"]==(x["maximum_full_endpoint_sum"]<=GATE),"wrong numerical gate")
        check(tuple(map(Fraction,x["chebyshev_interval"]))==(-Fraction(18,2**x["literal"]["double_angles"]),
                                                               Fraction(18,2**x["literal"]["double_angles"])),"wrong actual Chebyshev interval")
        check(x["actual_polynomial_depth"]+x["actual_inverse_depth"]+x["literal"]["double_angles"]<=x["reserved_evalmod_depth"],"reserved depth too short")
        if x["passes_finite_sampled_screen"]:
            accepted.append(i)
    best = min(range(len(rows)),key=lambda i:(rows[i]["maximum_full_endpoint_sum"],rows[i]["reserved_evalmod_depth"],i))
    shallow = min((i for i,x in enumerate(rows) if x["literal"]["inverse_degree"]>0),key=lambda i:rows[i]["reserved_evalmod_depth"])
    check((best,shallow)==(r["selected_index"],r["lowest_depth_inverse_index"]),"wrong ranked selection")
    depth = min(rows[i]["reserved_evalmod_depth"] for i in accepted)
    check(depth==11 and Q0*Q1*2**335>2**442,"Q1 lower exposure scope changed")
    incumbent = next(i for i,x in enumerate(rows) if x["literal"]=={"nominal_degree":48,"double_angles":3,"inverse_degree":5})
    cheapest = min(accepted,key=lambda i:(rows[i]["reserved_evalmod_depth"],rows[i]["maximum_full_endpoint_sum"],i))
    perturbance, amp = r["principal_endpoint_perturbation"],r["after_stc_amplitude"]
    checks = {i:verify_profile(rows[i],r["polynomial_coefficient_model"],perturbance,amp) for i in [best,shallow,cheapest,incumbent]}
    witness = rows[shallow]["screens"][-1]["imaginary_mean_sector_witness"]
    geometries = [y for x in r["geometry"] if (y:=audit_geometry(x,r["residual_chain_q7"])) is not None]
    return {"raw_sha256":sha(path),"selected":best,"shallow":shallow,"lowest_depth_passing":cheapest,"b172_incumbent":incumbent,
            "finite_pass_indices":accepted,"cross_replayed_floating_worst_by_profile":checks,"clear_layout_checks":clear_checks,
            "lowest_depth_any_finite_pass":depth,"q1_strict_upper_guide":430,"all_finite_passing_q1_geometries_above_power":442,
            "low_depth_exact_reject_witness":exact_witness(rows[shallow],witness,perturbance,amp),"constructed_geometries":geometries}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw",type=Path,default=ROOT/"benchmarks"/(STEM+"-raw.json"))
    parser.add_argument("--binary",type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.raw,args.binary),indent=2,sort_keys=True,allow_nan=False))
