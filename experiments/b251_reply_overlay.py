"""Select the B251 narrow reply layout in the original B242 plan constructor."""

import argparse
from hashlib import sha256
import json
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "experiments/quantized/two_stage_b242_fresh_client_test.go"
SOURCE_SHA256 = "06ac4c1ea9a4f521e02dd3edc018e08707bb1877a79b0a66401d891e554b832f"


def payload():
    original = SOURCE.read_bytes()
    seam = b"\toutput := b242PrepareCodec(t, small, logSmall)\n"
    if sha256(original).hexdigest() != SOURCE_SHA256 or original.count(seam) != 1:
        raise ValueError("B242 reply constructor source changed")
    return original.replace(seam, b"""\tvar output b242CodecLayout
\tif b251NarrowReply && profile.exact {
\t\toutput = b251PrepareReply(t, input)
\t} else {
\t\toutput = b242PrepareCodec(t, small, logSmall)
\t}
""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    output = parser.parse_args().out.resolve()
    overlay = payload()
    output.mkdir(parents=True, exist_ok=False)
    replacement = output / "plan.go"
    replacement.write_bytes(overlay)
    (output / "overlay.json").write_text(json.dumps({"Replace": {str(SOURCE): str(replacement)}}, indent=2) + "\n")


if __name__ == "__main__":
    main()
