"""Replay the paired B176 schedule against the actual B174 prefix."""

from collections import defaultdict
import json
import math

from experiments.replay_attention_successor import key_shape, require
from experiments.stories_projection_ingress import BENCH, ROOT, digest

FOLDS = ("fold_256", "fold_512", "fold_1024")


def replay():
    raw = BENCH / "batch-176-dot-rounding-raw.json"
    pilot = BENCH / "batch-174-paired-first-layer-pilot-raw.json"
    b174, run = (json.loads(p.read_bytes(), parse_constant=lambda c: require(False, c)) for p in (pilot, raw))
    driver = ROOT / "experiments/quantized/stories_dot_rounding_test.go"
    require(run["schema"] == "mollu/batch-176/dot-rounding/v1" and run["pilot_sha256"] == digest(pilot)
            and digest(driver) == run["source_sha256"] and run["q"] == b174["q"][:-1] and run["p"] == b174["p"]
            and run["log_n"] == 15 and run["slots"] == 16384 and run["gomaxprocs"] == 2
            and run["gomemlimit"] == "4000MiB" and run["gogc"] == "100" and len(run["draws"]) == 3
            and len(run["banks"]) == 3, "profile and sources")
    names = {"relinearization", *(f"rotate_{k}" for k in (256, 512, 1024))}
    for bank in run["banks"]:
        require(len(bank) == len(names) and {v["name"] for v in bank} == names, "diagnostic bank closure")
        for key in bank:
            require(key["bytes"] == key_shape(32768, 19, key["name"] != "relinearization")[1], "key cap")
    require(len({k["sha256"] for bank in run["banks"] for k in bank}) == 3*len(names), "fresh realized rows")
    require(len({key["sha256"] for draw in run["draws"] for packet in draw for key in packet["inputs"]}) == 18,
            "unique paired inputs")
    maxima = {arm: defaultdict(float) for arm in ("early", "late")}
    observations = []
    for draw in run["draws"]:
        require(len(draw) == 2, "missing warmup or packet")
        pair = []
        for packet in draw:
            require(len(packet["inputs"]) == 3 and packet["early"][0] == packet["late"][0], "matched input and raw dot")
            for arm, expected in (("early", ("mul_relin", "rescale", *FOLDS)),
                                  ("late", ("mul_relin", *FOLDS, "rescale"))):
                stages = packet[arm]
                require(tuple(s["operation"] for s in stages) == expected, "operation order")
                level = 19
                for s in stages:
                    op, stats = s["operation"], s["against_partial_reference"]
                    if op == "rescale":
                        level -= 1
                    require(stats["level"] == level and stats["checked_complex_slots"] == 16384
                            and all(math.isfinite(value) for value in stats.values())
                            and math.isfinite(s["local_complex_residual"]) and s["local_complex_residual"] >= 0,
                            "partial reference geometry or residual")
                    maxima[arm][op] = max(maxima[arm][op], s["local_complex_residual"])
            early, late = (packet[arm][-1]["against_partial_reference"]["max_complex_error"]
                           for arm in ("early", "late"))
            decision = late <= 1e-5 and late < early
            require(packet["late_improves_and_passes"] == decision, "paired gate")
            pair.append({"early": early, "late": late, "passes": decision})
        observations.append(pair)
    passes = all(p["passes"] for draw in observations for p in draw)
    require(passes == run["admit_late"], "overall gate")
    old_bank = b174["runs"][1]["key_bank"]["bytes"]
    upgraded = 3*(key_shape(32768, 19, True)[1] - key_shape(32768, 18, True)[1])
    return {"schema": "mollu/batch-176/dot-rounding-replay/v1", "source_sha256": digest(raw),
            "passes": passes, "timing": "correctness only", "observations": observations,
            "maximum_local_residual": maxima, "projected_full_layer_bank_bytes": old_bank+upgraded,
            "forecast_serialized_saving_vs_composed": b174["runs"][0]["key_bank"]["bytes"]-old_bank-upgraded}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False))
