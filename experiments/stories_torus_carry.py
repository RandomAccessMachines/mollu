"""Replay the exact return obstruction for the frozen Batch 089 profile."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import gcd, prod
from pathlib import Path


B089_SHA256 = 'ee141d28af6e5ed90ccf189c2a3fdeb7988f32cfaa1b3eb0babe30bda4068ece'
M = 1 << 64
RETURN_LEVEL = 14
RETURN_SCALE = 1 << 34
TABLE_SCALE = 1 << 16


def center(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def switch_word(value, modulus):
    """Switch from M to modulus with nearest rounding, ties upward."""
    return (2 * modulus * value + M) // (2 * M)


def rational_json(value):
    return [value.numerator, value.denominator]


def alternating_witnesses(destination):
    samples = []
    largest_rounding = Fraction(0)
    for carry in range(-16, 17):
        for sign in (-1, 1):
            count = 4 * abs(carry)
            mask = (M // 4 if carry > 0 else -M // 4) if carry else 0
            body = sign * (M // 4)
            lift = body + count * mask
            phase = center(lift, M)
            if lift != M * carry + body or phase != body or count > 64:
                raise ValueError('incorrect constructive carry sample')

            switched = switch_word(body, destination) + count * switch_word(mask, destination)
            switched_center = center(switched, destination)
            wanted_switch = Fraction(destination * phase, M)
            rounding = Fraction(switched) - Fraction(destination * lift, M)
            if switched_center != wanted_switch + rounding or abs(rounding) > Fraction(count + 1, 2):
                raise ValueError('proportional switching failed the exact rounding check')
            largest_rounding = max(largest_rounding, abs(rounding))
            samples.append([carry, count, str(mask), str(body), 4 * lift // M, str(phase)])

    if any(a[-2] >= b[-2] or int(a[-1]) * int(b[-1]) >= 0 for a, b in zip(samples, samples[1:])):
        raise ValueError('the frozen inputs are not strictly ordered with alternating targets')
    return samples, largest_rounding


def run(b089):
    raw = b089.read_bytes()
    digest = sha256(raw).hexdigest()
    if digest != B089_SHA256:
        raise ValueError('requires the frozen Batch 089 receipt')
    archive = json.loads(raw, parse_float=Fraction)
    profile = archive['counterfactual_raw_cap_comparison']
    moduli = profile['hypothetical_q_for_native']
    source_level = len(moduli) - 1
    destination = prod(moduli[:RETURN_LEVEL + 1])
    ring_degree = 32768
    if (
        source_level != 20
        or profile['hybrid_key_caps_before_counting_bridge_keys']['rotation_8'] != RETURN_LEVEL
        or any(type(q) is not int or q <= 1 or q % (2 * ring_degree) != 1 for q in moduli)
        or len(set(moduli)) != len(moduli)
        or prod(moduli) * profile['ordinary_one_p'] != int(profile['native_qp_product'])
        or gcd(M, destination) != 1
    ):
        raise ValueError('incorrect archived modulus geometry')

    table = archive['selected_table']
    lookup = table['shared_mvb']
    torus_word_step = lookup['torus_word_step'] * M
    if table['max_intercept_word'] != TABLE_SCALE // 2 or torus_word_step != 1 << 47:
        raise ValueError('incorrect archived table codec')
    intercept_scale = int(torus_word_step) * TABLE_SCALE

    one_word = M // 2 - 1
    torus_phase = center(2 * one_word, M)
    centered_lift = center(2 * one_word, destination)
    error = centered_lift - torus_phase
    if torus_phase != -2 or error != M:
        raise ValueError('near-zero carry witness lost its discrepancy')
    samples, round_max = alternating_witnesses(destination)
    depth = source_level - RETURN_LEVEL
    distinct_roots_required = len(samples) - 1
    if distinct_roots_required <= 1 << depth:
        raise ValueError('the frozen level budget does not violate the degree bound')

    base_bank = 4 * archive['B036_lwe_dimension'] * lookup['ring_degree'] * 8
    if base_bank != profile['raw_one_digit_folded_bsk_bytes']:
        raise ValueError('incorrect archived blind-rotation bank geometry')
    ordinary_switching_scale = Fraction(destination * intercept_scale, M)
    if ordinary_switching_scale != Fraction(destination, 2):
        raise ValueError('proportional switching changed the relative intercept scale')
    budget = profile['raw_shared_key_delta_bytes']
    return {
        'schema': 'mollu/batch-096/torus-carry-return/v1',
        'b089_receipt_sha256': digest,
        'replay_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
        'torus_modulus': str(M),
        'word_scale_in_torus_integer_units': int(torus_word_step),
        'table_fixed_point_scale': TABLE_SCALE,
        'destination': {
            'ring_degree': ring_degree,
            'q_level': RETURN_LEVEL,
            'q': str(destination),
            'q_limb_count': RETURN_LEVEL + 1,
            'source_q_level': source_level,
            'source_q_limb_count': len(moduli),
            'gcd_q_and_torus_modulus': gcd(destination, M),
            'required_real_scale': RETURN_SCALE,
        },
        'centered_lift_counterexample': {
            'body_and_one_active_mask_word': str(one_word),
            'phase_after_torus_reduction': str(torus_phase),
            'phase_after_centered_q_lift': str(centered_lift),
            'discrepancy_in_torus_integer_units': str(error),
            'discrepancy_in_table_words': rational_json(Fraction(error, torus_word_step)),
            'discrepancy_in_real_output_units': rational_json(Fraction(error, intercept_scale)),
        },
        'proportional_modulus_switch': {
            'new_real_scale': [str(ordinary_switching_scale.numerator), ordinary_switching_scale.denominator],
            'max_rounding_on_alternation_witnesses_in_q_units': rational_json(round_max),
        },
        'real_phase_only_polynomial': {
            'absolute_error_strict_upper_in_normalized_phase_units': [1, 4],
            'minimum_active_secret_entries': 64,
            'negative_and_positive_inputs': len(samples),
            'alternating_root_lower_bound': distinct_roots_required,
            'available_ct_multiplication_layers': depth,
            'degree_upper_bound': 1 << depth,
            'sample_columns': [
                'integer_carry', 'nonzero_active_mask_entries', 'each_signed_active_mask_word',
                'signed_body_word', 'four_times_lifted_real_phase', 'signed_torus_phase_word',
            ],
            'samples': samples,
        },
        'expanded_bank_geometry': {
            'baseline_one_digit_torus_bank_bytes': base_bank,
            'all_destination_q_limbs_bank_bytes_same_degree_and_one_digit': base_bank * (RETURN_LEVEL + 1),
            'gross_key_saving_available_from_ckks_bytes': budget,
            'remaining_bridge_budget_after_torus_bank_bytes': budget - base_bank,
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--b089', required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.b089), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
