"""Fit and independently replay the bounded B212 shared-denominator screen."""

import argparse
from fractions import Fraction as F
from pathlib import Path
import platform
import warnings

import numpy as np
from numpy.polynomial.chebyshev import chebvander

from experiments.projective_pade_attention import B170
from experiments.replay_attention_successor import key_shape
from experiments.stories_b183_holdout import digest, pack, read, require
from experiments.stories_b193_weighted_depth_five import (
    CHECKPOINT, FILES, GATE, equation_pool, odd_values,
)
from experiments.stories_projection_ingress import BENCH, ROOT, integer_dot, preparation


B193 = BENCH / "batch-193-weighted-depth-five.json"
SOURCES = {
    **FILES, "B170": ROOT / B170, "B193": B193,
    "spec212": ROOT / "research/batches/212-shared-projective-spec.md",
    "spec213": ROOT / "research/batches/213-projective-statistics-spec.md",
    "screen": ROOT / "experiments/shared_projective_attention.py",
    "B193_model": ROOT / "experiments/stories_b193_weighted_depth_five.py",
    "ingress_model": ROOT / "experiments/stories_projection_ingress.py",
}
RECEIPTS = {
    "equal-square": BENCH / "batch-212-shared-projective.json",
    "raw-square": BENCH / "batch-213-projective-raw-square.json",
    "equal-quartic": BENCH / "batch-213-projective-equal-quartic.json",
}
LIMITS = [F(1024)] * 192 + [F(1, 4)]
PRECISION = 1 << 64
MAX_FITS = 6


def floor_q60(value):
    scaled = value * (1 << 60)
    return scaled.numerator // scaled.denominator


def statistic_parameters(profile, radii):
    require(profile in RECEIPTS, "unknown statistic")
    if profile == "raw-square":
        total = sum(r*r for r in radii)
        return [F(r*r, total) for r in radii], 2
    return [F(1, 8)]*8, 4 if profile == "equal-quartic" else 2


def rational_statistic(words, radii, profile):
    x = [F(g, r << 40) for g, r in zip(words, radii, strict=True)]
    require(all(abs(t) <= 1 for t in x), "gap outside admitted head box")
    weights, power = statistic_parameters(profile, radii)
    return sum(weight*t**power for weight, t in zip(weights, x, strict=True))


def rational_equation(row, radii, conditioning, sign, profile):
    s = rational_statistic(row["gap"], radii, profile)
    mean = F(sum(row["u"]) + sum(row["v"]), 16384)
    b = F(float.fromhex(row["target_binary64"])) - mean
    odd = [
        [F(u-v, 8192) * t for t in odd_values(F(g, c))]
        for g, u, v, c in zip(row["gap"], row["u"], row["v"], conditioning, strict=True)
    ]
    values = [sign*t for group in odd for t in group]
    values.extend(sign*s*t for group in odd for t in group[:8])
    values.append(-(sign*b + GATE)*s)
    return values, sign*b + GATE


def verify_dual(rows, radii, conditioning, profile):
    lhs = [F(0)] * len(LIMITS)
    rhs = F(0)
    mass = F(0)
    for row in rows:
        sign = row["sign"]
        weight = F(float.fromhex(row["weight_binary64"]))
        require(sign in (-1, 1) and weight > 0, "inadmissible dual witness")
        values, target = rational_equation(row, radii, conditioning, sign, profile)
        for k, coefficient in enumerate(values):
            lhs[k] += weight * round(PRECISION * coefficient)
        rhs += weight * target
        mass += weight
    require(mass > 0, "empty dual witness")
    # Each exact column differs from its rounded dot by at most mass/2.
    dot_bound = sum(limit * (abs(dot) + mass/2) for limit, dot in zip(LIMITS, lhs, strict=True))/PRECISION
    lower = (-rhs - dot_bound) / mass
    return {
        "dual_rows": len(rows),
        "numerator_slack_lower_floor_q60": floor_q60(lower),
        "projection_error_lower_floor_q60": floor_q60(GATE + lower/F(5, 4)) if lower > 0 else None,
        "rejected": lower > 0,
    }


def operation_model():
    stock = read(FILES["B168"])
    reference = next(arm for arm in stock["draws"][0] if arm["arm"] == "shared_weighted")
    require(reference["switch_caps"] == [7, 0, 0, 0, 6, 6, 6], "unexpected B168 reference caps")
    for x, s, low, high, cross, mean in ((1, 3, 5, 7, 11, 13), (-2, 5, -3, 11, -13, 7)):
        # Exact integer complex multiplication. The mean's imaginary
        # branch stands for beta times the mean after scale alignment.
        beta = -2
        pair = (high, cross + beta*mean)
        real = x*pair[0] + s*pair[1]
        require(low + mean + real == (1+beta*s)*mean + low + x*high + s*cross,
                "shared complex product")
    drop_relin = key_shape(16384, 7, False)[1] - key_shape(16384, 6, False)[1]
    drop_dot = key_shape(16384, 6, True)[1] - key_shape(16384, 5, True)[1]
    raise_head = key_shape(16384, 1, True)[1] - key_shape(16384, 0, True)[1]
    add_real = key_shape(16384, 0, True)[1] + 8
    return {
        "B168_serialized_bank": reference["key_bank"]["bytes"],
        "B168_diagnostic_cpu_median_ms": 206.968,
        "B168_products_with_dot": 16,
        "B212_real_only_products_with_dot_at_half_panel_capacity": 14,
        "B212_complex_panels_products_with_dot_ideal": 18,
        "B212_depth_after_dot_ideal": 5,
        "B212_extra_Q1_head_rotations": 3,
        "B212_real_only_extra_Q0_conjugations": 1,
        "B212_projective_denominator_square_parallel_with_energy": True,
        "B212_complex_panels_modeled_serial_bank": reference["key_bank"]["bytes"]-drop_relin-3*drop_dot+3*raise_head,
        "B212_real_only_modeled_serial_bank": reference["key_bank"]["bytes"]-drop_relin-3*drop_dot+3*raise_head+add_real,
    }


class PublicPacket:
    def __init__(self, ids, words, u, v, target, radii, conditioning, profile):
        self.ids = np.asarray(ids)
        self.words, self.u, self.v, self.target = words, u, v, target
        weights, power = statistic_parameters(profile, radii)
        x = words/(np.asarray(radii)[:, None]*2**40)
        self.s = np.asarray(list(map(float, weights))) @ x**power
        self.mean = np.sum(u+v, axis=0)/16384
        self.diffs = (u-v)/8192
        self.odd = chebvander(words/np.asarray(conditioning)[:, None], 31)[:, :, 1::2]
        self.rhs = target-self.mean

    def rows(self, coords, signs):
        p, f = coords.T
        groups = self.diffs[:, p, f].T[:, :, None] * self.odd[:, p, :].transpose(1, 0, 2)
        odd = groups.reshape(-1, 128)
        cross = (self.s[p, None, None]*groups[:, :, :8]).reshape(-1, 64)
        target = signs*self.rhs[p, f]+float(GATE)
        return np.column_stack((signs[:, None]*odd, signs[:, None]*cross, -target*self.s[p])), target

    def record(self, p, f):
        return {
            "tokens": list(divmod(int(self.ids[p]), 512)), "feature": int(f),
            "gap": self.words[:, p].tolist(), "u": self.u[:, p, f].tolist(),
            "v": self.v[:, p, f].tolist(), "target_binary64": float(self.target[p, f]).hex(),
        }

    def errors(self, coefficients):
        a, b, beta = coefficients[:128].reshape(8, 16), coefficients[128:192].reshape(8, 8), coefficients[-1]
        basis = np.einsum("hpi,hi->hp", self.odd, a)
        basis += np.einsum("hpi,hi->hp", self.odd[:, :, :8], b)*self.s[None, :]
        model = np.einsum("hp,hpf->pf", basis, self.diffs)/(1+beta*self.s[:, None])
        return np.abs(model-self.rhs)


def public_packets(checkpoint, profile):
    radii, ids, _, target, record, heldout = equation_pool(checkpoint)
    certified = read(B193)
    conditioning = certified["basis_words"]
    require(certified["radii"] == radii and len(ids) == certified["pairs"], "B193 conditioning basis changed")
    _, triples, values, gate, _, _ = preparation(checkpoint)
    _, gaps = integer_dot(np, triples, 20)
    f13 = np.rint(np.ldexp(values, 13)).astype(np.int64)
    i, j = np.divmod(ids, 512)
    a, b = values[:, i], values[:, j]
    model = ((a+b)/2+(gate[:, i, j, None]-.5)*(a-b)).sum(axis=0)
    training = PublicPacket(ids, gaps[:, i, j], f13[:, i], f13[:, j], model, radii, conditioning, profile)
    positions = {tuple(divmod(int(pair), 512)): p for p, pair in enumerate(ids)}
    initial = []
    for k in range(len(target)):
        row = record(k)
        p, f = positions[tuple(row["tokens"])], row["feature"]
        require(row == training.record(p, f), "B193 selected equation changed")
        initial.append((p, f))
    require(len(initial) == certified["tested_feature_equations"], "B193 selected count changed")

    archive, qk = read(FILES["B132"]), read(FILES["B154"])
    values = [archive["warmup"], *archive["pairs"]]
    words = [qk["warmup"], *qk["pairs"]]
    require([r["tokens"] for r in values] == [r["tokens"] for r in words], "B170 input ordering")
    tracked = PublicPacket(
        [512*r["tokens"][0] + r["tokens"][1] for r in values],
        np.asarray([r["new_gap_f40"] for r in words]).T,
        np.asarray([r["u"] for r in values]).transpose(1, 0, 2),
        np.asarray([r["v"] for r in values]).transpose(1, 0, 2),
        np.asarray([r["real_target"] for r in values]),
        radii, conditioning, profile,
    )
    return radii, conditioning, training, PublicPacket(*heldout, radii, conditioning, profile), tracked, initial


def observe_error(packet, errors):
    require(np.isfinite(errors).all(), "nonfinite fit errors")
    p, f = np.unravel_index(errors.argmax(), errors.shape)
    return {
        "pairs": len(packet.ids), "failed_features": int(np.count_nonzero(errors > float(GATE))),
        "peak": float(errors[p, f]), "witness": packet.record(p, f),
    }


def exact_fit_error(record, radii, conditioning, words, profile):
    coeffs = [F(float.fromhex(a)) for a in words]
    values, rhs = rational_equation(record, radii, conditioning, 1, profile)
    d = 1+coeffs[-1]*rational_statistic(record["gap"], radii, profile)
    # In this row the inequality residual is numerator error minus D*gate.
    err = GATE+(sum(a*b for a, b in zip(values, coeffs, strict=True))-rhs)/d
    return abs(err)


def solver_rows(packet, chosen):
    coords = np.asarray(sorted(chosen))
    coords = np.concatenate((coords, coords))
    signs = np.concatenate((np.ones(len(chosen), dtype=int), -np.ones(len(chosen), dtype=int)))
    a, b = packet.rows(coords, signs)
    return coords, signs, np.column_stack((a, -np.ones(len(a)))), b


def generate(checkpoint, profile):
    from scipy.optimize import OptimizeWarning, linprog
    import scipy

    require(digest(checkpoint) == CHECKPOINT, "wrong model checkpoint")
    radii, condition, train, hold, tracked, initial = public_packets(checkpoint, profile)
    result = {
        "schema": "mollu/batch-212/shared-projective/v1", "checkpoint_sha256": CHECKPOINT,
        "source_sha256": {name: digest(path) for name, path in SOURCES.items()},
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "radii": radii, "conditioning": condition, "cost": operation_model(), "statistic": profile,
        "fits": [], "trained_pairs": len(train.ids), "reserved_pairs": len(hold.ids),
    }
    chosen = set(initial)
    objective = np.asarray([0.0]*len(LIMITS) + [1.0])
    bounds = [(-float(limit), float(limit)) for limit in LIMITS] + [(None, None)]
    options = {"primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9,
               "threads": 1, "time_limit": 90.0}
    for _ in range(MAX_FITS):
        coords, signs, a, b = solver_rows(train, chosen)
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message=r"Unrecognized options detected: .*threads", category=OptimizeWarning)
            lp = linprog(objective, A_ub=a, b_ub=b, bounds=bounds, method="highs-ds", options=options)
        fit = {"equations": len(chosen), "status": int(lp.status), "message": lp.message}
        result["fits"].append(fit)
        if not lp.success:
            result["decision"] = "solver_unavailable"
            return result
        fit["numerator_slack"] = float(lp.fun)
        if lp.fun > 0:
            rows = [train.record(*coords[k]) | {"sign": int(signs[k]), "weight_binary64": float(w).hex()}
                    for k, w in enumerate(-lp.ineqlin.marginals) if w > 0]
            result["dual_support"] = rows
            result["certificate"] = verify_dual(rows, radii, condition, profile)
            result["decision"] = "rejected_at_fixed_cap" if result["certificate"]["rejected"] else "dual_inconclusive"
            return result
        errors = train.errors(lp.x[:-1])
        fit["numeric_training_peak"] = float(errors.max())
        bad = np.argwhere(errors > float(GATE))
        rank = sorted(((-errors[p, f], int(train.ids[p]), int(f), int(p))
                       for p, f in bad if (p, f) not in chosen))
        if not rank:
            break
        chosen.update((p, f) for _, _, f, p in rank[:256])

    result["coefficients_binary64"] = coefficients = [float(a).hex() for a in lp.x[:-1]]
    result["scans"] = {
        name: observe_error(packet, packet.errors(lp.x[:-1]))
        for name, packet in (("training", train), ("heldout", hold), ("tracked", tracked))
    }
    result["exact_observed_errors"] = {
        name: str(exact_fit_error(summary["witness"], radii, condition, coefficients, profile))
        for name, summary in result["scans"].items()
    }
    rms = read(ROOT / B170)
    energies = []
    for p, row in enumerate([rms["warmup"], *rms["pairs"]]):
        require(list(divmod(int(tracked.ids[p]), 512)) == row["tokens"], "wrong residual token order")
        d = 1+F(float.fromhex(coefficients[-1]))*rational_statistic([int(g) for g in tracked.words[:, p]], radii, profile)
        # On the admitted projection contract the RMS energy is bracketed
        # independently of the quantized fitting coefficients.
        values = [F(float(t))+F(float(s)) for t, s in zip(tracked.target[p], row["skip"], strict=True)]
        lo = sum(max(0, abs(x)-GATE)**2 for x in values)/64+F(rms["epsilon"])
        hi = sum((abs(x)+GATE)**2 for x in values)/64+F(rms["epsilon"])
        energies.append([str(d*d*lo), str(d*d*hi)])
    interval = [min(F(e[0]) for e in energies), max(F(e[1]) for e in energies)]
    result["tracked_RMS_conditional_interval"] = list(map(str, interval))
    rms_pass = F(rms["domain"][0]) <= interval[0] <= interval[1] <= F(rms["domain"][1])
    result["decision"] = ("clear_fit_candidate" if rms_pass and all(not s["failed_features"] for s in result["scans"].values())
                          else "observed_fit_not_admitted")
    return result


def bind_certificate_model(saved, checkpoint):
    require(digest(checkpoint) == CHECKPOINT, "wrong replay checkpoint")
    radii, condition, train, heldout, tracked, _ = public_packets(checkpoint, saved["statistic"])
    require(radii == saved["radii"] and condition == saved["conditioning"], "public coordinates disagreed")

    def bind(rows, packet):
        positions = {int(pair): p for p, pair in enumerate(packet.ids)}
        for row in rows:
            i, j = row["tokens"]
            expected = packet.record(positions[512*i+j], row["feature"])
            require(all(row[key] == value for key, value in expected.items()), "certificate row disagrees with public model")

    if "dual_support" in saved:
        bind(saved["dual_support"], train)
    if "scans" in saved:
        groups = {"training": train, "heldout": heldout, "tracked": tracked}
        for name, scan in saved["scans"].items():
            bind([scan["witness"]], groups[name])


def verify(receipt, checkpoint=None):
    saved = read(receipt)
    require(saved["source_sha256"] == {name: digest(path) for name, path in SOURCES.items()}, "source hash mismatch")
    require(saved["cost"] == operation_model(), "arithmetic or bank model changed")
    if "dual_support" in saved:
        check = verify_dual(saved["dual_support"], saved["radii"], saved["conditioning"], saved["statistic"])
        require(check == saved["certificate"], "bounded dual certificate changed")
        require(saved["decision"] == ("rejected_at_fixed_cap" if check["rejected"] else "dual_inconclusive"),
                "dual decision changed")
    elif "scans" in saved:
        for name, scan in saved["scans"].items():
            err = exact_fit_error(scan["witness"], saved["radii"], saved["conditioning"],
                                  saved["coefficients_binary64"], saved["statistic"])
            require(str(err) == saved["exact_observed_errors"][name], "fit witness changed")
    if checkpoint is not None:
        bind_certificate_model(saved, checkpoint)
    print(f"{receipt.name} replay {saved['decision']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--checkpoint", type=Path)
    mode.add_argument("--verify", action="store_true")
    parser.add_argument("--statistic", choices=RECEIPTS)
    parser.add_argument("--check-model", type=Path)
    args = parser.parse_args()
    if args.verify:
        paths = [RECEIPTS[args.statistic]] if args.statistic else RECEIPTS.values()
        for path in paths:
            verify(path, args.check_model)
    else:
        print(pack(generate(args.checkpoint, args.statistic or "equal-square")), end="")


if __name__ == "__main__":
    main()
