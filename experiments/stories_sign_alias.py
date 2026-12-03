"""Replay exact Batch 178 sign-table conflicts and their small address screen."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil, cos, floor, fsum, sin, sqrt
from pathlib import Path
from struct import unpack_from


RING = 16384
Q = 2303098641060364289
T = 70368744570881
K = 32729
SCALE = 1 << 40
THETA = 9 * (SCALE // 2)
GAP_ERROR = Fraction(1, 1 << 13)
WEIGHT = 32
WITNESSES = (4925030229640, 4971018511133)
MODEL_HASH = 'b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696'
FIXTURE_HASH = 'a32d08f998e35e368405b1afb7ae37aa8bad6ae88768c0f2c64c1db44203f47b'
HEAD = 2
HEAD_CASES = ((144, 453), (212, 453), (0, 103), (0, 126))
HEAD_WORDS = (4947460383829, 4948328314548, 153792282498, 199638619910)
RECEIPT = Path('benchmarks/batch-178-sign-alias.json')


def nearest(x):
    return floor(x + Fraction(1, 2))


def rounding_interval(word, modulus, multiplier, shift):
    ideal = Fraction(modulus * multiplier * K * (word - shift), Q)
    radius = Fraction(1 + WEIGHT, 2) + modulus * multiplier * GAP_ERROR / 64
    return [ceil(ideal - radius), floor(ideal + radius)]


def phase_labels():
    labels = []
    for ordinal in range(128):
        address = sum((ordinal >> digit & 1) * 3**digit for digit in range(7))
        if 16 * address + 14 >= RING:
            break
        labels.append(address)
    return labels


def required_base_value(word, address, degree=RING):
    desired = 1 if word >= THETA else -1
    return (-1 if (address // degree) % 2 else 1) * desired


def deterministic_shared_mask(fixture):
    """Synthetic valid phase and weight; search/calibration does not set these masks."""
    modulus = 2 * RING
    a = [0] * RING
    b = [0] * RING
    labels = phase_labels()
    assert len(labels) == 112
    cases = ((10, 2, -18641), (12, 5, -2257))
    used = set()
    witnesses = []
    for lane, head, desired_address in cases:
        record = fixture['pairs'][lane]
        word = record['new_gap_f40'][head]
        index = labels[lane * 8 + head] * 16
        # The 32 nonzero +1 taps start at zero, so neither support wraps.
        taps = {index - j for j in range(WEIGHT)}
        assert min(taps) >= 0 and not taps & used
        used |= taps
        ideal = Fraction(modulus * 2 * K * (word - THETA), Q)
        error = (desired_address - ideal) / WEIGHT
        numerator = nearest(Q * error)
        assert abs(numerator) * 2 < Q
        transformed_a = (-numerator * pow(modulus, -1, Q)) % Q
        preimage_a = (transformed_a * pow(2, -1, Q)) % Q
        assert nearest(Fraction(modulus * transformed_a, Q)) - Fraction(modulus * transformed_a, Q) == Fraction(numerator, Q)
        for k in taps:
            a[k] = preimage_a
        witnesses.append((record['tokens'], lane, head, index, word, desired_address, numerator))

    def negacyclic_component(i):
        return sum(a[i - j] if i >= j else -a[i - j] for j in range(WEIGHT))

    for j, label in enumerate(labels):
        lane, head = divmod(j, 8)
        word = fixture['pairs'][lane]['new_gap_f40'][head]
        index = 16 * label
        b[index] = (K * word - negacyclic_component(index)) % Q

    def encode_int(x):
        return b''.join(y.to_bytes(8, 'little') for y in x)

    out = []
    for tokens, lane, head, index, word, expected, numerator in witnesses:
        p = (b[index] + negacyclic_component(index)) % Q
        assert p == (K * word) % Q
        source_error = abs(Fraction(K * word, Q) - Fraction(word, SCALE * 64))
        assert source_error <= GAP_ERROR / 64
        rounded_body = nearest(Fraction(modulus * ((2 * b[index] - 2 * K * THETA) % Q), Q))
        rounded_mask = sum(nearest(Fraction(modulus * ((2 * a[index - k]) % Q), Q)) for k in range(WEIGHT))
        assert (rounded_body + rounded_mask) % modulus == expected % modulus
        out.append({'tokens': tokens, 'lane': lane, 'head': head, 'raw_f40': word,
                    'coefficient': index, 'signed_address': expected, 'modulus_address': expected % modulus,
                    'lower_half_cell': expected % RING, 'base_value_required': required_base_value(word, expected),
                    'rounded_mask_error_numerator': numerator, 'source_error_turns': str(source_error),
                    'interval': rounding_interval(word, modulus, 2, THETA)})
    assert out[0]['lower_half_cell'] == out[1]['lower_half_cell']
    assert out[0]['base_value_required'] == -out[1]['base_value_required']
    return {'q': Q, 'mask_sha256': sha256(encode_int(a)).hexdigest(),
            'body_sha256': sha256(encode_int(b)).hexdigest(), 'lanes': out}


def same_cell_conflict(token_pairs, words, degree, dilation, shift_numerator=0, shift_turns=0):
    out = []
    modulus = 2 * degree
    for tokens, word in zip(token_pairs, words, strict=True):
        numerator = modulus * dilation * K * (word - shift_numerator)
        address = nearest(Fraction(numerator, Q)) - shift_turns * modulus
        out.append({'tokens': list(tokens), 'head': HEAD, 'raw_f40': word, 'signed_address': address,
                    'address': address % modulus, 'lower_half_cell': address % degree,
                    'base_value_required': required_base_value(word, address, degree)})
    assert out[0]['lower_half_cell'] == out[1]['lower_half_cell']
    assert out[0]['base_value_required'] == -out[1]['base_value_required']
    return {'lut_degree': degree, 'dilation': dilation, 'witnesses': out}


def checkpoint_operands(checkpoint):
    data = checkpoint.read_bytes()
    assert sha256(data).hexdigest() == MODEL_HASH
    assert unpack_from('<7i', data) == (64, 172, 5, 8, 4, 512, 512)
    weights = unpack_from(f'<{(len(data) - 28)//4}f', data, 28)
    gamma = weights[512 * 64:512 * 64 + 64]
    q_offset = 512 * 64 + 5 * 64
    k_offset = q_offset + 5 * 64**2
    wq = weights[q_offset + HEAD * 512:q_offset + (HEAD + 1) * 512]
    wk = weights[k_offset + HEAD // 2 * 512:k_offset + (HEAD // 2 + 1) * 512]

    def normalize(token):
        x = weights[token * 64:(token + 1) * 64]
        inv = 1 / sqrt(fsum(v * v for v in x) / 64 + 1e-5)
        return [v * g * inv for v, g in zip(x, gamma, strict=True)]

    def project(matrix, vector):
        return [fsum(matrix[i * 64 + j] * x for j, x in enumerate(vector)) for i in range(8)]

    def rope(x):
        y = []
        for i in range(0, 8, 2):
            t = 10000.0 ** (-i / 8)
            y.extend([x[i] * cos(t) - x[i + 1] * sin(t), x[i] * sin(t) + x[i + 1] * cos(t)])
        return y

    out = []
    for previous, current in HEAD_CASES:
        z0, z1 = normalize(previous), normalize(current)
        out.append([[round(x * (1 << 20) / sqrt(8)) for x in rope(project(wq, z1))],
                    [round(x * (1 << 20)) for x in project(wk, z0)],
                    [round(x * (1 << 20)) for x in rope(project(wk, z1))]])
    return out


def check_waveform(operands):
    assert len(operands) == len(HEAD_CASES)
    words = []
    for rows in operands:
        assert len(rows) == 3 and all(len(row) == 8 and all(type(x) is int for x in row) for row in rows)
        words.append(sum(q * (a - b) for q, a, b in zip(*rows, strict=True)))
    assert tuple(words) == HEAD_WORDS
    return {'checkpoint_sha256': MODEL_HASH, 'f20_operands': operands,
            'd2_conflict': same_cell_conflict(HEAD_CASES[:2], words[:2], RING, 2, THETA),
            'd768_conflict': same_cell_conflict(HEAD_CASES[2:], words[2:], 512, 768, shift_turns=54)}


def run(fixture_bytes, operands):
    assert sha256(fixture_bytes).hexdigest() == FIXTURE_HASH
    fixture = json.loads(fixture_bytes)
    assert Q == K * T + 40
    threshold = {'gap_f40': THETA, 'coefficient_q': Q, 'phase_multiplier': K,
                 'threshold_in_original_gap_units': '9/2', 'b154_fixture_sha256': FIXTURE_HASH,
                 'source_sha256': sha256(Path(__file__).read_bytes()).hexdigest()}
    n = RING
    endpoint = []
    for magnitude in (-18, -2, 14):
        word = SCALE * magnitude
        address = nearest(Fraction(2 * n * 2 * K * (word - THETA), Q))
        endpoint.append({'gap': magnitude, 'signed_address': address,
                         'lower_half_cell': address % n, 'base_value_required': required_base_value(word, address)})
    return {'schema': 'mollu/batch-178/sign-alias/v1', 'threshold': threshold,
            'contiguous_alias': endpoint,
            'unscaled_small_intervals': [rounding_interval(x, 2 * n, 1, 0) for x in WITNESSES],
            'unscaled_large_intervals': [rounding_interval(x, 4 * n, 1, 0) for x in WITNESSES],
            'scaled_small_intervals': [rounding_interval(x, 2 * n, 2, THETA) for x in WITNESSES],
            'actual_packet_shared_mask_alias': deterministic_shared_mask(fixture),
            'pinned_waveform_alias': check_waveform(operands)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', type=Path, default=Path('benchmarks/batch-154-projection-fixture.json'))
    parser.add_argument('--checkpoint', type=Path)
    parser.add_argument('--verify', type=Path, nargs='?', const=RECEIPT)
    args = parser.parse_args()
    archived = json.loads(args.verify.read_bytes()) if args.verify is not None else None
    if args.checkpoint is not None:
        operands = checkpoint_operands(args.checkpoint)
    elif archived is not None:
        operands = archived['pinned_waveform_alias']['f20_operands']
    else:
        parser.error('supply --verify or the pinned --checkpoint')
    receipt = run(args.fixture.read_bytes(), operands)
    if args.verify is not None and receipt != archived:
        raise SystemExit('B178 alias replay differs')
    print(json.dumps(receipt, indent=2))
