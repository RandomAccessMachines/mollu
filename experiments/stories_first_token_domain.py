"""Screen the existing FFN polynomials on the public single-token checkpoint domain."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform

import numpy as np

from experiments.capture_stories_ffn import CHECKPOINT_HASH, CONFIG, MODEL_REV, layer_weights, pinned
from experiments.stories_ffn_single_query_replay import FIXTURE


def rmsnorm(x, weights):
    energy = np.mean(x * x, axis=1) + 1e-5
    return x * weights / np.sqrt(energy[:, None]), energy


def interval(x):
    return [float(np.min(x)), float(np.max(x))]


def accuracy(candidate, original):
    residual = candidate - original
    if not np.isfinite(residual).all():
        raise ValueError("nonfinite polynomial output")
    relative = np.linalg.norm(residual, axis=1) / np.maximum(np.linalg.norm(original, axis=1), 2**-20)
    aggregate = float(np.linalg.norm(residual) / np.linalg.norm(original))
    token = int(np.argmax(relative))
    failures = list(map(int, np.flatnonzero(relative > 0.15)))
    return dict(aggregate_relative=aggregate, worst_token=token, worst_relative=float(relative[token]),
                worst_token_absolute=float(np.max(np.abs(residual[token]))), failing_tokens=failures,
                passes=aggregate <= 0.05 and not failures)


def screen(checkpoint_path, fixture_path):
    raw = pinned(checkpoint_path.read_bytes(), CHECKPOINT_HASH, "checkpoint")
    f = json.loads(pinned(fixture_path.read_bytes(), FIXTURE, "B072 fixture"))
    reference_weights, fields = layer_weights(raw)
    for name in "w1", "w2", "w3":
        geom = fields[name]
        source = np.frombuffer(reference_weights, dtype="<f4", offset=4*geom["offset"],
                               count=int(np.prod(geom["shape"]))).reshape(geom["shape"])
        if not np.array_equal(source, np.asarray(f[name])):
            raise ValueError(f"realized checkpoint differs from the {name} used in the FFN fixture")
    d, _, layers, heads, kv_heads, vocab, _ = CONFIG
    head_width = d // heads
    kv_width = kv_heads * head_width
    weights = np.frombuffer(raw, dtype="<f4", offset=28).astype(np.float64)
    embeddings = weights[:vocab*d].reshape(vocab, d)
    att_start = vocab*d
    v_start = att_start + layers*(d + d*d + d*kv_width)
    out_start = v_start + layers*kv_width*d
    post_norm_start = out_start + layers*d*d
    value = weights[v_start:v_start+kv_width*d].reshape(kv_heads, head_width, d)
    repeated_value = value.repeat(heads//kv_heads, axis=0).reshape(d, d)
    out = weights[out_start:out_start+d*d].reshape(d, d)
    x, att_energy = rmsnorm(embeddings, weights[att_start:att_start+d])
    residual = embeddings + x @ (out @ repeated_value).T
    normalized, ffn_energy = rmsnorm(residual, weights[post_norm_start:post_norm_start+d])
    bos_error = float(np.max(np.abs(normalized[1] - f["inputs"][0])))
    if not np.isfinite(normalized).all() or bos_error > 1e-6:
        raise ValueError("one-token predecessor fails the independent BOS fixture")

    gate, up = (normalized @ np.asarray(f[name]).T for name in ("w1", "w3"))
    down = np.asarray(f["w2"]).T
    original = (gate/(1 + np.exp(-gate)) * up) @ down
    z = gate/f["gate_scale"]
    cheb = np.polynomial.chebyshev.chebval
    real = (cheb(z, f["chebyshev"]) * up) @ down
    step = f["complex_step"]
    complex_step = (np.imag(cheb(z + 1j*step*up, f["antiderivative"])) / step) @ down
    results = {"real_chebyshev": accuracy(real, original), "complex_step": accuracy(complex_step, original)}
    failures = sorted(set(results["real_chebyshev"]["failing_tokens"]) | set(results["complex_step"]["failing_tokens"]))
    witnesses = [{"token": n, "normalized_gate_range": interval(z[n]), "output_norm": float(np.linalg.norm(original[n])),
                  "maximum_affine_input": float(np.max(np.abs(normalized[n])))} for n in failures]
    return dict(
        source_base="615703f980e5fe159e0cd964420be8d3584e7cc0",
        source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(), model_revision=MODEL_REV,
        checkpoint_sha256=CHECKPOINT_HASH, fixture_sha256=FIXTURE, vocab_rows=vocab,
        environment={"numpy": np.__version__, "python": platform.python_version(), "system": platform.system(),
                     "machine": platform.machine()}, epsilon=1e-5, bos_max_error=bos_error,
        attention_rmsnorm_energy=interval(att_energy), ffn_rmsnorm_energy=interval(ffn_energy),
        normalized_input_range=interval(normalized), normalized_gate_range=interval(z),
        outside_fitted_interval_tokens=list(map(int, np.flatnonzero(np.max(np.abs(z), axis=1) > 1))),
        polynomial_comparisons=results, witnesses=witnesses,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoint", required=True, type=Path)
    p.add_argument("--fixture", required=True, type=Path)
    a = p.parse_args()
    print(json.dumps(screen(a.checkpoint, a.fixture), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
