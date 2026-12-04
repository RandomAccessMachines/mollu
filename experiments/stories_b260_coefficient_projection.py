"""Exact projection and charged conversion controls for the B259 energy."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.stories_b250_split_rms_energy import CKKS_P, CKKS_Q, cost


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(__file__)
SPEC = ROOT / "research/batches/260-coefficient-projection-spec.md"
INPUT = ROOT / "benchmarks/batch-259-high-fold-drop.json"
INPUT_SHA = "b9712aa3db477d6a23499308f4159abae18c636c170d131bb6680e4eeb63ddd4"
ARCHIVE = ROOT / "benchmarks/batch-260-coefficient-projection.json"
N, M, FACTOR = 16384, 256, 64
SMALL = N//M


def centered(x, q):
    return (x+q//2) % q-q//2


def add(*terms):
    return [sum(column) for column in zip(*terms, strict=True)]


def negacyclic(a, b):
    n = len(a)
    out = [0]*n
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            sign = 1 if i+j < n else -1
            out[(i+j) % n] += sign*x*y
    return out


def auto(words, galois):
    n = len(words)
    out = [0]*n
    for i, x in enumerate(words):
        wraps, position = divmod(i*galois, n)
        out[position] = x*(-1 if wraps % 2 else 1)
    return out


def embed(words, stride):
    out = [0]*(len(words)*stride)
    out[::stride] = words
    return out


def complement(words, stride):
    # X^i X^(stride-i)=Z for every nonzero strand. Multiplication by Z
    # introduces minus the last word when Z^(N/stride)=-1.
    keys = [words[::stride]]
    for i in range(1, stride):
        s = words[stride-i::stride]
        keys.append([-s[-1], *s[:-1]])
    return keys


def module_ciphertext(components, secret, stride, factor, affine=0):
    keys = complement(secret, stride)
    body, *masks = components
    if len(masks) == 2:
        keys += complement(negacyclic(secret, secret), stride)
    coeffs = [[factor*x for x in body[::stride]]]
    coeffs[0][0] += affine
    coeffs += [[factor*x for x in c[i::stride]] for c in masks for i in range(stride)]
    return coeffs, keys


def module_phase(cipher, keys):
    return add(cipher[0], *(negacyclic(a, s) for a, s in zip(cipher[1:], keys, strict=True)))


def lower(cipher, q0, d):
    # Work from actual centered-d remainders and then compare the integer
    # quotient with nearest divide on the canonical high coefficient.
    q = q0*d
    residue, level0 = [], []
    for poly in cipher:
        rho = [centered(x, d) for x in poly]
        words = [(x-r)//d for x, r in zip(poly, rho, strict=True)]
        require(all((x-r) % d == 0 and y % q0 == ((x % q)+d//2)//d % q0
                    for x, r, y in zip(poly, rho, words, strict=True)), "component centered drop")
        residue.append(rho)
        level0.append(words)
    return residue, level0


def ring_phase(cipher, s):
    return add(cipher[0], negacyclic(cipher[1], s), negacyclic(cipher[2], negacyclic(s, s)))


def ring_check():
    n, stride, feature_factor = 32, 4, 2
    q0, d, t = 193, 257, 97
    high = q0*d
    two_n = 2*n
    complete = tuple(1+j*(two_n//stride) for j in range(stride))
    g = pow(5, n//(2*stride), two_n)
    require(set(complete) == {pow(g, i, two_n) for i in range(stride)}, "complete toy trace group")
    for i in range(n):
        monomial = [int(j == i) for j in range(n)]
        target = [stride*x for x in embed(monomial[::stride], stride)]
        require(add(*(auto(monomial, u) for u in complete)) == target, "complete trace on every toy monomial")
        if i % 2 == 0:
            require(add(monomial, auto(monomial, g)) == [x//2 for x in target],
                    "toy partial trace on the supported subring")

    words = lambda seed: [((i*i+seed*17*i+seed*83)**3 % (3*high))-high for i in range(n)]
    secret = [(i*i+4*i+3*(i % 7)) % 3-1 for i in range(n)]
    arms = [words(j) for j in (3, 5, 9)]
    phase = ring_phase(arms, secret)
    require(phase[::stride] == module_phase(*module_ciphertext(arms, secret, stride, 1)),
            "unscaled complete projected phase")
    affine = -37
    projected, keys = module_ciphertext(arms, secret, stride, feature_factor, affine)
    require(module_phase(projected, keys) == [feature_factor*x+affine*(i == 0) for i, x in enumerate(phase[::stride])],
            "scaled degree-two phase and affine body")
    residues, lower_module = lower(projected, q0, d)
    before, correction = module_phase(projected, keys), module_phase(residues, keys)
    expected = [(x-r)//d for x, r in zip(before, correction, strict=True)]
    require(all((x-r) % d == 0 for x, r in zip(before, correction, strict=True))
            and module_phase(lower_module, keys) == expected, "exact secret-weighted quotient")
    full = [[feature_factor*x for x in component] for component in arms]
    full[0][0] += affine
    _, full_lower = lower(full, q0, d)
    require(ring_phase(full_lower, secret)[::stride] == expected,
            "coefficient decomposition commutes with component drop after scaling")

    def monomial(i):
        return [int(j == i) for j in range(n)]

    def naive_case(i, j, degree, target):
        terms = [[0]*n for _ in range(3)]
        terms[degree] = monomial(i)
        sk = monomial(j)
        exact = ring_phase(terms, sk)[::stride]
        naive = ring_phase([row[::stride] for row in terms], sk[::stride])
        require(exact != naive and exact == target, "naive coefficient projection counterexample")
        return exact

    z = [0, 1]+[0]*(n//stride-2)
    carry_witnesses = [naive_case(1, 3, 1, z), naive_case(2, 1, 2, z),
                       naive_case(n-1, 1, 1, [-1]+[0]*(n//stride-1))]

    # Same high phase, different exact stock low readings. In the masked
    # representation S=1+X²+X⁴, the coefficient X⁴ of S² is 3.
    s = add(monomial(0), monomial(2), monomial(4))
    h = d//2
    a = [((pow(feature_factor, -1, high)*h*x) % high) for x in s]
    arms = [[-x for x in negacyclic(a, s)], a, [0]*n]
    zero = [0]*(n//stride)
    masked, keys = module_ciphertext(arms, s, stride, feature_factor)
    require(module_phase(masked, keys) == zero, "same high phase as transparent zero")
    rho, rounded = lower(masked, q0, d)
    actual = module_phase(rounded, keys)
    unwrapped = [x*t for x in actual]
    low = [centered(x, q0) for x in unwrapped]
    decoded = [x*d % t for x in low]
    require(module_phase(rho, keys)[1] == d and unwrapped[1] == -t and decoded[1] != 0,
            "nonzero masks make the same clean phase miss at the low decoder")
    return {"degree": n, "stride": stride, "complete_trace_automorphisms": complete,
            "projection_counterexamples_linear_quadratic_negacyclic": carry_witnesses,
            "dense_nonzero_mask_quotient": expected,
            "same_high_phase_wrong_low_witness": {"q0": q0, "d": d, "t": t,
                "transparent_low_decoded": zero, "masked_unwrapped_t_phase": unwrapped,
                "masked_low_centered_t_phase": low, "masked_low_decoded": decoded}}


def actual_geometry():
    twice_n = 2*N
    stride = M
    g = pow(5, 32, twice_n)
    subgroup = {pow(g, i, twice_n) for i in range(stride)}
    require(subgroup == {1+j*(twice_n//stride) for j in range(stride)}, "actual signed orbit subgroup")
    subdegree = N//4
    galois = [pow(g, i, 2*subdegree) for i in range(FACTOR)]
    for i in range(subdegree):
        coefficients = {}
        for elt in galois:
            wraps, j = divmod(i*elt, subdegree)
            coefficients[j] = coefficients.get(j, 0)+(-1 if wraps % 2 else 1)
        nonzero = {j: c for j, c in coefficients.items() if c}
        require(nonzero == ({i: FACTOR} if i % (M//4) == 0 else {}), "actual feature trace on X^4")
    off_trace = {pow(g, i, twice_n) % N for i in range(FACTOR)}
    require(len(off_trace) == FACTOR and all(j % M == 1 or j % M == 129 for j in off_trace),
            "literal X survives the partial fold and vanishes under projection")
    roots = [pow(5, i, 2*SMALL) for i in range(N//2)]
    require(len(set(roots[:32])) == 32 and roots == roots[:32]*(N//64), "same 32 query roots for the projected slots")
    return {"N": N, "stride": stride, "S_degree": SMALL, "generator": g,
            "full_trace_order": len(subgroup), "six_fold_summands": FACTOR,
            "X4_monomials_verified": subdegree, "off_subring_X_surviving_summands": len(off_trace),
            "projected_query_roots_mod_128": roots[:32]}


def framed(model, energy_words, fields, q0_bits):
    delta = fields*(energy_words-2*N)
    return [model["forecast_native_recurrent"]+delta*8,
            model["forecast_tight_recurrent_with_headers"]+delta*q0_bits//8]


def packet(frames, keys):
    return {"first_word_and_tight_bytes": add(frames, keys), "recurrent_word_and_tight_bytes": frames,
            "seeded_key_word_and_tight_bytes": keys}


def key_floor(rank, n, basis_width, limbs, rows):
    words = rank*n*limbs*rows
    return [8*words, rank*n*basis_width*rows//8]


def material(q, p, fields, stock):
    widths = [x.bit_length() for x in q]
    model = cost(widths, p, fields, (1, 3, 0, 0))
    common = [model["forecast_native_keys"], model["forecast_tight_keys_with_headers"]]
    out = {}
    for degree in (2, 1):
        rank = degree*M
        coeff_words = (rank+1)*SMALL
        module_frames = framed(model, coeff_words, fields, widths[0])
        no_switch = packet(module_frames, common)
        choices = []
        for target in (SMALL, N):
            frames = framed(model, 2*target, fields, widths[0])
            for level in (0, 1):
                q_bits = sum(widths[:level+1])
                floor = key_floor(rank, target, q_bits+p, level+2, level+1)
                choice = packet(frames, add(common, floor))
                choice.update({"q_level": level, "target_degree": target, "direct_switches_per_field": rank,
                               "conversion_seeded_coefficients_floor_word_and_tight": floor,
                               "modeled_expanded_conversion_coefficient_bytes": 2*floor[0]})
                choices.append(choice)

        # Stronger known small-target method. Relin in R if needed, then
        # switch once in R to an embedded S secret and extract strand zero.
        small_frames = framed(model, 2*SMALL, fields, widths[0])
        embedded = []
        for level in (0, 1):
            floor = key_floor(1, N, sum(widths[:level+1])+p, level+2, level+1)
            embedded.append({**packet(small_frames, add(common, floor)), "q_level": level,
                             "seeded_conversion_key_coefficients_floor_word_and_tight": floor})
        out[str(degree)] = {"module_rank": rank, "energy_q0_coefficient_words_per_field": coeff_words,
                            "no_switch_module": no_switch,
                            "no_switch_first_delta_vs_stock": [a-b for a, b in zip(no_switch["first_word_and_tight_bytes"], stock["first_native_tight_bytes"], strict=True)],
                            "direct_per_strand": choices, "embedded_small_secret_single_switch_after_relin": embedded}
    return {"q": q, "p_bits": p, "fields": fields, "common_high_prefix_keys": common, "energy_inputs_by_degree": out}


def replay():
    require(file_sha256(INPUT) == INPUT_SHA, "frozen B259 price receipt")
    input_report = strict_json(INPUT.read_bytes())
    require(all(x["passes_exact_and_accuracy"] for x in input_report["signed_releases"]), "unchanged B259 exact grants")
    profiles = input_report["fields"]
    stock = input_report["b254_both_state_control"]
    ckks = material(CKKS_Q, CKKS_P.bit_length(), 1, stock)
    ckks_no_switch = ckks["energy_inputs_by_degree"]["1"]["no_switch_module"]
    bgv = []
    for count, control in ((1, profiles[0]), (2, profiles[1])):
        observed = material(control["ordered_q"], 17, count, stock)
        module = observed["energy_inputs_by_degree"]["1"]["no_switch_module"]
        comparative = {}
        for codec, i in (("word", 0), ("tight", 1)):
            first = module["first_word_and_tight_bytes"][i]-ckks_no_switch["first_word_and_tight_bytes"][i]
            recurring = module["recurrent_word_and_tight_bytes"][i]-ckks_no_switch["recurrent_word_and_tight_bytes"][i]
            comparative[codec] = {"first_delta": first, "recurring_delta": recurring,
                                  "last_strictly_cheaper_request_count": ((-first-1)//recurring+1 if first < 0 < recurring else None)}
        bgv.append({**observed, "degree_one_module_delta_vs_ckks_module": comparative})
    return {"schema": "mollu/batch-260/coefficient-projection/v1", "source_sha256": {
               str(path.relative_to(ROOT)): file_sha256(path) for path in (SPEC, SOURCE, INPUT)},
            "synthetic_oracle": ring_check(), "support_geometry": actual_geometry(),
            "ternary_degree_64_key_support": 3**SMALL,
            "b254_native_stock_control": stock, "ckks_analogous": ckks, "bgv": bgv}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.verify:
        require(ARCHIVE.read_text() == result, "B260 exact replay")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
