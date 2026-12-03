"""Bind the cold classifier plan probe to the pinned B242/B251 constructors."""

import hashlib
import json
from pathlib import Path

from .b251_reply_overlay import SOURCE, payload as reuse_payload


def payload():
    body = reuse_payload()
    anchors = (
        (b"\tinput := b242PrepareCodec(t, profile, 12)\n", b"\tb253PublicStage(\"input_parameters\")\n"),
        (b"\tfirst, second := model.Model.First, model.Model.Second\n", b"\tb253PublicStage(\"joint_basis\")\n"),
        (b"\ttransport := newColumnTransport(t, public, b236Queries, columnWireTight, model.sourceHash)\n",
         b"\tb253PublicStage(\"layers_transport\")\n"),
        (b"\treturn &b242Worker{profile: profile, input: input, output: output, centers: centers,\n",
         b"\tb253PublicStage(\"reply_layout\")\n"),
    )
    for i, (anchor, stamp) in enumerate(anchors):
        if body.count(anchor) != 1:
            raise ValueError("B242 public plan stage changed")
        body = body.replace(anchor, anchor+stamp if i in (0,2) else stamp+anchor)
    read = b'os.ReadFile("../../benchmarks/batch-046-joint-output-basis.json")'
    if body.count(read) != 1:
        raise ValueError("B242 joint basis entry changed")
    return body.replace(read,b"b253ReadJointBasis()")


def definition_bytes(original, replacement):
    return (json.dumps({"Replace":{str(original):str(replacement)}},indent=2)+"\n").encode()


def generate(output, workdir):
    output.mkdir(parents=True, exist_ok=False)
    replacement, definition = output/"plan.go", output/"overlay.json"
    source, rendered = workdir/SOURCE.name, payload()
    if source.read_bytes() != SOURCE.read_bytes():
        raise ValueError("working-directory B242 source differs from the pinned renderer")
    descriptor = definition_bytes(source,replacement)
    replacement.write_bytes(rendered)
    definition.write_bytes(descriptor)
    return {"definition":str(definition), "replacement":str(replacement),
            "definition_sha256":hashlib.sha256(descriptor).hexdigest(), "replacement_sha256":hashlib.sha256(rendered).hexdigest()}
