"""Replay one frozen F22 feature anchor and price its two F44 energy channels."""

import argparse
from fractions import Fraction as F
from functools import cache
import json
from math import gcd, prod

from experiments.execution_provenance import audit_execution, file_sha256, require, strict_json
from experiments.replay_b265_paired_transport import bank_bytes
from experiments.stories_b266_bgv_row_pair import (
    ARCHIVE as B266, B170, ROOT, fixture, geometry, prime_at, profile, quantized,
)


SPEC = ROOT / "research/batches/323-anchored-energy-spec.md"
RECEIPT = ROOT / "benchmarks/batch-323-anchored-energy.json"
B265 = ROOT / "benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14"
B266_SHA = "eb0df803207a1753c661d9ae40b88377cd7cf8621fa1062e989d981744815507"
B265_SHA = "8897f8b2ec783736eb8d21d1d71148e817f1ec038d9a77199a46387b49249d58"
PARAMETERS = (10, 12, False, False, False)
CALIBRATION = tuple(range(8))
HELD_OUT = tuple(range(8, 32))


def exact_words():
    rows = fixture()
    x = [[sum(a*b for a, b in zip(gains, feature, strict=True)) + offset
          for feature, offset in zip(features, offsets, strict=True)]
         for gains, features, offsets in quantized(rows, *PARAMETERS)]
    anchor = [round(F(sum(x[i][j] for i in CALIBRATION), len(CALIBRATION))) for j in range(64)]
    public_energy = sum(a*a for a in anchor)
    states = {"linear": [], "quadratic": [], "energy": [], "residual_sum": []}
    for words in x:
        difference = [v-a for v, a in zip(words, anchor, strict=True)]
        linear = 2*sum(a*d for a, d in zip(anchor, difference, strict=True))
        quadratic = sum(d*d for d in difference)
        energy = sum(v*v for v in words)
        require(energy == public_energy + linear + quadratic, "anchor changed the exact energy")
        states["linear"].append(linear)
        states["quadratic"].append(quadratic)
        states["energy"].append(energy)
        states["residual_sum"].append(sum(words))
    return rows, x, anchor, public_energy, states


def bounds(series, panel, tokens, calibrated_center):
    low = min(panel, key=series.__getitem__)
    high = max(panel, key=series.__getitem__)
    span = series[high] - series[low]
    step = gcd(*(series[i]-series[low] for i in panel)) or 1
    ideal = F(series[high]+series[low], 2)
    radius = max(abs(series[i]-calibrated_center) for i in panel)
    return {"minimum": series[low], "maximum": series[high], "span": span,
            "minimum_witness": {"row": low, "tokens": tokens[low]}, "maximum_witness": {"row": high, "tokens": tokens[high]},
            "same_unit_interval_codes": span+1, "same_unit_integer_centered_codes": 2*max(
                series[high]-round(ideal), round(ideal)-series[low])+1,
            "calibration_center": calibrated_center, "calibration_centered_codes": 2*radius+1,
            "gcd_of_differences": step, "exact_lattice_quotient_codes": span//step+1}


def panel_report(panel, x, states, tokens):
    channels = {}
    for name in ("linear", "quadratic", "energy"):
        values = states[name]
        midpoint = round(F(min(values[i] for i in CALIBRATION)+max(values[i] for i in CALIBRATION), 2))
        channels[name] = bounds(values, panel, tokens, midpoint)
    linear, quadratic, energy = (channels[n] for n in ("linear", "quadratic", "energy"))
    span = energy["span"]
    require(span <= linear["span"] + quadratic["span"], "violated channel-width inequality")
    original_codes = 1+span
    residual_codes = 2*max(abs(v) for i in panel for v in x[i])+1
    strict_common = max(residual_codes, linear["same_unit_interval_codes"], quadratic["same_unit_interval_codes"])
    quotient_common = max(residual_codes, linear["exact_lattice_quotient_codes"], quadratic["exact_lattice_quotient_codes"])
    require(strict_common >= (span+1)//2+1, "common capacity violates anchor-independent width bound")
    parity = [next((i for i in panel if states["residual_sum"][i] % 2 == p), None) for p in (0, 1)]
    if all(i is not None for i in parity):
        i, j = parity
        require((states["quadratic"][i]-states["quadratic"][j]) % 2 == 1 and quadratic["gcd_of_differences"] % 2 == 1,
                "quadratic parity is not invariant under integer anchoring")
    high_h = quadratic["maximum_witness"]["row"]
    low_h = quadratic["minimum_witness"]["row"]
    delta_l = states["linear"][high_h]-states["linear"][low_h]
    return {"rows": list(panel), "ranges": channels, "standard_residual_signed_codes": residual_codes,
            "any_anchor_minimum_common_field_codes_same_unit": (span+1)//2+1,
            "strict_common_field_codes": strict_common, "optimistic_quotient_common_field_codes": quotient_common,
            "direct_recombined_energy_codes": original_codes, "supports_smaller_field_before_recombination": strict_common < original_codes,
            "even_odd_residual_sum_witnesses": [{"row": i, "tokens": tokens[i], "sum": states["residual_sum"][i]}
                                                for i in parity if i is not None],
            "quadratic_span_witness_deltas": {"linear": delta_l, "quadratic": quadratic["span"],
                                               "energy": delta_l+quadratic["span"]}}


@cache
def packet_model(n, codes):
    t = prime_at(codes, 2*n)
    require(t is not None, "candidate field exceeds the B266 prime bound")
    item = geometry(n, [t])
    require(item["admissible_geometry"], "candidate exceeds the B266 width search")
    q0_width = (item["q"][0]-1).bit_length()
    # Optimistic common field and unchanged bank. Two frames add one whole Q0 energy ciphertext.
    added_native = 2*n*8
    added_tight = 2*n*q0_width//8
    return {**item, "exact_ciphertext_q": prod(item["q"]), "exact_exposed_q_times_p": prod(item["q"])*item["p"],
            "extra_native_coefficient_bytes_if_separate_energy_frames": added_native,
            "extra_modeled_tight_bytes_if_separate_energy_frames": added_tight,
            "separate_energy_frames_native_recurrent_coefficient_bytes": item["native_recurrent_coefficient_bytes"]+added_native,
            "separate_energy_frames_modeled_recurrent_tight_bytes": item["modeled_recurrent_tight_coefficient_bytes"]+added_tight}


def incumbent_b265():
    summary = strict_json((B265/"summary.json").read_bytes())
    require(file_sha256(B265/"summary.json") == B265_SHA, "B265 summary binding changed")
    report = strict_json((B265/"campaign.json").read_bytes())
    evidence = audit_execution(B265/"observer.json", B265/"campaign.json")
    require(summary["evidence"] == evidence and report["b170_sha256"] == file_sha256(B170),
            "B265 execution or prepared public fixture differs")
    n = 2**report["log_n"]
    widths = [(p-1).bit_length() for p in report["q"]]
    native = 2*n*8*(6*len(widths)+1)
    tight = 2*n*(6*sum(widths)+widths[0])//8
    arm = summary["arms"]["B"]
    seeded, _ = bank_bytes(report["blocks"][0], set())
    return {"campaign_sha256": evidence["campaign_sha256"], "source_revision": evidence["source_revision"],
            "q": report["q"], "p": report["p"], "actual_recurrent_bytes": arm["request_and_reply_bytes"],
            "actual_seeded_union_bytes": seeded, "native_recurrent_coefficient_bytes": native,
            "modeled_recurrent_tight_coefficient_bytes": tight, "measured_median_wall_ns": arm["median_wall_ns"],
            "timing_eligibility": evidence["eligibility"]["timing_eligibility"]}


def replay():
    require(file_sha256(B266) == B266_SHA, "B266 evidence changed")
    preceding = strict_json(B266.read_bytes())
    rows, x, anchor, public_energy, states = exact_words()
    original = profile(rows, *PARAMETERS, quantized(rows, *PARAMETERS))
    require(original == preceding["selected_exact_words"]["public_interval_divided"] and original["passed"],
            "B323 changed the F22 words or the original precision contract")
    tokens = [r[0] for r in rows]
    panels = {name: panel_report(ids, x, states, tokens) for name, ids in
              (("calibration_first8", CALIBRATION), ("held_out_last24", HELD_OUT), ("whole32_audit", tuple(range(32))))}
    whole = panels["whole32_audit"]
    width_names = {"direct_energy": "direct_recombined_energy_codes", "same_unit_split": "strict_common_field_codes",
                   "optimistic_quotient_split": "optimistic_quotient_common_field_codes"}
    packets = {str(n): {name: packet_model(n, whole[key]) for name, key in width_names.items()} for n in (4096, 8192)}
    for n, item in packets.items():
        direct = preceding["prime_geometry"][n]["public_interval_divided"]["single"]
        require(all(item["direct_energy"][key] == value for key, value in direct.items()),
                "direct packet differs from the retained B266 control")
    return {"schema": "mollu/b323-anchored-energy/v1", "spec_sha256": file_sha256(SPEC), "b266_sha256": B266_SHA,
            "b170_sha256": file_sha256(B170), "native_execution": False,
            "b265_external_control": incumbent_b265(), "b263_compact_control": preceding["measured_b263_frames_and_keys"]["small_p_singleton"],
            "anchor_f22_words": anchor, "public_anchor_energy_f44": public_energy,
            "public_structural_linear_divisor": gcd(*(2*a for a in anchor)), "original_quantizer_gates": original,
            "panels": panels, "packets": packets,
            "recurrent_packets_grant_same_codecs_and_row_co_packing": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(), sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(RECEIPT.read_text() == rendered, "archived B323 exact scout changed")
        print(f"Verified {RECEIPT.relative_to(ROOT)}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
