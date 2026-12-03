"""Check the native B199 low-code collision and the declared digit costs."""

from fractions import Fraction
from itertools import product
import json

from experiments.periodic_state_screen import digest, read


RAW = "benchmarks/batch-199-low-code-rotation-raw.json"
INVALID = "benchmarks/batch-199-invalid-key-alias.json"
B197 = "benchmarks/batch-197-shared-mask-cohort.json"
DRIVER = "experiments/quantized/stories_b199_low_code_rotation_test.go"
SPEC = "research/batches/199-low-code-rotation-spec.md"
LOW, HIGH = 1 << 19, 1 << 47
BASE_BITS = 18


def retained_unit(word, digits):
    grid = 1 << (64 - digits * BASE_BITS)
    return ((word + grid // 2) // grid) % (1 << (digits * BASE_BITS))


def replay_native(raw):
    assert raw["schema"] == "mollu/batch-199/low-code-rotation/v1"
    assert raw["source_selector_storage"] == "independent"
    assert raw["driver_sha256"] == digest(DRIVER)
    assert raw["fresh_destination_draws"] == 2
    fields = ("lwe_dimension", "glwe_rank", "poly_degree", "block_size", "lut_size",
              "base_log2", "digits", "last_gadget_grid_log2")
    assert tuple(raw[k] for k in fields) == (9, 3, 512, 3, 16384, BASE_BITS, 1, 46)
    selectors = raw["selected_coordinates"]
    assert selectors == [0, 4, 8]
    keys = {}
    low_misses = 0
    high_max = 0
    schedule = product(range(2), (LOW, HIGH), (-1, *selectors))
    for record, (draw, amplitude, changed) in zip(raw["samples"], schedule, strict=True):
        assert (record["draw"], record["amplitude"], record["changed_coordinate"]) == (draw, amplitude, changed)
        key = record["key_sha256"]
        assert len(key) == 64 and int(key, 16) > 0 and keys.setdefault(draw, key) == key
        assert (record["body_address"], record["mask_address"]) == (0, int(changed >= 0))
        wanted = amplitude if changed < 0 else -amplitude
        assert record["wanted_phase"] == wanted
        got = record["actual_phase"]
        masks = record["nonzero_mask_words"]
        if amplitude == LOW:
            assert got == LOW and masks == 0
            low_misses += got != wanted
        else:
            assert 0 <= masks <= raw["glwe_rank"] * raw["poly_degree"]
            assert changed < 0 or masks > 0
            assert abs(got - wanted) <= HIGH // 256
            high_max = max(high_max, abs(got - wanted))
    assert len(set(keys.values())) == 2 and low_misses == 6
    return {"phase_records": len(raw["samples"]), "observed_low_misses": low_misses,
            "maximum_high_control_code_error": high_max, "maximum_high_control_relative_error": str(Fraction(high_max, HIGH))}


def reprice():
    model = read(B197)
    pair = next(row for row in model["conditional_three_mask_variants"] if row["lanes"] == 2)
    allowance = model["budget"]["maximum_CM_coarse_plus_return_bytes"]
    options = []
    for digits in (1, 2, 3):
        cutoff = 1 << (63 - digits * BASE_BITS)
        assert retained_unit(-cutoff, digits) == 0 and retained_unit(cutoff - 1, digits) == 0
        assert retained_unit(-cutoff - 1, digits) != 0 and retained_unit(cutoff, digits) != 0
        wiped = LOW < cutoff
        assert wiped == (retained_unit(-LOW, digits) == retained_unit(LOW, digits) == 0)
        cost = digits * pair["ordinary_mask_seeded_body_bytes"]
        favorable = digits * pair["ordinary_mask_seeded_skipping_known_zero_diagonal_rows_bytes"]
        options.append({"base_log2": BASE_BITS, "digits": digits, "all_F20_half_scale_codes_wiped": wiped,
                        "positive_first_retained_word": cutoff, "declared_seeded_bytes": cost,
                        "after_granting_public_zero_row_removal_bytes": favorable, "allowance_before_return": allowance,
                        "can_fit_bank_before_return": favorable <= allowance})
    assert all(option["all_F20_half_scale_codes_wiped"] or not option["can_fit_bank_before_return"]
               for option in options)
    return options


def main():
    invalid = read(INVALID)
    assert "source_selector_storage" not in invalid and invalid["driver_sha256"] != digest(DRIVER)
    result = {"schema": "mollu/batch-199/low-code-rotation-replay/v1",
              "native": replay_native(read(RAW)), "two_lane_model": reprice(),
              "receipt_source_sha256": {name: digest(name) for name in
                                        (RAW, INVALID, B197, DRIVER, SPEC, "experiments/low_code_rotation.py")}}
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
