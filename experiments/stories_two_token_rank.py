"""Screen a shared factorization of the public two-token attention gate."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform

import numpy as np

from experiments.capture_stories_ffn import CHECKPOINT_HASH, CONFIG, layer_weights, pinned
from experiments.stories_first_layer_fit import energy, gate_fit, layer_zero, silu
from experiments.stories_grade_orbit import compare_c
from experiments.stories_terminal_table import prime64


RANKS = (4, 8, 16, 24, 32, 48, 64, 96, 128)
ACCURACY = Fraction(1, 2000)
EXPONENTS = range(8, 33)
RING_DEGREE = 32768
THREAD_VARIABLES = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')


def model(raw):
    d, _, layers, heads, kv_heads, vocab, _ = CONFIG
    head, kv = d // heads, d // heads * kv_heads
    words = np.frombuffer(raw, '<f4', offset=28)
    offset = vocab*d + layers*d
    projections = []
    for width in (d, kv, kv, d):
        projections.append(words[offset:offset + width*d].reshape(width, d).astype(np.float64))
        offset += layers*width*d
    wq, wk, wv, wo = projections
    embedding, gamma, _, _ = layer_zero(raw)
    normalized = embedding * gamma / np.sqrt(energy(embedding))[:, None]

    def head_view(weight, count):
        values = (normalized @ weight.T).reshape(vocab, count, head)
        return values.repeat(heads // count, axis=1).transpose(1, 0, 2)

    def paired(value):
        return value[..., ::2] + 1j*value[..., 1::2]

    phase = np.exp(1j / 10000**(np.arange(0, head, 2) / head))
    query = paired(head_view(wq, heads)) * phase
    key = paired(head_view(wk, kv_heads))
    previous = (key.conj() @ query.swapaxes(1, 2)).real
    current = ((key * phase).conj() * query).real.sum(axis=-1)
    gaps = (previous - current[:, None, :]) / np.sqrt(head)
    gate = 1 / (1 + np.exp(-gaps))
    if not np.isfinite(gate).all():
        raise ValueError('nonfinite two-key attention')
    return embedding, wo, head_view(wv, kv_heads), gate, gaps


def verify_bos(raw, embedding, wo, values, gates, trace):
    share = gates[:, 1, :, None]
    context = share*values[:, 1, None, :] + (1-share)*values
    residual = embedding + context.transpose(1, 0, 2).reshape(embedding.shape) @ wo.T
    _, _, _, gamma_ffn = layer_zero(raw)
    normalized = residual * gamma_ffn / np.sqrt(energy(residual))[:, None]
    words, fields = layer_weights(raw)

    def weights(name):
        field = fields[name]
        return np.frombuffer(words, '<f4', math.prod(field['shape']), 4*field['offset']).reshape(field['shape'])

    g, u = normalized @ weights('w1').T, normalized @ weights('w3').T
    y = (silu(g)*u) @ weights('w2').T
    return compare_c(trace, {'x': normalized, 'g': g, 'u': u, 'y': y})


def packing_check():
    """Compare two native row folds with exact Gaussian-integer folding."""
    left = np.array([[2, -5, 3, 1], [-1, 6, 3, 0]])
    right = np.array([[7, 3, -4, 8], [3, 2, -5, 0]])
    left_weighted = left * np.array([5, 2])[:, None]
    left_weighted[:, -1] = 1
    right_weighted = right * np.array([7, -3])[:, None]
    left[:, -1] = 0
    right_weighted[:, -1] = 0
    rows = np.stack([left_weighted*right, -left*right_weighted])
    pair_product = (left_weighted + 1j*left) * (right + 1j*right_weighted)
    folded = pair_product + pair_product.conj()
    for bit in (1, 2):
        rows = rows + np.roll(rows, bit, axis=-1)
        folded = folded + np.roll(folded, bit, axis=-1)
    expected = np.sum(left_weighted*right - left*right_weighted, axis=1)[:, None]
    split_field = 257
    if not np.all(rows.sum(axis=0) % split_field == expected % split_field) or not np.all(folded == 2*expected):
        raise ValueError('rank or conjugate/row-swap fold changed a feature sum')
    return {'rank_period': 4, 'split_field': split_field, 'feature_sums': expected[:, 0].tolist()}


def factors_and_errors(embedding, wo, values, gates):
    u, singular, vh = np.linalg.svd(gates, full_matrices=False)
    root = np.sqrt(singular[:, None, :RANKS[-1]])
    left = u[:, :, :RANKS[-1]] * root
    right = vh[:, :RANKS[-1], :].swapaxes(1, 2) * root
    heads, vocab, head = values.shape
    projected = np.einsum('huc,whc->huw', values, wo.reshape(-1, heads, head))
    unary = projected.sum(axis=0) + embedding
    observations = [{'rank': r, 'maximum_abs': -1, 'maximum_gate_abs': 0, 'sum_square': 0} for r in RANKS]
    largest = {'clear_abs': -1}
    for start in range(0, vocab, 16):
        stop = start + 16
        gate_slice = gates[:, start:stop]
        difference = projected[:, start:stop, None, :] - projected[:, None, :, :]
        reference = unary[None] + np.einsum('huv,huvf->uvf', gate_slice, difference)
        point = np.unravel_index(np.argmax(np.abs(reference)), reference.shape)
        magnitude = float(abs(reference[point]))
        if largest['clear_abs'] < magnitude:
            largest = {'clear_abs': magnitude, 'previous': int(start + point[0]),
                       'current': int(point[1]), 'feature': int(point[2])}
        for observation in observations:
            rank = observation['rank']
            delta = left[:, start:stop, :rank] @ right[:, :, :rank].swapaxes(1, 2) - gate_slice
            error = np.einsum('huv,huvf->uvf', delta, difference)
            point = np.unravel_index(np.argmax(np.abs(error)), error.shape)
            magnitude = float(abs(error[point]))
            if not math.isfinite(magnitude):
                raise ValueError('nonfinite post-projection rank error')
            if observation['maximum_abs'] < magnitude:
                observation['maximum_abs'] = magnitude
                observation['worst_coordinate'] = [int(start + point[0]), int(point[1]), int(point[2])]
            observation['maximum_gate_abs'] = max(observation['maximum_gate_abs'], float(np.max(np.abs(delta))))
            observation['sum_square'] += float(np.sum(error*error))
    for observation in observations:
        observation['rms'] = math.sqrt(observation.pop('sum_square') / (vocab*vocab*embedding.shape[1]))
        observation['passes_finite_gate'] = observation['maximum_abs'] <= ACCURACY
    return left, right, observations, largest


def dyadic_ceil(values):
    scale = 1 << 24
    scaled = np.ceil(np.abs(values) * scale)
    if not np.isfinite(scaled).all() or np.max(scaled) >= (1 << 48):
        raise ValueError('dyadic bounds exceed exact 64-bit sum envelope')
    return scaled.astype(np.int64), scale


def effect_bounds(embedding, wo, values, left, right):
    left_grid, unit = dyadic_ceil(left)
    right_grid, _ = dyadic_ceil(right)
    value_grid, _ = dyadic_ceil(values)
    from_left, from_right, signal = [], [], []
    for left_head, right_head, v_head in zip(left_grid, right_grid, value_grid, strict=True):
        left_one = Fraction(int(left_head.sum(axis=1).max()), unit)
        right_one = Fraction(int(right_head.sum(axis=1).max()), unit)
        gate_abs = min(left_one * Fraction(int(right_head.max()), unit),
                       right_one * Fraction(int(left_head.max()), unit))
        for entry in v_head.max(axis=0):
            value_abs = Fraction(int(entry), unit)
            from_left.append(right_one*(1+value_abs))
            from_right.append(left_one*(1+value_abs))
            signal.append(value_abs*(1+2*gate_abs))
    abs_wo = [[Fraction(float(abs(w))) for w in row] for row in wo]

    def amplify(vector):
        return max(sum(w*v for w, v in zip(row, vector, strict=True)) for row in abs_wo)

    return (from_left, from_right, signal, [amplify(x) for x in (from_left, from_right, signal)],
            max(map(sum, abs_wo)), Fraction(float(np.max(np.abs(embedding)))))


def fixed_point_exponents(embedding, wo, values, left, right, budget):
    a, b, signal, weighted, wo_norm, emb_amp = effect_bounds(embedding, wo, values, left, right)
    count, rank = len(signal), left.shape[-1]
    a_sum, b_sum, signal_sum = map(sum, (a, b, signal))
    best_key, best = None, None
    unit_error = {i: Fraction(1, 2 << i) for i in range(8, 97)}
    for fa in EXPONENTS:
        for fb in EXPONENTS:
            ea, eb = unit_error[fa], unit_error[fb]
            ec = 2*rank*ea*eb + unit_error[fa+fb]
            context_sum_err = a_sum*ea + b_sum*eb + count*ec
            inherited = weighted[0]*ea + weighted[1]*eb + wo_norm*ec
            for fw in EXPONENTS:
                total = fa+fb+fw
                key = (total, max(fa, fb, fw), fa, fb, fw)
                if best_key is not None and best_key <= key:
                    break
                error = inherited + unit_error[fw]*(signal_sum+context_sum_err) + unit_error[total]
                if error <= budget:
                    best_key = key
                    context = max(m+ea*aa+eb*bb+ec for m, aa, bb in zip(signal, a, b, strict=True))
                    output = weighted[2] + emb_amp + error
                    best = {'exponents': [fa, fb, fw], 'output_total_exponent': total,
                            'quantization_abs_upper_bound': [str(error.numerator), str(error.denominator)],
                            'quantization_abs_upper_bound_decimal': float(error),
                            'context_abs_word_upper_bound': math.ceil(context*(1 << (fa+fb))),
                            'residual_abs_word_upper_bound': math.ceil(output*(1 << total))}
                    break
    return best


def exact_output_witness(point, embedding, wo, values, left, right, exponents):
    u, v, feature = (point[key] for key in ('previous', 'current', 'feature'))
    fa, fb, fw = exponents
    sa, sb, sw = 1 << fa, 1 << fb, 1 << fw

    def exact_binary64(x):
        return Fraction(float(x))

    context = []
    for head in range(values.shape[0]):
        l = [exact_binary64(x) for x in left[head, u]]
        r = [exact_binary64(x) for x in right[head, v]]
        for old, current in zip(values[head, u], values[head, v], strict=True):
            old, current = exact_binary64(old), exact_binary64(current)
            word = round(current*sa*sb)
            for lj, rj in zip(l, r, strict=True):
                word += round(lj*old*sa)*round(rj*sb) - round(lj*sa)*round(rj*current*sb)
            context.append(word)
    output = []
    for row, residual in zip(wo, embedding[v], strict=True):
        weighted = sum(round(exact_binary64(w)*sw)*y for w, y in zip(row, context, strict=True))
        output.append(weighted + round(exact_binary64(residual)*sa*sb*sw))
    return {'pair': [u, v], 'feature': feature, 'feature_word': str(output[feature]),
            'max_context_word': max(map(abs, context)), 'max_residual_word': max(map(abs, output)),
            'energy_word': sum(z*z for z in output)}


def activation_witness(f):
    coeff, _ = gate_fit()
    coefficients = [Fraction(float(c)) for c in coeff]
    x = Fraction((1 << f)-1, 1 << f)
    prev, current = Fraction(1), x
    result = coefficients[0]
    for scalar in coefficients[1:]:
        result += scalar * current
        prev, current = current, 2*x*current-prev
    nominal = 8*f + max(c.denominator.bit_length()-1 for c in coefficients)
    return {'normalized_input_grid_exponent': f, 'nominal_no_rounding_exponent': nominal,
            'domain_witness': '1-2^-F on [-1,1], independent of token reachability',
            'exact_numerator': str(result.numerator), 'exact_denominator': str(result.denominator),
            'reduced_numerator_abs': abs(result.numerator)}


def modulus_sizing(absolute_bound, stock_q0, exclusions):
    report = {'signed_width_bits': (2*absolute_bound+1).bit_length(), 'abs_word': str(absolute_bound)}
    for profile, limit in (('matched_q0', stock_q0), ('61_bit_limb_ceiling', (1 << 61)-1)):
        primes, product = [], 1
        order = 2*RING_DEGREE
        candidate = (limit-1) // order * order + 1
        while product <= 2*absolute_bound:
            if candidate <= 1:
                raise ValueError('out of split plaintext fields')
            if candidate not in exclusions and prime64(candidate):
                primes.append(candidate)
                product *= candidate
            candidate -= order
        report[profile] = {'count': len(primes), 'split_primes': primes, 'product': str(product)}
    return report


def packing_costs(rank, modelled):
    padded_ranks = 1 << rank.bit_length()
    folds = [64 << i for i in range(padded_ranks.bit_length()-1)]
    projection = list(range(1, 8)) + list(range(8, 64, 8))
    if 64*padded_ranks > RING_DEGREE//2:
        raise ValueError('padded rank blocks do not fit')
    common = {'rank_period_including_unary_v': padded_ranks, 'rank_fold_rotations': folds,
              'ciphertexts_including_unary_residual': 3, 'ciphertext_products_and_relinearizations': 1,
              'separate_w_o_diagonals': 64, 'w_o_eight_by_eight_bsgs_nonzero_rotations': projection,
              'degree_one_ciphertext_raw_coefficient_bytes_per_q_limb': 2*RING_DEGREE*8}
    if modelled:
        bound = modelled['stage_bounds']['rms_energy_witness']
        common['direct_bgv_separate_packets_if_provisioned_through_energy_witness'] = {
            'three_inputs_per_field': 3,
            'matched_q0': 3*bound['matched_q0']['count'],
            '61_bit_limb_ceiling': 3*bound['61_bit_limb_ceiling']['count'],
        }
    return {**common, 'ckks': {'active_complex_slots': 64*padded_ranks, 'conjugations': 1},
            'bgv_per_plaintext_limb': {'active_integer_slots': 128*padded_ranks, 'row_swaps': 1}}


def run(checkpoint, trace, qualifier):
    threads = {name: os.environ.get(name) for name in THREAD_VARIABLES}
    if any(value != '1' for value in threads.values()):
        raise ValueError('set the OpenBLAS, OpenMP, and Accelerate worker limits to one')
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, 'checkpoint')
    recorded = qualifier.read_bytes()
    control = json.loads(recorded)
    q = control['q']
    if control['ring_degree'] != RING_DEGREE or not all(type(x) is int for x in q):
        raise ValueError('stock CKKS comparison needs the actual exact modulus list')
    exact_check = packing_check()
    embedding, wo, values, gates, gaps = model(raw)
    c_check = verify_bos(raw, embedding, wo, values, gates, trace)
    left, right, ranks, witness_point = factors_and_errors(embedding, wo, values, gates)
    passing = next((x for x in ranks if x['passes_finite_gate']), None)
    chosen = passing if passing else min(ranks, key=lambda x: x['maximum_abs'])
    rank = chosen['rank']
    budget = ACCURACY - Fraction(chosen['maximum_abs']) if passing else ACCURACY
    left, right = left[:, :, :rank], right[:, :, :rank]
    modelled = fixed_point_exponents(embedding, wo, values, left, right, budget)
    if modelled:
        witness = exact_output_witness(witness_point, embedding, wo, values, left, right, modelled['exponents'])
        upper = modelled['residual_abs_word_upper_bound']
        if witness['max_context_word'] > modelled['context_abs_word_upper_bound'] or witness['max_residual_word'] > upper:
            raise ValueError('exact fixed-point witness violated the modeled bound')
        activation = activation_witness(modelled['output_total_exponent'])
        bounds = {'context_upper': modelled.pop('context_abs_word_upper_bound'),
                  'attention_residual_upper': modelled.pop('residual_abs_word_upper_bound'),
                  'rms_energy_upper': embedding.shape[1]*upper*upper,
                  'attention_residual_witness': witness.pop('max_residual_word'),
                  'rms_energy_witness': witness.pop('energy_word'),
                  'degree_eight_numerator_domain_witness': activation.pop('reduced_numerator_abs')}
        exclusions = set(q + control['p'])
        modelled.update({'stage_bounds': {name: modulus_sizing(x, q[0], exclusions) for name, x in bounds.items()},
                         'witness': {**witness, 'max_context_word': str(witness['max_context_word'])},
                         'illustrative_activation': activation})
    files = ('capture_stories_ffn.py', 'stories_first_layer_fit.py', 'stories_grade_orbit.py', 'stories_terminal_table.py')
    sources = [Path(__file__), *(Path(__file__).with_name(f) for f in files)]
    return {'schema': 'mollu/batch-086/two-token-rank/v1',
            'source_sha256': {p.name: sha256(p.read_bytes()).hexdigest() for p in sources},
            'checkpoint_sha256': CHECKPOINT_HASH, 'system': platform.platform(),
            'python': platform.python_version(), 'numpy': np.__version__, 'thread_limits': threads,
            'exact_packing_check': exact_check,
            'recorded_ckks_profile_sha256': sha256(recorded).hexdigest(), 'stock_first_ciphertext_prime': q[0],
            'logit_gap_range': list(map(float, [gaps.min(), gaps.max()])), 'pinned_c_bos_slice_check': c_check,
            'finite_ordered_pairs': gates.shape[1]*gates.shape[2], 'features': embedding.shape[1],
            'gate_sha256_f64le': sha256(gates.astype('<f8').tobytes()).hexdigest(),
            'tested_ranks': ranks, 'selected_passing_rank': passing['rank'] if passing else None,
            'fixed_point_rank': rank, 'fixed_point_perturbation_budget': float(budget),
            'fixed_point_eligible_rank': bool(passing), 'fixed_point_model': modelled,
            'packing': packing_costs(rank, modelled)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--b054-trace', type=Path, required=True)
    parser.add_argument('--b082-qualification', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.checkpoint, args.b054_trace, args.b082_qualification), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
