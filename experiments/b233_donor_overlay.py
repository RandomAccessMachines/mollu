"""Prepare the single-call B233 overlay without modifying the B223 source."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

from experiments.execution_provenance import require


ROOT = Path(__file__).resolve().parents[1]
DONOR = ROOT / "experiments/quantized/stories_b223_donor_test.go"
DONOR_SHA = "6a2c8dea72e47e613f315b9a8c459e4c24a6a7e1219377114241363404bf147f"
OLD = b"state, count := b220BlindRotate(high, body, masks, bank)"
NEW = b"state, count := b233ObserveRotate(t, high, body, masks, bank, projectedBits)"


def payload():
    source = DONOR.read_bytes()
    require(sha256(source).hexdigest() == DONOR_SHA and source.count(OLD) == 1, "pinned B223 donor source or call changed")
    return source.replace(OLD, NEW)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    target = out / "donor-overlay.go"
    with target.open("xb") as stream:
        stream.write(payload())
    with (out / "overlay.json").open("x") as stream:
        json.dump({"Replace": {str(DONOR): str(target)}}, stream)
        stream.write("\n")


if __name__ == "__main__":
    main()
