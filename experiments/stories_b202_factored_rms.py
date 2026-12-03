"""Screen a three-rescale inverse root on the actual paired first block."""

import argparse
from fractions import Fraction
from itertools import combinations
from math import prod
from pathlib import Path
import platform
from statistics import median
import warnings

import numpy as np
from numpy.polynomial.chebyshev import chebval, chebvander

from experiments.replay_attention_successor import key_shape
from experiments.stories_b183_holdout import compare, digest, pack, read, require
from experiments.stories_pair_layer import relative_error, trained_weights
from experiments.stories_projection_ingress import BENCH

SOURCE = Path(__file__).resolve()
ARCHIVES = {
    "rms": BENCH / "batch-170-residual-rms-fixture.json",
    "layer": BENCH / "batch-174-paired-first-layer-fixture.json",
    "holdout": BENCH / "batch-183-first-block-holdout-fixture.json",
    "native": BENCH / "batch-177-delayed-first-layer-diagnostic-raw.json",
}
SCHEMA = "mollu/batch-202/factored-rms/v1"
HEADS, DEGREE, REMOVE = 8, 8, 11
GATE, FIT_GATE = Fraction(1, 2000), Fraction(1, 2500)
CENTER, RADIUS = Fraction(9, 64), Fraction(7, 64)


def chart(energy):
    return (energy - float(CENTER)) / float(RADIUS)


def cohorts(archives):
    rms, layer, holdout, native = (archives[k] for k in ("rms", "layer", "holdout", "native"))
    require(native["fixture_sha256"] == digest(ARCHIVES["layer"]) == holdout["pinned_sha256"]["B174"]
            and layer["b170_sha256"] == digest(ARCHIVES["rms"]) == holdout["pinned_sha256"]["B170"]
            and rms["checkpoint_sha256"] == holdout["checkpoint_sha256"] == native["checkpoint_sha256"]
            and layer["weight_blocks_sha256"] == holdout["weight_blocks_sha256"] == native["weight_blocks_sha256"],
            "detached RMS, first layer or holdout fixtures")
    fit = list(zip([rms["warmup"], *rms["pairs"]], [layer["warmup"], *layer["pairs"]], strict=True))
    held = {c["name"]: [(r["norm"], r["layer"]) for r in c["rows"]]
            for c in holdout["cohorts"] if c["name"] in ("holdout_a", "holdout_b")}
    require(len(fit) == 33 and list(held) == ["holdout_a", "holdout_b"] and all(len(rows) == 32 for rows in held.values()),
            "frozen cohorts")
    all_rows = [*fit, *(row for rows in held.values() for row in rows)]
    require(all(a["tokens"] == b["tokens"] for a, b in all_rows)
            and len({tuple(n["tokens"]) for n, _ in all_rows}) == len(all_rows), "row identity")
    return {"fit": fit, **held}


def rms_arrays(rows, coefficients):
    energy = np.array([r["fitted_paired_energies"] for r, _ in rows])
    inverse = np.array([r["fitted_paired_inverses"] for r, _ in rows])
    require(energy.shape == inverse.shape == (len(rows), HEADS)
            and np.isfinite(energy).all() and np.isfinite(inverse).all()
            and (1/32 < energy).all() and (energy < 1/4).all(), "invalid energy domain")
    require(np.max(np.abs(chebval(chart(energy), coefficients) - inverse)) <= 2e-13, "archived inverse does not replay")
    return energy, inverse


def basis(energy):
    x = chart(energy)
    return (x.max(axis=0) + x.min(axis=0))/2, (x.max(axis=0) - x.min(axis=0))/2


def fit_polynomials(energy, inverse):
    """Numerical coefficient search in an affine basis with one common lead."""
    from scipy.optimize import OptimizeWarning, linprog

    center, radius = basis(energy)
    grid = chebvander((chart(energy) - center)/radius, DEGREE)
    cells = HEADS * DEGREE
    mat = np.zeros((*energy.shape, cells + 1))
    for h in range(HEADS):
        mat[:, h, h*DEGREE:(h+1)*DEGREE] = grid[:, h, :DEGREE]
    mat[:, :, cells] = grid[:, :, DEGREE] * radius**DEGREE
    mat = mat.reshape(-1, cells+1)
    target = inverse.ravel()
    constraints = np.column_stack((np.vstack((mat, -mat)), -np.ones(2*len(target))))
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=r"Unrecognized options detected: .*threads", category=OptimizeWarning)
        result = linprog([0]*(cells+1) + [1], A_ub=constraints, b_ub=np.r_[target, -target],
                         bounds=[(None, None)]*(cells+1) + [(0, None)], method="highs-ds",
                         options={"threads": 1, "time_limit": 15.,
                                  "primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9})
    require(result.success and np.isfinite(result.x).all(), f"unavailable coefficient search: {result.message}")
    dual = result.ineqlin.marginals[:len(target)] - result.ineqlin.marginals[len(target):]
    return {"solver": "HiGHS dual simplex, one thread", "objective": result.fun,
            "centers": center.tolist(), "radii": radius.tolist(), "coefficients": result.x[:-1].tolist(),
            "dual_support": [np.flatnonzero(dual[h::HEADS]).tolist() for h in range(HEADS)]}


def loss(fit, energy):
    coefficients, center, radius = (np.array(fit[k]) for k in ("coefficients", "centers", "radii"))
    x = (chart(energy) - center)/radius
    return np.column_stack([
        chebval(x[:, h], np.r_[coefficients[h*DEGREE:(h+1)*DEGREE], coefficients[-1]*radius[h]**DEGREE])
        for h in range(HEADS)
    ])


def exact_value(fit, energy, h):
    """Interpret archived binary64 inputs and each recorded fit parameter as dyadic."""
    center, radius = (Fraction(fit[k][h]) for k in ("centers", "radii"))
    x = ((Fraction(float(energy)) - CENTER)/RADIUS - center)/radius
    terms = [Fraction(1), x]
    for _ in range(2, DEGREE+1):
        terms.append(2*x*terms[-1]-terms[-2])
    coefficients = [Fraction(v) for v in fit["coefficients"]]
    return (sum(a*b for a, b in zip(coefficients[h*DEGREE:(h+1)*DEGREE], terms[:-1], strict=True))
            + coefficients[-1]*radius**DEGREE*terms[-1])


def extrema(energy, h, count):
    values = energy[:, h]
    sites = np.unique(values, return_index=True)[1].tolist()
    targets = (min(values) + (max(values)-min(values))*(1-np.cos(np.pi*np.arange(count)/(count-1)))/2)
    chosen = []
    for target in targets:
        index = min(sites, key=lambda i: (abs(values[i]-target), i))
        sites.remove(index)
        chosen.append(index)
    return sorted(chosen, key=lambda i: values[i])


def divided(energy, inverse, h, ids):
    x = [(Fraction(float(energy[i, h]))-CENTER)/RADIUS for i in ids]
    require(len(set(x)) == len(x), "duplicated interpolation nodes")
    weights = [1/prod(a-b for j, b in enumerate(x) if i != j) for i, a in enumerate(x)]
    return (sum(w*Fraction(float(inverse[i, h])) for i, w in zip(ids, weights, strict=True)),
            sum(abs(w) for w in weights))


def dual_floor(energy, inverse, support=None):
    """Exact degree-eight or common-leading-coordinate lower witnesses."""
    options = []
    singles, common = ([(h, extrema(energy, h, n)) for h in range(HEADS)] for n in (10, 9))
    if support is not None:
        singles += [(h, ids) for h, ids in enumerate(support) if len(ids) == 10]
        common += [(h, ids) for h, ids in enumerate(support) if len(ids) == 9]
    for h, ids in singles:
        total, weight = divided(energy, inverse, h, ids)
        options.append((abs(total)/weight, [[h, ids]]))
    for (h, left), (k, right) in combinations(common, 2):
        if h == k:
            continue
        a, m = divided(energy, inverse, h, left)
        b, n = divided(energy, inverse, k, right)
        options.append((abs(a-b)/(m+n), [[h, left], [k, right]]))
    value, witness = max(options, key=lambda pair: pair[0])
    return {"bound": str(value), "witness": witness, "above_inverse_gate": value > GATE}


def combined_error(a, b):
    delta = a-b
    return float(np.max(np.abs(delta[:, :32] + 1j*delta[:, 32:])))


def trained_cut(rows, inverse, rms, layer, weights):
    residual = np.array([a["fitted_residual"] for a, _ in rows])
    fitted = residual * rms["gamma"] * inverse[:, :1]
    gate = fitted @ weights["w1"].T / layer["gate_scale"]
    up = fitted @ weights["w3"].T
    phase = gate + 1j*layer["complex_step"]*up
    ffn = (chebval(phase, layer["antiderivative"]).imag / layer["complex_step"]) @ weights["w2"].T
    final = residual + ffn
    require(np.isfinite(ffn).all() and np.isfinite(final).all(), "nonfinite trained cut")
    norm_error = combined_error(fitted, np.array([r["fitted_norm"] for r, _ in rows]))
    norm_model = float(np.max(np.abs(fitted - np.array([r["model_norm"] for r, _ in rows]))))
    affine = np.array([r["gate"] for _, r in rows]) + 1j*layer["complex_step"]*np.array([r["up"] for _, r in rows])
    affine_error = float(np.max(np.abs(phase-affine)))
    layer_error = combined_error(final, np.array([r["fitted_layer"] for _, r in rows]))
    ffn_model = relative_error(ffn, np.array([r["model_ffn"] for _, r in rows]))
    layer_model = relative_error(final, np.array([r["model_layer"] for _, r in rows]))
    return {"normalized_max_complex_error": norm_error, "model_norm_max_component_error": norm_model,
            "affine_max_complex_error": affine_error, "layer_max_complex_error": layer_error,
            "ffn_vs_model": ffn_model, "layer_vs_model": layer_model,
            "clear_output_gates_pass": (norm_error <= 5e-4 and norm_model <= 2e-3 and affine_error <= 5e-4 and
                                        layer_error <= 2e-3 and all(r["aggregate"] <= .05 and r["worst_row"] <= .15
                                                                  for r in (ffn_model, layer_model)))}


def cost(native):
    q, p, degree = native["q"], native["p"], 1 << native["log_n"]
    require((degree, p, q[REMOVE]) == (32768, [4503599627763713], 17181442049), "changed B177 basis")
    out = {"removed_prime": q[REMOVE], "P": p, "arms": {}}
    for arm in ("composed", "shared_weighted"):
        runs = [r for r in native["runs"] if r["arm"] == arm]
        ref = runs[0]
        caps = {f"galois_{k}": v for k, v in ref["galois_caps"].items()} | {"relinearization": ref["relin_cap"]}
        shifted = {k: v-int(v >= REMOVE) for k, v in caps.items()}
        def key_bytes(levels):
            return {k: key_shape(degree, v, k != "relinearization")[1] for k, v in levels.items()}
        old, new = key_bytes(caps), key_bytes(shifted)
        require(old == {k["name"]: k["bytes"] for k in ref["key_material"]}, "serialized key geometry")
        bank = sum(old.values())+8*len(ref["galois_caps"])+6
        require(bank == ref["key_bank"]["bytes"], "B177 bank geometry")
        saved = sum(old.values())-sum(new.values())
        old_q = q[:caps["relinearization"]+1]
        new_q = [v for i, v in enumerate(old_q) if i != REMOVE]
        wire = sum(k["bytes"] for k in ref["packet"]["inputs"])
        require(all(k["bytes"] >= (REMOVE+1)*(16*degree+16)+302 for k in ref["packet"]["inputs"]),
                "an input no longer uses the removed prime")
        out["arms"][arm] = {"original_key_bytes": bank, "modeled_key_bytes": bank-saved,
                            "modeled_saving_bytes": saved, "cap_before": caps, "cap_after": shifted,
                            "original_request_bytes": wire, "modeled_request_bytes": wire-6*(16*degree+16),
                            "new_Q": new_q, "new_QP": str(prod(new_q+p)),
                            "original_cpu_ns_marginal_median": median(r["packet"]["online_cpu_ns"] for r in runs)}
    return out


def report(fit, checkpoint, archives):
    model, model_hash = trained_weights(checkpoint)
    rms, layer, native = (archives[k] for k in ("rms", "layer", "native"))
    require(model_hash == layer["weight_blocks_sha256"] and np.array_equal(model["gamma"], rms["gamma"]), "wrong trained weights")
    roster = cohorts(archives)
    results = {}
    for name, rows in roster.items():
        energy, target = rms_arrays(rows, rms["chebyshev"])
        if name == "fit":
            compare([a.tolist() for a in basis(energy)], [fit["centers"], fit["radii"]])
        predicted = loss(fit, energy)
        error = abs(predicted-target)
        i, h = map(int, np.unravel_index(np.argmax(error), error.shape))
        peak = abs(exact_value(fit, energy[i, h], h) - Fraction(float(target[i, h])))
        results[name] = {
            "pairs": len(rows), "energy_range": [float(energy.min()), float(energy.max())],
            "inverse_max_abs_error": float(error[i, h]), "inverse_valid_head_max_abs_error": float(error[:, 0].max()),
            "peak": {"tokens": rows[i][0]["tokens"], "head": h, "energy": float(energy[i, h]),
                     "exact_abs_error": str(peak), "exceeds_gate": peak > GATE},
            "fixed_exact_lower": dual_floor(energy, target, fit["dual_support"] if name == "fit" else None),
            "trained_cut": trained_cut(rows, predicted, rms, layer, model),
        }
        if name == "fit" and peak > FIT_GATE:
            break
    lead = 128*fit["coefficients"][-1]
    require(np.isfinite(lead) and lead != 0, "invalid leading scale for the eight-factor tree")
    kappa = abs(lead)**(1/DEGREE)
    q, scale = native["q"], 2**34
    incoming = scale**2 * float(64*RADIUS) / q[12]
    input_scale = incoming/kappa
    first = input_scale**2/q[10]
    second = first**2/q[9]
    inverse = second**2/q[8]
    clearance = q[12]*q[7]/inverse
    return {
        "schema": SCHEMA, "sources": {k: digest(p) for k, p in ARCHIVES.items()}, "source_sha256": digest(SOURCE),
        "checkpoint_sha256": rms["checkpoint_sha256"], "versions": {"python": platform.python_version(), "numpy": np.__version__},
        "fit": fit, "cohorts": results, "cost": cost(native),
        "modeled_scales": {"leading_coefficient": lead, "retag_factor": kappa, "input": input_scale,
                           "q9": first, "q8": second, "q7": inverse, "gamma_plaintext": clearance},
        "decision": "reject" if any(r["peak"]["exceeds_gate"] for r in results.values())
                    or len(results) != len(roster) or not all(r["trained_cut"]["clear_output_gates_pass"] for r in results.values())
                    else "codec_check_required",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    archives = {k: read(p) for k, p in ARCHIVES.items()}
    if args.verify:
        data = read(args.verify)
        require(digest(args.checkpoint) == data["checkpoint_sha256"], "wrong checkpoint")
        summary = report(data["fit"], args.checkpoint, archives)
        compare({k: v for k, v in data.items() if k != "solver_scipy"}, summary)
        print(pack({"decision": summary["decision"], "first_peak_failure": next(
            (k for k, v in summary["cohorts"].items() if v["peak"]["exceeds_gate"]), None)}), end="")
    else:
        import scipy
        fit, rms = cohorts(archives)["fit"], archives["rms"]
        solved = fit_polynomials(*rms_arrays(fit, rms["chebyshev"]))
        print(pack(report(solved, args.checkpoint, archives) | {"solver_scipy": scipy.__version__}), end="")


if __name__ == "__main__":
    main()
