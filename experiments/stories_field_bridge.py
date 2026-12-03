"""Exact phase, geometry and performance replay for Batches 123–128."""

import argparse
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from experiments.stories_categorical_cubic import (
    B102,
    ROOT,
    archived,
    emit,
    folded_words,
)
from experiments.stories_digit_lookup import SOURCES, TORUS, centered, digest
from experiments.stories_prepared_cubic import row_at_address
from experiments.stories_server_gap import PROBES


Q, P, N = 70368744210433, 4398046150657, 8192
FIELDS = ((113, 257), (257, 641))
ROSTER = PROBES + ("model:349:472:3", "limit:-4864")
BASE_SOURCES = SOURCES + (
    "stories_small_field_test.go",
    "stories_torus_residue_bridge_test.go",
    "stories_server_gap_test.go",
    "stories_guarded_cubic_test.go",
    "stories_ffn_field_jet_test.go",
)
FILES = {
    123: "small-field-products",
    124: "bundled-fields",
    126: "field-operators",
    127: "prepared-field-value",
    128: "deep-field-value",
}
SOURCE_ADDITIONS = {
    123: (),
    124: ("stories_bundled_fields_test.go",),
    126: ("stories_bundled_fields_test.go", "stories_field_operators_test.go"),
    127: (
        "stories_bundled_fields_test.go",
        "stories_field_operators_test.go",
        "stories_field_value_dot_test.go",
        "stories_modular_value_test.go",
    ),
}
SOURCE_ADDITIONS[128] = SOURCE_ADDITIONS[127] + ("stories_deep_value_fold_test.go",)
VALUES = ROOT / "benchmarks/batch-109-modular-value-fixture.json"
DEEP_TOKENS = ((259, 421), (423, 111), (416, 457), (346, 62))
BLIND, DEEP, SWITCH, RGSW = 123_863_080, 206_438_440, 262_240, 524_480


def nearest(n, d):
    return (2 * n + d) // (2 * d)


def field_decode(phase, scale, p):
    return (centered(p * phase, Q) * pow(scale, -1, p)) % p


def key_inventory(batch):
    if batch == 123:
        gals = [pow(5, 1 << i, 2 * N) for i in range(12)] + [2 * N - 1]
        return [
            ("blind-rotation", 0, BLIND),
            ("ring-switch", 0, SWITCH),
            ("relinearization", 0, SWITCH),
        ] + [("trace", g, 262256) for g in gals]
    if batch == 124:
        return [
            ("ring-switch", 0, SWITCH),
            ("relinearization", 0, SWITCH),
            ("blind-rotation", 0, BLIND),
            ("blind-rotation", 1, DEEP),
        ]
    if batch == 126:
        return [
            ("ring-switch", 0, SWITCH),
            ("relinearization", 0, SWITCH),
            ("blind-rotation", 0, BLIND),
        ]
    if batch == 128:
        return [
            ("ring-switch", 0, SWITCH),
            ("blind-rotation", 0, BLIND),
            ("blind-rotation", 1, DEEP),
        ]
    return [("blind-rotation", 0, BLIND), ("ring-switch", 0, SWITCH)]


def check_keys(keys, expected, seen):
    if [
        (k["name"], k.get("galois_element", 0), k["serialized_bytes"]) for k in keys
    ] != expected:
        raise ValueError("detached serialized material inventory")
    for key in keys:
        add_hash(key["sha256"], seen)


def add_hash(fingerprint, seen):
    if (
        len(fingerprint) != 64
        or any(c not in "0123456789abcdef" for c in fingerprint)
        or fingerprint in seen
    ):
        raise ValueError("bad or repeated material fingerprint")
    seen.add(fingerprint)


def check_stage(s, scale, p, wants, mode):
    if mode == "slots":
        count, errors = s["checked_slots"], s["slot_mismatches"]
        phases, decoded = [s["phase_at_zero"]], [s["decoded_at_zero"]]
        peak = s["peak_coefficient_residual"]
        err = centered(phases[0] * p - centered(scale * wants[0], p), Q)
        if err != s["centered_residual_at_zero"] or abs(err) > peak:
            raise ValueError("invalid centered slot-mode phase diagnostic")
        if errors == 0 and field_decode(phases[0], scale, p) != wants[0]:
            raise ValueError("constant phase cannot have all matching slots")
    elif mode == "poly":
        count, errors = s["checked_coefficients"], s["coefficient_mismatches"]
        phases, decoded = s["selected_phases"], s["selected_coefficients"]
        peak = s["peak_phase_residual"]
        if sum(x != y for x, y in zip(decoded, wants, strict=True)) > errors:
            raise ValueError("coefficient mismatch count smaller than checked samples")
        if any(
            abs(centered(x * p - centered(scale * y, p), Q)) > peak
            for x, y in zip(phases, wants, strict=True)
        ):
            raise ValueError("invalid coefficient-mode peak diagnostic")
    else:
        count, errors, peak = N, 0, 0
        phases, decoded = s["phases"], s["words"]
    if (
        s["scale"] != scale
        or s["level"] != 0
        or s.get("degree", 1) != 1
        or count != N
        or not 0 <= errors <= N
        or not 0 <= peak <= Q // 2
        or any(not 0 <= x < Q for x in phases)
        or any(not 0 <= x < p for x in decoded)
    ):
        raise ValueError("wrong field operation geometry")
    if mode != "slots" and [field_decode(x, scale, p) for x in phases] != decoded:
        raise ValueError(
            "coefficient decode disagrees with independent centered arithmetic"
        )
    return errors, sum(x != y for x, y in zip(decoded, wants, strict=True)), peak


def check_base(path, batch, binary, fixture):
    def reject_nonfinite(token):
        raise ValueError(f"nonfinite receipt value {token}")

    f = json.loads(path.read_bytes(), parse_constant=reject_nonfinite)
    sources = BASE_SOURCES + SOURCE_ADDITIONS[batch]
    if (
        f["schema"] != f"mollu/batch-{batch}/{FILES[batch]}/v1"
        or f["fixture_sha256"] != digest(fixture)
        or f["sources_sha256"]
        != {s: digest(ROOT / "experiments/quantized" / s) for s in sources}
        or len(f["binary_sha256"]) != 64
        or (binary is not None and f["binary_sha256"] != digest(binary))
        or (f["gomaxprocs"], f["gogc"], f["gomemlimit"]) != (2, "100", "2000MiB")
        or [d["draw"] for d in f["draws"]] != [0, 1]
    ):
        raise ValueError("bad source, environment or artifact binding")
    params = {"q": Q, "aux": P, "source_degree": 2048, "target_degree": 8192}
    if batch == 123:
        params.update(source_gadget_bits=11, source_gadget_digits=3)
    elif batch in (127, 128):
        params.update(
            fields=list(FIELDS[0]),
            feature_indices=[0, 20, 37, 52],
            values_sha256=digest(VALUES),
        )
        if batch == 128:
            params.update(gadget_base_bits=[11, 9], gadget_digits=[3, 5])
    else:
        params.update(fields=list(map(list, FIELDS)))
    if params != f["parameters"]:
        raise ValueError("modified source or target arithmetic")
    return f


def at_probe(probe, roster, table, words, seen):
    word, a = words[roster], probe["address"]
    g = round(Fraction(word, 1 << 31))
    if (
        probe["label"] != roster
        or probe["gap_word"] != word
        or probe["gap_integer"] != g
        or not -1024 <= a < 1024
    ):
        raise ValueError("changed or incorrectly anchored probe")
    add_hash(probe["input_sha256"], seen)
    return g, row_at_address(table, a), abs(a - (word >> 35))


def replay_small(f, table, words, seen):
    specs = (
        ("b108", 786433, 1 << 18),
        ("small_dyadic", 65537, 1 << 16),
        ("small_split", 65537, 1 << 16),
        ("field_rounded", 65537, 0),
    )
    samples = [[] for _ in specs]
    for d in f["draws"]:
        for i, (row, label) in enumerate(zip(d["probes"], ROSTER, strict=True)):
            g, coeffs, drift = at_probe(row, label, table, words, seen)
            w = coeffs[1]
            if row["table_coefficient"] != w or row["first_arm"] != (d["draw"] + i) % 4:
                raise ValueError("small field target or timing order changed")
            for records, arm, (name, p, t) in zip(
                samples, row["arms"], specs, strict=True
            ):
                if (
                    name != arm["name"]
                    or min(
                        *(
                            arm[k]
                            for k in (
                                "lookup_cpu_ns",
                                "transport_cpu_ns",
                                "product_cpu_ns",
                                "fresh_product_cpu_ns",
                                "online_wall_ns",
                            )
                        )
                    )
                    <= 0
                ):
                    raise ValueError("invalid small-field control or timing")
                lam = (p - 1) // t if t else 1
                s = -Q * lam % p
                widths = [w]
                if name == "small_split":
                    canonical_sign = -1 if row["address"] < 0 else 1
                    high = (canonical_sign * w + 16384) // 32768
                    widths = [w - canonical_sign * 32768 * high, canonical_sign * high]
                for wpart, lane in zip(widths, arm["lanes"], strict=True):
                    payload = (
                        (wpart * (TORUS // t) % TORUS)
                        if t
                        else nearest(TORUS * (wpart % p), p) % TORUS
                    )
                    if (
                        lane["word"] != wpart
                        or lane["lut_word"] != payload
                        or not 0 <= lane["torus_phase"] < TORUS
                        or not 0 <= lane["raised_phase"] < Q
                    ):
                        raise ValueError("incorrect torus table or transport phase")
                    check_stage(lane["projected"], s, p, [wpart % p], "slots")
                if name == "small_split":
                    lo, hi = [
                        part["projected"]["phase_at_zero"] for part in arm["lanes"]
                    ]
                    if (
                        arm["terminal"]["phase_at_zero"] != (2 * lo - hi) % Q
                        or arm["naive_terminal"]["phase_at_zero"]
                        != (lo + 32768 * hi) % Q
                    ):
                        raise ValueError(
                            "allocating operation changed split scale arithmetic"
                        )
                    check_stage(arm["naive_terminal"], s, p, [w % p], "slots")
                    check_stage(arm["naive_product"], s, p, [w * g % p], "slots")
                    s = 2 * s % p
                check_stage(arm["gap"], -Q % p, p, [g % p], "slots")
                for key, want in (
                    ("terminal", w),
                    ("product", w * g),
                    ("fresh_terminal", w),
                    ("fresh_product", w * g),
                ):
                    check_stage(arm[key], s, p, [want % p], "slots")
                records.append((arm, drift))
    return [
        {
            "arm": spec[0],
            "probes": len(phas),
            "peak_displacement": max(d for r, d in phas),
            "median_online_cpu_ns": median(
                a["lookup_cpu_ns"] + a["transport_cpu_ns"] + a["product_cpu_ns"]
                for a, _ in phas
            ),
            "naive_join_passes": sum(
                r.get("naive_terminal", {}).get("slot_mismatches", 1) == 0
                for r, _ in phas
            ),
            **{
                stage: {
                    "passes": sum(a[stage]["slot_mismatches"] == 0 for a, _ in phas),
                    "peak_residual": max(
                        a[stage]["peak_coefficient_residual"] for a, _ in phas
                    ),
                }
                for stage in ("terminal", "product", "fresh_terminal", "fresh_product")
            },
        }
        for spec, phas in zip(specs, samples, strict=True)
    ]


def replay_bundles(f, batch, table, words, seen):
    modes = (
        ("separate", "bundle", "bundle_deep")
        if batch == 124
        else ("separate", "bundle")
    )
    samples = {(pair, mode): [] for pair in FIELDS for mode in modes}
    for draw in f["draws"]:
        for i, (probe, label) in enumerate(zip(draw["probes"], ROSTER, strict=True)):
            g, c, drift = at_probe(probe, label, table, words, seen)
            first = [((draw["draw"] + i + j) % len(modes)) for j in range(2)]
            if probe["first_arm" if batch == 124 else "first_bridge"] != first:
                raise ValueError("changed bundled measurement order")
            if batch == 126:
                if probe["first_operator"] != [
                    (draw["draw"] + i + j) % 3 for j in range(2)
                ]:
                    raise ValueError("changed operator order")
                inventory = [("common-rgsw", 0, RGSW)] + [
                    ("field-rgsw", p, RGSW) for p in (113, 257, 641)
                ]
                check_keys(probe["gadget_inputs"], inventory, seen)
            for pair, cohort in zip(FIELDS, probe["cohorts"], strict=True):
                B = pair[0] * pair[1]
                for mode, arm in zip(modes, cohort, strict=True):
                    n = 4 if mode == "separate" else 2
                    if (
                        arm["mode"] != mode
                        or arm["rotations"] != n
                        or arm.get("ring_switches", n) != n
                    ):
                        raise ValueError("wrong deployed operation count")
                    error = {
                        name: 0
                        for name in (
                            ("lifted", "product", "fresh_product")
                            if batch == 124
                            else ("lifted", "public", "standard", "rgsw", "common")
                        )
                    }
                    lead = dict(error)
                    reads = []
                    for (p, k), row in zip(
                        ((p, k) for p in pair for k in (0, 1)),
                        arm["sides" if batch == 124 else "rows"],
                        strict=True,
                    ):
                        if row["field"] != p or row["tile"] != k:
                            raise ValueError("wrong field order or selected tile")
                        s = -Q % p
                        u = [x % p for x in c[2 * k : 2 * k + 2]]
                        v = [x * g % p for x in u]
                        errors, lead_err, _ = check_stage(
                            row["lifted"], s, p, u, "poly"
                        )
                        error["lifted"] += errors
                        lead["lifted"] += lead_err
                        if batch == 124:
                            factor = 1 if mode == "separate" else B // p
                            if (
                                row["factor"] != factor
                                or [
                                    (factor * x) % Q
                                    for x in row[
                                        "selected_target_phases_before_projection"
                                    ]
                                ]
                                != row["lifted"]["selected_phases"]
                            ):
                                raise ValueError("mismatched raw component projection")
                            check_stage(row["gap"], s, p, [g % p, 0], "poly")
                            stages = {
                                "product": row["product"],
                                "fresh_product": row["fresh_product"],
                            }
                            reads.append(
                                (
                                    k,
                                    row["selected_torus_phases"],
                                    row["selected_target_phases_before_projection"],
                                )
                            )
                        else:
                            scaled = [
                                centered(g, p) * x % Q
                                for x in row["lifted"]["selected_phases"]
                            ]
                            if (
                                row["centered_gap"] != centered(g, p)
                                or scaled != row["stages"][0]["selected_phases"]
                            ):
                                raise ValueError("incorrect raw scalar control")
                            res = [
                                centered(x - y, Q)
                                for x, y in zip(
                                    row["stages"][1]["selected_phases"],
                                    row["unrelinearized_expected_phase"],
                                    strict=True,
                                )
                            ]
                            if (
                                res != row["standard_relin_residual"]
                                or min(row["operator_cpu_ns"]) <= 0
                            ):
                                raise ValueError("incorrect tensor boundary residual")
                            stages = dict(
                                zip(
                                    ("public", "standard", "rgsw"),
                                    row["stages"],
                                    strict=True,
                                )
                            )
                            if mode == "bundle":
                                common = arm["common_rgsw_phases"][k]
                                cprod = row["common_rgsw_product"]
                                if [B // p * x % Q for x in common] != cprod[
                                    "selected_phases"
                                ] or [nearest(B * x, Q) % p for x in common] != cprod[
                                    "selected_coefficients"
                                ]:
                                    raise ValueError(
                                        "incoherent bundle product before projection"
                                    )
                                stages["common"] = cprod
                        for name, value in stages.items():
                            miss, h, _ = check_stage(value, s, p, v, "poly")
                            error[name] += miss
                            lead[name] += h
                    if batch == 124 and mode != "separate" and reads[:2] != reads[2:]:
                        raise ValueError("bundled consumers did not share material")
                    samples[pair, mode].append((arm, error, lead, drift))
    reports = []
    for (pair, mode), records in samples.items():
        times = {}
        if batch == 124:
            times["median_online_cpu_ns"] = median(
                a["lookup_cpu_ns"] + a["transport_cpu_ns"] + a["product_cpu_ns"]
                for a, *_ in records
            )
        else:
            times["median_online_cpu_ns"] = median(
                a["lookup_cpu_ns"]
                + a["transport_cpu_ns"]
                + sum(x["operator_cpu_ns"][2] for x in a["rows"])
                for a, *_ in records
            )
            times["max_selected_standard_relin_residual"] = max(
                abs(v)
                for a, *_ in records
                for x in a["rows"]
                for v in x["standard_relin_residual"]
            )
            if mode == "bundle":
                baseline = samples[pair, "separate"]

                def ready(a):
                    return (
                        a["lookup_cpu_ns"]
                        + a["transport_cpu_ns"]
                        + sum(x["operator_cpu_ns"][2] for x in a["rows"])
                    )

                times["median_paired_bundle_over_separate"] = median(
                    ready(a[0]) / ready(b[0])
                    for a, b in zip(records, baseline, strict=True)
                )
        metrics = records[0][1].keys()
        if mode == "separate":
            metrics = [k for k in metrics if k != "common"]
        reports.append(
            {
                "fields": pair,
                "mode": mode,
                "probes": len(records),
                "peak_displacement": max(
                    displacement for _, _, _, displacement in records
                ),
                **times,
                "stages": {
                    k: {
                        "whole_passes": sum(
                            whole[k] == 0 for _, whole, _, _ in records
                        ),
                        "selected_passes": sum(
                            selected[k] == 0 for _, _, selected, _ in records
                        ),
                        "coefficient_mismatches": sum(
                            whole[k] for _, whole, _, _ in records
                        ),
                    }
                    for k in metrics
                },
            }
        )
    return reports


def deep_mean_and_operands(case, features, packet, seen):
    mean = [
        sum((u[f] + v[f]) << 43 for u, v in zip(case["u"], case["v"], strict=True))
        for f in features
    ]
    expected = [
        entry
        for p in FIELDS[0]
        for entry in (
            [("mean", p, 131390)]
            + [(f"operand-{h}-{tile}", p, RGSW) for h in range(8) for tile in range(2)]
        )
    ]
    operands = packet["prepared_operands"]
    if [(k["name"], k["field"], k["serialized_bytes"]) for k in operands] != expected:
        raise ValueError("wrong prepared field operand inventory")
    for k in operands:
        add_hash(k["sha256"], seen)
    means = packet["mean_features"]
    mismatches = sum(
        check_stage(stage, -Q % p, p, [x % p for x in mean], "features")[1]
        for p, stage in zip(FIELDS[0], means, strict=True)
    )
    return means, mismatches


def replay_value(f, table, words, seen, batch=127):
    value = json.loads(VALUES.read_bytes())
    ns = [[], []]
    evidence = []
    features = f["parameters"]["feature_indices"]
    deep = batch == 128
    tokens_to_check = DEEP_TOKENS if deep else ((259, 421), (169, 160), (416, 457))
    block_ratios = []
    for draw in f["draws"]:
        rows = {tuple(case["tokens"]): case for case in value["cases"][draw["draw"]]}
        ratios = []
        for i, (r, tokens) in enumerate(
            zip(draw["probes"], tokens_to_check, strict=True)
        ):
            if (
                tuple(r["tokens"]) != tokens
                or r["first_arm"] != (draw["draw"] + i) % 2
                or type(r["prepare_cpu_ns"]) is not int
                or r["prepare_cpu_ns"] <= 0
            ):
                raise ValueError("wrong value circuit input schedule")
            if r["prepared_input_bytes"] != 32 * RGSW + 2 * 131390 + 8 * 5056:
                raise ValueError("wrong prepared input payload size")
            if len(r["input_sha256"]) != 8:
                raise ValueError("missing input fingerprints")
            for h in r["input_sha256"]:
                add_hash(h, seen)
            case = rows[tokens]
            if deep:
                means, bad_means = deep_mean_and_operands(case, features, r, seen)
            addrs = [h["address"] for h in r["arms"][0]["heads"]]
            exact = [0] * len(features)
            for a, (name, arm) in enumerate(
                zip(("separate", "bundle"), r["arms"], strict=True)
            ):
                if (
                    arm["name"] != name
                    or arm["lookup_rotations"] != (32 >> a)
                    or arm["ring_switches"] != (32 >> a)
                    or arm["external_products"] != 32
                    or any(
                        type(arm[k]) is not int
                        for k in (
                            "online_cpu_ns",
                            "online_wall_ns",
                            "online_allocated_bytes",
                        )
                    )
                    or min(arm["online_cpu_ns"], arm["online_wall_ns"]) <= 0
                    or arm["online_allocated_bytes"] < 0
                ):
                    raise ValueError("wrong value pipeline or measurements")
                n = [0] * len(features)
                wrong = {"input": 0, "weighted": 0, "final": 0}
                if deep:
                    wrong["mean"] = bad_means
                errors = []
                final_peak = 0
                drift = 0
                for j, (address, head, g) in enumerate(
                    zip(addrs, arm["heads"], case["gaps"], strict=True)
                ):
                    w = words[f"model:{tokens[0]}:{tokens[1]}:{j}"]
                    drift = max(drift, abs(address - (w >> 35)))
                    if head["address"] != address or g != round(Fraction(w, 1 << 31)):
                        raise ValueError("inconsistent value fixture head")
                    coeffs = row_at_address(table, address)
                    gate = sum(
                        (x * g**i) << (9 * (3 - i)) for i, x in enumerate(coeffs)
                    )
                    weighted = [
                        gate * (case["u"][j][f] - case["v"][j][f]) for f in features
                    ]
                    for k, feature in enumerate(features):
                        n[k] += weighted[k] + (
                            (case["u"][j][feature] + case["v"][j][feature]) << 43
                        )
                    for p, inputs, got in zip(
                        FIELDS[0],
                        head["selected_coefficient_pair"],
                        head["weighted_features"],
                        strict=True,
                    ):
                        observed = [v for pair in inputs for v in pair]
                        wrong["input"] += sum(
                            o != t % p for o, t in zip(observed, coeffs, strict=True)
                        )
                        wrong["weighted"] += check_stage(
                            got, -Q % p, p, [x % p for x in weighted], "features"
                        )[1]
                for k, (p, got) in enumerate(
                    zip(FIELDS[0], arm["final_features"], strict=True)
                ):
                    wrong["final"] += check_stage(
                        got, -Q % p, p, [x % p for x in n], "features"
                    )[1]
                    if deep:
                        phase_sum = [
                            (
                                m
                                + sum(
                                    h["weighted_features"][k]["phases"][j]
                                    for h in arm["heads"]
                                )
                            )
                            % Q
                            for j, m in enumerate(means[k]["phases"])
                        ]
                        if phase_sum != got["phases"]:
                            raise ValueError(
                                "head phases and mean do not reproduce final ciphertext phase"
                            )
                    for j, (phase, want) in enumerate(
                        zip(got["phases"], n, strict=True)
                    ):
                        e = centered(p * phase - Q * (want % p), p * Q)
                        final_peak = max(final_peak, abs(e))
                        if abs(e) > Q // 2:
                            errors.append(
                                {
                                    "field": p,
                                    "feature": features[j],
                                    "expected": want % p,
                                    "observed": got["words"][j],
                                    "excess_phase_numerator": e,
                                    "phase_denominator": Q,
                                }
                            )
                if a == 0:
                    exact = n
                elif exact != n:
                    raise ValueError(
                        "paired value arms differ in expected fixed-point result"
                    )
                ns[a].append(arm["online_cpu_ns"])
                record = {
                    "draw": draw["draw"],
                    "tokens": tokens,
                    "arm": name,
                    "wrong": wrong,
                    "max_address_displacement": drift,
                    "bad_final_residues": errors,
                    "clear_reference_peak": float(
                        max(
                            abs(Fraction(x, 1 << 57) - Fraction(case["real_target"][j]))
                            for x, j in zip(n, features, strict=True)
                        )
                    ),
                }
                if deep:
                    record.update(
                        first_arm=r["first_arm"],
                        online_cpu_ns=arm["online_cpu_ns"],
                        online_wall_ns=arm["online_wall_ns"],
                        online_allocated_bytes=arm["online_allocated_bytes"],
                        prepared_input_bytes=r["prepared_input_bytes"],
                        prepare_cpu_ns=r["prepare_cpu_ns"],
                        max_final_phase_error_numerator=final_peak,
                        phase_denominator=Q,
                    )
                evidence.append(record)
            if deep:
                ratios.append(
                    r["arms"][1]["online_cpu_ns"] / r["arms"][0]["online_cpu_ns"]
                )
        if deep:
            block_ratios.append(median(ratios))
    result = {
        "observations": evidence,
        "median_online_cpu_ns": [median(x) for x in ns],
        "median_paired_bundle_over_separate": median(
            b / a for a, b in zip(*ns, strict=True)
        ),
    }
    if deep:
        sizes = [k["serialized_bytes"] for k in f["draws"][0]["keys"]]
        gate = {
            name: all(
                not any(p["wrong"].values()) and p["max_address_displacement"] <= 10
                for p in evidence
                if p["arm"] == name
            )
            for name in ("separate", "bundle")
        }
        result.update(
            separate_and_bundle_reusable_serialized_bytes=[
                sizes[0] + n for n in sizes[1:]
            ],
            median_paired_cpu_by_key_draw=block_ratios,
            accuracy_pass=gate,
            practical_component_latency_target=(
                all(gate.values())
                and result["median_paired_bundle_over_separate"] <= 0.95
                and all(r < 1 for r in block_ratios)
            ),
        )
    return result


def replay(batch, raw, binary=None):
    fixture = archived(B102)
    f = check_base(raw, batch, binary, fixture)
    base = json.loads(fixture.read_bytes())
    table = folded_words(base)
    words = {p["label"]: p["gap_word"] for p in base["probes"]}
    words[ROSTER[0]] = 126909080447
    words.update({f"carry:{g}": g << 31 for g in (-513, -512, 511, 512)})
    seen = set()
    for draw in f["draws"]:
        check_keys(draw["keys"], key_inventory(batch), seen)
    if batch == 123:
        report = replay_small(f, table, words, seen)
    elif batch in (127, 128):
        report = replay_value(f, table, words, seen, batch)
    else:
        report = replay_bundles(f, batch, table, words, seen)
    return {
        "schema": f"mollu/batch-{batch}/{FILES[batch]}-replay/v1",
        "raw_sha256": digest(raw),
        "result": report,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=int, choices=FILES)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--require-arm", choices=("separate", "bundle"))
    args = parser.parse_args()
    if args.require_arm is not None and args.batch not in (127, 128):
        parser.error("--require-arm applies to the projected value gate")
    raw = (
        args.raw or ROOT / f"benchmarks/batch-{args.batch}-{FILES[args.batch]}-raw.json"
    )
    report = replay(args.batch, raw, args.binary)
    emit(report)
    if args.require_arm and any(
        any(row["wrong"].values()) or row["max_address_displacement"] > 10
        for row in report["result"]["observations"]
        if row["arm"] == args.require_arm
    ):
        raise SystemExit(f"{args.require_arm} failed the projected value gate")


if __name__ == "__main__":
    main()
