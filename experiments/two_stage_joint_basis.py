"""Certify a joint output basis for the frozen Batch 046 classifier."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from experiments.centered_digits import CLASSES, ROOT, cycle_minimum, first_batching_prime
from experiments.two_stage_digits import (
    DEFAULT_MODEL, digest, first_values, head_intervals, interval_centers, radius, second_values, verify as verify_model,
)


DEFAULT_RECEIPT = ROOT / "benchmarks/batch-046-joint-output-basis.json"
SCHEMA = "mollu/batch-046/joint-output-basis/v1"
EXPECTED_MODEL_FILE_HASH = "ec17a8708505032fce8997bd49545f43a8a368ed646211d7a784197b653328ab"
OUTPUT_SUM_SLOT = CLASSES - 1
PLAINTEXT_MODULUS = 147457
SEARCH_ROUNDS = 12
ANCHOR_UPDATE_DENOMINATORS = (2, 3, 4, 6, 12)


def load_model():
    content = DEFAULT_MODEL.read_bytes()
    file_hash = sha256(content).hexdigest()
    if file_hash != EXPECTED_MODEL_FILE_HASH:
        raise ValueError("the frozen Batch 046 model file has changed")
    receipt = json.loads(content)
    verify_model(receipt)
    source = {"path": str(DEFAULT_MODEL.relative_to(ROOT)), "file_sha256": file_hash,
              "model_sha256": receipt["model_sha256"], "fixture_sha256": receipt["fixture"]["sha256"]}
    return receipt, source


def joint_head(second):
    return {"score_scale": second["score_scale"], "bias": second["bias"][:-1] + [sum(second["bias"])],
            "linear": second["linear"][:-1] + [[sum(col) for col in zip(*second["linear"], strict=True)]],
            "square": second["square"][:-1] + [[sum(col) for col in zip(*second["square"], strict=True)]]}


def hidden_box(first):
    return [(lo - c, hi - c) for (lo, hi), c in zip(first["intervals"], first["centers"], strict=True)]


def majorant(second, box, output, sign, anchors):
    terms = []
    for a, b, (low, high), anchor in zip(second["linear"][output], second["square"][output], box, anchors, strict=True):
        a, b = sign * a, sign * b
        if b >= 0:
            terms.append((a + b * (low + high), -b * low * high))
        else:
            terms.append((a + 2 * b * anchor, -b * anchor**2))
    return terms


def affine_bound(first, second, box, alphabet, output, sign, anchors):
    terms = majorant(second, box, output, sign, anchors)
    slopes = [m for m, _ in terms]
    linear = [sum(s * w for s, w in zip(slopes, col, strict=True)) for col in zip(*first["linear"], strict=True)]
    edge = [sum(s * w for s, w in zip(slopes, col, strict=True)) for col in zip(*first["edge"], strict=True)]
    bias = sign * second["bias"][output] + sum(b for _, b in terms)
    bias += sum(s * (b - c) for s, b, c in zip(slopes, first["bias"], first["centers"], strict=True))
    lower, symbols = cycle_minimum([-w for w in linear], [-w for w in edge], -bias, alphabet)
    return -lower, symbols, anchors


def best_bound(first, second, box, alphabet, output, sign):
    initial = [[lo + (hi - lo) * p // 4 for lo, hi in box] for p in range(5)]
    best = min(affine_bound(first, second, box, alphabet, output, sign, a) for a in initial)
    for _ in range(SEARCH_ROUNDS):
        _, witness, anchors = best
        values = first_values(first, witness)
        candidates = [[a + (z - a) // d for a, z in zip(anchors, values, strict=True)]
                      for d in ANCHOR_UPDATE_DENOMINATORS]
        updated = min(affine_bound(first, second, box, alphabet, output, sign, a) for a in candidates)
        if updated[0] >= best[0]:
            break
        best = updated
    bound, witness, anchors = best
    return {"upper_bound": bound, "affine_maximizer_symbols": witness, "tangent_anchors": anchors}


def envelope(first, second, rows):
    box_intervals = head_intervals(second, first["intervals"], first["centers"])
    intervals = [[max(lo, -row["negated"]["upper_bound"]), min(hi, row["positive"]["upper_bound"])]
                 for (lo, hi), row in zip(box_intervals, rows, strict=True)]
    centers = interval_centers(intervals)
    hidden_radius = radius(first["intervals"], first["centers"])
    output_radius = radius(intervals, centers)
    capacity = 2 * max(hidden_radius, output_radius) + 1
    primes = {str(n): first_batching_prime(capacity, n) for n in (4096, 8192)}
    if any(lo > hi for lo, hi in intervals) or set(primes.values()) != {PLAINTEXT_MODULUS}:
        raise ValueError("the replay did not establish the planned joint-output modulus")
    return {"independent_box_intervals": box_intervals, "intervals": intervals, "centers": centers,
            "centered_bias": [b - c for b, c in zip(second["bias"], centers, strict=True)],
            "hidden_radius": hidden_radius, "output_radius": output_radius, "centered_capacity": capacity,
            "first_batching_primes": primes, "plaintext_modulus": PLAINTEXT_MODULUS,
            "whole_word_margin_to_centered_limit": PLAINTEXT_MODULUS // 2 - max(hidden_radius, output_radius)}


def fixture_replay(base, second, bounds):
    fixtures = base["fixture"]
    cases = fixtures["held_out_cases"] + fixtures["hidden_extremal_cases"]
    centered = []
    centers = bounds["centers"]
    half = bounds["plaintext_modulus"] // 2
    for case in cases:
        joint = second_values(second, case["hidden"])
        expected = case["scores"]
        if joint != expected[:-1] + [sum(expected)]:
            raise ValueError("joint head changed its declared output transform")
        if any(not lo <= word <= hi for word, (lo, hi) in zip(joint, bounds["intervals"], strict=True)):
            raise ValueError("fixture produced a word outside its certified interval")
        words = [value - center for value, center in zip(joint, centers, strict=True)]
        decoded = [(word + half) % PLAINTEXT_MODULUS - half + c for word, c in zip(words, centers, strict=True)]
        decoded[-1] -= sum(decoded[:-1])
        if decoded != expected:
            raise ValueError("centered modulo-T decode failed to recover all original scores")
        centered.append(words)
    return {"fixture_cases": len(cases), "centered_joint_words_sha256": digest(centered)}


def basis_description():
    return {"identity_slots": list(range(OUTPUT_SUM_SLOT)), "sum_slot": OUTPUT_SUM_SLOT,
            "recover_last": "restore directed centers, then subtract slots 0..8 from slot 9"}


def generate(base, source):
    model = base["model"]
    first, second = model["first"], joint_head(model["second"])
    alphabet = model["quantizer"]["alphabet_max"]
    box = hidden_box(first)
    rows = [{"positive": best_bound(first, second, box, alphabet, j, 1),
             "negated": best_bound(first, second, box, alphabet, j, -1)} for j in range(CLASSES)]
    bounds = envelope(first, second, rows)
    return {"schema": SCHEMA, "source": source, "basis": basis_description(), "head": second,
            "envelope": bounds, "affine_certificates": rows, "fixture_replay": fixture_replay(base, second, bounds)}


def verify(receipt, base, source):
    model = base["model"]
    first, second = model["first"], joint_head(model["second"])
    if (receipt["schema"] != SCHEMA or receipt["source"] != source or receipt["basis"] != basis_description()
            or receipt["head"] != second):
        raise ValueError("joint receipt does not bind the frozen source and exact output transform")
    alphabet = model["quantizer"]["alphabet_max"]
    box = hidden_box(first)
    rows = receipt["affine_certificates"]
    if len(rows) != CLASSES:
        raise ValueError("unexpected number of joint score certificates")
    for j, row in enumerate(rows):
        for direction, sign in (("positive", 1), ("negated", -1)):
            entry = row[direction]
            anchors = entry["tangent_anchors"]
            if len(anchors) != CLASSES or any(type(z) is not int for z in anchors):
                raise ValueError("affine certificate needs integral tangent anchors")
            terms = majorant(second, box, j, sign, anchors)
            for (m, k), a, b, (lo, hi) in zip(terms, second["linear"][j], second["square"][j], box, strict=True):
                if any(sign * (a * z + b * z**2) > m * z + k for z in range(lo, hi + 1)):
                    raise ValueError("affine term fails to majorize its exact hidden-word interval")
            upper, witness, _ = affine_bound(first, second, box, alphabet, j, sign, anchors)
            if (upper != entry["upper_bound"] or witness != entry["affine_maximizer_symbols"]
                    or sign * second_values(second, first_values(first, witness))[j] > upper):
                raise ValueError("affine bound differs from the exact cycle replay")
    bounds = envelope(first, second, rows)
    if bounds != receipt["envelope"] or bounds["whole_word_margin_to_centered_limit"] <= 0:
        raise ValueError("joint centered-lift envelope differs from the signed bound replay")
    if fixture_replay(base, second, bounds) != receipt["fixture_replay"]:
        raise ValueError("joint transformed fixture digest differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true", help="replay the public tangent search")
    parser.add_argument("--verify", type=Path, metavar="RECEIPT", help="check the specified receipt")
    args = parser.parse_args()
    base, source = load_model()
    if args.generate:
        receipt = generate(base, source)
        verify(receipt, base, source)
        if args.verify:
            stored = json.loads(args.verify.read_bytes())
            verify(stored, base, source)
            if receipt != stored:
                raise ValueError("deterministic search differs from the archived joint certificate")
            print("Batch 046 joint score basis search, full-domain bounds, and release replay passed")
        else:
            print(json.dumps(receipt, indent=2, sort_keys=True))
    else:
        verify(json.loads((args.verify or DEFAULT_RECEIPT).read_bytes()), base, source)
        print("Batch 046 joint score full-domain bounds and release replay passed")


if __name__ == "__main__":
    main()
