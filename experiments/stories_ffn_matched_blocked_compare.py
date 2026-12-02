"""Audit the matched-operation degree-eight comparison."""

import argparse
import json
from pathlib import Path

from experiments import stories_ffn_compare as base
from experiments import stories_ffn_degree_eight_compare as degree_eight


F, E, EP = degree_eight.F, base.E, "complex-step-real-blocked-eight"
ARMS = (F, E, EP)
ORDER = ((F, E, EP), (EP, E, F), (E, F, EP), (EP, F, E))
SOURCE_SHA256 = "d162925b0f4bd9c71c99cc8db36124171c83de438535d5a6d82e02369da845f4"


def comparison(raw_path, transfer_path, check_sources=False):
    raw, raw_hash = base.read(raw_path)
    transfer, transfer_hash = base.read(transfer_path)
    base.require(raw["comparison_policy"] == "arm-specific-prefix"
                 and raw["fixture_sha256"] == degree_eight.FIXTURE_SHA256
                 and transfer["profile"]["chosen"]["degree"] == 8
                 and transfer["admitted_for_encryption"] is True,
                 "timed fixture or modulus policy differs from Batch 054")
    if check_sources:
        paths = base.ROOT / "experiments/quantized"
        source_hash = base.digest(b"".join((paths / name).read_bytes() for name in degree_eight.SOURCE_FILES))
        base.require(source_hash == SOURCE_SHA256, "current evaluator differs from compiled Batch 056 source")
    result = base.audit(
        raw, SOURCE_SHA256, transfer, arms=ARMS, order=ORDER, controls=(F,),
        candidates=(E, EP), ablations=((EP, E),),
    )
    return {
        "schema": "mollu/batch-056/matched-blocked-timing-replay/v1",
        "raw_sha256": raw_hash, "transfer_sha256": transfer_hash, **result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=base.ROOT / "benchmarks/batch-056-stories-ffn-matched-blocked-m1max.json")
    parser.add_argument("--transfer", type=Path, default=base.ROOT / "benchmarks/batch-054-stories-ffn-transfer.json")
    parser.add_argument("--check-current-sources", action="store_true")
    args = parser.parse_args()
    print(json.dumps(comparison(args.raw, args.transfer, args.check_current_sources), indent=2,
                     allow_nan=False))


if __name__ == "__main__":
    main()
