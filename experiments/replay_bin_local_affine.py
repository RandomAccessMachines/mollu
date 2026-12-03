"""Replay the native affine pilot and balanced three-arm B145 campaign."""

import argparse
from collections import Counter
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

from experiments.replay_bin_local_native import (
    B089, BENCH, FIXTURE, GUARDED_P, GUARDED_Q, SLOTS, SOURCE_STEMS, T,
    bank_bytes, bgv_draw, check_wire, ckks_control, close_value, digest,
    key_bytes, load, native_header, need, profile, read_stages, verify_fixture, wire,
)
from experiments.stories_bin_local_affine_native import main_result as affine_oracle
from experiments.stories_bin_local_fold import main_result as cubic_oracle


SCHEMA = "mollu/batch-145/bin-local-affine-cpu/v1"
ORDER = (
    ("affine_bgv", "composed_bgv", "paired_complex"),
    ("composed_bgv", "paired_complex", "affine_bgv"),
    ("paired_complex", "affine_bgv", "composed_bgv"),
    ("affine_bgv", "paired_complex", "composed_bgv"),
    ("paired_complex", "composed_bgv", "affine_bgv"),
    ("composed_bgv", "affine_bgv", "paired_complex"),
)
STORAGE_INPUTS = (("low", 2), ("high", 2), ("weight_0", 1), ("weight_1", 1), ("mean", 0))


def affine_draw(draw, exact, seen, full_phases):
    cost = draw["costs"]
    keys = sorted((pow(5, shift, 2 * SLOTS), level)
                  for level, shifts in enumerate(((1, 2, -1, -2), (128, 4096), (256, 1024)))
                  for shift in shifts) + [(2 * SLOTS - 1, 0)]
    need(len(dict(keys)) == len(keys) and
         [(key["galois_element"], key["level"], key["serialized_bytes"])
          for key in cost["rotation_keys"]] == [(gal, lev, key_bytes(lev, True)) for gal, lev in keys],
         "incorrect affine rotation closure or active prefix")
    bank = wire(cost["bank"], "relin_and_galois", SLOTS, None, seen)
    need(bank == bank_bytes(2, [level for _, level in keys])
         and cost["relinearization_key_bytes"] == key_bytes(2, False)
         and cost["prepared_public_coefficient_bytes"] == 8 * SLOTS * (1 + 16 * len(GUARDED_Q))
         and min(cost["key_process_cpu_ns"], cost["public_prepare_process_cpu_ns"]) > 0,
         "missing setup measurements, incorrect bank or operand payload")
    mask = exact["mask_lift"]
    need(draw["mask_lift"] == {**mask, "centered_coefficients": list(mask["centered_coefficients"])},
         "affine mask differs from the exact shared signed lift")
    results = {}
    for kind in ("warmup", "packet"):
        packet = draw[kind]
        diagnostic = kind == "warmup" or full_phases
        ref = exact["cases"][kind]
        failure, stages = read_stages(packet, ref, GUARDED_Q, mask["inverse_scale"], diagnostic)
        error = packet["max_abs_feature_error"]
        need(math.isfinite(error) and error >= 0 and (stages[-1]["mismatches"] != 0 or
             close_value(error, ref["max_abs_feature_error"])), "invalid affine model error")
        failure = failure or ("projected_error" if error > Fraction(1, 2000) else None)
        need(packet["output_gate"] is (failure is None) and packet.get("first_failure") == failure,
             "incorrect affine numerical gate")
        request = sum(check_wire(row, name, level, seen)
                      for row, (name, level) in zip(packet["request"], STORAGE_INPUTS, strict=True))
        reply = check_wire(packet["reply"], "folded_features", 0, seen)
        time_fields = (
            ("online_ns", "online_process_cpu_ns"), ("wall_ns", "online_wall_ns"),
            ("alloc_bytes", "online_allocated_bytes"), ("gc_cycles", "online_gc_cycles"),
        )
        need(all(type(packet[name]) is int and (packet[name] == 0 if diagnostic
                 else packet[name] >= int(short != "gc_cycles")) for short, name in time_fields)
             and min(packet["preparation_process_cpu_ns"], packet["decode_check_process_cpu_ns"]) > 0,
             "invalid timed interval or missing separate preparation")
        results[kind] = {short: packet[name] for short, name in time_fields} | {
            "request_bytes": request, "reply_bytes": reply, "peak_error": error,
            "prep_ns": packet["preparation_process_cpu_ns"],
            "check_ns": packet["decode_check_process_cpu_ns"], "first_failure": failure,
            "output_gate": failure is None, "stages": stages,
        }
    return {**results, "key_bytes": bank, "key_ns": cost["key_process_cpu_ns"],
            "public_setup_ns": cost["public_prepare_process_cpu_ns"],
            "prepared_public_coefficient_bytes": cost["prepared_public_coefficient_bytes"]}


def replay(path, mode, affine, cubic, archive, fixture, seen):
    raw = load(path)
    native_header(raw, SCHEMA, (*SOURCE_STEMS, "affine"), "TestBatch145BinLocalAffine")
    qp_bits = profile(raw, GUARDED_Q, GUARDED_P, paired=True)
    ckks_profile = archive["counterfactual_raw_cap_comparison"]
    inputs = affine["input_sha256"] | {"b138": cubic["input_sha256"]["b138"], "b089": digest(B089)}
    order = ORDER if mode == "campaign" else ()
    need(raw["mode"] == mode and raw["input_sha256"] == inputs
         and raw["affine_table_sha256_i64le"] == affine["table_sha256_le_i64"]
         and raw["cq"] == ckks_profile["hypothetical_q_for_native"][12:20]
         and raw["cp"] == [ckks_profile["ordinary_one_p"]]
         and raw["unchanged_during_execution"] is True and (raw["order"] or []) == [list(a) for a in order],
         "detached B145 schedule, inputs, table, or CKKS control profile")
    blocks = []
    for arms, names in zip(raw["draws"] or [], order, strict=True):
        need(tuple(row["name"] for row in arms) == names, "unbalanced paired orders")
        draw = {}
        for arm in arms:
            name = arm["name"]
            field = "ckks" if name == "paired_complex" else "bgv"
            need(set(arm) == {"name", field}, "unexpected B145 arm payload")
            if name == "paired_complex":
                draw[name] = ckks_control(arm[field], fixture, seen)
            else:
                result = (affine_draw(arm[field], affine, seen, False) if name == "affine_bgv"
                          else bgv_draw(arm[field], GUARDED_Q, cubic, seen, True, False))
                draw[name] = result["packet"] | {
                    "key_bytes": result["key_bytes"], "key_ns": result["key_ns"],
                    "public_setup_ns": result["public_setup_ns"],
                    "warmup_gate": result["warmup"]["output_gate"],
                }
        blocks.append(draw)
    need(len(raw["phase_draws"]) == (8 if mode == "campaign" else 1), "incomplete B145 phase cohort")
    phases = [affine_draw(draw, affine, seen, True) for draw in raw["phase_draws"]]
    accuracy = all(sample["output_gate"] and sample.get("warmup_gate", True)
                   for draw in blocks for sample in draw.values()) and all(
                       sample[kind]["output_gate"] for sample in phases for kind in ("warmup", "packet"))
    need(raw["output_gate"] is accuracy, "mismatched campaign accuracy assertion")
    return {"artifact_sha256": digest(path), "qp_bit_length": qp_bits, "output_gate": accuracy,
            "order": order, "blocks": blocks, "phase_draws": phases}


def summarize(campaign):
    blocks = campaign["blocks"]
    arms = ORDER[0]
    need(all(Counter(block[i] for block in ORDER) == dict.fromkeys(arms, 2) for i in range(3)),
         "each arm must appear in each position twice")
    medians = {arm: {metric: median(row[arm][metric] for row in blocks)
                     for metric in ("online_ns", "wall_ns", "alloc_bytes", "prep_ns", "key_ns")}
               for arm in arms}
    peaks = {arm: max(row[arm]["peak_error"] for row in blocks) for arm in arms}
    comparisons = {}
    for control in arms[1:]:
        ratios = [Fraction(row["affine_bgv"]["online_ns"], row[control]["online_ns"]) for row in blocks]
        comparisons[control] = {"paired_cpu_ratios": list(map(str, ratios)),
                                "median_paired_ratio": str(median(ratios)),
                                "every_block_faster": max(ratios) < 1}
    wire_sizes = {}
    for arm in arms:
        shapes = {tuple(row[arm][k] for k in ("key_bytes", "request_bytes", "reply_bytes")) for row in blocks}
        need(len(shapes) == 1, "changing shapes within a timed arm")
        keys, request, reply = shapes.pop()
        wire_sizes[arm] = {"bank_bytes": keys, "request_bytes": request, "reply_bytes": reply,
                           "recurrent_bytes": request + reply, "bank_and_first_packet_bytes": keys + request + reply}
    ckks = comparisons["paired_complex"]
    affine_wire, ckks_wire = wire_sizes["affine_bgv"], wire_sizes["paired_complex"]
    bank_saving = ckks_wire["bank_bytes"] - affine_wire["bank_bytes"]
    packet_premium = affine_wire["recurrent_bytes"] - ckks_wire["recurrent_bytes"]
    need(bank_saving > 0 and packet_premium > 0, "unexpected native wire crossing")
    peak_phase = max(stage["phase_residual_coefficients"] for draw in campaign["phase_draws"]
                     for kind in ("warmup", "packet") for stage in draw[kind]["stages"] if stage["stage"] == "output")
    return {"diagnostic_only": True, "packet_medians": medians,
            "native_serialization": wire_sizes, "affine_versus": comparisons, "order": ORDER,
            "key_draws_in_campaign": {**dict.fromkeys(arms, len(blocks)),
                                      "affine_phase_only": len(campaign["phase_draws"])},
            "packet_peak_errors": peaks, "affine_terminal_phase_residual_peak_extra_cohort": peak_phase,
            "last_packet_count_below_ckks_native_wire": (bank_saving - 1) // packet_premium,
            "practical_sampled_cpu_gate": campaign["output_gate"] and ckks["every_block_faster"]
            and Fraction(ckks["median_paired_ratio"]) <= Fraction(19, 20)}


def result(directory):
    archive, _ = verify_fixture(FIXTURE)
    fixture, affine, cubic = load(FIXTURE), affine_oracle(), cubic_oracle(True)
    seen = set()
    receipts = {mode: replay(directory / f"batch-145-bin-local-affine-{mode}-raw.json", mode,
                             affine, cubic, archive, fixture, seen) for mode in ("pilot", "campaign")}
    need(receipts["pilot"]["output_gate"], "timing preceded a failed pilot")
    return {"schema": "mollu/batch-145/bin-local-affine-replay/v1", **receipts,
            "summary": summarize(receipts["campaign"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=BENCH)
    parser.add_argument("--summary", action="store_true", help="emit only compact replay evidence")
    args = parser.parse_args()
    data = result(args.directory)
    if args.summary:
        data = {"schema": data["schema"], "summary": data["summary"], **{
            mode: {key: data[mode][key] for key in ("artifact_sha256", "output_gate")}
            for mode in ("pilot", "campaign")}}
    print(json.dumps(data, sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
