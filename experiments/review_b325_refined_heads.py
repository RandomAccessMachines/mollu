"""Independently check the frozen head refinements and their transport geometry."""

import argparse
from fractions import Fraction as Q
from hashlib import sha256
import itertools
import json
from math import isqrt
from pathlib import Path

from experiments.review_b324_energy_bands import (
    EPS64, FIT, MODEL, PERTURB, load, owner_factors, physical_rows, quantized, require,
)


ROOT = Path(__file__).resolve().parents[1]
B266_SHA = "eb0df803207a1753c661d9ae40b88377cd7cf8621fa1062e989d981744815507"
ROSTER = tuple((f"gain_plus_{k}", (10, 12), (10 + k, 12), 22 + k) for k in range(1, 5)) + (
    ("joint_selected", (10, 12), (11, 13), 24),
    ("fine_gain_only_selected_differences", (11, 12), (11, 13), 24),
)
HEADS = range(8)
PANELS = {"calibration": range(8), "held": range(8, 32)}
BOX = 1 << 160


def inverse(row):
    square = 64 * BOX**2 / (EPS64 + sum(word * word for word in row) / Q(2**44))
    lower = isqrt(square.numerator // square.denominator)
    return Q(lower, BOX), Q(lower + 1, BOX)


def numerator_band(targets, gain, gammas, bits):
    bounds = []
    for f, gamma in enumerate(gammas):
        ways = [(target[f], budget) for target, budget in zip(targets, (FIT, MODEL), strict=True)]
        limits = [sorted(((target - budget) * 2**bits / (gamma * inv),
                          (target + budget) * 2**bits / (gamma * inv)))
                  for (target, budget), inv in itertools.product(ways, gain)]
        low = max(x[0] for x in limits)
        high = min(x[1] for x in limits)
        bounds.append((-(-low // 1), high // 1))
    return bounds


def product_words(factors, pair, bits):
    gb, db = pair
    return tuple(
        tuple(tuple(round(gs[h] * 2**gb) * round(column[h] * 2**db) * 2**(bits-gb-db)
                    for column in ds) for h in HEADS)
        for gs, ds, _ in factors
    )


def failures(words, bounds, panel):
    return [[r, f] for r in panel
            for f, (word, (lo, hi)) in enumerate(zip(words[r], bounds[r], strict=True))
            if not lo <= word <= hi]


def max_error(words, bits, gamma, inv, targets, panel):
    return max((abs(word * gamma[f] * g / 2**bits - targets[r][f]), r, f)
               for r in panel for f, word in enumerate(words[r]) for g in inv[r])


def check_prices(entry, geometry):
    rights, gain_seeds = (entry[k] for k in ("reissued_right_heads", "reissued_gain_seed_heads"))
    for n in (4096, 8192):
        full = entry["modeled_prices"][str(n)]
        q = geometry[str(n)]["public_interval_divided"]["single"]["q"]
        require(full["moduli_q0_q1"] == q, "price does not use the archived B266 moduli")

        def frames(words):
            return -(-words // n)

        expanded_requests = 2 * frames(8 * 2048) + 1 + frames(rights * 2048) + frames(gain_seeds * 2048)
        compact_requests = frames((8 + rights) * 2048) + frames((8 + gain_seeds) * 32 + 2048)
        require((expanded_requests, compact_requests) ==
                (full["regular_request_frames"], full["compact_optimistic_request_frames"]), "request count differs")
        b0, b1 = (2 * n // 8 * p.bit_length() for p in q)
        for kind, requests in (("regular", expanded_requests), ("compact", compact_requests)):
            require(full[f"{kind}_request_and_two_reply_tight_bytes"] == (requests + 1) * (b0 + b1) + b0,
                    "request and reply geometry differs")


def replay(receipt, geometry):
    rows, model = load()
    factors = tuple(map(owner_factors, rows))
    gamma, targets, transport = physical_rows(rows, model, factors)
    low = [quantized(*row, 10, 12) for row in factors]
    nominal = list(map(inverse, low))
    inv = [(a - PERTURB, b + PERTURB) for a, b in nominal]
    inner = [(b - PERTURB, a + PERTURB) for a, b in nominal]
    energies = [Q(sum(word**2 for word in row), 2**44) for row in low]
    require(all(2 < value + EPS64 < 16 and band[0] <= value <= band[1] and max(p, m) <= FIT
                for value, (band, p, m) in zip(energies, transport, strict=True)), "F22 transport failed")

    ranks = {"calibration_nominee": [], "all_rows_retrospective": []}
    for name, usual, refined, bits in ROSTER:
        bounds = [numerator_band(t, i, gamma, bits) for t, i in zip(targets, inv, strict=True)]
        prod_usual, prod_refined, prod_low = (product_words(factors, p, bits) for p in (usual, refined, (10, 12)))
        offset = [[round(o * 2**22) * 2**(bits-22) for o in row[2]] for row in factors]
        counts = [0, 0, 0]
        for code in range(256):
            selected = {h for h in HEADS if (code >> h) % 2}
            chosen = [tuple(ref[h] if h in selected else us[h] for h in HEADS)
                      for us, ref in zip(prod_usual, prod_refined, strict=True)]
            words = [[o + sum(row[f] for row in heads) for f, o in enumerate(off)]
                     for heads, off in zip(chosen, offset, strict=True)]
            cal, held = (not failures(words, bounds, panel) for panel in PANELS.values())
            counts = [a + b for a, b in zip(counts, (cal, held, cal and held), strict=True)]
            count = len(selected)
            right_count = count if refined[1] > 12 else 0
            gain_count = 8 if usual[0] > 10 else count
            rank = (right_count, gain_count, gain_count, bits, name, code)
            for field, accepted in (("calibration_nominee", cal), ("all_rows_retrospective", cal and held)):
                if accepted:
                    ranks[field].append(rank)

            for field in ranks:
                ref = receipt[field]
                if rank != tuple(ref["rank"]):
                    continue
                for r, row in enumerate(words):
                    corrected = [word * 2**(bits-22) + sum(chosen[r][h][f] - prod_low[r][h][f] for h in HEADS)
                                 for f, word in enumerate(low[r])]
                    require(row == corrected, "correction identity differs from direct per-head products")
                for panel, pp in PANELS.items():
                    require(failures(words, bounds, pp) == ref[panel]["robust_failures"], "robust failures differ")
                    for target, label in enumerate(("fitted", "model")):
                        truth = [t[target] for t in targets]
                        maximum, r, f = max_error(words, bits, gamma, inv, truth, pp)
                        e = ref[panel][f"{label}_robust_error"]
                        expected = e["max_error_enclosure_in_1e-12"][1], e["upper_witness"]
                        require((-(-maximum * 10**12 // 1), [r, f]) == expected,
                                "direct robust maximum differs")
                        if field == "calibration_nominee" and panel == "held" and label == "fitted":
                            witnessed, _, _ = max_error(words, bits, gamma, inner, truth, pp)
                            require(witnessed > FIT, "no failure witnessed inside the true perturbation interval")
        require(counts == receipt["profiles"][name]["robust_pass_counts_calibration_held_and_all_rows"],
                "frozen family outcomes differ")

    for field, accepted in ranks.items():
        require(min(accepted) == tuple(receipt[field]["rank"]), "selected candidate rank differs")
        check_prices(receipt[field], geometry)
    full = [quantized(*row, 11, 13) for row in factors]
    fit_upper, r, f = max_error(full, 24, gamma, inv, [t[0] for t in targets], PANELS["held"])
    fit = receipt["f24_independent_offset_control_held"]["fitted_robust_error"]
    require((-(-fit_upper * 10**12 // 1), [r, f]) == (fit["max_error_enclosure_in_1e-12"][1], fit["upper_witness"]),
            "independent-offset control differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, default=ROOT / "benchmarks/batch-325-refined-heads.json")
    args = parser.parse_args()
    archive = (ROOT / "benchmarks/batch-266-bgv-row-pair.json").read_bytes()
    require(sha256(archive).hexdigest() == B266_SHA, "unexpected B266 transport geometry")
    replay(json.loads(args.receipt.read_text()), json.loads(archive)["prime_geometry"])


if __name__ == "__main__":
    main()
