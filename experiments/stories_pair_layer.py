"""Independent dense and cyclic slot references for the trained B174 FFN."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments.capture_stories_ffn import CHECKPOINT_HASH, layer_weights, pinned
from experiments.stories_first_layer_fit import GATE_SCALE, STEP, gate_fit, silu
from experiments.stories_projection_ingress import BENCH, digest


SOURCE = BENCH / "batch-170-residual-rms-fixture.json"
ATTENTION = BENCH / "batch-132-terminal-packed-attention-fixture.json"


def trained_weights(checkpoint):
    data, fields = layer_weights(pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, "Stories260K"))
    model = {}
    for name, field in fields.items():
        start = 4*field["offset"]
        end = start + 4*int(np.prod(field["shape"]))
        model[name] = np.frombuffer(data[start:end], dtype="<f4").astype(np.float64).reshape(field["shape"])
    return model, sha256(data).hexdigest()


def slot_oracle(inputs, w1, w3, w2, primitive):
    n_samples = len(inputs)
    layout = np.zeros((64, 8, n_samples), dtype=np.complex128)
    layout[:, 0, :] = np.tile((inputs[:, :32]+1j*inputs[:, 32:]).T, (2, 1))
    packed = layout.reshape(512, n_samples)
    for shift in (1, 2, 4):
        packed = packed+np.roll(packed, -shift, axis=0)
    packed = packed.reshape(layout.shape)

    affine = np.zeros_like(layout)
    down_weights = w2[:32, :] + 1j*w2[32:, :]
    joined = w1/GATE_SCALE + 1j*STEP*w3
    for distance in range(32):
        rotated = np.roll(packed, -distance, axis=0)
        for f, h in np.ndindex(64, 8):
            hidden = 8*(f % 32)+h
            if hidden >= 172:
                continue
            source = (f+distance+(h != 0)) % 32
            a, b = joined[hidden, source], joined[hidden, source+32]
            z = rotated[f, h]
            affine[f, h] += ((a-1j*b)/2)*z + ((a+1j*b)/2)*z.conjugate()
    h_out = cheb.chebval(affine, primitive).imag/STEP

    output = np.zeros_like(layout)
    for distance in range(32):
        rotated = np.roll(h_out, -distance, axis=0)
        for f, h in np.ndindex(64, 8):
            hidden = 8*((f+distance) % 32)+h
            if hidden < 172:
                output[f, h] += down_weights[f % 32, hidden]*rotated[f, h]
    output = output.reshape(512, n_samples)
    for shift in (1, 2, 4):
        output = output+np.roll(output, -shift, axis=0)
    return affine.reshape(2, 256, n_samples)[:, :172], output.reshape(layout.shape)[:, 0, :]


def relative_error(got, want):
    delta = got-want
    return {"aggregate": float(np.linalg.norm(delta)/max(np.linalg.norm(want), 2**-20)),
            "worst_row": float(np.max(np.linalg.norm(delta, axis=1)/np.maximum(np.linalg.norm(want, axis=1), 2**-20))),
            "max_component": float(np.max(np.abs(delta)))}


def build(checkpoint):
    weights, packed_sha = trained_weights(checkpoint)
    source = json.loads(SOURCE.read_bytes())
    att = json.loads(ATTENTION.read_bytes())
    norm_rows = [source["warmup"], *source["pairs"]]
    att_rows = [att["warmup"], *att["pairs"]]
    if ([r["tokens"] for r in norm_rows] != [r["tokens"] for r in att_rows]
            or source["b132_sha256"] != digest(ATTENTION)
            or not np.array_equal(weights["gamma"], source["gamma"])):
        raise ValueError("B132, B170 or checkpoint mismatch")
    fitted, model, skip, residual = (np.array([r[key] for r in norm_rows])
                                     for key in ("fitted_norm", "model_norm", "skip", "fitted_residual"))
    original_residual = skip+np.array([r["real_target"] for r in att_rows])
    w1, w3, w2 = (weights[name] for name in ("w1", "w3", "w2"))
    if not np.allclose(original_residual/np.sqrt(np.mean(original_residual**2, axis=1)[:, None]+source["epsilon"])
                       *weights["gamma"], model, rtol=0, atol=5e-14):
        raise ValueError("unfolded first-layer residual did not reproduce B170")
    gate, up = fitted @ w1.T/GATE_SCALE, fitted @ w3.T
    coefficient, primitive = gate_fit()
    affine = gate + 1j*STEP*up
    actual_ffn = (silu(model @ w1.T)*(model @ w3.T)) @ w2.T
    fitted_ffn = cheb.chebval(affine, primitive).imag/STEP @ w2.T
    layer, fit_layer = original_residual+actual_ffn, residual+fitted_ffn
    slots, packed = slot_oracle(fitted, w1, w3, w2, primitive)
    paired = (fitted_ffn[:, :32]+1j*fitted_ffn[:, 32:]).T
    affine_error = float(np.max(np.abs(slots-affine.T[None, :, :])))
    layout_error = float(np.max(np.abs(packed.reshape(2, 32, len(fit_layer))-paired)))
    report = {"fitted_vs_model_ffn": relative_error(fitted_ffn, actual_ffn),
              "fitted_vs_model_layer": relative_error(fit_layer, layer),
              "max_abs_normalized_gate": float(np.max(np.abs(gate))),
              "max_abs_up": float(np.max(np.abs(up))),
              "affine_slot_replay_error": affine_error, "down_slot_replay_error": layout_error}
    report["passes"] = (affine_error < 1e-12 and layout_error < 1e-11 and report["max_abs_normalized_gate"] <= 1
                        and report["max_abs_up"] <= 8 and all(report[key]["aggregate"] <= .05 and report[key]["worst_row"] <= .15
                        for key in ("fitted_vs_model_ffn", "fitted_vs_model_layer")))
    rows = [{"tokens": r["tokens"], "gate": gate[i].tolist(), "up": up[i].tolist(),
             "fitted_ffn": fitted_ffn[i].tolist(), "model_ffn": actual_ffn[i].tolist(),
             "fitted_layer": fit_layer[i].tolist(), "model_layer": layer[i].tolist()}
            for i, r in enumerate(norm_rows)]
    return {"schema": "mollu/batch-174/paired-layer-weights/v1", "checkpoint_sha256": CHECKPOINT_HASH,
            "weight_blocks_sha256": packed_sha, "b170_sha256": digest(SOURCE), "b132_sha256": digest(ATTENTION),
            "source_sha256": digest(Path(__file__)), "numpy_version": np.__version__, "python_version": platform.python_version(),
            "gate_scale": GATE_SCALE, "complex_step": STEP, "chebyshev": coefficient.tolist(),
            "antiderivative": primitive, "plain_screen": report, "warmup": rows[0], "pairs": rows[1:]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", required=True, type=Path)
    args = parser.parse_args()
    data = build(args.checkpoint)
    print(json.dumps(data, indent=2, allow_nan=False))
    return 0 if data["plain_screen"]["passes"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
