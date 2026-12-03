"""Replay position-one query normalization on the pinned Stories260K cache."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments.capture_stories_ffn import CHECKPOINT_HASH, CONFIG, pinned
from experiments.stories_first_layer_fit import EPSILON, NORM_DOMAINS, energy, norm_fit
from experiments.stories_two_token_rank import model as original_roster


ROOT = Path(__file__).resolve().parents[1]
SOURCE_BASE = '20a5af9e5faca1434d977e98587c639e7cc94e8d'
THREADS = ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS')
GATE = 5e-4
CHECK_TOLERANCE = 5e-12
DEGREES = tuple(range(1, 11))


def digest(values):
    return sha256(np.ascontiguousarray(values, dtype='<f8').tobytes()).hexdigest()


def extent(values):
    if not np.isfinite(values).all():
        raise ValueError('nonfinite model values')
    return [float(np.min(values)), float(np.max(values))]


def load_weights(raw):
    d, _, layers, heads, kv_heads, vocab, _ = CONFIG
    head = d // heads
    kv = kv_heads * head
    shape = ((vocab, d), (layers, d), (layers, d, d), (layers, kv, d),
             (layers, kv, d), (layers, d, d))
    size = [math.prod(s) for s in shape]
    words = np.frombuffer(raw, '<f4', count=sum(size), offset=28).astype(np.float64)
    segments = np.split(words, np.cumsum(size[:-1]))
    embedding, *layer_tensors = (x.reshape(s) for x, s in zip(segments, shape, strict=True))
    gamma, q, k, v, out = (x[0] for x in layer_tensors)
    return embedding, gamma, (q, k, v), out


def rotary(x, position):
    theta = position / 10000**(np.arange(0, x.shape[-1], 2) / x.shape[-1])
    re, im = x[..., ::2], x[..., 1::2]
    rotated = np.empty_like(x)
    rotated[..., ::2] = np.cos(theta)*re - np.sin(theta)*im
    rotated[..., 1::2] = np.sin(theta)*re + np.cos(theta)*im
    return rotated


def projections(cols, weights):
    d, _, _, heads, kv_heads, vocab, _ = CONFIG
    head = d // heads
    return tuple((cols @ weight.T).reshape(vocab, count, head).transpose(1, 0, 2)
                 for weight, count in zip(weights, (heads, kv_heads, kv_heads), strict=True))


def scores(q, past_key, current_key):
    h, _, width = q.shape
    groups = np.arange(h) // (h // past_key.shape[0])
    scaled_q = q / math.sqrt(width)
    previous = past_key[groups] @ scaled_q.swapaxes(1, 2)
    current = np.sum(current_key[groups] * scaled_q, axis=-1)
    return previous, current


def sigmoid(gap):
    small = np.exp(-np.abs(gap))
    return np.where(gap >= 0, 1/(1+small), small/(1+small))


def exact_fixture():
    """Four width-two query heads and two GQA groups on two half rows."""
    q = [3, -2, 4, 0, -3, 1, 2, 7]
    k_cache = [2, 1, -3, 4]
    k_raw = [4, 1, -2, 5]
    v_cache = [1, -5, 0, 6]
    v_raw = [-2, 1, 3, 8]
    r = Fraction(3, 5)
    half = 8
    def expand(x):
        return [x[2*(j//4)+j%2] for j in range(half)]

    def pair(x, y):
        return x + y

    def fold_heads(x):
        summed = [v+x[(i+1) % len(x)] for i, v in enumerate(x)]
        anchors = [x if i%2 == 0 else 0 for i, x in enumerate(summed)]
        return [v+anchors[(i-1) % len(x)] for i, v in enumerate(anchors)]

    def multiply(a, b):
        return [x*y for x, y in zip(a, b, strict=True)]

    native_q = [r*x for x in q]
    stored_k = [r*x for x in k_raw]
    stored_v = [r*x for x in v_raw]
    native = fold_heads(multiply(pair(native_q, native_q), pair(expand(k_cache), expand(stored_k))))
    unmoved = fold_heads(multiply(pair(q, q), pair(expand(k_cache), expand(k_raw))))
    late = multiply(unmoved, pair([r]*half, [r*r]*half))
    if native != late:
        raise ValueError('packed delayed dot disagrees with native dot')
    # The two independently stored value rows keep their native feature layout.
    weights = [Fraction(h+1, 6) for h in range(4) for _ in range(2)]
    values = multiply(pair(expand(v_cache), expand(stored_v)), pair(weights, [1-x for x in weights]))
    context = [values[j] + values[half+j] for j in range(half)]
    return {'raw_dot_anchors': unmoved[::2], 'exact_normalized_dot_anchors': [str(x) for x in late[::2]],
            'current_k': [str(x) for x in stored_k], 'current_v': [str(x) for x in stored_v],
            'ordinary_context': [str(x) for x in context]}


def projected_values(value, output):
    width = value.shape[-1]
    heads = output.shape[1] // width
    groups = np.arange(heads) // (heads // value.shape[0])
    return np.einsum('hvc,fhc->hvf', value[groups], output.reshape(-1, heads, width))


def diagonal_support(weights, gamma, output):
    width, _, _, heads, kv_heads, _, _ = CONFIG
    head = width // heads
    q, k, v = weights

    def map_rows(matrix, count, position):
        packed = (matrix*gamma).reshape(count, head, width).transpose(0, 2, 1)
        if position:
            packed = rotary(packed, position)
        return packed.transpose(0, 2, 1).repeat(heads//count, axis=0).reshape(width, width)

    maps = {'q': map_rows(q, heads, 1), 'k': map_rows(k, kv_heads, 1),
            'v': map_rows(v, kv_heads, 0), 'w_out': output}
    result = {}
    for name, matrix in maps.items():
        rows, cols = np.nonzero(matrix)
        offsets = set(cols - rows)
        result[name] = {'ordinary_zero_padded_64_slots': len(offsets),
                        'cyclic_64_period_with_replicated_input': len({d % width for d in offsets})}
    return result


def observe(stats, start, got, fitted, original):
    error = got - fitted
    absolute = np.abs(error)
    extent(absolute)
    point = np.unravel_index(int(np.argmax(absolute)), absolute.shape)
    if absolute[point] > stats['maximum_abs']:
        stats['maximum_abs'] = float(absolute[point])
        stats['worst_coordinate'] = [start + int(point[0]), int(point[1]), int(point[2])]
    stats['fitted_sum_square'] += float(np.sum(error**2))
    reference = np.sum(original**2, axis=-1)
    if np.any(reference <= 0):
        raise ValueError('zero original output energy')
    original_error = np.sum((got-original)**2, axis=-1)
    stats['original_sum_square'] += float(np.sum(original_error))
    stats['original_worst_relative_l2'] = max(stats['original_worst_relative_l2'],
                                               math.sqrt(float(np.max(original_error/reference))))
    residual_energy = np.mean(got**2, axis=-1) + EPSILON
    stats['next_energy'][0] = min(stats['next_energy'][0], float(residual_energy.min()))
    stats['next_energy'][1] = max(stats['next_energy'][1], float(residual_energy.max()))
    lower, upper = NORM_DOMAINS[1]
    stats['next_energy_below_interval'] += int(np.count_nonzero(residual_energy < lower))
    stats['next_energy_above_interval'] += int(np.count_nonzero(residual_energy > upper))


def evaluate_roster(embedding, output, vfit, vtrue, fitted_gap, exact_gap, r2_gap, past, self_raw, reciprocal):
    def initial():
        return {'maximum_abs': -1, 'fitted_sum_square': 0, 'original_sum_square': 0,
                'original_worst_relative_l2': 0, 'next_energy': [math.inf, -math.inf],
                'next_energy_below_interval': 0, 'next_energy_above_interval': 0}

    estimates = {'native_fitted': initial(), 'exact_delayed_fitted_r_squared': initial()}
    estimates.update({f'reciprocal_degree_{d}': initial() for d in reciprocal})
    pv_fit, pv_true = projected_values(vfit, output), projected_values(vtrue, output)
    cur_fit, cur_true = pv_fit.sum(axis=0) + embedding, pv_true.sum(axis=0) + embedding
    vocab, width = embedding.shape
    reference_energy = 0.0
    for start in range(0, vocab, 16):
        region = slice(start, start+16)
        delta_fit = pv_fit[:, region, None, :] - pv_fit[:, None, :, :]
        delta_orig = pv_true[:, region, None, :] - pv_true[:, None, :, :]
        original = cur_true[None] + np.einsum('huv,huvf->uvf', sigmoid(exact_gap[:, region]), delta_orig)
        fitted = cur_fit[None] + np.einsum('huv,huvf->uvf', sigmoid(fitted_gap[:, region]), delta_fit)
        exact_delayed = cur_fit[None] + np.einsum('huv,huvf->uvf', sigmoid(r2_gap[:, region]), delta_fit)
        observe(estimates['native_fitted'], start, fitted, fitted, original)
        observe(estimates['exact_delayed_fitted_r_squared'], start, exact_delayed, fitted, original)
        for degree, h in reciprocal.items():
            gap = past[:, region] - (h[None, :]*self_raw)[:, None, :]
            restored = cur_fit[None] + np.einsum('huv,huvf->uvf', sigmoid(gap), delta_fit)
            observe(estimates[f'reciprocal_degree_{degree}'], start, restored, fitted, original)
        reference_energy += float(np.sum(original**2))
    for stats in estimates.values():
        stats['rms_against_fitted'] = math.sqrt(stats.pop('fitted_sum_square')/(vocab*vocab*width))
        stats['original_relative_l2'] = math.sqrt(stats.pop('original_sum_square')/reference_energy)
        stats['passes_finite_gate'] = stats['maximum_abs'] <= GATE
    if estimates['exact_delayed_fitted_r_squared']['maximum_abs'] > CHECK_TOLERANCE:
        raise ValueError('finite direct delayed control does not reproduce the native fitted output')
    return estimates


def schedule(degree, supports):
    # Dependency model charges a rescale for each packed product and head mask.
    # The vector plan uses the native degree-ten schedule for both functions.
    mask = 1
    map_depth = 1
    root_end = 5  # one square, then four levels for degree ten
    native_normalized = max(map_depth, root_end) + 1
    exact_gain = root_end + 1
    reciprocal_end = 1 + degree.bit_length()
    separate_gain_dispatch = max(root_end, reciprocal_end) + mask

    def score_depths(cache_depth, anchor_mask):
        raw_head = max(map_depth, cache_depth) + 1 + anchor_mask
        native_head = max(native_normalized, cache_depth) + 1 + anchor_mask
        return {'native': native_head,
                'exact_r_squared_with_ideal_dispatch': max(raw_head, exact_gain)+1,
                'exact_r_squared_with_post_polynomial_masks': max(raw_head, exact_gain+mask)+1,
                'direct_reciprocal_with_post_polynomial_masks': max(raw_head, separate_gain_dispatch)+1,
                'direct_reciprocal_with_one_degree_ten_polynomial_vector': max(raw_head, root_end)+1}

    shifts = (1, 2, 4)
    ring_degree = 32768
    half = ring_degree//4
    return {'score_depth_by_cached_key_depth': {d: score_depths(d, mask) for d in range(8)},
            'same_chain_immutable_cache_depth': native_normalized,
            'same_chain_depth_without_head_mask_sensitivity': score_depths(native_normalized, 0),
            'depth_conventions': 'one level for coefficient mask and each product, vector fits share CKKS scale',
            'cache_convention': 'depth L - active Q level. Prior normalized K is written at depth six under the same chain without an intervening refresh. Fixed-Q products align to the lesser active prefix.',
            'common_energy_square_products': 1, 'common_energy_rotations': [1, 2, 4, 8, 16, 32],
            'common_public_map_diagonals': supports,
            'map_support_assumption': 'the cyclic 64-period support requires actual repeated inputs and context; charge any required repetition separately',
            'common_head_sum_and_broadcast_rotations': [*shifts, *(-x for x in shifts)],
            'common_anchor_mask_products': 1,
            'common_two_position_pairing_rotation': half,
            'common_native_score_value_normalization': 'drop compatible inputs to common prefix, retain both current cache rows, pair values, sigmoid gap, weight, fold, project and add residual',
            'packed_product_counts_excluding_common_energy_poly_and_value_completion': {
                'native': 2, 'honest_delayed': 4, 'direct_delayed': 3},
            'packed_product_count_explanation': 'one shared current-vector normalization in all arms; one paired score product; delayed arms add one paired score correction; honest adds one root square',
            'extra_unpacked_score_products': 1,
            'additional_polynomial_passes': {'honest': 0, 'separate_reciprocal': 1, 'shared_vector': 0},
            'vector_cost': 'common degree-ten coefficient/power schedule if padded; slotwise plaintext encoding/multiplication instead of uniform scalar coefficients; coefficient temporaries and extra split/join cost are unmeasured',
            'separate_gain_mask_products': 2,
            'current_cache_write_depth_before_optional_layout_masks': {'native': 6, 'honest_delayed': 6, 'direct_delayed': 6},
            'head_rotations_at_same_chain_cache_depth': {'forward_relative_q_level': -7, 'backward_relative_q_level': -8},
            'head_rotations_at_high_prefix_cache_depth_one': {'native_forward_relative_q_level': -7,
                'direct_forward_relative_q_level': -2, 'native_backward_relative_q_level': -8,
                'direct_backward_relative_q_level': -3},
            'early_rms_rotation_overlay': 'the +1,+2,+4 head-sum caps are already covered by the depth-one energy fold',
            'one_p_extra_mib_per_backward_key_high_prefix_example': {
                'initial_q_level': 17, 'native_head_only_cap': 9, 'direct_head_only_cap': 14,
                'native_mib': 55, 'direct_mib': 120, 'difference_mib': 65},
            'poly_vector_layout_condition': 'r on the past-score half and on current K/V support; reciprocal on the self-score half; same retained cache representation and precision after the join',
            'key_scope': 'same one-secret relinearization identity with a top-level energy square; native rotator identities may be reused at changed maximum Q prefixes; masks and cache conversion can add demands'}


def run(checkpoint, baseline):
    if any(os.environ.get(var) != '1' for var in THREADS):
        raise ValueError('set each recorded BLAS and OpenMP thread limit to 1')
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, 'checkpoint')
    archived = json.loads(baseline.read_bytes())
    if archived['checkpoint_sha256'] != CHECKPOINT_HASH or archived['finite_ordered_pairs'] != CONFIG[5]**2:
        raise ValueError('incompatible Batch 086 reference')
    embedding, gamma, weights, output = load_weights(raw)
    e = energy(embedding)
    lower, upper = NORM_DOMAINS[0]
    if float(e.min()) < lower or float(e.max()) > upper:
        raise ValueError('embedding roster left the frozen input interval')
    center, radius = (upper+lower)/2, (upper-lower)/2
    z = (e-center)/radius
    original_r = 1/np.sqrt(e)
    root_coefficients = norm_fit((lower, upper))['chebyshev']
    r = cheb.chebval(z, root_coefficients)
    r2 = r*r
    reciprocal_coeffs = {d: cheb.chebinterpolate(lambda t: 1/(center+radius*t), d) for d in DEGREES}
    reciprocal = {d: cheb.chebval(z, c) for d, c in reciprocal_coeffs.items()}

    q, k, v = projections((embedding*r[:, None])*gamma, weights)
    q_raw, k_raw, v_raw = projections(embedding*gamma, weights)
    q0, k0, v0 = projections((embedding*original_r[:, None])*gamma, weights)
    k_write, v_write = rotary(k, 1), v
    new_k = rotary(k_raw, 1)*r[None, :, None]
    new_v = v_raw*r[None, :, None]
    cache_delta = [float(np.max(np.abs(a-b))) for a, b in ((k_write, new_k), (v_write, new_v))]
    if max(cache_delta) > CHECK_TOLERANCE:
        raise ValueError('moving normalization changed current cache semantics')
    previous, self_score = scores(rotary(q, 1), k, k_write)
    original_past, original_self = scores(rotary(q0, 1), k0, rotary(k0, 1))
    past, _ = scores(rotary(q_raw, 1), k, k_write)
    _, self_raw = scores(rotary(q_raw, 1), k_raw, rotary(k_raw, 1))
    past *= r[None, None, :]
    native_gap = previous - self_score[:, None, :]
    r2_gap = past - (self_raw*r2[None, :])[:, None, :]
    original_gap = original_past - original_self[:, None, :]
    _, _, _, b086_gate, b086_gap = original_roster(raw)
    controls = {'exact_delayed_max_gap_delta': float(np.max(np.abs(native_gap-r2_gap))),
                'independent_b086_original_max_gap_delta': float(np.max(np.abs(original_gap-b086_gap))),
                'b086_reference_gate_hash_matches_archive': digest(b086_gate) == archived['gate_sha256_f64le'],
                'exact_same_cache_writes_used_in_all_score_arms': True,
                'commuted_cache_generation_max_abs': dict(zip(('rotated_current_k', 'current_v'), cache_delta, strict=True)),
                'current_cache_original_model_max_abs': {'rotated_current_k': float(np.max(np.abs(k_write-rotary(k0, 1)))),
                                                         'current_v': float(np.max(np.abs(v_write-v0)))}}
    if max(controls['exact_delayed_max_gap_delta'], controls['independent_b086_original_max_gap_delta']) > CHECK_TOLERANCE:
        raise ValueError('delayed identity or pinned independent model reconstruction failed')

    estimates = evaluate_roster(embedding, output, v, v0, native_gap, original_gap, r2_gap, past, self_raw, reciprocal)
    fits = {}
    for d, h in reciprocal.items():
        stats = estimates[f'reciprocal_degree_{d}']
        fits[d] = {'chebyshev': reciprocal_coeffs[d].tolist(), 'range': extent(h),
                   'max_abs_against_reciprocal': float(np.max(np.abs(h-1/e))),
                   'max_abs_against_fitted_root_squared': float(np.max(np.abs(h-r2))),
                   'max_abs_gap_delta_against_exact_delay': float(np.max(np.abs(self_raw*(h-r2)[None, :]))),
                   **stats}
    chosen = next((d for d in DEGREES if fits[d]['passes_finite_gate']), None)
    distinct_energies = len({sum(Fraction(float(x))**2 for x in row) for row in embedding})
    if root_coefficients[-1] == 0 or distinct_energies <= 20:
        raise ValueError('exact shallow polynomial exclusion lost its hypotheses')
    source_names = ('stories_deferred_cache_norm.py', 'capture_stories_ffn.py',
                    'stories_first_layer_fit.py', 'stories_two_token_rank.py')
    return {'schema': 'mollu/batch-091/deferred-cache-normalization/v1', 'frozen_source_base': SOURCE_BASE,
            'source_sha256': {name: sha256((ROOT/'experiments'/name).read_bytes()).hexdigest() for name in source_names},
            'checkpoint_sha256': CHECKPOINT_HASH, 'b086_receipt_sha256': sha256(baseline.read_bytes()).hexdigest(),
            'environment': {'numpy': np.__version__, 'python': platform.python_version(),
                            'system': platform.system(), 'machine': platform.machine(),
                            'threads': dict.fromkeys(THREADS, 1)},
            'ordered_pairs': CONFIG[5]**2, 'features': CONFIG[0], 'query_heads': CONFIG[3], 'kv_heads': CONFIG[4],
            'position': 1, 'finite_maximum_gate': GATE, 'exact_fixture': exact_fixture(),
            'energy': {'input_interval': [lower, upper], 'actual_range': extent(e), 'epsilon': EPSILON,
                       'next_fit_interval': list(NORM_DOMAINS[1]), 'exact_distinct_embedding_energies': distinct_energies},
            'root_coefficients': root_coefficients, 'controls': controls, 'native_gap_range': extent(native_gap),
            'original_model_gap_range': extent(original_gap),
            'ordinary_output': {'context_features': CONFIG[0], 'cache_values_per_key_or_value_token': CONFIG[4]*(CONFIG[0]//CONFIG[3]),
                                'cache_operands': ['rotated current K', 'current V'],
                                'logical_egress': 'current residual in ordinary feature order and the two immutable cache operands'},
            'native_fitted': estimates['native_fitted'],
            'exact_delayed_r_squared': estimates['exact_delayed_fitted_r_squared'],
            'reciprocal_fits': fits, 'selected_degree': chosen,
            'exact_r_squared_depth_witness': {'degree': 20, 'depth_four_degree_limit': 16,
                'scope': 'arithmetic in one energy variable with public affine operations and binary products'},
            'schedule': schedule(chosen, diagonal_support(weights, gamma, output)) if chosen is not None else None}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--checkpoint', required=True, type=Path)
    parser.add_argument('--b086', type=Path, default=ROOT/'benchmarks'/'batch-086-two-token-rank.json')
    args = parser.parse_args()
    print(json.dumps(run(args.checkpoint, args.b086), indent=2, allow_nan=False))
