"""Independently reconstruct two B216 high-channel coefficient witnesses.

Run from the Mollu root. The chart, interpolation and fold are
reconstructed directly from the public B132 and B154 inputs.
"""

from fractions import Fraction
import hashlib
import json
from math import ceil, floor
from pathlib import Path


Q = 87_961_108_481
T = 50_177
STRIDE = 512
HEADS = 8
VALUES = "batch-132-terminal-packed-attention-fixture.json"
WORDS = "batch-154-projection-fixture.json"


def fixture(name, expected_hash):
    data = (Path("benchmarks") / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == expected_hash
    return json.loads(data)["pairs"]


def center(value, modulus):
    return (value + modulus // 2) % modulus - modulus // 2


def gain_words(addresses):
    # Enclose exp(1/512) by the first 23 Taylor terms and a geometric tail.
    scale = 1 << 96
    x = Fraction(1, 512)
    term = total = Fraction(1)
    for j in range(1, 23):
        term *= x / j
        total += term
    lo = floor(scale * total)
    hi = ceil(scale * (total + term * x / 23 / (1 - x / 24)))
    lower = upper = scale
    words = {}
    absolute = {abs(a) for row in addresses for a in row}
    for i in range(max(absolute) + 1):
        if i in absolute:
            a, b = (round(Fraction((1 << 17) * (v - scale), 2 * (v + scale)))
                    for v in (lower, upper))
            assert a == b
            words[i] = a
        lower = lower * lo // scale
        upper = (upper * hi + scale - 1) // scale
    return [[words[abs(a)] if a >= 0 else -words[-a] for a in row]
            for row in addresses]


def interpolate(samples, roots):
    # Solve the Vandermonde system directly over F_T.
    n = len(roots)
    rows = [[pow(r, j, T) for j in range(n)] + [v % T]
            for r, v in zip(roots, samples, strict=True)]
    for j in range(n):
        pivot = next(k for k in range(j, n) if rows[k][j])
        rows[j], rows[pivot] = rows[pivot], rows[j]
        unit = pow(rows[j][j], -1, T)
        rows[j] = [x * unit % T for x in rows[j]]
        for k, row in enumerate(rows):
            if k != j and row[j]:
                rows[k] = [(x - row[j] * y) % T
                           for x, y in zip(row, rows[j], strict=True)]
    return [center(row[-1], T) for row in rows]


def witness(values, words, count, start, feature, amplitude, direction):
    packet = values[start:start + count]
    chosen = words[start:start + count]
    for value, word in zip(packet, chosen, strict=True):
        assert value["tokens"] == word["tokens"]
    addresses = [[round(Fraction(n, 1 << 31)) for n in w["new_gap_f40"]]
                 for w in chosen]
    gains = gain_words(addresses)
    gen = next(x for x in range(2, T) if pow(x, (T - 1) // 2, T) == T - 1)
    z = pow(gen, (T - 1) // (2 * count), T)
    roots = [pow(z, 2 * j + 1, T) for j in range(count)]
    assert len(set(roots)) == count and all(pow(r, count, T) == T - 1 for r in roots)

    value = [[row["u"][h][feature] - row["v"][h][feature]
              for h in range(HEADS)] for row in packet]
    mean = [sum(row["u"][h][feature] + row["v"][h][feature]
                for h in range(HEADS)) << 16 for row in packet]
    expected = [(sum(a * b for a, b in zip(g, d, strict=True)) + m) % T
                for g, d, m in zip(gains, value, mean, strict=True)]

    selected = HEADS * feature + HEADS - 1
    degree = STRIDE * count
    gain = {}
    encoded_value = [0] * degree
    for h in range(HEADS):
        for j, v in enumerate(interpolate([row[h] for row in gains], roots)):
            if v:
                gain[STRIDE * j + h] = v
        for j, v in enumerate(interpolate([row[h] for row in value], roots)):
            encoded_value[STRIDE * j + selected - h] = v

    errors = [0] * degree
    for position, word in gain.items():
        sign = (1 if word > 0 else -1) * (1 if position <= selected else -1)
        errors[(selected - position) % degree] = amplitude * direction * sign

    def convolve(v, k):
        return sum(a * v[(k - p) % degree] * (1 if p <= k else -1)
                   for p, a in gain.items())

    clean = [m + convolve(encoded_value, STRIDE * j + selected)
             for j, m in enumerate(interpolate(mean, roots))]
    assert all(x == center(x, Q) for x in clean)
    changed = [a + T * convolve(errors, STRIDE * j + selected)
               for j, a in enumerate(clean)]

    def decode(args):
        return [sum(center(a, Q) * pow(r, j, T) for j, a in enumerate(args)) % T
                for r in roots]

    assert decode(clean) == expected and decode(changed) != expected
    result = {
        "queries": count, "block_start": start, "feature": feature, "coordinate": selected,
        "error_amplitude": amplitude, "error_support": sum(bool(x) for x in errors),
        "gain_l1": sum(abs(x) for x in gain.values()), "clean_argument": clean[0],
        "damaged_argument": changed[0], "carry": (changed[0] - center(changed[0], Q)) // Q,
        "expected": expected, "decoded": decode(changed),
    }
    if amplitude == 1:
        result["error_vector_sha256"] = hashlib.sha256(bytes(x + 1 for x in errors)).hexdigest()
    return result


if __name__ == "__main__":
    values = fixture(VALUES, "6d3cffbfef6cea3190abcba244dcad0209bbedea63f1421478da85e3c3dd2f22")
    words = fixture(WORDS, "a32d08f998e35e368405b1afb7ae37aa8bad6ae88768c0f2c64c1db44203f47b")
    unit = witness(values, words, 8, 8, 4, 1, -1)
    double = witness(values, words, 4, 4, 0, 2, 1)
    assert (unit["damaged_argument"], unit["expected"][0], unit["decoded"][0]) == (-44_119_129_131, 20_089, 44_738)
    assert (double["damaged_argument"], double["expected"][0], double["decoded"][0]) == (44_726_640_448, 34_788, 10_139)
    receipt = json.loads(Path("benchmarks/batch-216-query-crt-head-fold.json").read_text())
    size = next(case for case in receipt["sizes"] if case["queries_per_ciphertext"] == 8)
    screen = next(row for row in size["field_channels"] if row["field"] == T and row["channel"] == "high")
    assert unit["error_vector_sha256"] == screen["first_wrong_unit_corner"]["error_vector_sha256"]
    print(json.dumps([unit, double], indent=2))
