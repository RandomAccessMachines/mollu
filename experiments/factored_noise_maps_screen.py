"""B211 exact simultaneous-error, module-map and fused-state checks."""

import argparse
import json
from fractions import Fraction
from itertools import combinations
from math import isqrt, prod

from experiments.aligned_odd_carrier_screen import actual_inputs, code_at
from experiments.periodic_state_screen import B168, B178, QK_FIXTURE, ROOT, VALUE_FIXTURE, ceil, center, digest, floor, nearest, read
from experiments.projected_trace_storage_screen import prime64
from experiments.taylor_weighted_return_screen import guard, taylor_intervals


B201 = "benchmarks/batch-201-weighted-return.json"
B204 = "benchmarks/batch-204-aligned-odd-carrier.json"
B208 = "benchmarks/batch-208-canonical-odd-rgsw.json"
SPEC = "research/batches/211-factored-noise-maps-spec.md"
ARCHIVE = "benchmarks/batch-211-factored-noise-maps.json"
N, RANK = 16384, 32
L = N//RANK
WIDTH = 64
CHANNELS = ("high", "fine")


def frozen_inputs():
    support, _, radius = guard()
    bounds = taylor_intervals(max(abs(a) for entries in support for a in entries))
    codes = {a:code_at(a,bounds) for a in set.union(*support)}
    gaps, values = actual_inputs()
    packet = []
    for row in range(33):
        head_codes = []
        for gap in gaps[row*8:row*8+8]:
            x = Fraction(gap.word,2**40)
            nominal = nearest(x*512)
            admitted = range(ceil((x-radius)*512), floor((x+radius)*512)+1)
            assert nominal in admitted and all(a in support[gap.head] for a in admitted)
            head_codes.append((nominal,admitted))
        packet.append((values[row],head_codes))
    return support,codes,packet


def field_ranges(p, centered, mode, codes, packet):
    result = []
    for value, heads in packet:
        ranges = []
        for nominal, admitted in heads:
            addresses = (nominal,) if mode == "nominal" else admitted
            samples = [codes[a] for a in addresses]
            if centered:
                samples = [(center(j,p), center(k,p)) for j,k in samples]
            ranges.append([(min(v),max(v)) for v in zip(*samples,strict=True)])
        result.append((value,ranges))
    return result


def fold_envelope(p, q, centered, mode, codes, packet, gain=1):
    prepared = field_ranges(p,centered,mode,codes,packet)
    extrema = [[0,0] for _ in CHANNELS]
    failures = [0,0]
    first = [None,None]
    half = (q-1)//2
    for row, ranges in prepared:
        for f in range(WIDTH):
            differences = [row["u"][h][f]-row["v"][h][f] for h in range(8)]
            mean = sum(row["u"][h][f]+row["v"][h][f] for h in range(8)) << 16
            for i in range(2):
                low = high = mean if i==0 else 0
                low += -8*p if i==0 else 0
                high += 8*p if i==0 else 0
                low_points,high_points = [],[]
                for h,d in enumerate(differences):
                    candidates = [(j*d+p*(d*a+j*b+p*a*b),j,a,b)
                                  for j in ranges[h][i] for a in (-gain,gain) for b in (-1,1)]
                    lo, hi = min(candidates), max(candidates)
                    low += lo[0]
                    high += hi[0]
                    low_points.append(lo[1:])
                    high_points.append(hi[1:])
                extrema[i] = [min(extrema[i][0],low),max(extrema[i][1],high)]
                if low < -half or high > half:
                    failures[i] += 1
                    if first[i] is None:
                        selected,points = (low,low_points) if low < -half else (high,high_points)
                        k = (selected-center(selected,q))//q
                        assert k != 0 and k%p != 0
                        first[i] = {"tokens":row["tokens"],"feature":f,"allowed_phase_interval":[low,high],
                                    "extreme_head_j_gain_and_value_errors":points,"F13_differences":differences,
                                    "high_mean_if_present":mean if i==0 else 0,
                                    "mean_error_each_if_present":(-1 if selected==low else 1) if i==0 else 0,
                                    "wrap_count":k,"ideal_residue":(sum(d*j for d,(j,a,b) in zip(differences,points,strict=True))+(mean if i==0 else 0))%p,
                                    "wrapped_residue":center(selected,q)%p}
    peak = max(abs(s) for limits in extrema for s in limits)
    return {"p":p,"centered_codes":centered,"coarse_address_mode":mode,"gain_error_radius":gain,
            "phase_intervals":dict(zip(CHANNELS,extrema,strict=True)),"channels_with_wrapped_samples":dict(zip(CHANNELS,failures,strict=True)),
            "smallest_odd_q_covering_phase_box":2*peak+1,"passes_at_q0":not any(failures),
            "first_wrapped_corner":dict(zip(CHANNELS,first,strict=True))}


def select_fields(q,codes,packet,capacity):
    # The all-positive or all-negative same-sign corner contributes 8*p^2
    # plus a nonnegative maximum linear term. Give it the worst ideal offset.
    row = packet[0][0]
    d = [row["u"][h][0]-row["v"][h][0] for h in range(8)]
    mean = sum(row["u"][h][0]+row["v"][h][0] for h in range(8)) << 16
    ceiling = isqrt(((q-1)//2 + abs(mean)+65536*sum(map(abs,d)))//8)
    eligible = [t for t in range(2*L+1,ceiling+1,2*L) if prime64(t)]
    original = []
    reduced = []
    for p in eligible:
        for centered, retained in ((False,original),(True,reduced)):
            initial = fold_envelope(p,q,centered,"nominal",codes,packet)
            if initial["passes_at_q0"]:
                guarded = fold_envelope(p,q,centered,"guarded",codes,packet)
                if guarded["passes_at_q0"]:
                    retained.append(guarded)
    pairs = [pair for pair in combinations(reduced,2) if pair[0]["p"]*pair[1]["p"] > 2*capacity]
    chosen = min(pairs,key=lambda pair:(pair[1]["p"],pair[0]["p"]))
    return {"q":q,"relaxed_upper_p":ceiling,"selected_factored_magnitude_bound":capacity,"fully_split_degree512_catalog":eligible,
            "guarded_unreduced_primes":[v["p"] for v in original],"guarded_centered_primes":[v["p"] for v in reduced],
            "selected_guarded_pair":chosen,"selected_product":prod(x["p"] for x in chosen),
            "selected_largest_prime_gain_error_two":fold_envelope(chosen[1]["p"],q,True,"nominal",codes,packet,gain=2)}


def module_screen(p):
    root = next(pow(x,(p-1)//(2*L),p) for x in range(2,p) if pow(x,(p-1)//2,p)==p-1)
    assert pow(root,L,p)==p-1
    rows = [[pow(root,(sign*pow(5,i,2*L))%(2*L),p) for i in range(L//2)] for sign in (1,-1)]
    assert len(set(rows[0]+rows[1]))==L
    for i in range(L//2):
        permutation = {(pow(5,-i,2*N)*f)%RANK for f in range(RANK)}
        assert len(permutation)==RANK
    checked = 0
    for slots in rows:
        for offset in (32,64,128):
            ex = pow(5,offset,2*N)
            for i in range(L//2-offset):
                assert pow(slots[i],ex,p)==slots[i+offset]
                for f in range(RANK):
                    source = (pow(5,-(i+offset),2*N)*f)%(2*N)
                    target = (pow(5,-i,2*N)*f)%(2*N)
                    assert source*ex % (2*N)==target
                    checked += 1
    # Exact dense interpolation map for duplicated gain values in two rows.
    map_nonzero = sum((pow(rows[0][i],-j,p)+pow(rows[1][i],-j,p))%p != 0 for i in range(L//2) for j in range(L))
    feature = 1
    bare = pow(5,32,2*N)*feature % (2*N)
    wraps = pow(5,256,2*N)*feature % (2*N)
    assert bare%RANK==feature%RANK and wraps%RANK==feature%RANK
    return {"p":p,"Y_negacyclic_unit_root":root,"Y_slots":L,"X_component_rank":RANK,"nonwrapping_twisted_basis_checks":checked,
            "basis_permutation_checks":L//2,
            "bare_exponent_offset32":bare,"bare_extra_scalar":pow(root,bare//RANK,p),
            "wrapped_256_exponent":wraps,"wrapped_256_extra_scalar":pow(root,wraps//RANK,p),
            "duplicated_gain_slot_interpolation_nonzero_entries":map_nonzero,"gain_interpolation_matrix_shape":[L,L//2]}


def lowering_witness(p):
    m=(p-1)//2
    # In degree 512, both polynomials below live in the first four terms.
    mask=[m]*4
    s=[1]*4
    convolution=[sum(mask[i]*s[j] for i in range(4) for j in range(4) if i+j==k) for k in range(7)]
    body=[-v for v in convolution]
    body_after=[(v-center(v,p))//p for v in body]
    mask_after=[(v-center(v,p))//p for v in mask]
    assert not any(mask_after) and body_after[3]==-2
    return {"auxiliary_prime":p,"small_binary_secret":s,"mask_head":mask,"body_head":body,"prelowering_phase_coefficients":[0]*7,
            "lowered_mask_head":mask_after,"lowered_body_head":body_after,"coeff3_error":body_after[3]}


def longest_run(entries):
    best=(0,-1)
    start=None
    for a in sorted(entries):
        if start is None or a!=end+1:
            start=a
        end=a
        if end-start>best[1]-best[0]:
            best=(start,end)
    return best


def determinant(matrix,p):
    n=len(matrix)
    det=1
    for i in range(n):
        pivot=next((j for j in range(i,n) if matrix[j][i]),None)
        if pivot is None:
            return 0
        if pivot!=i:
            matrix[i],matrix[pivot]=matrix[pivot],matrix[i]
            det=-det
        source=matrix[i]
        entry=source[i]
        det=det*entry%p
        coeff_inv=pow(entry,-1,p)
        scaled=[x*coeff_inv%p for x in source[i+1:]]
        for j in range(i+1,n):
            target=matrix[j]
            coeff=target[i]
            if coeff:
                target[i+1:]=[(v-coeff*w)%p for v,w in zip(target[i+1:],scaled,strict=True)]
    return det%p


def hankel_screen(support,codes,fields):
    spans=[longest_run(entries) for entries in support]
    n=257
    head,start=next((h,start) for h,(start,stop) in enumerate(spans) if stop-start>=2*(n-1))
    values=[(codes[a][0]<<16)+codes[a][1] for a in range(start,start+2*n-1)]
    checks=[]
    for p in fields:
        hankel=[[x%p for x in values[i:i+n]] for i in range(n)]
        det=determinant(hankel,p)
        assert det
        checks.append({"p":p,"matrix_order":n,"determinant":det,"independent_feature_multiplicity":WIDTH,
                       "required_state_dimension":n*WIDTH,"next_dyadic_dimension":1<<(n*WIDTH-1).bit_length()})
    return {"all_heads_longest_contiguous_support":[list(s) for s in spans],"head":head,"addresses":[start,start+2*n-2],"checks":checks}


def replay():
    support,codes,packet=frozen_inputs()
    b204,b208,b168=map(read,(B204,B208,B168))
    q=b208["q0"]
    old_fields=b208["factored_terminal_q0"]["fields"]
    radius_control=[fold_envelope(t,q,False,"nominal",codes,packet) for t in old_fields]
    capacity=max(b204["clear_coarse_weighted_capacities"][n]["maximum_centered_numerator"] for n in ("high_weighted_F30","fine_weighted_F46"))
    selected=select_fields(q,codes,packet,capacity)
    p=[item["p"] for item in selected["selected_guarded_pair"]]
    aux,=b168["p"]
    modeled=b208["cost"]["RGSW_projections"]["Q0_width2_one_digit_plus_auxiliary_limb"]
    bank=modeled["ordinary_mask_seeded_bytes"]
    headroom=modeled["headroom_after_only_bank_and_known_ingress_bytes"]
    row_bytes = 2*N*8
    ordinary_rows = 3+1+3
    sources=(B168,B178,B201,B204,B208,QK_FIXTURE,VALUE_FIXTURE,SPEC,
             "experiments/factored_noise_maps_screen.py","experiments/taylor_weighted_return_screen.py")
    return {"schema":"mollu/batch-211/factored-noise-maps/v1","unreduced_nominal_B208_fields":radius_control,
            "simultaneous_unit_error_prime_screen":selected,"module_public_maps":[module_screen(t) for t in p],
            "lowering_support_witness":lowering_witness(aux),"fused_shift_state":hankel_screen(support,codes,[*old_fields,*p]),
            "price_envelope":{"modeled_Q0_aux_paired_bank_bytes":bank,"available_after_known_ingress_bytes":headroom,
                              "one_modeled_wide_Q0_seeded_row_bytes":row_bytes,"whole_wide_rows_capacity_before_maps":headroom//row_bytes,
                              "hypothetical_source_relin_and_head_rows":ordinary_rows,
                              "remaining_after_hypothetical_source_relin_and_head_rows_bytes":headroom-ordinary_rows*row_bytes,
                              "B168_measured_key_bytes":b208["cost"]["B168_complete_serialized_key_bytes"],
                              "B168_diagnostic_process_cpu_ns":b208["cost"]["B168_complete_process_cpu_median_ns_diagnostic"]},
            "source_sha256":{name:digest(name) for name in sources}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    data=json.dumps(replay(),sort_keys=True,indent=2)+"\n"
    if args.verify:
        if data!=(ROOT/ARCHIVE).read_text():
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(data,end="")


if __name__=="__main__":
    main()
