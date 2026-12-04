"""Public full-occupancy phase and packet replay for the two-stage classifier."""

import argparse
from hashlib import sha256
import json
from math import prod
from pathlib import Path

from experiments.periodic_state_screen import ntt, root_of_unity
from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b248_quadratic_prepared import centered, product_exact

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
SPEC = ROOT / "research/batches/301-full-occupancy-bgv-spec.md"
ARCHIVE = BENCH / "batch-301-full-occupancy-bgv.json"
N, T = 4096, 147457
Q = (1125899906826241, 33538049, 33292289)
CKKS_Q = (288230376150876161, 8273921, 33538049)
MODEL = ("batch-046-learned-two-stage-model.json",
         "ec17a8708505032fce8997bd49545f43a8a368ed646211d7a784197b653328ab")
JOINT = ("batch-046-joint-output-basis.json",
         "4327155670129975488ec7ec14388b421956bbc744898b64b5b0dd696c76bda6")
COHORTS = ("batch-047-columns-fixture.json",
           "b466a96d0d6c71b25a56dfe56b90324d768c94065c32c26b4320609d78a50da1")


def pinned(pair):
    path, digest = pair
    raw = (BENCH/path).read_bytes()
    assert sha256(raw).hexdigest() == digest
    return json.loads(raw)


def digest(value):
    return sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


class FieldSlots:
    """Natural odd-root NTT with the logical BGV row ordering (5^i, -5^i)."""

    def __init__(self, n, t, root=None):
        self.n, self.t = n, t
        self.psi = root_of_unity(t, n) if root is None else root
        self.twist = [pow(self.psi, j, t) for j in range(n)]
        self.untwist = [pow(self.psi, -j, t)*pow(n,-1,t)%t for j in range(n)]
        powers = [pow(5,i,2*n) for i in range(n//2)]
        self.order = [(x-1)//2 for x in powers]+[(2*n-x-1)//2 for x in powers]
        assert set(self.order) == set(range(n))

    def encode(self, values):
        spectrum = [0]*self.n
        for j,value in zip(self.order,values,strict=True):
            spectrum[j] = value%self.t
        twisted = ntt(spectrum,pow(self.psi,-2,self.t),self.t)
        return [centered(x*w,self.t) for x,w in zip(twisted,self.untwist,strict=True)]

    def decode(self, polynomial, scale=1):
        spectrum = ntt([a*w%self.t for a,w in zip(polynomial,self.twist,strict=True)],
                       self.psi**2%self.t,self.t)
        inv = pow(scale,-1,self.t)
        return [centered(spectrum[j]*inv,self.t) for j in self.order]


def check_small_ring(large):
    small = FieldSlots(8,17)
    a = [0,-2,1,0,-1,2,0,4]
    b = [2,0,1,1,-1,8,-7,0]
    direct = [0]*8
    for i,x in enumerate(a):
        for j,y in enumerate(b):
            direct[(i+j)%8] += x*y*(-1 if i+j>=8 else 1)
    assert direct == product_exact(a,b,[0]*8)
    assert small.decode(direct) == [centered(x*y,17) for x,y in zip(small.decode(a),small.decode(b),strict=True)]

    subring = FieldSlots(512,T,pow(large.psi,8,T))
    sparse_values = list(range(512))
    words = [0]*N
    words[::8] = subring.encode(sparse_values)
    actual = large.decode(words)
    # Every full root restricts to exactly one small root, with eight repeats.
    root_to_value = dict(zip(subring.order,sparse_values,strict=True))
    assert actual == [root_to_value[j%512] for j in large.order]
    assert all(actual.count(x) == 8 for x in sparse_values)


def point_layer(values, weights, quadratic, centers, edges):
    terms = [(x-values[(i+1)%len(values)])**2 if edges else x*x
             for i,x in enumerate(values)]
    return [
        bias-center+sum(w*x for w,x in zip(linear,values,strict=True))
        +sum(w*x for w,x in zip(square,terms,strict=True))
        for bias,center,linear,square in zip(weights["bias"],centers,weights["linear"],
                                                  weights[quadratic],strict=True)
    ]


def cohort_inputs(model, joint):
    archive = pinned(COHORTS)
    assert archive["model_file_sha256"] == MODEL[1]
    symbols = archive["pixel_alphabet"]
    rows = []
    references = []
    prepared = []
    for name in ("confirmation","pilot"):
        cohort = next(c for c in archive["cohorts"] if c["name"]==name)
        features = [[(3*symbols.index(c)+8)//16 for c in pixels] for pixels in cohort["pixels"]]
        rows.extend(features)
        prepared.append((cohort,len(features)))
    real_count = len(rows)
    assert real_count == 1536
    for i in range(real_count,N):
        raw = sha256(b"mollu/b301/stress/v1"+i.to_bytes(8,"little")).digest()[:16]
        rows.append([(byte>>shift)&3 for byte in raw for shift in (0,2,4,6)])

    first, second = model["first"],model["second"]
    centers = joint["envelope"]["centers"]
    for values in rows:
        hidden = point_layer(values,first,"edge",first["centers"],True)
        scores = point_layer(hidden,second,"square",[0]*10,False)
        joint_words = point_layer(hidden,joint["head"],"square",centers,False)
        assert release(joint_words,centers) == scores
        references.append((hidden,joint_words,scores))
    offset = 0
    for cohort,count in prepared:
        subset = references[offset:offset+count]
        assert digest([x[0] for x in subset]) == cohort["hidden_sha256"]
        assert digest([x[2] for x in subset]) == cohort["scores_sha256"]
        offset += count
    return rows,references,real_count


def release(words, centers):
    restored = [a+b for a,b in zip(words,centers,strict=True)]
    restored[-1] -= sum(restored[:-1])
    return restored


def physical_layer(inputs, scale, weights, quadratic, centers, edges):
    width = len(inputs[0])
    zero = [0]*width
    squares = {}
    for i,poly in enumerate(inputs):
        if any(row[i] for row in weights[quadratic]):
            term = [x-y for x,y in zip(poly,inputs[(i+1)%len(inputs)],strict=True)] if edges else poly
            squares[i] = product_exact(term,term,zero)

    output = []
    for bias,center,linear,square in zip(weights["bias"],centers,weights["linear"],
                                               weights[quadratic],strict=True):
        y = zero.copy()
        y[0] = centered((bias-center)*scale*scale,T)
        for poly,weight in zip(inputs,linear,strict=True):
            c = centered(weight*scale,T)
            if c:
                y = [a+c*b for a,b in zip(y,poly,strict=True)]
        for i,weight in enumerate(square):
            if weight:
                y = [a+weight*b for a,b in zip(y,squares[i],strict=True)]
        output.append(y)
    return output,len(squares)


def drop(phases, q):
    high, d = prod(q),q[-1]
    low = high//d
    inv = pow(T,-1,d)
    result = []
    before, after, pre_peak, quotient_peak = 0,0,0,0
    for poly in phases:
        out = []
        for raw in poly:
            x = centered(raw,high)
            # The zero-mask body is T^-1 times the current physical phase.
            rho = centered(x*inv,d)
            quotient, remainder = divmod(x-T*rho,d)
            assert not remainder and (d*quotient-x)%T == 0
            y = centered(quotient,low)
            before += raw!=x
            after += quotient!=y
            pre_peak = max(pre_peak,abs(raw))
            quotient_peak = max(quotient_peak,abs(quotient))
            out.append(y)
        result.append(out)
    return result,{"precenter_wraps":before,"quotient_wraps":after,"checked_coefficients":len(phases)*len(phases[0]),
                   "max_abs_before_drop":str(pre_peak),"precenter_modulus":str(high),
                   "max_abs_quotient":str(quotient_peak),"postcenter_modulus":str(low)}


def split_mismatches(actual, expected, real_count):
    mismatches = {"archive":0,"synthetic":0}
    witness = {}
    for j,(a,b) in enumerate(zip(actual,expected,strict=True)):
        group = "archive" if j<real_count else "synthetic"
        for c,(x,y) in enumerate(zip(a,b,strict=True)):
            if x!=y:
                mismatches[group] += 1
                witness.setdefault(group,{"slot":j,"channel":c,"actual":x,"expected":y})
    return {"mismatches":mismatches,"first_failure":witness}


def field_rank(columns):
    rows = [list(row) for row in columns]
    rank = 0
    for idx in range(len(rows[0])):
        found = next((i for i in range(rank,len(rows)) if rows[i][idx]%T),None)
        if found is None:
            continue
        rows[found],rows[rank] = rows[rank],rows[found]
        u = pow(rows[rank][idx],-1,T)
        pivot = [x*u%T for x in rows[rank]]
        for row in rows[rank+1:]:
            factor = row[idx]%T
            if factor:
                row[idx:] = [(a-factor*b)%T for a,b in zip(row[idx:],pivot[idx:],strict=True)]
        rank += 1
        if rank == len(rows):
            break
    return rank


def traffic(input_q,groups,replies):
    bits = sum((q-1).bit_length() for q in input_q)
    body = (input_q[0]-1).bit_length()
    request = groups*(32+64*2*N*bits//8)
    reply = groups*(32+replies*5*N*body//8)
    return {"transactions":groups,"request_ciphertexts":64*groups,"reply_ciphertexts":replies*groups,
            "tight_request_bytes":request,"tight_reply_bytes":reply,"tight_total_bytes":request+reply}


def replay():
    assert all(q%8192==1 and prime64(q) for q in (*Q,T))
    assert len(set((*Q,T)))==4
    slots = FieldSlots(N,T)
    check_small_ring(slots)
    model_archive,joint = pinned(MODEL),pinned(JOINT)
    assert joint["source"]["file_sha256"] == MODEL[1]
    assert joint["envelope"]["plaintext_modulus"] == T
    model = model_archive["model"]
    values,expected,real_count = cohort_inputs(model,joint)
    input_words = [slots.encode(column) for column in zip(*values,strict=True)]
    assert all(slots.decode(poly)==list(column)
               for poly,column in zip(input_words,zip(*values,strict=True),strict=True))

    first = model["first"]
    first_high,edges = physical_layer(input_words,1,first,"edge",first["centers"],True)
    hidden,headroom1 = drop(first_high,Q)
    hidden_scale = pow(Q[2],-1,T)
    got_hidden = list(zip(*(slots.decode(poly,hidden_scale) for poly in hidden),strict=True))

    centers = joint["envelope"]["centers"]
    score_high,second = physical_layer(hidden,hidden_scale,joint["head"],"square",centers,False)
    output,headroom2 = drop(score_high,Q[:2])
    output_scale = hidden_scale**2*pow(Q[1],-1,T)%T
    got_joint = list(zip(*(slots.decode(poly,output_scale) for poly in output),strict=True))
    got_scores = [release(x,centers) for x in got_joint]
    hidden_error = split_mismatches(got_hidden,[r[0] for r in expected],real_count)
    joint_error = split_mismatches(got_joint,[r[1] for r in expected],real_count)
    score_error = split_mismatches(got_scores,[r[2] for r in expected],real_count)
    scope = {
        "archived": {"hidden_max_abs":max(abs(v) for r in expected[:real_count] for v in r[0]),
                     "joint_max_abs":max(abs(v) for r in expected[:real_count] for v in r[1])},
        "synthetic": {"hidden_max_abs":max(abs(v) for r in expected[real_count:] for v in r[0]),
                     "joint_max_abs":max(abs(v) for r in expected[real_count:] for v in r[1])},
    }
    cost = {"bgv_512_sparse_eight":traffic(Q,8,2),"bgv_4096_dense":traffic(Q,1,10),
            "ckks_standard_sparse_eight":traffic(CKKS_Q,8,2),
            "ckks_standard_real_dense_two":traffic(CKKS_Q,2,10),
            "ci_dense_or_ideal_dual_lane_standard":traffic(CKKS_Q,1,10)}
    assert cost["bgv_512_sparse_eight"]["tight_total_bytes"] == 8*6809664
    assert cost["ckks_standard_sparse_eight"]["tight_total_bytes"] == 8*7243840
    b,ci = (cost[k]["tight_total_bytes"] for k in ("bgv_4096_dense","ci_dense_or_ideal_dual_lane_standard"))
    return {"schema":"mollu/b301-full-occupancy-bgv/v1","spec_sha256":sha256(SPEC.read_bytes()).hexdigest(),
            "source_files":dict((pair[0],pair[1]) for pair in (MODEL,JOINT,COHORTS)),
            "n":N,"q":list(Q),"p":[],"t":T,"plaintext_root":slots.psi,
            "archived_queries":real_count,"synthetic_queries":N-real_count,"quantized_inputs_sha256":digest(values),
            "decoded_hidden_scale":hidden_scale,"decoded_output_scale":output_scale,
            "hidden_error":hidden_error,"joint_error":joint_error,"score_error":score_error,
            "first_drop":headroom1,"final_drop":headroom2,"centered_messages":scope,
            "full_archive_centered_score_matrix_rank":field_rank(zip(*(r[1] for r in expected[:real_count]),strict=True)),
            "first_edge_squares":edges,"second_hidden_squares":second,"zero_mask_post_score_sha256":digest(got_scores),
            "traffic_models":cost,"bgv_bytes_less_than_equal_occupancy_ckks_floor":ci-b}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.verify:
        assert result == json.loads(ARCHIVE.read_text()), "B301 phase receipt changed"
    else:
        print(json.dumps(result,indent=2,allow_nan=False))
