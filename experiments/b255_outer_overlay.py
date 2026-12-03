"""Select the B255 sparse outer descriptor on top of the fixed B251 reply."""

import argparse
import json
from pathlib import Path

from .b251_reply_overlay import SOURCE, payload as b251_payload


def payload():
    original = b251_payload()
    anchor = b"func b242PrepareCodec(t *testing.T, profile columnProfile, logN int) b242CodecLayout {\n\tt.Helper()\n"
    branch = b"\tif b255LeanOuter && profile.exact && profile.sparse {\n\t\treturn b255PrepareSparseCodec(t, profile, logN)\n\t}\n"
    if original.count(anchor) != 1:
        raise ValueError("sparse B242 input constructor changed")
    return original.replace(anchor,anchor+branch)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    output = parser.parse_args().out.resolve()
    rendered = payload()
    output.mkdir(parents=True,exist_ok=False)
    source = output / "plan.go"
    source.write_bytes(rendered)
    (output / "overlay.json").write_text(json.dumps({"Replace":{str(SOURCE):str(source)}},indent=2)+"\n")


if __name__ == "__main__":
    main()
