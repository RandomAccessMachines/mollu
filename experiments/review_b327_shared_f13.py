"""Independent finite bracket and packet calculation for B327."""

import argparse
from fractions import Fraction as Q
from itertools import product
import json
from math import ceil, floor, isqrt
from pathlib import Path

from experiments.review_b324_energy_bands import (
    EPS64, FIT, PERTURB, dot_row, energy_band, load, owner_factors, physical_rows, quantized, require,
)
from experiments.review_b326_phase import CKKS_Q, price


ROOT = Path(__file__).resolve().parents[1]


def scaled_operands(factors, gb, db):
    return [([round(g * 2**gb) for g in gain],
             [[round(d * 2**db) for d in col] for col in diff],
             [round(o * 2**(gb + db)) for o in offset]) for gain, diff, offset in factors]


def worst(row, targets, bits):
    return [max((abs(Q(x, 2**bits) - y), -f) for f, (x, y) in enumerate(zip(row, ref, strict=True)))
            for ref in targets]


def compare(candidate, targets, bits, record):
    errors = worst(candidate, targets, bits)
    for (size, feature), label in zip(errors, ("prepared", "model"), strict=True):
        expected = record[label]
        require((size, -feature, candidate[-feature], size <= FIT) ==
                (Q(expected["error"]), expected["feature"], expected["word"], expected["passes"]),
                "reference residual score differs")
    return tuple(e for e, _ in errors)


def price_families(groups, ledger, span):
    signatures = [set(), set(), set()]
    for gb, db, operands in groups:
        for h in range(8):
            signatures[0].add(tuple(Q(g[h], 2**gb) for g, _, _ in operands))
            signatures[1].add(tuple(Q(col[h], 2**db) for _, d, _ in operands for col in d))
        signatures[2].add(tuple(Q(o, 2**(gb + db)) for _, _, offset in operands for o in offset))
    gain, diff, offset = map(len, signatures)
    raw_words = gain * 32 + (diff + offset) * 2048
    require([gain, diff, offset] == ledger["gain_diff_offset_panels"] and raw_words == ledger["raw_scalar_slots"],
            "aliases or operand arity differ")
    output = {}
    for n in (4096, 8192):
        report = ledger["degrees"][str(n)]
        layouts = {"raw": -(-raw_words // n), "full": sum(-(-words * 2048 // n) for words in (gain, diff, offset))}
        for kind, frames in layouts.items():
            require(frames == report[f"{kind}_request_frames"], "request frame count differs")
            geometry = report[kind]
            q, d = geometry["q"]
            t, = geometry["t"]
            aux = geometry["p"]
            require(len({t, q, d, aux}) == 4 and all(x % (2 * n) == 1 for x in (t, q, d, aux)), "bad split profile")
            floor_q = 1 + 2 * (isqrt(78 * t**4 * n * 16**2 - 1) + 1)
            require(q * d >= floor_q and q > t >= span and geometry["first_tensor_variance_only_q_floor"] == floor_q,
                    "packet uses a basis outside its variance-only floor")
            require(q.bit_length() == t.bit_length() and q.bit_length() + d.bit_length() == floor_q.bit_length(),
                    "receipt dimensions do not attain the optimistic bit floor")
            require(price(n, q, d, frames) == geometry["modeled_recurrent_tight_coefficient_bytes"], "wrong tight bytes")
            require(n * (4 * (frames + 1) + 2) * 8 == geometry["native_recurrent_coefficient_bytes"], "wrong word bytes")
        output[str(n)] = layouts["raw"]
    return output


def replay(archive, phase):
    rows, model = load()
    factors = list(map(owner_factors, rows))
    gamma, normalized, transport = physical_rows(rows, model, factors)
    refs = [(dot_row(*words), [Q(x) + Q(s) for x, s in zip(row["projection_target"], source["skip"], strict=True)])
            for words, row, source in zip(factors, rows, model["pairs"], strict=True)]
    nearest = scaled_operands(factors, 9, 13)
    u, v = (scaled_operands(factors, *spec) for spec in ((11, 13), (4, 13)))
    chosen, bad, candidates, failed_witnesses = [], [], 0, {}
    extrema = [None, None]
    for j, ref in enumerate(refs):
        row = archive["rows"][j]
        compare(dot_row(*nearest[j]), ref, 22, row["nearest_f9_f22"])
        compare(quantized(*factors[j], 10, 12), ref, 22, row["original_f22"])
        _, ds, offset = nearest[j]
        scaled = [g * 512 for g in factors[j][0]]
        options = [sorted({floor(g), ceil(g)}) for g in scaled]
        require(options == row["floor_ceiling_words"], "wrong nearest-integer gain bracket")
        entries = []
        for gain in product(*options):
            words = dot_row(gain, ds, offset)
            entries.append((gain, words, worst(words, ref, 22)))
        feasible = sum(max(errors)[0] <= FIT for _, _, errors in entries)
        require(feasible == row["joint_feasible_count"], "incorrect feasible count")
        candidates += len(entries)
        panel_extrema = [min(min(pos) for _, pos, _ in entries), max(max(pos) for _, pos, _ in entries)]
        extrema = [f(x, y) if x is not None else y for f, x, y in zip((min, max), extrema, panel_extrema, strict=True)]
        for mode, objective in (("prepared_only", lambda e: e[0][0]), ("jointly_best_retrospective", lambda e: max(e)[0])):
            gains, words, _ = min(entries, key=lambda trial: (objective(trial[2]), trial[0]))
            report = row[mode]
            require(list(gains) == report["gains"], "wrong bracket selection")
            compare(words, ref, 22, report)
            if mode == "prepared_only":
                chosen.append((gains, ds, offset))
        if not feasible:
            bad.append(j)
            subset = [x["feature"] for x in row["infeasible_cover"]]
            require(all(any(any(abs(Q(pos[f], 2**22) - r[f]) > FIT for r in ref) for f in subset)
                        for _, pos, _ in entries), "recorded infeasibility cover has a missing assignment")
            bounds = min(e[0][0] for _, _, e in entries), min(max(e)[0] for _, _, e in entries)
            failed_witnesses[str(j)] = dict(zip(("prepared_minimax", "joint_minimax"), map(str, bounds), strict=True))

    require(candidates == 8192 and bad == [6, 11], "frozen candidate count or failed rows changed")
    require(extrema == archive["shared_f13_price_forecast"]["release_extrema_all_brackets"], "incorrect release range")
    uw, vw = ([dot_row(*operands) for operands in profile] for profile in (u, v))
    codes = [sum(b * (a - 64 * b) for a, b in zip(urow, vrow, strict=True))
             for urow, vrow in zip(uw, vw, strict=True)]
    require(codes == archive["cross_f40_words"], "wrong F40 words")
    cross_span = max(codes) - min(codes) + 1
    for j, (words, word) in enumerate(zip(uw, codes, strict=True)):
        energy = Q(word, 2**40)
        allowed_energy = energy_band([Q(x, 2**24) * g for x, g in zip(words, gamma, strict=True)], normalized[j], PERTURB)
        prepared_model_chart = transport[j][0]
        require(allowed_energy is not None and allowed_energy[0] <= energy <= allowed_energy[1]
                and prepared_model_chart[0] <= energy <= prepared_model_chart[1]
                and 2 < energy + EPS64 < 16, "cross continuation gate differs")

    alt = archive["f24_changed_interface_diagnostic"]
    for words, ref, report in zip(uw, refs, alt["rows"], strict=True):
        require(max(compare(words, ref, 24, report)) <= FIT, "different F24 release failed")
    divisible = sum(x % 4 == 0 for row in uw for x in row)
    require(divisible == alt["exact_downshift_to_f22_words"], "F24 interface downshift count differs")
    core = [(11, 13, u), (4, 13, v)]
    price_families([(9, 13, chosen), *core], archive["shared_f13_price_forecast"], cross_span)
    requests = price_families(core, alt["price_forecast"], cross_span)
    combined = {}
    for degree, point in phase["entries"]["F4/F13"]["ring_points"].items():
        n = int(degree)
        first = point["bounded_q0_search"][-1]
        require("low_then_fold" in first["passed_schedules"] and point["t"] == alt["price_forecast"]["degrees"][degree]["raw"]["t"][0],
                "cross-phase diagnostic uses different material geometry")
        q, d = first["q0"], point["q"][1]
        ckks = price(n, *CKKS_Q, -(-(8 * 32 + 9 * 2048) // n))
        combined[degree] = {"b326_q": [q, d], "recurrent_tight_bgv_bytes": price(n, q, d, requests[degree]),
                            "same_compact_grant_ckks_bytes": ckks}
    return {"audited_gain_assignments": candidates, "failures": failed_witnesses,
            "f24_exactly_downshiftable_words": divisible, "diagnostic_price_with_b326_q": combined}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "benchmarks/batch-327-shared-f13-difference.json")
    parser.add_argument("--phase", type=Path, default=ROOT / "benchmarks/batch-326-cross-energy-phase.json")
    args = parser.parse_args()
    print(json.dumps(replay(json.loads(args.source.read_text()), json.loads(args.phase.read_text())), sort_keys=True))


if __name__ == "__main__":
    main()
