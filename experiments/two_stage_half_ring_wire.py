"""Check whether compact transport could close the Batch 048 stock-wire gap."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from experiments.centered_digits import ROOT
from experiments.two_stage_column_compare import HALF_ARMS, ciphertext_size, validate

SOURCE = ROOT / "benchmarks/batch-048-half-ring-comparison-m1max.json"


def pack_pair(a, b, p, q):
    bits = (p - 1).bit_length()
    if not (0 <= a < p and 0 <= b < q and bits + (q - 1).bit_length() <= 64):
        raise ValueError("residue or packing width outside the declared basis")
    return a | (b << bits)


def unpack_pair(word, p, q):
    bits = (p - 1).bit_length()
    a, b = word & ((1 << bits) - 1), word >> bits
    if not (0 <= a < p and 0 <= b < q):
        raise ValueError("noncanonical packed residue word")
    return a, b


def check_pair(p, q):
    samples = set(product((0, 1, p // 2, p - 1), (0, 1, q // 2, q - 1)))
    rng = Random(48)
    samples.update((rng.randrange(p), rng.randrange(q)) for _ in range(128))
    inv = pow(p, -1, q)
    for a, b in samples:
        w = pack_pair(a, b, p, q)
        if unpack_pair(w, p, q) != (a, b):
            raise ValueError("transport roundtrip failed")
        # The CRT word could also be used for arithmetic if a compatible
        # composite-modulus backend is implemented. Its encoding is different.
        crt = a + p * ((b - a) * inv % q)
        if crt % p != a or crt % q != b or not 0 <= crt < p * q:
            raise ValueError("CRT basis does not roundtrip")
    return len(samples)


def replay(source):
    data = json.loads(source)
    arm = validate(data)
    if data["cohort"] != "half-ring-comparison":
        raise ValueError("expected the fixed half-ring comparison")
    exact, standard, real = (arm[p][0] for p in HALF_ARMS[:3])
    _, p, q = standard["q"]
    if real["q"] != standard["q"] or p * q >= 1 << 64:
        raise ValueError("no shared two-word transport geometry")
    count = check_pair(p, q)
    plan = standard["observations"][0]
    bgv = exact["observations"][0]
    request = standard["input_ciphertexts"] * ciphertext_size(standard["degree"], 1, 1)
    extra = plan["request_serialized_bytes"] - request
    projected = request + plan["response_serialized_bytes"]
    if projected != bgv["request_serialized_bytes"] + bgv["response_serialized_bytes"]:
        raise ValueError("packing does not account for the complete observed wire difference")
    return {
        "schema": "mollu/batch-048/paired-residue-transport-projection/v1",
        "source_sha256": sha256(source).hexdigest(),
        "degree": standard["degree"],
        "packed_primes": [p, q],
        "canonical_bits": [(p - 1).bit_length(), (q - 1).bit_length()],
        "composite_modulus": p * q,
        "exact_boundary_and_finite_samples": count,
        "input_ciphertexts": standard["input_ciphertexts"],
        "stock_ckks_serialized_bytes": plan["request_serialized_bytes"] + plan["response_serialized_bytes"],
        "stock_bgv_serialized_bytes": projected,
        "projected_ckks_bytes_using_two_words_and_unchanged_header_size": projected,
        "eliminated_native_limb_bytes": extra,
        "scope": "Exact word roundtrip and projected serializer geometry. Native key material and server arithmetic are unchanged. No packed ciphertext Go transport or timing is claimed.",
    }


if __name__ == "__main__":
    print(json.dumps(replay(SOURCE.read_bytes()), indent=2, sort_keys=True))
