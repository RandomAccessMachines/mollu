"""Evaluate fixed wider fits and export a complete first-layer reference fixture."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments.capture_stories_ffn import CHECKPOINT_HASH, CONFIG, MODEL_REV, layer_weights, pinned
from experiments.stories_ffn_integrated import export_integral, polynomial_output, step_output
from experiments.stories_ffn_single_query_replay import FIXTURE
from experiments.stories_first_token_domain import accuracy, interval


GATE_SCALE = 5.5
STEP = 1/64
EPSILON = 1e-5
NORM_DOMAINS = ((0.03, 0.16), (0.06, 0.22))


def silu(x):
    return x / (1 + np.exp(-x))


def gate_fit():
    coefficients = cheb.chebinterpolate(lambda t: silu(GATE_SCALE*t) - GATE_SCALE*t/2, 8)
    coefficients[1::2] = 0
    coefficients[1] = GATE_SCALE/2
    return coefficients, export_integral(coefficients)


def norm_fit(domain):
    lower, upper = domain
    center = (upper + lower)/2
    radius = (upper - lower)/2
    coefficients = cheb.chebinterpolate(lambda z: 1 / np.sqrt(center + radius*z), 10)
    return {"lower": lower, "upper": upper, "chebyshev": coefficients.tolist()}


def layer_zero(raw):
    model, _, layers, heads, kv_heads, vocab, _ = CONFIG
    head = model // heads
    kv = kv_heads * head
    coefficients = np.frombuffer(raw, dtype="<f4", offset=28).astype(np.float64)
    # The pinned checkpoint stores all layers of one tensor contiguously.
    dimensions = ((vocab, model), (layers, model), (layers, model, model), (layers, kv, model),
                  (layers, kv, model), (layers, model, model), (layers, model))
    blocks = []
    start = 0
    for shape in dimensions:
        count = int(np.prod(shape))
        blocks.append(coefficients[start:start+count].reshape(shape))
        start += count
    embedding, gamma_att, _, _, value, out, gamma_ffn = blocks
    repeated_v = value[0].reshape(kv_heads, head, model).repeat(heads//kv_heads, axis=0).reshape(model, model)
    return embedding, gamma_att[0], out[0] @ repeated_v, gamma_ffn[0]


def energy(x):
    return np.mean(x*x, axis=1) + EPSILON


def fitted_norm(x, profile):
    lower, upper = profile["lower"], profile["upper"]
    e = energy(x)
    z = (e - (upper + lower)/2) / ((upper - lower)/2)
    return x * cheb.chebval(z, profile["chebyshev"])[:, None], z, e


def fit_comparison(x, weights, expected, original, new_fit, new_integral):
    w1, w2, w3 = weights
    gate, up = x @ w1.T, x @ w3.T
    scaled = gate/GATE_SCALE
    return {
        "rows": len(x), "gate_range": interval(gate),
        "archived_complex_step": accuracy(step_output(gate/original["gate_scale"], up, w2,
            original["antiderivative"], original["complex_step"]), expected),
        "refit_real": accuracy(polynomial_output(scaled, up, w2, new_fit), expected),
        "refit_complex_step": accuracy(step_output(scaled, up, w2, new_integral, STEP), expected),
    }


def run(checkpoint_path, fixture_path):
    raw = pinned(checkpoint_path.read_bytes(), CHECKPOINT_HASH, "checkpoint")
    f = json.loads(pinned(fixture_path.read_bytes(), FIXTURE, "Batch 054 fixture"))
    weight_data, fields = layer_weights(raw)
    weights = tuple(np.asarray(f[name]) for name in ("w1", "w2", "w3"))
    for name, expected in zip(("w1", "w2", "w3"), weights, strict=True):
        field = fields[name]
        original = np.frombuffer(weight_data, "<f4", int(np.prod(field["shape"])), 4*field["offset"])
        if not np.array_equal(original.reshape(field["shape"]), expected):
            raise ValueError(f"checkpoint {name} differs from the sequence fixture")
    w1, w2, w3 = weights
    embedding, gamma_att, attention, gamma_ffn = layer_zero(raw)
    exact_att = embedding / np.sqrt(energy(embedding))[:, None]
    att_map = attention * gamma_att
    exact_residual = embedding + exact_att @ att_map.T
    exact_norm = exact_residual / np.sqrt(energy(exact_residual))[:, None]
    exact_input = exact_norm * gamma_ffn
    bos_error = float(np.max(np.abs(exact_input[1] - f["inputs"][0])))
    if not np.isfinite(exact_input).all() or bos_error > 1e-6:
        raise ValueError("model-derived FFN input fails the existing BOS cross-check")
    exact_ffn = (silu(exact_input @ w1.T) * (exact_input @ w3.T)) @ w2.T
    exact_layer = exact_residual + exact_ffn

    coefficients, integral = gate_fit()
    held = np.flatnonzero(np.asarray(f["splits"]) == "held_out")
    if len(held) != 256:
        raise ValueError("unexpected sequence holdout")
    held_input = np.asarray(f["inputs"])[held]
    held_exact = (silu(held_input @ w1.T) * (held_input @ w3.T)) @ w2.T
    comparisons = {
        "position_zero": fit_comparison(exact_input, weights, exact_ffn, f, coefficients, integral),
        "sequence_holdout": fit_comparison(held_input, weights, held_exact, f, coefficients, integral),
    }

    norms = [norm_fit(d) for d in NORM_DOMAINS]
    att_norm, att_z, att_energy = fitted_norm(embedding, norms[0])
    residual = embedding + att_norm @ att_map.T
    pre_ffn, ffn_z, ffn_energy = fitted_norm(residual, norms[1])
    folded_w1, folded_w3 = w1 * gamma_ffn, w3 * gamma_ffn
    gate, up = pre_ffn @ folded_w1.T, pre_ffn @ folded_w3.T
    expected_ffn = step_output(gate/GATE_SCALE, up, w2, integral, STEP)
    fitted_layer = residual + expected_ffn
    normalized_energies = [interval(att_z), interval(ffn_z)]
    composition = {
        "normalized_energy_coordinates": normalized_energies,
        "energies": [interval(att_energy), interval(ffn_energy)],
        "attention_normalized_max_abs": float(np.max(np.abs(att_norm - exact_att))),
        "attention_residual_max_abs": float(np.max(np.abs(residual - exact_residual))),
        "ffn_normalized_max_abs": float(np.max(np.abs(pre_ffn - exact_norm))),
        "isolated_ffn": accuracy(expected_ffn, exact_ffn), "layer": accuracy(fitted_layer, exact_layer),
    }
    eligible = (all(d["refit_complex_step"]["passes"] for d in comparisons.values())
                and all(-1 <= low <= high <= 1 for low, high in normalized_energies)
                and composition["isolated_ffn"]["passes"] and composition["layer"]["passes"])
    receipt = {
        "source_base": "39bd0d3378e346b559cd592d15411953ee7f7ab1",
        "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "checkpoint_sha256": CHECKPOINT_HASH, "model_revision": MODEL_REV, "sequence_fixture_sha256": FIXTURE,
        "environment": {"numpy": np.__version__, "python": platform.python_version(), "system": platform.system(),
                        "machine": platform.machine()}, "bos_max_error": bos_error,
        "archived_sequence_reference_max_delta": float(np.max(np.abs(np.asarray(f["expected"])[held] - held_exact))),
        "refit": {"gate_scale": GATE_SCALE, "step": STEP, "chebyshev": coefficients.tolist(), "antiderivative": integral},
        "norms": norms, "rosters": comparisons, "composition": composition, "eligible_for_backend": eligible,
    }
    n = len(embedding)
    backend = {
        "schema": "mollu/batch-075/first-layer-fixture/v1", "checkpoint_sha256": CHECKPOINT_HASH,
        "raw": embedding.tolist(), "attention": att_map.tolist(), "norms": norms,
        "ffn": {
            "w1": folded_w1.tolist(), "w2": w2.tolist(), "w3": folded_w3.tolist(),
            "chebyshev": coefficients.tolist(), "antiderivative": integral, "gate_scale": GATE_SCALE,
            "complex_step": STEP, "inputs": pre_ffn.tolist(), "splits": ["vocabulary"]*n,
            "expected": ((silu(gate) * up) @ w2.T).tolist(),
        },
        "prefix": {"attention_energy_coordinate": att_z[:, None].tolist(), "attention_normalized": att_norm.tolist(),
                   "attention_residual": residual.tolist(), "ffn_energy_coordinate": ffn_z[:, None].tolist(),
                   "ffn_normalized": pre_ffn.tolist()},
        "fitted_ffn": expected_ffn.tolist(), "fitted_layer": fitted_layer.tolist(), "original_layer": exact_layer.tolist(),
    }
    return receipt, backend


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--composition-fixture", type=Path)
    args = parser.parse_args()
    receipt, backend = run(args.checkpoint, args.fixture)
    if args.composition_fixture and receipt["eligible_for_backend"]:
        raw = (json.dumps(backend, separators=(",", ":"), allow_nan=False) + "\n").encode()
        args.composition_fixture.write_bytes(raw)
        receipt["composition_fixture_sha256"] = sha256(raw).hexdigest()
    print(json.dumps(receipt, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
