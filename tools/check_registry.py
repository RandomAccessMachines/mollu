"""Check that candidate evidence points to local artifacts and audited theorems."""

import argparse
import json
from pathlib import Path


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--theorems", action="store_true", help="emit the targets for independent checking")
    args = parser.parse_args()
    allowed = read_json("research/assumptions.json")
    audit = read_json(".check/axioms.json")
    registry = read_json("research/candidates.json")["candidates"]
    ids, targets = set(), set()
    for candidate in registry:
        id_ = candidate["id"]
        if id_ in ids:
            raise SystemExit(f"duplicate candidate ID {id_}")
        ids.add(id_)
        evidence = [candidate[field] for field in ("specification", "manuscript", "review")]
        for field in ("formal", "counterexamples", "implementation", "benchmarks"):
            evidence.extend(candidate[field])
        for path in evidence:
            if not Path(path).is_file():
                raise SystemExit(f"{id_}: missing evidence {path}")
        for assumption in candidate["assumptions"]:
            if assumption not in allowed["assumptions"]:
                raise SystemExit(f"{id_}: undeclared assumption {assumption}")
        for theorem in candidate["theorems"]:
            if theorem not in audit:
                raise SystemExit(f"{id_}: unaudited theorem {theorem}")
            if set(audit[theorem]) - set(allowed["foundational_axioms"]):
                raise SystemExit(f"{id_}: unsupported axiom dependency in {theorem}")
            targets.add(theorem)
    if not targets:
        raise SystemExit("no registry theorem targets")
    if args.theorems:
        print(*sorted(targets), sep="\n")
    else:
        print(f"{len(ids)} candidates, {len(targets)} registered theorems, {len(audit)} audited theorem declarations")


if __name__ == "__main__":
    main()
