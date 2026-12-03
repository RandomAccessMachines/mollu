"""Replay the blocked, sheared and character affine native campaigns."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
from statistics import median

from experiments.replay_bin_local_affine import STORAGE_INPUTS, affine_draw, affine_oracle
from experiments.replay_bin_local_native import (
    B089, BENCH, FIXTURE, GUARDED_P, GUARDED_Q, SLOTS, SOURCE, SOURCE_STEMS, T,
    check_wire, ckks_control, close_value, digest, hex_digest, key_bytes, load,
    native_header, need, profile, wire,
)
from experiments.stories_bin_local_fold import add, residue_hash, rotate
from experiments.stories_blocked_affine import coordinates, weights
from experiments.stories_round_free_f30_grid import affine_table as round_free_table
from experiments.stories_sheared_affine import sheared_coordinates
from experiments.stories_nibble_table_fold import prime64
from experiments import stories_blocked_affine, stories_character_affine, stories_round_free_character_native, stories_sheared_affine


BLOCKED_FILE = "stories_blocked_affine_test.go"
SHEARED_FILE = "stories_sheared_affine_test.go"
CHARACTER_FILE = "stories_character_affine_test.go"
ROUND_FREE_FILE = "stories_round_free_character_test.go"
BLOCKED_ORDER = (
    "baby_1", "baby_2", "baby_3", "horner_3", "giant_2", "horner_2", "giant_1", "horner_1",
    "giant_0", "horner_0", "low_map", "selected_before_rescale", "selected",
    *(f"fold_{n}_{kind}{j}" for n, count in ((64, 3), (256, 3), (1024, 1))
      for j in range(1, count + 1) for kind in ("", "sum_")),
    "coefficients", "weight_shift_32", "weighted_raw", "weighted_after_relin",
    "weighted", "head_with_mean", "head_local", "output",
)
CHARACTER_ORDER = (
    ("character", "b145_control", "paired_complex"), ("b145_control", "paired_complex", "character"),
    ("paired_complex", "character", "b145_control"), ("character", "paired_complex", "b145_control"),
    ("paired_complex", "b145_control", "character"), ("b145_control", "character", "paired_complex"),
)
ABBA = (("b145_control", "candidate"), ("candidate", "b145_control")) * 2


def rejected_parity_digest():
    """Reconstruct the single expression replaced in the rejected issuer source."""
    fixed = (SOURCE / SHEARED_FILE).read_bytes()
    prefix, marker, _ = fixed.partition(b"\nfunc TestShearedAffineSlotPull(")
    if not marker or prefix.count(b"((h%4 + f) % 8) / 4") != 1:
        raise ValueError("cannot bind the superseded parity expression")
    return sha256(prefix.replace(b"((h%4 + f) % 8) / 4", b"((h + f) % 8) / 4")).hexdigest()


def prepare_rejected_parity():
    words = stories_sheared_affine.main_result(native_fixture=True)["cases"]
    fixture = load(FIXTURE)
    predicted = {}
    for kind, rows in (("warmup", [fixture["warmup"]]), ("packet", fixture["pairs"])):
        operands = tuple(map(weights, rows))
        case = words[kind]
        mutant = []
        for slot, (a, b) in enumerate(zip(case["same_coefficients"], case["shifted_coefficients"], strict=True)):
            q, h, f = coordinates(slot)
            eta, k = sheared_coordinates(h, f)
            first, second = operands[q % len(operands)][eta][f]
            chosen = k ^ (h // 4)
            pair = (first, second)
            mutant.append((a * pair[chosen] + b * pair[1 - chosen]) % T)
        wrong = [i for i, (a, b) in enumerate(zip(mutant, case["weighted_raw"], strict=True)) if a != b]
        need(wrong and min(wrong) == SLOTS // 2, "mutation does not isolate the second physical row")
        predicted[kind] = {"decoded_sha256": residue_hash(mutant), "first_slot": min(wrong), "mismatches": len(wrong)}
    return predicted


def prepare_wrong_shifted_character():
    words = stories_character_affine.main_result(native_fixture=True)["cases"]
    x, _ = stories_character_affine.decode_monomial_x()
    shifted_x = rotate(x, 128)
    fixture = load(FIXTURE)
    outcomes = {}
    for kind, rows in (("warmup", [fixture["warmup"]]), ("packet", fixture["pairs"])):
        operands = tuple(map(weights, rows))
        case = words[kind]
        incorrect = []
        for slot, value in enumerate(case["head_with_mean"]):
            q, h, f = coordinates(slot)
            row = h // 4
            delta = 0
            for j in range(4):
                eta, k = sheared_coordinates(4 * row + j, f)
                weight = operands[q % len(operands)][eta][f][k ^ 1]
                delta += (pow(x[slot], -j, T) - pow(shifted_x[slot], -j, T)) * weight
            incorrect.append((value + delta * pow(4, -1, T) * case["character_shifted"][slot]) % T)
        local = stories_character_affine.head_fold(incorrect)
        output = add(local, local[SLOTS // 2:] + local[:SLOTS // 2])
        misses = [i for i, (got, want) in enumerate(zip(output, case["output"], strict=True)) if got != want]
        need(misses, "an unshifted second dual unexpectedly reproduced the exact output")
        first = misses[0]
        outcomes[kind] = {"first_slot": first, "mismatches": len(misses),
                          "first_got": output[first], "first_want": case["output"][first]}
    return outcomes


def bind(raw, module, path, batch, variant, model):
    schema, test, sources = {
        148: ("mollu/batch-148/blocked-affine-pilot/v1", "TestBatch148BlockedAffine", {BLOCKED_FILE}),
        149: ("mollu/batch-149/sheared-affine/v1", "TestBatch149ShearedAffine", {BLOCKED_FILE, SHEARED_FILE}),
        150: ("mollu/batch-150/character-affine/v1", "TestBatch150CharacterAffine", {BLOCKED_FILE, SHEARED_FILE, CHARACTER_FILE}),
        153: ("mollu/batch-153/round-free-character/v1", "TestBatch153RoundFreeCharacter",
              {BLOCKED_FILE, SHEARED_FILE, CHARACTER_FILE, ROUND_FREE_FILE}),
    }[batch]
    hashes = raw["package_source_sha256"]
    need(sources <= hashes.keys(), "missing exact native source")
    if variant == "row-parity-diagnostic":
        need(hashes[SHEARED_FILE] == rejected_parity_digest(), "superseded source hash does not replay")
        hashes = {name: digest for name, digest in hashes.items() if name != SHEARED_FILE}
    native_header(raw | {"package_source_sha256": hashes}, schema, (*SOURCE_STEMS, "affine"), test)
    if batch == 153:
        modulus = model["profile"]["t"]
        need(raw["q"] == list(GUARDED_Q) and raw["p"] == list(GUARDED_P) and raw["t"] == modulus
             and raw["bgv_control_t"] == T and modulus % (2 * SLOTS) == 1 and prime64(modulus)
             and all(math.gcd(modulus, prime) == 1 for prime in (*GUARDED_Q, *GUARDED_P)), "wrong realized F30 field")
    else:
        profile(raw, GUARDED_Q, GUARDED_P)
    sources = model["input_sha256"] | {"b138": digest(BENCH / "batch-138-bin-local-grid.json")}
    if batch in (150, 153):
        sources["b089"] = digest(B089)
        ckks = load(B089)["counterfactual_raw_cap_comparison"]
        need(raw["cq"] == ckks["hypothetical_q_for_native"][12:20] and raw["cp"] == [ckks["ordinary_one_p"]],
             "unexpected CKKS control basis")
    need(raw["unchanged_during_execution"] is True and raw["input_sha256"] == sources
         and raw["exact_fixture_sha256"] == sha256(module.native_fixture_bytes()).hexdigest()
         and raw.get("mode", "pilot") == ("campaign" if path.name.endswith("campaign-raw.json") else "pilot"),
         "detached frozen sources, oracle vectors, timing mode or executable")


def check_candidate_packet(packet, ref, model, batch, seen, diagnose):
    modulus = model["profile"]["t"]
    stage_hashes = ref["stage_residue_sha256_le_u32"] | ref.get("intermediate_residue_sha256_le_u32", {})
    descriptions = model["stage_metadata"] | ref.get("intermediate_metadata", {})
    expected_order = (BLOCKED_ORDER if batch == 148 else tuple(ref["stage_residue_sha256_le_u32"])) if diagnose else ("output",)
    stages = {}
    first = None
    for stage, name in zip(packet["stages"], expected_order, strict=True):
        expected, actual = stage["expected_residue_sha256_le_u32"], stage["decoded_residue_sha256_le_u32"]
        level, scale, miss = stage["level"], stage["scale_mod_t"], stage["mismatches"]
        need(stage["stage"] == name and stage["checked_slots"] == SLOTS
             and (level, scale) == (descriptions[name]["level"], descriptions[name]["scale"])
             and expected == stage_hashes[name] and hex_digest(actual) and type(miss) is int and 0 <= miss <= SLOTS
             and (expected == actual) == (miss == 0), "invalid stage, scale or checked residues")
        evidence = {"mismatches": miss}
        if miss:
            index, got, want = (stage["first_mismatching_slot"], stage.get("first_mismatching_got", 0),
                                stage.get("first_mismatching_want", 0))
            need(0 <= index < SLOTS and 0 <= got < modulus and 0 <= want < modulus and got != want,
                 "invalid first failure witness")
            first = first or name
            evidence.update(decoded_sha256=actual, first_slot=index)
        else:
            need("first_mismatching_slot" not in stage, "unexpected first mismatch witness")
        phase = stage["max_centered_phase_difference"]
        if diagnose:
            basis = math.prod(GUARDED_Q[:level + 1])
            need(phase.isascii() and phase.isdecimal(), "invalid native phase evidence")
            residual = int(phase)
            need(residual <= basis // 2 and (2 * (modulus * residual + modulus - 1) > basis or miss == 0)
                 and (2 * (modulus * residual - (modulus - 1)) <= basis or miss != 0), "phase margin contradicts residues")
            evidence["phase"] = residual
        else:
            need(not phase, "unexpected phase diagnostics in timed output")
        stages[name] = evidence
    error = packet["max_abs_feature_error"]
    need(math.isfinite(error) and error >= 0 and (stages["output"]["mismatches"] != 0 or
         close_value(error, ref["max_abs_feature_error"])), "detached model-error diagnostic")
    first = first or ("projected_error" if error > Fraction(1, 2000) else None)
    need(packet["output_gate"] is (first is None) and packet.get("first_failure") == first,
         "incorrect native gate")
    input_shapes = STORAGE_INPUTS if batch != 153 else (*STORAGE_INPUTS[:3], STORAGE_INPUTS[-1])
    request = sum(check_wire(row, name, level, seen)
                  for row, (name, level) in zip(packet["request"], input_shapes, strict=True))
    reply = check_wire(packet["reply"], "folded_features", 0, seen)
    need((request, reply) == (model["work"]["request_bytes"], model["work"]["reply_bytes"]), "wrong packet shape")
    metrics = {}
    if batch != 148:
        bounds = (("online_ns", "online_process_cpu_ns"), ("wall_ns", "online_wall_ns"),
                  ("alloc_bytes", "online_allocated_bytes"), ("gc_cycles", "online_gc_cycles"))
        for label, field in bounds:
            value = packet[field]
            need(type(value) is int and (value == 0 if diagnose else value >= int(label != "gc_cycles")),
                 "invalid timer or timed diagnostic interference")
            metrics[label] = value
        need(min(packet["preparation_process_cpu_ns"], packet["decode_check_process_cpu_ns"]) > 0,
             "missing preparation or validation boundaries")
        metrics["prep_ns"] = packet["preparation_process_cpu_ns"]
    return {"first_failure": first, "stages": stages, "peak_error": error,
            "request_bytes": request, "reply_bytes": reply, **metrics}


def candidate_draw(raw, model, batch, diagnostic, seen):
    cost = raw["costs"]
    caps = sorted((int(gal), prefix) for gal, prefix in model["work"]["rotation_key_caps"].items())
    need([(key["galois_element"], key["level"], key["serialized_bytes"]) for key in cost["rotation_keys"]]
         == [(gal, prefix, key_bytes(prefix, True)) for gal, prefix in caps]
         and cost["relinearization_key_bytes"] == key_bytes(2, False)
         and min(cost["key_process_cpu_ns"], cost["public_prepare_process_cpu_ns"]) > 0,
         "wrong key closure or setup boundary")
    bank = wire(cost["bank"], "relin_and_galois", SLOTS, None, seen)
    need(bank == model["work"]["bank_bytes"], "wrong actual native key-bank bytes")
    basis_words = {148: 48 + 10, 149: 48 + 12, 150: 48 + 6, 153: 48 + 6}[batch]
    need(cost["prepared_public_coefficient_bytes"] == basis_words * 8 * SLOTS, "wrong public ring operands")
    if batch in (150, 153):
        need(raw["slot_X_residue_sha256_le_u32"] == model["character"]["x_sha256_le_u32"]
             and raw["issuer_slot_root_bytes"] == 8 * SLOTS, "detached native character phase")
    return {kind: check_candidate_packet(raw[kind], model["cases"][kind], model, batch, seen, diagnose)
            for kind, diagnose in (("warmup", True), ("packet", diagnostic))} | {
                "key_bytes": bank, "key_ns": cost["key_process_cpu_ns"], "setup_ns": cost["public_prepare_process_cpu_ns"],
                "operand_bytes": cost["prepared_public_coefficient_bytes"],
            }


def read_campaign(path, batch, variant, module, exact, affine, seen):
    raw = load(path)
    bind(raw, module, path, batch, variant, exact)
    diagnostic = raw.get("mode", "pilot") == "pilot"
    expected_order = CHARACTER_ORDER if not diagnostic else ABBA
    masks, blocks = [], []
    for pair, order in zip(raw.get("paired_draws", raw.get("draws")), expected_order, strict=True):
        if batch in (150, 153):
            name = "character" if batch == 150 else "round_free"
            order = tuple(name if n in ("candidate", "character") else n for n in order)
            need(tuple(a["name"] for a in pair) == order, "unexpected character campaign order")
            by_name = {arm["name"]: arm for arm in pair}
            candidate, control = by_name[name][name], by_name["b145_control"]["b145_control"]
            ckks = None if diagnostic else ckks_control(by_name["paired_complex"]["ckks"], load(FIXTURE), seen)
        else:
            if batch == 149:
                need(tuple(pair["order"]) == tuple("sheared" if n == "candidate" else n for n in order), "unbalanced B149 order")
            candidate, control, ckks = pair["blocked" if batch == 148 else "sheared"], pair["b145_control"], None
            lifts = candidate["wrap_masks" if batch == 148 else "transport_masks"]
            need(all(0 < lift["coefficient_support"] <= SLOTS and
                     0 < lift["centered_coefficient_l1"] <= lift["coefficient_support"] * (T // 2) for lift in lifts)
                 and len(lifts) == (4 if batch == 148 else 6), "unexpected centered mask lifts")
            masks.append(lifts)
        b = candidate_draw(candidate, exact, batch, diagnostic, seen)
        c = affine_draw(control, affine, seen, diagnostic)
        need(c["warmup"]["output_gate"] and c["packet"]["output_gate"], "historical native control lost accuracy")
        blocks.append({"candidate": b, "head_fast_control": c, "paired_ckks": ckks})
    if masks:
        need(all(lifts == masks[0] for lifts in masks), "changed public masks between keys")
    pass_gate = all(b["candidate"][kind]["first_failure"] is None for b in blocks for kind in ("warmup", "packet"))
    need(raw["sampled_accuracy_gate"] is pass_gate, "invalid combined accuracy decision")
    return {"sha256": digest(path), "blocks": blocks, "public_masks": masks[:1], "sampled_accuracy_gate": pass_gate}


def timing_summary(blocks):
    names = ("candidate", "head_fast_control", "paired_ckks")
    online = {name: [b[name]["online_ns"] if name == "paired_ckks" else b[name]["packet"]["online_ns"] for b in blocks] for name in names}
    stats = {}
    for name in names:
        packets = [b[name] if name == "paired_ckks" else b[name]["packet"] for b in blocks]
        stats[name] = {field: median([x[field] for x in packets]) for field in ("online_ns", "wall_ns", "alloc_bytes", "prep_ns")}
        stats[name]["key_bytes"] = blocks[0][name]["key_bytes"]
        stats[name]["roundtrip_bytes"] = packets[0]["request_bytes"] + packets[0]["reply_bytes"]
    return {"diagnostic_only": True, "medians": stats,
            "paired_median_ratios": {name: str(median([Fraction(x, y) for x, y in zip(online["candidate"], online[name], strict=True)]))
                                     for name in names[1:]},
            "every_block_ahead_of_ckks": all(x < y for x, y in zip(online["candidate"], online["paired_ckks"], strict=True))}


def result():
    affine = affine_oracle()
    models = (stories_blocked_affine, stories_sheared_affine, stories_character_affine)
    exacts = [m.main_result() for m in models]
    receipts = (
        (148, "blocked-affine", "pilot"), (149, "sheared-affine-row-parity-diagnostic", "row-parity-diagnostic"),
        (149, "sheared-affine-corrected", "corrected"), (150, "character-affine-pilot", "pilot"),
        (150, "character-affine-campaign", "campaign"),
    )
    seen = set()
    records = [read_campaign(BENCH / f"batch-{n}-{name}-raw.json", n, variant, models[n-148], exacts[n-148], affine, seen)
               for n, name, variant in receipts]
    mutation = prepare_rejected_parity()
    for draw in records[1]["blocks"]:
        for kind, evidence in mutation.items():
            observed = draw["candidate"][kind]["stages"]["weighted_raw"]
            need(all(observed[name] == value for name, value in evidence.items()), "mutation does not reproduce native weighted product")
    summary = []
    for (batch, _, variant), record in zip(receipts, records, strict=True):
        blocks = record["blocks"]
        packets = [b["candidate"][kind] for b in blocks for kind in ("warmup", "packet")]
        entry = {"batch": batch, "variant": variant, "artifact_sha256": record["sha256"],
                 "failures": [p["first_failure"] for p in packets], "sampled_accuracy_gate": record["sampled_accuracy_gate"],
                 "candidate_bank_bytes": blocks[0]["candidate"]["key_bytes"],
                 "candidate_peak_error": max(p["peak_error"] for p in packets)}
        if record["public_masks"]:
            entry["public_masks"] = record["public_masks"][0]
        if variant != "campaign":
            entry["candidate_peak_output_phase"] = max(p["stages"]["output"]["phase"] for p in packets)
            entry["control_peak_output_phase"] = max(b["head_fast_control"][kind]["stages"][-1]["phase_residual_coefficients"]
                                                       for b in blocks for kind in ("warmup", "packet"))
            entry["phase_guard"] = (GUARDED_Q[0] // 2 - (T - 1)) // T
        else:
            entry.update(timing_summary(blocks))
        summary.append(entry)
    need(summary[0]["failures"] == ["giant_2"] * 8 and summary[1]["failures"] == ["weighted_raw"] * 8
         and summary[2]["failures"].count("output") == 3 and all(e["sampled_accuracy_gate"] for e in summary[3:]),
         "historical accuracy profile changed")
    return {"schema": "mollu/batches-148-150/character-layout-replay/v1", "campaigns": summary,
            "exact_parity_mutation": mutation, "exact_shifted_character_mutation": prepare_wrong_shifted_character()}


def round_free_result():
    module = stories_round_free_character_native
    exact, control = module.main_result(), affine_oracle()
    seen = set()
    pilot, campaign = (read_campaign(BENCH / f"batch-153-round-free-character-{mode}-raw.json", 153, mode,
                                     module, exact, control, seen) for mode in ("pilot", "campaign"))
    need(pilot["sampled_accuracy_gate"] and campaign["sampled_accuracy_gate"], "historical F30 cohort changed")
    terminal_phases = [b["candidate"][k]["stages"]["output"]["phase"] for b in pilot["blocks"] for k in ("warmup", "packet")]
    modulus = exact["profile"]["t"]
    guard = (GUARDED_Q[0] // 2 - (modulus - 1)) // modulus
    timings = timing_summary(campaign["blocks"])
    return {
        "schema": "mollu/batch-153/round-free-character-replay/v1", "t": modulus,
        "sampled_accuracy_gate": True, "artifact_sha256": {"pilot": pilot["sha256"], "campaign": campaign["sha256"]},
        "pilot_terminal_phases": terminal_phases, "sufficient_terminal_phase_margin": guard,
        "maximum_timed_model_error": max(b["candidate"]["packet"]["peak_error"] for b in campaign["blocks"]),
        "paired_ckks_target": Fraction(timings["paired_median_ratios"]["paired_ckks"]) <= Fraction(19, 20)
        and timings["every_block_ahead_of_ckks"],
        "paired_b145_target": Fraction(timings["paired_median_ratios"]["head_fast_control"]) <= Fraction(19, 20),
        "single_residue_ingress_counterexample": round_free_ingress_counterexample(modulus),
        **timings,
    }


def round_free_ingress_counterexample(modulus):
    table = round_free_table(replay=True)
    cases = []
    for word in (-1, modulus - 1, 1024 * modulus - 1):
        beta = word >> 37
        rounded = round(Fraction(word, 1 << 31))
        local = rounded - (64 * beta + 32)
        need(-145 <= beta <= 146 and -32 <= local <= 32, "outside the admitted affine chart")
        intercept, slope = table[beta + 256]
        cases.append({"word": word, "word_mod_t": word % modulus, "address": beta + 256,
                      "rounded_gap": rounded, "local": local, "numerator_at_D8192": 8192 * (intercept + slope * local)})
    separation = Fraction(cases[-1]["numerator_at_D8192"] - cases[0]["numerator_at_D8192"], 1 << 30)
    need(len({row["word_mod_t"] for row in cases}) == 1 and separation > Fraction(1, 1000),
         "single field residue no longer yields disjoint accuracy intervals")
    fixture = load(FIXTURE)
    words = [word for row in (fixture["warmup"], *fixture["pairs"]) for word in row["gap_words"]]
    for word in words:
        shifted = word + (1 << 45)
        quot = shifted >> 31
        carry = bool((shifted >> 30) & 1) and bool((quot & 1) or (shifted & ((1 << 30) - 1)))
        expected = round(Fraction(word, 1 << 31)) - (64 * (word >> 37) + 32)
        need(0 <= shifted < (1 << 46) and shifted >> 37 == (word >> 37) + 256
             and (quot % 64) + carry - 32 == expected, "retained-bit extraction missed the nearest-even word")
    return {"synthetic_cases": cases, "separation_f30": str(separation), "fixture_words_checked": len(words)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round-free", action="store_true", help="replay the widened single-value F30 endpoint")
    print(json.dumps(round_free_result() if parser.parse_args().round_free else result(), sort_keys=True, indent=2, allow_nan=False))
