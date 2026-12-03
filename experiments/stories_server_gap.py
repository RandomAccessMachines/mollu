"""Replay the measured gap-gadget and Trace qualification cuts."""

import argparse
import json
from pathlib import Path
from statistics import median

from experiments.stories_categorical_cubic import B102, ROOT, archived, emit, folded_words
from experiments.stories_digit_lookup import SOURCES, TORUS, centered, digest
from experiments.stories_guarded_cubic import PROBES
from experiments.stories_prepared_cubic import ADDITIONAL_SOURCES, check_selected, row_at_address


RADIX = 1024
N = 2048
PROBES = PROBES + tuple(f"carry:{g}" for g in (-513, -512, 511, 512))
BLIND = 123_863_080
DEEP = 206_438_440
SWITCH = 327_712
TRACE = 196_648
FINE = 524_328
DIGIT = 196_640
SCALAR = 32_784
BASE_SOURCES = SOURCES + ADDITIONAL_SOURCES + ("stories_guarded_cubic_test.go", "stories_server_gap_test.go")
EXTRA_SOURCES = ("stories_gap_row_isolation_test.go", "stories_trace_noise_placement_test.go")
FILES = {118: "server-gap", 119: "gap-row-isolation", 120: "trace-noise"}
ARMS = {
    118: ("fresh_balanced_11x3", "fresh_balanced_10x3", "dyadic_wide", "dyadic_redundant"),
    119: ("fresh_balanced_10x3", "fresh_wide", "independent_wide", "shallow_redundant", "deep_redundant", "fresh_redundant"),
    120: ("fresh_redundant", "trace_original", "trace_fine", "trace_early_fine"),
}


def key_inventory(batch):
    bank = [("blind_rotation", 0, BLIND)]
    if batch >= 119:
        bank.append(("deep_blind_rotation", 0, DEEP))
    bank.append(("scheme_switch", 0, SWITCH))
    for j in range(11, 0, -1):
        bank.append(("trace", (1 << j) + 1, TRACE))
        if batch == 120:
            bank.append(("fine_trace", (1 << j) + 1, FINE))
    return bank


def deployed_bytes(batch):
    shallow = BLIND + SWITCH + 11 * TRACE
    deep = shallow + DEEP
    if batch == 118:
        return (BLIND, BLIND, BLIND + SWITCH, shallow)
    if batch == 119:
        return (BLIND, BLIND, BLIND + SWITCH, shallow, deep, BLIND)
    return (BLIND, deep, deep + 11 * (FINE - TRACE), deep + 5 * (FINE - TRACE))


def arms_digits(batch, gap, carry):
    canonical = (gap + RADIX // 2) // RADIX
    balanced = [gap - RADIX * canonical, canonical]
    redundant = [gap - RADIX * carry, carry]
    if batch == 118:
        return (balanced, balanced, [gap], redundant)
    if batch == 119:
        return (balanced, [gap], [gap], redundant, redundant, redundant)
    return (redundant,) * len(ARMS[120])


def check_binding(record, batch, fixture, binary):
    sources = BASE_SOURCES + EXTRA_SOURCES[:batch - 118]
    go_root = ROOT / "experiments/quantized"
    if (record["schema"] != f"mollu/batch-{batch}/{FILES[batch]}/v1"
            or record["fixture_sha256"] != digest(fixture)
            or record["sources_sha256"] != {name: digest(go_root / name) for name in sources}
            or record["gomaxprocs"] != 2 or record["gogc"] != "100" or record["gomemlimit"] != "2000MiB"
            or (binary is not None and record["binary_sha256"] != digest(binary))):
        raise ValueError("experiment provenance does not match its source and configuration")
    if [r["draw"] for r in record["draws"]] != [0, 1]:
        raise ValueError("expected two independent key draws")


def check_distinct(digests, seen):
    for fingerprint in digests:
        if (len(fingerprint) != 64 or any(x not in "0123456789abcdef" for x in fingerprint)
                or fingerprint in seen):
            raise ValueError("invalid or reused material fingerprint")
        seen.add(fingerprint)


def phase_statistics(probe, carry):
    reference = probe["trace"][0]
    rows = []
    for plan in probe["trace"]:
        if len(plan) != 6:
            raise ValueError("wrong active quotient-lane count")
        samples = []
        for lane, phase in enumerate(plan):
            want = carry << (54 - 10 * (lane % 3) + (10 if lane >= 3 else 0))
            if (phase["lut_phase"], phase["divided_phase"]) != (reference[lane]["lut_phase"], reference[lane]["divided_phase"]):
                raise ValueError("Trace arms must share their actual accumulator")
            errors = phase["local_trace_residuals"]
            initial = N * phase["divided_phase"]
            propagated = sum(delta << (10 - j) for j, delta in enumerate(errors))
            if len(errors) != 11 or (initial + propagated) % TORUS != phase["final_phase"]:
                raise ValueError("failed exact Trace error recurrence")
            divide = centered(initial - phase["lut_phase"], TORUS)
            if abs(divide) > (N + 1) * (N // 2):
                raise ValueError("normalization correction cannot match rounded component division")
            samples.append((abs(centered(phase["lut_phase"] - want, TORUS)), abs(divide),
                            abs(centered(propagated, TORUS)), abs(centered(phase["final_phase"] - want, TORUS)),
                            abs(centered(sum(delta << (10 - j) for j, delta in enumerate(errors[:5])), TORUS))))
        rows.append(samples)
    return rows


def checked_probe(record, batch, draw, i, word, table):
    scale = 1 << 31
    lower, remainder = divmod(word, scale)
    gap = lower + (2 * remainder > scale or 2 * remainder == scale and lower % 2 == 1)
    address = record["coarse_address"]
    point = record["carry_address"]
    step, bias = (8, 10240) if batch == 118 else (16, 16384)
    carry = (step * (point % N) - bias + RADIX // 2) // RADIX
    if point >= N:
        carry = -carry
    if (record["gap_word"] != word or record["gap_integer"] != gap or record["carry"] != carry
            or not -1024 <= address < 1024 or not 0 <= point < 4096 or point % 8 != 0
            or record["first_arm"] != (draw + i) % len(ARMS[batch]) or record["shared_lookup_process_cpu_ns"] <= 0):
        raise ValueError("detached gap, lookup, or trial order")
    a0, a1, a2, a3 = (x << k for x, k in zip(row_at_address(table, address), (27, 18, 9, 0), strict=True))
    first = a0 + a1 * gap
    final = first + a2 * gap**2 + a3 * gap**3
    return point, gap, carry, abs(address - (word >> 35)), first, final


def checked_arm(arm, digits, first, final):
    products = (4 if len(digits) == 1 else 8, 12, 17)
    if (arm["digits"] != digits or tuple(arm["external_products"]) != products
            or arm["digit_payload_bytes"] != len(digits)*DIGIT
            or min(arm["preparation_process_cpu_ns"], arm["product_process_cpu_ns"],
                   arm["preparation_wall_ns"], arm["product_wall_ns"]) <= 0
            or min(arm["preparation_allocated_bytes"], arm["product_allocated_bytes"]) < 0):
        raise ValueError("detached operand, preparation or multiplication")
    if len(arm["row_errors"]) != len(digits):
        raise ValueError("missing operand-row diagnostics")
    for row in arm["row_errors"]:
        if len(row) != 2 or any(len(j) != 3 for j in row):
            raise ValueError("wrong gadget shape")
        if any(not abs(j["selected_residual"]) <= j["ring_peak_residual"] <= TORUS // 2 for k in row for j in k):
            raise ValueError("invalid centered residual")
    return check_selected(arm["first_stage"], first), check_selected(arm["final_stage"], final)


def replay(batch, raw, binary=None):
    fixture = archived(B102)
    data, record = (json.loads(path.read_bytes()) for path in (fixture, raw))
    check_binding(record, batch, fixture, binary)
    words = {p["label"]: p["gap_word"] for p in data["probes"]}
    words[PROBES[0]] = 126909080447
    words.update({f"carry:{g}": g << 31 for g in (-513, -512, 511, 512)})
    table = folded_words(data)
    material = set()
    observations = [[] for _ in ARMS[batch]]
    trace = [[], [], []]
    for draw in record["draws"]:
        if [(k["family"], k["id"], k["bytes"]) for k in draw["keys"]] != key_inventory(batch):
            raise ValueError("wrong serialized key inventory")
        if tuple(p["label"] for p in draw["probes"]) != PROBES:
            raise ValueError("wrong frozen probe roster")
        check_distinct((k["sha256"] for k in draw["keys"]), material)
        for i, p in enumerate(draw["probes"]):
            point, gap, carry, drift, first, final = checked_probe(p, batch, draw["draw"], i, words[p["label"]], table)
            if batch == 118:
                check_distinct((p["coarse_input_sha256"], p["scalar_input_sha256"]), material)
                if (p["scalar_serialized_bytes"] != SCALAR or p["scalar_issue_process_cpu_ns"] <= 0
                        or not abs(p["scalar_selected_residual"]) <= p["scalar_peak_residual"] < TORUS // 2):
                    raise ValueError("wrong single scalar ingress")
            else:
                label = "source" if batch == 119 else "scalar_rows"
                check_distinct([p["short_sha256"], *p[label + "_sha256"]], material)
                count = p["rows_serialized_bytes" if batch == 119 else "source_serialized_bytes"]
                issue = p["rows_issue_process_cpu_ns" if batch == 119 else "source_issue_process_cpu_ns"]
                if len(p[label + "_sha256"]) != 3 or count != 3 * SCALAR or issue <= 0:
                    raise ValueError("wrong independent row ingress")
            if batch == 120:
                if min(p["quotient_lookup_process_cpu_ns"], p["quotient_lookup_wall_ns"]) <= 0:
                    raise ValueError("missing common quotient lookup")
                for samples, plan in zip(trace, phase_statistics(p, carry), strict=True):
                    samples.extend(plan)
            for arm_index, (arm, digits) in enumerate(zip(p["arms"], arms_digits(batch, gap, carry), strict=True)):
                results = checked_arm(arm, digits, first, final)
                overhead = p["quotient_lookup_process_cpu_ns"] if batch == 120 and arm_index else 0
                observations[arm_index].append({"draw": draw["draw"], "probe": p["label"], "chart": point < N,
                    "coarse_displacement": drift, "noncanonical_carry": carry != (gap + RADIX // 2) // RADIX,
                    "redundant_low_magnitude": abs(gap - RADIX * carry), "first": results[0], "final": results[1],
                    "preparation_cpu_ns": arm["preparation_process_cpu_ns"], "product_cpu_ns": arm["product_process_cpu_ns"],
                    "server_cpu_with_lookup_ns": p["shared_lookup_process_cpu_ns"] + overhead + arm["product_process_cpu_ns"]
                    + (arm["preparation_process_cpu_ns"] if (arm_index in ((2, 3) if batch == 118 else (2, 3, 4) if batch == 119 else (1, 2, 3))) else 0)})
    profiles = []
    for name, keys, samples in zip(ARMS[batch], deployed_bytes(batch), observations, strict=True):
        needs_chart = (name == "dyadic_redundant" or name.endswith("_redundant") and not name.startswith("fresh")
                       or name.startswith("trace_"))
        profiles.append({"arm": name, "deployment_key_bytes": keys, "probes": len(samples),
                         "first_even_passes": sum(r["first"]["even_mismatches"] == 0 for r in samples),
                         "final_even_passes": sum(r["final"]["even_mismatches"] == 0 for r in samples),
                         "final_zero_passes": sum(r["final"]["exact_at_zero"] for r in samples),
                         "final_even_mismatches": sum(r["final"]["even_mismatches"] for r in samples),
                         "full_gate_passes": sum(r["coarse_displacement"] <= 10 and r["first"]["even_mismatches"] == 0
                                                 and r["final"]["even_mismatches"] == 0 and (r["chart"] or not needs_chart)
                                                 for r in samples),
                         "missed_probes": [[r["draw"], r["probe"]] for r in samples if r["final"]["even_mismatches"]],
                         **{f"median_{k}": median(r[k] for r in samples) for k in (
                             "preparation_cpu_ns", "product_cpu_ns", "server_cpu_with_lookup_ns")}})
    report = {"schema": f"mollu/batch-{batch}/{FILES[batch]}-replay/v1", "raw_sha256": digest(raw),
              "max_coarse_displacement": max(r["coarse_displacement"] for r in observations[0]),
              "chart_wraps": sum(not r["chart"] for r in observations[0]),
              "noncanonical_carries_in_chart": sum(r["chart"] and r["noncanonical_carry"] for r in observations[0]),
              "peak_redundant_low_digit_in_chart": max(r["redundant_low_magnitude"] for r in observations[0] if r["chart"]),
              "profiles": profiles}
    if batch == 120:
        report["trace_residuals"] = [
            {name: {"median_abs": median(values), "max_abs": max(values)} for name, values in zip(
                ("quotient_lookup", "divide", "weighted_trace", "final", "weighted_first_five"), zip(*rows, strict=True), strict=True)}
            for rows in trace]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch", type=int, choices=FILES)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    raw = args.raw or ROOT / f"benchmarks/batch-{args.batch}-{FILES[args.batch]}-raw.json"
    emit(replay(args.batch, raw, args.binary))


if __name__ == "__main__":
    main()
