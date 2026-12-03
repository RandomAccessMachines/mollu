"""Exact B214 coefficient packing, prior-error and final ModDown replay."""

import argparse
import json
from fractions import Fraction
from math import gcd

from experiments.aligned_odd_carrier_screen import actual_inputs, code_at
from experiments.periodic_state_screen import B168, B178, ROOT, VALUE_FIXTURE, QK_FIXTURE, center, digest, nearest, read
from experiments.taylor_weighted_return_screen import guard, taylor_intervals


FIXTURE = "benchmarks/batch-214-delayed-coefficient-fold.json"
SPEC = "research/batches/214-delayed-coefficient-fold-spec.md"
B211 = "benchmarks/batch-211-factored-noise-maps.json"
B204 = "benchmarks/batch-204-aligned-odd-carrier.json"
N = 512
HEADS = 8
FEATURES = 64
TOKENS = [259, 421]
FIELDS = (40961, 50177)


def product(a, b, degree=N):
    """Exact signed negacyclic product without backend representations."""
    c = [0] * degree
    left = [(i, value) for i, value in enumerate(a) if value]
    right = [(i, value) for i, value in enumerate(b) if value]
    for i, value in left:
        for j, other in right:
            sign, index = divmod(i+j, degree)
            c[index] += (-1 if sign % 2 else 1) * value * other
    return c


def sparse(entries, degree=N):
    c = [0] * degree
    for index, value in entries:
        c[index] += value
    return c


def add(*rows):
    return [sum(values) for values in zip(*rows, strict=True)]


def scale(row, factor):
    return [value * factor for value in row]


def lower_poly(poly, p):
    remainder = [center(c, p) for c in poly]
    return [(c-r)//p for c, r in zip(poly, remainder, strict=True)], remainder


def packed_values(features):
    return sparse((HEADS*f + HEADS - h - 1, d) for f, row in enumerate(features) for h, d in enumerate(row))


def nominal_row():
    support, _, _ = guard()
    bounds = taylor_intervals(max(abs(a) for entries in support for a in entries))
    gaps, rows = actual_inputs()
    row_index, = [i for i, row in enumerate(rows) if row["tokens"] == TOKENS]
    row = rows[row_index]
    addresses = [nearest(Fraction(gap.word, 2**31)) for gap in gaps[row_index*8:row_index*8+8]]
    assert all(a in support[h] for h, a in enumerate(addresses))
    raw_codes = [code_at(a, bounds) for a in addresses]
    values = [[row["u"][h][f] - row["v"][h][f] for h in range(HEADS)] for f in range(FEATURES)]
    means = [sum(row["u"][h][f]+row["v"][h][f] for h in range(HEADS)) << 16 for f in range(FEATURES)]
    return addresses, raw_codes, values, means


def fold_channels(raw_codes, values, means, q):
    value_poly = packed_values(values)
    mean_poly = sparse((HEADS*f+HEADS-1, m) for f, m in enumerate(means))
    rows = []
    maximum = 0
    for t in FIELDS:
        for i, label in enumerate(("high", "fine")):
            gain = [center(c[i], t) for c in raw_codes]
            result = product(gain, value_poly)
            if i == 0:
                result = add(result, mean_poly)
            selected = result[HEADS-1::HEADS]
            oracle = [sum(a*b for a, b in zip(gain, d, strict=True))+(means[f] if i == 0 else 0)
                      for f, d in enumerate(values)]
            assert selected == oracle
            maximum = max(maximum, max(map(abs, oracle)))
            assert maximum < q//2
            rows.append({"field": t, "channel": label, "centered_gain_indices": gain,
                         "exact_selected_numerators": oracle})
    return rows, maximum


def late_witness(q, p, t, gain, values, means):
    corner = read(B211)["simultaneous_unit_error_prime_screen"]["selected_largest_prime_gain_error_two"]["first_wrapped_corner"]["high"]
    index = corner["feature"] * HEADS + HEADS-1
    assert corner["tokens"] == TOKENS and index == 7
    selected, prior_g, err_d = map(list, zip(*corner["extreme_head_j_gain_and_value_errors"], strict=True))
    assert gain == selected and values[0] == corner["F13_differences"]
    assert means[0] == corner["high_mean_if_present"] and corner["mean_error_each_if_present"] == -1
    value = packed_values(values)
    mean = sparse((HEADS*f+HEADS-1, m) for f, m in enumerate(means))
    value_error = packed_values([err_d] + [[0]*HEADS for _ in range(FEATURES-1)])
    mean_error = sparse([(index, -HEADS)])
    numerator = add(product(gain, value), mean)
    weighted_value_error = add(product(gain, value_error), mean_error)
    weighted_prior = add(product(prior_g, value), scale(product(prior_g, value_error), t))
    final_error = sparse([(index, -2)])
    no_prior = add(numerator, scale(weighted_value_error, t))
    with_prior = add(no_prior, scale(weighted_prior, t))
    assert with_prior[index] == corner["allowed_phase_interval"][0]

    # The synthetic product has degree two. The quadratic mask alone has
    # remainder at X^4. The body balances the complete desired high phase.
    s = [1,1,1,1]
    s_squared = product(s, s)
    quadratic = sparse([(4,(p-1)//2)])
    quadratic_phase = product(quadratic,s_squared)
    controls = []
    for prior, model in ((False, no_prior), (True, with_prior)):
        before = scale(model, pow(t,-1,q))  # Representative modulo q for the qP phase's P-scaled part.
        body = add(scale(before,p), scale(quadratic_phase,-1))
        lowered_body, remainder_body = lower_poly(body,p)
        lowered_mask, remainder_mask = lower_poly(quadratic,p)
        after = add(lowered_body,product(lowered_mask,s_squared))
        assert add(body,quadratic_phase) == scale(before,p)
        assert add(remainder_body,product(remainder_mask,s_squared)) == scale(add(after,scale(before,-1)),-p)
        assert after[index]-before[index] == final_error[index]
        masked_phase = center(t*after[index],q)
        ideal = numerator[index] % t
        assert (masked_phase%t == ideal) is (not prior)
        controls.append({"prior_error_in_gain": prior, "before_t_scaled_integer_phase_at_X7": model[index],
                         "centered_body_remainder_at_X7": remainder_body[index],
                         "quadratic_mask_remainder_at_X4": remainder_mask[4],
                         "local_lowering_error_at_X7": after[index]-before[index],
                         "after_centering_X7": masked_phase, "decoded_X7": masked_phase%t,
                         "ideal_residue_X7": ideal})
    return {"B211_uniform_corner_gain_prior_errors": prior_g, "value_errors_at_selected_slice": err_d,
            "known_weighted_prior_error_without_t_factor_at_X7": weighted_prior[index], "controls": controls}


def lift_counterexample():
    q,p,t = 17,13,3
    s = [1,1]
    mask = [8,8]
    results = []
    for label, body in (("centered_lift", [-8,1,-8]), ("native_compatible_qp", [-8,-16,-8])):
        high_phase = add(sparse(enumerate(body)),product(mask,s))
        assert not any(v%q for v in high_phase)
        after_body, _ = lower_poly(scale(sparse(enumerate(body)),t),p)
        after_mask, _ = lower_poly(scale(sparse(enumerate(mask)),t),p)
        after = add(after_body,product(after_mask,s))
        results.append({"arm": label, "high_value_phase_X": high_phase[1],
                        "gain_phase_at_j_zero": 1, "lowered_phase_X": after[1],
                        "decoded_X": center(t*after[1],q)%t})
    assert [entry["decoded_X"] for entry in results] == [1,0]
    return {"q": q, "p": p, "t": t, "controls": results}


def value_error_support_witness(q, gain, values, means):
    t, feature = 50177, 35
    clean = sum(j*d for j, d in zip(gain, values[feature], strict=True)) + means[feature]
    errors = [-10*((j > 0)-(j < 0)) for j in gain]
    argument = clean+t*sum(j*e for j, e in zip(gain, errors, strict=True))
    assert clean == -360500104 and argument == -48475727174
    # With an exact P-multiple pre-phase, the only final quotient error
    # comes from the three centered remainders. H=32 bounds ||s²||₁ by 1024.
    radius = (1+32+32**2)//2
    endpoints = [argument-t*radius, argument+t*radius]
    assert all(-3*q < 2*x < -q for x in endpoints)
    assert q % t
    return {"field": t, "feature": feature, "value_errors": errors, "clean_decoder_argument": clean,
            "decoder_argument_before_final_rounding": argument, "final_coefficient_error_radius": radius,
            "decoder_argument_interval": endpoints, "wrap_quotient_throughout_interval": -1,
            "ideal_residue": clean%t, "realized_residue_without_final_rounding": center(argument,q)%t}


def replay():
    q, _ = read(B204)["selected_prefixes"]
    p, = read(B168)["p"]
    assert p%2 and q%2 and gcd(q,p)==1 and all((m-1)%(2*N)==0 for m in (q,p,*FIELDS))
    addresses,codes,values,means = nominal_row()
    rows, maximum = fold_channels(codes,values,means,q)
    case, = [r for r in rows if r["field"]==50177 and r["channel"]=="high"]
    sources = (B168,B178,QK_FIXTURE,VALUE_FIXTURE,B211,B204,SPEC,
               "experiments/delayed_coefficient_fold.py", "experiments/aligned_odd_carrier_screen.py",
               "experiments/periodic_state_screen.py", "experiments/taylor_weighted_return_screen.py")
    return {"schema":"mollu/batch-214/delayed-coefficient-fold/v1", "tokens":TOKENS, "n":N, "q":q, "p":p,
            "nominal_coarse_addresses":addresses, "F13_differences_feature_major":values, "F30_mean_numerators":means,
            "cases":rows, "maximum_selected_clean_magnitude":maximum,
            "maximum_degree_before_negacyclic_reduction":N+HEADS-2,
            "selected_coefficients":list(range(HEADS-1,N,HEADS)),
            "late_degree_two_rounding_witness":late_witness(q,p,50177,case["centered_gain_indices"],values,means),
            "value_error_support_witness":value_error_support_witness(q,case["centered_gain_indices"],values,means),
            "q_only_lift_counterexample":lift_counterexample(),
            "source_sha256":{path:digest(path) for path in sources}}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    data=json.dumps(replay(),sort_keys=True,indent=2)+"\n"
    if args.verify:
        if data!=(ROOT/FIXTURE).read_text():
            raise SystemExit(f"Exact replay differs from {FIXTURE}")
        print(f"Exact replay matches {FIXTURE}")
    else:
        print(data,end="")


if __name__=="__main__":
    main()
