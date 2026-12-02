"""Certify the complex rank of the exact Stories260K gate and up projections."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import gcd, isfinite, isqrt
from pathlib import Path
import struct


P = 65537
ROOTS = (256, -256)
INPUTS, OUTPUTS = 64, 172
GATE_DIVISOR, UP_DIVISOR = 5, 64
CHECKPOINT_SHA = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"
WEIGHTS_SHA = "c266b296ab25327db55c088bc9ce93411e606786c74499e2170cee2e6e70c9aa"
WEIGHTS_FILE = "stories260k-ffn-weights.f32le"
TRANSFER_SHA = "720f15b8a13f9776527335a0e61938b079d3ef79bc7a95216f2bc033dad58ad1"
TRANSFER = Path(__file__).resolve().parents[1] / "benchmarks/batch-054-stories-ffn-transfer.json"
WEIGHT_OFFSETS = {"w1": 64, "w3": 11072}


def digest(raw):
    return sha256(raw).hexdigest()


def verify_field():
    half_power = pow(3, (P - 1) // 2, P)
    if any(P % d == 0 for d in range(2, isqrt(P) + 1)):
        raise ValueError("trial division rejected the witness field")
    # A prime divisor q would have ord_q(3) = 2**16, so q >= P.
    if P != 2**16 + 1 or half_power != P - 1:
        raise ValueError("multiplicative-order certificate rejected the witness field")
    if any(root * root % P != P - 1 for root in ROOTS):
        raise ValueError("imaginary unit does not reduce to a square root of minus one")
    return {"prime": P, "trial_division_through": isqrt(P), "order_witness_base": 3,
            "order_witness_half_power": half_power}


def bits_residue(word, divisor):
    exponent = (word >> 23) & 0xff
    mantissa = word & 0x7fffff
    if exponent == 0xff:
        raise ValueError("nonfinite binary32 weight")
    if exponent:
        mantissa |= 1 << 23
    power = exponent - 150 if exponent else -149
    numerator = (-mantissa if word >> 31 else mantissa) << max(0, power)
    denominator = divisor << max(0, -power)
    if gcd(denominator, P) != 1:
        raise ValueError("binary32 denominator is not a unit")
    return numerator * pow(denominator, P - 2, P) % P


def ratio_residue(value, divisor):
    # Every finite binary32 value is exactly representable in binary64.
    if not isfinite(value):
        raise ValueError("nonfinite weight in independent decode")
    numerator, denominator = value.as_integer_ratio()
    return numerator * pow(denominator * divisor, -1, P) % P


def modular_det(matrix):
    rows = [list(row) for row in matrix]
    determinant = 1
    for col in range(len(rows)):
        pivot = next((j for j in range(col, len(rows)) if rows[j][col] % P), None)
        if pivot is None:
            return 0
        if pivot != col:
            rows[pivot], rows[col] = rows[col], rows[pivot]
            determinant = -determinant
        leading = rows[col][col]
        determinant = determinant * leading % P
        inverse = pow(leading, -1, P)
        for row in rows[col + 1:]:
            factor = row[col] * inverse % P
            for j in range(col + 1, len(rows)):
                row[j] = (row[j] - factor * rows[col][j]) % P
            row[col] = 0
    return determinant


def bareiss_det(matrix):
    rows = [list(row) for row in matrix]
    sign, previous = 1, 1
    for col in range(len(rows) - 1):
        pivot = next((j for j in range(col, len(rows)) if rows[j][col]), None)
        if pivot is None:
            return 0
        if pivot != col:
            rows[pivot], rows[col] = rows[col], rows[pivot]
            sign = -sign
        leading = rows[col][col]
        for row in rows[col + 1:]:
            for j in range(col + 1, len(rows)):
                value = leading * row[j] - row[col] * rows[col][j]
                row[j], remainder = divmod(value, previous)
                if remainder:
                    raise ValueError("Bareiss division was not exact")
            row[col] = 0
        previous = leading
    return sign * rows[-1][-1]


def load_weights(capture):
    transfer_raw = TRANSFER.read_bytes()
    if digest(transfer_raw) != TRANSFER_SHA:
        raise ValueError("changed scale receipt")
    profile = json.loads(transfer_raw, parse_float=Fraction)["profile"]
    if (profile["weights_sha256"] != WEIGHTS_SHA or profile["gate_scale"] != GATE_DIVISOR
            or profile["complex_step"] != Fraction(1, UP_DIVISOR)):
        raise ValueError("unexpected paired column scales")
    manifest_raw = capture.read_bytes()
    manifest = json.loads(manifest_raw)
    record = manifest["weights"]
    if (manifest["schema"] != "mollu/batch-050/stories260k-ffn-capture/v1" or manifest["layer"] != 0
            or manifest["model"]["checkpoint_sha256"] != CHECKPOINT_SHA
            or manifest["checkpoint_header"][:2] != [INPUTS, OUTPUTS]
            or record["sha256"] != WEIGHTS_SHA or record["dtype"] != "<f4" or record["file"] != WEIGHTS_FILE):
        raise ValueError("unexpected pinned weight manifest")
    for name, offset in WEIGHT_OFFSETS.items():
        if record["fields"][name] != {"offset": offset, "shape": [OUTPUTS, INPUTS]}:
            raise ValueError(f"incorrect binary32 shape or offset for {name}")
    raw = (capture.parent / WEIGHTS_FILE).read_bytes()
    if digest(raw) != WEIGHTS_SHA or len(raw) != 4 * (INPUTS + 3 * INPUTS * OUTPUTS):
        raise ValueError("changed or truncated weight bytes")
    return raw, digest(manifest_raw)


def decode_minor(raw, name, divisor):
    offset, count = 4 * WEIGHT_OFFSETS[name], INPUTS * INPUTS
    words = struct.unpack_from(f"<{count}I", raw, offset)
    floats = struct.unpack_from(f"<{count}f", raw, offset)
    direct = [bits_residue(word, divisor) for word in words]
    independent = [ratio_residue(value, divisor) for value in floats]
    if direct != independent:
        raise ValueError(f"independent binary32 reduction differs for {name}")
    return direct


def witness(capture):
    field = verify_field()
    raw, manifest_sha = load_weights(capture)
    gate = decode_minor(raw, "w1", GATE_DIVISOR)
    up = decode_minor(raw, "w3", UP_DIVISOR)
    reductions = []
    for root in ROOTS:
        entries = [(a + root * b) % P for a, b in zip(gate, up, strict=True)]
        matrix = [entries[i:i + INPUTS] for i in range(0, len(entries), INPUTS)]
        determinant = modular_det(matrix)
        centered_lift = [[x if x <= P // 2 else x - P for x in row] for row in matrix]
        integer_determinant = bareiss_det(centered_lift)
        if not determinant or integer_determinant % P != determinant:
            raise ValueError(f"determinant methods fail to certify the minor for i -> {root}")
        reductions.append({"imaginary_unit_image": root, "modular_determinant": determinant,
                           "centered_integer_lift_determinant": str(integer_determinant),
                           "row_major_u32le_sha256": digest(struct.pack(f"<{len(entries)}I", *entries))})
    return {
        "schema": "mollu/batch-068/stories260k-affine-rank/v1",
        "sources": {"checkpoint_sha256": CHECKPOINT_SHA, "capture_manifest_sha256": manifest_sha,
                    "weights_file": WEIGHTS_FILE, "weights_sha256": WEIGHTS_SHA, "dtype": "<f4",
                    "field_offsets_in_words": WEIGHT_OFFSETS, "scale_receipt_sha256": TRANSFER_SHA},
        "paired_map": {"shape": [OUTPUTS, INPUTS], "real_gate_divisor": GATE_DIVISOR,
                       "imaginary_up_divisor": UP_DIVISOR},
        "field": field,
        "minor": {"rows_zero_based": list(range(INPUTS)), "columns_zero_based": list(range(INPUTS)),
                  "reductions": reductions},
        "complex_rank": INPUTS,
        "minimum_complex_linear_latent_dimension": INPUTS,
    }


def self_test():
    verify_field()
    for word in (0, 0x80000000, 1, 0x80000001, 0x00800000, 0x3f800000, 0xc0200000, 0x7f7fffff):
        value = struct.unpack("<f", struct.pack("<I", word))[0]
        for divisor in (GATE_DIVISOR, UP_DIVISOR):
            if bits_residue(word, divisor) != ratio_residue(value, divisor):
                raise ValueError("binary32 decoder test failed")
    for matrix, expected in (([[0, 1], [2, 3]], -2), ([[3, 6], [2, 4]], 0),
                             ([[2, 1, 3], [4, 2, 1], [1, 0, 1]], -5)):
        if modular_det(matrix) != expected % P or bareiss_det(matrix) != expected:
            raise ValueError("determinant test failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="mode", required=True)
    subparsers.add_parser("self-test")
    replay = subparsers.add_parser("replay")
    replay.add_argument("capture", type=Path)
    replay.add_argument("--check", type=Path)
    args = parser.parse_args()
    if args.mode == "self-test":
        self_test()
        return
    result = witness(args.capture)
    if args.check and result != json.loads(args.check.read_bytes()):
        raise ValueError("affine rank receipt differs from replay")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
