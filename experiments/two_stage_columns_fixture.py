"""Seal and replay the fixed Batch 047 high-occupancy Optdigits cohorts."""

import argparse
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from zipfile import ZipFile

from experiments.centered_digits import ARCHIVE_SHA256, DATASET, PIXELS, ROOT
from experiments.two_stage_digits import digest
from experiments.two_stage_holdout import scored_case
from experiments.two_stage_joint_basis import load_model


DEFAULT_RECEIPT = ROOT / "benchmarks/batch-047-columns-fixture.json"
SCHEMA = "mollu/batch-047/columns-fixture/v1"
TEST_MEMBER_SHA256 = "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8"
PIXEL_ALPHABET = "0123456789abcdefg"
LABEL_ALPHABET = "0123456789"
COHORTS = (("pilot", 96, 608), ("confirmation", 608, 1632))
ATTRIBUTION = DATASET | {"adaptation": "Original test pixels and exact score digests for fixed Batch 047 cohorts"}


def metadata(source):
    return {"schema": SCHEMA, "model_file_sha256": source["file_sha256"], "archive_sha256": ARCHIVE_SHA256,
            "test_member_sha256": TEST_MEMBER_SHA256, "dataset": ATTRIBUTION, "indexing": "zero_based",
            "pixel_alphabet": PIXEL_ALPHABET,
            "digest_encoding": "SHA-256 of compact UTF-8 JSON arrays of integer rows, with no trailing newline"}


def seal_cohort(model, bounds, pixels, labels):
    name, start, stop = bounds
    if len(pixels) != stop - start or len(labels) != stop - start or any(c not in LABEL_ALPHABET for c in labels):
        raise ValueError(f"unexpected Batch 047 {name} labels or row count")
    cases = []
    raw_rows = []
    for index, image, label in zip(range(start, stop), pixels, labels, strict=True):
        if len(image) != PIXELS or any(c not in PIXEL_ALPHABET for c in image):
            raise ValueError(f"unexpected raw pixel code in Optdigits test row {index}")
        raw = [PIXEL_ALPHABET.index(c) for c in image]
        raw_rows.append(raw + [int(label)])
        cases.append(scored_case(model, index, raw, int(label)))
    return {"name": name, "start_index": start, "stop_index_exclusive": stop, "pixels": pixels, "labels": labels,
            "raw_records_sha256": digest(raw_rows), "hidden_sha256": digest([case["hidden"] for case in cases]),
            "scores_sha256": digest([case["scores"] for case in cases])}


def regenerate(path, model, source):
    archive_bytes = path.read_bytes()
    if sha256(archive_bytes).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("unexpected Optdigits archive")
    with ZipFile(BytesIO(archive_bytes)) as archive:
        test = archive.read(DATASET["test"])
    if sha256(test).hexdigest() != TEST_MEMBER_SHA256:
        raise ValueError("unexpected raw Optdigits test member")
    rows = [[int(word) for word in row] for row in csv.reader(StringIO(test.decode("ascii")))]
    if len(rows) != 1797:
        raise ValueError("unexpected Optdigits test partition length")
    cohorts = []
    for spec in COHORTS:
        _, start, stop = spec
        pixels, labels = [], []
        for index in range(start, stop):
            row = rows[index]
            if len(row) != PIXELS + 1 or any(not 0 <= word < len(PIXEL_ALPHABET) for word in row[:-1]):
                raise ValueError(f"unexpected raw Optdigits image in test row {index}")
            pixels.append("".join(PIXEL_ALPHABET[word] for word in row[:-1]))
            labels.append(str(row[-1]))
        cohorts.append(seal_cohort(model, spec, pixels, "".join(labels)))
    return metadata(source) | {"cohorts": cohorts}


def verify(receipt, model, source):
    if any(receipt.get(key) != value for key, value in metadata(source).items()):
        raise ValueError("column fixture metadata differs from the frozen sources")
    for spec, cohort in zip(COHORTS, receipt["cohorts"], strict=True):
        if cohort != seal_cohort(model, spec, cohort["pixels"], cohort["labels"]):
            raise ValueError(f"Batch 047 {spec[0]} fixture differs from exact replay")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="regenerate from the pinned full archive")
    parser.add_argument("--verify", type=Path, metavar="RECEIPT", help="verify the specified fixture")
    args = parser.parse_args()
    base, source = load_model()
    model = base["model"]
    if args.archive:
        regenerated = regenerate(args.archive, model, source)
        if not args.verify:
            print(json.dumps(regenerated, indent=2, sort_keys=True))
            return
        archived = json.loads(args.verify.read_bytes())
        verify(archived, model, source)
        if archived != regenerated:
            raise ValueError("Batch 047 fixture differs from pinned archive regeneration")
        print("Batch 047 pinned regeneration and exact replay passed for both cohorts")
    else:
        verify(json.loads((args.verify or DEFAULT_RECEIPT).read_bytes()), model, source)
        print("Batch 047 archive-free exact replay passed for both cohorts")


if __name__ == "__main__":
    main()
