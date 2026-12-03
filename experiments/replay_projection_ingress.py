"""Check the B154–157 archived gates, exact witnesses and paired diagnostics."""

from fractions import Fraction
import json
import math
from statistics import median

from experiments.stories_nibble_table_fold import prime64
from experiments.stories_projection_ingress import (
    B089, B132, B152, BENCH, FIELD, GATE, ROOT, SOURCE, digest, exact_sticky_witness,
    integer_gain, plateau,
)
from experiments.stories_round_free_f30_grid import affine_table


F20 = BENCH / "batch-154-projection-fixture.json"
F14 = BENCH / "batch-157-f14-projection-fixture.json"
WIDE, SPLIT, DIRECT = "exact_wide_f40", "centered_split_f26", "direct_f28"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(name):
    def nonfinite(word):
        raise ValueError(f"invalid JSON number {word} in {name}")

    return json.loads((BENCH / name).read_bytes(), parse_constant=nonfinite)


def header(raw, schema, order, log_n):
    package = ROOT / "experiments/quantized"
    require(raw["schema"] == schema and raw["log_n"] == log_n and len(raw["draws"]) == len(order)
            and raw["order"] == order and raw["unchanged_during_execution"]
            and raw["gomaxprocs"] == 2 and raw["gogc"] == "100" and raw["gomemlimit"] == "2000MiB", "diagnostic run binding")
    require(all(p > 0 and type(p) is int and p % (2 << log_n) == 1 and prime64(p) for p in (*raw["q"], *raw["p"])), "NTT basis")
    require(len(raw["binary_sha256"]) == 64 and all((package / k).is_file() and digest(package / k) == h
            for k, h in raw["source_sha256"].items()), "archived executable source binding")
    for names, block in zip(order, raw["draws"], strict=True):
        require([x["arm"] for x in block["arms"]] == names, "changed execution order")


def projection_receipt(mode):
    raw = read(f"batch-154-projection-{mode}-raw.json")
    order = [["prepared", "composed"], ["composed", "prepared"]] * 2
    if mode == "pilot":
        order = order[:1]
    header(raw, "mollu/batch-154/projection-ingress/v1", order, 14)
    require(raw["mode"] == mode and raw["archive_sha256"] == digest(B089) and raw["roster_sha256"] == digest(B132)
            and raw["fixture_sha256"] == digest(F20) and raw["slots"] == 8192 and raw["output_gate"], "CKKS fixture and gate")
    for block in raw["draws"]:
        require(block["deployed_common_key_bank"]["bytes"] > 0 and len(block["galois_keys"]) == 6, "CKKS common bank")
        for arm in block["arms"]:
            composed = arm["arm"] == "composed"
            for label in ("warmup", "packet"):
                p = arm[label]
                g, out = p["gap_diagnostic"], p["reply"][0]
                require(p["output_gate"] and p["input_unchanged"] and p["online_process_cpu_ns"] > 0, "CKKS sample failed")
                require(g["slots_checked"] == 8192 and g["degree"] == 1 and g["level"] == 7 and 0 <= g["max_complex_error"] <= 1e-5, "normalized complex gap")
                require(out["slots_checked"] == 1024 and p["checked_output_scalars"] == 2048 and out["degree"] == 1
                        and out["level"] == 0 and out["log2_scale"] == 34 and p["declared_head_coordinate"] == 0
                        and 0 <= p["max_component_error"] <= float(GATE), "CKKS output layout and gate")
                rotations = [event["method"] for event in p["operations"] if event["method"].startswith("rotate_")]
                expected = ["rotate_256", "rotate_512", "rotate_1024"] if composed else []
                require(rotations == expected + ["rotate_32", "rotate_64", "rotate_128"], "unexpected CKKS rotation order")
                require(len(p["request"]) == (5 if composed else 3) and (p["dot_process_cpu_ns"] > 0) == composed, "CKKS input boundary")
    return raw


def exact_feature(witness, table):
    target = Fraction(float.fromhex(witness["target_binary64"]))
    terms = witness["integer_inputs"]
    require(len(terms) == 8, "wrong number of output heads")
    expected = sum(((1 << 16) + integer_gain(w, table)) * u + ((1 << 16) - integer_gain(w, table)) * v for w, u, v in terms)
    error = abs(Fraction(expected, 1 << 30) - target)
    require(witness["numerator"] == expected and witness["exact_error"] == str(error), "exact feature witness")
    return error


def split_coordinate(coordinate, bits):
    base = 1 << bits
    raw = omitted = exact = 0
    for q, k0, k1 in zip(coordinate["query_f20"], coordinate["previous_key_f20"], coordinate["current_key_f20"], strict=True):
        qh, k0h, k1h = ((x + base // 2) // base for x in (q, k0, k1))
        ql, k0l, k1l = (q - base * qh, k0 - base * k0h, k1 - base * k1h)
        raw += qh * (k0 - k1) + ql * (k0h - k1h)
        exact += q * (k0 - k1)
        omitted += ql * (k0l - k1l)
    word = base * raw
    require(exact == word + omitted and coordinate["exact_f40"] == exact and coordinate["approx_f40"] == word
            and coordinate["omitted_ll"] == omitted and coordinate["retained_scale_word"] == raw
            and coordinate["approx_beta"] == word // (1 << 37) and coordinate["approx_rounded"] == round(Fraction(word, 1 << 31)), "split identity witness")
    return word


def finite_receipts(table):
    coarse = read("batch-155-coarse-ingress-grid.json")
    require(coarse["source_sha256"] == digest(SOURCE) and coarse["b089_sha256"] == digest(B089)
            and coarse["b152_sha256"] == digest(B152) and coarse["field"] == FIELD and coarse["chosen"] is None
            and coarse["sticky_counterexample"] == exact_sticky_witness(table), "coarse grid binding and sticky collision")
    for row in coarse["profiles"]:
        error = exact_feature(row["worst_feature"], table)
        require(row["features"] == 512**2 * 64 and (error > GATE) == (row["failures"] > 0)
                and row["max_error_outward"] == math.nextafter(float(error), math.inf)
                and row["fits_centered_field"] == (2 * max(map(abs, row["unscaled_gap_range"])) < FIELD), "coarse exact peak and width")
    for row, witness in zip(coarse["profiles"][1:3], coarse["scalar_field_depth_witnesses"], strict=True):
        require(prime64(witness["field"]) and witness == plateau(row["operand_fraction_bits"], *row["unscaled_gap_range"], witness["field"], table), "coarse raw scalar plateau")
    raw = read("batch-156-centered-split-grid.json")
    require(raw["source_sha256"] == digest(ROOT / "experiments/stories_centered_split_grid.py")
            and all(digest(ROOT / name) == h for name, h in raw["dependencies"].items()), "independent split grid sources")
    for row in raw["profiles"]:
        b = row["centered_split_bits"]
        require(row["total_features"] == 512**2 * 64 and row["feature_gate_failures"] == 0
                and row["raw_gap_fits_centered_field"] and row["output_fits_centered_field"], "finite split profile failed")
        require([split_coordinate(row[k], b) >> b for k in ("gap_minimum", "gap_maximum")] == row["raw_gap_range"], "split centered gap witnesses")
        for k in ("output_minimum", "output_maximum", "worst_feature"):
            witness = row[k]
            aligned = [[split_coordinate(h, b), h["u_f13"], h["v_f13"]] for h in witness["per_head"]]
            error = exact_feature({**witness, "integer_inputs": aligned}, table)
            if k == "worst_feature":
                require(error <= GATE and row["max_outward_feature_error"] == math.nextafter(float(error), math.inf), "archived centered split worst feature")
        witness = row["plateau_if_raw_interval_is_injective"]
        start, end = (witness[k] for k in ("unscaled_first_root", "unscaled_last_root"))
        b0, b1 = (w >> (37 - b) for w in (start, end))
        require(0 <= start <= end < FIELD and end == row["raw_gap_range"][1] and all(table[x+256] == (65536, 0) for x in range(b0, b1 + 1))
                and integer_gain(0, table) != 65536 and end - start + 1 == witness["roots_and_minimum_degree"]
                and (end - start).bit_length() == witness["minimum_product_depth"], "split scalar exact plateau scope")
    return coarse, raw


def bgv_receipt(batch, mode, log_n, order):
    if batch == 156:
        raw = read(f"batch-156-centered-split-{mode}-raw.json")
        header(raw, "mollu/batch-156/centered-split-dot/v1", order, log_n)
        require(raw["fixture_sha256"] == digest(F20) and raw["mode"] == mode and raw["output_gate"], "split encrypted fixture binding")
    else:
        raw = read("batch-157-two-limb-gap-raw.json")
        header(raw, "mollu/batch-157/two-limb-gap/v1", order, log_n)
        require(raw["f20_sha256"] == digest(F20) and raw["f14_sha256"] == digest(F14) and len(raw["q"]) == 2, "two-limb fixture binding")
    for block in raw["draws"]:
        for arm in block["arms"]:
            t = arm["t"]
            require(prime64(t) and t % (2 << log_n) == 1 and len(arm["rotations"]) == (4 if arm["arm"] == SPLIT else 3), "gap profile or geometry mismatch")
            for kind in ("warmup", "packet"):
                p = arm[kind]
                require(p["gate"] and p["input_unchanged"] and "first_bad_step" not in p and p["checked_slots"] == 1 << log_n
                        and p["scale"] == 1 and p["level"] == len(raw["q"]) - 2
                        and -t//2 <= p["decoded_centered_range"][0] <= p["decoded_centered_range"][1] <= t//2
                        and p["online_process_cpu_ns"] > 0 and len(p["request"]) == 3, "recorded encrypted gap gate")
    return raw


def summary(raw, a, b):
    samples, wire = [], {}
    for i, block in enumerate(raw["draws"], 1):
        arms = {arm["arm"]: arm for arm in block["arms"]}
        ns = [arms[side]["packet"]["online_process_cpu_ns"] for side in (a, b)]
        samples.append({"key": i, "order": raw["order"][i-1], "cpu_ns": ns, "candidate_over_control": ns[1] / ns[0]})
        for side in (a, b):
            packet = arms[side]["packet"]
            reply = packet["reply"]
            size = reply[0]["wire"]["bytes"] if isinstance(reply, list) else reply["bytes"]
            sizes = {"request": sum(x["bytes"] for x in packet["request"]), "reply": size,
                     "serialized_bank": arms[side].get("serialized_active_bank", block.get("deployed_common_key_bank"))["bytes"]}
            require(wire.get(side, sizes) == sizes, "varied payload geometry")
            wire[side] = sizes
    return {"control": a, "candidate": b, "process_cpu_ns_medians": [median(x["cpu_ns"][i] for x in samples) for i in range(2)],
            "median_of_paired_cpu_ratios": median(s["candidate_over_control"] for s in samples), "samples": samples, "native_serialized_bytes": wire}


def main():
    projection = projection_receipt("diagnostic")
    projection_receipt("pilot")
    table = affine_table(replay=True)
    coarse, _ = finite_receipts(table)
    order = [[WIDE, SPLIT], [SPLIT, WIDE]] * 2
    bgv_receipt(156, "small", 10, order[:1])
    split = bgv_receipt(156, "diagnostic", 14, order)
    compact = bgv_receipt(157, "diagnostic", 14, [[WIDE, SPLIT, DIRECT], [SPLIT, DIRECT, WIDE], [DIRECT, WIDE, SPLIT]])
    profile = coarse["profiles"][-1]
    lo, hi = profile["unscaled_gap_range"]
    step = 2 << compact["log_n"]
    first = ((2 * max(abs(lo), abs(hi)) + step - 1) // step) * step + 1
    while not prime64(first):
        first += step
    require(first == compact["draws"][0]["arms"][0]["t"], "wide field is not the first admissible splitting prime")
    result = {"schema": "mollu/batches-154-157/projection-ingress-replay/v1", "timing_eligibility": "diagnostic",
              "ckks": summary(projection, "prepared", "composed"), "matched_bgv_q2": summary(split, WIDE, SPLIT),
              "matched_bgv_q1_split": summary(compact, WIDE, SPLIT), "matched_bgv_q1_direct_f14": summary(compact, WIDE, DIRECT),
              "exact_wide_scalar_depth_witness": plateau(20, lo, hi, first, table)}
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
