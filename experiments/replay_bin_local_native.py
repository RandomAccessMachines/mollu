"""Replay the staged F25 BGV diagnoses and the paired terminal campaigns."""

import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

from experiments.replay_packed_gate_cycle import (
    BENCH, B089, FIXTURE, SOURCE, ckks_packet, close_value, digest,
    hex_digest, load, need, run_header, verify_fixture, wire,
)
from experiments.stories_bin_local_fold import T, main_result as exact_result
from experiments.stories_nibble_table_fold import P, Q, RING_DEGREE, prime64


GATE = Fraction(1, 2000)
SLOTS = RING_DEGREE
WIDE_Q = (576460752306339841, 576460752304439297, 576460752304832513)
WIDE_P = (1152921504607338497,)
GUARDED_Q = (2305843009211596801, *WIDE_Q[1:])
GUARDED_P = (2305843009211662337,)
STAGES = (
    "low_map", "selected_before_rescale", "selected", "coefficients",
    "weighted_raw", "weighted_after_relin", "weighted", "head_with_mean",
    "head_local", "head_masked", "both_rows", "output",
)
LEVELS = (2, 2, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0)
BGV_INPUTS = (("low", 2), ("high", 2), *((f"weight_{k}", 1) for k in range(4)), ("mean", 0))
PAIR_ORDER = (("paired_complex", "composed_bgv"), ("composed_bgv", "paired_complex")) * 2
SOURCE_STEMS = ("fold", "mask", "composed", "cpu", "broadcast")


def key_bytes(level, galois):
    """Pinned singleton-decomposition gadget with one P limb."""
    m = level + 1
    # RingQ and ringP vector prefixes plus two polynomials per gadget row.
    poly_qp = (m + 3) * 8 + 8 * SLOTS * (m + 1)
    row = 16 + 2 * poly_qp
    return 8 + 8 + m * row + (16 if galois else 0)


def bank_bytes(relin_level, rotation_levels):
    # Two presence flags, a four-byte map size and each eight-byte map key.
    return 6 + key_bytes(relin_level, False) + sum(8 + key_bytes(l, True) for l in rotation_levels)


def ciphertext_bytes(level):
    return 302 + (level + 1) * (2 * SLOTS * 8 + 16)


def native_header(raw, schema, sources, test):
    need(raw["schema"] == schema and raw["n"] == SLOTS and hex_digest(raw["binary_sha256"])
         and (raw["gomaxprocs"], raw["gogc"], raw["gomemlimit"]) == (2, "100", "2000MiB")
         and (raw["os"], raw["arch"], raw["go"]) == ("darwin", "arm64", "go1.25.2")
         and raw["argv"][1:] == ["-test.run", f"^{test}$", "-test.v", "-test.count=1"],
         "unexpected native profile, benchmark runtime or invocation")
    required = {"go.mod", "go.sum", "stories_nibble_table_fold_test.go"}
    required.update(f"stories_bin_local_{stem}_test.go" for stem in sources)
    hashes = raw["package_source_sha256"]
    need(required <= hashes.keys() and all(Path(name).name == name and hex_digest(h)
         and digest(SOURCE / name) == h for name, h in hashes.items()),
         "recorded package source digest changed or required source is absent")


def profile(raw, q, p, paired=False):
    keys = ("bq", "bp", "bt") if paired else ("q", "p", "t")
    need([raw[k] for k in keys] == [list(q), list(p), T], "altered BGV moduli")
    moduli = (*q, *p, T)
    need(len(set(moduli)) == len(moduli) and all(m % (2 * SLOTS) == 1 and prime64(m) for m in moduli),
         "incompatible NTT moduli")
    return math.prod((*q, *p)).bit_length()


def check_wire(raw, label, level, seen):
    size = wire(raw, label, SLOTS, level, seen)
    need(size == ciphertext_bytes(level), "unexpected native ciphertext size")
    return size


def bgv_bank(cost, head_step, composed, seen):
    required = sorted((pow(5, shift, 2 * SLOTS), level)
                      for shifts, level in (
                          ((512, 2048) if composed else (512, 1024, 1536, 2048, 4096, 6144), 2),
                          ((128, 256, 384), 1), ((head_step, 2 * head_step, -head_step, -2 * head_step), 0),
                      ) for shift in shifts)
    required.append((2 * SLOTS - 1, 0))
    need([(key["galois_element"], key["level"]) for key in cost["rotation_keys"]] == required
         and all(key["serialized_bytes"] == key_bytes(level, True)
                 for key, (_, level) in zip(cost["rotation_keys"], required, strict=True))
         and cost["relinearization_key_bytes"] == key_bytes(2, False),
         "unexpected capped BGV key closure or serialized material")
    size = wire(cost["bank"], "relin_and_galois", SLOTS, None, seen)
    peak = 8 * SLOTS * (16 * (3 if composed else 4) + 1)
    need(size == bank_bytes(2, [level for _, level in required])
         and cost["prepared_public_coefficient_bytes"] == peak, "invalid bank or prepared operand bytes")
    return {"key_bytes": size, "prepared_public_coefficient_bytes": peak,
            "distinct_galois_keys": len(required)}


def read_stages(packet, reference, q, inverse, diagnostic):
    names, levels = (STAGES, LEVELS) if diagnostic else (("output",), (0,))
    scales = dict(zip(STAGES, (1, q[2] % T, 1, 1, q[1] * inverse % T,
                               q[1] * inverse % T, inverse, inverse, inverse, 1, 1, 1), strict=True))
    first_failure = None
    summaries = []
    for stage, name, level in zip(packet["stages"], names, levels, strict=True):
        mismatch = stage["mismatches"]
        expected, actual = stage["expected_residue_sha256_le_u32"], stage["decoded_residue_sha256_le_u32"]
        need(stage["stage"] == name and stage["level"] == level and stage["scale_mod_t"] == scales[name]
             and stage["checked_slots"] == SLOTS and type(mismatch) is int and 0 <= mismatch <= SLOTS
             and expected == reference["stage_residue_sha256_le_u32"][name]
             and hex_digest(actual) and (expected == actual) == (mismatch == 0),
             "stage profile or exact residue digest mismatch")
        witness = tuple(stage.get(k) for k in ("first_mismatching_slot", "first_mismatching_got", "first_mismatching_want"))
        if mismatch:
            need(all(type(x) is int for x in witness) and 0 <= witness[0] < SLOTS
                 and all(0 <= x < T for x in witness[1:]) and witness[1] != witness[2],
                 "malformed first mismatching slot")
            if first_failure is None:
                first_failure = name
        else:
            need(all(x is None for x in witness), "spurious first mismatching slot")
        summary = {"stage": name, "mismatches": mismatch}
        if diagnostic:
            basis = math.prod(q[:level + 1])
            raw_residue = stage["max_centered_phase_difference"]
            need(isinstance(raw_residue, str) and raw_residue.isascii() and raw_residue.isdecimal(),
                 "missing nonnegative phase residual")
            residue = int(raw_residue)
            guaranteed_wrap = 2 * (T * residue - (T - 1)) > basis
            sufficient = 2 * (T * residue + T - 1) < basis
            need(residue <= basis // 2 and not (guaranteed_wrap and mismatch == 0)
                 and not (sufficient and mismatch != 0), "recorded coefficient margin contradicts decryption")
            summary.update(phase_residual_coefficients=residue,
                           sufficient_phase_margin=(basis // 2 - (T - 1)) // T,
                           measured_over_half_modulus=str(Fraction(2 * T * residue, basis)))
        else:
            need(stage["max_centered_phase_difference"] == "", "unexpected phase work in timed result check")
        summaries.append(summary)
    return first_failure, summaries


def bgv_packet(packet, reference, q, inverse, seen, diagnostic, has_timers=True):
    first_failure, summaries = read_stages(packet, reference, q, inverse, diagnostic)
    error = packet["max_abs_feature_error"]
    need(math.isfinite(error) and error >= 0, "nonfinite feature error")
    if summaries[-1]["mismatches"] == 0:
        need(close_value(error, reference["max_abs_feature_error"]), "detached valid output error")
    if first_failure is None and error > GATE:
        first_failure = "projected_error"
    need(packet.get("first_failure") == first_failure
         and packet["output_gate"] is (first_failure is None), "wrong BGV accuracy gate")
    request = sum(check_wire(row, label, level, seen)
                  for row, (label, level) in zip(packet["request"], BGV_INPUTS, strict=True))
    reply = check_wire(packet["reply"], "folded_features", 0, seen)
    out = {"request_bytes": request, "reply_bytes": reply, "peak_error": error,
           "output_gate": first_failure is None, "first_failure": first_failure, "stages": summaries}
    if has_timers:
        need(packet["preparation_process_cpu_ns"] > 0 and packet["decode_check_process_cpu_ns"] > 0,
             "missing separately measured issuer or trusted validation")
        timings = { "online_process_cpu_ns": "online_ns", "online_wall_ns": "wall_ns",
                   "online_allocated_bytes": "alloc_bytes", "online_gc_cycles": "gc_cycles" }
        for key, label in timings.items():
            value = packet[key]
            need(type(value) is int and (value == 0 if diagnostic else value >= int(label != "gc_cycles")),
                 "wrong diagnostic or timed work boundary")
            out[label] = value
        out.update(prep_ns=packet["preparation_process_cpu_ns"], check_ns=packet["decode_check_process_cpu_ns"])
    return out


def bgv_draw(draw, q, exact, seen, composed, packet_diagnostic, head_fast=True):
    costs = draw["costs"] if head_fast else draw
    summary = bgv_bank(costs, 1 if head_fast else 32, composed, seen)
    if head_fast:
        mask = exact["mask_lift"]
        need(draw["mask_lift"] == {**mask, "centered_coefficients": list(mask["centered_coefficients"])},
             "native compensated mask differs from its exact Fourier lift")
        need(costs["key_process_cpu_ns"] > 0 and costs["public_prepare_process_cpu_ns"] > 0,
             "missing separate key or public setup work")
        summary.update(key_ns=costs["key_process_cpu_ns"], public_setup_ns=costs["public_prepare_process_cpu_ns"])
    inverse = exact["mask_lift"]["inverse_scale"] if head_fast else 1
    for kind in ("warmup", "packet"):
        summary[kind] = bgv_packet(draw[kind], exact["cases"][kind], q, inverse, seen,
                                   kind == "warmup" or packet_diagnostic, head_fast)
    return summary


def pilot(path, batch, mode, q, p, exact, seen):
    raw = load(path)
    test, slug = {
        139: ("TestBatch139BinLocalDirect", "bin-local-direct-pilot"),
        140: ("TestBatch140BinLocalCompactMask", "bin-local-mask-pilot"),
        141: ("TestBatch141BinLocalWideSwitch", "bin-local-wide-switch-pilot"),
    }[batch]
    native_header(raw, f"mollu/batch-{batch}/{slug}/v1", SOURCE_STEMS[:batch - 138], test)
    bits = profile(raw, q, p)
    inputs = {"b102": raw["table_sha256"], "b132": raw["fixture_sha256"], "b138": raw["grid_sha256"]} \
        if batch == 139 else raw["input_sha256"]
    need(inputs == exact["input_sha256"] and raw.get("mode") == mode, "unbound pilot inputs or mode")
    draw = bgv_draw(raw["diagnostic"] if batch == 141 else raw, q, exact, seen, mode == "composed", True, batch != 139)
    expected_failure = "head_masked" if batch < 141 else None
    need(all(draw[k]["first_failure"] == expected_failure for k in ("warmup", "packet"))
         and raw["output_gate"] is (expected_failure is None), "changed archived pilot outcome")
    return {"artifact_sha256": digest(path), "q": q, "p": p, "qp_bit_length": bits, "output_gate": raw["output_gate"], **draw}


def ckks_control(arm, fixture, seen):
    need(arm["plan"] == {"name": "paired_complex", "log_n": 14, "ring": "standard", "lanes": 32, "features_per_panel": 32}
         and arm["galois_elements"] == [pow(5, stride, 2 * SLOTS) for stride in (1024, 2048, 4096)]
         and arm["key_generation_process_cpu_ns"] > 0 and arm["key_generation_wall_ns"] > 0,
         "changed B137 paired-complex control")
    size = wire(arm["key_bank"], "relin_and_three_galois", SLOTS, None, seen)
    need(size == bank_bytes(7, [0] * 3), "unexpected native CKKS bank bytes")
    for kind in ("warmup", "packet"):
        need([row["bytes"] for row in arm[kind]["request"]] == [ciphertext_bytes(l) for l in (7, 1, 0)]
             and len(arm[kind]["reply"]) == 1 and arm[kind]["reply"][0]["wire"]["bytes"] == ciphertext_bytes(0),
             "unexpected CKKS packet serialization")
        rows = [fixture["warmup"]] if kind == "warmup" else fixture["pairs"]
        packet = ckks_packet(arm, kind, rows, seen)
    return {**packet, "key_bytes": size, "key_ns": arm["key_generation_process_cpu_ns"], "output_gate": True}


def wire_comparison(bgv, ckks):
    banks = {key: arm["key_bytes"] for key, arm in (("bgv", bgv), ("ckks", ckks))}
    packets = {key: arm["request_bytes"] + arm["reply_bytes"] for key, arm in (("bgv", bgv["packet"]), ("ckks", ckks))}
    bank_saving = banks["ckks"] - banks["bgv"]
    request_premium = packets["bgv"] - packets["ckks"]
    need(bank_saving > 0 and request_premium > 0, "historical wire crossing changed direction")
    return {
        "key_bank_bytes": banks, "recurrent_packet_and_reply_bytes": packets,
        "one_packet_total_bytes": {name: banks[name] + packets[name] for name in banks},
        "one_packet_bgv_saving_bytes": bank_saving - request_premium,
        "equal_wire_packet_count": str(Fraction(bank_saving, request_premium)),
        "last_integer_packet_count_with_bgv_saving": (bank_saving - 1) // request_premium,
        "first_integer_packet_count_with_ckks_saving": bank_saving // request_premium + 1,
    }


def paired(path, batch, archive, fixture, exact, seen):
    raw = load(path)
    guarded = batch == 143
    schema = "mollu/batch-143/bin-local-broadcast-cpu/v1" if guarded else "mollu/batch-142/bin-local-paired-cpu/v1"
    test = "TestBatch143BinLocalBroadcast" if guarded else "TestBatch142BinLocalCPU"
    q, p = (GUARDED_Q, GUARDED_P) if guarded else (WIDE_Q, WIDE_P)
    native_header(raw, schema, SOURCE_STEMS[:batch - 138], test)
    bits = profile(raw, q, p, paired=True)
    actual_hashes = raw["input_sha256"]
    expected_hashes = {**exact["input_sha256"], "b089": digest(B089)}
    need(actual_hashes == expected_hashes, "incorrect paired source fixtures")
    run_header({**raw, "archive_sha256": actual_hashes["b089"], "fixture_sha256": actual_hashes["b132"]},
               schema, raw["package_source_sha256"])
    ckks_profile = archive["counterfactual_raw_cap_comparison"]
    need(raw["cq"] == ckks_profile["hypothetical_q_for_native"][12:20] and raw["cp"] == [ckks_profile["ordinary_one_p"]]
         and raw["unchanged_during_execution"] is True and raw["order"] == [list(pair) for pair in PAIR_ORDER],
         "unexpected paired control basis, order or source stability")
    blocks, ratios, wires, accuracy_failures = [], [], [], []
    for i, (draw, order) in enumerate(zip(raw["draws"], PAIR_ORDER, strict=True)):
        need(tuple(arm["name"] for arm in draw) == order, "unbalanced paired blocks")
        arms = {arm["name"]: arm for arm in draw}
        need(all(set(arms[name]) == {"name", field}
                 for name, field in (("paired_complex", "ckks"), ("composed_bgv", "bgv"))), "malformed arm payload")
        ckks = ckks_control(arms["paired_complex"]["ckks"], fixture, seen)
        bgv = bgv_draw(arms["composed_bgv"]["bgv"], q, exact, seen, True, False)
        for kind in ("warmup", "packet"):
            if not bgv[kind]["output_gate"]:
                accuracy_failures.append({"draw": i, "kind": kind, "stage": bgv[kind]["first_failure"]})
        wires.append(wire_comparison(bgv, ckks))
        ratios.append(Fraction(bgv["packet"]["online_ns"], ckks["online_ns"]))
        blocks.append({"ckks": ckks, "bgv": bgv})
    need(all(item == wires[0] for item in wires), "nonuniform repeated packet wire")
    phases = []
    if guarded:
        need(len(raw["phase_draws"]) == 8, "incomplete independent phase cohort")
        for i, draw in enumerate(raw["phase_draws"]):
            summary = bgv_draw(draw, q, exact, seen, True, True)
            for kind in ("warmup", "packet"):
                if not summary[kind]["output_gate"]:
                    accuracy_failures.append({"phase_draw": i, "kind": kind, "stage": summary[kind]["first_failure"]})
            phases.append(summary)
    else:
        need("phase_draws" not in raw and accuracy_failures == [
            {"draw": 0, "kind": "packet", "stage": "output"}, {"draw": 3, "kind": "warmup", "stage": "output"}],
             "archived B142 rejected samples changed")
    accurate = not accuracy_failures
    need(raw["output_gate"] is accurate, "wrong campaign accuracy assertion")
    medians = {}
    for label in ("online_ns", "wall_ns", "alloc_bytes", "prep_ns"):
        medians[label] = {"ckks": median([block["ckks"][label] for block in blocks]),
                          "bgv": median([block["bgv"]["packet"][label] for block in blocks])}
    return {"artifact_sha256": digest(path), "bgv_q": q, "bgv_p": p, "bgv_qp_bit_length": bits,
            "accuracy_failures": accuracy_failures, "output_gate": accurate,
            "paired_online_cpu_ratios": [str(r) for r in ratios], "median_paired_online_cpu_ratio": str(median(ratios)),
            "qualified_sampled_speed_gain": accurate and max(ratios) < 1 and median(ratios) <= Fraction(19, 20),
            "wire": wires[0], "paired_medians": medians, "blocks": blocks, "additional_phase_draws": phases}


def main_result(directory):
    archive, _ = verify_fixture(FIXTURE)
    fixture, exact, head_fast = load(FIXTURE), exact_result(), exact_result(True)
    cases = (
        (139, None, Q, P, exact, "direct"),
        (140, "compact", Q, P, head_fast, "mask-compact"),
        (140, "headroom", WIDE_Q, P, head_fast, "mask-headroom"),
        (141, "direct", WIDE_Q, WIDE_P, head_fast, "switch-direct"),
        (141, "composed", WIDE_Q, WIDE_P, head_fast, "switch-composed"),
    )
    seen = set()
    records = {f"{batch}_{slug}": pilot(directory / f"batch-{batch}-bin-local-{slug}-raw.json",
                                       batch, mode, q, p, expected, seen)
               for batch, mode, q, p, expected, slug in cases}
    campaigns = {str(batch): paired(directory / f"batch-{batch}-bin-local-{slug}-raw.json",
                                   batch, archive, fixture, head_fast, seen)
                 for batch, slug in ((142, "paired"), (143, "broadcast"))}
    return {"schema": "mollu/batches-139-143/bin-local-native-replay/v1", "pilots": records,
            "paired_campaigns": campaigns,
            "operator_model": {"direct_bgv": {"ct_products": 5, "relinearizations": 2, "rescales": 2,
                                              "diagonals": 16, "galois_actions": 18},
                               "composed_bgv": {"ct_products": 5, "relinearizations": 2, "rescales": 2,
                                                "diagonals": 16, "galois_actions": 20},
                               "paired_ckks": {"ct_products": 14, "relinearizations": 12,
                                               "rescales": 15, "galois_actions": 3}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=BENCH, help="directory containing the native raw receipts")
    args = parser.parse_args()
    print(json.dumps(main_result(args.directory), sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
