"""Build and verify the fixed Batch 046 fresh encrypted replay fixture."""

import argparse
import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from experiments.centered_digits import ARCHIVE_SHA256, CLASSES, DATASET, PIXELS, ROOT
from experiments.two_stage_digits import digest, first_values, second_values, symbols
from experiments.two_stage_joint_basis import load_model


DEFAULT_RECEIPT = ROOT / "benchmarks/batch-046-fresh-holdout.json"
SCHEMA = "mollu/batch-046/fresh-holdout/v1"
ROW_INDICES = tuple(range(64, 96))
ATTRIBUTION = DATASET | {"adaptation": "Scored fixture from fixed zero-based test rows 64–95"}


def scored_case(model, index, pixels, label):
    if len(pixels) != PIXELS or any(type(p) is not int or not 0 <= p <= 16 for p in pixels):
        raise ValueError(f"unexpected pixels in Optdigits test row {index}")
    if type(label) is not int or not 0 <= label < CLASSES:
        raise ValueError(f"unexpected label in Optdigits test row {index}")
    hidden = first_values(model["first"], symbols(pixels, model["quantizer"]["alphabet_max"]))
    return {"row": index, "pixels": pixels, "label": label, "hidden": hidden,
            "scores": second_values(model["second"], hidden)}


def receipt_metadata(source):
    return {"schema": SCHEMA, "model_file_sha256": source["file_sha256"], "dataset": ATTRIBUTION,
            "row_indices": list(ROW_INDICES), "indexing": "zero_based"}


def regenerate(path, model, source):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("unexpected Optdigits archive")
    with ZipFile(BytesIO(raw)) as archive:
        rows = archive.read(DATASET["test"]).decode("ascii").splitlines()
    if len(rows) != 1797:
        raise ValueError("unexpected Optdigits test partition length")
    cases = []
    for index in ROW_INDICES:
        record = [int(word) for word in next(csv.reader([rows[index]]))]
        cases.append(scored_case(model, index, record[:-1], record[-1]))
    return receipt_metadata(source) | {"cases": cases, "cases_sha256": digest(cases)}


def verify(receipt, model, source):
    if any(receipt.get(k) != v for k, v in receipt_metadata(source).items()):
        raise ValueError("fresh holdout metadata differs from the fixed model and indices")
    cases = receipt["cases"]
    if len(cases) != len(ROW_INDICES) or receipt["cases_sha256"] != digest(cases):
        raise ValueError("fresh holdout fixture count or digest differs")
    for index, case in zip(ROW_INDICES, cases, strict=True):
        if case != scored_case(model, index, case["pixels"], case["label"]):
            raise ValueError(f"fresh holdout scores differ from exact replay in row {index}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="regenerate from the pinned full archive")
    parser.add_argument("--verify", type=Path, metavar="RECEIPT", help="verify the specified receipt")
    args = parser.parse_args()
    model_receipt, source = load_model()
    model = model_receipt["model"]
    if args.archive:
        generated = regenerate(args.archive, model, source)
        if not args.verify:
            print(json.dumps(generated, indent=2, sort_keys=True))
            return
        archived = json.loads(args.verify.read_bytes())
        verify(archived, model, source)
        if archived != generated:
            raise ValueError("fresh holdout receipt differs from pinned archive regeneration")
        print("Batch 046 pinned regeneration and exact fresh holdout replay passed for rows 64–95")
    else:
        verify(json.loads((args.verify or DEFAULT_RECEIPT).read_bytes()), model, source)
        print("Batch 046 exact fresh holdout replay passed for rows 64–95")


if __name__ == "__main__":
    main()
