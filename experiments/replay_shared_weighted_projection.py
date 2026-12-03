"""Replay the B168 exact Chebyshev plan and recorded native outcomes."""

from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from statistics import median
import struct

from experiments.replay_projection_ingress import require
from experiments.replay_weighted_projection import load
from experiments.stories_projection_ingress import BENCH, ROOT, digest


COMPOSED = "composed"
SHARED = "shared_weighted"
PILOT = "batch-168-shared-weighted-pilot-raw.json"
COMPARISON = "batch-168-shared-weighted-comparison-raw.json"
PRODUCTS = {COMPOSED: 15, SHARED: 16}
RESCALES = {COMPOSED: 16, SHARED: 15}
ROTATIONS = [32, 64, 128, 256, 512, 1024]
ARCHIVED_SOURCE = "stories_shared_weighted_projection_test.go"
ARCHIVED_DIGEST = "64e773b44802e1540a8b5f9e61e825653b21a50e903055c7a8a0013b34bd10a6"


def cut(row, degree):
    low, high = row[:degree], [Fraction(0)] * (len(row) - degree)
    high[0] = row[degree]
    for i in range(degree + 1, len(row)):
        high[i - degree] = 2 * row[i]
        low[2 * degree - i] -= row[i]
    return low, high


def add(a, b):
    out = [Fraction(0)] * max(len(a), len(b))
    for row in (a, b):
        for i, c in enumerate(row):
            out[i] += c
    return out


def multiply(a, b):
    out = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, v in enumerate(a):
        for j, w in enumerate(b):
            out[i + j] += v * w
    return out


def exact_blocks():
    raw = json.loads((BENCH / "batch-089-two-token-lut.json").read_bytes())["selected_ckks"]
    digest_coeffs = hashlib.sha256(b"".join(struct.pack("<d", c) for row in raw["coefficients"] for c in row)).hexdigest()
    require(digest_coeffs == raw["coefficients_sha256_f64le"], "P47 coefficient hash")
    # Convert each split to the ordinary power basis to verify the
    # reconstructed identity independently of its Chebyshev construction.
    cheb = [[1], [0, 1]]
    for _ in range(2, 48):
        cheb.append(add([0] + [2 * c for c in cheb[-1]], [-c for c in cheb[-2]]))

    def monomials(row):
        out = [Fraction(0)]
        for j, c in enumerate(row):
            out = add(out, [c * t for t in cheb[j]])
        return out

    rows = []
    for coefficients, rho in zip(raw["coefficients"], raw["radii"], strict=True):
        frozen = list(map(Fraction, coefficients))
        low, high = cut(frozen, 32)
        ll, lh = cut(low, 16)
        baby = [leaf for pair in (ll, lh, high) for leaf in cut(pair, 8)]
        require(len(baby) == 6 and all(len(leaf) == 8 and not any(leaf[::2]) for leaf in baby), "baby support")
        pairs = [add(monomials(baby[i]), multiply(cheb[8], monomials(baby[i+1]))) for i in (0, 2, 4)]
        result = add(add(pairs[0], multiply(cheb[16], pairs[1])), multiply(cheb[32], pairs[2]))
        require(result == monomials(frozen), "monomial reconstruction")
        rows.append({"radius": rho, "baby_odd_coefficients": [[str(c) for c in leaf[1::2]] for leaf in baby]})
    return {"source_coefficient_sha256": digest_coeffs, "rows": rows}


def check_arm(arm, q):
    name = arm["arm"]
    delta = int(name == SHARED)
    caps = [8-delta, 0, 0, 0, 7-delta, 7-delta, 7-delta]
    require(name in PRODUCTS and arm["input_caps"] == [8-delta]*3 + [1+delta]*2
            and arm["switch_caps"] == caps and arm["q"] == q[:9-delta]
            and arm["key_coefficient_bytes"] == [262144*(n+1)*(n+2) for n in caps], "actual shape")
    for trial in ("warmup", "packet"):
        row = arm[trial]
        require(row["output_gate"] and row["input_unchanged"] and row["checked_output_scalars"] == 2048
                and len(row["request"]) == 5 and len(row["reply"]) == 1
                and 0 <= row["max_component_error"] <= 1/2000, "B154 application gate")
        require([r["name"] for r in row["request"]] == ["query", "previous_key", "current_key", "previous_value", "current_value"],
                "requested clear operands")
        gap, out = row["gap_diagnostic"], row["reply"][0]
        require(gap["level"] == 7-delta and gap["slots_checked"] == 8192 and gap["degree"] == 1
                and 0 <= gap["max_complex_error"] <= 1e-5, "gap gate")
        require(out["level"] == 0 and out["log2_scale"] == 34 and out["degree"] == 1
                and out["slots_checked"] == 1024 and out["wire"]["bytes"] == 262462, "projection output contract")
        counts = Counter(op["method"] for op in row["operations"])
        ct_products = sum(op["method"] in ("mul_relin", "mul_raw") and "right_level" in op for op in row["operations"])
        require(ct_products == PRODUCTS[name] and counts["rescale"] == RESCALES[name]
                and counts["coefficient_mul_then_add"] == 24 and counts["t16_integer_scale_raise"] == delta
                and counts["relin"] == 3+delta and all(counts[f"rotate_{r}"] == 1 for r in ROTATIONS),
                "native trace counts")
    row = arm["packet"]
    value = {key: row[metric] for key, metric in {
        "cpu_ns": "online_process_cpu_ns", "wall_ns": "online_wall_ns", "dot_cpu_ns": "dot_process_cpu_ns",
        "tail_cpu_ns": "tail_process_cpu_ns", "allocated_bytes": "online_allocated_bytes",
        "gc_cycles": "online_gc_cycles", "max_component_error": "max_component_error",
    }.items()}
    return value | {"ct_products": PRODUCTS[name], "rescales": RESCALES[name],
                    "serialized_key_bytes": arm["key_bank"]["bytes"], "key_coefficient_bytes": sum(arm["key_coefficient_bytes"]),
                    "request_bytes": sum(v["bytes"] for v in row["request"]), "reply_bytes": row["reply"][0]["wire"]["bytes"],
                    "warmup_max_component_error": arm["warmup"]["max_component_error"]}


def check_pilot(pilot):
    stages = {}
    for sample in ("warmup", "packet"):
        diagnostics = pilot[sample]["stage_diagnostics"]
        require(set(diagnostics) == {"t16", "t32", "low", "high", "weighted_high"}, "pilot stage roster")
        for name, level in (("t16", 2), ("t32", 1), ("low", 1), ("high", 2), ("weighted_high", 1)):
            row = diagnostics[name]
            require(row["level"] == level and row["slots_checked"] == 8192 and row["degree"] == 1
                    and math.isfinite(row["max_complex_error"]), f"pilot stage {name}")
        stages[sample] = {name: row["max_complex_error"] for name, row in diagnostics.items()}
    return stages


def main():
    # The active kernel can accept a different output base. Check the
    # exact noncompiled timed leaf when replaying the frozen B168 runs.
    frozen_leaf = ROOT / "experiments/quantized/testdata/b168" / ARCHIVED_SOURCE
    require(digest(frozen_leaf) == ARCHIVED_DIGEST, "changed frozen B168 source leaf")
    leaves = {ARCHIVED_SOURCE: frozen_leaf}
    pilot = load(PILOT, archived_source_leaves=leaves)
    comparison = load(COMPARISON, archived_source_leaves=leaves)
    base = json.loads((BENCH / "batch-154-projection-diagnostic-raw.json").read_bytes())
    orders = [[COMPOSED, SHARED], [SHARED, COMPOSED]] * 2
    for row in (pilot, comparison):
        codec = row["codec"]
        require(row["schema"] == "mollu/batch-168/shared-weighted-projection/v1"
                and "stories_shared_weighted_projection_test.go" in row["source_sha256"]
                and row["integer_scale_raise"] == 64 and row["p"] == base["p"]
                and codec["codec_gate"] and 0 <= codec["packet_max_scalar_codec_delta"] <= 5e-5
                and 0 <= codec["warmup_max_scalar_codec_delta"] <= 5e-5
                and 0 <= codec["packet_max_scalar_error_to_model"] <= 1/2000
                and 0 <= codec["warmup_max_scalar_error_to_model"] <= 1/2000, "B168 codec and implementation binding")
    require(pilot["mode"] == "pilot" and pilot["order"] == [[SHARED]]
            and [arm["arm"] for arm in pilot["draws"][0]] == [SHARED]
            and comparison["mode"] == "diagnostic" and comparison["order"] == orders
            and comparison["binary_sha256"] == pilot["binary_sha256"]
            and comparison["source_sha256"] == pilot["source_sha256"]
            and comparison["codec"] == pilot["codec"], "campaign binding")
    pilot_arm = pilot["draws"][0][0]
    check_arm(pilot_arm, base["q"])
    paired, relin = [], set()
    for block, order in zip(comparison["draws"], orders, strict=True):
        require([arm["arm"] for arm in block] == order and block[0]["galois_keys"][:3] == block[1]["galois_keys"][:3],
                "execution order or common Q0 keys")
        for arm in block:
            key = arm["relinearization_key"]["sha256"]
            require(key not in relin, "duplicate relinearization material")
            relin.add(key)
        paired.append({"order": order} | {arm["arm"]: check_arm(arm, base["q"]) for arm in block})
    comparisons = {}
    for metric in ("cpu_ns", "wall_ns", "dot_cpu_ns", "tail_cpu_ns", "allocated_bytes"):
        ratios = [Fraction(block[SHARED][metric], block[COMPOSED][metric]) for block in paired]
        differences = [block[SHARED][metric] - block[COMPOSED][metric] for block in paired]
        comparisons[metric] = {"paired_ratios": [str(r) for r in ratios], "paired_median_ratio": str(median(ratios)),
                               "paired_differences": differences, "paired_median_difference": str(median(differences))}
    print(json.dumps({
        "schema": "mollu/batch-168/shared-weighted-projection-replay/v1", "timing": "paired diagnostic",
        "pilot_sha256": digest(BENCH / PILOT), "comparison_sha256": digest(BENCH / COMPARISON),
        "exact": exact_blocks(), "codec": comparison["codec"], "pilot_stage_complex_errors": check_pilot(pilot_arm),
        "paired": paired, "comparisons": comparisons,
    }, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
