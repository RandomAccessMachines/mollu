"""Independent fraction-free replay of the Optdigits calibration utility gate."""

import argparse
from fractions import Fraction as Q
from gzip import decompress
from hashlib import sha256
import json
from math import prod
from pathlib import Path
from zipfile import ZipFile

from experiments.review_b324_energy_bands import require
from experiments.review_b326_phase import center, slot_order, to_slots
from experiments.stories_b301_full_occupancy_bgv import MODEL, T, pinned
from experiments.two_stage_digits import ARCHIVE_SHA256


ROOT = Path(__file__).resolve().parents[1]
SCORE_DENOMINATOR = 1 << 12
RIDGE = (Q(1, 4), Q(1), Q(4), Q(16), Q(64))


def split(archive, counts):
    require(sha256(archive.read_bytes()).hexdigest() == ARCHIVE_SHA256, "different Optdigits ZIP")
    with ZipFile(archive) as raw:
        train, test = [[list(map(int, row.split(b","))) for row in raw.read(name).splitlines()]
                       for name in ("optdigits.tra", "optdigits.tes")]
    fit = [row for i, row in enumerate(train) if i % 5 != 0]
    validation = [row for i, row in enumerate(train) if i % 5 == 0]
    for name, rows in zip(("fit", "calibration", "test"), (fit, validation, test), strict=True):
        provenance = sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()
        require(len(rows) == counts[f"{name}_rows"] and provenance == counts[f"{name}_rows_sha256"], "different split")
    return fit, validation, test


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def learned(rows, model):
    first, second = model["first"], model["second"]
    second_head = [[b, *a, *s] for b, a, s in zip(second["bias"], second["linear"], second["square"], strict=True)]
    alphabet = model["quantizer"]["alphabet_max"]
    for row in rows:
        x = [(alphabet*v + 8)//16 for v in row[:-1]]
        e = [(a-b)**2 for a, b in zip(x, x[1:] + x[:1], strict=True)]
        hidden = [b-c+dot(a, x)+dot(f, e) for b, c, a, f in zip(first["bias"], first["centers"], first["linear"], first["edge"], strict=True)]
        basis = [1, *hidden, *[h*h for h in hidden]]
        yield basis, [dot(w, basis) for w in second_head], row[-1]


def bareiss(matrix, size):
    previous = 1
    for k in range(size-1):
        pivot = matrix[k][k]
        require(pivot > 0, "ridge matrix lost positive definiteness")
        for i in range(k+1, size):
            for j in range(k+1, len(matrix[0])):
                value = matrix[i][j]*pivot - matrix[i][k]*matrix[k][j]
                matrix[i][j], rem = divmod(value, previous)
                require(rem == 0, "Bareiss division not exact")
            matrix[i][k] = 0
        previous = pivot
    solution = []
    for k in range(size-1, -1, -1):
        solution.append([Q(matrix[k][j]-sum(matrix[k][i]*solution[size-1-i][j-size]
                                           for i in range(k+1, size)), matrix[k][k])
                         for j in range(size, len(matrix[0]))])
    return solution[::-1]


def inputs(words, squared):
    if squared:
        return [SCORE_DENOMINATOR**2, *[SCORE_DENOMINATOR*x for x in words], (words[0]-words[1])**2]
    return [SCORE_DENOMINATOR, *words]


def measure(outputs, labels, scale):
    square = sum((v-scale*int(y == j))**2 for ys, y in zip(outputs, labels, strict=True) for j, v in enumerate(ys))
    top = sum(max(range(10), key=ys.__getitem__) == y for ys, y in zip(outputs, labels, strict=True))
    return Q(square, len(labels)*scale**2), top


def tune(train, validation, held, squared):
    x_fit = [inputs(words, squared) for _, words, _ in train]
    labels = [label for _, _, label in train]
    x_valid = [inputs(words, squared) for _, words, _ in validation]
    labels_valid = [label for _, _, label in validation]
    columns = list(zip(*x_fit, strict=True))
    gram = [[dot(a, b) for b in columns] for a in columns]
    common = x_fit[0][0]
    rhs = [[common*sum(v for v, label in zip(a, labels, strict=True) if label == y) for y in range(10)] for a in columns]
    scale = common * SCORE_DENOMINATOR
    size = len(gram)
    trials = []
    for ridge in RIDGE:
        penalty = ridge * common**2
        require(penalty.denominator == 1, "common feature denominator incompatible with ridge")
        augmented = [[x+int(penalty)*int(i == j and i != 0) for j, x in enumerate(row)] + rhs[i]
                     for i, row in enumerate(gram)]
        solved = bareiss(augmented, size)
        coefficients = [[round(w*SCORE_DENOMINATOR) for w in line] for line in zip(*solved, strict=True)]
        predicted = [[dot(weights, row) for weights in coefficients] for row in x_valid]
        trials.append((measure(predicted, labels_valid, scale)[0], ridge, coefficients))
    _, ridge, weights = min(trials, key=lambda trial: trial[:2])
    outputs = [[dot(w, inputs(s, squared)) for w in weights] for _, s, _ in held]
    minmax = list(zip(*[[dot(w, row) for w in weights] for row in x_fit], strict=True))
    centers = [(min(words)+max(words))//2 for words in minmax]
    held_loss, top = measure(outputs, [label for _, _, label in held], scale)
    return weights, outputs, {"selected_ridge": str(ridge), "validation_losses": [str(v[0]) for v in trials],
                              "held_loss": str(held_loss), "held_top1": top, "training_only_center_words": centers}


def exact_hex(word):
    digits, exponent = word.lower().removeprefix("0x").split("p")
    integral, fractional = digits.split(".")
    return Q(int(integral+fractional, 16), 16**len(fractional)) * Q(2)**int(exponent)


def audit_archived_prefixes(receipt):
    for arm, path, key in (("bgv", "batch-321-bgv-native-sparse-raw.json.gz", "square_t_phase"),
                           ("ci", "batch-319-ci-n8192-native-raw.json.gz", "square_centered_phase")):
        raw = decompress((ROOT / "benchmarks" / path).read_bytes())
        require(sha256(raw).hexdigest() == receipt["source_receipts_sha256"]["BGV" if arm == "bgv" else "CI"],
                "archived native phase hash differs")
        archive = json.loads(raw)
        metric = receipt["archived_prefix_audit"][arm]
        q = archive["q"] if arm == "bgv" else archive["frame_binding"]["q"]
        low = prod(q[:metric["serialized_score_level"]+1])
        for draw, record in zip(archive["draws"], metric["draws"], strict=True):
            words = list(map(int, draw[key]))
            centered = [center(x, low) for x in words]
            changed = [i for i, (a,b) in enumerate(zip(words, centered, strict=True)) if a != b]
            shape = record["unscaled_project_to_serialized_score_prefix"]
            require(len(changed) == shape["changed"] and sum(i % 2 == 0 for i in changed) == shape["changed_even"],
                    "lower prefix changed coefficient count")
            if arm == "bgv":
                order = slot_order(4096)
                read_before, read_after = (to_slots(a[::2], T, archive["decoding_root"], order) for a in (words, centered))
                differences = sum(a != b for a, b in zip(read_before, read_after, strict=True))
                require(differences == record["changed_fields_on_unscaled_project"], "lower BGV slots unexpectedly pass")
        if arm == "ci":
            score, square = map(exact_hex, archive["frame_binding"]["scale_hex"][-2:])
            ratio = square / score
            require([ratio.numerator, ratio.denominator] == metric["exact_integer_match_multipliers"],
                    "CI scale ratio changed")
        live = q[:metric["live_common_level"]+1]
        bytes_now = 32 + 10 * 9 * 8192 * sum(p.bit_length() for p in live) // 8
        require(bytes_now == receipt["frame_and_key_forecasts"][arm]["keyless_joint_high_prefix_reply"],
                "forecast dropped a live limb or degree component")


def compare_receipt(path, status):
    receipt = json.loads(path.read_text())
    quality = receipt["fit_and_held_quality"]
    for name in ("score_only", "score_and_square"):
        independent, released = status[name], quality[name]
        require(independent["selected_ridge"] == released["selected_ridge"]
                and independent["validation_losses"] == [v["loss_mean_sse"] for v in released["validation_trials"]]
                and independent["held_loss"] == released["held"]["loss_mean_sse"]
                and independent["held_top1"] == released["held"]["top1"]
                and independent["training_only_center_words"] == released["training_only_center_words"],
                "independent utility gate disagrees with receipt")
        field = receipt["exact_word_and_representative_checks"][name]["bgv_train_center_field_audit"]
        require(independent["held_finite_field_wrap_words"] == sum(d["wrapped_words"] for d in field)
                and independent["different_word_repeats"] == sum(d["different_word_repeats"] for d in field),
                "field collision counts disagree")
        column = next(i for i, domain in enumerate(field) if domain["first_collision"])
        collision = field[column]["first_collision"]
        require(independent["first_collision"] == [column, collision["first"], collision["second"]],
                "archived collision witness differs")
    require(quality["utility"]["held_relative_loss_reduction"] == status["relative_held_loss_reduction"]
            and quality["utility"]["utility_gate"] == status["utility_gate"], "utility disposition disagrees")
    audit_archived_prefixes(receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="pinned Optdigits ZIP")
    parser.add_argument("--receipt", type=Path, help="check the main utility and prefix receipt")
    args = parser.parse_args()
    receipt = pinned(MODEL)
    model = receipt["model"]
    groups = [list(learned(rows, model)) for rows in split(args.archive, receipt["training"])]
    train, validation, held = groups
    head = model["second"]
    kernels = [[b, *a, *s] for b, a, s in zip(head["bias"], head["linear"], head["square"], strict=True)]
    width = len(head["linear"][0])
    listed = receipt["fixture"]["held_out_cases"]
    require(all((basis[1:width+1], words, label) == (a["hidden"], a["scores"], a["label"])
                for (basis, words, label), a in zip(held[:len(listed)], listed, strict=True)), "different raw learned scores")
    status = {"split_counts": [len(g) for g in groups], "original_held_top1": sum(
        max(range(10), key=s.__getitem__) == y for _, s, y in held)}
    for name, squared in (("score_only", False), ("score_and_square", True)):
        weights, outputs, report = tune(train, validation, held, squared)
        common = SCORE_DENOMINATOR**(2 if squared else 1)
        ratio = common // SCORE_DENOMINATOR
        fused = [[dot(line[1:11], column)*ratio + int(i == 0)*line[0]*common
                  for i, column in enumerate(zip(*kernels, strict=True))] for line in weights]
        for (hidden, logits, _), expected in zip(held, outputs, strict=True):
            margin_square = (logits[0] - logits[1])**2 if squared else 0
            require([dot(line, hidden) + weights[j][-1]*margin_square for j, line in enumerate(fused)] == expected,
                    "direct public CSE changed the numerator")
        counts, aliases, first_collision = 0, 0, None
        for column, (c, words) in enumerate(zip(report["training_only_center_words"], zip(*outputs, strict=True), strict=True)):
            counts += sum(abs(w-c) > T//2 for w in words)
            first = {}
            for row, w in enumerate(words):
                prior = first.setdefault((w-c) % T, [row, w])
                if w != prior[1]:
                    aliases += 1
                    if first_collision is None:
                        first_collision = [column, prior, [row, w]]
        status[name] = {**report, "held_finite_field_wrap_words": counts, "different_word_repeats": aliases,
                        "first_collision": first_collision}
    baseline, joint = status["score_only"], status["score_and_square"]
    relative = 1 - Q(joint["held_loss"]) / Q(baseline["held_loss"])
    status["relative_held_loss_reduction"] = str(relative)
    status["utility_gate"] = relative >= Q(1, 100) and joint["held_top1"] >= baseline["held_top1"]
    if args.receipt:
        compare_receipt(args.receipt, status)
    print(json.dumps(status, sort_keys=True))


if __name__ == "__main__":
    main()
