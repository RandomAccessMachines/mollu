"""Bind a packed encrypted RMS successor to the pinned Stories260K checkpoint."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments.capture_stories_ffn import CHECKPOINT_HASH, pinned
from experiments.stories_first_layer_fit import EPSILON, layer_zero
from experiments.stories_modular_attention import model_inputs
from experiments.stories_projection_ingress import B132
from experiments.stories_terminal_packed_attention import B089, ROOT, verify_fixture


B154 = ROOT / "benchmarks/batch-154-projection-fixture.json"
LOW, HIGH = 1/32, 1/4
CENTER, RADIUS = (LOW+HIGH)/2, (HIGH-LOW)/2
DEGREE = 15


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def energy(x):
    return np.mean(x*x, axis=-1) + EPSILON


def guard_energies(by_head, skip):
    """One cyclic head fold skips a feature pair exactly when h wraps."""
    residual = np.add(skip, np.sum(by_head, axis=0))
    crossed = np.zeros_like(residual)
    for h in range(len(by_head)):
        moved = np.concatenate((np.roll(crossed[..., :32], -1, axis=-1),
                                np.roll(crossed[..., 32:], -1, axis=-1)), axis=-1)
        yield energy(residual - crossed + moved)
        crossed += by_head[h]


def model_domain(projected, gains, skip):
    lower = np.full(8, np.inf)
    upper = np.zeros(8)
    for start in range(0, len(skip), 16):
        slab = slice(start, start+16)
        u, v = projected[:, slab, None, :], projected[:, None, :, :]
        weighted = (u+v)/2 + (gains[:, slab, :, None]-0.5)*(u-v)
        for h, variance in enumerate(guard_energies(weighted, skip[None, :, :])):
            if not np.isfinite(variance).all():
                raise ValueError("nonfinite model energy")
            lower[h] = min(lower[h], np.min(variance))
            upper[h] = max(upper[h], np.max(variance))
    if np.min(lower) <= LOW or np.max(upper) >= HIGH:
        raise ValueError("a finite model input lies outside the RMS interval")
    return list(zip(lower.tolist(), upper.tolist(), strict=True))


def build(checkpoint):
    workers = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
    if np.__version__ != "2.3.5" or any(os.environ.get(k) != "1" for k in workers):
        raise ValueError("expected pinned NumPy 2.3.5 with one numerical worker")
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, "Stories260K checkpoint")
    skip, _, _, gamma = layer_zero(raw)
    archive, terminals = verify_fixture(B132)
    ingress = json.loads(B154.read_bytes())
    if (ingress["checkpoint_sha256"], ingress["b089_sha256"], ingress["b132_sha256"]) != (
        CHECKPOINT_HASH, digest(B089), digest(B132)
    ):
        raise ValueError("detached projection fixture")
    projected, gains, _ = model_inputs(checkpoint)
    ranges = model_domain(projected, gains, skip)
    coefficients = cheb.chebinterpolate(lambda z: 1/np.sqrt(CENTER+RADIUS*z), DEGREE)
    grid = np.linspace(-1, 1, 65537)
    fit_grid_error = np.max(np.abs(cheb.chebval(grid, coefficients)-1/np.sqrt(CENTER+RADIUS*grid)))
    if not np.isfinite(coefficients).all() or not 0 < fit_grid_error < 1/10000:
        raise ValueError("RMS grid screen failed")

    def record(source):
        i, j = source["tokens"]
        terminal = terminals[i, j]
        v = (projected[:, i, :] + projected[:, j, :])/2
        v += (gains[:, i, j, None]-0.5)*(projected[:, i, :]-projected[:, j, :])
        exact = v.sum(axis=0)
        if not np.allclose(exact, terminal["real_target"], atol=5e-14, rtol=0):
            raise ValueError("projection includes a different output matrix or gate")
        weights = np.array([cheb.chebval(w/(r*2**40), c) for w, r, c in zip(
            source["new_gap_f40"], archive["selected_ckks"]["radii"],
            archive["selected_ckks"]["coefficients"], strict=True)])
        u, v = np.asarray(terminal["u"])/2**13, np.asarray(terminal["v"])/2**13
        fitted = (u+v)/2 + weights[:, None]*(u-v)
        fitted_energy = list(guard_energies(fitted, skip[j]))
        if any(not LOW < v < HIGH for v in fitted_energy):
            raise ValueError("fitted guard falls outside the normalization interval")
        fitted_residual, residual = fitted.sum(axis=0) + skip[j], exact + skip[j]
        fit_inverse = cheb.chebval((np.asarray(fitted_energy)-CENTER)/RADIUS, coefficients)
        return {"tokens": [i, j], "skip": skip[j].tolist(),
                "fitted_paired_energies": fitted_energy, "fitted_paired_inverses": fit_inverse.tolist(),
                "fitted_residual": fitted_residual.tolist(), "model_energy": float(energy(residual)),
                "fitted_norm": (gamma*fitted_residual*fit_inverse[0]).tolist(),
                "model_norm": (gamma*residual/np.sqrt(energy(residual))).tolist()}

    warmup, *pairs = map(record, [ingress["warmup"], *ingress["pairs"]])
    return {"schema": "mollu/batch-170/projected-residual-rms-fixture/v1", "checkpoint_sha256": CHECKPOINT_HASH,
            "b089_sha256": digest(B089), "b132_sha256": digest(B132), "b154_sha256": digest(B154),
            "source_sha256": digest(Path(__file__)), "environment": {"numpy": np.__version__, "python": platform.python_version()},
            "epsilon": EPSILON, "domain": [LOW, HIGH], "chebyshev": coefficients.tolist(), "gamma": gamma.tolist(),
            "original_model_pairs": len(skip)**2, "original_energy_ranges": ranges,
            "inverse_grid_samples": len(grid), "inverse_grid_max_abs_error": float(fit_grid_error),
            "warmup": warmup, "pairs": pairs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.checkpoint), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
