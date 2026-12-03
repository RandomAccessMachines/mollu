"""Exact rank of the signed Batch 089 multi-value mask probes."""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
import os
from pathlib import Path
import platform

import numpy as np

from experiments.stories_terminal_table import prime64
from experiments.stories_two_token_lut import BIN_WIDTH, LUT_SCALE, TAIL, THREAD_VARIABLES


MASK_TORUS_MODULUS = 1 << 64
TOY_ODD_MODULUS = 65537


def valuation_by_translation(coefficients):
    """Order of vanishing at 1 in characteristic two via the binomial transform."""
    translated = [int(coefficient) & 1 for coefficient in coefficients]
    span = 1
    while span < len(translated):
        for start in range(0, len(translated), 2*span):
            for low in range(start, start+span):
                translated[low] ^= translated[low+span]
        span *= 2
    return next((i for i, coefficient in enumerate(translated) if coefficient), len(translated))


def parity_polynomial(coefficients):
    return sum((int(coefficient) & 1) << i for i, coefficient in enumerate(coefficients))


def binary_gcd(a, b):
    while b:
        while a.bit_length() >= b.bit_length():
            a ^= b << (a.bit_length()-b.bit_length())
        a, b = b, a
    return a


def binary_rank(masks):
    degree = len(masks[0])
    if degree == 0 or degree & (degree-1) or any(len(mask) != degree for mask in masks):
        raise ValueError('all masks must inhabit the same power-of-two ring')
    modulus = (1 << degree) | 1
    divisors = [binary_gcd(parity_polynomial(mask), modulus) for mask in masks]
    valuations = [valuation_by_translation(mask) for mask in masks]
    if valuations != [x.bit_length()-1 for x in divisors]:
        raise ValueError('binary translation and exact polynomial gcd disagree')
    joint = modulus
    for divisor in divisors:
        joint = binary_gcd(joint, divisor)
    joint_rank = degree-(joint.bit_length()-1)
    if joint_rank != degree-min(valuations):
        raise ValueError('incorrect common-kernel rank')
    return {'rank_per_mask': [degree-v for v in valuations], 'valuations_at_one': valuations,
            'joint_rank': joint_rank}


def probe_matrix(masks):
    """Rows are the coefficients of a ↦ [X^0] a X^j D, for every j."""
    n = len(masks[0])
    matrices = []
    for mask in masks:
        rows = []
        for j in range(n):
            row = []
            for i in range(n):
                k = (-i-j) % n
                signed = -int(mask[k]) if ((i+j+k)//n) % 2 else int(mask[k])
                row.append(signed)
            rows.append(row)
        matrices.append(rows)
    return matrices


def rank_by_elimination(rows, p):
    rows = [[entry % p for entry in row] for row in rows]
    rank = 0
    for col in range(len(rows[0])):
        pivot = next((i for i in range(rank, len(rows)) if rows[i][col]), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        inverse = pow(rows[rank][col], -1, p)
        for i in range(rank+1, len(rows)):
            if rows[i][col]:
                factor = rows[i][col]*inverse % p
                rows[i] = [(entry-factor*leading) % p for entry, leading in zip(rows[i], rows[rank], strict=True)]
        rank += 1
    return rank


def torus_poly(coefficients):
    return np.array([x % MASK_TORUS_MODULUS for x in coefficients], dtype=np.uint64)


def torus_multiply(a, b):
    n = len(a)
    product = np.convolve(a, b)
    if product.dtype != np.uint64:
        raise ValueError('certificate constructor requires wordwise unsigned wrap')
    centered = product[:n].copy()
    centered[:-1] -= product[n:]
    return centered


def torus_inverse_unit(coefficients):
    n = len(coefficients)
    if sum(coefficients) % 2 != 1:
        raise ValueError('expected odd augmentation in the reduced ring')
    unit = torus_poly(coefficients)
    one = torus_poly([1] + [0]*(n-1))
    inverse = one.copy()
    for _ in range((64*n).bit_length()-1):
        inverse = torus_multiply(inverse, 2*one-torus_multiply(unit, inverse))
    if not np.array_equal(torus_multiply(unit, inverse), one):
        raise ValueError('unit did not lift to the entire torus modulus')
    return inverse


def divide_by_pi(coefficients):
    numerator = coefficients[0]-sum(coefficients[1:])
    if numerator % 2:
        raise ValueError('polynomial has no integral 1-X quotient')
    result = [numerator//2]
    for coefficient in coefficients[1:]:
        result.append(result[-1] + coefficient)
    return result


def two_in_principal_ideal(mask):
    n = len(mask)
    valuation = valuation_by_translation(mask)
    if valuation == n:
        raise ValueError('the stronger check requires a nonzero binary reduction')
    unit = mask.copy()
    for _ in range(valuation):
        unit = divide_by_pi(unit)
    inverse = torus_inverse_unit(unit)
    if valuation:
        power = n-valuation
        binomial = torus_poly([(-1)**i * comb(power, i) for i in range(power+1)] + [0]*(valuation-1))
        u = [0]+[(-1)**i * comb(n, i)//2 for i in range(1, n)]
        multiplier = torus_multiply(torus_multiply(binomial, torus_inverse_unit(u)), inverse)
    else:
        multiplier = 2*inverse
    # Independently check the full product with Python integers.
    product = [0]*n
    for i, scalar in enumerate(mask):
        if scalar:
            for j, word in enumerate(map(int, multiplier)):
                exponent = i+j
                sign = -1 if exponent >= n else 1
                product[exponent % n] += sign*scalar*word
    reduced = [x % MASK_TORUS_MODULUS for x in product]
    if reduced != [2] + [0]*(n-1):
        raise ValueError('integer certificate was not a multiple equal to two')
    return {'degree': n, 'valuation_at_one': valuation, 'congruence': 'D*E=2 mod 2^64, X^N+1',
            'witness_sha256_u64le': sha256(multiplier.astype('<u8').tobytes()).hexdigest()}


def toy(n):
    masks = [[1, -1]+[0]*(n-2), [0, 0, 1, -2, 1]+[0]*(n-5)]
    matrices = probe_matrix(masks)
    stacked = [*matrices[0], *matrices[1]]
    binary, odd = binary_rank(masks), {}
    if binary['rank_per_mask'] != [rank_by_elimination(x, 2) for x in matrices] or binary['joint_rank'] != rank_by_elimination(stacked, 2):
        raise ValueError('binary rank disagrees with direct probe elimination')
    odd['rank_per_mask'] = [rank_by_elimination(x, TOY_ODD_MODULUS) for x in matrices]
    odd['joint_rank'] = rank_by_elimination(stacked, TOY_ODD_MODULUS)
    if odd['rank_per_mask'] != [n, n] or odd['joint_rank'] != n:
        raise ValueError('1-X should be a unit in both toy odd rings')
    witnesses = {}
    for name, p, word in (('torus', MASK_TORUS_MODULUS, 1 << 63), ('odd', TOY_ODD_MODULUS, 1)):
        # For a=[word X^3] and secret s=X^(N-3), each row reads column 3.
        before = [matrix[0][3]*word % p for matrix in matrices]
        after = [matrix[n-3][3]*word % p for matrix in matrices]
        if before != [0, 0] or after != [(-word) % p, 0]:
            raise ValueError('toy collision missed the negacyclic sign')
        witnesses[name] = {'modulus': str(p), 'mask_word': str(word), 'naive_projection': before,
                           'required_correction': [str(x) for x in after]}
    return {'degree': n, 'binary': binary, 'odd': odd, 'mask_exponent': 3, 'secret_exponent': n-3,
            'zero_mask_correction': [0, 0], 'witnesses': witnesses,
            'two_in_principal_ideal': [two_in_principal_ideal(mask) for mask in masks]}


def odd_split_field_rank(compact, width, p):
    cells = len(compact[0])
    n = cells*width
    if not prime64(p) or (p-1) % (2*n):
        raise ValueError('field sensitivity requires an odd split prime')
    for candidate in range(2, p):
        generator = pow(candidate, (p-1)//(2*n), p)
        if pow(generator, n, p) == p-1:
            break
    root = pow(generator, width, p)
    step = root*root % p
    distinct_zeros = [0]*len(compact)
    joint_zeros = 0
    for _ in range(cells):
        # (1-X)·repeat_width(F)=(1-X^width)F(X^width).
        # Each root of Z^cells+1 has width preimages, and 1-Z is a unit.
        if root == 1 or pow(root, cells, p) != p-1:
            raise ValueError('root did not represent a negacyclic character')
        zero = []
        for poly in compact:
            value = 0
            for coefficient in reversed(poly):
                value = (root*value + coefficient) % p
            zero.append(value == 0)
        distinct_zeros = [old+vanish for old, vanish in zip(distinct_zeros, zero, strict=True)]
        joint_zeros += all(zero)
        root = root*step % p
    return {'prime': p, 'primitive_2n_root': generator, 'unique_cell_roots_checked': cells,
            'common_zeros_at_cell_roots': joint_zeros, 'zeros_per_mask_at_cell_roots': distinct_zeros,
            'rank_per_mask': [n-width*z for z in distinct_zeros], 'joint_rank': n-width*joint_zeros}


def pinned_table(selected):
    denominator = 1 << selected['fraction_bits']
    origin = selected['signed_origin']
    signed_coordinates = range(origin, origin+selected['integer_coordinates'])

    def sigmoid_enclosure(j):
        argument = Decimal(j)/Decimal(denominator)
        e = argument.copy_negate().exp()
        lower = 1/(1+Fraction(e.next_plus())) - Fraction(1, 2)
        upper = 1/(1+Fraction(e.next_minus())) - Fraction(1, 2)
        return lower, upper

    table = []
    with localcontext() as ctx:
        ctx.prec = 70
        for j in signed_coordinates:
            if j >= TAIL*denominator or j+1 <= -TAIL*denominator:
                table.append([LUT_SCALE//2 * (1 if j > 0 else -1), 0])
                continue
            low, high = sigmoid_enclosure(j)
            next_low, next_high = sigmoid_enclosure(j+1)
            slope = ((next_low-high)*denominator, (next_high-low)*denominator)
            scaled_slope = [-Fraction(j, denominator)*value for value in slope]
            a = (round(LUT_SCALE*(low+min(scaled_slope))), round(LUT_SCALE*(high+max(scaled_slope))))
            d = tuple(round(LUT_SCALE*value) for value in slope)
            if a[0] != a[1] or d[0] != d[1]:
                raise ValueError('exact LUT rounding enclosure is ambiguous')
            table.append([a[0], d[0]])
    digest = sha256(np.array(table, dtype='<i8').tobytes()).hexdigest()
    if digest != selected['table_sha256_i64le']:
        raise ValueError('exact rounded table differs from the pinned Batch 089 encoding')
    return table


def actual(archive):
    selected = archive['selected_table']
    if selected['arm'] != 'affine' or selected['fraction_bits'] != 4 or selected['folded_degree'] != 8192:
        raise ValueError('must use the established Batch 089 affine table')
    table = pinned_table(selected)
    cells, origin = selected['folded_cells'], selected['signed_origin']
    if cells*BIN_WIDTH != selected['folded_degree']:
        raise ValueError('incorrect folded degree')
    compact_columns = [[0]*cells, [0]*cells]
    assigned = {}
    for j, row in enumerate(table, start=origin):
        quotient, residue = divmod(j, cells)
        words = [(-1 if quotient % 2 else 1)*value for value in row]
        if assigned.setdefault(residue, words) != words:
            raise ValueError('folded signed word conflict')
        for column, value in zip(compact_columns, words, strict=True):
            column[residue] = value
    compact_differences = [[a+b if i == 0 else a-b for i, (a,b) in enumerate(zip(column, column[-1:]+column[:-1], strict=True))]
                           for column in compact_columns]
    n = cells*BIN_WIDTH
    masks = [[word if i % BIN_WIDTH == 0 else 0 for word in column for i in range(BIN_WIDTH)]
             for column in compact_differences]
    l1 = [sum(map(abs, mask)) for mask in masks]
    l2_squared = [sum(coeff*coeff for coeff in mask) for mask in masks]
    prior = selected['shared_mvb']
    if l1 != prior['difference_l1_A_D'] or l2_squared != prior['difference_l2_squared_A_D']:
        raise ValueError('extraction differences do not match Batch 089')
    rank = binary_rank(masks)
    odd = odd_split_field_rank(compact_columns, BIN_WIDTH,
                               archive['counterfactual_raw_cap_comparison']['hypothetical_q_for_native'][0])
    certificates = [two_in_principal_ideal(mask) for mask in compact_differences]
    k = rank['joint_rank']
    return {'degree': n, 'folded_cells': cells, 'bin_width': BIN_WIDTH, 'b089_table_sha256': selected['table_sha256_i64le'],
            'exact_unique_rounding_bins_checked': len(table),
            'difference_l1': l1, 'difference_l2_squared': l2_squared,
            'signed_difference_sha256_i64le': [sha256(np.array(mask, dtype='<i8').tobytes()).hexdigest() for mask in masks],
            'binary': rank, 'odd_field_sensitivity': odd, 'high_bit_word_lower_bound': k,
            'compact_certificate_embedding_exponent': BIN_WIDTH, 'compact_two_in_principal_ideal': certificates,
            'exact_torus_word_lower_bound': n, 'original_mask_bytes': 8*n,
            'maximum_saved_mask_bytes_using_high_bit_test_alone': 8*(n-k),
            'maximum_saved_mask_bytes_using_primitive_kernel': 0}


def run(b089):
    threads = {key: os.environ.get(key) for key in THREAD_VARIABLES}
    if any(value != '1' for value in threads.values()):
        raise ValueError('configure one numerical worker')
    evidence = b089.read_bytes()
    fixture = json.loads(evidence)
    if fixture['schema'] != 'mollu/batch-089/two-token-lut/v1':
        raise ValueError('incorrect Batch 089 receipt schema')
    paths = [Path(__file__), Path(__file__).with_name('stories_two_token_lut.py'), Path(__file__).with_name('stories_terminal_table.py')]
    if fixture['source_sha256'][paths[1].name] != sha256(paths[1].read_bytes()).hexdigest():
        raise ValueError('Batch 089 receipt refers to different source')
    return {'schema': 'mollu/batch-093/mvb-mask-rank/v1', 'b089_receipt_sha256': sha256(evidence).hexdigest(),
            'source_sha256': {p.name: sha256(p.read_bytes()).hexdigest() for p in paths},
            'environment': {'python': platform.python_version(), 'platform': platform.platform(),
                            'numpy': np.__version__, 'worker_limits': threads},
            'toy': [toy(n) for n in (8, 32)], 'actual': actual(fixture)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--b089', required=True, type=Path)
    parser.add_argument('--verify', type=Path, help='compare exact fields against a receipt')
    args = parser.parse_args()
    result = run(args.b089)
    if args.verify:
        expected = json.loads(args.verify.read_bytes())
        keys = (set(result) | set(expected)) - {'environment'}
        differences = sorted(key for key in keys if result.get(key) != expected.get(key))
        if differences:
            raise ValueError(f'Batch 093 exact receipt differs at {", ".join(differences)}')
        print('Batch 093 exact receipt verified')
    else:
        print(json.dumps(result, indent=2, allow_nan=False))
