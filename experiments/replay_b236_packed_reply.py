"""Verify the archived same-ciphertext classifier reply qualification."""

import json
import math
from hashlib import sha256
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "benchmarks/batch-236-keyless-packed-reply-raw.json"
SOURCE = ROOT / "experiments/quantized/two_stage_packed_reply_test.go"
FIXTURE = ROOT / "benchmarks/batch-047-columns-fixture.json"
MODEL = ROOT / "benchmarks/batch-046-learned-two-stage-model.json"
PROFILES = {
    "bgv-n4096-106-drop": [9007199254429697, 9007199254364161],
    "std-n4096-two-drops": [288230376150876161, 8273921, 33538049],
    "ci-n4096-two-drops": [288230376150876161, 8273921, 33538049],
}
COHORTS = ("extrema", "pilot", "confirmation0", "confirmation1")


def passing(score, bound):
    errors = (score["max_absolute_error"], score["max_paired_complex_error"])
    assert all(math.isfinite(x) and x >= 0 for x in errors)
    assert 0 <= score["wrong_rounded_scores"] <= 5120
    passed = score["finite"] and score["wrong_rounded_scores"] == 0 and max(errors) <= bound
    assert passed == score["passed"]
    return passed


def replay(raw):
    assert raw["schema"] == "mollu/batch-236/keyless-packed-reply/v1"
    assert raw["source_revision"] == "22d4422fe168aea84405d9960e20febff926fb9a"
    assert raw["timing_eligibility"] == "diagnostic_correctness"
    assert raw["degree"] == 4096 and raw["queries_per_batch"] == 512
    for stamp, path in (("driver", SOURCE), ("fixture", FIXTURE), ("model", MODEL)):
        assert raw[f"{stamp}_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert [(row["profile"], row["key_block"]) for row in raw["rows"]] == [
        (profile, block) for profile in PROFILES for block in range(2)
    ]
    summaries = {}
    for profile, primes in PROFILES.items():
        exact = profile.startswith("bgv")
        bound = 0 if exact else 0.25
        rows = [row for row in raw["rows"] if row["profile"] == profile]
        limb = (primes[0] - 1).bit_length()
        request = 32 + 64 * 2 * 4096 * sum((q - 1).bit_length() for q in primes) // 8
        packed = 32 + 2 * 5 * 4096 * limb // 8
        original = 32 + 10 * 5 * 4096 * limb // 8
        errors = []
        for row in rows:
            assert row["evaluation_bank_bytes"] == 0 and not row["p"]
            assert row["q"] == primes and row["source_reply_columns"] == 10
            assert row["packed_reply_objects"] == 2
            assert tuple(obs["batch"] for obs in row["observations"]) == COHORTS
            admitted = True
            for obs in row["observations"]:
                assert obs["scores"] == 5120 and obs["hidden_passed"]
                assert 0 <= obs["hidden_max_error"] <= bound
                assert (obs["request_bytes"], obs["original_reply_bytes"], obs["packed_reply_bytes"]) == (
                    request, original, packed
                )
                assert passing(obs["original"], bound)
                admitted = passing(obs["packed"], bound) and admitted
                errors.append(obs["packed"])
            assert admitted == row["packed_reply_admitted"]
        summaries[profile] = {
            "passes": sum(item["passed"] for item in errors),
            "batches": len(errors),
            "packed_tight_bytes": request + packed,
            "old_tight_bytes": request + original,
            "score_errors": sum(item["wrong_rounded_scores"] for item in errors),
            "max_error": max(item["max_absolute_error"] for item in errors),
            "max_pair_error": max(item["max_paired_complex_error"] for item in errors),
        }
    assert [out["passes"] for out in summaries.values()] == [0, 8, 0]
    return summaries


def main():
    print(json.dumps(replay(json.loads(RAW.read_bytes())), indent=2))


if __name__ == "__main__":
    main()
