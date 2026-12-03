"""Build the separate F14 control for the two-limb BGV gap test."""

import argparse
import json
from pathlib import Path

from experiments.stories_projection_ingress import B132, digest, integer_dot, preparation


def fixture(checkpoint):
    np, triples, _, _, _, _ = preparation(checkpoint)
    (query, previous, current), words = integer_dot(np, triples, 14)
    roster = json.loads(B132.read_bytes())

    def record(pair):
        i, j = pair["tokens"]
        return {"tokens": [i, j], "query_f14": query[:, j, :].tolist(),
                "previous_key_f14": previous[:, i, :].tolist(), "current_key_f14": current[:, j, :].tolist(),
                "gap_f28": words[:, i, j].tolist()}

    return {"schema": "mollu/batch-157/f14-projection-fixture/v1", "checkpoint_sha256": digest(checkpoint),
            "source_sha256": digest(Path(__file__)), "b132_sha256": digest(B132),
            "warmup": record(roster["warmup"]), "pairs": [record(row) for row in roster["pairs"]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    print(json.dumps(fixture(parser.parse_args().checkpoint), separators=(",", ":"), allow_nan=False))
