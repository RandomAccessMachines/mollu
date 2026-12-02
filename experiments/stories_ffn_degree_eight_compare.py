"""Audit Batch 054's six-arm diagnostic and identify the strongest real control."""

import argparse
import json
from pathlib import Path

from experiments import stories_ffn_compare as base


F = "packed-blocked-eight"
ORDER = (
    (base.A, base.B, F, base.C, base.E, base.D), (base.D, base.E, base.C, F, base.B, base.A),
    (base.C, base.D, base.B, base.E, base.A, F), (F, base.A, base.E, base.B, base.D, base.C),
)
SOURCE_FILES = ("stories_ffn_ckks_test.go", "stories_ffn_factored_test.go", "stories_ffn_blocked_eight_test.go")
SOURCE_SHA256 = "311fd0f3423b008f3f0a321989233d8d67cef5d04b9c6c60d31737bae34da65c"
FIXTURE_SHA256 = "54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451"


def comparison(raw_path, transfer_path, check_sources=False):
    raw, raw_hash = base.read(raw_path)
    transfer, transfer_hash = base.read(transfer_path)
    profile = dict(transfer["profile"])
    profile_hash = profile.pop("profile_sha256")
    canonical = json.dumps(profile, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    base.require(profile_hash == base.digest(canonical) and profile["chosen"]["degree"] == 8
                 and transfer["admitted_for_encryption"] is True,
                 "degree-eight timed fixture did not qualify")
    base.require(raw["comparison_policy"] == "arm-specific-prefix", "comparison uses a different prefix policy")
    base.require(raw["fixture_sha256"] == FIXTURE_SHA256, "timed fixture bytes differ")
    base.require(raw["profile_setup"][F]["degree"] == 8, "blocked polynomial has the wrong degree")
    if check_sources:
        paths = base.ROOT / "experiments/quantized"
        source_hash = base.digest(b"".join((paths / name).read_bytes() for name in SOURCE_FILES))
        base.require(source_hash == SOURCE_SHA256, "current evaluator differs from compiled Batch 054 source")
    result = base.audit(
        raw, SOURCE_SHA256, transfer, arms=(*base.ARMS, F), order=ORDER,
        controls=(base.A, base.B, base.C, F),
    )
    return {
        "schema": "mollu/batch-054/stories260k-timing-replay/v1",
        "raw_sha256": raw_hash, "transfer_sha256": transfer_hash, **result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=base.ROOT / "benchmarks/batch-054-stories-ffn-degree-eight-m1max.json")
    parser.add_argument("--transfer", type=Path, default=base.ROOT / "benchmarks/batch-054-stories-ffn-transfer.json")
    parser.add_argument("--check-current-sources", action="store_true")
    args = parser.parse_args()
    print(json.dumps(comparison(args.raw, args.transfer, args.check_current_sources), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
