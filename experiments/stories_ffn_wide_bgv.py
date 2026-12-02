"""Export the frozen Batch 055 integer FFN and verify the two-field program."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path
import platform

import numpy as np

from experiments import stories_ffn_exact_basis as basis
from experiments import stories_ffn_exact_width as width
from experiments import stories_ffn_integrated as integrated
from experiments import stories_ffn_screen as screen
from experiments.rns_joint import is_prime


SOURCE = Path("benchmarks/batch-055-stories-ffn-exact-width.json")
SOURCE_SHA256 = "6fc4e2aca4a923465c014d8dd3c4c74a4fa7f51b6eb9b62e668ac45954dee81f"
PROMPTS = Path("research/fixtures/stories260k-ffn-054-prompts.json")
FIXTURE_ID = "stories260k-layer0-central-factorials-b055-heldout-b054-v1"
RING_DEGREE = 8192
QUERIES = 32


def compile_polynomial(program, terms):
    powers = [Fraction(0)] * 9
    sx, sg, _ = program["scales"]
    odd, remainder = divmod(program["activation_denominator"], 2 * sx * sg)
    if remainder:
        raise ValueError("the exact half-linear coefficient is not integral")
    powers[1] = Fraction(odd)
    for code, (coefficients, denominator) in zip(program["basis_codes"], terms, strict=True):
        for i, coefficient in enumerate(coefficients):
            powers[2 * i] += Fraction(code * coefficient, denominator)
    if any(powers[i] for i in (3, 5, 7)) or not powers[8]:
        raise ValueError("wrong blocked polynomial support")
    return powers


def blocked_field(projected, polynomial, program, prime, padded_hidden):
    """Replay the four products over one field with explicit zero padding."""
    x, w1, w3, w2 = (words.astype(object) for words in projected)
    pad = padded_hidden - len(w1)
    # Default NumPy padding can insert int64 scalars into an object array.
    zero = np.array(0, dtype=object)
    w1 = np.pad(w1, ((0, pad), (0, 0)), constant_values=zero)
    w3 = np.pad(w3, ((0, pad), (0, 0)), constant_values=zero)
    w2 = np.pad(w2, ((0, 0), (0, pad)), constant_values=zero)
    a = [word.numerator * pow(word.denominator, -1, prime) % prime for word in polynomial]
    gate = (x @ w1.T) % prime
    up = (x @ w3.T) % prime
    square = gate * gate % prime
    fourth = square * square % prime
    value = (a[0] + a[1] * gate + a[2] * square + a[4] * fourth
             + fourth * (a[6] * square + a[8] * fourth)) % prime
    hidden = up * value % prime
    if np.any(hidden[:, len(w1) - pad:]):
        raise ValueError("a padded hidden coordinate contributes to the release")
    # The fixed polynomial divisor, up content, and down row content all
    # divide the exact numerator. Apply their combined inverse for each row.
    lowering = np.array([pow(content, -1, prime) for content in program["output_contents"]],
                        dtype=object)
    down = w2.T * lowering % prime
    return (hidden @ down - np.array(program["centers"], dtype=object)) % prime


def export(capture_path):
    archive, source_hash = width.read_receipt(SOURCE)
    if source_hash != SOURCE_SHA256:
        raise ValueError("changed Batch 055 exact program")
    prompts_hash = archive["fresh_prompt_sha256"]
    manifest, manifest_hash, tensors, weights = screen.read_capture(capture_path, PROMPTS, prompts_hash)
    frozen = archive["calibration"]
    if (manifest_hash != archive["fresh_manifest_sha256"]
            or manifest["weights"]["sha256"] != frozen["weights_sha256"]):
        raise ValueError("changed held-out rows or public weights")
    program = width.integer_record(frozen["arms"]["central_factorials"], int)
    terms = basis.integer_basis(5, central=True)
    polynomial = compile_polynomial(program, terms)
    projected = basis.quantize_projection(tensors["x"], weights, program["scales"])
    sx, sg, sw = program["scales"]
    for source, rounded, scale in zip(
        (tensors["x"], weights["w1"], weights["w3"], weights["w2"]),
        projected, (sx, sg, sw, sw), strict=True,
    ):
        # Independently check each binary32 input's signed nearest-even rule.
        if any(round(Fraction(float(value)) * scale) != int(code)
               for value, code in zip(source.flat, rounded.flat, strict=True)):
            raise ValueError("projection quantization changed or clipped a coefficient")
    words, contents, denominator, fixed_divisor = basis.exact_numerators(
        projected, (program["activation_denominator"], program["basis_codes"]), program["scales"], terms,
    )
    if (contents, denominator, fixed_divisor) != (
        program["output_contents"], program["output_denominator"], program["activation_fixed_divisor"],
    ):
        raise ValueError("Batch 055 output normalization changed")
    required_width, witness = width.largest_distance(words, program["centers"])
    archived_arm = archive["arms"]["central_factorials"]
    if (required_width != int(archived_arm["frozen_center_width_all"])
            or witness != archived_arm["full_width_witness"]):
        raise ValueError("the exact combined-split width differs from Batch 055")
    ncal = integrated.NCAL
    held_out = (projected[0][ncal:], *projected[1:])
    centered = words[ncal:] - program["centers"]
    x, w1, w3, w2 = held_out
    if len(x) != archive["held_out_positions"] or len(x) % QUERIES:
        raise ValueError("wrong held-out split or incomplete requests")
    padded_hidden = RING_DEGREE // QUERIES
    if not len(w1) <= padded_hidden or w3.shape != w1.shape or w2.shape != (x.shape[1], len(w1)):
        raise ValueError("incompatible FFN dimensions")
    geometry = next(row for row in archived_arm["modeled_layouts"] if row["ring_degree"] == RING_DEGREE)
    threshold = geometry["two_lane_capacity_only_threshold"]
    p0, p1 = map(int, threshold["minimum_primes"])
    for prime in (p0, p1):
        if prime % (2 * RING_DEGREE) != 1 or not is_prime(prime):
            raise ValueError("invalid batching prime")
    product = p0 * p1
    if p0 == p1 or product != int(threshold["product"]) or product < required_width:
        raise ValueError("two-field centered capacity changed")
    first, second = [blocked_field(held_out, polynomial, program, prime, padded_hidden)
                     for prime in (p0, p1)]
    for residue, prime in ((first, p0), (second, p1)):
        if not np.array_equal(residue, centered % prime):
            raise ValueError(f"blocked field program disagrees with the exact numerator modulo {prime}")
    reconstructed = first + p0 * ((second - first) * pow(p0, -1, p1) % p1)
    reconstructed = np.where(reconstructed > product // 2, reconstructed - product, reconstructed)
    if not np.array_equal(reconstructed, centered):
        raise ValueError("CRT reconstruction disagrees with the exact held-out release")
    _, _, _, reference, _ = screen.reference(tensors, weights)
    reference = reference[ncal:]
    output = (words[ncal:] * contents).astype(float) / denominator
    fidelity = integrated.metrics(output, reference, (screen.AGGREGATE_LIMIT, screen.ROW_LIMIT))
    if not fidelity["passes"]:
        raise ValueError("exact program misses the frozen fidelity gate")
    sources = {
        "batch_055_receipt_sha256": source_hash,
        "batch_055_calibration_sha256": frozen["calibration_sha256"],
        "batch_054_manifest_sha256": manifest_hash,
        "batch_054_trace_sha256": manifest["trace"]["sha256"],
        "prompts_sha256": prompts_hash,
        "weights_sha256": manifest["weights"]["sha256"],
        "model": manifest["model"],
        "capture_source": manifest["source"],
    }
    fixture = {
        "schema": "mollu/batch-057/stories260k-wide-bgv-fixture/v1",
        "fixture_id": FIXTURE_ID,
        "sources": sources,
        "ring_degree": RING_DEGREE,
        "queries_per_request": QUERIES,
        "layout": {"rows": 2, "queries_per_row": QUERIES // 2,
                   "hidden": len(w1), "padded_hidden": padded_hidden},
        "held_out_combined_row_interval": [ncal, ncal + len(x)],
        "scales": program["scales"],
        "plaintext_primes": [str(p0), str(p1)],
        "polynomial_numerators": [str(word.numerator) for word in polynomial],
        "polynomial_denominators": [str(word.denominator) for word in polynomial],
        "input_rows": x.tolist(),
        "gate_weights": w1.tolist(),
        "up_weights": w3.tolist(),
        "down_weights": w2.tolist(),
        "output_contents": list(map(str, contents)),
        "centers": list(map(str, program["centers"])),
        "output_denominator": str(denominator),
        "exact_centered_outputs": [list(map(str, row)) for row in centered],
        "original_expected": reference.tolist(),
    }
    receipt = {
        "schema": "mollu/batch-057/stories260k-wide-bgv-fixture-receipt/v1",
        "fixture_id": FIXTURE_ID,
        "sources": sources,
        "environment": {"python": platform.python_version(), "numpy": np.__version__},
        "held_out_positions": len(x),
        "coordinates_per_position": x.shape[1],
        "layout": fixture["layout"],
        "ring_degree": RING_DEGREE,
        "queries_per_request": QUERIES,
        "plaintext_primes": fixture["plaintext_primes"],
        "plaintext_modulus_product": str(product),
        "batch_055_required_width": str(required_width),
        "held_out_required_width": str(2 * np.max(np.abs(centered)) + 1),
        "frozen_width_witness": witness,
        "signed_input_range": [int(x.min()), int(x.max())],
        "checked_nearest_even_coefficients": sum(matrix.size for matrix in projected),
        "checked_blocked_field_coordinates": 2 * centered.size,
        "checked_centered_crt_coordinates": centered.size,
        "held_out_fidelity": fidelity,
    }
    return fixture, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    fixture, receipt = export(args.capture)
    raw = (json.dumps(fixture, separators=(",", ":"), allow_nan=False) + "\n").encode()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(raw)
    receipt["fixture_sha256"] = sha256(raw).hexdigest()
    receipt["fixture_bytes"] = len(raw)
    print(json.dumps(receipt, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
