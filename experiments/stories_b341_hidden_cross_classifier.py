"""Learn one encrypted hidden interaction and gate the unchanged F12 release."""

import argparse
from fractions import Fraction as F
from itertools import combinations
import json
from math import prod
from pathlib import Path

from experiments import stories_b336_score_calibration as b336
from experiments import replay_b322_n8192_live_square as b322
from experiments import stories_b266_bgv_row_pair as b266
from experiments.execution_provenance import file_sha256, require, strict_json


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/341-hidden-cross-classifier-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-341-hidden-cross-classifier.json"
B336 = ROOT / "benchmarks/batch-336-live-score-calibration.json"
B335 = ROOT / "benchmarks/batch-335-n8192-ordinary-lwe.json"
WIDTH, UNIT, HIDDEN_UNIT = 10, 4096, 32
DENOM = [1] + [HIDDEN_UNIT]*WIDTH + [HIDDEN_UNIT**2]*WIDTH
PAIRS = tuple(combinations(range(WIDTH), 2))
T = 147457


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def features(hidden):
    return [1, *hidden, *(h*h for h in hidden)]


def published_cases(archive, meta):
    model = meta["model"]
    require(model["first"]["score_scale"] == HIDDEN_UNIT and model["second"]["score_scale"] == UNIT,
            "pinned score units changed")
    parts = [b336.scored_cases(rows, model) for rows in b336.read_split(archive, meta)]
    require(all(len(h) == len(z) == WIDTH for part in parts for h, z, _ in part), "pinned hidden width changed")
    return parts


def gram_rhs(cases):
    size = len(DENOM)
    g = [[0]*size for _ in range(size)]
    b = [[0]*WIDTH for _ in range(size)]
    for h, _, label in cases:
        row = features(h)
        for j, v in enumerate(row):
            b[j][label] += UNIT*v
            for k in range(j, size):
                g[j][k] += v*row[k]
    return [[g[min(i, j)][max(i, j)] for j in range(size)] for i in range(size)], b


def cross_stats(cases, pair):
    g, b, norm = [0]*len(DENOM), [0]*WIDTH, 0
    i, j = pair
    for h, _, label in cases:
        w = h[i]*h[j]
        norm += w*w
        b[label] += UNIT*w
        for k, x in enumerate(features(h)):
            g[k] += x*w
    return g, b, norm


def invert(gram):
    dim = len(gram)
    matrix = [[*map(F, row), *(F(i == j) for j in range(dim))] for i, row in enumerate(gram)]
    for i in range(dim):
        pivot = matrix[i][i]
        require(pivot > 0, "ridge normal system must have positive pivot")
        matrix[i] = [x/pivot for x in matrix[i]]
        for j in range(dim):
            if i != j and matrix[j][i]:
                weight = matrix[j][i]
                matrix[j] = [x-weight*y for x, y in zip(matrix[j], matrix[i], strict=True)]
    return [row[dim:] for row in matrix]


def build_model(base, inv, extension, ridge):
    if extension is None:
        return base
    g, rhs, norm = extension
    u = [dot(row, g) for row in inv]
    denominator = norm + ridge*HIDDEN_UNIT**4 - dot(g, u)
    require(denominator > 0, "interaction Schur complement is not positive")
    gamma = [(b-dot(g, row))/denominator for b, row in zip(rhs, base, strict=True)]
    return [[*(x-w*s for x, w in zip(row, u, strict=True)), s] for row, s in zip(base, gamma, strict=True)]


def predictions(cases, weights, cross):
    def predict(h):
        x = features(h)
        if cross is not None:
            i, j = cross
            x.append(h[i]*h[j])
        return [dot(row, x) for row in weights]
    return [predict(h) for h, _, _ in cases]


def metric(outputs, labels):
    wins, loss, outside = 0, 0, 0
    for predictions_, label in zip(outputs, labels, strict=True):
        wins += max(range(WIDTH), key=predictions_.__getitem__) == label
        for j, word in enumerate(predictions_):
            loss += (word - UNIT*(j == label))**2
            outside += not 0 <= word <= UNIT
    return {"rows": len(outputs), "top1": wins, "one_hot_sse_words": loss,
            "mean_per_query_one_hot_sse": str(F(loss, len(labels)*UNIT**2)), "outside_probability_interval_words": outside}


def choose_models(fit, validation):
    gram, rhs = gram_rhs(fit)
    rhs_columns = list(zip(*rhs, strict=True))
    extensions = {pair: cross_stats(fit, pair) for pair in PAIRS}
    labels = [y for _, _, y in validation]
    best, trials = {}, []
    for ridge in b336.RIDGE:
        regularized = [[v+(ridge*DENOM[j]**2 if i == j and i != 0 else 0)
                        for j, v in enumerate(row)] for i, row in enumerate(gram)]
        inverse = invert(regularized)
        base = [[dot(row, b) for row in inverse] for b in rhs_columns]
        for cross in (None, *PAIRS):
            candidate = build_model(base, inverse, extensions.get(cross), ridge)
            rounded = [[round(w) for w in row] for row in candidate]
            m = metric(predictions(validation, rounded, cross), labels)
            score = m["one_hot_sse_words"], ridge, cross or (-1, -1)
            arm = "diagonal" if cross is None else "diagonal_plus_one_cross"
            trials.append({"ridge": str(ridge), "cross": cross, "loss": m["one_hot_sse_words"], "top1": m["top1"]})
            if arm not in best or score < best[arm][0]:
                best[arm] = score, rounded, candidate, m
    selected = {}
    for arm, ((_, ridge, pair), integer, unrounded, val) in best.items():
        pair = pair if pair in PAIRS else None
        augmented = [[v+(ridge*DENOM[j]**2 if i == j and i != 0 else 0)
                      for j, v in enumerate(row)] for i, row in enumerate(gram)]
        target = [list(v) for v in rhs]
        if pair is not None:
            g, b, norm = extensions[pair]
            augmented = [[*row, v] for row, v in zip(augmented, g, strict=True)]
            augmented.append([*g, norm+ridge*HIDDEN_UNIT**4])
            target.append(b)
        for col, weights in enumerate(unrounded):
            require([dot(row, weights) for row in augmented] == [r[col] for r in target],
                    "selected exact normal equations differ from the Schur update")
        selected[arm] = {"ridge": str(ridge), "pair": pair, "integer_coefficients": integer, "validation": val}
    return selected, trials


def signed_range(outputs, joint):
    def map_live(row):
        return [*row[:-1], sum(row)] if joint else row

    fitted = [map_live(row) for row in outputs[0]]
    centers = [(min(col)+max(col))//2 for col in zip(*fitted, strict=True)]
    checks = []
    for rows in outputs:
        peak = wraps = incorrect = 0
        first = None
        for i, row in enumerate(rows):
            live = map_live(row)
            received = [b266.center(v-c, T)+c for v, c in zip(live, centers, strict=True)]
            if joint:
                received[-1] -= sum(received[:-1])
            for j, (a, b) in enumerate(zip(received, row, strict=True)):
                if a != b:
                    incorrect += 1
                    if first is None:
                        first = [i, j, b, a]
            peak = max(peak, *(abs(v-c) for v, c in zip(live, centers, strict=True)))
            wraps += sum(abs(v-c) > T//2 for v, c in zip(live, centers, strict=True))
        checks.append({"maximum_abs_centered": peak, "field_wraps": wraps,
                       "incorrect_released_words": incorrect, "first_incorrect": first})
    return {"fit_only_centers": centers, "splits_fit_validation_held": checks,
            "all_exact": all(not row["incorrect_released_words"] for row in checks)}


def cse_check(cases, direct, selected):
    pair, weights = selected["pair"], selected["integer_coefficients"]
    i, j = pair
    results = []
    for part, words in zip(cases, direct, strict=True):
        count = 0
        for (h, _, _), target in zip(part, words, strict=True):
            z = (h[i]+h[j])**2-h[i]**2-h[j]**2
            require(z % 2 == 0 and (z*pow(2, -1, T)-h[i]*h[j]) % T == 0,
                    "same-form cross changes the signed or field meaning")
            replay = [dot(row[:-1], features(h))+row[-1]*(z//2) for row in weights]
            require(replay == target, "CSE side changed the affine output")
            count += len(replay)
        results.append(count)
    return results


def profile_forecast():
    estimate = strict_json(B335.read_bytes())
    require(estimate["campaign_run_uuid"] == "f6cdb371-b9bb-47ae-a60f-7e8264fdc934",
            "wrong realized B322 geometry")
    out = {}
    for arm in ("bgv_sparse", "ci"):
        native = estimate["profiles"][arm]
        q = native["ordered_q"]
        profile = b322.PROFILES[arm]
        req, reply, _ = b322.packet_sizes(arm)
        require(native["p"] == [] and q == list(profile.q) and native["reply_q_prefixes"][0] == list(profile.score_q)
                and native["request_bytes"] == req, "actual original-score representation drift")
        active = len(q)-1
        intermediate = len(q)-2
        out[arm] = {"full_input_q": q, "pre_second_tensor_q": q[:active], "live_second_q": q[:intermediate],
                    "serialized_score_q": list(profile.score_q), "matched_original_score_scale": profile.scales[2],
                    "ten_scores_and_request_bytes_both_profiles": req+reply, "key_bank_bytes_if_same_profile": 0,
                    "extra_limb_products_in_direct_cross": active*9,
                    "extra_limb_products_in_cse_one_sum_square": active*6,
                    "cse_requires_subtracting_two_existing_squares_and_half_weight": True}
    return out


def replay(path):
    model = b336.pinned(b336.MODEL)
    cases = published_cases(path, model)
    selected, trials = choose_models(*cases[:2])
    controls = strict_json(B336.read_bytes())["fit_and_held_quality"]["score_only"]
    clear = {arm: [predictions(part, row["integer_coefficients"], row["pair"]) for part in cases]
             for arm, row in selected.items()}
    labels = [y for _, _, y in cases[-1]]
    old = [s for _, s, _ in cases[-1]]
    old_cal = [[round(F(UNIT*x, controls["target_denominator"])) for x in b336.words(case, controls)]
               for case in cases[-1]]
    holdout = {arm: metric(outputs[-1], labels) for arm, outputs in clear.items()}
    holdout["original_f12"] = metric(old, labels)
    holdout["b336_score_only_clear_rounded_f12"] = metric(old_cal, labels)
    require(holdout["original_f12"]["top1"] == model["test"]["quartic_correct"], "wrong held labels")
    candidate = "diagonal_plus_one_cross"
    baseline = min((k for k in holdout if k != candidate), key=lambda k: (holdout[k]["one_hot_sse_words"], k))
    reduction = 1-F(holdout[candidate]["one_hot_sse_words"], holdout[baseline]["one_hot_sse_words"])
    utility = reduction >= F(1, 100) and holdout[candidate]["top1"] >= holdout[baseline]["top1"]
    chart = {arm: {"direct_columns": signed_range(outputs, False), "joint_sum_last": signed_range(outputs, True)}
             for arm, outputs in clear.items()}
    cse = cse_check(cases, clear[candidate], selected[candidate])
    passes_field = chart[candidate]["direct_columns"]["all_exact"] and chart[candidate]["joint_sum_last"]["all_exact"]
    return {"schema": "mollu/batch-341/classifier-hidden-cross/v1",
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p) for p in (SPEC, Path(__file__), B336, B335)},
            "optdigits_input_sha256": file_sha256(path), "fit_validation_held_rows": [len(part) for part in cases],
            "hidden_scale": HIDDEN_UNIT, "signed_output_scale": UNIT, "t": T, "models": selected,
            "trial_roster": trials, "held": holdout, "strongest_held_control": baseline,
            "relative_held_sse_reduction": str(reduction), "held_gate_passed": utility,
            "signed_field_gate_passed": passes_field, "field": chart, "exact_cse_output_values_checked": cse,
            "physical_contract_cost_forecast": profile_forecast(), "continue_to_transparent_phase_gate": utility and passes_field,
            "actual_encrypted_phase": "not executed", "native_timing": "not executed"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / ".check/b040/optdigits.zip")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    output = json.dumps(replay(args.archive), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(output == ARCHIVE.read_text(), "B341 exact replay differs")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
