"""Score frozen floating and exact integer candidates on the captured Stories260K FFN."""

import argparse
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import platform

import numpy as np

from experiments import capture_stories_ffn as capture


FAMILIES = (
    ("shared-quadratic-even", (0, 2), False),
    ("shared-quadratic-free", (0, 1, 2), False),
    ("channel-quadratic-even", (0, 2), True),
    ("channel-quadratic-free", (0, 1, 2), True),
    ("shared-quartic-even", (0, 2, 4), False),
)
SCALES = ((8, 16, 32, 64, 128), (16, 32, 64, 128, 256, 512), (16, 64, 256, 1024, 4096))
AGGREGATE_LIMIT, ROW_LIMIT = 0.05, 0.15
PREVIOUS_PLAINTEXT_MODULUS = 147457


def read_tensor(root, record, filename, size):
    if record["file"] != filename or record["dtype"] != "<f4":
        raise ValueError("unexpected tensor representation")
    raw = capture.pinned((root / filename).read_bytes(), record["sha256"], filename)
    tensor = np.frombuffer(raw, dtype="<f4")
    if tensor.size != size or not np.isfinite(tensor).all():
        raise ValueError(f"invalid size or nonfinite value in {filename}")
    return tensor.astype(np.float64)


def read_capture(path, prompts_path=capture.PROMPTS, prompts_hash=capture.PROMPTS_HASH):
    raw = path.read_bytes()
    manifest = json.loads(raw)
    model = manifest["model"]
    if (
        manifest["schema"] != "mollu/batch-050/stories260k-ffn-capture/v1"
        or manifest["layer"] != 0
        or manifest["teacher_forced"] is not True
        or tuple(manifest["checkpoint_header"]) != capture.CONFIG
        or manifest["positions_per_prompt"] != capture.POSITIONS
        or manifest["prompt_file_sha256"] != prompts_hash
        or manifest["source"]["revision"] != capture.SOURCE_REV
        or manifest["source"]["sha256"] != capture.SOURCE_HASH
        or model["revision"] != capture.MODEL_REV
        or model["checkpoint_sha256"] != capture.CHECKPOINT_HASH
        or model["tokenizer_sha256"] != capture.TOKENIZER_HASH
        or manifest["fields"] != capture.FIELDS
        or manifest["trace"]["shape"] != [len(capture.SPLITS), capture.POSITIONS, capture.TRACE_WIDTH]
    ):
        raise ValueError("incompatible capture manifest")
    for observed, expected in zip(
            manifest["prompts"], capture.load_prompts(prompts_path, prompts_hash), strict=True):
        if any(observed[key] != expected[key] for key in ("id", "split")):
            raise ValueError("incompatible prompt split")
    rows = len(capture.SPLITS) * capture.POSITIONS
    trace = read_tensor(path.parent, manifest["trace"], "stories260k-ffn-trace.f32le",
                        rows * capture.TRACE_WIDTH).reshape(rows, capture.TRACE_WIDTH)
    tensors = {name: trace[:, spec["offset"]:spec["offset"] + spec["width"]]
               for name, spec in capture.FIELDS.items()}
    dim, hidden = capture.CONFIG[:2]
    weight_shapes = {"gamma": (dim,), "w1": (hidden, dim), "w3": (hidden, dim), "w2": (dim, hidden)}
    weights = read_tensor(path.parent, manifest["weights"], "stories260k-ffn-weights.f32le",
                          dim + 3 * dim * hidden)
    offset, matrices = 0, {}
    for name, shape in weight_shapes.items():
        if manifest["weights"]["fields"][name] != {"offset": offset, "shape": list(shape)}:
            raise ValueError(f"incorrect serialized layout for {name}")
        end = offset + np.prod(shape)
        matrices[name] = weights[offset:end].reshape(shape)
        offset = end
    return manifest, sha256(raw).hexdigest(), tensors, matrices


def reference(tensors, weights):
    g = tensors["x"] @ weights["w1"].T
    u = tensors["x"] @ weights["w3"].T
    h = (u * g) / (1 + np.exp(-g))
    y = h @ weights["w2"].T
    residuals = {name: float(np.max(np.abs(value - tensors[name])))
                 for name, value in (("g", g), ("u", u), ("h", h), ("y", y))}
    # The source receipt independently replays scalar FP32 projection order.
    # Here the FP64 reference is allowed to differ by that source rounding.
    if not np.isfinite(list(residuals.values())).all() or max(residuals.values()) > 2e-5:
        raise ValueError(f"independent FP64 reference disagrees with captured stages: {residuals}")
    return g, u, h, y, residuals


def errors(actual, expected):
    if actual.shape != expected.shape or not np.isfinite(actual).all():
        raise ValueError("invalid candidate output")
    residual = actual - expected
    row_errors = np.linalg.norm(residual, axis=1) / np.maximum(
        np.linalg.norm(expected, axis=1), 2**-20)
    aggregate = float(np.linalg.norm(residual) / np.linalg.norm(expected))
    worst_row = int(np.argmax(row_errors))
    maximum = float(row_errors[worst_row])
    if not math.isfinite(aggregate) or not math.isfinite(maximum):
        raise ValueError("nonfinite relative error")
    return {"aggregate": aggregate, "worst_row": maximum, "worst_row_index": worst_row,
            "passes": aggregate <= AGGREGATE_LIMIT and maximum <= ROW_LIMIT}


def fit(powers, by_channel, g, u, h, y, down):
    even = 1 not in powers
    odd = u * (g / 2) if even else 0
    features = np.column_stack([((u * g**k) @ down.T).ravel() for k in powers])
    target = y - odd @ down.T if even else y
    shared = np.linalg.lstsq(features, target.ravel(), rcond=None)[0]
    fitted = np.broadcast_to(shared, (g.shape[1], len(powers))).copy()
    if by_channel:
        product_target = h - odd
        for j in range(g.shape[1]):
            design = np.column_stack([u[:, j] * g[:, j]**k for k in powers])
            gram = design.T @ design
            ridge = 1e-4 * np.trace(gram) / len(powers)
            fitted[j] = np.linalg.solve(
                gram + ridge * np.eye(len(powers)), design.T @ product_target[:, j] + ridge * shared)
    coefficients = np.zeros((g.shape[1], powers[-1] + 1))
    coefficients[:, powers] = fitted
    if even:
        coefficients[:, 1] = 0.5
    return coefficients


def gate_product(g, u, coefficients):
    polynomial = coefficients[:, -1]
    for coefficient in coefficients[:, -2::-1].T:
        polynomial = polynomial * g + coefficient
    return polynomial * u


def rounded(values, scale):
    scaled = np.rint(values * scale)
    if not np.isfinite(scaled).all() or np.max(np.abs(scaled)) >= 2**53:
        raise ValueError("rounded coefficient is outside the binary64 exact integer range")
    return scaled.astype(np.int64)


def projection(x, weight):
    bound = int(np.max(np.abs(x))) * int(np.max(np.abs(weight))) * x.shape[1]
    if bound >= 2**53:
        raise ValueError("grid projection could round integer terms in binary64")
    return x.astype(np.float64) @ weight.T.astype(np.float64)


def prepare_grid(x, weights):
    xs, ws, gu = {}, {}, {}
    for sw in SCALES[1]:
        ws[sw] = tuple(rounded(weights[name], sw) for name in ("w1", "w3", "w2"))
    for sx in SCALES[0]:
        xs[sx] = rounded(x, sx)
        for sw, (w1, w3, _) in ws.items():
            gu[sx, sw] = projection(xs[sx], w1) / (sx * sw), projection(xs[sx], w3) / (sx * sw)
    return xs, ws, gu


def choose_grid(coefficients, grid, y):
    _, ws, gu = grid
    degree = coefficients.shape[1] - 1
    quantized = {f: rounded(coefficients, f) for f in SCALES[2]}
    best, smallest_pass, passing = None, None, 0
    for sx, sw, f in itertools.product(*SCALES):
        g, u = gu[sx, sw]
        actual = gate_product(g, u, quantized[f] / f) @ (ws[sw][2].T / sw)
        score = errors(actual, y)
        denom = f * (sx * sw)**(degree + 1) * sw
        record = (sx, sw, f, denom, score)
        accuracy = (score["worst_row"], score["aggregate"])
        if score["passes"]:
            rank = (denom, *accuracy, sx, sw, f)
            if smallest_pass is None or rank < smallest_pass[0]:
                smallest_pass = rank, record
            passing += 1
        normalized = max(score["worst_row"] / ROW_LIMIT, score["aggregate"] / AGGREGATE_LIMIT)
        rank = (normalized, *accuracy, sx, sw, f)
        if best is None or rank < best[0]:
            best = rank, record
    return (smallest_pass or best)[1], passing


def exact_result(x, weights, coefficients, sx, sw, f):
    w1, w3, w2 = (w.astype(object) for w in weights)
    x = x.astype(object)
    g, u = x @ w1.T, x @ w3.T
    numerator = rounded(coefficients, f).astype(object)
    polynomial = numerator[:, -1]
    denominator_power = 1
    for coefficient in numerator[:, -2::-1].T:
        denominator_power *= sx * sw
        polynomial = polynomial * g + coefficient * denominator_power
    return (u * polynomial) @ w2.T


def range_receipt(full, ncal):
    low, high = np.min(full, axis=0), np.max(full, axis=0)
    cal = full[:ncal]
    center = (np.min(cal, axis=0) + np.max(cal, axis=0)) // 2
    widths = high - low + 1
    coordinate = int(np.argmax(widths))
    minimum = widths[coordinate]
    radius = np.max(np.abs(full - center))
    return {
        "min_unshifted": np.min(low), "max_unshifted": np.max(high),
        "min_any_center_modulus": minimum, "min_any_center_bits": minimum.bit_length(),
        "calibration_center_modulus": 2 * radius + 1,
        "fits_previous_t_at_any_center": minimum <= PREVIOUS_PLAINTEXT_MODULUS,
        "centers": center.tolist(),
        "span_witness": {
            "coordinate": coordinate,
            "min_row": int(np.argmin(full[:, coordinate])),
            "max_row": int(np.argmax(full[:, coordinate])),
            "min_numerator": low[coordinate], "max_numerator": high[coordinate],
        },
        "exact_numerators_sha256": sha256(json.dumps(full.tolist(), separators=(",", ":")).encode()).hexdigest(),
    }


def screen(path):
    manifest, manifest_hash, tensors, weights = read_capture(path)
    g, u, h, y, capture_residuals = reference(tensors, weights)
    ncal = capture.SPLITS.count("calibration") * capture.POSITIONS
    splits = {"calibration": slice(None, ncal), "held_out": slice(ncal, None)}
    train, valid = splits.values()
    grid = prepare_grid(tensors["x"][train], weights)
    result = []
    for name, powers, by_channel in FAMILIES:
        coefficients = fit(powers, by_channel, g[train], u[train], h[train], y[train], weights["w2"])
        approximate_product = gate_product(g, u, coefficients)
        float_output = approximate_product @ weights["w2"].T
        (sx, sw, f, denom, score), passing = choose_grid(coefficients, grid, y[train])
        integer_x = rounded(tensors["x"], sx)
        integer_weights = grid[1][sw]
        numerators = exact_result(integer_x, integer_weights, coefficients, sx, sw, f)
        exact_normalized = numerators.astype(np.float64) / float(denom)
        gg = projection(integer_x, integer_weights[0]) / (sx * sw)
        uu = projection(integer_x, integer_weights[1]) / (sx * sw)
        grid_product = gate_product(gg, uu, rounded(coefficients, f) / f)
        grid_output = grid_product @ (integer_weights[2].T / sw)
        discrepancy = float(np.max(np.abs(exact_normalized - grid_output)))
        if discrepancy > 1e-10:
            raise ValueError(f"grid score disagrees with the exact candidate for {name}")
        if errors(exact_normalized[train], y[train])["passes"] != score["passes"]:
            raise ValueError(f"grid and exact calibration gates disagree for {name}")
        floating, quantized = {}, {}
        for label, sl in splits.items():
            floating[label] = {"output": errors(float_output[sl], y[sl]),
                               "gate_product": errors(approximate_product[sl], h[sl])}
            quantized[label] = {"output": errors(exact_normalized[sl], y[sl]),
                                "gate_product": errors(grid_product[sl], h[sl])}
        first_failure = next((label for label in splits if not quantized[label]["output"]["passes"]), None)
        result.append({
            "family": name, "degree": powers[-1], "float": floating, "quantized": quantized,
            "earliest_quantized_fidelity_failure": first_failure,
            "grid_cells_passing_calibration": passing,
            "input_scale": sx, "weight_scale": sw, "coefficient_scale": f, "denominator": denom,
            "quantized_coefficients": rounded(coefficients, f).tolist(),
            "grid_exact_max_absolute_difference": discrepancy,
            "range": range_receipt(numerators, ncal),
        })
    training_features = {row.tobytes() for row in tensors["x"][train]}
    validation_features = {row.tobytes() for row in tensors["x"][valid]}
    return {
        "schema": "mollu/batch-050/stories260k-ffn-screen/v1",
        "capture_manifest_sha256": manifest_hash, "capture": manifest,
        "environment": {"python": platform.python_version(), "numpy": np.__version__,
                        "platform": platform.platform()},
        "calibration_rows": ncal, "held_out_rows": y.shape[0] - ncal,
        "unique_calibration_inputs": len(training_features),
        "unique_held_out_inputs": len(validation_features),
        "distinct_inputs_shared_across_splits": len(training_features & validation_features),
        "independent_fp64_source_max_absolute_residuals": capture_residuals,
        "captured_gate_extrema": [float(np.min(g)), float(np.max(g))],
        "largest_absolute_fp64_output": float(np.max(np.abs(y))),
        "accuracy_contract": {"aggregate_limit": AGGREGATE_LIMIT, "worst_row_limit": ROW_LIMIT},
        "previous_plaintext_modulus": PREVIOUS_PLAINTEXT_MODULUS,
        "candidates": result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--check", type=Path, help="compare a replay against a recorded screen")
    args = parser.parse_args()
    result = screen(args.manifest)
    if args.check:
        expected = json.loads(args.check.read_text())
        check_replay(result, expected)
    print(json.dumps(result, indent=2, allow_nan=False))


def check_replay(result, expected):
    # Compare the frozen tensor bytes and results across runtime environments.
    skip = {"environment", "capture", "capture_manifest_sha256"}
    check_value({key: value for key, value in result.items() if key not in skip},
                {key: value for key, value in expected.items() if key not in skip}, "screen")
    manifests = []
    for receipt in (result, expected):
        manifest = dict(receipt["capture"])
        manifest.pop("environment")
        # An extractor CLI change is compatible if the instrumented program,
        # checkpoint, prompts and every captured byte are the same.
        manifest["source"] = {name: value for name, value in manifest["source"].items()
                              if name != "extractor_sha256"}
        manifests.append(manifest)
    check_value(*manifests, "capture")


def check_value(result, expected, path):
    if type(result) is not type(expected):
        raise ValueError(f"different result type at {path}")
    if isinstance(result, dict) and result.keys() == expected.keys():
        for key in result:
            check_value(result[key], expected[key], f"{path}.{key}")
        return
    if isinstance(result, list) and len(result) == len(expected):
        for i, (actual, recorded) in enumerate(zip(result, expected, strict=True)):
            check_value(actual, recorded, f"{path}[{i}]")
        return
    if isinstance(result, float):
        # This is a binary64 regression tolerance for the same source
        # tensors. All gate decisions, integers and hashes agree exactly.
        if (math.isfinite(result) and math.isfinite(expected)
                and math.isclose(result, expected, rel_tol=1e-9, abs_tol=1e-10)):
            return
    elif result == expected:
        return
    raise ValueError(f"recorded value differs at {path}")


if __name__ == "__main__":
    main()
