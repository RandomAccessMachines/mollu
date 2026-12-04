"""Check exact level and scale feasibility of two even Chebyshev splits."""

import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from math import floor, prod, sqrt
from pathlib import Path

from experiments import stories_b286_cosine_rounding as phase
from stories_b278_short_scale import log2_floor, pinned, plan


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
SPEC = ROOT / "research/batches/288-even-giant-spec.md"
RECEIPT = BENCH / "batch-288-even-giant.json"
STOCK_SHA = "80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab"
PROFILE_SHA = "949d2f556be1d4b586478b54c9d76afc438f3bd19d36108b4cc42f9ac3519248"
B285_SHA = "7585ed7937a4a117931890d70ac6260b005f7aa02f95c2522c812262bcf10ff4"
INVERSE_SHA = "62e9d66617d6e736b5a1b37cb0735c10ccbf9b557b4f24890cd20a64bfd8e955"
ROSTER = ((12, "stock", {}), (12, "eight_plus_four", {12: (8, 4)}),
          (12, "even_six_square", {6: (4, 2), 12: (6, 6)}),
          (14, "stock", {}), (14, "eight_plus_even_six", {6: (4, 2), 14: (8, 6)}))


def split_at(poly, m):
    a, b = list(poly[:m]), list(poly[m:])
    for ell, c in enumerate(poly[m+1:], 1):
        b[ell] = 2*c
        a[abs(m-ell)] -= c
    while not a[-1]:
        a.pop()
    while not b[-1]:
        b.pop()
    recovered = a+[F(0)]*(len(poly)-len(a))
    for ell, c in enumerate(b):
        recovered[m+ell] += c/2
        recovered[abs(m-ell)] += c/2
    assert recovered == poly
    return a, b


class Powers:
    def __init__(self, q, input_scale, alternatives):
        self.q = q
        self.choices = alternatives
        self.values = {0: (13, F(1)), 1: (13, F(input_scale))}
        self.steps = {}

    def at(self, degree):
        if degree in self.values:
            return self.values[degree]
        if degree in self.choices:
            a, b = self.choices[degree]
        elif degree & (degree-1) == 0:
            a = b = degree//2
        else:
            a = (1 << ((degree-1).bit_length()-1))-1
            b = degree-a
        assert a+b == degree
        qa, sa = self.at(a)
        qb, sb = self.at(b)
        difference = abs(a-b)
        qc, sc = self.at(difference)
        cap = min(qa, qb)
        assert qc >= cap and sa*sb >= sc
        factor = floor(sa*sb/sc+F(1, 2)) if difference == 0 else floor(sa*sb/sc)
        self.values[degree] = cap-1, sa*sb/self.q[cap]
        self.steps[degree] = {"operands": [a, b], "correction": difference,
                              "relinearize_q": cap, "output_q": cap-1,
                              "correction_integer": factor, "output_scale": str(self.values[degree][1])}
        return self.values[degree]


def log_bounds(value_eighth_power):
    # log2(value) in integer units of 1/256, for value > 0.
    lo = log2_floor(value_eighth_power**32)
    return [lo, lo+1]


def stock_branch(q, f, coefficients, target8, powers):
    ratios = []
    audit = plan(q, 13, f, coefficients, True, target8, strict_guard_ratios=ratios)
    degree = len(coefficients)-1
    assert degree in (10, 12, 14, 16)
    expected_level = 13-degree.bit_length()
    if audit["modeled_output_q"] is not None:
        assert audit["modeled_output_q"] == expected_level and audit["requested_scale_satisfied"]
    for j in (2, 4, 8):
        powers.at(j)
    if degree == 16:
        powers.at(16)
    # Degree-10 has three babies. Degree-12 and degree-14 have four.
    # The directly evaluated degree-16 branch has no Q9 endpoint.
    planned_products = 2 if degree == 10 else 3 if degree < 16 else None
    relin_caps = [10] if degree == 10 else [11, 10] if degree < 16 else None
    after_drop = {}
    if degree < 16:
        s4, s8 = powers.at(4)[1], powers.at(8)[1]
        after_drop = {"upper_before_T8": str(target8*(q[10]/s8)**8),
                      "lower_before_T4": str(target8*(q[10]/s4)**8)}
        if degree != 10:
            after_drop["leading_before_T4"] = str(target8*(q[10]*q[11]/(s8*s4))**8)
    return {"degree": degree, "target_scale_eighth_power": str(target8),
            "target_log2_scale_bracket_in_1_256_bits": log_bounds(target8),
            "expected_output_q_from_stock_depth": expected_level,
            "first_non_strict_guard": audit["first_non_strict"],
            "strict_guard_count": sum(ratio < 1 for ratio in ratios),
            "guard_count": len(ratios), "largest_guard_eighth_power": str(max(ratios)),
            "largest_log2_power_over_baby_bracket_in_1_256_bits": log_bounds(max(ratios)),
            "drop_result_scale_eighth_powers": after_drop,
            "planned_nonscalar_products": planned_products,
            "planned_relinearize_caps": relin_caps}


def screen(q, f, poly, m, label, alternatives, target8):
    a, b = split_at(poly, m)
    powers = Powers(q, f, alternatives)
    outer_q, outer_scale = powers.at(m)
    b_target8 = target8/outer_scale**8
    assert b_target8*outer_scale**8 == target8  # Exact pre-Q9 product scale.
    assert outer_q == 9
    a_trace = stock_branch(q, f, a, target8, powers)
    direct_b = None
    tail = None
    if m == 12:
        direct_b = stock_branch(q, f, b, b_target8, powers)
        t16_q, t16_scale = powers.at(16)
        ratio = t16_scale**8/b_target8
        assert direct_b["expected_output_q_from_stock_depth"] == 8 and t16_q == 9
        tail = {"coefficient": str(b[16]), "q": t16_q, "power_over_target_eighth_power": str(ratio),
                "log2_power_over_target_bracket_in_1_256_bits": log_bounds(ratio), "strict_guard": ratio < 1}
        assert b[15] == 0
        b = b[:15]
    b_trace = stock_branch(q, f, b, b_target8, powers)
    assert a_trace["expected_output_q_from_stock_depth"] == b_trace["expected_output_q_from_stock_depth"] == 9
    branch_caps = [*a_trace["planned_relinearize_caps"], *b_trace["planned_relinearize_caps"]]
    relin_caps = [x["relinearize_q"] for x in powers.steps.values()]+branch_caps+[9]
    small_work = a_trace["planned_nonscalar_products"]+b_trace["planned_nonscalar_products"]
    admitted = (a_trace["first_non_strict_guard"] is None and b_trace["first_non_strict_guard"] is None and
                (tail is None or tail["strict_guard"]))
    return {"m": m, "outer_power_schedule": label, "powers": {str(j): s for j, s in powers.steps.items()},
            "a_branch": a_trace, "b_branch": b_trace, "direct_b16": direct_b, "separate_b16_term": tail,
            "planned_graph": {"ciphertext_multiplications": len(powers.steps)+small_work+1,
                              "relinearizations": len(relin_caps), "relinearize_caps": relin_caps,
                              "rescale_calls": len(powers.steps)+small_work+3,
                              "baby_scalar_mul_then_add_calls": a_trace["guard_count"]+b_trace["guard_count"]+int(tail is not None),
                              "baby_constant_add_calls": small_work+2,
                              "power_correction_scale_alignment_multiplications": sum(
                                  value["correction"] != 0 and value["correction_integer"] > 1
                                  for value in powers.steps.values()),
                              "relinearization_key_cap": max(relin_caps), "distinct_relinearization_keys": 1,
                              "rotations": 0},
            "attempted_join_q": 9, "attempted_join_scale_eighth_power": str(target8),
            "passes_structural_gate": admitted}


def interval_distance_bounds(actual, expected):
    difference = tuple(phase.iv.sub(x, phase.iv.interval(y)) for x, y in zip(actual, expected, strict=True))
    return phase.norm_lower2(difference), phase.norm_upper2(difference)


def transparent_replay(q, f, polynomial, profile, archived):
    m, label, choices = ROSTER[-1]
    assert m == profile["m"] == 14 and label == profile["outer_power_schedule"]
    cases = pinned(BENCH/"batch-282-fresh-scalar-raw.json", phase.INPUT_SHA)["points"]
    fit = pinned(BENCH/"batch-272-fused-inverse.json", INVERSE_SHA)
    inverse = tuple(F(int(x), 1 << 40) for x in
                    next(row for row in fit["fits"] if row["degree"] == 15)["quantized_monomial_numerators_in_2^-40"])
    roots_cos = phase.cosine_table()
    n = phase.N
    cap_moduli = [prod(q[:level+1]) for level in range(len(q))]

    def centered(words, level):
        assert 2*max(map(abs, words)) < cap_moduli[level]

    def down(words, level):
        centered(words, level)
        divisor = q[level]
        result = [(x+divisor//2)//divisor for x in words]
        centered(result, level-1)
        return result

    input_words = []
    for j in range(n):
        coefficient = phase.iv.interval(0)
        for k, row in zip(phase.ROOTS, cases):  # The unlisted 12 inputs are zero.
            coefficient = phase.iv.add(coefficient, phase.qmul(roots_cos[(j*k)%(2*n)], F(row["input"])*F(f, n//2)))
        input_words.append(phase.enclosed_round(*(F(x, phase.iv.FIXED_UNIT) for x in coefficient))[0])
    input_values = phase.decoded(input_words, (F(f), F(f)), roots_cos, len(cases))
    entry_upper = max(interval_distance_bounds(x, y)[1] for x, y in
                      zip(input_values, archived["input"]["values"], strict=True))
    assert entry_upper <= F(1, 10**8)**2
    words = {0: phase.pconstant(1), 1: phase.padd(input_words, phase.pconstant(phase.nearest(-F(f, 72))))}
    powers = Powers(q, f, choices)
    powers.at(14)
    for degree, op in powers.steps.items():
        a, b = op["operands"]
        numerator = phase.pscale(phase.pmul(words[a], words[b]), 2)
        correct = phase.pscale(words[op["correction"]], -op["correction_integer"])
        words[degree] = down(phase.padd(numerator, correct), op["relinearize_q"])

    sc = phase.eighth_root(f*q[6]*q[7]**2*q[8]**4)
    m_scale = tuple(x*q[9] for x in sc)
    s4, s8 = powers.at(4)[1], powers.at(8)[1]

    branch_drops = {}

    def branch(coefficients, target_scale, name):
        upper, lower = phase.split_cheb(coefficients, 8)
        babies = (*phase.split_cheb(upper, 4), *phase.split_cheb(lower, 4))
        ratios = (F(q[10]*q[11]*q[12])/(s8*s4), F(q[10]*q[11])/s8, F(q[10]*q[11])/s4, F(q[10]))
        baby_words = []
        for coeff, ratio, cap in zip(babies, ratios, (12, 11, 11, 10), strict=True):
            state = phase.pconstant(0)
            for j in range(0, len(coeff), 2):
                value = ratio*coeff[j]/powers.at(j)[1]
                integer = phase.enclosed_round(*sorted(x*value for x in target_scale))[0]
                state = phase.padd(state, phase.pscale(words[j], integer))
            centered(state, cap)
            baby_words.append(state)
        drops = {}

        def lower(state, cap, step):
            result = down(state, cap)
            drops[step] = {"q": cap, "nonzero_input_words": sum(x != 0 for x in state),
                           "nonzero_output_words": sum(x != 0 for x in result)}
            return result

        b0, b1, b2, b3 = baby_words
        top = phase.padd(phase.pmul(lower(b0, 12, "leading_before_T4"), words[4]), b1)
        bottom = phase.padd(phase.pmul(lower(b2, 11, "lower_before_T4"), words[4]), b3)
        result = lower(phase.padd(phase.pmul(lower(top, 11, "upper_before_T8"), words[8]), bottom), 10, "branch_output")
        branch_drops[name] = drops
        return result

    a, b = split_at(polynomial, m)
    a_words = branch(a, m_scale, "a")
    b_words = branch(b, tuple(x/powers.at(m)[1] for x in m_scale), "b")
    cosine = down(phase.padd(a_words, phase.pmul(words[m], b_words)), 9)
    sine, current_scale = cosine, sc
    for level in (8, 7, 6):
        square = tuple(x*x for x in current_scale)
        correction = phase.enclosed_round(*sorted(-x for x in square))[0]
        sine = down(phase.padd(phase.pscale(phase.pmul(sine, sine), 2), phase.pconstant(correction)), level)
        current_scale = tuple(x/q[level] for x in square)
    assert current_scale[0] <= f <= current_scale[1]
    sine_values = phase.decoded(sine, (F(f), F(f)), roots_cos, len(cases))
    sine_norm_hi = max(phase.norm_upper2(x) for x in sine_values)
    sine_poly = phase.pscale(sine, F(1, f))
    value = phase.pconstant(inverse[-1])
    for coefficient in reversed(inverse[:-1]):
        value = phase.padd(phase.pmul(value, sine_poly), phase.pconstant(coefficient))
    answer = phase.decoded(value, (F(1), F(1)), roots_cos, len(cases))
    errors = [interval_distance_bounds(result, (row["target"], 0)) for result, row in zip(answer, cases, strict=True)]
    worst = max(range(len(cases)), key=lambda i: errors[i][0])
    gate = F(1, 2000)
    low, high = errors[worst][0], max(hi for _, hi in errors)
    return {"archive_input_error_upper_summary": sqrt(entry_upper),
            "ideal_suffix_complex_error_lower_squared": str(low), "ideal_suffix_complex_error_upper_squared": str(high),
            "ideal_suffix_complex_error_upper_summary": sqrt(high), "sine_magnitude_upper_summary": sqrt(sine_norm_hi),
            "sine_outside_fused_guard_witness": any(phase.norm_lower2(v) > F(41, 64)**2 for v in sine_values),
            "final_gate": "passes" if high <= gate**2 else "rejected" if low > gate**2 else "inconclusive",
            "witness": {k: cases[worst][k] for k in ("carry", "energy")},
            "branch_drop_word_support": branch_drops,
            "cosine_centered_words": cosine, "sine_centered_words": sine}


def run():
    profile = pinned(BENCH/"batch-284-prime-scout.json", PROFILE_SHA)
    stock = pinned(BENCH/"batch-268-stock-refresh-screen-raw.json", STOCK_SHA)
    raw = pinned(BENCH/"batch-285-scalar-trace-raw.json", B285_SHA)
    q, p, f = profile["selected_q"], profile["p"], profile["f"]
    assert q == raw["candidate"]["q"] and p == raw["candidate"]["p"] and prod(q+p) < 2**430
    coefficients = [F(x) for x in stock["profiles"][47]["cos_exact_dyadic"][:29]]
    assert all(c == 0 for c in coefficients[1::2]) and coefficients[-1] != 0
    target8 = F(f*q[6]*q[7]**2*q[8]**4*q[9]**8)
    key_bytes = raw["candidate"]["rlk"]
    assert (key_bytes["q_level"], key_bytes["p_level"]) == (13, 0)
    profiles = [screen(q, f, coefficients, m, label, choices, target8) for m, label, choices in ROSTER]
    survivors = [row for row in profiles if row["passes_structural_gate"]]
    assert survivors == [profiles[-1]]
    survivors[0]["transparent_phase"] = transparent_replay(q, f, coefficients, survivors[0],
                                                          raw["candidate"]["transparent"]["stages"])
    return {"schema": "mollu/b288-even-giant/v1", "protocol_sha256": sha256(SPEC.read_bytes()).hexdigest(),
            "b284_sha256": PROFILE_SHA, "stock_sha256": STOCK_SHA, "b285_sha256": B285_SHA,
            "q": q, "p": p, "input_scale": f, "cosine_scale_eighth_power": str(target8/q[9]**8),
            "distinct_rlk_seeded_native_bytes": key_bytes["seeded_wire"]["native_bytes"],
            "distinct_rlk_expanded_coefficient_bytes": key_bytes["expanded_coefficient_bytes"],
            "stock_cosine_counts": {"ciphertext_multiplications": 9, "relinearizations": 8, "rescale_calls": 10},
            "profiles": profiles}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = run()
    if args.verify and not phase.matches_receipt(result, json.loads(RECEIPT.read_text())):
        raise ValueError("B288 exact scale receipt changed")
    print(json.dumps(result, indent=2, allow_nan=False))
