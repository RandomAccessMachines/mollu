"""Check B330 native receipt against a separate integer slot reference."""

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
    for shift in (32, 64, 128, 256, 512, 1024):
        values = [a+values[(q+shift) % 4096 + (q//4096)*4096] for q, a in enumerate(values)]
        compiled[f"low_fold/{shift}"] = compiled[f"high_fold/{shift}"] = values
    compiled["high_final_drop"] = values
    return {name: [word % T for word in values] for name, values in compiled.items()}


def check_record(record, oracle):
    target = oracle[record["name"]]
    wrong = record["wrong_lanes"]
    require(record["lanes"] == len(target) == N, "B330 physical slot count")
    if wrong:
        idx, got, want = record["first_wrong_lane"]
        require(want == target[idx] and got != want and wrong <= N and record["wrong_phase_coefficients_mod_t"] > 0,
                "B330 first wrong word differs from independent target")
    else:
        expect = sha256(b"".join(pack("<q", word) for word in target)).hexdigest()
        require(expect == record["field_sha256"] and record["first_wrong_lane"] is None
                and record["wrong_phase_coefficients_mod_t"] == 0, "B330 passing ciphertext disagrees with oracle")


def main():
    receipt = strict_json(RECEIPT.read_bytes())
    require(receipt["schema"] == "mollu/batch-330/native-tensor/v1" and receipt["n"] == N and receipt["t"] == T,
            "B330 receipt contract")
    q, d, p, _, _ = b326.POINTS[N]
    require(receipt["q"] == [q, d] and receipt["p"] == [p] and len(receipt["draws"]) == 2, "B330 basis or sample count")
    inverse = pow(-q*d, -1, T)
    require(receipt["invariant_scale_factor"] == inverse and receipt["drop_scale_factor"] == pow(d, -1, T),
            "B330 stock modular scales")
    require(len(receipt["ring_qmul"]) == 2 and all(b326.prime64(x) and x % (2*N) == 1
            for x in receipt["ring_qmul"]), "B330 exact multiplication basis")
    oracle = expected_words()
    for draw in receipt["draws"]:
        require(len(draw["input_stages"]) == 14 and all(not s["wrong_lanes"] for s in draw["input_stages"]),
                "B330 input correctness")
        for state in draw["input_stages"]:
            check_record(state, oracle)
        for i, (arm, name, first_wrong) in enumerate(zip(draw["arms"],
                ("ordinary/ordinary", "invariant/ordinary", "invariant/invariant"),
                ("head_fold/0/0", "first_tensor/0/0", "first_tensor/0/0"), strict=True)):
            require(arm["name"] == name and next(s["name"] for s in arm["stages"] if s["wrong_lanes"])
                    == arm["first_wrong_common_stage"] == first_wrong, "B330 first failing stage changed")
            factor = 1 if i == 0 else inverse
            scale = pow(inverse, i+1, T) if i else 1
            for states, level, tag in ((arm["stages"][:-2], 1, factor), (arm["stages"][-2:], 1, scale),
                    (arm["drop_then_fold"], 0, scale*pow(d, -1, T) % T),
                    (arm["fold_then_drop"][:-1], 1, scale),
                    (arm["fold_then_drop"][-1:], 0, scale*pow(d, -1, T) % T)):
                for row in states:
                    require(row["level"] == level and row["scale_mod_t"] == tag, "B330 stage level or scale changed")
                    check_record(row, oracle)
            require(all(arm[key][-1]["wrong_lanes"] == N for key in ("drop_then_fold", "fold_then_drop")),
                    "B330 archived final gates")
    print(f"Verified {RECEIPT.relative_to(ROOT)} against exact F40 lane targets")


if __name__ == "__main__":
    main()
