"""Exact planning screen for retaining a BGV limb on the score contrast branch."""

import argparse
from hashlib import sha256
import json
from math import prod
from pathlib import Path
from random import Random

from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b301_full_occupancy_bgv import (
    BENCH, JOINT, MODEL, N, Q, ROOT, T, FieldSlots, centered, cohort_inputs,
    digest, drop, physical_layer, pinned, product_exact,
)


SPEC = ROOT / "research/batches/308-retained-contrast-spec.md"
RECEIPT = BENCH / "batch-308-retained-contrast-scout.json"
B307_SHA = "bf86009086918ff6b4c8552257241e20dbd682e18feb5f2d9bfea62027c1f66c"
STRIDE = 16384
ZERO = [0]*N


def splitting_prime(lower, excluded):
    element = lower+(1-lower)%STRIDE
    while element < 2**61:
        if element not in excluded and prime64(element):
            return element
        element += STRIDE
    raise ValueError("no compatible prime below the word limit")


def prior_squared_phase(path):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == B307_SHA
    doc = json.loads(raw)
    assert doc["status"] == "complete" and len(doc["draws"]) == 4
    assert doc["ring_degree"] == N and tuple(doc["q"]) == Q and doc["corpus"] == "B301 archived public model fixtures and public synthetic rows"
    samples = []
    for row in doc["draws"]:
        assert row["prior_qualified"] and row["wrong_contrast_slots"] == 0
        words = [int(x) for x in row["contrast_centered_t_phase"]]
        square = product_exact(words,words,ZERO)
        assert [centered(x,Q[0]) for x in square] == [int(x) for x in row["square_centered_t_phase"]]
        samples.append(square)
    return doc["source_revision"], doc["quantized_digest"], samples


def sum_polynomials(rows):
    return [sum(xs) for xs in zip(*rows,strict=True)]


def rect_difference(vectors, offset, tag, modulus):
    difference = [x-y for x,y in zip(vectors[0],vectors[1],strict=True)]
    difference[0] += centered(offset*tag,T)
    return [centered(x,modulus) for x in difference]


def measure(vectors, tag, want, slots):
    got = list(zip(*(slots.decode(c,tag) for c in vectors),strict=True))
    return sum(a != b for row,x in zip(got,want,strict=True) for a,b in zip(row,x,strict=True))


def tensor_products(first_edges, second_columns, levels, has_square):
    return [3*first_edges*levels, 6*second_columns*(levels-1), 15*(levels-2) if has_square else 0]


def price(q, first_edges, second_columns):
    widths = [x.bit_length() for x in q]
    retain = widths[:-2]
    request = 32+64*2*N*sum(widths)//8
    scores = 32+10*5*N*widths[0]//8
    square = 32+9*N*sum(retain)//8
    products = tensor_products(first_edges,second_columns,len(q),True)
    return {"limb_widths":widths,"sum_wire_prime_bits":sum(widths),"qp":str(prod(q)),
            "request_bytes":request,"ten_q0_scores_bytes":scores,"extra_square_bytes":square,
            "total_if_square_transported":request+scores+square,
            "symmetric_tensor_limb_products":products,"tensor_limb_products_total":sum(products),
            "extra_keep_drop_degree_four_components":50 if len(q)>3 else 0,"evaluation_key_bytes":0}


def phase_arm(q, columns, first, joint, references, slots):
    retained = prod(q[:-2])
    centers = joint["envelope"]["centers"]
    first_high, first_edges = physical_layer(columns,1,first,"edge",first["centers"],True)
    hidden, hidden_drop = drop(first_high,q)
    hidden_tag = pow(q[-1],-1,T)
    high, second_columns = physical_layer(hidden,hidden_tag,joint["head"],"square",centers,False)
    scores, score_drop = drop(high,q[:-1])
    tag = hidden_tag**2*pow(q[-2],-1,T)%T
    expected_hidden = [x[0] for x in references]
    expected_joint = [x[1] for x in references]
    expected_difference = [x[2][0]-x[2][1] for x in references]
    expected_square = [centered(x*x,T) for x in expected_difference]
    u = rect_difference(scores,centers[0]-centers[1],tag,retained)
    square = product_exact(u,u,ZERO)
    square_words = [centered(x,retained) for x in square]
    wraps = [(a-b)//retained for a,b in zip(square,square_words,strict=True)]
    ready_scores = [[centered(x,q[0]) for x in row] for row in scores]
    reply_projection_errors = measure(ready_scores,tag,expected_joint,slots)
    if len(q)>3:
        lower, keep_drop = drop(scores,q[:-2])
        reply_drop_errors = measure(lower,tag*pow(q[1],-1,T)%T,expected_joint,slots)
    else:
        keep_drop, reply_drop_errors = None, reply_projection_errors
    info = {"q":q,"retained":str(retained),"hidden_errors":measure(hidden,hidden_tag,expected_hidden,slots),
            "retained_score_errors":measure(scores,tag,expected_joint,slots),
            "q0_reply_projection_errors":reply_projection_errors,"q0_reply_drop_errors":reply_drop_errors,
            "peak_contrast":max(map(abs,u)),"contrast_errors":sum(a!=b for a,b in zip(slots.decode(u,tag),expected_difference,strict=True)),
            "peak_squared_phase":str(max(map(abs,square))),"wraps":sum(x!=0 for x in wraps),
            "off_coset_wraps":sum(x%T!=0 for x in wraps),
            "square_errors":sum(a!=b for a,b in zip(slots.decode(square_words,tag**2%T),expected_square,strict=True)),
            "first_drop":hidden_drop,"second_drop":score_drop,"keep_drop":keep_drop,
            "costs":price(q,first_edges,second_columns)}
    return u, tag, ready_scores, info


def unremoved_carry_counterexample():
    low, divisor, t = 13, 5, 7
    full = low*divisor
    coeffs = [5,5]
    physical = t*sum(coeffs)
    u = centered(physical,full)
    k = (physical-u)//full
    assert k == 1 and all(c%divisor==0 for c in coeffs)
    valid, kept = u//divisor, centered(t*sum(c//divisor for c in coeffs),full)
    assert kept-valid == low and centered(kept,low) == valid and kept%t != valid%t
    return {"q0":low,"d1":divisor,"t":t,"secret":1,"components":coeffs,
            "source_centered_t_phase":u,"hidden_wrap_carry":k,"correct_drop_t_phase":valid,
            "unjustified_retained_limb_t_phase":kept}


def phase(components, secret_powers):
    errors = [product_exact(c,s,ZERO) if any(c) else ZERO
              for c,s in zip(components,secret_powers[:len(components)],strict=True)]
    return sum_polynomials(errors)


def tensor(components):
    out = [[0]*N for _ in range(2*len(components)-1)]
    for j,a in enumerate(components):
        for k in range(j,len(components)):
            b = components[k]
            if any(a) and any(b):
                products = product_exact(a,b,ZERO)
                multiplicity = 1 if j == k else 2
                out[j+k] = [u+multiplicity*v for u,v in zip(out[j+k],products,strict=True)]
    return out


def encode_mask_shape(u, auxiliary_components, powers, q):
    part = phase([ZERO,*auxiliary_components],powers)
    constant = [centered(x*pow(T,-1,q)-y,q) for x,y in zip(u,part,strict=True)]
    return [constant,*auxiliary_components]


def invariant(u, aux_components, powers, tag, wanted, slots):
    q = Q[0]
    components = encode_mask_shape(u,aux_components,powers,q)
    full = [T*x for x in phase(components,powers)]
    assert [centered(x,q) for x in full] == u
    k = [(x-y)//q for x,y in zip(full,u,strict=True)]
    assert [(a*q+b)%T for a,b in zip(k,u,strict=True)] == ZERO
    usq, uscale = product_exact(u,u,ZERO), product_exact(u,k,ZERO)
    kterm = product_exact(k,k,ZERO)
    tensor_words = tensor(components)
    assert [T**2*z for z in phase(tensor_words,powers)] == product_exact(full,full,ZERO)
    tag_out = tag*tag*pow(-q,-1,T)%T
    result = {}
    for kind, multiplier, outside, correction in (("coarse",1,T,T**2),("fine",T,1,T)):
        quotients, remainders = [], []
        for column in tensor_words:
            r = [centered(multiplier*x,q) for x in column]
            quo = [outside*((multiplier*v-w)//q) for v,w in zip(column,r,strict=True)]
            remainders.append(r)
            quotients.append(quo)
        rem_phase = phase(remainders,powers)
        numerator = [a-correction*b for a,b in zip(usq,rem_phase,strict=True)]
        assert all(x%q==0 for x in numerator)
        v = [h//q+2*z for h,z in zip(numerator,uscale,strict=True)]
        assert [T*x for x in phase(quotients,powers)] == [x+q*y for x,y in zip(v,kterm,strict=True)]
        assert all((q*x+y)%T==0 for x,y in zip(v,usq,strict=True))
        over = [centered(x,q) for x in v]
        got = slots.decode(over,tag_out)
        result[kind] = {"output_tag":tag_out,"peak_lifted_physical_phase":str(max(map(abs,v))),
                        "off_coset_wraps":sum((a-b)//q%T!=0 for a,b in zip(v,over,strict=True)),
                        "wrong_square_slots":sum(x!=y for x,y in zip(got,wanted,strict=True))}
    peak = max(abs(x) for row in tensor_words for x in row)
    return {"peak_integer_component_tensor":str(peak),"minimum_auxiliary_product_for_exact_centered_lift":str(2*peak//q+1),
            "peak_centered_input_u":max(map(abs,u)),"peak_hidden_phase_carry":max(map(abs,k)),
            "peak_2uk":str(2*max(map(abs,uscale))),"variants":result}


def replay(old_native):
    old_revision, input_digest, old_square = prior_squared_phase(old_native)
    model, joint = pinned(MODEL), pinned(JOINT)
    samples, references, _ = cohort_inputs(model["model"],joint)
    assert digest(samples) == input_digest
    slots = FieldSlots(N,T)
    columns = [slots.encode(x) for x in zip(*samples,strict=True)]
    excluded = set(Q)|{T}
    first = splitting_prime(2,excluded)
    second = splitting_prime(2,excluded|{first})
    third = splitting_prime(2,excluded|{first,second})
    assert (first,second,third) == (65537,114689,163841)
    peak = max(abs(x) for row in old_square for x in row)
    keep = splitting_prime(16*peak//Q[0]+1,excluded)
    assert Q[0]*keep//2 >= 8*peak
    head, hidden = joint["head"], model["model"]["first"]
    used_hidden = [i for i in range(10) if head["linear"][0][i] != head["linear"][1][i]
                   or head["square"][0][i] != head["square"][1][i]]
    input_columns = set()
    for i in used_hidden:
        input_columns.update(j for j,c in enumerate(hidden["linear"][i]) if c)
        for j,c in enumerate(hidden["edge"][i]):
            if c:
                input_columns.update((j,(j+1)%64))
    geometries = {"stock_q0":Q,"minimum_wire":(Q[0],third,first,second),
                  "same_drop_small":(Q[0],first,*Q[1:]),"same_drop_capacity8":(Q[0],keep,*Q[1:])}
    phases = {}
    for name,q in geometries.items():
        assert len(set(q))==len(q) and all(x%STRIDE == 1 and x!=T and prime64(x) for x in q)
        phases[name] = phase_arm(q,columns,model["model"]["first"],joint,references,slots)
    stock, tag, original_reply, _ = phases["stock_q0"]
    for name in ("same_drop_small","same_drop_capacity8"):
        u, actual_tag, projected, _ = phases[name]
        assert (u,actual_tag,projected) == (stock,tag,original_reply)
    literal_old_wraps = {}
    for name,q in geometries.items():
        active = prod(q[:-2])
        literal_old_wraps[name] = [sum(((x-centered(x,active))//active)%T!=0 for x in words) for words in old_square]
    rng = Random(308)
    secret = [rng.randrange(-1,2) for _ in range(N)]
    powers = [[1,*([0]*(N-1))]]
    for _ in range(8):
        powers.append(product_exact(powers[-1],secret,ZERO))
    q = Q[0]
    synthetic_aux = [[rng.randrange(-(q//2),q//2+1) for _ in range(N)] for _ in range(4)]
    stress = [u+T*2**24*rng.randrange(-1,2) for u in stock]
    expected = [centered((r[2][0]-r[2][1])**2,T) for r in references]
    assert slots.decode(stock,tag) == slots.decode(stress,tag)
    invariant_options = {"zero_mask":(stock,[ZERO]*4),"same_phase_masked":(stock,synthetic_aux),
                         "fixed_error_masked":(stress,synthetic_aux)}
    return {"schema":"mollu/b308-retained-contrast-scout/v1","spec_sha256":sha256(SPEC.read_bytes()).hexdigest(),
            "source_b307_revision":old_revision,"source_b307_sha256":B307_SHA,"input_digest":input_digest,
            "retained_rows":{name:entry[3] for name,entry in phases.items()},
            "contrast_dependencies":{"hidden_columns":used_hidden,"input_columns":sorted(input_columns)},
            "peak_b307_integer_square":str(peak),"capacity8_q0_keep_headroom_radius":str(Q[0]*keep//2),
            "literal_reuse_of_b307_phase_off_coset_wraps":literal_old_wraps,
            "same_drops_projected_q0_arrays_exact":True,
            "unremoved_divisor_counterexample":unremoved_carry_counterexample(),
            "invariant_quantizer_arms":{name:invariant(u,aux,powers,tag,expected,slots)
                                        for name,(u,aux) in invariant_options.items()}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--b307",type=Path,required=True)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(args.b307),indent=2,allow_nan=False)+"\n"
    if args.verify:
        assert result == RECEIPT.read_text(), "B308 scout receipt changed"
    else:
        print(result,end="")
