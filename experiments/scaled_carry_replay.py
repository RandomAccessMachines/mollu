"""Reproduce B226's field scales and exact wrapped outcome."""

import hashlib
import json
from pathlib import Path

from experiments.early_carry_replay import P, Q
from experiments.periodic_state_screen import QK_FIXTURE, center, digest
from experiments.protected_carrier_fixture import fixture

PATH = Path("benchmarks")
ORIGINAL = "3ee560a354b6805ef81aa2f52c18f55bc2b83ff7"
TYPED = "6ee3add445e6aeb203f3a3798fbb0ac07e48d11c"


def load(suffix):
    return json.loads((PATH / f"batch-226-{suffix}.json").read_text())


def phase(note, want, scale, t):
    assert note["scale_mod_field"] == scale and note["expected_residue"] == want % t
    arg = note["chosen_argument_at_zero"]
    assert note["peak_abs_chosen_argument"] >= abs(arg)
    actual = center(arg, Q) * pow(scale, -1, t) % t
    assert actual == note["decoded_residue"]
    assert 0 <= note["q_wraps"] <= note["observed_coefficient_count"]
    if center(arg, Q) != arg:
        assert note["q_wraps"] > 0
    return actual


def replay(record, defective, out_of_guard):
    f = fixture()
    token_pair, lane = f["tokens"], f["lanes"][0]
    fixture_sha = hashlib.sha256((json.dumps(f, separators=(",", ":")) + "\n").encode()).hexdigest()
    for raw in (record, defective, out_of_guard):
        assert raw["schema"] == "mollu/batch-226/scaled-remainder/v1"
        assert len(bytes.fromhex(raw["binary_sha256"])) == 32
        d = raw["donor"]
        assert (d["tokens"], d["qk_fixture_sha256"], d["b220_fixture_sha256"]) == (token_pair, digest(QK_FIXTURE), fixture_sha)
        assert d["in_original_address_guard"] and d["donor_carrier_external_products"] == 21_984
        assert d["value_difference_f13"] == lane["difference_f13"]
        row = next(a for a in lane["chart"] if a["address"] == d["actual_rounded_address"])
        assert d["canonical_chart_code"] == row["codes"][0]
    assert defective["source_revision"] == out_of_guard["source_revision"] == ORIGINAL
    assert defective["field"] == 193 and not defective["execution_ok"] and defective["last_stage"] == "bfv_and_bgv_composition"
    assert out_of_guard["field"] == 1249 and not out_of_guard["execution_ok"] and out_of_guard["last_stage"] == "paid_signed_taps"
    assert not out_of_guard["shared_taps"]["guarded_raw_eta"]
    assert abs(out_of_guard["shared_taps"]["raw_chart_phase_error"]) > P//6
    assert out_of_guard["shared_taps"]["remainder_external_products"] == 0

    assert record["source_revision"] == TYPED and record["execution_ok"] and record["last_stage"] == "complete"
    t, s = record["field"], record["shared_taps"]
    assert t == 193 and s["guarded_raw_eta"] and abs(s["raw_chart_phase_error"]) <= P//6
    k, r = s["center_carry"], s["remainder"]
    assert s["lifted_integer_phase"] - s["raw_chart_phase_error"] == P*k
    assert s["rounded_integer_phase"] + 32 == 64*k+r
    assert s["remainder_external_products"] == 1024 and s["trace_galois_actions"] == 18
    assert len(s["shared_two_trace_keys"]) == 9
    assert all(note["field_mismatches"] == 0 for note in [s["rotor_full_table"], *s["projected_taps"]])
    total = sum(key["bytes"] for key in record["donor"]["issued_b220_keys"])
    total += s["native_signed_selector_bank"]["bytes"] + sum(key["bytes"] for key in s["shared_two_trace_keys"])
    assert total == 71_738_256
    delta = pow(-Q, -1, t)
    j = center(record["donor"]["canonical_chart_code"], t)
    weighted = j*lane["difference_f13"]
    results = {}
    for label, start_scale in (("ordinary_composition", 1), ("bfv_composition", delta), ("prepared_remainder", 1)):
        arm = record[label]
        r_out = phase(arm["remainder"], r, start_scale, t)
        tag = 64*start_scale % t
        g_out = phase(arm["retained_gain"], j, tag, t)
        ordinary = phase(arm["ordinary_weight"], weighted, tag, t)
        invariant = phase(arm["scale_invariant_weight"], weighted, tag*delta % t, t)
        results[label] = [r_out, g_out, ordinary, invariant]
    assert phase(record["fresh_q_control"], weighted, 1, t) == weighted % t
    assert results["bfv_composition"] == [r, j % t, 29, 67]
    assert results["prepared_remainder"] == [r, j % t, weighted % t, weighted % t]
    assert results["ordinary_composition"][0] != r
    assert record["bfv_composition"]["remainder"]["field_mismatches"] == 0
    assert record["bfv_composition"]["retained_gain"]["q_wraps"] == 0
    return {"conditioned_field": t, "true_carry": k, "weighted_reference": weighted % t,
            "stage_residues": results, "complete_native_execution": True,
            "protected_weighted_gate": False, "issued_evaluation_key_bytes": total}


def main():
    print(json.dumps(replay(load("scale-invariant-native"), load("scale-metadata-failure"),
                            load("outside-carry-guard")), sort_keys=True))


if __name__ == "__main__":
    main()
