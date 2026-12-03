"""Finite accuracy, exact lower bound and schedule screen for B089."""

import argparse
from decimal import Decimal, localcontext
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform
import re

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments.capture_stories_ffn import CHECKPOINT_HASH, CONFIG, pinned
from experiments.stories_first_layer_fit import energy, layer_zero
from experiments.stories_terminal_table import prime64
from experiments.stories_two_token_rank import model, THREAD_VARIABLES

GATE = Fraction(1, 2000)
DEGREES = (15, 23, 31, 39, 47, 55, 63, 71, 79)
DIRECT = (6, 8, 9, 10, 11, 12)
AFFINE = (2, 3, 4, 5, 6)
RADIUS, TAIL = 19, 12
FIXED, LUT_SCALE, BIN_WIDTH = 1 << 20, 1 << 16, 16
SEED = 0xB089


def centered_sigmoid(x):
    return .5*np.tanh(x*.5)


def exact_logit(raw, reference, q0):
    width, _, layers, heads, kv_heads, vocab, _ = CONFIG
    head, kv = width//heads, width//heads*kv_heads
    words = np.frombuffer(raw, '<f4', offset=28).astype(float)
    offset = vocab*width + layers*width
    wq = words[offset:offset+width*width].reshape(width, width)
    offset += layers*width*width
    wk = words[offset:offset+kv*width].reshape(kv, width)
    embedding, gamma, _, _ = layer_zero(raw)
    normalized = embedding*gamma/np.sqrt(energy(embedding))[:, None]
    query = (normalized @ wq.T).reshape(vocab, heads, head).transpose(1, 0, 2)
    key = (normalized @ wk.T).reshape(vocab, kv_heads, head).repeat(heads//kv_heads, axis=1).transpose(1, 0, 2)
    angle = 10000**(-np.arange(0, head, 2)/head)

    def rotate(x):
        out = np.empty_like(x)
        out[..., ::2] = np.cos(angle)*x[..., ::2]-np.sin(angle)*x[..., 1::2]
        out[..., 1::2] = np.sin(angle)*x[..., ::2]+np.cos(angle)*x[..., 1::2]
        return out

    query = rotate(query)/np.sqrt(head)
    current = -np.sum(query*rotate(key), axis=-1)
    check = key @ query.swapaxes(1, 2) + current[:, None, :]
    if not np.isfinite(check).all() or np.max(np.abs(check-reference)) > 5e-13:
        raise ValueError('logit orientations disagree with the pinned B086 model')
    k, q, bias = (np.rint(x*s).astype(np.int64) for x, s in ((key, FIXED), (query, FIXED), (current, FIXED**2)))
    upper = head*int(np.abs(k).max())*int(np.abs(q).max()) + int(np.abs(bias).max())
    if upper >= (1 << 63):
        raise ValueError('signed integer dot product would overflow')
    logits = k @ q.swapaxes(1, 2) + bias[:, None, :]
    maximum = int(np.abs(logits).max())
    order = 2*32768
    t = (2*maximum)//order*order+1
    while t <= q0 and (t <= 2*maximum or not prime64(t)):
        t += order
    report = {'algebraic_rank_upper': head+1, 'scale': FIXED**2, 'max_word': str(maximum),
              'exact_signed_width_bits': (2*maximum+1).bit_length(),
              'split_plaintext_prime_within_q0': t if t < q0 else None,
              'max_finite_gap_error': float(np.max(np.abs(logits/FIXED**2-reference))),
              'word_sha256_i64le': sha256(logits.astype('<i8').tobytes()).hexdigest()}
    return logits/FIXED**2, report


def next_power(x):
    return 1 << (x-1).bit_length()


def table_model(fraction_bits, affine):
    inv = 1 << fraction_bits
    edge = RADIUS*inv + 1
    coords = np.arange(-edge, edge + 1)
    x = coords/inv
    low, high = centered_sigmoid(x), centered_sigmoid(x + 1/inv)
    slope = (high-low)*inv if affine else np.zeros_like(low)
    intercept = low-x*slope
    tail_mask = (x >= TAIL) | (x + (1/inv if affine else 0) <= -TAIL)
    intercept[tail_mask], slope[tail_mask] = np.sign(x[tail_mask])*.5, 0
    table = np.rint(np.stack([intercept, slope], axis=-1)*LUT_SCALE).astype(int)
    cells = 2
    while cells < next_power(len(coords)):
        assigned = {}
        for index, row in zip(coords, table, strict=True):
            quotient, residue = divmod(int(index), cells)
            word = tuple(map(int, (-1 if quotient % 2 else 1)*row))
            if assigned.setdefault(residue, word) != word:
                break
        else:
            break
        cells *= 2
    folded = np.zeros((cells, 2), dtype=np.int64)
    for index, row in zip(coords, table, strict=True):
        quotient, residue = divmod(int(index), cells)
        folded[residue] = (-1 if quotient % 2 else 1)*row
    if not all(np.array_equal((-1 if int(i)//cells % 2 else 1)*folded[int(i)%cells], row)
               for i, row in zip(coords, table, strict=True)):
        raise ValueError('negacyclic fold lost a reachable table word')
    sectors_degree = None
    if affine:
        stride = len(coords)*BIN_WIDTH
        sectors_degree = next_power(2*stride)
        sectors = np.zeros(sectors_degree, dtype=np.int64)
        sectors[:stride] = table[:, 0].repeat(BIN_WIDTH)
        sectors[stride:2*stride] = table[:, 1].repeat(BIN_WIDTH)
        for within in range(BIN_WIDTH):
            address = np.arange(len(coords))*BIN_WIDTH + within
            if not np.array_equal(np.stack([sectors[address], sectors[stride+address]], axis=1), table):
                raise ValueError('two sector extraction did not return the same interval coefficients')
    return {'arm': 'affine' if affine else 'nearest', 'fraction_bits': fraction_bits,
            'signed_origin': -edge, 'integer_coordinates': len(coords), 'word_bits': LUT_SCALE.bit_length(),
            'max_intercept_word': int(np.max(np.abs(table[:, 0]))), 'max_slope_word': int(np.max(np.abs(table[:, 1]))),
            'folded_cells': cells, 'unfolded_cells': next_power(len(coords)),
            'folded_degree': cells*BIN_WIDTH, 'two_sector_degree': sectors_degree,
            'table_sha256_i64le': sha256(table.astype('<i8').tobytes()).hexdigest(), 'table': table}


def table_values(profile, exact_gap, target):
    phase = exact_gap*(1 << profile['fraction_bits']) + (.5 if profile['arm'] == 'nearest' else 0)

    def fetch(position):
        indices = np.floor(position).astype(int)-profile['signed_origin']
        if np.any(indices < 0) or np.any(indices >= len(profile['table'])):
            raise ValueError('test phase leaves the frozen table')
        weights = profile['table'][indices]
        return (weights[..., 0] + weights[..., 1]*exact_gap)/LUT_SCALE - target

    low, high = fetch(phase-.5), fetch(phase+.5)
    return fetch(phase), np.maximum(np.abs(low), np.abs(high))


def cheb_models(gaps):
    radii = np.ceil(np.max(np.abs(gaps), axis=(1, 2))).astype(int)
    x = np.linspace(0., 1., 4097)
    controls = []
    for degree in DEGREES:
        for label, shape in (('common_radius', (RADIUS,)*len(radii)), ('per_head_radius', radii)):
            coefs = np.array([cheb.chebinterpolate(lambda z: centered_sigmoid(z*r), degree) for r in shape])
            coefs[:, ::2] = 0
            controls.append({'arm': label, 'degree': degree, 'radii': list(map(int, shape)), 'coef': coefs})
        features = cheb.chebvander(x, degree)[:, 1::2]
        truth = centered_sigmoid(RADIUS*x)
        weights = np.ones_like(x)
        for _ in range(10):
            odd, _, _, _ = np.linalg.lstsq(features*weights[:, None], truth*weights, rcond=None)
            errors = np.maximum(np.abs(features @ odd-truth), 1e-16)
            weights *= errors**.25
            weights /= weights.max()
        coeff = np.zeros(degree+1)
        coeff[1::2] = odd
        controls.append({'arm': 'reweighted_common_radius', 'degree': degree,
                         'radii': [RADIUS]*len(radii), 'coef': np.tile(coeff, (len(radii), 1))})
    return controls


def observe(record, error, start):
    absolute = np.abs(error)
    where = np.unravel_index(np.argmax(absolute), absolute.shape)
    value = float(absolute[where])
    if not math.isfinite(value):
        raise ValueError('nonfinite error')
    if record['maximum_abs'] < value:
        record['maximum_abs'] = value
        record['coordinate'] = [start+int(where[0]), int(where[1]), int(where[2])]
    record['square_sum'] += float(np.sum(error*error))


def numerical_screen(gaps, exact, values, wo, tables, polynomials):
    heads, vocab, head = values.shape
    projected = np.einsum('huc,whc->huw', values, wo.reshape(-1, heads, head))
    reference = centered_sigmoid(gaps)
    for arm in tables + polynomials:
        arm['nominal'] = {'maximum_abs': -1., 'square_sum': 0.}
    for arm in tables:
        arm['neighbor_envelope'] = {'maximum_abs': -1., 'square_sum': 0.}
    global_sensitivity = 0.
    for start in range(0, vocab, 16):
        stop = start+16
        difference = projected[:, start:stop, None, :] - projected[:, None, :, :]
        truth = reference[:, start:stop]
        magnitude = np.abs(difference)
        global_sensitivity = max(global_sensitivity, float(magnitude.sum(axis=0).max()))
        for arm in tables:
            nominal, neighbor = table_values(arm, exact[:, start:stop], truth)
            observe(arm['nominal'], np.einsum('huv,huvf->uvf', nominal, difference), start)
            observe(arm['neighbor_envelope'], np.einsum('huv,huvf->uvf', neighbor, magnitude), start)
        for arm in polynomials:
            argument = gaps[:, start:stop] / np.array(arm['radii'])[:, None, None]
            proposal = np.stack([cheb.chebval(z, p) for z, p in zip(argument, arm['coef'], strict=True)])
            observe(arm['nominal'], np.einsum('huv,huvf->uvf', proposal-truth, difference), start)
    for arm in tables + polynomials:
        for metric in ('nominal', 'neighbor_envelope'):
            if metric in arm:
                r = arm[metric]
                r['rms'] = math.sqrt(r.pop('square_sum')/(vocab*vocab*wo.shape[0]))
                r['pass'] = r['maximum_abs'] <= GATE
    return projected, global_sensitivity


def blocked_schedule(coefs, b):
    polys = []
    for p in coefs:
        if b:
            blocks = []
            divisor = [0]*b + [1]
            while len(p) > b:
                p, remainder = cheb.chebdiv(p, divisor)
                blocks.append(remainder)
            blocks.append(p)
        else:
            blocks = [p]
        polys.append(blocks)
    points = np.linspace(-1, 1, 129)
    for orig, parts in zip(coefs, polys, strict=True):
        power = cheb.chebval(points, [0]*b + [1]) if b else 1.
        recovered = sum(cheb.chebval(points, part)*power**i for i, part in enumerate(parts))
        if np.max(np.abs(recovered-cheb.chebval(points, orig))) > 5e-13:
            raise ValueError('blocked polynomial changed the comparison function')
    depths, monomials, mults = {0: 0, 1: 0}, {}, []

    def ct_product(a, bdepth):
        source = max(a, bdepth)
        mults.append(source)
        return source+1

    def t(i):
        if i not in depths:
            depths[i] = ct_product(t(i//2), t((i+1)//2))
        return depths[i]

    def y(i):
        if i not in monomials:
            monomials[i] = t(b) if i == 1 else ct_product(y(i//2), y((i+1)//2))
        return monomials[i]

    coefficient_count, output_depth = 0, 0
    for i in range(max(map(len, polys))):
        used = sorted({j for blocks in polys if i < len(blocks) for j, c in enumerate(blocks[i]) if c != 0})
        if not used:
            continue
        coefficient_count += sum(j > 0 for j in used)
        depth = max(t(j) for j in used) + int(max(used) > 0)
        output_depth = max(output_depth, ct_product(y(i), depth) if i else depth)
    c_gate = output_depth+13  # one value product and W_O before residual level 11
    ct_product(output_depth, 0)
    native_words = sum(2*(c_gate-source+1)*(c_gate-source+2)*32768 for source in mults)
    return {'block_degree': b, 'gate_levels': output_depth, 'gate_input_q_level': c_gate,
            'multiplication_q_levels_including_value': [c_gate-source for source in mults],
            'ct_products_including_value': len(mults), 'linear_coefficient_multiplications': coefficient_count,
            'relinearization_key': 'shared s^2 to s at maximum source prefix',
            'max_l1_coefficient_sum': float(max(sum(np.abs(p).sum() for p in blocks) for blocks in polys)),
            'modeled_native_gadget_row_words': native_words}


def exact_dual(gaps, projected):
    rng = np.random.default_rng(SEED)
    heads, vocab, output = projected.shape
    draw = rng.integers((vocab, vocab, output), size=(8192, 3))
    u, v, k = draw.T
    logit, sensitivity = gaps[:, u, v].T, (projected[:, u, k]-projected[:, v, k]).T
    features = np.sum(cheb.chebvander(logit/RADIUS, 16)*sensitivity[..., None], axis=1)
    target = np.sum(centered_sigmoid(logit)*sensitivity, axis=1)
    rough = target-features @ np.linalg.lstsq(features, target, rcond=None)[0]
    largest = np.argsort(np.abs(rough))[-32:]
    roster = np.unique(np.concatenate([np.arange(32), largest]))
    a = features[roster]
    r = target[roster]-a @ np.linalg.lstsq(a, target[roster], rcond=None)[0]
    # Choose linearly independent rows in the float system, then solve exactly.
    scratch = a.copy()
    pivots = []
    for _ in range(a.shape[1]):
        idx = int(np.argmax(np.linalg.norm(scratch, axis=1)))
        row = scratch[idx].copy()
        scratch -= (scratch @ row/(row @ row))[:, None] * row
        pivots.append(idx)
    if len(set(pivots)) != a.shape[1]:
        raise ValueError('could not find independent certificate columns')

    def dyadic(x):
        return Fraction(float(x))

    precise_matrix, intervals = [], []
    with localcontext() as ctx:
        ctx.prec = 70
        for j in roster:
            row = [Fraction(0)]*17
            lower, upper = Fraction(0), Fraction(0)
            for g, w in zip(logit[j], sensitivity[j], strict=True):
                point, coeff = dyadic(g)/RADIUS, dyadic(w)
                lo, hi = Fraction(1), point
                for i in range(17):
                    row[i] += coeff*lo
                    lo, hi = hi, 2*point*hi-lo
                exp = Decimal.from_float(float(g)).copy_negate().exp()
                low = coeff*(1/(1+Fraction(exp.next_plus()))-Fraction(1, 2))
                high = coeff*(1/(1+Fraction(exp.next_minus()))-Fraction(1, 2))
                lower, upper = lower+min(low, high), upper+max(low, high)
            precise_matrix.append(row)
            intervals.append((lower, upper))
    weights = [Fraction(round(x*(1 << 24))) if i not in pivots else Fraction(0) for i, x in enumerate(r)]
    matrix = [[precise_matrix[i][j] for i in pivots] + [-sum(w*row[j] for w, row in zip(weights, precise_matrix))]
              for j in range(17)]
    for col in range(17):
        pivot = next(i for i in range(col, 17) if matrix[i][col])
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        factor = matrix[col][col]
        matrix[col] = [x/factor for x in matrix[col]]
        for i in range(17):
            if i != col and matrix[i][col]:
                factor = matrix[i][col]
                matrix[i] = [x-factor*y for x, y in zip(matrix[i], matrix[col], strict=True)]
    for i, row in zip(pivots, matrix, strict=True):
        weights[i] = row[-1]
    if any(sum(w*row[j] for w, row in zip(weights, precise_matrix)) for j in range(17)):
        raise ValueError('exact dual did not annihilate the entire polynomial basis')
    lower = sum(min(w*a, w*b) for w, (a, b) in zip(weights, intervals, strict=True))
    upper = sum(max(w*a, w*b) for w, (a, b) in zip(weights, intervals, strict=True))
    bound = max(lower, -upper, 0) / sum(map(abs, weights))
    units = math.floor(bound*(1 << 40))
    return {'maximum_degree': 16, 'rows': len(roster), 'seed': SEED,
            'constraints': draw[roster].tolist(), 'pivot_rows': pivots,
            'fixed_nonpivot_weights': [None if i in pivots else int(x) for i, x in enumerate(weights)],
            'lower_bound_dyadic': [units, 1 << 40], 'lower_bound': units/(1 << 40),
            'rules_out_degree': Fraction(units, 1 << 40) > GATE}


def cap_comparison(ckks, table, q, p, lwe):
    """Compare the raw shared CKKS closure before entering any bridge."""
    g_level = ckks['schedule']['gate_input_q_level']
    hybrid_level = 14 if table['arm'] == 'affine' else 13

    def bytes_at_level(level):
        return 2*32768*8*(level+1)*(level+2)  # native one-P singleton layout

    # Use packing indexed by head + 8*feature. The three folds also
    # serve W_O at level 12, including after a returned sigmoid.
    def caps(level):
        return {'relinearization': level+1, **{f'rotation_{k}': level for k in (8, 16, 32)}}

    native, hybrid = caps(g_level), caps(hybrid_level)
    delta = sum(bytes_at_level(native[k])-bytes_at_level(hybrid[k]) for k in native)
    folded_payload = 4*lwe*table['folded_degree']*8
    sectors_payload = 4*lwe*table['two_sector_degree']*8 if table['two_sector_degree'] else None
    q = q.copy()
    candidate = ((1 << 34)//65536)*65536 + 1
    while len(q) <= g_level+1:
        if candidate not in q+p and prime64(candidate):
            q.append(candidate)
        candidate += 65536
    qp = math.prod(q[:g_level+2])*p[0]
    return {'geometry_shared_logit_ingress': 'real CKKS with head + 8*feature and replicated heads',
            'native_key_caps': native, 'hybrid_key_caps_before_counting_bridge_keys': hybrid,
            'hypothetical_q_for_native': q[:g_level+2], 'ordinary_one_p': p[0],
            'native_qp_product': str(qp), 'native_log2_qp': math.log2(qp),
            'raw_shared_key_delta_bytes': delta,
            'raw_one_digit_folded_bsk_bytes': folded_payload,
            'raw_one_digit_sector_bsk_bytes': sectors_payload,
            'remaining_raw_bridge_budget_using_folded_bsk_bytes': delta-folded_payload}


def mixed_index_witness(gaps, exact, projected, selected):
    u, v, feature = selected['neighbor_envelope']['coordinate']
    p = table_model(selected['fraction_bits'], True)
    argument = exact[:, u, v]
    phase = argument*(1 << selected['fraction_bits'])
    lo = np.floor(phase-.5).astype(int)-p['signed_origin']
    hi = np.floor(phase+.5).astype(int)-p['signed_origin']
    weights = projected[:, u, feature]-projected[:, v, feature]
    target = centered_sigmoid(gaps[:, u, v])
    choices = np.stack([(p['table'][a, 0]+p['table'][d, 1]*argument)/LUT_SCALE-target
                        for a in (lo, hi) for d in (lo, hi)]) * weights
    return {'coordinate': [u, v, feature], 'min_feature_error': float(choices.min(axis=0).sum()),
            'max_feature_error': float(choices.max(axis=0).sum()),
            'scope': 'intercept and slope can independently resolve to either allowed adjacent bin'}


def shared_mvb(table, sensitivity, lwe, ckks):
    p = table_model(table['fraction_bits'], True)
    n = p['folded_degree']
    cells = p['folded_cells']
    folded = np.zeros((cells, 2), dtype=np.int64)
    coords = np.arange(len(p['table'])) + p['signed_origin']
    for j, word in zip(coords, p['table'], strict=True):
        quotient, residue = divmod(int(j), cells)
        folded[residue] = (-1 if quotient % 2 else 1)*word
    polynomial = folded.repeat(BIN_WIDTH, axis=0)
    negate_wrapped_x_product = np.roll(polynomial, 1, axis=0)
    negate_wrapped_x_product[0] *= -1
    difference = polynomial-negate_wrapped_x_product
    # Convolution with the all-ones polynomial in Z[X]/(X^N+1).
    reconstructed = 2*difference.cumsum(axis=0)-difference.sum(axis=0)
    if not np.array_equal(reconstructed, 2*polynomial):
        raise ValueError('multi-value difference did not reconstruct both tables')
    exponents = (coords[:, None]*BIN_WIDTH + np.arange(BIN_WIDTH)).ravel()
    words = reconstructed[exponents % n]//2
    signed = np.where((exponents//n)[:, None] % 2, -words, words)
    if not np.array_equal(signed, p['table'].repeat(BIN_WIDTH, axis=0)):
        raise ValueError('multi-value difference lost a signed bin or rotation position')
    l1 = list(map(int, np.abs(difference).sum(axis=0)))
    margin = float(GATE)-table['neighbor_envelope']['maximum_abs']
    extprod, cp = 8*4*lwe*n, 32*n
    return {'ring_degree': n, 'blind_rotations': 8, 'returned_samples': 16,
            'signed_coordinates_times_rotation_positions_checked': len(exponents),
            'difference_nonzero': np.count_nonzero(difference, axis=0).tolist(),
            'difference_l1_A_D': l1, 'difference_l2_squared_A_D': (difference*difference).sum(axis=0).tolist(),
            'torus_word_step': 1/(2*LUT_SCALE),
            'eta_torus_supremum_ignoring_other_errors': margin/(2*sensitivity*(l1[0]+RADIUS*l1[1])),
            'optimistic_expanded_br_row_words': extprod, 'public_poly_component_product_words': cp,
            'relative_two_word_counts_to_ckks': (extprod+cp)/ckks['schedule']['modeled_native_gadget_row_words']}


def run(checkpoint, b082, b036):
    threads = {key: os.environ.get(key) for key in THREAD_VARIABLES}
    if any(value != '1' for value in threads.values()):
        raise ValueError('configure one numerical worker')
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, 'checkpoint')
    q_archive, torus_archive = b082.read_bytes(), b036.read_bytes()
    parameters = json.loads(q_archive)
    q, p = parameters['q'], parameters['p']
    profile = re.search(rb'lwe_n=(\d+) glwe_k=1 glwe_N=2048', torus_archive)
    if profile is None or type(q[0]) is not int:
        raise ValueError('missing exact archive parameters')
    lwe = int(profile[1])
    _, wo, values, _, gaps = model(raw)
    exact, logit = exact_logit(raw, gaps, q[0])
    tables = [table_model(b, False) for b in DIRECT] + [table_model(b, True) for b in AFFINE]
    polynomials = cheb_models(gaps)
    projected, sensitivity = numerical_screen(gaps, exact, values, wo, tables, polynomials)
    dual = exact_dual(gaps, projected)
    ckks = []
    for arm in polynomials:
        coefs = arm.pop('coef')
        if arm['nominal']['pass']:
            options = [blocked_schedule(coefs, block) for block in (0, 4, 8, 16)]
            best = min(options, key=lambda c: (c['gate_levels'], c['ct_products_including_value'], c['linear_coefficient_multiplications']))
            arm['schedule'] = best
            arm['coefficients_sha256_f64le'] = sha256(coefs.astype('<f8').tobytes()).hexdigest()
            arm['coefficients'] = coefs.tolist()
            ckks.append(arm)
    ckks_best = min(ckks, key=lambda a: (a['schedule']['gate_levels'], a['schedule']['ct_products_including_value'],
                                         a['schedule']['linear_coefficient_multiplications'], a['nominal']['maximum_abs'])) if ckks else None
    for arm in ckks:
        if arm is not ckks_best:
            del arm['coefficients']
    for arm in tables:
        del arm['table']
        rotations = 16 if arm['arm'] == 'affine' else 8
        arm['classical_br_calls'] = rotations
        arm['output_lwe_samples_to_repack'] = rotations
        arm['optimistic_folded_extprod_words'] = 4*lwe*arm['folded_degree']*rotations
        if arm['two_sector_degree']:
            arm['optimistic_sector_extprod_words'] = 4*lwe*arm['two_sector_degree']*8
        if ckks_best and arm['neighbor_envelope']['pass']:
            arm['relative_folded_to_ckks_words'] = arm['optimistic_folded_extprod_words']/ckks_best['schedule']['modeled_native_gadget_row_words']
    passing = [arm for arm in tables if arm['neighbor_envelope']['pass']]
    smallest = min(passing, key=lambda a: a['optimistic_folded_extprod_words']) if passing else None
    if smallest and ckks_best:
        geometry = cap_comparison(ckks_best, smallest, q, p, lwe)
        spare = float(GATE)-smallest['neighbor_envelope']['maximum_abs']
        smallest['error_margin_before_backend'] = spare
        smallest['individual_equal_A_and_D_error_budget_ignoring_other_backend_error'] = spare/(sensitivity*(RADIUS+1))
        if smallest['arm'] == 'affine':
            smallest['index_mismatch_witness'] = mixed_index_witness(gaps, exact, projected, smallest)
            smallest['shared_mvb'] = shared_mvb(smallest, sensitivity, lwe, ckks_best)
    else:
        geometry = None
    sources = ('stories_two_token_rank.py', 'stories_terminal_table.py', 'stories_first_layer_fit.py', 'capture_stories_ffn.py')
    return {'schema': 'mollu/batch-089/two-token-lut/v1', 'model_hash': CHECKPOINT_HASH,
            'environment': {'platform': platform.platform(), 'python': platform.python_version(), 'numpy': np.__version__, 'workers': threads},
            'source_sha256': {p.name: sha256(p.read_bytes()).hexdigest() for p in [Path(__file__), *(Path(__file__).with_name(f) for f in sources)]},
            'archive_sha256': {'b082': sha256(q_archive).hexdigest(), 'b036': sha256(torus_archive).hexdigest()},
            'finite_pairs': gaps.shape[1]*gaps.shape[2], 'features': wo.shape[0], 'gate': float(GATE), 'exact_logit': logit,
            'max_sum_abs_output_head_sensitivity': sensitivity, 'tested_tables': tables, 'selected_table': smallest,
            'ckks_controls': polynomials, 'selected_ckks': ckks_best, 'exact_dual': dual, 'B036_lwe_dimension': lwe,
            'counterfactual_raw_cap_comparison': geometry,
            'assumed_rotation_steps_per_cell': BIN_WIDTH, 'ordinary_w_o_shifts': list(range(1, 8))+list(range(8, 64, 8)),
            'ordinary_successor_entry_level': 11}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--b082-qualification', type=Path, required=True)
    parser.add_argument('--b036-receipt', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.checkpoint, args.b082_qualification, args.b036_receipt), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
