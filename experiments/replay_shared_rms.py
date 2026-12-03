"""Replay both B171 chains and separate whole-packet cost from the RMS suffix."""

from fractions import Fraction
import json
from statistics import median

from experiments.replay_attention_successor import CAPS, check_packet, key_shape, require
from experiments.stories_projection_ingress import BENCH, ROOT, digest


CONTROL, CANDIDATE = "composed", "shared_weighted"
ORDERS = [[CONTROL, CANDIDATE], [CANDIDATE, CONTROL]] * 2
COMMON = {"rotation_" + k for k in ("32", "64", "128", "2048", "4096", "-1")}


def rms_source_path(name):
    path = ROOT / "experiments/quantized" / name
    snapshot = path.parent / "testdata/b171/stories_attention_successor_test.go.txt"
    if name == "stories_attention_successor_test.go" and snapshot.is_file():
        return snapshot
    return path


def load(suffix):
    path = BENCH / f"batch-171-shared-rms-{suffix}-raw.json"
    r = json.loads(path.read_bytes(), parse_constant=lambda c: require(False, c))
    fixture = BENCH / "batch-170-residual-rms-fixture.json"
    q = json.loads((BENCH / "batch-170-projected-residual-rms-replay.json").read_bytes())["tuned_q"]
    want = ORDERS[:1] if suffix == "pilot" else ORDERS
    require(r["schema"] == "mollu/batch-171/projected-residual-rms/v1" and r["mode"] == suffix and
            r["fixture_sha256"] == digest(fixture) and r["unchanged_during_execution"] and r["q"] == q
            and r["p"] == [4503599627763713] and r["log_n"] == 14 and r["slots"] == 8192
            and r["gomaxprocs"] == 2 and r["gogc"] == "100" and r["gomemlimit"] == "2000MiB"
            and r["timing_eligibility"] == "diagnostic" and r["order"] == want
            and len(r["runs"]) == 2*len(want) and len(r["common_key_issuance_cpu_ns"]) == len(want), "paired execution binding")
    for name, sha in r["source_sha256"].items():
        require(digest(rms_source_path(name)) == sha, f"changed B171 compiled leaf {name}")
    return r


def arm(run, q):
    weighted = run["arm"] == CANDIDATE
    caps = {k: v-int(weighted and k in {"256", "512", "1024"}) for k, v in CAPS.items()}
    require(run["rotation_caps"] == caps, "wrong prefix key use")
    sizes = {"relinearization": key_shape(16384, 14-int(weighted), False),
             **{f"rotation_{k}": key_shape(16384, v, True) for k, v in caps.items()}}
    require({k["name"]: k["bytes"] for k in run["key_material"]} == {k: v[1] for k, v in sizes.items()}, "serialized shapes")
    bank = 6 + 8*len(caps) + sum(v[1] for v in sizes.values())
    require(run["key_bank"]["bytes"] == bank, "materialized arm bank")
    check_packet(run["warmup"], q, weighted)
    packet = check_packet(run["packet"], q, weighted)
    packet.update(wall_ns=run["packet"]["online_wall_ns"], allocated_bytes=run["packet"]["online_allocated_bytes"],
                  key_bank_bytes=bank, key_coefficient_bytes=sum(v[0] for v in sizes.values()))
    return packet


def blocks(raw):
    result = []
    for i, order in enumerate(raw["order"]):
        pair = raw["runs"][2*i:2*i+2]
        require([r["arm"] for r in pair] == order, "AB/BA order differs from manifest")
        key_rows = [{k["name"]: k for k in r["key_material"] if k["name"] in COMMON} for r in pair]
        require(key_rows[0] == key_rows[1] and len(key_rows[0]) == len(COMMON), "downstream realized keys differ")
        for kind in ("warmup", "packet"):
            left, right = (r[kind] for r in pair)
            require(left["inputs"][-1] == right["inputs"][-1], "encrypted skip differs")
            require(all(a["sha256"] != b["sha256"] for a, b in zip(left["inputs"][:-1], right["inputs"][:-1], strict=True)),
                    "arm-specific issue bank did not change")
        result.append({r["arm"]: arm(r, raw["q"]) for r in pair})
    return result


def replay():
    pilot, diagnostic = load("pilot"), load("diagnostic")
    require(pilot["binary_sha256"] == diagnostic["binary_sha256"] and pilot["source_sha256"] == diagnostic["source_sha256"],
            "changed driver after pilot")
    blocks(pilot)
    paired = blocks(diagnostic)
    runs = [*diagnostic["runs"], *pilot["runs"]]
    require(len({r["key_bank"]["sha256"] for r in runs}) == len(runs), "key bank reused")
    ratios = [Fraction(row[CANDIDATE]["online_cpu_ns"], row[CONTROL]["online_cpu_ns"]) for row in paired]
    differences = [row[CANDIDATE]["online_cpu_ns"]-row[CONTROL]["online_cpu_ns"] for row in paired]
    return {"schema": "mollu/batch-171/shared-rms-replay/v1", "timing": "paired diagnostic",
            "order": ORDERS, "paired": paired, "cpu_ratios": [str(x) for x in ratios], "median_cpu_ratio": str(median(ratios)),
            "median_cpu_difference_ns": median(differences), "median_ratios_by_first_arm": {
                CONTROL: str(median(ratios[::2])), CANDIDATE: str(median(ratios[1::2]))},
            "passes_diagnostic_target": all(d < 0 for d in differences) and median(ratios) <= Fraction(19, 20)}


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False))
