"""Recheck the exact field and address claims of the B220 native receipt."""
import argparse
import json
import math
from fractions import Fraction
from hashlib import sha256
from math import prod

from experiments.periodic_state_screen import ROOT, ceil, center, floor, read
from experiments.protected_carrier_fixture import fixture
from experiments.taylor_weighted_return_screen import guard


N, RANK = 16384, 32
Q, P, AUX = 87961108481, 4503599627763713, 2305843009211662337
RAW = "benchmarks/batch-220-protected-carrier-native.json"
FIRST = "benchmarks/batch-220-protected-carrier-diagnostic-failed.json"
REPLAY = "benchmarks/batch-220-protected-carrier-replay.json"


def crt(residues, fields):
    modulus = prod(fields)
    return center(sum(r * (modulus//t) * pow(modulus//t, -1, t)
                      for r, t in zip(residues, fields, strict=True)), modulus)


def summarize(data, initial):
    public = fixture()
    chart_hash = sha256((json.dumps(public, separators=(",", ":")) + "\n").encode()).hexdigest()
    assert data["schema"] == initial["schema"] == "mollu/batch-220/protected-carrier-receipt/v1"
    for attempt in (data, initial):
        assert attempt["fixture_sha256"] == chart_hash and attempt["key_draws"] == 1
        assert attempt["qk_sha256"] == public["qk_sha256"] and attempt["value_sha256"] == public["value_sha256"]
        assert attempt["timing_class"] == "diagnostic_correctness"
        assert (attempt["q"], attempt["p"], attempt["aux"], attempt["rank"], attempt["n"]) == (Q, P, AUX, RANK, N//RANK)
        assert attempt["declared_fields"] == public["fields"]
        assert len(attempt["binary_sha256"]) == 64 and len(attempt["eval_keys"]) == 22
    assert not initial["execution_ok"] and not initial["application_gate"]
    assert len(initial["results"]) == 1 and initial["results"][0]["outputs"] is None
    assert initial["results"][0]["external_products"] > 0
    assert data["execution_ok"] and data["source_revision"] != initial["source_revision"]
    assert data["encrypted_gap"]["sha256"] != initial["encrypted_gap"]["sha256"]
    assert len(data["results"]) == 2 and len(data["input_qk"]) == 9
    assert data["blind_rotation_row_count"] == 2*687 and data["target_weight"] == 32

    fields = public["fields"]
    _, _, radius = guard()
    counts = [0, 0, 0]
    lanes = []
    max_decoder = max_chart_bound = 0
    first = None
    for real, lane in zip(data["results"], public["lanes"], strict=True):
        assert real["head"] == lane["head"] and real["gap_f40"] == lane["gap_f40"]
        assert real["nominal_address"] == lane["nominal_address"]
        assert real["source_coefficient"] == 16*lane["head"]
        nominal = Fraction(lane["gap_f40"], 2**31)
        address = real["switched_address"]
        lower, upper = ceil(nominal - radius*512), floor(nominal + radius*512)
        assert lower <= address <= upper and real["in_archived_guard"]
        assert math.isfinite(real["actual_projected_phase_in_address_cells"])
        assert abs(real["actual_projected_phase_in_address_cells"] - float(nominal)) < 1
        entry, = [c for c in lane["chart"] if c["address"] == address]
        peak = int(real["peak_abs_centered_raw_monomial_error"])
        assert 0 <= peak < P//2
        assert real["external_products"] % RANK == 0 and 0 < real["external_products"] <= 687*RANK
        assert [(x["field"], x["channel"]) for x in real["outputs"]] == [(t, c) for t in fields for c in range(2)]
        for output in real["outputs"]:
            t, channel = output["field"], output["channel"]
            code, difference = entry["codes"][channel], lane["difference_f13"]
            term = center(code, t)*difference
            raw_error = int(output["raw_chart_error_at_constant"])
            bound = peak*sum(abs(center(a["codes"][channel], t)) for a in lane["chart"])
            assert abs(raw_error) <= bound < Q*P//2
            max_chart_bound = max(bound, max_chart_bound)
            correction = int(output["decoder_correction"])
            argument = int(output["decoder_argument_before_centering"])
            before = argument - t*output["relin_residual"]
            shift = (raw_error*difference*pow(P, -1, t)) % t
            assert shift == output["correction_mod_field"] == correction % t
            assert (before - correction - term) % t == 0
            assert output["ideal_term"] == term and output["expected_residue"] == term % t
            assert output["quotient_coordinate_checks"] == 3*(N//RANK)
            assert output["decoder_q_wrap"] == (abs(argument) > Q//2)
            assert center(argument, Q) % t == output["observed_residue"]
            assert center(before, Q) % t == output["before_relin_residue"]
            passed = output["observed_residue"] == term % t
            if not passed and not output["decoder_q_wrap"]:
                assert shift != 0 and abs(before) <= Q//2
                if first is None:
                    first = {"head": lane["head"], "channel": channel, "field": t,
                             "expected": term % t, "actual": output["observed_residue"], "error_mod_t": shift,
                             "decoder_argument": argument, "raw_readout_error": raw_error}
            counts[0] += passed
            counts[1] += not passed and not output["decoder_q_wrap"]
            counts[2] += output["decoder_q_wrap"]
            max_decoder = max(max_decoder, abs(argument))
        full = [crt([x["observed_residue"] for x in real["outputs"] if x["channel"] == c], fields)
                for c in range(2)]
        expected = [j*lane["difference_f13"] for j in entry["codes"]]
        assert real["weighted_signed_crt_expected"] == expected and real["weighted_signed_crt_observed"] == full
        lanes.append({"head": lane["head"], "address": address, "lane_guard": [lower, upper],
                      "carrier_peak": peak, "native_external_products": real["external_products"],
                      "diagnostic_rotation_cpu_ns": real["blind_rotation_and_monomial_preparation_process_cpu_ns"],
                      "expected_crt": expected, "native_crt": full})
    assert data["application_gate"] == (counts[0] == 16 and all(x["expected_crt"] == x["native_crt"] for x in lanes))
    assert counts[0] == sum(l["correct_residue_count"] for l in data["results"])
    assert counts[1] == sum(l["residue_mismatches_without_q_wrap"] for l in data["results"])
    return {
        "schema": "mollu/batch-220/protected-carrier-replay/v1",
        "source_revision": data["source_revision"], "key_draws_qualified_for_exact_diagnosis": 1,
        "residues_checked": 16, "residues_correct": counts[0], "no_wrap_mismatches": counts[1],
        "decoder_q_wraps": counts[2], "max_abs_decoder_argument": max_decoder,
        "max_abs_preinverse_chart_error_bound": max_chart_bound,
        "first_no_wrap_mismatch": first, "lanes": lanes,
        "selector_bank_serialized_bytes": next(k["bytes"] for k in data["eval_keys"] if k["name"] == "qPR_binary_switch_rows"),
        "total_serialized_evaluation_keys": sum(k["bytes"] for k in data["eval_keys"]),
        "all_nonzero_mask_serial_model": {"addresses": 256, "external_products": 256*687*RANK,
                                         "limb_transforms": 256*687*RANK*12},
        "application_gate": data["application_gate"], "timing_eligible": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", default=RAW)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = summarize(read(args.native), read(FIRST))
    if args.verify:
        assert result == read(REPLAY)
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
