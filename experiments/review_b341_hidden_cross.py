"""Reproduce the B341 full ridge roster without the Schur update."""

import argparse
from fractions import Fraction as Q
from itertools import combinations
import json
from pathlib import Path

from experiments.review_b336_calibration import bareiss, dot, learned, split, tune
from experiments.stories_b301_full_occupancy_bgv import MODEL, pinned


ROOT = Path(__file__).resolve().parents[1]
T, UNIT, DESIGN_UNIT = 147457, 4096, 1024
RIDGE = (Q(1, 4), Q(1), Q(4), Q(16), Q(64))
DIVISORS = (1, *(32 for _ in range(10)), *(1024 for _ in range(10)))


def require(check, detail):
    if not check:
        raise ValueError(detail)


def with_feature(row, pair):
    if pair is None:
        return row
    i, j = pair
    return [*row, row[1+i] * row[1+j]]


def metric(words, labels):
    loss = sum((value-UNIT*int(label == k))**2 for row, label in zip(words, labels, strict=True)
               for k, value in enumerate(row))
    top = sum(max(range(10), key=row.__getitem__) == label for row, label in zip(words, labels, strict=True))
    return loss, top


def rhs(column, labels):
    totals = [0] * 10
    for x, label in zip(column, labels, strict=True):
        totals[label] += DESIGN_UNIT*x
    return totals


def complete_grams(fit):
    labels = [label for _, _, label in fit]
    cols = [[word[j]*(DESIGN_UNIT//d) for word, _, _ in fit] for j, d in enumerate(DIVISORS)]
    core = [[dot(a,b) for b in cols] for a in cols]
    targets = [rhs(col, labels) for col in cols]
    yield None, core, targets, DIVISORS
    for i, j in combinations(range(10), 2):
        # h_i*h_j is already at the common normalized design denominator.
        added = [row[1+i]*row[1+j] for row, _, _ in fit]
        crosses = [dot(col, added) for col in cols]
        g = [[*row, cross] for row, cross in zip(core, crosses, strict=True)]
        yield (i,j), [*g, [*crosses, dot(added,added)]], [*targets, rhs(added,labels)], (*DIVISORS, 1024)


def trial_fit(data, validation, reference):
    original = {(Q(row["ridge"]), tuple(row["cross"]) if row["cross"] else None):
                (row["loss"], row["top1"]) for row in reference}
    thresholds, selected = {}, {}
    labels = [label for _, _, label in validation]
    for pair, gram, target, divisors in complete_grams(data):
        val = [with_feature(row, pair) for row, _, _ in validation]
        family = "diagonal_plus_one_cross" if pair is not None else "diagonal"
        for ridge in RIDGE:
            penalty = int(ridge * DESIGN_UNIT**2)
            system = [[v + penalty*int(i == j and j != 0) for j, v in enumerate(row)] + target[i]
                      for i, row in enumerate(gram)]
            solution = bareiss(system, len(gram))
            integer = [[round(w * UNIT / d) for w, d in zip(line, divisors, strict=True)]
                       for line in zip(*solution, strict=True)]
            loss, top = metric([[dot(w, row) for w in integer] for row in val], labels)
            require((loss, top) == original.pop((ridge, pair)), "full-system validation replay differs")
            rank = (loss, ridge, pair or (-1,-1))
            if family not in thresholds or rank < thresholds[family]:
                thresholds[family] = rank
                selected[family] = pair, ridge, integer
    require(not original, "missing exact candidate")
    return selected


def centers_and_ranges(sets, joint):
    if joint:
        sets = [[[*row[:-1], sum(row)] for row in part] for part in sets]
    centers = [(min(column) + max(column))//2 for column in zip(*sets[0], strict=True)]
    values = [max(abs(word - center) for row in part for word, center in zip(row, centers, strict=True)) for part in sets]
    return centers, values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="pinned original Optdigits ZIP")
    args = parser.parse_args()
    receipt = json.loads((ROOT / "benchmarks/batch-341-hidden-cross-classifier.json").read_text())
    meta = pinned(MODEL)
    batches = [list(learned(rows, meta["model"])) for rows in split(args.archive, meta["training"])]
    fit, val, held = batches
    labels = [label for _, _, label in held]
    selected = trial_fit(fit, val, receipt["trial_roster"])
    output_metrics = {}
    for family, (pair, ridge, weights) in selected.items():
        selected_ref = receipt["models"][family]
        require((list(pair) if pair else None, str(ridge), weights) ==
                (selected_ref["pair"], selected_ref["ridge"], selected_ref["integer_coefficients"]),
                "held selection differs")
        outputs = []
        for cases in batches:
            rows = [with_feature(x, pair) for x, _, _ in cases]
            outputs.append([[dot(w, row) for w in weights] for row in rows])
            if pair:
                i, j = pair
                identity = [((row[1+i]+row[1+j])**2-row[1+i]**2-row[1+j]**2) for row in rows]
                require(all(x == 2*row[-1] and (x*pow(2,-1,T)-row[-1]) % T == 0 for x, row in zip(identity,rows,strict=True)),
                        "composed square did not preserve the cross column")
        for name, joint in (("direct_columns", False), ("joint_sum_last", True)):
            centers, ranges = centers_and_ranges(outputs, joint)
            record = receipt["field"][family][name]
            require(centers == record["fit_only_centers"] and
                    ranges == [v["maximum_abs_centered"] for v in record["splits_fit_validation_held"]]
                    and 2*max(ranges) < T, "signed held ranges differ or have field wraps")
        output_metrics[family] = metric(outputs[-1], labels)
    _, clear_scores, _ = tune(fit,val,held,False)
    output_metrics["b336_score_only_clear_rounded_f12"] = metric([[round(Q(w,UNIT)) for w in row] for row in clear_scores], labels)
    output_metrics["original_f12"] = metric([words for _, words, _ in held], labels)
    for name,(loss,top) in output_metrics.items():
        require((loss,top) == (receipt["held"][name]["one_hot_sse_words"], receipt["held"][name]["top1"]),
                "held metric differs")
    candidate = "diagonal_plus_one_cross"
    incumbent = min((name for name in output_metrics if name != candidate), key=lambda name: (output_metrics[name][0], name))
    loss, top = output_metrics[candidate]
    reference, exact = output_metrics[incumbent]
    relative = 1-Q(loss,reference)
    require(incumbent == receipt["strongest_held_control"] and str(relative) == receipt["relative_held_sse_reduction"]
            and (relative >= Q(1,100) and top >= exact) == receipt["held_gate_passed"]
            and receipt["actual_encrypted_phase"] == "not executed", "final admission differs")
    print(json.dumps({"checked_tuned_trials": len(receipt["trial_roster"]), "held": output_metrics,
                      "strongest_control": incumbent, "relative_gain": str(relative)},sort_keys=True))


if __name__ == "__main__":
    main()
