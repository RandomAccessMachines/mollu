"""Check B330 native receipt against a separate integer slot reference."""

import argparse
from hashlib import sha256
from pathlib import Path
from struct import pack

from experiments import stories_b266_bgv_row_pair as b266
from experiments import stories_b326_cross_energy_phase as b326
from experiments import stories_b328_owner_aligned_factor as b328
from experiments.execution_provenance import require, strict_json


ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "benchmarks/batch-330-native-tensor.json"
N = 8192
T = 8899605430273
SHIFTS = (32, 64, 128, 256, 512, 1024)
COMMON = tuple(stage for k in range(3) for stage in (
    f"first_tensor/{k}/0", f"first_tensor/{k}/1", f"relin/{k}", f"head_fold/{k}/2048",
    f"head_fold/{k}/0", f"residual/{k}",
)) + ("cross_tensor", "cross_relin")
LOW = ("low_initial_drop", *(f"low_fold/{shift}" for shift in SHIFTS))
HIGH = (*(f"high_fold/{shift}" for shift in SHIFTS), "high_final_drop")
INPUT = ("difference/0", "difference/1", *(name for k in range(3) for j in range(2)
                                         for name in (f"gain/{k}/{j}", f"offset/{k}/{j}")))


def expected_words():
    rows = b266.fixture()
    upper = list(b266.quantized(rows, 11, 13, False, False, False))
    lower = list(b266.quantized(rows, 4, 13, False, False, False))
    factor = b328.difference_factors(upper, b328.scaled_factors(lower, 64))
    donors = (upper, lower, factor)
    compiled = {}
    for j in range(2):
        indices = [2*j+i for i in (0, 1, 4, 5)]
        compiled[f"difference/{j}"] = [
            row[1][f][h] for h in indices for f in range(64) for row in upper
        ]
    for k, roles in enumerate(donors):
        products = []
        for j in range(2):
            indices = [2*j+i for i in (0, 1, 4, 5)]
            gains = [row[0][h] for h in indices for _ in range(64) for row in roles]
            target = [a*b for a, b in zip(gains, compiled[f"difference/{j}"], strict=True)]
            compiled[f"gain/{k}/{j}"], compiled[f"first_tensor/{k}/{j}"] = gains, target
            compiled[f"offset/{k}/{j}"] = b326.slots([r[2] for r in roles], N)
            products.append(target)
        panel_sums = [a+b for a, b in zip(*products, strict=True)]
        compiled[f"relin/{k}"] = panel_sums
        folded = [a+panel_sums[(q+2048) % 4096 + (q//4096)*4096] for q, a in enumerate(panel_sums)]
        compiled[f"head_fold/{k}/2048"] = folded
        compiled[f"head_fold/{k}/0"] = [a+folded[(q+4096) % N] for q, a in enumerate(folded)]
        compiled[f"residual/{k}"] = b326.slots(b326.residual(roles), N)
    values = [a*b for a, b in zip(compiled["residual/1"], compiled["residual/2"], strict=True)]
    compiled["cross_tensor"] = compiled["cross_relin"] = compiled["low_initial_drop"] = values
    for shift in SHIFTS:
        values = [a+values[(q+shift) % 4096 + (q//4096)*4096] for q, a in enumerate(values)]
        compiled[f"low_fold/{shift}"] = compiled[f"high_fold/{shift}"] = values
    compiled["high_final_drop"] = values
    return {name: [word % T for word in values] for name, values in compiled.items()}


def check_record(record, oracle):
    target = oracle[record["name"]]
    wrong = record["wrong_lanes"]
    require(record["lanes"] == len(target) == N and type(wrong) is int and 0 <= wrong <= N,
            "B330 physical slot counts")
    if wrong:
        idx, got, want = record["first_wrong_lane"]
        require(0 <= idx < N and want == target[idx] and got != want and record["wrong_phase_coefficients_mod_t"] > 0,
                "B330 first wrong word differs from independent target")
    else:
        expect = sha256(b"".join(pack("<q", word) for word in target)).hexdigest()
        require(expect == record["field_sha256"] and record["first_wrong_lane"] is None
                and record["wrong_phase_coefficients_mod_t"] == 0, "B330 passing ciphertext disagrees with oracle")


def check_trace(states, names, oracle):
    require(tuple(row["name"] for row in states) == names, "B330 missing or reordered stage")
    for row in states:
        check_record(row, oracle)
    return next((row["name"] for row in states if row["wrong_lanes"]), "")


def audit(receipt, archived):
    require(receipt["schema"] == "mollu/batch-330/native-tensor/v1" and receipt["n"] == N and receipt["t"] == T,
            "B330 receipt contract")
    q, d, p, _, _ = b326.POINTS[N]
    require(receipt["q"] == [q, d] and receipt["p"] == [p] and len(receipt["draws"]) == 2, "B330 basis or sample count")
    inverse = pow(-q*d, -1, T)
    drop = pow(d, -1, T)
    require(receipt["invariant_scale_factor"] == inverse and receipt["drop_scale_factor"] == drop,
            "B330 stock modular scales")
    extensions = receipt["ring_qmul"]
    require(len(extensions) == 2 and len(set(extensions + [q, d, p, T])) == 6
            and all(b326.prime64(x) and x % (2*N) == 1 for x in extensions), "B330 exact multiplication basis")
    oracle = expected_words()
    outcomes = []
    for draw in receipt["draws"]:
        require(not check_trace(draw["input_stages"], INPUT, oracle), "B330 input correctness")
        for row in draw["input_stages"]:
            scale = inverse if row["name"].startswith("offset/") and row["name"].endswith("/1") else 1
            require((row["level"], row["degree"], row["scale_mod_t"]) == (1, 1, scale), "B330 input metadata")
        result = {}
        names = ("ordinary/ordinary", "invariant/ordinary", "invariant/invariant")
        for i, (arm, name) in enumerate(zip(draw["arms"], names, strict=True)):
            require(arm["name"] == name, "B330 arm order changed")
            common = arm["stages"]
            low, high = arm["drop_then_fold"], arm["fold_then_drop"]
            checks = ((common, COMMON, "first_wrong_common_stage"), (low, LOW, "first_wrong_low_path_stage"),
                      (high, HIGH, "first_wrong_high_path_stage"))
            first_wrong = [check_trace(states, stages, oracle) for states, stages, _ in checks]
            require(first_wrong == [arm[key] for _, _, key in checks], "B330 first failing stage changed")
            factor = 1 if i == 0 else inverse
            scale = pow(inverse, i+1, T) if i else 1
            for states, level, tag in ((common[:-2], 1, factor), (common[-2:], 1, scale),
                    (low, 0, scale*drop % T), (high[:-1], 1, scale), (high[-1:], 0, scale*drop % T)):
                for row in states:
                    degree = 2 if row["name"].startswith("first_tensor/") or row["name"] == "cross_tensor" else 1
                    require((row["level"], row["degree"], row["scale_mod_t"]) == (level, degree, tag),
                            "B330 stage metadata changed")
            if archived:
                require(first_wrong[0] == ("first_tensor/0/0" if i else "head_fold/0/0")
                        and low[-1]["wrong_lanes"] == high[-1]["wrong_lanes"] == N, "B330 archived failures changed")
            result[name] = {"first_failing_stages": first_wrong,
                            "qualified_low": not any(first_wrong[:2]),
                            "qualified_high": not (first_wrong[0] or first_wrong[2])}
        outcomes.append(result)
    return outcomes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, help="check a fresh diagnostic result without requiring historical failures")
    args = parser.parse_args()
    path = args.receipt or RECEIPT
    outcomes = audit(strict_json(path.read_bytes()), archived=args.receipt is None)
    qualifiers = [(name, order) for name in outcomes[0] for order in ("qualified_low", "qualified_high")
                  if all(draw[name][order] for draw in outcomes)]
    print(f"Verified {path} against exact F40 lane targets. Qualified paired schedules: {qualifiers}")


if __name__ == "__main__":
    main()
