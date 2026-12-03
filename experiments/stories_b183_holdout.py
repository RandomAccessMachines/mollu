"""Build the preregistered B183 checkpoint cohorts and ideal first-block references."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import platform

import numpy as np
from numpy.polynomial import chebyshev as cheb

from experiments.capture_stories_ffn import CHECKPOINT_HASH, pinned
from experiments.stories_attention_successor import CENTER, HIGH, LOW, RADIUS, energy, guard_energies
from experiments.stories_first_layer_fit import layer_zero, silu
from experiments.stories_pair_layer import relative_error, trained_weights
from experiments.stories_projection_ingress import BENCH, integer_dot, preparation

ROSTER = BENCH / "batch-174-independent-finite.json"
PINNED_ROSTER = "0956d8aed558b0c1c0775b0165724c5a3f7fa18d5b13ffb6754b2dc19b48e960"
FILES = {
    "B089": BENCH / "batch-089-two-token-lut.json",
    "B132": BENCH / "batch-132-terminal-packed-attention-fixture.json",
    "B154": BENCH / "batch-154-projection-fixture.json",
    "B170": BENCH / "batch-170-residual-rms-fixture.json",
    "B174": BENCH / "batch-174-paired-first-layer-fixture.json",
    "B174_holdout": ROSTER,
}
COHORTS = ("holdout_a", "holdout_b", "edges")
VOCAB = 512
EXACT = 1 << 40


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(valid, what):
    if not valid:
        raise ValueError(what)


def pair_id(pair):
    previous, current = pair
    require(0 <= previous < VOCAB and 0 <= current < VOCAB, "vocabulary index")
    return previous * VOCAB + current


def pack(body):
    return json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"


def compare(a, b, route="root"):
    """Keep integer and structural comparisons exact; allow binary64 regeneration error."""
    require(type(a) is type(b), f"type mismatch at {route}")
    if isinstance(a, dict):
        require(a.keys() == b.keys(), f"field mismatch at {route}")
        for name in a:
            compare(a[name], b[name], f"{route}.{name}")
    elif isinstance(a, list):
        require(len(a) == len(b), f"length mismatch at {route}")
        for i, (x, y) in enumerate(zip(a, b, strict=True)):
            compare(x, y, f"{route}[{i}]")
    elif isinstance(a, float):
        require(np.isfinite(a) and np.isfinite(b) and abs(a-b) <= 2e-11, f"numeric mismatch at {route}")
    else:
        require(a == b, f"exact mismatch at {route}")


def build(checkpoint):
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, "Stories260K checkpoint")
    archive, inp132, inp154, rms, layer, old_holdout = (read(path) for path in FILES.values())
    bindings = {name: digest(path) for name, path in FILES.items()}
    require(bindings["B174_holdout"] == PINNED_ROSTER and old_holdout["distinct_heldout_seed"] == 174
            and old_holdout["checkpoint_sha256"] == CHECKPOINT_HASH, "changed seed-174 public holdout")
    require(old_holdout["b170_fixture_sha256"] == bindings["B170"]
            and layer["b170_sha256"] == bindings["B170"] and layer["b132_sha256"] == bindings["B132"]
            and inp154["b132_sha256"] == bindings["B132"] and inp154["b089_sha256"] == bindings["B089"],
            "detached archived reference")
    holdout = [pair_id(row["tokens"]) for row in old_holdout["heldout"]]
    warm = pair_id(inp132["warmup"]["tokens"])
    original = {pair_id(row["tokens"]) for row in inp132["pairs"]} | {warm}
    require(len(holdout) == len(set(holdout)) == 64 and not set(holdout) & original, "non-disjoint holdout")
    excluded = original | set(holdout)
    candidates = np.array(sorted(set(range(VOCAB * VOCAB)) - excluded))
    _, triples, values, gains, old_words, _ = preparation(checkpoint)
    (query, previous, current), words = integer_dot(np, triples, 20)
    value_words = np.rint(np.ldexp(values, 13)).astype(np.int64)
    pool = {i * VOCAB + 340 for i in range(VOCAB)}
    pool.update((183 + 104729 * k) % (VOCAB ** 2) for k in range(VOCAB))
    for integers in words:
        unseen = integers.ravel()[candidates]
        for sign in (-1, 1):
            sort = np.lexsort((candidates, -sign * unseen))
            pool.update(map(int, candidates[sort[:16]]))
    pool -= excluded

    p = sorted(pool | set(holdout) | {warm})
    refs = {pid: i for i, pid in enumerate(p)}
    i, j = np.divmod(np.array(p), VOCAB)
    head = archive["selected_ckks"]
    radii = np.asarray(head["radii"], dtype=np.int64)
    actual_words = words[:, i, j]
    arguments = actual_words / (EXACT * radii[:, None])
    alphas = np.stack([cheb.chebval(x, c) for x, c in zip(arguments, head["coefficients"], strict=True)])
    means = (values[:, i, :] + values[:, j, :]) / 2
    true_projection = (means + (gains[:, i, j, None] - 0.5) * (values[:, i, :] - values[:, j, :])).sum(axis=0)
    u, v = value_words[:, i, :] / 2**13, value_words[:, j, :] / 2**13
    by_head = (u+v)/2 + alphas[..., None] * (u-v)
    fit_projection = by_head.sum(axis=0)
    projection_error = np.max(np.abs(fit_projection-true_projection), axis=1)
    weights, weight_hash = trained_weights(checkpoint)
    gamma = weights["gamma"]
    require(weight_hash == layer["weight_blocks_sha256"] and np.array_equal(gamma, rms["gamma"]), "checkpoint weights")
    skips = layer_zero(raw)[0][j]
    fitted_e = np.stack(list(guard_energies(by_head, skips)), axis=1)
    fitted_inv = cheb.chebval((fitted_e-CENTER)/RADIUS, rms["chebyshev"])
    fit_residual, true_residual = skips+fit_projection, skips+true_projection
    fit_norm, model_norm = fit_residual * fitted_inv[:, :1] * gamma, true_residual/np.sqrt(energy(true_residual))[:, None] * gamma
    norm_error = np.max(np.abs(fit_norm-model_norm), axis=1)
    w1, w3, w2 = (weights[name] for name in ("w1", "w3", "w2"))
    require(layer["gate_scale"] == 5.5 and layer["complex_step"] == 1/64 and rms["domain"] == [LOW, HIGH],
            "changed first layer approximation profile")
    gate = fit_norm @ w1.T
    up = fit_norm @ w3.T
    gate_abs, up_abs = np.max(np.abs(gate), axis=1), np.max(np.abs(up), axis=1)
    x = gate/layer["gate_scale"] + 1j*layer["complex_step"]*up
    fit_ffn = (cheb.chebval(x, layer["antiderivative"]).imag / layer["complex_step"]) @ w2.T
    model_ffn = (silu(model_norm @ w1.T) * (model_norm @ w3.T)) @ w2.T
    fit_layer, model_layer = fit_residual+fit_ffn, true_residual+model_ffn

    def row_error(a, b):
        return np.linalg.norm(a-b, axis=1) / np.maximum(np.linalg.norm(b, axis=1), 2**-20)

    cases = (
        ("head_domain", np.all(np.abs(actual_words) <= radii[:, None]*EXACT, axis=0)),
        ("rms_domain", (fitted_e.min(axis=1) > LOW) & (fitted_e.max(axis=1) < HIGH)),
        ("gate_domain", gate_abs <= 5.5),
        ("up_domain", up_abs <= 8),
        ("projection", projection_error <= 5e-4),
        ("normalized_model", norm_error <= 2e-3),
        ("ffn_relative", row_error(fit_ffn, model_ffn) <= .15),
        ("layer_relative", row_error(fit_layer, model_layer) <= .15),
    )

    def rejected(pid):
        return next((name for name, passes in cases if not passes[refs[pid]]), None)

    require(all(all(np.isfinite(x).all() for x in items) for items in (
        (true_projection, fit_projection, model_norm, fit_norm), (fitted_e, fitted_inv, gate, up),
        (fit_ffn, model_ffn, fit_layer, model_layer))), "nonfinite fixture reference")
    preflight = {tuple(divmod(pid, VOCAB)): g for pid in holdout if (g := rejected(pid))}
    require(not preflight, f"seed-174 public infeasibility {preflight}")
    misses = Counter(rejected(pid) or "admitted" for pid in pool)
    pool_exclusions = [
        {"tokens": list(divmod(pid, VOCAB)), "first_failed_gate": reason, "max_gate": float(gate_abs[refs[pid]])}
        for pid in sorted(pool) if (reason := rejected(pid))
    ]
    available = {pid for pid in pool if not rejected(pid)}
    edges = []

    def select(category, rank):
        require(bool(available), f"missing boundary cohort category {category}")
        best = min(available, key=lambda pid: (rank(refs[pid]), pid))
        available.remove(best)
        edges.append((best, category))

    for h in range(8):
        for sign, name in ((-1, "negative"), (1, "positive")):
            select(f"head{h}_{name}", lambda r: -sign * int(actual_words[h, r]))
    for name, score, direction in (
        ("rms_low", fitted_e.min(axis=1), 1), ("rms_high", fitted_e.max(axis=1), -1),
        ("gate_high", gate_abs, -1), ("up_high", up_abs, -1),
    ):
        for _ in range(4):
            select(name, lambda r: round(direction * float(score[r]), 12))

    def record(pid):
        r = refs[pid]
        a, b = divmod(pid, VOCAB)
        tokens = [a, b]
        return {
            "ingress": {"tokens": tokens, "query_f20": query[:, b, :].tolist(),
                        "previous_key_f20": previous[:, a, :].tolist(), "current_key_f20": current[:, b, :].tolist(),
                        "new_gap_f40": actual_words[:, r].tolist()},
            "terminal": {"tokens": tokens, "u": value_words[:, a, :].tolist(),
                         "v": value_words[:, b, :].tolist(), "real_target": true_projection[r].tolist(),
                         "gap_words": old_words[:, a, b].tolist()},
            "norm": {"tokens": tokens, "skip": skips[r].tolist(), "model_norm": model_norm[r].tolist(),
                     "fitted_paired_energies": fitted_e[r].tolist(), "fitted_paired_inverses": fitted_inv[r].tolist(),
                     "fitted_norm": fit_norm[r].tolist(), "fitted_residual": fit_residual[r].tolist()},
            "layer": {"tokens": tokens, "gate": (gate[r]/layer["gate_scale"]).tolist(), "up": up[r].tolist(),
                      "fitted_ffn": fit_ffn[r].tolist(), "model_ffn": model_ffn[r].tolist(),
                      "fitted_layer": fit_layer[r].tolist(), "model_layer": model_layer[r].tolist()},
            "clear": {"projection_error": float(projection_error[r]), "model_norm_component_error": float(norm_error[r]),
                      "max_gate": float(gate_abs[r]), "max_up": float(up_abs[r]),
                      "min_guard_energy": float(np.min(fitted_e[r])), "max_guard_energy": float(np.max(fitted_e[r]))},
        }

    anchor = record(warm)
    for name, archived in (("ingress", inp154), ("terminal", inp132), ("norm", rms), ("layer", layer)):
        for k, value in anchor[name].items():
            compare(value, archived["warmup"][k], f"warmup.{name}.{k}")
    cohorts = []
    for name, population in zip(COHORTS, ([(i, "seed174") for i in holdout[:32]],
                                         [(i, "seed174") for i in holdout[32:]],
                                         edges), strict=True):
        idx = [refs[pid] for pid, _ in population]
        ffn, final = relative_error(fit_ffn[idx], model_ffn[idx]), relative_error(fit_layer[idx], model_layer[idx])
        require(max(ffn["aggregate"], final["aggregate"]) <= .05, f"clear aggregate gate {name}")
        cohorts.append({"name": name, "fitted_vs_model_ffn": ffn, "fitted_vs_model_layer": final,
                        "rows": [{"selection": why, **record(pid)} for pid, why in population]})
    return {"schema": "mollu/batch-183/first-block-holdout-fixture/v1", "checkpoint_sha256": CHECKPOINT_HASH,
            "weight_blocks_sha256": weight_hash, "pinned_sha256": bindings, "generator_sha256": digest(Path(__file__)),
            "numpy_version": np.__version__, "python_version": platform.python_version(),
            "selection": {"seed174_pairs": len(holdout), "edge_pool": len(pool), "gates": misses, "exclusions": pool_exclusions},
            "cohorts": cohorts}


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--checkpoint", type=Path, required=True)
    arg.add_argument("--verify", type=Path, help="Regenerate and check a pinned fixture")
    opts = arg.parse_args()
    data = build(opts.checkpoint)
    if opts.verify:
        compare(data, read(opts.verify))
        print("B183 clear fixture regenerated with exact integers and binary64 tolerance 2e-11")
    else:
        print(pack(data), end="")


if __name__ == "__main__":
    main()
