"""Bind read-only output captures to the original B219 receiver operations."""

import argparse
import json
from pathlib import Path

from experiments.execution_provenance import require, sha256


SOURCE = Path(__file__).resolve().parents[1] / "experiments/quantized/stories_b219_small_field_receiver_test.go"
SOURCE_SHA256 = "1d59606d28adbb7a6f51d2969bc8168af5cbdc87fc80d37396d6b1fe34ad95a3"


def payload():
    data = SOURCE.read_bytes()
    require(sha256(data) == SOURCE_SHA256, "B219 source changed")
    fine = b"\tif channel != 0 {\n\t\treturn replies, nil\n"
    residual = b"\tnote.AfterSkip = new(b219Readout)\n"
    require(data.count(fine) == data.count(residual) == 1, "B219 return seam changed")
    return data.replace(fine, b"\tif channel != 0 {\n\t\tb246Capture(t, note, linear)\n\t\treturn replies, nil\n").replace(
        residual, b"\tb246Capture(t, note, residual)\n" + residual)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    updated = output / "receiver.go"
    updated.write_bytes(payload())
    (output / "overlay.json").write_text(json.dumps({"Replace": {str(SOURCE): str(updated)}}, indent=2) + "\n")


if __name__ == "__main__":
    main()
