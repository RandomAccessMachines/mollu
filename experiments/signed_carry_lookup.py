"""Exact full signed B222 carry, smaller affine aliases and lift composition."""

import argparse
import json
from functools import lru_cache
from hashlib import sha256

from experiments.carrier_carry import ARCHIVE as B222, FIELDS, NATIVE as B220, P
from experiments.periodic_state_screen import ROOT, center, digest, read


ARCHIVE = "benchmarks/batch-224-signed-carry-lookup.json"
SPEC = "research/batches/224-signed-carry-lookup-spec.md"
B208 = "benchmarks/batch-208-canonical-odd-rgsw.json"
B221 = "benchmarks/batch-221-split-residual-replay.json"
N, BASE, WEIGHT = 2048, 512, 32
TORUS = 1 << 64
STEP = TORUS // (2*N)
DESIGNS = ((64,False,27,27,-1051,1051),(49,False,24,24,-792,792),(48,True,23,24,-791,792))


def hash_json(x):
    return sha256(json.dumps(x,separators=(",",":"),sort_keys=True).encode()).hexdigest()


def ceil_div(x, n):
    return -(-x//n)


def quantize(x, m, ceil_body=False):
    return ceil_div(m*x,P) if ceil_body else (2*m*x+P)//(2*P)


@lru_cache(maxsize=None)
def bins(m, digit, ceil_body=False):
    if ceil_body:
        lo, hi = ((digit-1)*P)//m+1, digit*P//m
    else:
        lo, hi = ceil_div((2*digit-1)*P,2*m), ((2*digit+1)*P)//(2*m)
    return max(lo,-(P//2)),min(hi,P//2)


def realize(m, ceil_body, v, k, zero_body=False):
    # Quantizer bins are exact inclusive integer intervals. Put the 32
    # secret-selected digits in two neighboring cells and fill integer
    # intervals greedily once the aggregate meets the guard.
    cap = P//2
    if zero_body:
        bodies = [0]
    else:
        bodies = list(range(quantize(-cap,m,ceil_body),quantize(cap,m,ceil_body)+1))
        bodies.sort(key=lambda b: abs(33*b-v))
    minimum, maximum = k*P-P//6,k*P+P//6
    for body in bodies:
        small, excess = divmod(v-body, WEIGHT)
        cells = [(0,0) if zero_body else bins(m,body,ceil_body)]
        cells.extend([bins(m,small)]*(WEIGHT-excess))
        cells.extend([bins(m,small+1)]*excess)
        if any(lo > hi for lo,hi in cells):
            continue
        first, last = sum(lo for lo,_ in cells),sum(hi for _,hi in cells)
        if max(first,minimum) > min(last,maximum):
            continue
        z = max(first,minimum,min(last,k*P))
        remaining = z-first
        words = []
        for lo, hi in cells:
            add = min(remaining,hi-lo)
            words.append(lo+add)
            remaining -= add
        assert not remaining and sum(words) == z and len(words) == 33
        assert quantize(words[0],m,ceil_body)+sum(quantize(x,m) for x in words[1:]) == v
        assert all(abs(x)<=cap for x in words) and 6*abs(z-k*P)<=P
        return {"v":v,"k":k,"z":z,"eta":z-k*P,"terms":words}
    return None


def full_domain(m, ceil_body, left, right, low, high):
    cap = P//2
    assert low == max(-16*m-left,quantize(-cap,m,ceil_body)+WEIGHT*quantize(-cap,m))
    assert high == min(16*m+right,quantize(cap,m,ceil_body)+WEIGHT*quantize(cap,m))
    points, zero = {}, {}
    for k in range(-16,17):
        for v in range(max(low,m*k-left),min(high,m*k+right)+1):
            witness = realize(m,ceil_body,v,k)
            assert witness is not None and v not in points
            points[v] = witness
            same_body = realize(m,ceil_body,v,k,True)
            if same_body:
                zero[v] = same_body
    return points, zero


def narrow_grid_collisions():
    catalog = []
    for ceil_body,trials in ((False,range(1,49)),(True,range(1,48))):
        collisions = []
        for m in trials:
            pair = None
            for v in range(max(0,m//2-2),m//2+4):
                first,second = [realize(m,ceil_body,v,k) for k in (0,1)]
                if first and second:
                    pair = [first,second]
                    break
            assert pair
            collisions.append({"m":m,"common_v":pair[0]["v"],"common_v_unequal_carries_sha256":hash_json(pair)})
        catalog.append({"ceil_body":ceil_body,"cases":collisions,"largest_rejected_grid_explicit_witness":pair})
    return catalog


def strand_read(table, shift):
    assert len(table) == N
    chunks = N//BASE
    # Source index modulo chunks and its quotient by chunks describe the
    # only source term that can land in output coefficient zero.
    a, lane = divmod(shift,chunks)
    s, row = divmod(a,BASE)
    return (-1 if s%2 else 1)*table[chunks*row+lane]


def check_strand_shifts(table):
    count = 0
    chunks = N//BASE
    for shift in (-1051,-1024,-1,0,1,1024,1051):
        logical, strands = [0]*N,[0]*N
        for index,coefficient in enumerate(table):
            wrap,target = divmod(index-shift,N)
            logical[target] = (-1 if wrap%2 else 1)*coefficient
        for lane in range(chunks):
            offset,dest_lane = divmod(lane-shift,chunks)
            for row in range(BASE):
                wrap,dest_row = divmod(row+offset,BASE)
                strands[chunks*dest_row+dest_lane] = (-1 if wrap%2 else 1)*table[chunks*row+lane]
        assert logical == strands
        count += N
    return count


def one_tap(m, ceil_body, points):
    occupied = {}
    antipodes = []
    table = [0]*N
    for v, point in points.items():
        wrap, index = divmod(v,N)
        expected = point["k"]*(-1 if wrap%2 else 1)
        if index in occupied:
            u = occupied[index]
            assert abs(v-u) == N and point["k"] + points[u]["k"] == 0
            antipodes.append(sorted([u,v]))
            assert table[index] == expected
        else:
            occupied[index] = v
            table[index] = expected
    assert len({v% (2*N) for v in points}) == len(points)
    for v, point in points.items():
        rounded = [quantize(x,m) for x in point["terms"]]
        rounded[0] = quantize(point["terms"][0],m,ceil_body)
        address = (sum((STEP*a)%TORUS for a in rounded)%TORUS)//STEP
        assert address == v%(2*N)
        wrap, index = divmod(address,N)
        assert table[index]*(-1 if wrap%2 else 1) == point["k"] == strand_read(table,v)
    return {"torus_step":STEP,"table_degree":N,"occupied_coefficients":len(occupied),
            "equal_address_aliases":0,"antipodal_pairs":len(antipodes),
            "antipodal_carries":sorted({tuple(points[x]["k"] for x in pair) for pair in antipodes}),
            "first_antipodal_pair":next(iter(antipodes),None),"whole_strand_shift_coefficients_checked":check_strand_shifts(table),
            "table_sha256":hash_json(table),
            "all_witnesses_sha256":hash_json(points)}


def constraints(points, n):
    # Period pairs fix the slope. Antipodes link slope and offset.
    for delta in (2*n,n):
        for v in sorted(points):
            w = v+delta
            if w not in points:
                continue
            kv, kw = points[v]["k"], points[w]["k"]
            if delta == 2*n:
                yield (v,w,w-v,0,kw-kv)
            else:
                yield (v,w,v+w,2,kw+kv)


def affine_conflict(rows, t):
    # Two pivot variables modulo an odd prime. Preserve the original
    # conflicting rows, so a common public mask can realize every premise.
    pivot = [None,None]
    for row in rows:
        _,_,a,b,y = row
        values = [a%t,b%t,y%t]
        support = {row}
        for i in (0,1):
            if not values[i]:
                continue
            if pivot[i] is None:
                inv = pow(values[i],-1,t)
                pivot[i] = ([(v*inv)%t for v in values],support)
                break
            base, related = pivot[i]
            scalar = values[i]
            values = [(v-scalar*z)%t for v,z in zip(values,base,strict=True)]
            support |= related
        else:
            if values[2]:
                assert values[:2] == [0,0]
                return sorted(support), values[2]
    raise AssertionError("no affine obstruction")


def same_mask(points, rows, m, ceil_body):
    inputs = [points[x] for x in sorted({word for row in rows for word in row[:2]})]
    inputs.extend([{"v":0,"z":z,"k":0,"eta":z,"terms":[0,z,*([0]*(WEIGHT-1))]} for z in (0,1)])
    mask = [0]*BASE
    for i, word in enumerate(inputs):
        start = 1+i*WEIGHT
        assert 0 <= start < start+WEIGHT <= BASE and word["terms"][0] == 0
        for l,x in enumerate(word["terms"][1:],start):
            mask[BASE-l] = -x
        indices = range(start,start+WEIGHT)
        selected = [-mask[BASE-l] for l in indices]
        assert sum(selected) == word["z"] and 6*abs(word["z"]-P*word["k"]) <= P
        assert sum(quantize(x,m) for x in selected)+quantize(0,m,ceil_body) == word["v"]
    return {"public_body":0,"mask_degree":BASE,"mask_sha256":hash_json(mask),"distinct_H32_secrets":len(inputs),
            "inputs":[{k:v for k,v in word.items() if k!="terms"} for word in inputs]}


def smaller_rings(points, m, ceil_body):
    levels = []
    for e in range(11):
        n = 1<<e
        tested = list(constraints(points,n))
        signatures = []
        for t in FIELDS:
            bad, residual = affine_conflict(tested,t)
            record = {"field":t,"contradiction_equations_v_w_a_b_rhs":bad,"nonzero_residual":residual,
                      "common_mask":same_mask(points,bad,m,ceil_body)}
            signatures.append(record)
        levels.append({"degree":n,"affine_obstructions":len(signatures),"receipts_sha256":hash_json(signatures),
                       "first_field_witness":signatures[0] if e==10 else None})
    return levels


def split_grid_test(points):
    classes = 0
    for point in points.values():
        v,k = point["v"],point["k"]
        r16 = (v+7)%16-7
        h = center(v-r16,3)
        assert -7<=r16<=8 and -1<=h<=1 and v-r16-16*h==48*k
        classes += 1
    # The mod-three address can be formed from public rounded words.
    # Componentwise rounding to 2N/3 is within 1/3 per active word;
    # rounding the ideal sum adds another 1/3, giving an integer error ≤11.
    tested = []
    for n in (32,64,128,512):
        required = {}
        compatible = True
        for r in (-1,0,1):
            middle = (4*n*r+3)//6
            for e in range(-11,12):
                turns,k = divmod(middle+e,n)
                value = (-1 if turns%2 else 1)*r
                if k in required and required[k] != value:
                    compatible = False
                required[k] = value
        tested.append({"degree":n,"unit_33_term_even_rounding_guard_cells":11,"mod3_table_compatible":compatible})
    return {"decomposition_checks":classes,"mod3_address_controls":tested,
            "rho16_requires_protected_readout":True,"canonical_transfer_of_mod3_argument_remains_unpaid":True}


def signed_extraction():
    # A common rounded mask polynomial supplies several coefficient phases,
    # but the relevant secret coordinates shift and acquire a wrap sign.
    n = BASE
    raw = [((37*i+17)*P)//512 % P - P//2 for i in range(n)]
    rounded = [quantize(x,64) for x in raw]
    secret = {((11*i+3)%n):(-1 if i%3 else 1) for i in range(WEIGHT)}
    positions = (0,1,7,8,255,511)
    exact_poly = [0]*n
    for u,x in enumerate(rounded):
        for i,s in secret.items():
            sign,j = divmod(i+u,n)
            exact_poly[j] += (-1 if sign else 1)*s*x
    for j in positions:
        extraction = sum(s*rounded[(j-i)%n]*(-1 if i>j else 1) for i,s in secret.items())
        shifted = sum(s*quantize(raw[(j-i)%n]*(-1 if i>j else 1),64) for i,s in secret.items())
        assert extraction == shifted == exact_poly[j]
    return {"same_rounded_mask_polynomial_checks":len(positions),"addresses":list(positions),
            "test_mask_sha256":hash_json(raw),"different_gauge_or_chart_mask_may_not_share":True}


def return_gate(q, points):
    # Use actual guarded boundary-sized errors rather than a zero mask.
    # At this coefficient-zero instance s is a realized all-positive H32
    # decryption column. All other coefficients can be chosen independently.
    checked = 0
    for v in (-1051,-1024,-1,0,27,1024,1051):
        item = points[v]
        z,k = item["z"],item["k"]
        rho = item["terms"]
        for t in FIELDS:
            j,d,e = t//4,-37,2
            # Pick a q limb and redundant integer representative per
            # component. The P limb of U is the fully realized small rho.
            quotient = [j-k-sum(range(1,33)),*range(1,33)]
            u = [a+P*b for a,b in zip(rho,quotient,strict=True)]
            folded = sum(u) % (q*P)
            assert folded == (P*j+item["eta"])%(q*P)
            lowered = sum((center(x,q*P)-center(x,P))//P for x in u)%q
            assert lowered == (j-k)%q
            k_phase = (pow(t,-1,q)*k+e) % q
            gain = (pow(t,-1,q)*lowered+k_phase)%q
            assert gain == (pow(t,-1,q)*j+e)%q
            high = (sum(u)-sum(rho)+P*t*(k_phase+2*q))%(q*P)
            assert high == (P*(j+t*e))%(q*P)
            value = (pow(t,-1,q*P)*d+1)%(q*P)
            assert t*gain*(value%q)%q == (pow(t,-1,q)*j*d+j+e*(d+t))%q
            checked += 1
    proxies = []
    inverse_q = center(pow(64,-1,q),q)
    for t in FIELDS:
        inverse_t = center(pow(64,-1,t),t)
        m = (64*inverse_t-1)//t
        assert 64*inverse_t-1 == t*m
        for example in points.values():
            v,k = example["v"],example["k"]
            r = (v+32)%64
            for error in (0,1):
                phase = (pow(t,-1,q)*((17-k)+inverse_t*(v+32))-inverse_t*(pow(t,-1,q)*r+error))%q
                assert phase == (pow(t,-1,q)*17 + m*k - inverse_t*error)%q
        q_inverse_zero = center(-t*inverse_q,q)%t
        assert q_inverse_zero != 0
        proxies.append({"field":t,"centered_inverse_64_mod_t":inverse_t,"deterministic_error_coefficient_m_per_carry":m,
                        "max_abs_deterministic_error_for_admitted_carry":16*abs(m),
                        "centered_inverse_64_mod_q":inverse_q,
                        "unit_residue_error_after_mod_q_inverse_wraps_zero_message": t*abs(inverse_q)>q//2,
                        "unit_residue_error_after_mod_q_inverse_decodes_zero_message_as":q_inverse_zero})
    t = FIELDS[0]
    inv_t = pow(t,-1,q)
    # Equal selected gain coefficient zero does not control its product
    # with a dense ideal value. X times X^(N−1) contributes −1 at zero.
    selected_product = center(-t*t*inv_t*inv_t,q)%t
    assert selected_product == t-1
    return {"same_secret_two_representation_phase_checks":checked,
            "B223_centered_field_inverse_error_controls":proxies,"native_output_and_packed_phase_unverified":True,
            "dense_value_release_counterexample":{"field":t,"gain_change_at_constant":0,
                "gain_phase_change_monomial_exponent":1,"value_signal_monomial_exponent":BASE-1,
                "product_constant_residue_change":selected_product}}


def price(q, native):
    baseline = read(B208)["cost"]
    split = read(B221)
    assert split["field_count"] == 3 and split["n"] == 8192 and split["panels"] == 2
    assert len(native["declared_fields"]) == 4
    paid = baseline["B168_complete_serialized_key_bytes"]
    retained = sum(k["bytes"] for k in native["eval_keys"])
    cases = []
    for w in (1,2):
        n, k = BASE+w-1,1
        bodies = n*2*w*(k+w)*BASE
        expanded = n*2*(k+w)**2*BASE
        tight = bodies*(q.bit_length()+P.bit_length())//8
        cases.append({"common_mask_lanes":w,"common_mask_coordinates":n,"positive_negative_indicators":2,
                      "ordinary_seeded_return_bank_bytes":bodies*2*8,"native_expanded_return_bank_coefficient_bytes":expanded*2*8,
                      "tight_prime_bit_return_bank_bytes":tight,"tight_headroom_after_retaining_B220_bytes":paid-retained-tight})
    packets = []
    for fields in (split["field_count"],len(native["declared_fields"])):
        count = 32*8*2*fields
        packets.append({"fields":fields,"separate_field_channel_carries":count,
                        "signed_four_strand_external_products":count*4*2*BASE,
                        "signed_single_strand_two_tap_external_products":count*2*BASE})
    return {"B168_paid_key_wire_bytes":paid,"B168_diagnostic_cpu_ns":baseline["B168_complete_process_cpu_median_ns_diagnostic"],
            "B220_already_issued_pilot_eval_key_bytes":retained,"B220_modeled_full_nonzero_gain_updates_for_256_gaps":256*687*32,
            "carry_bank_models":cases,"full_packet_correction_counts":packets,
            "conditional_shared_phase_carries_if_fields_share_each_fragment":512,
            "conditional_shared_phase_carries_if_all_fragments_and_fields_share":256,
            "actual_compatible_QP_repacking_rows":None,"B223_composition_work_additional_to_shown_two_tap_updates":True}


def replay():
    native = read(B220)
    q = native["q"]
    assert native["n"] == BASE and native["p"] == P and native["target_weight"] == WEIGHT
    controls = []
    domains = {}
    for m, ceil_body, left,right,lo,hi in DESIGNS:
        points,zero = full_domain(m,ceil_body,left,right,lo,hi)
        domains[m] = points
        controls.append({"grid":m,"ceil_body":ceil_body,"address_count":len(points),"min_v":min(points),"max_v":max(points),
                         "zero_body_constructive_subset_count":len(zero),"proved_integer_remainder_range":[-left,right],
                         "one_tap":one_tap(m,ceil_body,points),"smaller_dyadic_rings":smaller_rings(zero,m,ceil_body)})
    refs = (B208,B220,B221,B222,SPEC,"experiments/carrier_carry.py","experiments/signed_carry_lookup.py")
    return {"schema":"mollu/batch-224/signed-carry-lookup/v1","p":P,"q":q,"grid_controls":controls,
            "strict_guard_lower_grid_collisions":narrow_grid_collisions(),"mod48_split":split_grid_test(domains[48]),
            "common_mask_extraction":signed_extraction(),"low_and_high_return":return_gate(q,domains[64]),
            "cost_model":price(q,native),"source_sha256":{path:digest(path) for path in refs}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args = parser.parse_args()
    text = json.dumps(replay(),indent=2,sort_keys=True)+"\n"
    if args.verify:
        if (ROOT/ARCHIVE).read_text()!=text:
            raise SystemExit(f"Exact replay differs from {ARCHIVE}")
        print(f"Exact replay matches {ARCHIVE}")
    else:
        print(text,end="")


if __name__ == "__main__":
    main()
