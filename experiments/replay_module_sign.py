"""Verify the actual B178 key bank, phase bounds and protected sign output."""

from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(name):
    return json.loads((BENCH / name).read_bytes())


def replay():
    raw = read("batch-178-module-sign-raw.json")
    reference = read("batch-173-guarded-coordinates.json")["paid_profiles"]["B168"]
    assert raw["schema"] == "mollu/batch-178/module-sign/v1"
    assert raw["timing_eligibility"] == "diagnostic"
    assert raw["fixture_sha256"] == digest(BENCH / "batch-154-projection-fixture.json")
    assert raw["b173_sha256"] == digest(BENCH / "batch-173-guarded-coordinates.json")
    assert "stories_module_sign_return_test.go" in raw["source_sha256"]
    for leaf, expected in raw["source_sha256"].items():
        assert digest(ROOT / "experiments/quantized" / leaf) == expected, leaf
    assert raw["dilation"] == 768 and raw["output_field"] == 17
    q, p = raw["q_small"], raw["aux_p"]
    assert (raw["q_source"], q, p) == (2303098641060364289, 2013265921, 1099510054913)
    bound = Fraction(33+230, 2*q) + Fraction(16384*(q-1)*20, 2*p*q)

    brk_bytes = 40 + 687 * 4**2 * 512 * 8
    # The observed two-component ring-vector header is 72 B across the
    # single Q and single P limb in each of these q'P rows.
    key_sizes = {
        "bgv_relin": 1573072,
        "low_dense_to_sparse": 786624,
        "trace_even": 524400,
        "trace_outer": 524400,
        "stock_uint2_brk": brk_bytes,
        **{f"project_{i}": 72 + 2*2*1024*8 for i in range(16)},
        **{f"destination_{i}": 72 + 2*2*512*8 for i in range(3)},
    }
    total = sum(key_sizes.values())
    assert total < reference["serialized_keys"]
    assert len(raw["blocks"]) == 4
    keys = [k["sha256"] for block in raw["blocks"] for k in block["published_keys"]]
    assert len(keys) == len(set(keys)) == len(key_sizes)*4
    pair_samples, warmup_samples, full_samples = [], [], []
    for b in raw["blocks"]:
        assert b["total_serialized_key_bytes"] == total and 0 < b["input_block_binary_weight"] <= 229
        assert {k["name"]: k["bytes"] for k in b["published_keys"]} == key_sizes
        for name, packets, expected in (("original_256", full_samples, 256),
                                        ("two_witnesses", pair_samples, 2), ("warmup", warmup_samples, 2)):
            pt = b[name]
            phase = pt["phase_errors"]
            assert phase["checked_coefficients"] == expected
            assert 0 <= phase["transfer_error_turns"] <= float(bound)
            assert 0 <= phase["projected_error_turns"] <= phase["source_error_turns"] + float(bound)
            assert len(pt["source"]["requests"]) == 9
            assert all(k["bytes"] == 524622 for k in pt["source"]["requests"])
            assert len(pt["projected_outputs"]) == (3 if expected == 256 else 1)
            if expected == 256:
                assert phase["projected_error_turns"] <= 2**-19
                assert "signed_outputs" not in pt
            else:
                left, right = pt["signed_outputs"]
                assert [(s["source_coefficient"], s["small_coefficient"], s["signed_bgv_code"])
                        for s in (left, right)] == [(0, 0, -1), (432, 27, 1)]
                assert 0 <= right["blind_rotation_address"] < 512 <= left["blind_rotation_address"] < 1024
                for s in (left, right):
                    assert 0 <= s["pbs_error_turns"] <= 1/34
                    assert 0 <= s["return_added_error_turns"] <= 1/34 - s["pbs_error_turns"]
                    assert 0 <= s["address_error_turns"] <= 115.00000001/1024
            packets.append(pt)

    def stage_medians(packets):
        return {k: median(x["process_cpu"][k] for x in packets) for k in packets[0]["process_cpu"]}

    pair_stage_medians = stage_medians(pair_samples)
    pbs = pair_stage_medians["blind_rotation_ns"]
    return {
        "schema": "mollu/batch-178/module-sign-replay/v1",
        "b168_complete_weighted_projection": reference,
        "complete_key_bank_serialized_bytes": total,
        "key_headroom_bytes": reference["serialized_keys"] - total,
        "original_256_checked": 4*256,
        "original_256_max_gap_error": max(p["phase_errors"]["projected_error_turns"]*64 for p in full_samples),
        "projected_switch_conditional_turn_error_bound": str(bound),
        "original_256_stage_cpu_ns_medians": stage_medians(full_samples),
        "sign_pair_stage_cpu_ns_medians": pair_stage_medians,
        "sign_pair_stage_cpu_ns_median_sum_of_stages": median(sum(p["process_cpu"].values()) for p in pair_samples),
        "signed_outputs": len(pair_samples)*2,
        "warmup_signed_outputs": len(warmup_samples)*2,
        "max_pbs_turn_error": max(s["pbs_error_turns"] for p in pair_samples + warmup_samples for s in p["signed_outputs"]),
        "max_return_added_turn_error": max(s["return_added_error_turns"] for p in pair_samples + warmup_samples
                                           for s in p["signed_outputs"]),
        "serial_256_diagnostic_pbs_only_model_ns": 128*pbs,
        "serial_256_model_over_complete_ckks_cpu": 128*pbs/reference["median_cpu_ns"],
        "original_256_serialized_phase_outputs": sum(w["bytes"] for w in full_samples[0]["projected_outputs"]),
        "sign_pair_serialized_destination_outputs": sum(s["output"]["bytes"] for s in pair_samples[0]["signed_outputs"]),
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2, sort_keys=True))
